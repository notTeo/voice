# Voice

A Greek voice that lives on my Mac. It talks, it listens, and nobody sends me a bill.

## How this happened

So, two days before Christmas, I was listening to Claude speak Greek and I thought: I want that. Not to use it. To have it. Mine, on my laptop, free, in all my projects.

The first answer I got was no. Not at that level, not for free. Fair enough. I decided I'd train my own.

**Kaggle.** I found STOMA, about 23 hours of proper Greek studio recordings. Perfect. I got a notebook ready, opened Kaggle, picked a GPU, pressed run, and got a wall of red. The download links were dead. 404, all of them.

While looking for where the files had gone, it turned out they were on Hugging Face the whole time. It also turned out someone had already trained a model called VoxCPM2 on them. So the thing I was about to spend days on already existed. I closed Kaggle. I have trained exactly nothing.

**The first words.** I installed it on my Mac and it crashed, because my PyTorch was too new. Went back a few versions, and it spoke. Real Greek, on my laptop.

The English words sounded off, though. The fix was almost stupid: write them in Greek. "Deadline" became "ντέντλαϊν" and suddenly it was fine. That's all `words.json` is.

**The voice.** It was a woman. Nice voice, not what I wanted. I tried copying three men from the same recordings. One was okay. None of them drove me crazy.

Then I found out you can just describe a voice. So I asked for a butler, a Jarvis type, but human. Late twenties, some colour in it, not too deep, not too posh. Number 10 was the one. He isn't a real person. He's a sentence I typed.

**The questions.** He couldn't ask one. "Έφαγες;" came out like he was informing me that I had eaten.

First suspect: the Greek question mark, which looks like a semicolon, so the model reads it as a pause. Fixing that helped a bit. Then the code started measuring the pitch and bending the ending upwards. That made the yes/no questions passable and completely ruined the "πού" ones, because in Greek those don't go up at the end. The best version turned out to be the one where we left him alone. So now the code only steps in for yes/no questions, and only when he gets them wrong.

**And then** I moved the folder, everything broke, and it turned out I had named it "Τools" with a Greek T.

## The honest part

- **I didn't train a model.** I put together other people's work and picked a voice.
- **I didn't write this code by hand.** Claude wrote it. I ran it, listened, complained, and chose.
- **It's slow.** Ten seconds of speech takes almost half a minute to make. Fine for messages, useless for a conversation.
- **Yes/no questions are still the weak spot.** Sometimes he nails it, sometimes you can hear the fix.
- **It's not as good as the voice that started all this.** It's good enough, and it's mine.
- **I haven't properly tested the listening half yet.** It's there, but I can't tell you how well it understands me.

## Start

Double-click `start.command` and wait for `Ready`. Test page: http://127.0.0.1:8123

## Use it from a project

```bash
curl http://127.0.0.1:8123/speak -H "Content-Type: application/json" \
  -d '{"text":"Το meeting είναι αύριο."}' -o voice.wav

curl http://127.0.0.1:8123/transcribe -F file=@recording.m4a
```

Add `"high_quality": true` to `/speak` for a slower, slightly cleaner result.

## Files

| File | What it is |
|---|---|
| `voice.wav` | **The voice. Back it up: it cannot be made again.** |
| `words.json` | How to say English words, in Greek letters |
| `unknown_words.txt` | English words it met that are not in `words.json` |
| `terms.txt` | Names and terms the transcription should recognise |
| `cache/` | Sentences already made. Safe to delete |
| `server.py` | The API |
| `tts.py`, `pitch.py` | Speaking, and fixing the tone of questions |
| `stt.py` | Transcribing |
| `page.html` | The test page |
| `new_voice.py` | Makes a new voice from a description |

Changes to `words.json` and `terms.txt` work straight away. Everything else needs a restart.

## Good to know

- New sentences take about 3 times longer than their length. Repeated ones are instant.
- Write numbers as words.
- There is no password. Do not open it to the internet as it is.

## Install on another Mac (Apple Silicon, 24 GB memory recommended)

Copy the folder without `env`, then:

```bash
brew install python@3.11 ffmpeg
python3.11 -m venv env
env/bin/pip install -r requirements.txt
```

The models (about 6.6 GB) download the first time they are used.

## Thanks to

- [VoxCPM2](https://github.com/OpenBMB/VoxCPM), which does the talking (Apache 2.0)
- [Whisper](https://github.com/openai/whisper), through [mlx-whisper](https://pypi.org/project/mlx-whisper/), which does the listening
- [Praat](https://www.praat.org), through [Parselmouth](https://github.com/YannickJadoul/Parselmouth), which hears when a question isn't one
- [STOMA](https://github.com/aangelakis/STOMA), the Greek recordings that got me here, even though none of them are in the final voice
