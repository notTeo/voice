"""Text to speech: VoxCPM2 speaking with the voice in voice.wav."""
import hashlib
import io
import json
import re
import time
from pathlib import Path

import numpy as np
import soundfile as sf

import pitch

ROOT = Path(__file__).resolve().parent.parent
VOICE, WORDS, UNKNOWN, CACHE = ROOT / "voice.wav", ROOT / "words.json", ROOT / "unknown_words.txt", ROOT / "cache"

LOUDNESS = -15.0  # Speech level in dB. -13 is louder, -18 is quieter.
PAUSE = 0.75      # Seconds of silence after a sentence.
SHORT_PAUSE = 0.3 # The same, where a long sentence was cut at a comma.
MAX_SENTENCE = 220
MARGIN = 0.06     # Seconds kept around each sentence, so soft sounds are not cut.

GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")
ENGLISH_WORD = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
QUESTION_WORD = re.compile(r"(?<!\w)(τι|ποι\w+|πόσ\w+|πού|πώς|πότε|γιατί)(?!\w)", re.I)

model = None


class WordsError(Exception):
    """words.json has a typo."""


def load():
    global model
    if not VOICE.exists():
        raise SystemExit("voice.wav is missing. Put a 6-10 second clip there, or run tools/new_voice.py.")
    from voxcpm import VoxCPM
    model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False, optimize=False)


# --- Preparing the text ---

def prepare(text):
    """Splits text into sentences the model reads well. Also returns English words missing from words.json."""
    try:
        words = json.loads(WORDS.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise WordsError(f"words.json has a typo near line {error.lineno}") from error
    sentences, unknown = [], set()
    for sentence in split(text):
        sentence, missing = respell(sentence, words)
        sentences.append(sentence)
        unknown |= missing
    if unknown:
        known = set(UNKNOWN.read_text(encoding="utf-8").split()) if UNKNOWN.exists() else set()
        UNKNOWN.write_text("\n".join(sorted(known | unknown)) + "\n", encoding="utf-8")
    return sentences, sorted(unknown)


def split(text):
    sentences = []
    for sentence in re.split(r"(?<=[.!?;…])\s+|\n+", text.strip()):
        while len(sentence) > MAX_SENTENCE:
            cut = sentence.rfind(", ", 0, MAX_SENTENCE) + 1 or sentence.rfind(" ", 0, MAX_SENTENCE)
            cut = cut if cut > 0 else MAX_SENTENCE
            sentences.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence.strip():
            sentences.append(sentence.strip())
    return sentences


def respell(sentence, words):
    """Writes known English words in Greek letters. Fully English sentences stay as they are."""
    if not GREEK.search(sentence):
        return sentence, set()
    # The model reads the Greek question mark as a pause.
    sentence = sentence.replace("\u037e", "?").replace(";", "?")
    missing = set()

    def swap(match):
        word = match[0].lower().replace("’", "'")
        if word not in words:
            missing.add(word)
        return words.get(word, match[0])
    return ENGLISH_WORD.sub(swap, sentence), missing


# --- Making the audio ---

def is_cached(sentences, high_quality):
    return all(cache_path(sentence, high_quality).exists() for sentence in sentences)


def cache_path(sentence, high_quality):
    voice = hashlib.sha256(VOICE.read_bytes()).hexdigest()
    key = json.dumps([voice, high_quality, sentence])
    return CACHE / f"{hashlib.sha256(key.encode()).hexdigest()}.wav"


def speak(sentences, high_quality=False, again=False):
    """One WAV with all the sentences. Each is made once and reused, unless a new take is asked for."""
    parts = []
    for sentence in sentences:
        audio, rate = make(sentence, high_quality, again)
        parts += [level(trim(audio, rate), rate), np.zeros(int(rate * gap_after(sentence)), np.float32)]
    buffer = io.BytesIO()
    sf.write(buffer, np.concatenate(parts[:-1]), rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def gap_after(sentence):
    """Seconds of silence to add after a sentence, on top of the margins already around it."""
    pause = PAUSE if re.search(r'[.!?;…]["»)]*$', sentence) else SHORT_PAUSE
    return max(pause - 2 * MARGIN, 0)


def make(sentence, high_quality, again=False):
    path = cache_path(sentence, high_quality)
    if again or not path.exists():
        CACHE.mkdir(exist_ok=True)
        unfinished = path.with_name(f"{path.stem}.{time.time_ns()}.part")
        audio = say(sentence, 25 if high_quality else 10)
        sf.write(unfinished, audio, model.tts_model.sample_rate, format="WAV", subtype="FLOAT")
        unfinished.replace(path)
    return sf.read(path, dtype="float32")


def trim(audio, rate):
    """Cuts the silence the model leaves around a sentence, which is different every time."""
    frame = rate // 100
    if len(audio) < frame:
        return audio
    loud = np.sqrt((audio[:len(audio) // frame * frame].reshape(-1, frame) ** 2).mean(1))
    heard = np.flatnonzero(loud > loud.max() * 0.01)
    if not len(heard) or loud.max() < 1e-4:
        return audio
    margin = round(MARGIN * 100)
    return audio[max(heard[0] - margin, 0) * frame:(heard[-1] + 1 + margin) * frame]


def say(sentence, steps):
    """One sentence. Yes/no questions are retried, then corrected, if they still sound like statements."""
    def take():
        audio = model.generate(text=sentence, inference_timesteps=steps, reference_wav_path=str(VOICE))
        return np.asarray(audio, dtype=np.float32).squeeze()

    first = take()
    asks = GREEK.search(sentence) and sentence.rstrip(' "»)').endswith("?")
    # In Greek "πού, τι, πότε" carry the tone and the ending falls, so those are left alone.
    if not asks or QUESTION_WORD.search(sentence):
        return first
    rate, takes = model.tts_model.sample_rate, [first]
    while pitch.rise(takes[-1], rate) < 3.0 and len(takes) < 3:
        takes.append(take())
    best = max(takes, key=lambda audio: pitch.rise(audio, rate))
    return best if pitch.rise(best, rate) >= 3.0 else pitch.raise_ending(best, rate)


def level(audio, rate):
    """Brings speech to the same loudness every time, softening peaks instead of clipping them."""
    frame = rate // 50
    if len(audio) < frame:
        return audio
    loud = np.sqrt((audio[:len(audio) // frame * frame].reshape(-1, frame) ** 2).mean(1))
    if loud.max() < 1e-4:
        return audio
    speech = loud[loud > loud.max() * 0.1]
    audio = audio * min(10 ** (LOUDNESS / 20) / np.sqrt((speech ** 2).mean()), 10.0)
    over = np.abs(audio) > 0.7
    audio[over] = np.sign(audio[over]) * (0.7 + 0.28 * np.tanh((np.abs(audio[over]) - 0.7) / 0.28))
    return audio
