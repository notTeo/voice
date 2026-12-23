"""Writes abbreviations, prices, times, percentages, dates, phones and web addresses the way a Greek says them.

Plain numbers stay as digits: he reads those well by himself.
"""
import re

UNITS = "μηδέν ένα δύο τρία τέσσερα πέντε έξι επτά οκτώ εννέα δέκα έντεκα δώδεκα".split()
TENS = "- δέκα είκοσι τριάντα σαράντα πενήντα εξήντα εβδομήντα ογδόντα ενενήντα".split()
HUNDREDS = "- εκατό διακόσια τριακόσια τετρακόσια πεντακόσια εξακόσια επτακόσια οκτακόσια εννιακόσια".split()
FEMININE = {"ένα": "μία", "τρία": "τρεις", "τέσσερα": "τέσσερις"}
MONTHS = ("Ιανουαρίου Φεβρουαρίου Μαρτίου Απριλίου Μαΐου Ιουνίου Ιουλίου Αυγούστου Σεπτεμβρίου Οκτωβρίου "
          "Νοεμβρίου Δεκεμβρίου").split()

# --- Abbreviations. These run before the text is cut into sentences, so their full stops do not cut it. ---

ABBREVIATIONS = [(re.compile(rf"(?<![\w.]){short}(?!\w)"), full) for short, full in (
    (r"π\.\s?χ\.", "για παράδειγμα"), (r"Π\.\s?χ\.", "Για παράδειγμα"), (r"λ\.\s?χ\.", "λόγου χάρη"),
    (r"δηλ\.", "δηλαδή"), (r"Δηλ\.", "Δηλαδή"), (r"βλ\.", "βλέπε"), (r"τηλ\.", "τηλέφωνο"), (r"Τηλ\.", "Τηλέφωνο"),
    (r"σελ\.", "σελίδα"), (r"αρ\.", "αριθμός"))]
# These can also end a sentence, and then the full stop is needed.
LAST = [(re.compile(rf"(?<![\w.]){short}(?!\w)(\s*$|(?=\s*\n)|(?=\s+[«\"(]?[Α-ΩΆΈΉΊΌΎΏA-Z]))?", re.M), full) for short, full in (
    (r"κ\.?\s?λ\.?π\.", "και λοιπά"), (r"κλπ", "και λοιπά"), (r"κ\.\s?ά\.", "και άλλα"),
    (r"π\.\s?μ\.", "προ μεσημβρίας"), (r"μ\.\s?μ\.", "μετά μεσημβρίας"),
    (r"π\.\s?Χ\.", "προ Χριστού"), (r"μ\.\s?Χ\.", "μετά Χριστόν"), (r"τ\.\s?μ\.", "τετραγωνικά μέτρα"))]

TITLE = re.compile(r"(?:(?<!\w)(\w+)(\s+))?(?<![\w.])(κ\.\s?κ\.|κ\.|κας?\b\.?)\s*(?=([Α-ΩΆΈΉΊΌΎΏA-Z]\w*))")
MR = {"ο": "κύριος", "τον": "κύριο", "στον": "κύριο", "του": "κυρίου", "αγαπητέ": "κύριε",
      "η": "κυρία", "τη": "κυρία", "την": "κυρία", "στη": "κυρία", "στην": "κυρία", "της": "κυρίας", "αγαπητή": "κυρία"}
MANY = {"τους": "κυρίους", "στους": "κυρίους", "των": "κυρίων"}


def expand(text):
    """Writes abbreviations as whole words."""
    text = TITLE.sub(title, text)
    for short, full in ABBREVIATIONS:
        text = short.sub(full, text)
    for short, full in LAST:
        stop = "" if "κλπ" in short.pattern else "."  # "κλπ" has no full stop of its own to give back.
        text = short.sub(lambda m, full=full, stop=stop: full + (stop + m[1] if m[1] is not None else ""), text)
    return text


def title(match):
    """"κ." is a man or a woman, and changes with the word before it, or with the name when that says nothing."""
    before, space, short, name = match.groups()
    article = (before or "").lower()
    if short.count("κ") == 2:
        full = MANY.get(article, "κύριοι")
    elif short.startswith("κας"):
        full = "κυρίας"
    elif short.startswith("κα"):
        full = "κυρία"
    else:
        full = MR.get(article) or ("κύριος" if name.endswith("ς") else "κυρία" if name.endswith("ου") else "κύριε")
    return f"{before or ''}{space or ''}{full} "


