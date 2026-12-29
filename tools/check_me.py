"""Records you reading recordings/benchmark.txt, then counts what Whisper gets wrong with and without terms.txt.

env/bin/python tools/check_me.py record      continues from the first sentence you have not recorded
env/bin/python tools/check_me.py record 7    records sentence 7 again
env/bin/python tools/check_me.py check       the server does not need to be running
"""
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from functools import lru_cache
from pathlib import Path
from unittest import mock

import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
import english  # noqa: E402
import stt  # noqa: E402
from check_listening import mistakes, plain  # noqa: E402

BENCHMARK, ME = ROOT / "recordings" / "benchmark.txt", ROOT / "recordings" / "me"
MICROPHONE = ("-f", "avfoundation", "-i", ":default")  # The one chosen in System Settings, Sound.
DASHED = re.compile(r"[A-Za-z]+(?:-[A-Za-z]+)+")
os.environ["PATH"] += ":/opt/homebrew/bin"  # ffmpeg, as in start.command


def sentences():
    if not BENCHMARK.exists():
        sys.exit("recordings/benchmark.txt is missing")
    return [line.strip() for line in BENCHMARK.read_text(encoding="utf-8").splitlines() if line.strip()]


def recording(number):
    return ME / f"{number:02}.wav"


# --- Recording ---

def next_missing(total):
    return next((n for n in range(1, total + 1) if not recording(n).exists()), None)


def capture(path):
    """Records until Enter. The file gets its real name only when it is complete."""
    unfinished = path.with_suffix(".part")
    ffmpeg = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", *MICROPHONE, "-ac", "1", "-ar", "16000",
                               "-flush_packets", "1", "-f", "wav", str(unfinished)],
                              stdin=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        # The microphone needs a moment to open, and words said before that would be lost.
        while ffmpeg.poll() is None and not (unfinished.exists() and unfinished.stat().st_size > 1000):
            time.sleep(0.02)
        if ffmpeg.poll() is None:
            input("   Speak now. Enter to stop. ")
            time.sleep(0.3)  # The end of the last word may still be on its way.
        _, error = ffmpeg.communicate("q" if ffmpeg.poll() is None else None)
        if ffmpeg.returncode:
            sys.exit(f"Could not record: {error.strip()}")
        audio, rate = sf.read(unfinished)
        unfinished.replace(path)
    finally:
        if ffmpeg.poll() is None:
            ffmpeg.kill()
            ffmpeg.wait()
        unfinished.unlink(missing_ok=True)
    print(f"   Saved {path.name}, {len(audio) / rate:.1f} seconds")
    if not len(audio) or abs(audio).max() < 0.01:
        print("   Almost silent! Is the right microphone chosen, and may this terminal use it?")


def record(number=None):
    texts, only = sentences(), number is not None
    if only and not 1 <= number <= len(texts):
        sys.exit(f"Choose a sentence from 1 to {len(texts)}")
    ME.mkdir(parents=True, exist_ok=True)
    number, last = number or next_missing(len(texts)), None
    while number:
        print(f"\n{number} of {len(texts)}\n\n   {texts[number - 1]}\n")
        again = f", r = sentence {last} again" if last else ""
        answer = input(f"   Enter = start{again}, q = quit: ").strip().lower()
        if answer == "q":
            return
        if answer == "r" and last:
            number, last = last, None
            continue
        if answer:
            continue
        capture(recording(number))
        if only:
            return
        number, last = next_missing(len(texts)), number
    print("\nAll recorded. To repeat one: tools/check_me.py record 7. To see the mistakes: tools/check_me.py check")


# --- Checking ---

@lru_cache(1)
def words():
    return json.loads((ROOT / "words.json").read_text(encoding="utf-8"))


def compare(said, heard):
    """mistakes(), with USB-C as one word however Whisper writes it, and with Greek spellings for every English word."""
    dashed = {}
    for word in set(DASHED.findall(said)):
        joined = word.replace("-", "")
        dashed[joined.lower()] = word.lower()
        heard = re.sub(rf"\b{word.replace('-', '[- ]?')}\b", joined, heard, flags=re.I)
        spoken = words().get(word.lower()) or english.in_greek(word)
        if spoken:
            heard = re.sub(rf"\b{spoken}\b", joined, heard, flags=re.I)
        said = said.replace(word, joined)
    spelling = {}
    for word in re.findall(r"[A-Za-z]+", said):
        greek = words().get(word.lower()) or english.in_greek(word)
        if greek:
            spelling[word.lower()] = "".join(plain(greek))
    found, total = mistakes(said, heard, spelling)
    return [f"{dashed.get(a, a)}{arrow}{b}" for a, arrow, b in (f.partition(" -> ") for f in found)], total


def lost(found):
    """The English words of the sentence that were not heard."""
    return [said for said, arrow, _ in (f.partition(" -> ") for f in found) if arrow and re.search("[a-z]", said)]


def hear(path, with_terms):
    """The server's own transcription. Without terms it reads an empty file, so terms.txt stays as it is."""
    with mock.patch.object(stt, "TERMS", stt.TERMS if with_terms else Path(os.devnull)):
        return stt.transcribe(str(path))["text"].strip()


def check():
    texts = sentences()
    ready = [n for n in range(1, len(texts) + 1) if recording(n).exists()]
    if not ready:
        sys.exit("Nothing recorded yet. Run: env/bin/python tools/check_me.py record")
    print(f"{len(ready)} of {len(texts)} sentences are recorded. Listening to each one twice...", flush=True)
    versions = {"no terms": False, "terms.txt": True}
    wrong, missed, total = Counter(), {name: Counter() for name in versions}, 0
    for n in ready:
        print(f"\n{n:02}  {texts[n - 1]}")
        for name, with_terms in versions.items():
            heard = hear(recording(n), with_terms)
            found, count = compare(texts[n - 1], heard)
            wrong[name] += len(found)
            missed[name].update(lost(found))
            print(f"    {name:9} {len(found):2} wrong: {', '.join(found) or 'nothing'}\n              {heard}", flush=True)
        total += count
    print("\nRESULT")
    for name in versions:
        print(f"{name:9} {wrong[name]:3} of {total} wrong ({100 * wrong[name] / total:.0f}%)")
    print("\nENGLISH WORDS LOST" + "".join(f"{name:>12}" for name in versions))
    for word, _ in sum(missed.values(), Counter()).most_common():
        print(f"{word:18}" + "".join(f"{missed[name][word]:12}" for name in versions))


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["check"]:
            check()
        elif sys.argv[1:2] == ["record"] and len(sys.argv) == 2:
            record()
        elif sys.argv[1:2] == ["record"] and len(sys.argv) == 3 and sys.argv[2].isdigit():
            record(int(sys.argv[2]))
        else:
            sys.exit(__doc__)
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. What you saved is still there.")
