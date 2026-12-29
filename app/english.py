"""Writes any English word in Greek letters, from the CMU Pronouncing Dictionary."""
import gzip
import re
from functools import lru_cache
from pathlib import Path

DICTIONARY = Path(__file__).resolve().parent / "cmudict.txt.gz"

CONSONANTS = {"B": "μπ", "CH": "τσ", "D": "ντ", "DH": "δ", "F": "φ", "G": "γκ", "HH": "χ", "JH": "τζ", "K": "κ",
              "L": "λ", "M": "μ", "N": "ν", "NG": "νγκ", "P": "π", "R": "ρ", "S": "σ", "SH": "σ", "T": "τ", "TH": "θ",
              "V": "β", "W": "ου", "Y": "γι", "Z": "ζ", "ZH": "ζ"}
# Each vowel without and with the accent.
VOWELS = {"AA": ("ο", "ό"), "AE": ("α", "ά"), "AH": ("α", "ά"), "AO": ("ο", "ό"), "AW": ("αου", "άου"),
          "AY": ("αϊ", "άι"), "EH": ("ε", "έ"), "ER": ("ερ", "έρ"), "EY": ("εϊ", "έι"), "IH": ("ι", "ί"),
          "IY": ("ι", "ί"), "OW": ("οου", "όου"), "OY": ("οϊ", "όι"), "UH": ("ου", "ού"), "UW": ("ου", "ού")}
LETTERS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (
    "έι μπι σι ντι ι εφ τζι έιτς άι τζέι κέι ελ εμ εν όου πι κιου αρ ες τι γιου βι ντάμπλγιου εξ γουάι ζι").split()))


@lru_cache(1)
def dictionary():
    with gzip.open(DICTIONARY, "rt", encoding="utf-8") as lines:
        return dict(line.rstrip("\n").split(" ", 1) for line in lines)


def in_greek(word):
    """Greek spelling of one English word, or None if it is not known."""
    if word.isalpha() and word.isupper() and 2 <= len(word) <= 5:  # CEO, VAT, USB
        return " ".join(LETTERS[letter] for letter in word)
    sounds = dictionary().get(word.lower().replace("’", "'"))
    if sounds:
        return spell(word.lower(), sounds.split())
    parts = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z']+", word)  # BeBooked, check-in
    if len(parts) > 1:
        greek = [in_greek(part) for part in parts]
        return " ".join(greek) if all(greek) else None
    return None


def spell(word, sounds):
    many = sum(s[-1].isdigit() for s in sounds) > 1
    out = ""
    for i, sound in enumerate(sounds):
        name, stress = (sound[:-1], sound[-1]) if sound[-1].isdigit() else (sound, "")
        after = [s.rstrip("012") for s in sounds[i + 1:]]
        if not stress:
            if name == "NG" and after[:1] in (["K"], ["G"]):
                name = "N"
            if name == "Y" and after[:1] == ["UW"] and out:
                out += "ι"
                continue
            piece = CONSONANTS[name]
            if name == "Z" and not after:  # emails, meetings
                piece = "σ"
            if name == "Y" and after[:1] in (["IH"], ["IY"]):
                piece = "γ"
            if piece == "ντ" and out.endswith("ν"):
                piece = "τ"
            if piece[0] == "μ" and len(piece) == 2 and out.endswith("μ"):
                piece = "π"
            out += piece
            continue
        if sound == "AH0":  # The weak vowel follows the spelling.
            if after == ["L"] and word.endswith(("le", "les")):
                continue
            if after[:1] == ["N"] and sounds[i - 1] in ("SH", "ZH", "CH"):
                out += "ο"
                continue
            if after[:2] == ["N", "T"] and "ent" in word or after[:2] == ["N", "S"] and "ence" in word:
                out += "ε"
                continue
        if name == "AA" and after[:1] == ["R"]:  # marketing, start
            name = "AE"
        if sound == "OW0":  # demo, window
            name = "AO"
        accented = stress == "1" and (many or name in ("AW", "AY", "EY", "OW", "OY"))
        piece = VOWELS[name][accented]
        # Two dots, or "αι" and "ει" would be read as one sound.
        if piece[0] in "ιί" and out[-1:] in tuple("αεουάέόύ") and out[-2:] not in ("ου", "ού"):
            piece = ("ϊ" if piece[0] == "ι" else "ΐ") + piece[1:]
        out += piece
    return re.sub("σ$", "ς", out)
