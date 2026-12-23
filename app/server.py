"""Local voice API. Start it with start.command, then open http://127.0.0.1:8123

POST /speak       {"text": "...", "high_quality": false, "again": false}  ->  WAV audio
POST /transcribe  audio in the "file" field, optional "model" (large or turbo)  ->  {"text", "language", "segments"}
"""
import asyncio
import os
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

import stt
import tts

HERE = Path(__file__).resolve().parent
HOST, PORT = "127.0.0.1", 8123  # No password, so keep it reachable from this Mac only.
MAX_UPLOAD = 200 * 1024 * 1024

# Both models stay on one thread: they misbehave when requests jump between threads.
worker = ThreadPoolExecutor(1)


async def on_worker(fn, *args):
    return await asyncio.get_running_loop().run_in_executor(worker, fn, *args)


@asynccontextmanager
async def lifespan(app):
    print("Loading the voice...", flush=True)
    await on_worker(tts.load)
    print("Loading the transcription...", flush=True)
    await on_worker(stt.load)
    print(f"Ready: http://{HOST}:{PORT}", flush=True)
    yield


app = FastAPI(title="Voice API", lifespan=lifespan)


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    high_quality: bool = False
    again: bool = False  # Ignore the saved audio and make a new take.


@app.get("/")
def page():
    return FileResponse(HERE / "page.html")


def prepare(text):
    try:
        sentences, unknown = tts.prepare(text)
    except tts.WordsError as error:
        raise HTTPException(500, str(error)) from error
    if not sentences:
        raise HTTPException(422, "text is empty")
    return sentences, unknown


@app.post("/sentences")
def sentences(request: SpeakRequest):
    """The text cut into sentences, so a page can ask for them one by one and start playing early."""
    ready, unknown = prepare(request.text)
    return {"sentences": [{"text": s, "gap": tts.gap_after(s)} for s in ready], "unknown_words": unknown}


@app.post("/speak")
async def speak(request: SpeakRequest):
    started = time.time()
    sentences, unknown = prepare(request.text)
    from_cache = not request.again and tts.is_cached(sentences, request.high_quality)
    audio = await on_worker(tts.speak, sentences, request.high_quality, request.again)
    return Response(audio, media_type="audio/wav", headers={
        "X-Cached": str(from_cache).lower(),
        "X-Seconds": f"{time.time() - started:.1f}",
        "X-Unknown-Words": ",".join(unknown)[:2000],
    })


@app.post("/transcribe")
async def transcribe(file: UploadFile = File(), model: Literal["large", "turbo"] = Form("large")):
    handle, path = tempfile.mkstemp(suffix=Path(file.filename or "").suffix[:8])
    try:
        size = 0
        with os.fdopen(handle, "wb") as out:
            while chunk := await file.read(1 << 20):
                size += len(chunk)
                if size > MAX_UPLOAD:
                    raise HTTPException(413, "file is over 200 MB")
                out.write(chunk)
        if not size:
            raise HTTPException(422, "file is empty")
        try:
            return await on_worker(stt.transcribe, path, model)
        except RuntimeError as error:
            raise HTTPException(422, "could not read this audio file") from error
    finally:
        os.unlink(path)


if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT)
