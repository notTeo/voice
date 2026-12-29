# Voice

**English** | [Ελληνικά](README.el.md)

Greek and English, mixed the way Greeks actually talk. It reads text out loud and writes down what you say, on your own Mac, for free.

- **It talks.** Give it "Το meeting άλλαξε, στείλε μου το report" and it reads it without falling apart.
- **It listens.** You talk, it writes: word by word, or a whole part every time you pause.
- **It's an API**, so every project can use it. No account, no paid service, and your voice stays on your Mac.

## How this happened

How on earth does Claude understand my half English (very average) and half Greek (my mother tongue) so well? And how can I make the same thing myself, for free?

So, somehow, four hours went by, and this is what I've managed. At first I tried to train it, but halfway through I found out that something like it already existed. So I played with that model, round and round, and that's pretty much how it goes.

The long version:

1. **The training that never happened.** I found free Greek recordings and opened a notebook to train my own voice. The download links were dead. Then it turned out somebody had already trained a model on the same recordings. End of training.
2. **The wrong man.** I installed the model that one was built on, [VoxCPM2](https://github.com/OpenBMB/VoxCPM), listened to a few voices and picked the best one. It was a woman. I wanted a butler. I asked Claude to clone one from ElevenLabs, and it said no.
3. **Number ten.** So I described a man who doesn't exist, listened to eleven tries, and kept number ten.
4. **"Deadline".** English words sounded wrong in the middle of Greek, so now they're spelled in Greek letters: "ντέντλαϊν". That's the whole trick. A pronunciation dictionary does it for about 125,000 words.
5. **"Έφαγες;"** He couldn't ask a question. It sounded like he was informing me that I ate. Now the end of the question is lifted by force. Not perfect, but he asks.
6. **The folder.** I named it "Τools" with a Greek T and broke everything.
7. **The listening.** I tested it by having one computer talk to another. The big Whisper won, and it writes while you talk.
8. **The bill.** Number ten needed 10 GB of memory and almost half a minute to say ten seconds. With the listening on top, 15 GB, just to chat.
9. **The question I should have asked first.** Why can't we use a tiny, super fast one and give it the same rules? Turns out we can. The new man is 12 times faster and needs 0.6 GB. Number ten is still in here, but he lost the job.
10. **Word by word.** I wanted to see the text appear one word at a time. It looked great and made more mistakes: 5 wrong words instead of 3. So now it hears everything once more at the end and corrects itself.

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

## Use it from your phone

Double-click `start-phone.command` instead. It shows an address, a username and a password: open the address on a phone that is on the same Wi-Fi.

The phone warns you the first time that it does not know the page. That is because your own Mac made the certificate. Phones only give the microphone to `https` pages, so it has to be there.

The password is kept in `phone/password.txt`. Delete the file to get a new one. Use it at home, not on a public Wi-Fi.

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
| `PUT /settings` with `{"comma": 0.6}` | The same as "Edit voice". `GET /settings` shows all the names |
| `/transcribe` with `-F model=turbo` | Uses the smaller Whisper: faster, a few more mistakes |

## Make it yours

| Change this | To get this |
|---|---|
| `words.json` | How to say an English word, in Greek letters. About 160 so far, for the ones he gets wrong by himself |
| `terms.txt` | Names and terms the transcription should recognise |
| "Edit voice" on the page | How long he stops at each punctuation mark, who speaks, how fast, how loud, and how much questions rise |
| `IDLE` in `app/server.py` | How long the models wait before they leave the memory |

The first three work straight away. The last one needs a restart.

"Edit voice" changes the voice for every project that uses the server. It keeps your changes in `settings.json`: press Reset, or delete the file and restart, to go back to the values in `app/tts.py`. Number ten follows only the pauses and the loudness.

English words he could not spell by himself are collected in `unknown_words.txt`.

He reads something wrong? Add the sentence to `tests/test_text.py`, fix it, and check that nothing else broke:

```bash
env/bin/python -m unittest discover tests
```

## Good to know

- Measured on a MacBook Pro M5: 20 seconds of speech in 4.3 seconds, with 0.6 GB of memory. Repeated sentences are instant.
- Listening takes about 5 GB of memory while you use it, or about 3 GB on "all at once". Those are estimates from the size of the models.
- In Greek text, prices, times, percentages, dates and abbreviations are read the way a Greek says them: "στις 15:30" is "στις τρεις και μισή", "12,50€" is "δώδεκα ευρώ και πενήντα λεπτά". The rules are in `app/greek.py`.
- Greek phone numbers are read digit by digit, in small groups. In web addresses "@" is "παπάκι" and "." is "τελεία", "www" is skipped, and only the site is read from a long link.
- Fractions like 1/2, foreign phone numbers and IP addresses still come out wrong. Write those as words.
- The live writing is on the test page. A pause of 0.65 seconds ends a part, and you can keep talking while it is written (`PAUSE` in `app/page.html`). When the recording is over, the large model hears all of it once more and corrects the text. The API answers when the whole text is ready.
- `start.command` has no password and only answers this Mac. `start-phone.command` also answers your Wi-Fi, with a password. Do not open either to the internet.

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
- The Apple [DESIGN.md](https://github.com/VoltAgent/awesome-design-md/tree/main/design-md/apple) by VoltAgent, for the look of the page
- [STOMA](https://github.com/aangelakis/STOMA), the Greek recordings that got me here, even though none of them are in the final voice

## Licence

My code is [MIT](LICENSE). The parts it uses have their own: the Supertonic 3 model is OpenRAIL-M, which has rules on what you may use it for, Parselmouth is GPL-3, and the dictionary's licence is in `app/cmudict-LICENSE.txt`.
