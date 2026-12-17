import shutil
import sqlite3
import sys
from pathlib import Path

from refparse import norm

APP_DIR = Path.home() / "ChurchPresenter"
BG_DIR = APP_DIR / "backgrounds"


def bible_folders():
    """Folders scanned at start for Bible XML files: next to the program, and in your user folder."""
    if getattr(sys, "frozen", False):       # packaged .exe: the folder that holds ChurchPresenter.exe
        base = Path(sys.executable).parent
    else:
        base = Path(__file__).parent
    return [base / "bibles", APP_DIR / "bibles"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS bibles(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS books(bible_id INT, num INT, name TEXT, PRIMARY KEY(bible_id, num));
CREATE TABLE IF NOT EXISTS verses(bible_id INT, book INT, chapter INT, verse INT, text TEXT,
    PRIMARY KEY(bible_id, book, chapter, verse));
CREATE TABLE IF NOT EXISTS songs(id INTEGER PRIMARY KEY, title TEXT NOT NULL, lyrics TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS backgrounds(id INTEGER PRIMARY KEY, path TEXT NOT NULL, kind TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS bundled(key TEXT PRIMARY KEY);
"""

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".wmv", ".webm", ".m4v"}


class Database:
    def __init__(self, path=None, bg_dir=None):
        db_path = Path(path) if path else APP_DIR / "data.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.bg_dir = Path(bg_dir) if bg_dir else BG_DIR
        self.bg_dir.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(str(db_path))
        self.con.executescript(SCHEMA)
        cols = {r[1] for r in self.con.execute("PRAGMA table_info(songs)")}
        if "number" not in cols:
            self.con.execute("ALTER TABLE songs ADD COLUMN number TEXT DEFAULT ''")
        if "lyrics2" not in cols:
            self.con.execute("ALTER TABLE songs ADD COLUMN lyrics2 TEXT DEFAULT ''")
        self.con.commit()

    # ---------- Bibles ----------
    def add_bible(self, name, book_names, verses):
        with self.con:      # one all-or-nothing step: an error rolls everything back
            old = self.con.execute("SELECT id FROM bibles WHERE name=?", (name,)).fetchone()
            if old:
                for t in ("verses", "books"):
                    self.con.execute(f"DELETE FROM {t} WHERE bible_id=?", (old[0],))
                self.con.execute("DELETE FROM bibles WHERE id=?", (old[0],))
            bid = self.con.execute("INSERT INTO bibles(name) VALUES(?)", (name,)).lastrowid
            self.con.executemany("INSERT INTO books VALUES(?,?,?)",
                                 [(bid, n, nm) for n, nm in book_names.items()])
            self.con.executemany("INSERT OR REPLACE INTO verses VALUES(?,?,?,?,?)",
                                 [(bid, b, ch, v, t) for b, ch, v, t in verses])
        return bid

    def bible_exists(self, name):
        return self.con.execute("SELECT 1 FROM bibles WHERE name=?", (name,)).fetchone() is not None

    def unique_name(self, name):
        names = {r[0] for r in self.con.execute("SELECT name FROM bibles")}
        n, new = 2, name
        while new in names:
            new, n = f"{name} ({n})", n + 1
        return new

    def bundled_seen(self, key):
        return self.con.execute("SELECT 1 FROM bundled WHERE key=?", (key,)).fetchone() is not None

    def mark_bundled(self, key):
        with self.con:
            self.con.execute("INSERT OR IGNORE INTO bundled(key) VALUES(?)", (key,))

    def delete_bible(self, bid):
        with self.con:
            for t in ("verses", "books"):
                self.con.execute(f"DELETE FROM {t} WHERE bible_id=?", (bid,))
            self.con.execute("DELETE FROM bibles WHERE id=?", (bid,))

    def bibles(self):
        return self.con.execute("SELECT id, name FROM bibles ORDER BY name").fetchall()

    def book_name(self, bid, num):
        r = self.con.execute("SELECT name FROM books WHERE bible_id=? AND num=?",
                             (bid, num)).fetchone()
        return r[0] if r else None

    def book_names(self, bid):
        return {n: nm for n, nm in self.con.execute(
            "SELECT num, name FROM books WHERE bible_id=?", (bid,))}

    def chapters(self, bid, book):
        return [r[0] for r in self.con.execute(
            "SELECT DISTINCT chapter FROM verses WHERE bible_id=? AND book=? ORDER BY chapter",
            (bid, book))]

    def all_book_aliases(self):
        out = {}
        for num, name in self.con.execute("SELECT num, name FROM books"):
            out.setdefault(norm(name), num)
        return out

    def chapter(self, bid, book, chapter):
        return self.con.execute(
            "SELECT verse, text FROM verses WHERE bible_id=? AND book=? AND chapter=? ORDER BY verse",
            (bid, book, chapter)).fetchall()

    def verses(self, bid, book, chapter, v1, v2):
        return self.con.execute(
            "SELECT verse, text FROM verses WHERE bible_id=? AND book=? AND chapter=? "
            "AND verse BETWEEN ? AND ? ORDER BY verse", (bid, book, chapter, v1, v2)).fetchall()

    # ---------- Songs ----------
    def songs(self, query=""):
        q = f"%{query}%"
        return self.con.execute(
            "SELECT id, title, lyrics, COALESCE(number,''), COALESCE(lyrics2,'') FROM songs "
            "WHERE title LIKE ? OR lyrics LIKE ? OR COALESCE(lyrics2,'') LIKE ? OR COALESCE(number,'') LIKE ? "
            "ORDER BY (COALESCE(number,'')=''), CAST(number AS INTEGER), title",
            (q, q, q, q)).fetchall()

    def save_song(self, title, lyrics, song_id=None, number="", lyrics2=""):
        if song_id:
            self.con.execute("UPDATE songs SET title=?, lyrics=?, number=?, lyrics2=? WHERE id=?",
                             (title, lyrics, number, lyrics2, song_id))
        else:
            song_id = self.con.execute(
                "INSERT INTO songs(title, lyrics, number, lyrics2) VALUES(?,?,?,?)",
                (title, lyrics, number, lyrics2)).lastrowid
        self.con.commit()
        return song_id

    def delete_song(self, song_id):
        self.con.execute("DELETE FROM songs WHERE id=?", (song_id,))
        self.con.commit()

    # ---------- Backgrounds ----------
    def backgrounds(self):
        return self.con.execute("SELECT id, path, kind FROM backgrounds ORDER BY id").fetchall()

    def add_background(self, src):
        src = Path(src)
        ext = src.suffix.lower()
        kind = "image" if ext in IMAGE_EXT else "video" if ext in VIDEO_EXT else None
        if not kind:
            raise ValueError(f"Unsupported file type: {ext}")
        dest = self.bg_dir / src.name
        n = 1
        while dest.exists():
            dest = self.bg_dir / f"{src.stem}_{n}{ext}"
            n += 1
        shutil.copy2(src, dest)
        self.con.execute("INSERT INTO backgrounds(path, kind) VALUES(?,?)", (str(dest), kind))
        self.con.commit()

    def delete_background(self, bg_id):
        r = self.con.execute("SELECT path FROM backgrounds WHERE id=?", (bg_id,)).fetchone()
        if r:
            try:
                Path(r[0]).unlink(missing_ok=True)
            except OSError:
                pass        # file still open (Windows): the list entry is removed anyway
        with self.con:
            self.con.execute("DELETE FROM backgrounds WHERE id=?", (bg_id,))
