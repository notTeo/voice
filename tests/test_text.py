"""Checks how text is written before he reads it. Found a mistake? Add your sentence here.

env/bin/python -m unittest discover tests
"""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import english  # noqa: E402
import server  # noqa: E402
import tts  # noqa: E402

WORDS = json.loads((ROOT / "words.json").read_text(encoding="utf-8"))


def read(text):
    """The sentences he is given, without touching unknown_words.txt."""
    with mock.patch.object(tts, "UNKNOWN", mock.MagicMock(**{"exists.return_value": False})):
        return tts.prepare(text)[0]


class Text(unittest.TestCase):
    def check(self, cases):
        for text, *expected in cases:
            with self.subTest(text):
                self.assertEqual(read(text), expected)

    def test_mr_and_mrs(self):
        self.check([
            ("Μίλα στον κ. Παπαδόπουλο αύριο.", "Μίλα στον κύριο Παπαδόπουλο αύριο."),
            ("Ο κ. Νίκος ήρθε.", "Ο κύριος Νίκος ήρθε."),
            ("Το γραφείο του κ. Νίκου.", "Το γραφείο του κυρίου Νίκου."),
            ("Η κ. Μαρία και η κα Ελένη.", "Η κυρία Μαρία και η κυρία Ελένη."),
            ("Το τηλέφωνο της κ. Μαρίας.", "Το τηλέφωνο της κυρίας Μαρίας."),
            ("Καλημέρα κ. Παπαδόπουλε!", "Καλημέρα κύριε Παπαδόπουλε!"),
            ("Αγαπητή κ. Παπαδοπούλου,", "Αγαπητή κυρία Παπαδοπούλου,"),
            ("Οι κ.κ. Νίκος και Γιώργος.", "Οι κύριοι Νίκος και Γιώργος."),
        ])

    def test_abbreviations(self):
        self.check([
            ("Φρούτα, π.χ. μήλα.", "Φρούτα, για παράδειγμα μήλα."),
            ("Π.χ. αύριο.", "Για παράδειγμα αύριο."),
            ("Μήλα, αχλάδια κ.λπ. από τη λαϊκή.", "Μήλα, αχλάδια και λοιπά από τη λαϊκή."),
            ("Μήλα κλπ.", "Μήλα και λοιπά."),
            ("Αύριο, δηλ. Τρίτη.", "Αύριο, δηλαδή Τρίτη."),
            ("Το 300 π.Χ. έγινε.", "Το 300 προ Χριστού έγινε."),
        ])

    def test_abbreviation_can_end_a_sentence(self):
        self.check([("Πήρα μήλα κ.λπ. Μετά έφυγα.", "Πήρα μήλα και λοιπά.", "Μετά έφυγα.")])

    def test_time(self):
        self.check([
            ("Στις 15:30.", "Στις τρεις και μισή."),
            ("Στις 16:00.", "Στις τέσσερις."),
            ("Στη 13:15.", "Στη μία και τέταρτο."),
            ("Στις 9:45.", "Στις δέκα παρά τέταρτο."),
            ("Στις 12:40.", "Στη μία παρά είκοσι."),
            ("Στις 00:05.", "Στις δώδεκα και πέντε."),
            ("Ανοιχτά 09:00-17:00.", "Ανοιχτά εννέα έως πέντε."),
            ("Στις 8:00 π.μ. φεύγω.", "Στις οκτώ προ μεσημβρίας φεύγω."),
        ])

    def test_what_is_not_a_time_stays(self):
        self.check([("Το σκορ είναι 3:1.", "Το σκορ είναι 3:1."), ("Στις 27:80 όχι.", "Στις 27:80 όχι.")])

    def test_euros(self):
        self.check([
            ("Κάνει 25€.", "Κάνει είκοσι πέντε ευρώ."),
            ("Κάνει €3.", "Κάνει τρία ευρώ."),
            ("Κάνει 12,50€.", "Κάνει δώδεκα ευρώ και πενήντα λεπτά."),
            ("Κάνει 12.5 ευρώ.", "Κάνει δώδεκα ευρώ και πενήντα λεπτά."),
            ("Κάνει 0,80€.", "Κάνει ογδόντα λεπτά."),
            ("Κάνει 1,01€.", "Κάνει ένα ευρώ και ένα λεπτό."),
            ("Κάνει 1.250 €.", "Κάνει χίλια διακόσια πενήντα ευρώ."),
            ("Κάνει 204.000€.", "Κάνει διακόσιες τέσσερις χιλιάδες ευρώ."),
            ("Κάνει 1.000.000€.", "Κάνει ένα εκατομμύριο ευρώ."),
            ("Κάνει 113€.", "Κάνει εκατόν δεκατρία ευρώ."),
            ("Κάνει 14.000€.", "Κάνει δεκατέσσερις χιλιάδες ευρώ."),
            ("Κάνει 10-15€.", "Κάνει δέκα έως δεκαπέντε ευρώ."),
        ])

    def test_percent(self):
        self.check([
            ("Έκπτωση 20%.", "Έκπτωση είκοσι τοις εκατό."),
            ("Έκπτωση 2,5 %.", "Έκπτωση δύο κόμμα πέντε τοις εκατό."),
            ("Έκπτωση 2,05%.", "Έκπτωση δύο κόμμα μηδέν πέντε τοις εκατό."),
            ("Από 100% στο -5%.", "Από εκατό τοις εκατό στο μείον πέντε τοις εκατό."),
        ])

    def test_dates(self):
        self.check([
            ("Στις 23/12/2026.", "Στις είκοσι τρεις Δεκεμβρίου δύο χιλιάδες είκοσι έξι."),
            ("Στις 4-5-26.", "Στις τέσσερις Μαΐου δύο χιλιάδες είκοσι έξι."),
            ("Στις 25/3 έχουμε αργία.", "Στις είκοσι πέντε Μαρτίου έχουμε αργία."),
            ("Στις 25 Μαρτίου 1821.", "Στις είκοσι πέντε Μαρτίου χίλια οκτακόσια είκοσι ένα."),
            ("Στις 1/5 κλείνουμε.", "Στην πρώτη Μαΐου κλείνουμε."),
            ("Την 1 Μαΐου.", "Την πρώτη Μαΐου."),
        ])

    def test_what_is_not_a_date_stays(self):
        self.check([("Ανοιχτά 24/7.", "Ανοιχτά 24/7."), ("Στις 45/13/2026.", "Στις 45/13/2026.")])

    def test_phones(self):
        athens = "δύο ένα μηδέν, ένα δύο τρία, τέσσερα πέντε, έξι επτά"
        mobile = "έξι εννέα επτά, ένα δύο τρία, τέσσερα πέντε, έξι επτά"
        self.check([
            ("Τηλ. 210 1234567.", f"Τηλέφωνο {athens}."),
            ("Πάρε (210) 123-4567 τώρα.", f"Πάρε {athens} τώρα."),
            ("Πάρε 6971234567.", f"Πάρε {mobile}."),
            ("Πάρε 697 123 4567.", f"Πάρε {mobile}."),
            ("Πάρε +30 697 1234567.", f"Πάρε συν τριάντα, {mobile}."),
            ("Πάρε 00306971234567.", f"Πάρε μηδέν μηδέν τριάντα, {mobile}."),
        ])

    def test_what_is_not_a_phone_stays(self):
        self.check([(text, text) for text in (
            "Τα έτη 2004 2005 2006 ήταν καλά.", "Βάλε 20 30 40 50 60 εκεί.", "Από 2004-2005 ως τώρα.",
            "Κωδικός 210123456789.", "Πάρε το 112.")])

    def test_links(self):
        self.check([
            ("Γράψε στο info@test.gr.", "Γράψε στο ίνφο παπάκι τεστ τελεία τζι αρ."),
            ("Δες www.skroutz.gr, αξίζει.", "Δες σκρουτζ τελεία τζι αρ, αξίζει."),
            ("Το ξέρεις το test.com;", "Το ξέρεις το τεστ τελεία κομ?"),
            ("Δες https://test.gr/online-booking/ τώρα.",
             "Δες τεστ τελεία τζι αρ κάθετος ονλάιν παύλα μπούκινγκ τώρα."),
            ("Γράψε στο test_87@gmail.com.", "Γράψε στο τεστ κάτω παύλα 87 παπάκι τζιμέιλ τελεία κομ."),
        ])

    def test_long_link_is_only_its_site(self):
        self.check([("Δες https://test.gr/a?id=12&x=%20b τώρα.", "Δες τεστ τελεία τζι αρ τώρα.")])

    def test_link_alone_follows_the_rest_of_the_text(self):
        self.check([("Γράψε μου εδώ:\ninfo@test.gr", "Γράψε μου εδώ:", "ίνφο παπάκι τεστ τελεία τζι αρ")])

    def test_english_sentences_keep_their_links(self):
        self.check([("Έλα αύριο. Write to info@test.gr today.", "Έλα αύριο.", "Write to info@test.gr today.")])

    def test_english_sentences_keep_their_numbers(self):
        self.check([("Έλα αύριο. It costs 25€ at 15:30.", "Έλα αύριο.", "It costs 25€ at 15:30.")])

    def test_sentence_with_only_numbers(self):
        self.check([("Πόσο κάνει; 25€.", "Πόσο κάνει?", "είκοσι πέντε ευρώ.")])