# --- Numbers ---

def number(n, feminine=False):
    """A whole number in words, below a billion. Feminine is for hours, days and thousands."""
    if n >= 1_000_000:
        millions, rest = divmod(n, 1_000_000)
        out = number(millions) + (" εκατομμύριο" if millions == 1 else " εκατομμύρια")
    elif n >= 1000:
        thousands, rest = divmod(n, 1000)
        out = ("χίλιες" if feminine else "χίλια") if thousands == 1 else number(thousands, True) + " χιλιάδες"
    elif n >= 100:
        hundreds, rest = divmod(n, 100)
        out = "εκατόν" if hundreds == 1 and rest else HUNDREDS[hundreds]
        if feminine and hundreds > 1:
            out = out[:-1] + "ες"
    elif n > 19:
        tens, rest = divmod(n, 10)
        out = TENS[tens]
    elif n > 12:
        return "δεκα" + {3: "τρεις", 4: "τέσσερις"}.get(n - 10 if feminine else 0, UNITS[n - 10])
    else:
        return FEMININE.get(UNITS[n], UNITS[n]) if feminine else UNITS[n]
    return f"{out} {number(rest, feminine)}" if rest else out


NUMBER = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d{1,9}(?:[.,]\d+)?"  # 1.250,50 or 12,5 or 12.5
AMOUNT = rf"(?<![\w.,:/€-])(?:(?P<low>{NUMBER})\s?[-–]\s?|(?P<minus>-))?(?P<high>{NUMBER})"
PERCENT = re.compile(rf"{AMOUNT}\s?%")
EUROS = re.compile(rf"{AMOUNT}\s?(?:€|ευρώ(?!\w)|EUR\b)")
EUROS_BEFORE = re.compile(rf"€\s?(?P<high>{NUMBER})(?![\d€])")
TIME = re.compile(r"(?<![\w.,:/])([01]?\d|2[0-4]):([0-5]\d)(?![\d:])(?:\s?[-–]\s?([01]?\d|2[0-4]):([0-5]\d)(?![\d:]))?")
DATE = re.compile(r"(?<![\w.,:/-])(\d{1,2})([/.-])(\d{1,2})\2(\d{4}|\d{2})(?![\w/-])")
# 25/3 without a year can also be a fraction, or 24/7, so it needs one of these before it.
SHORT_DATE = re.compile(r"(?<!\w)((?:στις|στην|τις|την|της)\s+)(\d{1,2})/(\d{1,2})(?![\w/])", re.I)
NAMED_DATE = re.compile(rf"(?<![\w.,:/-])(\d{{1,2}})\s+({'|'.join(MONTHS)})(?:\s+(\d{{4}}))?(?!\w)")


# Ten digits, as Greek phones have. The first group has three or more, so lists like "20 30 40" are left alone.
PHONE = re.compile(r"(?<![\w.,:/+€-])(?:(\+|00)30[ -]?)?\(?([268]\d\d\)?(?:[ -]?\d){7})(?![\w€%]|[ -]\d|[.,/]\d|\s[€%])")


def phone(match):
    """Digit by digit, in small groups with a breath between them."""
    digits = [UNITS[int(d)] for d in match[2] if d.isdigit()]
    code = {"+": "συν τριάντα, ", "00": "μηδέν μηδέν τριάντα, "}.get(match[1], "")
    return code + ", ".join(" ".join(digits[a:b]) for a, b in ((0, 3), (3, 6), (6, 8), (8, 10)))


# --- Emails and web addresses ---

ENDINGS = {"gr": "τζι αρ", "com": "κομ", "eu": "ι γιου", "org": "οργκ", "net": "νετ", "gov": "γκοβ", "edu": "έντου",
           "io": "άι όου", "ai": "έι άι", "app": "απ", "dev": "ντεβ", "cy": "σι γουάι"}
