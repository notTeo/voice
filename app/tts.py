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
LIFT = 4.0        # Semitones a Greek yes/no question climbs at its end. For the fast voice.
PAUSE = 0.6       # Seconds of silence after a full stop.
COMMA_PAUSE = PAUSE  # The same, after each of the other marks.
COLON_PAUSE = 0.42
DOTS_PAUSE = 0.42
QUESTION_PAUSE = 0.75
EXCLAMATION_PAUSE = 0.75
LINE_PAUSE = 1.0  # The same, where the text changes line, whatever is before it.
SHORT_PAUSE = 0.3 # The same, where a long sentence without commas was cut between two words.
MAX_SENTENCE = 220
MARGIN = 0.06     # Seconds kept around each sentence, so soft sounds are not cut.

GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")
ENGLISH_WORD = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
ENGLISH_PHRASE = re.compile(rf"{ENGLISH_WORD.pattern}(?:,? {ENGLISH_WORD.pattern}){{3,}}")
INSIDE_PAUSE = re.compile(r'(?<=[,:])\s+|(?<=[,:]["»)])\s+')  # Needs a space, so 1,000 and 15:30 stay whole.
LAST_MARK = re.compile(r'(\.{3}|[.,:;…!?])["»)]*$')
QUESTION_WORD = re.compile(r"(?<!\w)(τι|ποι\w+|πόσ\w+|πού|πώς|πότε|γιατί)(?!\w)", re.I)

# What the "Edit voice" panel of the page can change while the server runs. The values above are where it starts.
TUNABLE = {"voice": "FAST_VOICE", "greek_speed": "GREEK_SPEED", "english_speed": "ENGLISH_SPEED", "loudness": "LOUDNESS",
           "lift": "LIFT", "comma": "COMMA_PAUSE", "stop": "PAUSE", "dots": "DOTS_PAUSE", "colon": "COLON_PAUSE",
           "question": "QUESTION_PAUSE", "exclamation": "EXCLAMATION_PAUSE", "line": "LINE_PAUSE"}


def tuned():
    return {name: globals()[constant] for name, constant in TUNABLE.items()}


def tune(values):
    globals().update({TUNABLE[name]: value for name, value in values.items()})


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
# What the model says is saved as it came out. Pauses, extra speed, the tone of questions and loudness are added every time,
# so changing them is quick and keeps the same take.

def is_cached(sentences, voice):
    return all(cache_path(sentence, part, voice).exists() for sentence in sentences for part in parts_of(sentence))


def parts_of(sentence):
    """The parts between commas and colons. Each is said by itself, because the models hardly stop there."""
    return [part for part in INSIDE_PAUSE.split(sentence) if re.search(r"\w", part)] or [sentence]


def cache_path(sentence, part, voice):
    if voice == "ten":
        if not VOICE.exists():
            raise MissingVoice("voice.wav is missing. Put a 6-10 second clip there, or run tools/new_voice.py.")
        key = [hashlib.sha256(VOICE.read_bytes()).hexdigest(), part]
        if climbs(sentence, part) != should_rise(part):
            key.append(climbs(sentence, part))
    else:
        language, speed = pace(sentence)
        key = ["as it came out", FAST_VOICE, language, min(speed, CLEAR_SPEED), part]
    return CACHE / f"{hashlib.sha256(json.dumps(key).encode()).hexdigest()}.wav"


def climbs(sentence, part):
    """If this part is the end of a question that has to rise."""
    return should_rise(sentence) and part == parts_of(sentence)[-1]


def speak(sentences, voice="fast", again=False):
    """One WAV with all the sentences. Each is made once and reused, unless a new take is asked for."""
    audio = []
    for sentence in sentences:
        sound, rate = make(sentence, voice, again)
        audio += [level(trim(sound, rate), rate), silence(sentence, rate)]
    buffer = io.BytesIO()
    sf.write(buffer, np.concatenate(audio[:-1]), rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def silence(text, rate):
    return np.zeros(int(rate * gap_after(text)), np.float32)


def gap_after(text):
    """Seconds of silence to add after a sentence or a part of it, on top of the margins already around it."""
    mark = LAST_MARK.search(text)
    if isinstance(text, LineEnd):
        pause = LINE_PAUSE
    elif not mark:
        pause = SHORT_PAUSE
    else:  # The Greek ";" is already "?" here, so a ";" that is left is English.
        pause = {",": COMMA_PAUSE, ":": COLON_PAUSE, "?": QUESTION_PAUSE, "!": EXCLAMATION_PAUSE,
                 "…": DOTS_PAUSE, "...": DOTS_PAUSE}.get(mark[1], PAUSE)
    return max(pause - 2 * MARGIN, 0)


def make(sentence, voice, again=False):
    """A sentence, put together from its parts."""
    parts, audio, speed = parts_of(sentence), [], pace(sentence)[1]
    for part in parts:
        sound, rate = say(sentence, part, voice, again)
        if voice == "fast" and speed > CLEAR_SPEED:
            sound = pitch.faster(sound, rate, speed / CLEAR_SPEED)
        audio += [trim(sound, rate) if len(parts) > 1 else sound, silence(part, rate)]
    audio = np.concatenate(audio[:-1])
    if should_rise(sentence):
        if voice == "fast":  # Supertonic never raises a Greek question by itself.
            audio = pitch.raise_ending(audio, rate, LIFT) if LIFT else audio
        elif pitch.rise(audio, rate) < 3.0:
            audio = pitch.raise_ending(audio, rate)
    return audio, rate


def say(sentence, part, voice, again=False):
    """One part as the model says it, from the saved audio when there is some."""
    global last_used
    path = cache_path(sentence, part, voice)
    if again or not path.exists():
        load(voice)
        CACHE.mkdir(exist_ok=True)
        unfinished = path.with_name(f"{path.stem}.{time.time_ns()}.part")
        audio, rate = say_ten(part, climbs(sentence, part)) if voice == "ten" else say_fast(part, *pace(sentence))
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


def say_fast(text, language, speed):
    engine = engines["fast"]
    audio, _ = engine.synthesize(text, voice_style=engine.get_voice_style(FAST_VOICE),
                                 speed=min(speed, CLEAR_SPEED), lang=language)
    return np.asarray(audio, dtype=np.float32).squeeze(), engine.sample_rate


def say_ten(text, climbing):
    """VoxCPM2 sometimes raises a question by itself, so it gets three tries."""
    engine = engines["ten"]
    rate = engine.tts_model.sample_rate

    def take():
        audio = engine.generate(text=text, inference_timesteps=10, reference_wav_path=str(VOICE))
        return np.asarray(audio, dtype=np.float32).squeeze()

    takes = [take()]
    while climbing and pitch.rise(takes[-1], rate) < 3.0 and len(takes) < 3:
        takes.append(take())
    return (max(takes, key=lambda audio: pitch.rise(audio, rate)) if climbing else takes[0]), rate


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
