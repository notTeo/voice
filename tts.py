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

HERE = Path(__file__).resolve().parent
VOICE, WORDS, UNKNOWN, CACHE = HERE / "voice.wav", HERE / "words.json", HERE / "unknown_words.txt", HERE / "cache"

LOUDNESS = -15.0  # Speech level in dB. -13 is louder, -18 is quieter.
PAUSE = 0.25      # Seconds of silence between sentences.
MAX_SENTENCE = 220

GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")
ENGLISH_WORD = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
QUESTION_WORD = re.compile(r"(?<!\w)(τι|ποι\w+|πόσ\w+|πού|πώς|πότε|γιατί)(?!\w)", re.I)

model = None


class WordsError(Exception):
    """words.json has a typo."""


def load():
    global model
    if not VOICE.exists():
        raise SystemExit("voice.wav is missing. Put a 6-10 second clip there, or run new_voice.py.")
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

def cached(sentences, high_quality):
    path = cache_path(sentences, high_quality)
    return path.read_bytes() if path.exists() else None


def cache_path(sentences, high_quality):
    voice = hashlib.sha256(VOICE.read_bytes()).hexdigest()
    key = json.dumps([voice, high_quality, LOUDNESS, PAUSE, sentences])
    return CACHE / f"{hashlib.sha256(key.encode()).hexdigest()}.wav"


def speak(sentences, high_quality=False):
    """Makes one WAV from all the sentences and remembers it."""
    rate, parts = model.tts_model.sample_rate, []
    for sentence in sentences:
        parts += [level(say(sentence, 25 if high_quality else 10), rate), np.zeros(int(rate * PAUSE), np.float32)]
    buffer = io.BytesIO()
    sf.write(buffer, np.concatenate(parts[:-1]), rate, format="WAV", subtype="PCM_16")
    CACHE.mkdir(exist_ok=True)
    path = cache_path(sentences, high_quality)
    unfinished = path.with_name(f"{path.stem}.{time.time_ns()}.part")
    unfinished.write_bytes(buffer.getvalue())
    unfinished.replace(path)
    return buffer.getvalue()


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
