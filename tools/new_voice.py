"""Make a new number ten from a description (English works best), then choose one.

Needs requirements-ten.txt.

env/bin/python tools/new_voice.py "A man in his late twenties, warm, dry wit"   makes 4 takes in voices/
env/bin/python tools/new_voice.py use 3                                         makes take 3 the voice
"""
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VOICE, TAKES = ROOT / "voice.wav", ROOT / "voices"
TEXT = "Καλημέρα! Το ραντεβού σου είναι αύριο το πρωί. Θέλεις να το αλλάξουμε?"


def use(number):
    take = TAKES / f"{number}.wav"
    if not take.exists():
        sys.exit(f"voices/{number}.wav does not exist")
    if VOICE.exists():  # A designed voice cannot be made again, so never lose the old one.
        shutil.copy2(VOICE, TAKES / f"before-{time.strftime('%Y%m%d-%H%M%S')}.wav")
    shutil.copy2(take, VOICE)
    print(f"Voice {number} is set. Restart the server.")


def make(description):
    import soundfile as sf
    from voxcpm import VoxCPM
    TAKES.mkdir(exist_ok=True)
    last = max((int(p.stem) for p in TAKES.glob("*.wav") if p.stem.isdigit()), default=0)
    model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False, optimize=False)
    for number in range(last + 1, last + 5):
        audio = model.generate(text=f"({description.strip('()')}){TEXT}", inference_timesteps=25)
        sf.write(TAKES / f"{number}.wav", audio, model.tts_model.sample_rate)
        print(f"voices/{number}.wav", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "use":
        use(sys.argv[2])
    elif len(sys.argv) == 2:
        make(sys.argv[1])
    else:
        sys.exit(__doc__)
