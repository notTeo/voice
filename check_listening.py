"""Has the voice read a text, then counts what Whisper gets wrong, clean and with noise.

Start the server first, then: env/bin/python check_listening.py
"""
import difflib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = "http://127.0.0.1:8123"
TEXT = ("Καλημέρα! Το meeting με τον supplier πήγε πολύ καλά, αλλά το deadline άλλαξε. Πότε μπορείς να μου στείλεις "
        "το report; Θέλω να το δω πριν το call, γιατί έχουμε ένα bug στο login και το team περιμένει update. Έφαγες; "
        "Ωραία, πάμε! Στείλε μου ένα email με το feedback σου, και μην ξεχάσεις το budget. Τέλεια, τα λέμε αύριο!")
# Muffled voice with background rumble, closer to a wearable than a studio.
NOISE = ("anoisesrc=color=brown:amplitude=0.15:r=48000[n];[0:a]volume=0.35,lowpass=f=3500[v];"
         "[v][n]amix=inputs=2:duration=first:normalize=0")


def run(*command):
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"{command[0]} failed: {done.stderr.strip() or 'is the server running?'}")
    return done.stdout


def plain(text):
    text = unicodedata.normalize("NFD", text.lower())
    return re.findall(r"\w+", "".join(c for c in text if not unicodedata.combining(c)).replace("ς", "σ"))


def mistakes(said, heard, spelling):
    """Word-by-word differences. An English word written in Greek letters counts as correct."""
    def same(a, b):
        greek = spelling.get(a)
        # Short words must match almost exactly: "τι" is not "team".
        needed = 0.9 if len(greek or "") <= 4 else 0.7
        return a == b or bool(greek) and difflib.SequenceMatcher(None, greek, b).ratio() >= needed
    a, b = plain(said), plain(heard)
    cost = [[i + j if not i * j else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost[i][j] = min(cost[i - 1][j] + 1, cost[i][j - 1] + 1, cost[i - 1][j - 1] + (not same(a[i - 1], b[j - 1])))
    found, i, j = [], len(a), len(b)
    while i or j:
        if i and j and cost[i][j] == cost[i - 1][j - 1] + (not same(a[i - 1], b[j - 1])):
            i, j = i - 1, j - 1
            if not same(a[i], b[j]):
                found.append(f"{a[i]} -> {b[j]}")
        elif i and cost[i][j] == cost[i - 1][j] + 1:
            i -= 1
            found.append(f"{a[i]} -> (missing)")
        else:
            j -= 1
            found.append(f"(extra) {b[j]}")
    return found[::-1], len(a)


def main():
    spelling = {k: "".join(plain(v)) for k, v in json.loads((HERE / "words.json").read_text(encoding="utf-8")).items()}
    clean, noisy = HERE / "test.wav", HERE / "noisy.wav"
    print("He is reading the text. The first time takes a minute or two...", flush=True)
    run("curl", "-sSf", f"{API}/speak", "-H", "Content-Type: application/json", "-o", str(clean),
        "-d", json.dumps({"text": TEXT}))
    run("ffmpeg", "-y", "-loglevel", "error", "-i", str(clean), "-filter_complex", NOISE, str(noisy))
    for name, path in (("CLEAN", clean), ("NOISY", noisy)):
        heard = json.loads(run("curl", "-sSf", f"{API}/transcribe", "-F", f"file=@{path}"))["text"]
        wrong, total = mistakes(TEXT, heard, spelling)
        print(f"\n{name}: {len(wrong)} mistakes in {total} words ({100 * len(wrong) / total:.0f}%)\n{heard}")
        for line in wrong:
            print("  ", line)


if __name__ == "__main__":
    main()