class Pauses(unittest.TestCase):
    def gaps(self, text):
        return [tts.gap_after(sentence) for sentence in read(text)]

    def first(self, text):
        return self.gaps(text)[0]

    def test_full_stop_then_question_then_new_line(self):
        stop = self.first("Ήρθα. Πάμε.")
        self.assertLess(self.first("Ήρθα… Πάμε."), stop)
        for text in ("Ήρθες; Πάμε.", "Ήρθα! Πάμε."):
            with self.subTest(text):
                self.assertLess(stop, self.first(text))
                self.assertLess(self.first(text), self.first("Ήρθα.\nΠάμε."))

    def test_new_line_wins_over_what_is_before_it(self):
        line = self.first("Ήρθα.\nΠάμε.")
        for text in ("Ήρθα\nΠάμε.", "Ήρθες;\nΠάμε.", "Ήρθα!\nΠάμε.", "Ήρθα:\nΠάμε.", "Ήρθα.\n\n\nΠάμε.",
                     "Ήρθα. \r\n \r\n Πάμε.", "Μήλα κ.λπ.\n\nΠάμε.", "Come in.\nSit down."):
            with self.subTest(text):
                self.assertEqual(len(self.gaps(text)), 2)
                self.assertEqual(self.first(text), line)

    def test_only_the_end_of_the_line_gets_the_long_pause(self):
        self.assertEqual(self.gaps("Ένα. Δύο.\nΤρία. Τέσσερα.\n"),
                         [self.first("Ήρθα. Πάμε."), self.first("Ήρθα.\nΠάμε."), *self.gaps("Ένα. Δύο.")])

    def test_long_sentence_cut_at_a_comma_pauses_like_a_full_stop(self):
        gaps = self.gaps("λέξη, " * 60 + "τέλος\nΠάμε.")
        self.assertEqual(gaps[0], self.first("Ήρθα. Πάμε."))
        self.assertEqual(gaps[-2], self.first("Ήρθα.\nΠάμε."))

    def test_comma_pauses_like_a_full_stop(self):
        said = []
        with mock.patch.object(tts, "say", lambda sentence, part, *_: said.append(part) or (np.full(1000, 0.1, np.float32), 1000)):
            audio, rate = tts.make("Ήρθα, είδα, νίκησα.", "ten")
        self.assertEqual(said, ["Ήρθα,", "είδα,", "νίκησα."])
        silent = np.flatnonzero(np.diff(np.concatenate([[0], audio == 0, [0]])))
        self.assertEqual([int(n) for n in silent[1::2] - silent[::2]], [int(rate * self.first("Ήρθα. Πάμε."))] * 2)

    def test_colon_is_a_pause_too(self):
        self.assertEqual(tts.parts_of("Άκου: φεύγω."), ["Άκου:", "φεύγω."])

    def test_marks_that_are_not_pauses(self):
        for text in ("It costs 1,000 euros at 15:30.", "Ναι,", "Πάμε."):
            with self.subTest(text):
                self.assertEqual(tts.parts_of(text), [text])

    def test_every_mark_has_its_own_pause(self):
        marks = {"comma": "α,", "stop": "α.", "dots": "α…", "colon": "α:", "question": "α?", "exclamation": "«α!»",
                 "line": tts.LineEnd("α.")}
        self.addCleanup(tts.tune, tts.tuned())
        tts.tune({name: 1 + i / 10 for i, name in enumerate(marks)})
        for i, (name, text) in enumerate(marks.items()):
            with self.subTest(name):
                self.assertAlmostEqual(tts.gap_after(text), 1 + i / 10 - 2 * tts.MARGIN)
        self.assertEqual(tts.gap_after("α..."), tts.gap_after("α…"))

    def test_new_line_stays_out_of_the_text_and_the_cache(self):
        line, same = read("Ήρθες;\nΠάμε.")[0], read("Ήρθες; Πάμε.")[0]
        self.assertEqual(line, "Ήρθες?")
        self.assertEqual(tts.cache_path(line, line, "fast"), tts.cache_path(same, same, "fast"))
        self.assertTrue(tts.should_rise(line))

    def test_whole_text_and_one_by_one_pause_the_same(self):
        text, rate = "Ήρθα. Ήρθες; Έλα!\nΠάμε\n\nΤέλος.", 1000
        with mock.patch.object(tts, "UNKNOWN", mock.MagicMock(**{"exists.return_value": False})):
            one_by_one = server.sentences(server.SpeakRequest(text=text))["sentences"]
        self.assertEqual([s["text"] for s in one_by_one], ["Ήρθα.", "Ήρθες?", "Έλα!", "Πάμε", "Τέλος."])
        tone = np.full(rate, 0.1, np.float32)
        with mock.patch.object(tts, "make", lambda *_: (tone.copy(), rate)):
            whole, _ = sf.read(io.BytesIO(tts.speak(read(text))))
        silent = np.flatnonzero(np.diff(np.concatenate([[0], whole == 0, [0]])))
        self.assertEqual([int(n) for n in silent[1::2] - silent[::2]],
                         [int(rate * s["gap"]) for s in one_by_one[:-1]])


