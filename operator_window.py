"""Operator (control) window: pick verses, songs, backgrounds, send to output."""
import html
import re
from pathlib import Path

from PySide6.QtCore import QItemSelectionModel, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QColorDialog, QComboBox,
                               QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QSlider,
                               QSpinBox, QStyle, QTabWidget, QVBoxLayout, QWidget,
                               QButtonGroup, QCheckBox, QGridLayout, QScrollArea)

from bible_import import parse_bible
from db import IMAGE_EXT, VIDEO_EXT, bible_folders
from output_window import OutputWindow
from refparse import book_candidates, english_name, parse_reference
from version import APP_NAME, BEBLIA_URL, DONATE_URL, __version__, about_html


class SongDialog(QDialog):
    def __init__(self, parent, number="", title="", lyrics="", lyrics2=""):
        super().__init__(parent)
        self.setWindowTitle("Song")
        self.resize(900, 620)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.number = QLineEdit(number)
        self.number.setPlaceholderText("No.")
        self.number.setMaximumWidth(90)
        self.title = QLineEdit(title)
        self.title.setPlaceholderText("Song name")
        top.addWidget(self.number)
        top.addWidget(self.title, 1)
        lay.addLayout(top)
        cols = QHBoxLayout()
        self.lyrics = QPlainTextEdit(lyrics)
        self.lyrics.setPlaceholderText("Language 1 lyrics (e.g. Telugu / Malayalam script)\n\n"
                                       "Leave a blank line between slides.")
        self.lyrics2 = QPlainTextEdit(lyrics2)
        self.lyrics2.setPlaceholderText("Language 2 lyrics - optional (e.g. English letters)\n\n"
                                        "Same slides, same order, blank line between them.")
        for label, ed in (("Language 1", self.lyrics), ("Language 2 (optional)", self.lyrics2)):
            col = QVBoxLayout()
            col.addWidget(QLabel(label))
            col.addWidget(ed)
            cols.addLayout(col)
        lay.addLayout(cols, 1)
        lay.addWidget(QLabel("Slide 1 of language 1 is shown together with slide 1 of language 2, and so on."))
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def accept(self):
        n1 = len(split_slides(self.lyrics.toPlainText()))
        n2 = len(split_slides(self.lyrics2.toPlainText()))
        if n2 and n1 != n2:
            ask = QMessageBox.question(
                self, "Slides do not match",
                f"Language 1 has {n1} slides and Language 2 has {n2}.\n"
                "After the first difference, the wrong lines will be shown together.\n\n"
                "Save anyway?")
            if ask != QMessageBox.Yes:
                return
        super().accept()

    def values(self):
        return (self.number.text().strip(), self.title.text().strip(),
                self.lyrics.toPlainText().strip(), self.lyrics2.toPlainText().strip())


