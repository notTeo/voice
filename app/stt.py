"""Speech to text: Whisper on Apple's MLX."""
from pathlib import Path

TERMS = Path(__file__).resolve().parent.parent / "terms.txt"
MODELS = {
    "large": "mlx-community/whisper-large-v3-mlx",     # Slower, usually more accurate.
    "turbo": "mlx-community/whisper-large-v3-turbo",  # Faster.
}


def transcribe(path, model="large"):
    import mlx_whisper
    terms = " ".join(TERMS.read_text(encoding="utf-8").split()) if TERMS.exists() else ""
    result = mlx_whisper.transcribe(path, path_or_hf_repo=MODELS[model], initial_prompt=terms or None,
                                    condition_on_previous_text=False)
    return {
        "text": result["text"].strip(),
        "language": result.get("language"),
        "segments": [{"start": round(float(s["start"]), 2), "end": round(float(s["end"]), 2), "text": s["text"].strip()}
                     for s in result["segments"]],
    }
