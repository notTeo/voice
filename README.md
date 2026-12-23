# Voice

Greek and English, mixed the way Greeks actually talk. It reads text out loud and writes down what you say, on your own Mac, for free.

- **It talks.** Give it "Το meeting άλλαξε, στείλε μου το report" and it reads it without falling apart.
- **It listens.** You talk, it writes, word by word or all at once.
- **It's an API**, so every project can use it. No account, no paid service, and your voice stays on your Mac.

## How this happened

How on earth does Claude understand me so well, when I talk half in English (very average) and half in Greek (my mother tongue)? And how do I make the same thing myself, for free?

At first I tried to train my own. Halfway through I found out that something like it already existed. So I took that model and played with it, round and round, for hours. That's pretty much how it went:

- English words sounded wrong in the middle of Greek, so now they're spelled in Greek letters. "Deadline" is "ντέντλαϊν". That's the whole trick. A pronunciation dictionary does it for about 125,000 words.
- He couldn't ask a question. "Έφαγες;" sounded like he was informing me that I ate. So now the end of the question is lifted by force. Not perfect, but he asks.
- I invented a man. I described him, listened to eleven tries, and kept number ten. He needed 10 GB of memory and almost half a minute to say ten seconds.
- So I asked why we can't just use a tiny fast one with the same rules on top. Turns out we can. Number ten is still in here, but he lost the job.
- I named the folder "Τools" with a Greek T and broke everything.

## To be honest

- I didn't train anything. The talking is [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) and the listening is [Whisper](https://github.com/openai/whisper). What's in here is the rules that make them behave in Greek, and the server around them.
- Claude wrote the code. I ran it, listened, complained and decided.
- He says English words with a Greek accent. I tried three other ways and this one still sounded best.
- I've only tested the listening on computer voices, not on a real person. Not even me. It got 70 of 73 words right in a mixed Greek and English text, and it missed a question mark.
- It's not as good as Claude. But it's free.

## Install

You need a Mac with Apple Silicon and [Homebrew](https://brew.sh). I've only run it on one with 24 GB of memory.

```bash
git clone https://github.com/notTeo/voice.git
cd voice
brew install python@3.11 ffmpeg
python3.11 -m venv env
env/bin/pip install -r requirements.txt
```

The models, about 5 GB, download the first time you use them.

## Start

Double-click `start.command` and wait for `Ready`. Then open http://127.0.0.1:8123 to try it.

## Use it from a project

```bash
curl http://127.0.0.1:8123/speak -H "Content-Type: application/json" \
  -d '{"text":"Το meeting είναι αύριο."}' -o voice.wav

curl http://127.0.0.1:8123/transcribe -F file=@recording.m4a
```

| Option | What it does |
|---|---|
| `/speak` with `"again": true` | Makes a sentence again, when the saved one came out badly |
| `/speak` with `"voice": "ten"` | Uses number ten |
| `/transcribe` with `-F model=turbo` | Uses the smaller Whisper: faster, a few more mistakes |

## Make it yours

| Change this | To get this |
|---|---|
| `words.json` | How to say an English word, in Greek letters. Only for the ones he gets wrong by himself |
| `terms.txt` | Names and terms the transcription should recognise |
| `FAST_VOICE` in `app/tts.py` | Another man or woman. `tools/try_voices.py` plays all ten |
| `GREEK_SPEED`, `ENGLISH_SPEED`, `PAUSE`, `LOUDNESS` in `app/tts.py` | How he talks |
| `IDLE` in `app/server.py` | How long the models wait before they leave the memory |

The first two work straight away. The rest need a restart.

English words he could not spell by himself are collected in `unknown_words.txt`.

## Good to know

- Measured on a MacBook Pro M5: 20 seconds of speech in 4.3 seconds, with 0.6 GB of memory. Repeated sentences are instant.
- Listening takes about 5 GB of memory while you use it, or about 3 GB on "all at once". Those are estimates from the size of the models.
- Write numbers as words.
- Word by word lives on the test page. The API answers when the whole text is ready.
- There is no password, and it only answers this Mac. Do not open it to the internet as it is.

## Number ten

He needs his own packages, another 5 GB of download and about 10 GB of memory:

```bash
env/bin/pip install -r requirements-ten.txt
```

He lives in `voice.wav`. Don't like him? `tools/new_voice.py` invents someone else from a description.

## Thanks to

- [Supertonic 3](https://huggingface.co/Supertone/supertonic-3), the voice
- [Whisper](https://github.com/openai/whisper), through [mlx-whisper](https://pypi.org/project/mlx-whisper/), which does the listening
- [VoxCPM2](https://github.com/OpenBMB/VoxCPM), which is number ten
- [Praat](https://www.praat.org), through [Parselmouth](https://github.com/YannickJadoul/Parselmouth), which lifts the questions
- [CMU Pronouncing Dictionary](https://github.com/cmusphinx/cmudict), which knows how English words sound
- [STOMA](https://github.com/aangelakis/STOMA), the Greek recordings that got me here, even though none of them are in the final voice

## Licence

My code is [MIT](LICENSE). The parts it uses have their own: the Supertonic 3 model is OpenRAIL-M, which has rules on what you may use it for, Parselmouth is GPL-3, and the dictionary's licence is in `app/cmudict-LICENSE.txt`.
