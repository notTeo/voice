"""Checks tools/check_me.py without a microphone or Whisper.

env/bin/python -m unittest discover tests
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import check_me  # noqa: E402


class Recording(unittest.TestCase):
    def test_continues_at_the_first_sentence_without_a_recording(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(check_me, "ME", Path(folder)):
            self.assertEqual(check_me.next_missing(3), 1)
            for number in (1, 3):
                check_me.recording(number).touch()
            self.assertEqual(check_me.next_missing(3), 2)
            check_me.recording(2).touch()
            self.assertIsNone(check_me.next_missing(3))

    def test_files_are_numbered_with_two_digits(self):
        self.assertEqual(check_me.recording(1), ROOT / "recordings" / "me" / "01.wav")


class Comparing(unittest.TestCase):
    def test_a_dash_is_not_a_mistake(self):
        for said, heard in (("Με USB-C εδώ.", "Με USB C εδώ."), ("Το Wi-Fi έπεσε.", "Το WiFi έπεσε."),
                            ("Το Wi-Fi έπεσε.", "Το γουάι φάι έπεσε."), ("Στο e-class.", "Στο eclass.")):
            with self.subTest(heard):
                self.assertEqual(check_me.compare(said, heard)[0], [])

    def test_a_lost_word_with_a_dash_is_one_mistake(self):
        self.assertEqual(check_me.compare("Με USB-C εδώ.", "Με εδώ."), (["usb-c -> (missing)"], 3))

    def test_english_words_outside_words_json_can_be_in_greek_too(self):
        self.assertEqual(check_me.compare("Κάνε ένα search.", "Κάνε ένα σερτς.")[0], [])

    def test_lost_words_are_only_the_english_ones(self):
        self.assertEqual(check_me.lost(["usb-c -> (missing)", "docker -> ντοκερ", "ποια -> για", "(extra) the"]),
                         ["usb-c", "docker"])


class Terms(unittest.TestCase):
    def test_both_versions_are_heard_and_the_file_is_not_touched(self):
        real, before, seen = check_me.stt.TERMS, check_me.stt.TERMS.read_bytes(), []

        def transcribe(path):
            seen.append(check_me.stt.TERMS.read_text(encoding="utf-8"))
            return {"text": " ok "}
        with mock.patch.object(check_me.stt, "transcribe", transcribe):
            check_me.hear("01.wav", with_terms=False)
            check_me.hear("01.wav", with_terms=True)
        self.assertEqual(seen, ["", before.decode()])
        self.assertEqual(check_me.stt.TERMS, real)
        self.assertEqual(real.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
