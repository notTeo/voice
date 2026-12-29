"""Local voice API. Start it with start.command, then open http://127.0.0.1:8123

POST /speak       {"text": "...", "voice": "fast", "again": false}  ->  WAV audio
GET, PUT /settings  how the voice sounds: pauses, speed and the rest
POST /transcribe  audio in the "file" field, optional "model" (large or turbo)  ->  {"text", "language", "segments"}
"""
import asyncio
import json
import os
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field

import phone
import stt
import tts

HERE = Path(__file__).resolve().parent
HOST, PORT = "127.0.0.1", 8123  # Only this Mac. Other devices come in through phone.py, with a password.
PHONE = "--phone" in sys.argv[1:]
MAX_UPLOAD = 200 * 1024 * 1024
SETTINGS = HERE.parent / "settings.json"  # Written by the "Edit voice" panel. Delete it to go back to the values in tts.py.
IDLE = 5 * 60  # Seconds without use before a model leaves the memory.

# Both models stay on one thread: they misbehave when requests jump between threads.
worker = ThreadPoolExecutor(1)


async def on_worker(fn, *args):
    return await asyncio.get_running_loop().run_in_executor(worker, fn, *args)


def unload_idle():
    now = time.time()
    if tts.engines and now - tts.last_used > IDLE:
        tts.unload()
        print("Voice asleep, memory freed", flush=True)
    if stt.loaded and now - stt.last_used > IDLE:
        stt.unload()
        print("Transcription asleep, memory freed", flush=True)


async def housekeeping():
    while True:
        await asyncio.sleep(min(IDLE, 30))
        await on_worker(unload_idle)


@asynccontextmanager
async def lifespan(app):
    load_settings()
    task = asyncio.create_task(housekeeping())
    print(f"Ready: http://{HOST}:{PORT}", flush=True)
    yield
    task.cancel()


app = FastAPI(title="Voice API", lifespan=lifespan)


@app.middleware("http")
async def ask_for_password(request: Request, call_next):
    if phone.allowed(request.client.host if request.client else "", request.headers.get("authorization")):
        return await call_next(request)
    return Response("Password needed", 401, {"WWW-Authenticate": 'Basic realm="Voice", charset="UTF-8"'})


# Stops websites from reaching the server through a made-up address.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"] + ([phone.name()] if PHONE else []))


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    voice: Literal["fast", "ten"] = "fast"
    again: bool = False  # Ignore the saved audio and make a new take.


Pause = Annotated[float, Field(ge=0, le=3)]
Speed = Annotated[float, Field(ge=0.7, le=2)]


class Settings(BaseModel):
    """The names are those of tts.TUNABLE. Whatever is left out stays as it is."""
    model_config = ConfigDict(extra="forbid")
    voice: Literal["M1", "M2", "M3", "M4", "M5", "F1", "F2", "F3", "F4", "F5"] = None
    greek_speed: Speed = None
    english_speed: Speed = None
    loudness: Annotated[float, Field(ge=-30, le=-8)] = None
    lift: Annotated[float, Field(ge=0, le=10)] = None
    comma: Pause = None
    stop: Pause = None
    dots: Pause = None
    colon: Pause = None
    question: Pause = None
    exclamation: Pause = None
    line: Pause = None


FACTORY = tts.tuned()


def load_settings():
    if SETTINGS.exists():
        try:
            tts.tune(Settings.model_validate_json(SETTINGS.read_bytes()).model_dump(exclude_unset=True))
        except ValueError as error:
            print(f"settings.json has a mistake, so it was left out: {error}", flush=True)


class ListenRequest(BaseModel):
    drafts: bool = True  # Also load the fast model that writes the live drafts.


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
    try:
        from_cache = not request.again and tts.is_cached(sentences, request.voice)
        audio = await on_worker(tts.speak, sentences, request.voice, request.again)
    except tts.MissingVoice as error:
        raise HTTPException(500, str(error)) from error
    return Response(audio, media_type="audio/wav", headers={
        "X-Cached": str(from_cache).lower(),
        "X-Seconds": f"{time.time() - started:.1f}",
        "X-Unknown-Words": ",".join(unknown)[:2000],
    })


@app.get("/settings")
def settings():
    return {"now": tts.tuned(), "factory": FACTORY}


@app.put("/settings")
async def change_settings(request: Settings):
    """Changes the voice for everyone who uses the server, and remembers it."""
    # On the worker, so a sentence is never made with half of the old settings and half of the new.
    await on_worker(tts.tune, request.model_dump(exclude_unset=True))
    changed = {name: value for name, value in tts.tuned().items() if value != FACTORY[name]}
    unfinished = SETTINGS.with_suffix(".part")
    unfinished.write_text(json.dumps(changed, indent=2) + "\n", encoding="utf-8")
    unfinished.replace(SETTINGS)
    return settings()


@app.post("/listen")
async def listen(request: ListenRequest = ListenRequest()):
    """Loads the transcription ahead of time, when recording starts."""
    await on_worker(stt.load, *(["turbo", "large"] if request.drafts else ["large"]))
    return {"ready": True}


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


async def serve_both():
    """The usual address for this Mac, and a second one for the phone. Both share the same models."""
    host = phone.name()
    cert, key = phone.certificate(host)
    print(f"\nOn your phone, on the same Wi-Fi:  https://{host}:{phone.PORT}\n"
          f"Username: voice\nPassword: {phone.password()}\n", flush=True)
    await asyncio.gather(
        uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORT)).serve(),
        uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=phone.PORT, lifespan="off", proxy_headers=False,
                                      ssl_certfile=cert, ssl_keyfile=key)).serve())


if __name__ == "__main__":
    if PHONE:
        asyncio.run(serve_both())
    else:
        uvicorn.run(app, host=HOST, port=PORT)