SIGNS = {"@": "παπάκι", ".": "τελεία", "/": "κάθετος", "-": "παύλα", "_": "κάτω παύλα", "+": "συν"}
LINK = re.compile(rf"(?<![\w@./-])(?:https?://)?(?:www\.)?((?:[\w.+-]+@)?(?:[a-z0-9-]+\.)+(?:{'|'.join(ENDINGS)}))(?![\w@-]|\.\w)"
                  r"(/[^\s<>\"»]*[^\s<>\"».,;:!?)]|/)?", re.I | re.A)


def link(match):
    """The address as Greeks spell it out. "www" goes unsaid, and so does a path nobody would read aloud."""
    path = (match[2] or "").rstrip("/")
    if len(path) > 40 or re.search(r"[^\w./-]", path):
        path = ""
    said = []
    for piece in re.findall(r"[A-Za-z]+|\d+|[^\W\d_]+|[@./_+-]", match[1] + path):
        said.append(ENDINGS.get(piece.lower(), piece) if said[-1:] == ["τελεία"] else SIGNS.get(piece, piece))
    return " ".join(said)


def say(sentence):
    """Writes web addresses, phones, prices, percentages, times and dates in words."""
    sentence = LINK.sub(link, sentence)
    sentence = PHONE.sub(phone, sentence)
    sentence = DATE.sub(lambda m: date(m[1], m[3], m[4]) or m[0], sentence)
    sentence = SHORT_DATE.sub(lambda m: m[1] + date(m[2], m[3]) if date(m[2], m[3]) else m[0], sentence)
    sentence = NAMED_DATE.sub(lambda m: date(m[1], MONTHS.index(m[2]) + 1, m[3]) or m[0], sentence)
    sentence = TIME.sub(lambda m: clock(m[1], m[2]) + (f" έως {clock(m[3], m[4])}" if m[3] else ""), sentence)
    sentence = PERCENT.sub(lambda m: amount(m, decimal) + " τοις εκατό", sentence)
    sentence = EUROS_BEFORE.sub(lambda m: euros(m["high"]), sentence)
    sentence = EUROS.sub(lambda m: amount(m, euros), sentence)
    # One o'clock and the first of the month are one, not many.
    sentence = re.sub(r"(?<!\w)([Σσ]?[Ττ])ις (?=μία(?!\w))", r"\1η ", sentence)
    return re.sub(r"(?<!\w)([Σσ]?[Ττ])ις (?=πρώτη(?!\w))", r"\1ην ", sentence)


def split_number(text):
    """"1.250,50" to (1250, "50")."""
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", text):
        text = text.replace(".", "")
    whole, _, rest = text.replace(",", ".").partition(".")
    return int(whole), rest


def amount(match, say):
    if match["low"]:
        low = decimal(match["low"])
        return f"{low} έως {say(match['high'])}"
    return ("μείον " if match["minus"] else "") + say(match["high"])


def decimal(text):
    whole, rest = split_number(text)
    if not rest:
        return number(whole)
    zeros = len(rest) - len(rest.lstrip("0"))
    digits = ["μηδέν"] * zeros + ([number(int(rest))] if rest.strip("0") else [])
    return f"{number(whole)} κόμμα {' '.join(digits)}"


def euros(text):
    whole, rest = split_number(text)
    if len(rest) > 2:  # 1,455€ a litre
        return decimal(text) + " ευρώ"
    cents = int(rest.ljust(2, "0")) if rest else 0
    parts = [number(whole) + " ευρώ"] if whole or not cents else []
    if cents:
        parts.append(number(cents) + (" λεπτό" if cents == 1 else " λεπτά"))
    return " και ".join(parts)


def clock(hour, minute):
    hour, minute = int(hour), int(minute)
    if minute > 30:
        hour, joined, minute = hour + 1, "παρά", 60 - minute
    else:
        joined = "και"
    out = number((hour - 1) % 12 + 1, True)
    if not minute:
        return out
    return f"{out} {joined} " + {15: "τέταρτο", 30: "μισή"}.get(minute, number(minute))


def date(day, month, year=None):
    """The date in words, or None if there is no such day."""
    day, month = int(day), int(month)
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return None
    out = f"{'πρώτη' if day == 1 else number(day, True)} {MONTHS[month - 1]}"
    if year:
        out += " " + number(int(year) + (2000 if len(year) == 2 else 0))
    return out
