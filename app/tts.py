"""Text to speech, with two voices: "fast" (Supertonic 3) and "ten" (VoxCPM2 copying voice.wav)."""
import gc
import hashlib
import io
import json
import re
import time
from pathlib import Path

import numpy as np
import soundfile as sf

import english
import greek
import pitch

ROOT = Path(__file__).resolve().parent.parent
VOICE, WORDS, UNKNOWN, CACHE = ROOT / "voice.wav", ROOT / "words.json", ROOT / "unknown_words.txt", ROOT / "cache"

FAST_VOICE = "M5" # M1 to M5 are men, F1 to F5 are women. tools/try_voices.py plays them all.
GREEK_SPEED, ENGLISH_SPEED = 1.35, 1.0  # For the fast voice. 0.7 is slow, 2.0 is very fast.
CLEAR_SPEED = 1.2 # Faster than this the model swallows the ends of words, so the audio is sped up afterwards.
LOUDNESS = -15.0  # Speech level in dB. -13 is louder, -18 is quieter.
PAUSE = 0.42      # Seconds of silence after a full stop or "…".
ASK_PAUSE = 0.75  # The same, after a question or an exclamation mark.
LINE_PAUSE = 1.0  # The same, where the text changes line, whatever is before it.
SHORT_PAUSE = 0.3 # The same, where a long sentence was cut at a comma.
MAX_SENTENCE = 220
MARGIN = 0.06     # Seconds kept around each sentence, so soft sounds are not cut.

GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")
ENGLISH_WORD = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
ENGLISH_PHRASE = re.compile(rf"{ENGLISH_WORD.pattern}(?:,? {ENGLISH_WORD.pattern}){{3,}}")
QUESTION_WORD = re.compile(r"(?<!\w)(τι|ποι\w+|πόσ\w+|πού|πώς|πότε|γιατί)(?!\w)", re.I)

engines = {}  # The voices in memory now.
last_used = 0.0


class WordsError(Exception):
    """words.json has a typo."""


class MissingVoice(Exception):
    """Number ten needs voice.wav and its own packages."""


def load(voice):
    global last_used
    last_used = time.time()
    if voice in engines:
        return
    if voice == "ten":
        try:
            from voxcpm import VoxCPM
        except ModuleNotFoundError as error:
            raise MissingVoice("Number ten is not installed. Run: env/bin/pip install -r requirements-ten.txt") from error
        engines[voice] = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False, optimize=False)
    else:
        from supertonic import TTS
        engines[voice] = TTS(auto_download=True)


def unload():
    big = "ten" in engines
    engines.clear()
    gc.collect()
    if big:
        import torch
        if torch.backends.mps.is_available():
            torch.mps.empty_cache()


# --- Preparing the text ---

class LineEnd(str):
    """A sentence with a new line after it. The same text as any other, only gap_after() tells them apart."""