class NavigatorDialog(QDialog):
    """Book + chapter picker. books = [(num, english, local_name)]."""

    def __init__(self, parent, books, chapter_count):
        super().__init__(parent)
        self.setWindowTitle("Choose book and chapter")
        self.resize(1000, 640)
        self.books, self.chapter_count = books, chapter_count
        self.book = None
        self.chapter = None
        lay = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search book name (English or your language)")
        self.search.textChanged.connect(self.fill_books)
        lay.addWidget(self.search)
        body = QHBoxLayout()
        self.book_host, self.book_grid = self._scroll(body, 3)
        self.ch_host, self.ch_grid = self._scroll(body, 2)
        lay.addLayout(body, 1)
        self.sel = QLabel("Pick a book, then a chapter")
        lay.addWidget(self.sel)
        bb = QDialogButtonBox()
        self.open_btn = bb.addButton("Open chapter", QDialogButtonBox.AcceptRole)
        self.open_btn.setEnabled(False)
        bb.addButton(QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.fill_books()

    def _scroll(self, parent_layout, stretch):
        area = QScrollArea()
        area.setWidgetResizable(True)
        host = QWidget()
        grid = QGridLayout(host)
        grid.setAlignment(Qt.AlignTop)
        area.setWidget(host)
        parent_layout.addWidget(area, stretch)
        return host, grid

    @staticmethod
    def _clear(grid):
        while grid.count():
            w = grid.takeAt(0).widget()
            if w:
                w.deleteLater()

    def fill_books(self):
        self._clear(self.book_grid)
        q = self.search.text().strip().lower()
        self.book_group = QButtonGroup(self)
        row, col, last_testament = 0, 0, None
        for num, eng, loc in self.books:
            if q and q not in eng.lower() and q not in loc.lower():
                continue
            testament = "OLD TESTAMENT" if num <= 39 else "NEW TESTAMENT"
            if testament != last_testament:
                if col:
                    row, col = row + 1, 0
                hdr = QLabel(f"<b>{testament}</b>")
                self.book_grid.addWidget(hdr, row, 0, 1, 3)
                row, col, last_testament = row + 1, 0, testament
            b = QPushButton(f"{eng}\n{loc}" if loc else eng)
            b.setCheckable(True)
            b.setMinimumHeight(54)
            b.setStyleSheet("text-align:left; padding:6px 10px;")
            b.setChecked(num == self.book)
            b.clicked.connect(lambda _=False, n=num, e=eng: self.pick_book(n, e))
            self.book_group.addButton(b)
            self.book_grid.addWidget(b, row, col)
            col += 1
            if col == 3:
                row, col = row + 1, 0

    def pick_book(self, num, eng):
        self.book, self.book_name, self.chapter = num, eng, None
        self.open_btn.setEnabled(False)
        self._clear(self.ch_grid)
        self.ch_group = QButtonGroup(self)
        chs = self.chapter_count(num)          # list of chapter numbers that exist
        for idx, i in enumerate(chs):
            b = QPushButton(str(i))
            b.setCheckable(True)
            b.setMinimumSize(52, 44)
            b.clicked.connect(lambda _=False, c=i: self.pick_chapter(c))
            self.ch_group.addButton(b)
            self.ch_grid.addWidget(b, idx // 5, idx % 5)
        self.sel.setText(f"{eng}  -  {len(chs)} chapters")

    def pick_chapter(self, c):
        self.chapter = c
        self.sel.setText(f"{self.book_name}  -  Chapter {c}")
        self.open_btn.setEnabled(True)


def split_slides(lyrics: str):
    return [s.strip() for s in re.split(r"\n\s*\n", lyrics.replace("\r", "")) if s.strip()]


class OperatorWindow(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.out = OutputWindow()
        self.cfg = QSettings("ChurchPresenter", "App")
        self.cur_book = None
        self.cur_chapter = None
        self.setWindowTitle(f"{APP_NAME} v{__version__}")
        self.resize(1000, 700)

        central = QWidget()
        root = QVBoxLayout(central)
        root.addLayout(self._build_topbar())
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_bible_tab(), "Bible")
        self.tabs.addTab(self._build_songs_tab(), "Songs")
        self.tabs.addTab(self._build_bg_tab(), "Backgrounds")
        self.tabs.addTab(self._build_display_tab(), "Display")
        self.tabs.addTab(self._build_about_tab(), "About")
        root.addWidget(self.tabs)
        self.status = QLabel("")
        root.addWidget(self.status)
        self.out.message.connect(self.status.setText)
        self.setCentralWidget(central)

        self.refresh_bibles()
        self.refresh_songs()
        self.refresh_backgrounds()
        self.apply_style()
        self._restore_background()
        QTimer.singleShot(0, self.import_bundled)       # after the window is on screen

    # ================= top bar =================
    def _build_topbar(self):
        row = QHBoxLayout()
        self.screen_combo = QComboBox()
        self._screen_count = 0
        self.refresh_screens()
        app = QApplication.instance()
        app.screenAdded.connect(lambda _s: self.refresh_screens())
        app.screenRemoved.connect(lambda _s: self.refresh_screens())
        self.open_btn = QPushButton("Open output")
        self.open_btn.setCheckable(True)
        self.open_btn.toggled.connect(self.toggle_output)
        self.out.closed.connect(lambda: self.open_btn.setChecked(False))
        self.black_btn = QPushButton("Black")
        self.black_btn.setCheckable(True)
        self.black_btn.toggled.connect(self.out.set_black)
        clear_btn = QPushButton("Clear text")
        clear_btn.clicked.connect(self.out.clear_text)
        for w in (QLabel("Output:"), self.screen_combo, self.open_btn, self.black_btn, clear_btn):
            row.addWidget(w)
        row.addStretch(1)
        return row

    def refresh_screens(self):
        screens = QApplication.screens()
        n = len(screens)
        keep = self.screen_combo.currentIndex() if self.screen_combo.count() else -1
        self.screen_combo.blockSignals(True)
        self.screen_combo.clear()
        for i, sc in enumerate(screens):
            g = sc.geometry()
            self.screen_combo.addItem(f"Screen {i + 1}: {g.width()}x{g.height()}")
        # a newly plugged-in screen is the projector: select it. Otherwise keep the choice.
        if n > 1 and (keep < 0 or keep >= n or n > self._screen_count):
            idx = n - 1
        else:
            idx = max(0, min(keep, n - 1))
        self.screen_combo.setCurrentIndex(idx)
        self.screen_combo.blockSignals(False)
        self._screen_count = n

    def toggle_output(self, on):
        if on:
            self.refresh_screens()
            screens = QApplication.screens()
            target = screens[self.screen_combo.currentIndex()]
            # never cover the controls: fullscreen only on a screen the controls are not on
            fullscreen = len(screens) > 1 and target != self.screen()
            self.out.show_on_screen(target, fullscreen=fullscreen)
            if not fullscreen:
                self.status.setText("Output opened in a small window: it is on the same screen as the "
                                    "controls. Plug in the projector and choose its screen.")
            self.open_btn.setText("Close output")
        else:
            self.out.hide()
            self.open_btn.setText("Open output")

    # ================= Bible tab =================
    def _build_bible_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        row = QHBoxLayout()
        self.bible1 = QComboBox()
        self.bible2 = QComboBox()
        self.layout_combo = QComboBox()
        self.layout_combo.addItem("Up and down (Bible 1 on top)", "stacked")
        self.layout_combo.addItem("Side by side", "side")
        self.layout_combo.setCurrentIndex(max(0, self.layout_combo.findData(self.cfg.value("layout_mode", "stacked"))))
        imp = QPushButton("Import Bible XML...")
        imp.clicked.connect(self.import_bible)
        rem = QPushButton("Remove Bible")
        rem.clicked.connect(self.remove_bible)
        for lbl, wd in (("Bible 1:", self.bible1), ("Bible 2:", self.bible2),
                        ("Layout:", self.layout_combo)):
            row.addWidget(QLabel(lbl))
            row.addWidget(wd, 1)
        row.addWidget(imp)
        row.addWidget(rem)
        lay.addLayout(row)

        nav = QHBoxLayout()
        self.book_combo = QComboBox()
        self.book_combo.setMinimumWidth(240)
        self.chapter_combo = QComboBox()
        self.vfrom = QComboBox()
        self.vto = QComboBox()
        show = QPushButton("Show verse")
        show.clicked.connect(self._apply_range)
        browse = QPushButton("Browse books...")
        browse.clicked.connect(self.open_navigator)
        nav.addWidget(QLabel("Book:"))
        nav.addWidget(self.book_combo, 2)
        nav.addWidget(QLabel("Chapter:"))
        nav.addWidget(self.chapter_combo, 1)
        nav.addWidget(QLabel("Verse:"))
        nav.addWidget(self.vfrom, 1)
        nav.addWidget(QLabel("to"))
        nav.addWidget(self.vto, 1)
        nav.addWidget(show)
        nav.addWidget(browse)
        lay.addLayout(nav)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Or type a reference, e.g.  John 3:16   or   Jn 3:16-18   then press Enter")
        self.search.returnPressed.connect(self.do_search)
        lay.addWidget(self.search)

        self.verse_list = QListWidget()
        self.verse_list.setSelectionMode(QAbstractItemView.ContiguousSelection)
        self.verse_list.setWordWrap(True)
        self.verse_list.itemSelectionChanged.connect(self.live_bible)
        lay.addWidget(self.verse_list, 1)
        lay.addWidget(QLabel("Pick Book, Chapter and Verse (from - to) above, or click a verse in the list "
                             "(Shift+click for a range). Up/Down keys move to the next verse."))
        more = QLabel(f'Need more Bibles? Free XML downloads: <a href="{BEBLIA_URL}">Beblia / '
                      f'Holy-Bible-XML-Format</a> (thanks to Beblia)  &middot;  '
                      f'<a href="{DONATE_URL}">Support this app</a>')
        more.setTextFormat(Qt.RichText)
        more.setOpenExternalLinks(True)
        lay.addWidget(more)

        self.bible1.currentIndexChanged.connect(self._bible_changed)
        self.bible2.currentIndexChanged.connect(self._bible_changed)
        self.layout_combo.currentIndexChanged.connect(self._layout_changed)
        self.book_combo.currentIndexChanged.connect(self._book_picked)
        self.chapter_combo.currentIndexChanged.connect(self._chapter_picked)
        self.vfrom.currentIndexChanged.connect(self._range_changed)
        self.vto.currentIndexChanged.connect(self._range_changed)
        return w

    def refresh_bibles(self):
        bibles = self.db.bibles()
        for combo, allow_none, key in ((self.bible1, False, "bible1"), (self.bible2, True, "bible2")):
            combo.blockSignals(True)
            combo.clear()
            if allow_none:
                combo.addItem("(none)", None)
            for bid, name in bibles:
                combo.addItem(name, bid)
            saved = self.cfg.value(key, None)
            idx = combo.findData(int(saved)) if saved not in (None, "") and str(saved).isdigit() else -1
            if idx >= 0:
                combo.setCurrentIndex(idx)
            elif key == "bible2" and len(bibles) > 1:
                combo.setCurrentIndex(2)  # second real Bible
            combo.blockSignals(False)
        self.populate_books()
        if self.cur_book is None and self.book_combo.count():
            self._book_picked()

    def populate_books(self):
        bid = self.bible1.currentData()
        self.book_combo.blockSignals(True)
        self.book_combo.clear()
        if bid is not None:
            for num, name in sorted(self.db.book_names(bid).items()):
                eng, loc = english_name(num), (name or "").strip()
                label = eng if (not loc or loc.lower() == eng.lower()) else f"{eng}  ({loc})"
                self.book_combo.addItem(label, num)
        i = self.book_combo.findData(self.cur_book) if self.cur_book else -1
        self.book_combo.setCurrentIndex(i if i >= 0 else 0)
        self.book_combo.blockSignals(False)

    def _bible_changed(self):
        self.cfg.setValue("bible1", self.bible1.currentData())
        self.cfg.setValue("bible2", self.bible2.currentData())
        had_sel = bool(self.verse_list.selectedItems())
        v1, v2 = self.vfrom.currentData(), self.vto.currentData()
        keep_book, keep_ch = self.cur_book, self.cur_chapter
        self.populate_books()
        if keep_book and self.book_combo.findData(keep_book) >= 0:
            if self.load_chapter(keep_book, keep_ch or 1, v1 if had_sel else None, v2 if had_sel else None) \
                    and had_sel:
                self.live_bible()
        elif self.book_combo.count():
            self._book_picked()

    def _layout_changed(self):
        mode = self.layout_combo.currentData()
        self.cfg.setValue("layout_mode", mode)
        self.out.configure(mode=mode)

    def _book_picked(self, _i=None):
        num, bid = self.book_combo.currentData(), self.bible1.currentData()
        if num is not None and bid is not None:
            chs = self.db.chapters(bid, num)
            if chs:
                self.load_chapter(num, chs[0])

    def _chapter_picked(self, _i=None):
        ch, num = self.chapter_combo.currentData(), self.book_combo.currentData()
        if ch is not None and num is not None:
            self.load_chapter(num, ch)

    def _range_changed(self, _i=None):
        if self.vfrom.currentIndex() < 0:
            return
        if self.vto.currentIndex() < self.vfrom.currentIndex():
            was = self.vto.blockSignals(True)
            self.vto.setCurrentIndex(self.vfrom.currentIndex())
            self.vto.blockSignals(was)
        self._apply_range()

    def _apply_range(self):
        v1, v2 = self.vfrom.currentData(), self.vto.currentData()
        if v1 is None:
            return
        v2 = v1 if v2 is None or v2 < v1 else v2
        self.verse_list.blockSignals(True)
        self.verse_list.clearSelection()
        first = None
        for i in range(self.verse_list.count()):
            it = self.verse_list.item(i)
            on = v1 <= it.data(Qt.UserRole) <= v2
            it.setSelected(on)
            if on and first is None:
                first = it
        if first:       # the keyboard (Up/Down) starts from the first shown verse
            self.verse_list.setCurrentItem(first, QItemSelectionModel.NoUpdate)
        self.verse_list.blockSignals(False)
        if first:
            self.verse_list.scrollToItem(first, QAbstractItemView.PositionAtTop)
        self.live_bible()

    def _set_vcombos(self, v1, v2):
        for c, v in ((self.vfrom, v1), (self.vto, v2)):
            was = c.blockSignals(True)
            i = c.findData(v)
            if i >= 0:
                c.setCurrentIndex(i)
            c.blockSignals(was)

    def _sync_nav(self, book, chapter, rows, v1, v2):
        combos = (self.book_combo, self.chapter_combo, self.vfrom, self.vto)
        prev = [c.blockSignals(True) for c in combos]
        i = self.book_combo.findData(book)
        if i >= 0:
            self.book_combo.setCurrentIndex(i)
        chs = self.db.chapters(self.bible1.currentData(), book)
        if [self.chapter_combo.itemData(k) for k in range(self.chapter_combo.count())] != chs:
            self.chapter_combo.clear()
            for c in chs:
                self.chapter_combo.addItem(str(c), c)
        self.chapter_combo.setCurrentIndex(max(0, self.chapter_combo.findData(chapter)))
        self.vfrom.clear()
        self.vto.clear()
        for v, _t in rows:
            self.vfrom.addItem(str(v), v)
            self.vto.addItem(str(v), v)
        first = rows[0][0]
        self._set_vcombos(v1 or first, v2 or v1 or first)
        for c, p in zip(combos, prev):
            c.blockSignals(p)

    def import_bible(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Choose Bible XML file(s)", "", "XML files (*.xml);;All files (*)")
        for p in paths:
            try:
                name, books, verses = parse_bible(p)
                if self.db.bible_exists(name):
                    box = QMessageBox(self)
                    box.setWindowTitle("Bible already imported")
                    box.setText(f"A Bible named '{name}' is already imported.")
                    replace = box.addButton("Replace it", QMessageBox.AcceptRole)
                    both = box.addButton("Keep both", QMessageBox.ActionRole)
                    box.addButton(QMessageBox.Cancel)
                    box.exec()
                    if box.clickedButton() is both:
                        name = self.db.unique_name(name)
                    elif box.clickedButton() is not replace:
                        continue
                self.db.add_bible(name, books, verses)
                self.status.setText(f"Imported '{name}': {len(verses)} verses")
            except Exception as ex:  # show the problem instead of crashing
                QMessageBox.warning(self, "Import failed", f"{Path(p).name}\n\n{ex}")
        self.refresh_bibles()

    def remove_bible(self):
        bid = self.bible1.currentData()
        if bid is None:
            return
        if QMessageBox.question(self, "Remove Bible", f"Remove '{self.bible1.currentText()}'?") \
                == QMessageBox.Yes:
            self.db.delete_bible(bid)
            self.cur_book = self.cur_chapter = None
            self.verse_list.clear()
            self.refresh_bibles()

    def open_navigator(self):
        bid = self.bible1.currentData()
        if bid is None:
            self.status.setText("Import a Bible first.")
            return
        names1 = self.db.book_names(bid)
        bid2 = self.bible2.currentData()
        names2 = self.db.book_names(bid2) if bid2 is not None else {}
        books = []
        for num in sorted(names1):
            eng = english_name(num)
            loc = ""
            for n in (names1.get(num), names2.get(num)):
                if n and n.strip().lower() != eng.lower():
                    loc = n.strip()
                    break
            books.append((num, eng, loc))
        dlg = NavigatorDialog(self, books, lambda n: self.db.chapters(bid, n))
        if dlg.exec() == QDialog.Accepted and dlg.book and dlg.chapter:
            self.search.setText(f"{dlg.book_name} {dlg.chapter}")
            self.load_chapter(dlg.book, dlg.chapter)

    def do_search(self):
        ref = parse_reference(self.search.text())
        if not ref:
            self.status.setText("Could not read that reference.")
            return
        book_txt, ch, v1, v2 = ref
        cands = book_candidates(book_txt, self.db.all_book_aliases())
        if not cands:
            self.status.setText(f"Unknown book: {book_txt}")
            return
        if len(cands) > 1:
            names = ", ".join(english_name(n) for n in cands[:6])
            self.status.setText(f"'{book_txt}' could be: {names}. Type a few more letters.")
            return
        book = cands[0]
        if not self.load_chapter(book, ch if ch is not None else 1, v1, v2):
            return
        self.live_bible()

    def load_chapter(self, book, chapter, v1=None, v2=None):
        bid = self.bible1.currentData()
        if bid is None:
            self.status.setText("Import a Bible first.")
            return False
        rows = self.db.chapter(bid, book, chapter)
        if not rows:
            self.status.setText("That chapter was not found in Bible 1.")
            return False
        self.cur_book, self.cur_chapter = book, chapter
        self.verse_list.blockSignals(True)
        self.verse_list.clear()
        first = None
        for v, t in rows:
            it = QListWidgetItem(f"{v}   {t}")
            it.setData(Qt.UserRole, v)
            self.verse_list.addItem(it)
            if v1 is not None and v1 <= v <= (v2 or v1):
                it.setSelected(True)
                first = first or it
        if first:
            self.verse_list.setCurrentItem(first, QItemSelectionModel.NoUpdate)
        self.verse_list.blockSignals(False)
        if first:
            self.verse_list.scrollToItem(first, QAbstractItemView.PositionAtTop)
        self._sync_nav(book, chapter, rows, v1, v2)
        self.status.setText(f"{self._book_label(bid, book)} {chapter}")
        return True

    def _book_label(self, bid, book):
        return self.db.book_name(bid, book) or english_name(book)

    def live_bible(self):
        sel = sorted(i.data(Qt.UserRole) for i in self.verse_list.selectedItems())
        if not sel or self.cur_book is None:
            return
        v1, v2 = sel[0], sel[-1]
        self._set_vcombos(v1, v2)
        blocks, seen = [], set()
        for combo in (self.bible1, self.bible2):
            bid = combo.currentData()
            if bid is None or bid in seen:      # never show the same Bible twice
                continue
            seen.add(bid)
            rows = self.db.verses(bid, self.cur_book, self.cur_chapter, v1, v2)
            if not rows:
                continue
            if len(rows) == 1:
                body = html.escape(rows[0][1])
            else:
                body = " ".join(f"<sup>{v}</sup> {html.escape(t)}" for v, t in rows)
            ref = f"{html.escape(self._book_label(bid, self.cur_book))} {self.cur_chapter}:{v1}"
            if v2 != v1:
                ref += f"-{v2}"
            blocks.append({"body": body, "ref": ref})
        self.out.show_blocks(blocks)

    # ================= Songs tab =================
    def _build_songs_tab(self):
        w = QWidget()
        lay = QHBoxLayout(w)
        left = QVBoxLayout()
        self.song_search = QLineEdit()
        self.song_search.setPlaceholderText("Search by number, name or words...")
        self.song_search.textChanged.connect(lambda _t: self.refresh_songs())
        self.song_list = QListWidget()
        self.song_list.currentItemChanged.connect(self.song_selected)
        btns = QHBoxLayout()
        for text, fn in (("Add song", self.add_song), ("Edit", self.edit_song), ("Delete", self.delete_song)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            btns.addWidget(b)
        left.addWidget(self.song_search)
        left.addWidget(self.song_list, 1)
        left.addLayout(btns)

        right = QVBoxLayout()
        hdr = QHBoxLayout()
        self.song_header = QLabel("")
        self.song_header.setStyleSheet("font-weight:bold; font-size:16px;")
        self.both_check = QCheckBox("Show both languages")
        self.both_check.setChecked(True)
        self.both_check.toggled.connect(self._both_toggled)
        hdr.addWidget(self.song_header, 1)
        hdr.addWidget(self.both_check)
        right.addLayout(hdr)
        self.slide_list = QListWidget()
        self.slide_list.setWordWrap(True)
        self.slide_list.setSpacing(6)
        self.slide_list.setStyleSheet(
            "QListWidget{font-size:15px;}"
            "QListWidget::item{background:#eceff3; border-radius:8px; padding:10px;}"
            "QListWidget::item:selected{background:#bcd8ff; color:#000;}")
        self.slide_list.currentItemChanged.connect(self.slide_clicked)
        self.slide_list.itemClicked.connect(lambda it: self.slide_clicked(it, None))
        right.addWidget(self.slide_list, 1)
        right.addWidget(QLabel("Click a slide to show it. Up/Down keys move to the next slide."))
        lay.addLayout(left, 1)
        lay.addLayout(right, 2)
        return w

    def refresh_songs(self, select_id=None):
        self.song_list.blockSignals(True)
        self.song_list.clear()
        target = None
        for sid, title, lyrics, number, lyrics2 in self.db.songs(self.song_search.text()):
            it = QListWidgetItem(f"{number}   {title}" if number else title)
            it.setData(Qt.UserRole, (sid, title, lyrics, number, lyrics2))
            self.song_list.addItem(it)
            if sid == select_id:
                target = it
        self.song_list.blockSignals(False)
        if target:
            self.song_list.setCurrentItem(target)
        else:
            self.slide_list.clear()
            self.song_header.setText("")

    def song_selected(self, item, _prev=None):
        self.slide_list.clear()
        if not item:
            self.song_header.setText("")
            return
        _sid, title, lyrics, number, lyrics2 = item.data(Qt.UserRole)
        self.song_header.setText(f"{number}  -  {title}" if number else title)
        s1, s2 = split_slides(lyrics), split_slides(lyrics2)
        for i in range(max(len(s1), len(s2))):
            a = s1[i] if i < len(s1) else ""
            b = s2[i] if i < len(s2) else ""
            text = f"{i + 1}   {a}" + (f"\n\n{b}" if b else "")
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, (a, b))
            self.slide_list.addItem(it)

    def slide_clicked(self, item, _prev=None):
        if not item:
            return
        a, b = item.data(Qt.UserRole)
        parts = [a] + ([b] if self.both_check.isChecked() else [])
        blocks = [{"body": "<br>".join(html.escape(line) for line in t.split("\n")), "ref": ""}
                  for t in parts if t]
        self.out.show_blocks(blocks)

    def _both_toggled(self, _on):
        it = self.slide_list.currentItem()
        if it:
            self.slide_clicked(it)

    def add_song(self):
        d = SongDialog(self)
        if d.exec() == QDialog.Accepted:
            number, title, lyrics, lyrics2 = d.values()
            if title and lyrics:
                sid = self.db.save_song(title, lyrics, number=number, lyrics2=lyrics2)
                self.song_search.blockSignals(True)
                self.song_search.clear()
                self.song_search.blockSignals(False)
                self.refresh_songs(select_id=sid)

    def edit_song(self):
        it = self.song_list.currentItem()
        if not it:
            return
        sid, title, lyrics, number, lyrics2 = it.data(Qt.UserRole)
        d = SongDialog(self, number, title, lyrics, lyrics2)
        if d.exec() == QDialog.Accepted:
            n, t, l1, l2 = d.values()
            if t and l1:
                self.db.save_song(t, l1, sid, number=n, lyrics2=l2)
                self.refresh_songs(select_id=sid)

    def delete_song(self):
        it = self.song_list.currentItem()
        if it and QMessageBox.question(self, "Delete song", f"Delete '{it.text()}'?") == QMessageBox.Yes:
            self.db.delete_song(it.data(Qt.UserRole)[0])
            self.refresh_songs()

    # ================= Backgrounds tab =================
    def _build_bg_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        self.bg_list = QListWidget()
        self.bg_list.setViewMode(QListWidget.IconMode)
        self.bg_list.setIconSize(QSize(160, 90))
        self.bg_list.setResizeMode(QListWidget.Adjust)
        self.bg_list.setMovement(QListWidget.Static)
        self.bg_list.itemClicked.connect(self.bg_clicked)
        row = QHBoxLayout()
        add = QPushButton("Add images / videos...")
        add.clicked.connect(self.add_backgrounds)
        rem = QPushButton("Remove selected")
        rem.clicked.connect(self.remove_background)
        none = QPushButton("No background (black)")
        none.clicked.connect(self.no_background)
        for b in (add, rem, none):
            row.addWidget(b)
        lay.addWidget(self.bg_list, 1)
        lay.addLayout(row)
        return w

    def refresh_backgrounds(self):
        self.bg_list.clear()
        play = self.style().standardIcon(QStyle.SP_MediaPlay)
        for bid, path, kind in self.db.backgrounds():
            icon = play
            if kind == "image":
                pm = QPixmap(path)
                if not pm.isNull():
                    icon = QIcon(pm.scaled(160, 90, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            it = QListWidgetItem(icon, Path(path).name)
            it.setData(Qt.UserRole, (bid, path, kind))
            self.bg_list.addItem(it)

    def add_backgrounds(self):
        exts = " ".join(f"*{e}" for e in sorted(IMAGE_EXT | VIDEO_EXT))
        paths, _ = QFileDialog.getOpenFileNames(self, "Choose images or videos", "", f"Media ({exts})")
        for p in paths:
            try:
                self.db.add_background(p)
            except Exception as ex:
                QMessageBox.warning(self, "Could not add", str(ex))
        self.refresh_backgrounds()

    def remove_background(self):
        it = self.bg_list.currentItem()
        if not it:
            return
        bid, path, _kind = it.data(Qt.UserRole)
        if self.out.bg_path == path:        # on screen now: let go of the file first
            self.out.set_background(None)
            self.cfg.setValue("bg", "")
        self.db.delete_background(bid)
        self.refresh_backgrounds()

    def bg_clicked(self, item):
        _, path, kind = item.data(Qt.UserRole)
        self.out.set_background(path, kind)
        self.cfg.setValue("bg", path)
        self.cfg.setValue("bg_kind", kind)

    def no_background(self):
        self.out.set_background(None, None)
        self.cfg.setValue("bg", "")

    def _restore_background(self):
        path, kind = self.cfg.value("bg", ""), self.cfg.value("bg_kind", "")
        if path and Path(path).exists():
            self.out.set_background(path, kind)

    # ================= Bundled Bibles =================
    def import_bundled(self):
        """Import Bible XML files found in the `bibles` folders. Each file is imported once;
        a Bible you remove later does not come back. Problems are reported in one message."""
        errors, imported = [], 0
        for folder in bible_folders():
            if not folder.is_dir():
                continue
            for p in sorted(folder.glob("*.xml")):
                key = f"{p.name}:{p.stat().st_size}"
                if self.db.bundled_seen(key):
                    continue
                self.status.setText(f"Importing {p.name} (first start only, please wait)...")
                QApplication.processEvents()
                try:
                    name, books, verses = parse_bible(p)
                    if not self.db.bible_exists(name):
                        self.db.add_bible(name, books, verses)
                        imported += 1
                except Exception as ex:
                    errors.append(f"{p.name}: {ex}")
                self.db.mark_bundled(key)       # failed files too: not retried until the file changes
        if imported:
            self.refresh_bibles()
        self.status.setText(f"Imported {imported} Bible(s)." if imported else "")
        if errors:
            QMessageBox.warning(self, "Some Bibles could not be imported", "\n\n".join(errors))

    # ================= About tab =================
    def _build_about_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lbl = QLabel(about_html())
        lbl.setTextFormat(Qt.RichText)
        lbl.setOpenExternalLinks(True)
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        lay.addWidget(lbl, 1)
        return w

    # ================= Display tab =================
    def _build_display_tab(self):
        w = QWidget()
        form = QFormLayout(w)
        self.font_spin = QSpinBox()
        self.font_spin.setRange(24, 200)
        self.font_spin.setValue(int(self.cfg.value("font", 72)))
        self.font_spin.valueChanged.connect(self.apply_style)
        self.dim_slider = QSlider(Qt.Horizontal)
        self.dim_slider.setRange(0, 85)
        self.dim_slider.setValue(int(self.cfg.value("dim", 35)))
        self.dim_slider.valueChanged.connect(self.apply_style)

        self.c1 = self.cfg.value("color1", self.cfg.value("color", "#ffffff"))
        self.c2 = self.cfg.value("color2", self.c1)
        self.cref = self.cfg.value("refcolor", "#ffd966")
        self.c1_btn, self.c2_btn, self.cref_btn = QPushButton(), QPushButton(), QPushButton()
        for btn, key in ((self.c1_btn, "c1"), (self.c2_btn, "c2"), (self.cref_btn, "cref")):
            btn.clicked.connect(lambda _=False, k=key: self.pick_color(k))
        reset = QPushButton("Reset colors")
        reset.clicked.connect(self.reset_colors)

        self.ref_each_check = QCheckBox("Show the reference under each language (otherwise once, at the bottom)")
        self.ref_each_check.setChecked(str(self.cfg.value("ref_each", "false")).lower() == "true")
        self.ref_each_check.toggled.connect(self.apply_style)

        form.addRow("Maximum text size (shrinks automatically for long text):", self.font_spin)
        form.addRow("Darken background (%):", self.dim_slider)
        form.addRow("Language 1 text color (Bible 1 / song language 1):", self.c1_btn)
        form.addRow("Language 2 text color (Bible 2 / song language 2):", self.c2_btn)
        form.addRow("Reference color (e.g. John 3:16):", self.cref_btn)
        form.addRow(reset)
        form.addRow(self.ref_each_check)
        self._paint_swatches()
        return w

    def _paint_swatches(self):
        for btn, col in ((self.c1_btn, self.c1), (self.c2_btn, self.c2), (self.cref_btn, self.cref)):
            c = QColor(col)
            lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
            btn.setText(f"{col}   (click to change)")
            btn.setStyleSheet(f"background:{col}; color:{'#000' if lum > 150 else '#fff'}; padding:8px;")

    def pick_color(self, key):
        c = QColorDialog.getColor(QColor(getattr(self, key)), self, "Choose color")
        if c.isValid():
            setattr(self, key, c.name())
            self._paint_swatches()
            self.apply_style()

    def reset_colors(self):
        self.c1 = self.c2 = "#ffffff"
        self.cref = "#ffd966"
        self._paint_swatches()
        self.apply_style()

    def apply_style(self):
        each = self.ref_each_check.isChecked()
        for k, v in (("font", self.font_spin.value()), ("dim", self.dim_slider.value()),
                     ("color1", self.c1), ("color2", self.c2), ("refcolor", self.cref),
                     ("ref_each", "true" if each else "false")):
            self.cfg.setValue(k, v)
        self.out.configure(font=self.font_spin.value(), colors=(self.c1, self.c2), ref_color=self.cref,
                           dim=self.dim_slider.value() / 100, mode=self.layout_combo.currentData(),
                           ref_each=each)

    def closeEvent(self, e):
        self.out.player.stop()
        self.out.close()
        super().closeEvent(e)
