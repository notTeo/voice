"""Speech to text: Whisper on Apple's MLX."""
import gc
import time
from pathlib import Path

TERMS = Path(__file__).resolve().parent.parent / "terms.txt"
MODELS = {
    "large": "mlx-community/whisper-large-v3-mlx",     # Slower, usually more accurate.
    "turbo": "mlx-community/whisper-large-v3-turbo",  # Faster. Writes the live drafts.
}
loaded = {}
last_used = 0.0


def load(*names):
    """Keeps the models in use in memory. mlx-whisper holds only one, and would reload at every switch."""
    global last_used
    last_used = time.time()
    import mlx.core as mx
    from mlx_whisper.load_models import load_model
    for name in names:
        if name not in loaded:
            loaded[name] = load_model(MODELS[name], dtype=mx.float16)


def unload():
    from mlx_whisper.transcribe import ModelHolder
    ModelHolder.model = ModelHolder.model_path = None
    loaded.clear()
    gc.collect()
    import mlx.core as mx
    mx.clear_cache()


def transcribe(path, model="large"):
    global last_used
    import mlx_whisper
    from mlx_whisper.transcribe import ModelHolder
    load(model)
    ModelHolder.model, ModelHolder.model_path = loaded[model], MODELS[model]
    terms = " ".join(TERMS.read_text(encoding="utf-8").split()) if TERMS.exists() else ""

    def run(**options):
        return mlx_whisper.transcribe(path, path_or_hf_repo=MODELS[model], initial_prompt=terms or None,
                                      condition_on_previous_text=False, **options)
    result = run()
    if result.get("language") not in ("el", "en"):  # Short clips can be mistaken for another language.
        result = run(language="el")
    last_used = time.time()
    return {
        "text": result["text"].strip(),
        "language": result.get("language"),
        "segments": [{"start": round(float(s["start"]), 2), "end": round(float(s["end"]), 2), "text": s["text"].strip()}
                     for s in result["segments"]],
    }
