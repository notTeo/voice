"""Plays the same text in every ready voice, five men and five women. Put your favourite in FAST_VOICE, in app/tts.py.

env/bin/python tools/try_voices.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import tts  # noqa: E402

TEXT = ("Καλημέρα! Το ραντεβού σου μεταφέρθηκε για την Παρασκευή το πρωί. "
        "Hey, your meeting moved to Friday. Do you want me to tell the team? "
        "Ο customer έκανε review στο feature και θέλει refund μέχρι το weekend. Να του απαντήσω;")

out = ROOT / "recordings" / "voices"
out.mkdir(parents=True, exist_ok=True)
sentences = tts.prepare(TEXT)[0]
print("The first time downloads about 400 MB.", flush=True)
for name in ("M1", "M2", "M3", "M4", "M5", "F1", "F2", "F3", "F4", "F5"):
    tts.FAST_VOICE = name
    (out / f"{name}.wav").write_bytes(tts.speak(sentences))
    print(f"recordings/voices/{name}.wav", flush=True)