class Changes(unittest.TestCase):
    """The settings of the "Edit voice" panel."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(tts.tune, tts.tuned())
        self.rate = 44100
        tone = 0.1 * np.sin(2 * np.pi * 120 * np.arange(2 * self.rate) / self.rate)
        self.engine = mock.MagicMock(sample_rate=self.rate)
        self.engine.synthesize.return_value = (tone, None)
        for patch in (mock.patch.dict(tts.engines, {"fast": self.engine}), mock.patch.object(tts, "CACHE", Path(folder.name)),
                      mock.patch.object(server, "SETTINGS", Path(folder.name) / "settings.json")):
            patch.start()
            self.addCleanup(patch.stop)
        self.client = TestClient(server.app, base_url="http://127.0.0.1", client=("127.0.0.1", 5000))

    def test_model_never_hurries_but_the_audio_does(self):
        """Above CLEAR_SPEED the model swallows the ends of words, so the rest of the speed is added afterwards."""
        tts.tune({"greek_speed": 1.5})
        audio, _ = tts.make("Πάμε παρακάτω.", "fast")
        asked = self.engine.synthesize.call_args.kwargs["speed"]
        self.assertLessEqual(asked, 1.2)
        self.assertAlmostEqual(len(audio) / self.rate, 2 * asked / 1.5, delta=0.05)

    def test_new_pause_keeps_the_same_take(self):
        before, _ = tts.make("Ήρθα, πάμε.", "fast")
        tts.tune({"comma": tts.COMMA_PAUSE + 1, "lift": 1.0, "loudness": -20.0})
        after, _ = tts.make("Ήρθα, πάμε.", "fast")
        self.assertAlmostEqual(len(after) - len(before), self.rate, delta=2)
        self.assertEqual(self.engine.synthesize.call_count, 2)

    def test_only_what_was_sent_changes_and_it_is_remembered(self):
        reply = self.client.put("/settings", json={"comma": 0.9, "voice": "F2"}).json()
        self.assertEqual(reply["now"], {**server.FACTORY, "comma": 0.9, "voice": "F2"})
        tts.tune(server.FACTORY)
        server.load_settings()
        self.assertEqual(self.client.get("/settings").json(), reply)

    def test_impossible_settings_are_refused(self):
        for wrong in ({"comma": -1}, {"voice": "M9"}, {"greek_speed": 9}, {"pause": 1}, {"stop": None}):
            with self.subTest(wrong):
                self.assertEqual(self.client.put("/settings", json=wrong).status_code, 422)
        self.assertEqual(tts.tuned(), server.FACTORY)

    def test_broken_file_does_not_stop_the_server(self):
        server.SETTINGS.write_text("{oops")
        with mock.patch("builtins.print"):
            server.load_settings()
        self.assertEqual(tts.tuned(), server.FACTORY)


class Words(unittest.TestCase):
    def test_file_is_usable(self):
        for word, greek in WORDS.items():
            with self.subTest(word):
                self.assertEqual(word, word.lower())
                self.assertRegex(greek, r"^[\u0370-\u03ff ]+$")

    def test_common_words_are_known(self):
        for word in ("TikTok", "Skroutz", "Revolut", "Wolt", "influencer", "vpn", "JSON", "Airbnb"):
            with self.subTest(word):
                self.assertEqual(tts.respell(f"Το {word} εδώ", WORDS)[1], set())

    def test_said_as_greeks_say_them(self):
        for word, greek in (("lead", "λιντ"), ("PIN", "πιν"), ("RAM", "ραμ"), ("service", "σέρβις"), ("bonus", "μπόνους")):
            with self.subTest(word):
                self.assertEqual(tts.respell(f"Το {word} εδώ", WORDS)[0], f"Το {greek} εδώ")

    def test_capitals_with_a_dash(self):
        """Straight to in_greek(), because words.json has its own USB-C and would hide a mistake here."""
        self.assertEqual(english.in_greek("USB-C"), "γιου ες μπι σι")


if __name__ == "__main__":
    unittest.main()
