# Voice

A man who doesn't exist, living on my Mac, speaking Greek.

You send him text and he says it. You send him audio and he writes down what you said. No paid API. The speaking is done by an open model called VoxCPM2, the listening by Whisper. What this repo adds is his voice, a list that stops him tripping over English words, a fix for the way he asks questions, and a server so other projects can use him.

## How this happened

I wanted this story to start with "so, one evening". It was 11:24 on a Wednesday morning.

**I liked a voice.** Claude's, speaking Greek and English. So I asked if I could have one like it: mine, on my laptop, good, and without paying. I was told that's not how it works. I asked again in Greek. It's not how it works in Greek either.

**So I'd train my own.** For that you need hours of someone talking, and I asked where I could find fifty of them for free. The answer was STOMA: about 23 hours of studio Greek, made for exactly this. Claude built me a training notebook, found three traps in the training tool and fixed them all. Beautiful work. Remember it, because it never trained anything.

**Kaggle.** I ran the cells one by one and got a wall of red. Claude had given me the download links without checking them. All 404. The recordings were on Hugging Face, and so was a newer model that somebody had already trained on them. My whole plan was available as a download. I closed Kaggle.

**He speaks.** Actually, first he crashed, because my PyTorch was too new. One downgrade later, a voice said something in Greek about a meeting and a deadline. I compared normal quality, high quality, and one where "deadline" was spelled "ντέντλαϊν". The spelling won. The most advanced technology in this repo is a list of English words written wrong on purpose.

**He was a woman.** Good voice, wrong butler. There were three men I could copy, so I ran the script, saw nothing for twelve seconds, decided it was dead and killed it. It was working. I ran it again, picked the best of the three, and wasn't crazy about him.

**The butler.** Turns out you can describe a voice and the model invents one. I ordered a Jarvis type, but human, with some colour, not posh, not too much bass. Then I made him younger. Eleven strangers introduced themselves and I hired number 10. I asked for him a bit louder and declared the project finished.

**The project was not finished.** He couldn't ask a question. "Έφαγες;" means "did you eat?" and he said it like a police report.

1. The Greek question mark looks like a semicolon, so maybe he was reading it as a pause. We swapped it. One question out of three improved.
2. So the code started measuring his pitch and, if he still sounded flat, bending the end of the sentence upwards by force. Two questions became almost okay. Two became awful. One of those was "πού θα πάμε;", which in Greek isn't supposed to go up at the end. We had built a machine that made him worse, automatically.
3. Then nine more files, three recipes. The winner was the one where nobody touched him.

The machine still exists. It's only allowed near yes/no questions, and only when he gets them wrong.

**I asked about stealing.** Could we just clone a nice ElevenLabs voice? No. Those belong to people.

**The folder.** I moved everything to a new folder and broke it. Then we found out I had named the folder "Τools" with a Greek T. It looks perfect. You cannot type it.

**The end.** Two and a half hours after I liked a voice, it was on GitHub. Then I read this README and had to ask what we had actually made.

## The honest part

- **I didn't train a model.** The hard parts are other people's work.
- **Claude wrote the code, and most of this page.** I ran it, listened, complained, and chose.
- **He's slow.** Ten seconds of speech takes almost half a minute to make. Fine for messages, useless for a conversation.
- **Yes/no questions are still his weak spot.** Sometimes he gets it, sometimes you can hear the machine.
- **Two things I haven't properly tested:** full English sentences, and how well he understands me when I talk.
- **He's not as good as the voice that started all this.** He's free, though, and he works for me.

'''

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
- `PAUSE` and `LOUDNESS` are at the top of `app/tts.py`. Changing them does not make sentences again.
- There is no password. Do not open it to the internet as it is.

## Install on another Mac (Apple Silicon, 24 GB memory recommended)

Copy the folder without `env`, then:

```bash
brew install python@3.11 ffmpeg
python3.11 -m venv env
env/bin/pip install -r requirements.txt
```

The models (about 8 GB) download the first time they are used.

## Thanks to

- [VoxCPM2](https://github.com/OpenBMB/VoxCPM), which does the talking (Apache 2.0)
- [Whisper](https://github.com/openai/whisper), through [mlx-whisper](https://pypi.org/project/mlx-whisper/), which does the listening
- [Praat](https://www.praat.org), through [Parselmouth](https://github.com/YannickJadoul/Parselmouth), which hears when a question isn't one
- [STOMA](https://github.com/aangelakis/STOMA), the Greek recordings that got me here, even though none of them are in the final voice
