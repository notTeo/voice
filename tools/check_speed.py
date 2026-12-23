"""Measures the memory and speed of a voice on this Mac, using the server's own code.

env/bin/python tools/check_speed.py        the fast voice
env/bin/python tools/check_speed.py ten    number ten
"""
import io
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import tts  # noqa: E402

TEXT = ("Καλημέρα Νίκο. Το meeting με τον supplier μεταφέρθηκε για την Παρασκευή το πρωί. "
        "Hey Nick, the report is ready and I sent it to the team. "
        "Ο customer έκανε review στο feature και θέλει refund μέχρι το weekend. "
        "Θέλεις να στείλω το report στον manager; Πότε μπορείς να το δεις;")


def memory():
    """GB this program holds right now."""
    return int(subprocess.run(["ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True).stdout) / 1024 ** 2


def main():
    voice = "ten" if "ten" in sys.argv[1:] else "fast"
    print(f"Memory before:         {memory():.1f} GB", flush=True)
    started = time.time()
    tts.load(voice)
    print(f"Waking up:             {time.time() - started:.1f} seconds", flush=True)
    sentences = tts.prepare(TEXT)[0]
    started = time.time()
    tts.speak(sentences[:1], voice, again=True)
    print(f"First short sentence:  {time.time() - started:.1f} seconds", flush=True)
    started = time.time()
    audio = tts.speak(sentences, voice, again=True)
    took, info = time.time() - started, sf.info(io.BytesIO(audio))
    print(f"Whole text:            {info.duration:.0f} seconds of speech in {took:.1f} seconds ({info.duration / took:.1f}x real time)")
    print(f"Memory while awake:    {memory():.1f} GB")
    tts.unload()
    print(f"Memory after sleeping: {memory():.1f} GB")
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 ** (3 if sys.platform == "darwin" else 2)
    print(f"Highest memory:        {peak:.1f} GB")
    path = ROOT / "recordings" / f"speed_{voice}.wav"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(audio)
    print(f"Saved {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
