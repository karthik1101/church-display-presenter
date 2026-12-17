"""Import Bible XML files. Supports Beblia, Zefania (<XMLBIBLE>), OSIS, and simple
<bible><book><chapter><verse> style files."""
import xml.etree.ElementTree as ET
from pathlib import Path

from refparse import english_name

OSIS_IDS = (
    "Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps "
    "Prov Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal "
    "Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm "
    "Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev"
).split()
OSIS_MAP = {n.lower(): i for i, n in enumerate(OSIS_IDS, 1)}

BOOK_TAGS = {"biblebook", "book", "b"}
CH_TAGS = {"chapter", "c"}
V_TAGS = {"vers", "verse", "v"}
SKIP_TAGS = {"note", "gram", "rmac", "strongs"}


def local(tag) -> str:
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def _int(v):
    v = (v or "").strip()
    return int(v) if v.isdigit() else None


def _first(*vals):
    """First value that is not None. (Not `or`: 0 is a real verse number, e.g. a Psalm title.)"""
    for v in vals:
        if v is not None:
            return v
    return None


def _first_int(el, keys):
    return _first(*[_int(el.get(k)) for k in keys])


def _last_part_int(osis_id):
    if not osis_id:
        return None
    return _int(osis_id.split()[0].split(".")[-1])


def text_of(el) -> str:
    parts = [el.text or ""]
    for c in el:
        if local(c.tag) not in SKIP_TAGS:
            parts.append(text_of(c))
        parts.append(c.tail or "")
    return " ".join("".join(parts).split())


def milestone_text(el, parent) -> str:
    """OSIS verse written as <verse sID=../>text<verse eID=../>: the text sits after the tag."""
    p = parent.get(el)
    if p is None:
        return ""
    sibs = list(p)
    parts = [el.tail or ""]
    for s in sibs[sibs.index(el) + 1:]:
        if s.get("eID") or s.get("sID"):
            break
        if local(s.tag) not in SKIP_TAGS:
            parts.append(text_of(s))
        parts.append(s.tail or "")
    return " ".join("".join(parts).split())


def _is_book(el) -> bool:
    t = local(el.tag)
    return t in BOOK_TAGS or (t == "div" and el.get("type") == "book")


def parse_bible(path):
    """-> (name, {book_num: book_name}, [(book, chapter, verse, text)])"""
    root = ET.parse(path).getroot()
    name = (root.get("biblename") or root.get("name") or root.get("translation") or "").strip()
    if not name:
        for el in root.iter():
            if local(el.tag) == "title" and (el.text or "").strip():
                name = el.text.strip()
                break
    name = name or Path(path).stem

    parent = {c: p for p in root.iter() for c in p}
    book_names, verses = {}, []
    order = 0
    for bel in root.iter():
        if not _is_book(bel):
            continue
        order += 1
        osis = (bel.get("osisID") or "").split(".")[0].lower()
        num = _first(_first_int(bel, ["bnumber", "number", "n"]), OSIS_MAP.get(osis), order)
        n_attr = bel.get("n") if _int(bel.get("n")) is None else None
        bname = (bel.get("bname") or bel.get("name") or n_attr or "").strip()
        book_names[num] = bname or english_name(num)

        ch_count = 0
        for cel in bel.iter():
            if local(cel.tag) not in CH_TAGS:
                continue
            ch_count += 1
            ch = _first(_first_int(cel, ["cnumber", "number", "n"]),
                        _last_part_int(cel.get("osisID")), ch_count)
            v_count = 0
            for vel in cel.iter():
                if local(vel.tag) not in V_TAGS or vel.get("eID"):
                    continue
                v_count += 1
                v = _first(_first_int(vel, ["vnumber", "number", "n"]),
                           _last_part_int(vel.get("osisID")), v_count)
                txt = milestone_text(vel, parent) if vel.get("sID") else text_of(vel)
                if txt:
                    verses.append((num, ch, v, txt))
    if not verses:
        raise ValueError("No verses found. Is this a Beblia / Zefania / OSIS style Bible XML?")
    return name, book_names, verses