def prepare(text):
    """Splits text into sentences the model reads well. Also returns English words missing from words.json."""
    try:
        words = json.loads(WORDS.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise WordsError(f"words.json has a typo near line {error.lineno}") from error
    sentences, unknown = [], set()
    in_greek = GREEK.search(text)
    for sentence in split(greek.expand(text) if in_greek else text):
        ends_line = isinstance(sentence, LineEnd)  # Kept here, because the changes below return plain text.
        # English sentences keep their numbers. One with only a number or a link follows the rest of the text.
        if GREEK.search(sentence) or in_greek and not ENGLISH_WORD.search(greek.LINK.sub("", sentence)):
            sentence = greek.say(sentence)
        sentence, missing = respell(sentence, words)
        sentences.append(LineEnd(sentence) if ends_line else sentence)
        unknown |= missing
    if unknown:
        known = set(UNKNOWN.read_text(encoding="utf-8").split()) if UNKNOWN.exists() else set()
        UNKNOWN.write_text("\n".join(sorted(known | unknown)) + "\n", encoding="utf-8")
    return sentences, sorted(unknown)


def split(text):
    sentences = []
    for line in re.split(r"\s*\n\s*", text.strip()):
        if sentences:
            sentences[-1] = LineEnd(sentences[-1])
        for sentence in re.split(r"(?<=[.!?;…])\s+", line):
            while len(sentence) > MAX_SENTENCE:
                cut = sentence.rfind(", ", 0, MAX_SENTENCE) + 1 or sentence.rfind(" ", 0, MAX_SENTENCE)
                cut = cut if cut > 0 else MAX_SENTENCE
                sentences.append(sentence[:cut].strip())
                sentence = sentence[cut:].strip()
            if sentence.strip():
                sentences.append(sentence.strip())
    return sentences


def respell(sentence, words):
    """Writes English words in Greek letters. English sentences and long English phrases stay as they are."""
    if not GREEK.search(sentence):
        return sentence, set()
    # The model reads the Greek question mark as a pause.
    sentence = sentence.replace("\u037e", "?").replace(";", "?")
    missing = set()

    def swap(match):
        word = match[0].lower().replace("’", "'")
        spelled = words.get(word) or english.in_greek(match[0])
        if not spelled:
            missing.add(word)
        return spelled or match[0]

    out, end = "", 0
    for phrase in ENGLISH_PHRASE.finditer(sentence):
        out += ENGLISH_WORD.sub(swap, sentence[end:phrase.start()]) + phrase[0]
        end = phrase.end()
    return out + ENGLISH_WORD.sub(swap, sentence[end:]), missing


# --- Making the audio ---

def is_cached(sentences, voice):
    return all(cache_path(sentence, voice).exists() for sentence in sentences)


def cache_path(sentence, voice):
    sound = [FAST_VOICE, *pace(sentence), CLEAR_SPEED]
    if voice == "ten":
        if not VOICE.exists():
            raise MissingVoice("voice.wav is missing. Put a 6-10 second clip there, or run tools/new_voice.py.")
        sound = hashlib.sha256(VOICE.read_bytes()).hexdigest()
    return CACHE / f"{hashlib.sha256(json.dumps([sound, sentence]).encode()).hexdigest()}.wav"


def speak(sentences, voice="fast", again=False):
    """One WAV with all the sentences. Each is made once and reused, unless a new take is asked for."""
    parts = []
    for sentence in sentences:
        audio, rate = make(sentence, voice, again)
        parts += [level(trim(audio, rate), rate), np.zeros(int(rate * gap_after(sentence)), np.float32)]
    buffer = io.BytesIO()
    sf.write(buffer, np.concatenate(parts[:-1]), rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def gap_after(sentence):
    """Seconds of silence to add after a sentence, on top of the margins already around it."""
    if isinstance(sentence, LineEnd):
        pause = LINE_PAUSE
    elif re.search(r'[!?]["»)]*$', sentence):  # The Greek ";" is already "?" here.
        pause = ASK_PAUSE
    else:
        pause = PAUSE if re.search(r'[.;…]["»)]*$', sentence) else SHORT_PAUSE
    return max(pause - 2 * MARGIN, 0)


def make(sentence, voice, again=False):
    global last_used
    path = cache_path(sentence, voice)
    if again or not path.exists():
        load(voice)
        CACHE.mkdir(exist_ok=True)
        unfinished = path.with_name(f"{path.stem}.{time.time_ns()}.part")
        audio, rate = (say_ten if voice == "ten" else say_fast)(sentence)
        sf.write(unfinished, audio, rate, format="WAV", subtype="FLOAT")
        unfinished.replace(path)
        last_used = time.time()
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


def should_rise(sentence):
    """Greek yes/no questions. "Πού, τι, πότε" carry the tone themselves and the ending falls, so those are left alone."""
    asks = GREEK.search(sentence) and sentence.rstrip(' "»)').endswith("?")
    return bool(asks and not QUESTION_WORD.search(sentence))


def pace(sentence):
    """Language and speed for the fast voice."""
    return ("el", GREEK_SPEED) if GREEK.search(sentence) else ("en", ENGLISH_SPEED)


def say_fast(sentence):
    """Supertonic never raises a Greek question by itself, so its ending is always lifted."""
    engine, (language, speed) = engines["fast"], pace(sentence)
    audio, _ = engine.synthesize(sentence, voice_style=engine.get_voice_style(FAST_VOICE),
                                 speed=min(speed, CLEAR_SPEED), lang=language)
    audio, rate = np.asarray(audio, dtype=np.float32).squeeze(), engine.sample_rate
    if speed > CLEAR_SPEED:
        audio = pitch.faster(audio, rate, speed / CLEAR_SPEED)
    return (pitch.raise_ending(audio, rate, 4.0) if should_rise(sentence) else audio), rate


def say_ten(sentence):
    """VoxCPM2 sometimes raises a question by itself, so it gets three tries before its ending is lifted."""
    engine = engines["ten"]
    rate = engine.tts_model.sample_rate

    def take():
        audio = engine.generate(text=sentence, inference_timesteps=10, reference_wav_path=str(VOICE))
        return np.asarray(audio, dtype=np.float32).squeeze()

    takes = [take()]
    if not should_rise(sentence):
        return takes[0], rate
    while pitch.rise(takes[-1], rate) < 3.0 and len(takes) < 3:
        takes.append(take())
    best = max(takes, key=lambda audio: pitch.rise(audio, rate))
    return (best if pitch.rise(best, rate) >= 3.0 else pitch.raise_ending(best, rate)), rate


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
