"""Hear a small, fast voice engine with the same text rules as the server. Makes one file per voice.

env/bin/pip install supertonic
env/bin/python tools/try_small.py
"""
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from supertonic import TTS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import tts  # noqa: E402  The server's own rules. This does not load the big model.

OUT = ROOT / "recordings" / "small"
TEXTS = [
    ("el", "Καλημέρα Νίκο. Το ραντεβού σου μεταφέρθηκε για την Παρασκευή το πρωί."),
    ("en", "Hey Nick, your meeting moved to Friday. Do you want me to tell the team?"),
    ("el", "Ο customer έκανε review στο feature και θέλει refund μέχρι το weekend."),
    ("el", "Έφαγες; Πότε μπορείς να μου στείλεις το report;"),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    words = json.loads(tts.WORDS.read_text(encoding="utf-8"))
    print("Loading. The first time downloads about 400 MB...", flush=True)
    engine = TTS(auto_download=True)
    engine.synthesize("Γεια.", voice_style=engine.get_voice_style("M1"), lang="el")  # Warm up before timing.
    for name in ("M1", "M2", "M3", "M4", "M5"):
        style, parts, started = engine.get_voice_style(name), [], time.time()
        for language, text in TEXTS:
            for sentence in tts.split(text):
                audio, _ = engine.synthesize(tts.respell(sentence, words)[0], voice_style=style, lang=language, speed=1.0)
                audio = np.asarray(audio, dtype=np.float32).squeeze()
                rate = engine.sample_rate
                parts += [tts.level(tts.trim(audio, rate), rate), np.zeros(int(rate * tts.gap_after(sentence)), np.float32)]
        took, sound = time.time() - started, np.concatenate(parts)
        sf.write(OUT / f"{name}.wav", sound, rate)
        speech = len(sound) / rate
        print(f"{name}.wav  {speech:.0f} seconds of speech made in {took:.1f} seconds", flush=True)
    print(f"Memory: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 ** (3 if sys.platform == 'darwin' else 2):.1f} GB at most")


if __name__ == "__main__":
    main()
