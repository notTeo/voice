# Voice

How on earth does Claude understand me so well, when I talk half in English (very average) and half in Greek (my mother tongue)? And how do I make the same thing myself, for free?

So, somehow, more than three hours went by, and this is what I've managed.

At first I tried to train my own. Halfway through I found out that something like it already existed. So I took that model and played with it, round and round, and that's pretty much how it went.

## What it does

It runs on my Mac, with no paid API.

- **It talks.** I give it text, and a man who doesn't exist reads it out. I described him, listened to eleven tries, and kept number ten.
- **It listens.** I talk, and it writes while I'm talking, Greek and English mixed.

## What the round and round was

- English words sounded wrong in the middle of Greek, so now they're spelled in Greek letters. "Deadline" is "ντέντλαϊν". That's the whole trick.
- He couldn't ask a question. "Έφαγες;" sounded like he was informing me that I ate. It's better now. Not perfect.
- He was too quiet, then too rushed between sentences. Fixed.
- I named the folder "Τools" with a Greek T and broke everything.

## To be honest

- I didn't train anything. The talking is [VoxCPM2](https://github.com/OpenBMB/VoxCPM) and the listening is [Whisper](https://github.com/openai/whisper).
- Claude wrote the code. I ran it, listened, complained and decided.
- He's slow: ten seconds of speech takes almost half a minute to make.
- I've only tested the listening on his voice, not on mine. It got 1 word wrong out of 58, and 5 when I added noise.
- It's not as good as Claude. But it's free, and it's mine.

## Start

Double-click `start.command` and wait for `Ready`. Test page: http://127.0.0.1:8123

## Use it from a project

```bash
curl http://127.0.0.1:8123/speak -H "Content-Type: application/json" \
  -d '{"text":"Το meeting είναι αύριο."}' -o voice.wav

curl http://127.0.0.1:8123/transcribe -F file=@recording.m4a
```

Transcribing uses the large Whisper model. Add `-F model=turbo` for the faster one.

Add `"high_quality": true` to `/speak` for a slower, slightly cleaner result, or `"again": true` when a saved sentence came out badly.

## Files

| Yours to change | What it is |
|---|---|
| `voice.wav` | **The voice. Back it up: it cannot be made again.** |
| `words.json` | How to say English words, in Greek letters |
| `terms.txt` | Names and terms the transcription should recognise |

| The rest | What it is |
|---|---|
| `start.command` | Starts everything |
| `app/` | The program: the API, speaking, questions, transcribing, the test page |
| `tools/new_voice.py` | Makes a new voice from a description |
| `tools/check_listening.py` | Scores both transcription models |
| `cache/`, `recordings/`, `voices/` | Made by the program. Not on GitHub |
| `unknown_words.txt` | English words it met that are not in `words.json` |

Changes to `words.json` and `terms.txt` work straight away. Everything else needs a restart.

## Good to know

- New sentences take about 3 times longer than their length. Repeated ones are instant.
- Write numbers as words.
- On the test page he starts talking when the first sentence is ready, so there can be gaps while he makes the next one.
- When you record, grey text is a quick draft from the small model. The large model replaces it when you pause.
- It uses about 15 GB of memory, because the voice and both transcription models stay loaded.
- `PAUSE` and `LOUDNESS` are at the top of `app/tts.py`. Changing them does not make sentences again.
- There is no password. Do not open it to the internet as it is.

## Install on another Mac (Apple Silicon, 24 GB memory recommended)

Copy the folder without `env`, then:

```bash
brew install python@3.11 ffmpeg
python3.11 -m venv env
env/bin/pip install -r requirements.txt
```

The models (about 10 GB) download the first time they are used.

## Thanks to

- [VoxCPM2](https://github.com/OpenBMB/VoxCPM), which does the talking (Apache 2.0)
- [Whisper](https://github.com/openai/whisper), through [mlx-whisper](https://pypi.org/project/mlx-whisper/), which does the listening
- [Praat](https://www.praat.org), through [Parselmouth](https://github.com/YannickJadoul/Parselmouth), which hears when a question isn't one
- [STOMA](https://github.com/aangelakis/STOMA), the Greek recordings that got me here, even though none of them are in the final voice
