"""Parse verse references like 'John 3:16', 'Jn 3:16-18', '1 Cor 13'."""
import re

# Index + 1 = canonical book number (1..66), same order as every Bible XML.
BOOKS = [
    ("Genesis", "gen ge gn"), ("Exodus", "exo ex exod"), ("Leviticus", "lev le lv"),
    ("Numbers", "num nu nm nb"), ("Deuteronomy", "deut dt de"), ("Joshua", "josh jos jsh"),
    ("Judges", "judg jdg jg"), ("Ruth", "rut ru"), ("1 Samuel", "1sam 1sa 1sm"),
    ("2 Samuel", "2sam 2sa 2sm"), ("1 Kings", "1kgs 1ki 1kin"), ("2 Kings", "2kgs 2ki 2kin"),
    ("1 Chronicles", "1chr 1ch 1chron"), ("2 Chronicles", "2chr 2ch 2chron"),
    ("Ezra", "ezr"), ("Nehemiah", "neh ne"), ("Esther", "esth est es"), ("Job", "jb"),
    ("Psalms", "ps psa psalm pss"), ("Proverbs", "prov pro pr prv"),
    ("Ecclesiastes", "eccl ecc ec qoh"), ("Song of Solomon", "song sos ss sng songofsongs"),
    ("Isaiah", "isa is"), ("Jeremiah", "jer je jr"), ("Lamentations", "lam la"),
    ("Ezekiel", "ezek eze ezk"), ("Daniel", "dan da dn"), ("Hosea", "hos ho"),
    ("Joel", "jl joe"), ("Amos", "am"), ("Obadiah", "obad ob"), ("Jonah", "jon jnh"),
    ("Micah", "mic mi"), ("Nahum", "nah na"), ("Habakkuk", "hab hb"),
    ("Zephaniah", "zeph zep zp"), ("Haggai", "hag hg"), ("Zechariah", "zech zec zc"),
    ("Malachi", "mal ml"), ("Matthew", "matt mt"), ("Mark", "mrk mk mr"),
    ("Luke", "luk lk"), ("John", "jn jhn"), ("Acts", "act ac"), ("Romans", "rom ro rm"),
    ("1 Corinthians", "1cor 1co"), ("2 Corinthians", "2cor 2co"), ("Galatians", "gal ga"),
    ("Ephesians", "eph ep"), ("Philippians", "phil php pp"), ("Colossians", "col"),
    ("1 Thessalonians", "1thess 1th"), ("2 Thessalonians", "2thess 2th"),
    ("1 Timothy", "1tim 1ti"), ("2 Timothy", "2tim 2ti"), ("Titus", "tit"),
    ("Philemon", "phlm phm"), ("Hebrews", "heb"), ("James", "jas jm"),
    ("1 Peter", "1pet 1pe 1pt"), ("2 Peter", "2pet 2pe 2pt"), ("1 John", "1jn 1jo"),
    ("2 John", "2jn 2jo"), ("3 John", "3jn 3jo"), ("Jude", "jud"), ("Revelation", "rev re rv"),
]


def norm(s: str) -> str:
    return re.sub(r"[\s.\-']", "", s.lower())


ENGLISH = {}
for _i, (_name, _aliases) in enumerate(BOOKS, 1):
    ENGLISH[norm(_name)] = _i
    for _a in _aliases.split():
        ENGLISH[norm(_a)] = _i


def english_name(num: int) -> str:
    return BOOKS[num - 1][0] if 1 <= num <= 66 else f"Book {num}"


def book_candidates(text: str, extra=None):
    """All book numbers that a typed name could mean. `extra` = {normalized local name: number}."""
    table = dict(ENGLISH)
    for k, v in (extra or {}).items():
        table.setdefault(k, v)
    n = norm(text)
    if n in table:
        return [table[n]]
    if len(n) < 2:
        return []
    return sorted({num for key, num in table.items() if key.startswith(n)})


_REF = re.compile(
    r"^\s*((?:[1-3]\s*)?[^\W\d_][^\d:]*?)\s*(\d+)?"
    r"(?:\s*[:.]\s*(\d+)(?:\s*[-\u2013]\s*(\d+))?)?\s*$"
)


def parse_reference(s: str):
    """-> (book_text, chapter|None, verse1|None, verse2|None) or None."""
    m = _REF.match(s or "")
    if not m:
        return None
    book, ch, v1, v2 = m.groups()
    ch = int(ch) if ch else None
    v1 = int(v1) if v1 else None
    v2 = int(v2) if v2 else v1
    return book.strip(), ch, v1, v2
