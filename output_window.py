"""The window that goes on the HDMI display: background + auto-fitted text."""
from PySide6.QtCore import Qt, QSizeF, QUrl, Signal
from PySide6.QtGui import QColor, QFont, QPixmap, QBrush
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QGraphicsVideoItem
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QGraphicsPixmapItem,
                               QGraphicsRectItem, QGraphicsScene, QGraphicsTextItem,
                               QGraphicsView)


class OutputWindow(QGraphicsView):
    message = Signal(str)     # text for the operator's status line
    closed = Signal()         # the output window was closed (e.g. with its X)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Church Presenter - Output")
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setBackgroundBrush(QBrush(QColor("black")))

        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self.pix = QGraphicsPixmapItem()
        self.video = QGraphicsVideoItem()
        self.video.setAspectRatioMode(Qt.KeepAspectRatioByExpanding)
        self.dim = QGraphicsRectItem()
        self.dim.setPen(Qt.NoPen)
        self.text = QGraphicsTextItem()
        self.text.setFont(QFont("Segoe UI"))
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(12)
        shadow.setOffset(3, 3)
        shadow.setColor(QColor(0, 0, 0, 230))
        self.text.setGraphicsEffect(shadow)
        self.curtain = QGraphicsRectItem()
        self.curtain.setBrush(QColor("black"))
        self.curtain.setPen(Qt.NoPen)
        self.curtain.setVisible(False)
        for z, item in enumerate((self.pix, self.video, self.dim, self.text, self.curtain)):
            item.setZValue(z)
            self._scene.addItem(item)

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoOutput(self.video)
        self.player.setLoops(QMediaPlayer.Loops.Infinite)
        self.player.errorOccurred.connect(self._media_error)
        self.bg_path = None

        self._pixmap = None
        self.blocks = []          # [{"body": html, "ref": str}]
        self.max_font = 72        # px at 1080p height
        self.colors = ("#ffffff", "#ffffff")   # language 1, language 2
        self.ref_color = "#ffd966"
        self.ref_each = False     # False: reference shown once; True: under each language
        self.dim_amount = 0.35
        self.mode = "stacked"     # "stacked" (up and down) or "side"
        self._apply_dim()

    # ---------- public API ----------
    def configure(self, font=None, colors=None, ref_color=None, dim=None, mode=None, ref_each=None):
        if font is not None:
            self.max_font = font
        if colors is not None:
            self.colors = tuple(colors)
        if ref_color is not None:
            self.ref_color = ref_color
        if dim is not None:
            self.dim_amount = dim
            self._apply_dim()
        if mode is not None:
            self.mode = mode
        if ref_each is not None:
            self.ref_each = ref_each
        self.render_text()

    def show_blocks(self, blocks):
        self.blocks = blocks
        self.render_text()

    def clear_text(self):
        self.show_blocks([])

    def set_black(self, on: bool):
        self.curtain.setVisible(on)

    def closeEvent(self, e):
        self.closed.emit()
        super().closeEvent(e)

    def _media_error(self, _error, text):
        self.message.emit(f"This video cannot be played ({text}). Try an .mp4 (H.264) file.")

    def set_background(self, path=None, kind=None):
        self.player.stop()
        self.player.setSource(QUrl())       # let go of the file (Windows cannot delete an open file)
        self.bg_path = path or None
        self.video.setVisible(False)
        self._pixmap = None
        self.pix.setPixmap(QPixmap())
        if path and kind == "image":
            pm = QPixmap(path)
            if not pm.isNull():
                self._pixmap = pm
                self._place_pix()
        elif path and kind == "video":
            self.video.setVisible(True)
            self.player.setSource(QUrl.fromLocalFile(path))
            self.player.play()

    def show_on_screen(self, screen, fullscreen=True):
        self.setGeometry(screen.geometry())
        if fullscreen:
            self.setCursor(Qt.BlankCursor)
            self.showFullScreen()
        else:
            self.unsetCursor()
            self.resize(960, 540)
            self.show()

    # ---------- internals ----------
    def _apply_dim(self):
        self.dim.setBrush(QColor(0, 0, 0, int(255 * self.dim_amount)))

    def _place_pix(self):
        if self._pixmap is None:
            return
        w, h = self.viewport().width(), self.viewport().height()
        if w < 2 or h < 2:
            return
        scaled = self._pixmap.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        self.pix.setPixmap(scaled)
        self.pix.setPos((w - scaled.width()) / 2, (h - scaled.height()) / 2)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        w, h = self.viewport().width(), self.viewport().height()
        self._scene.setSceneRect(0, 0, w, h)
        self.video.setSize(QSizeF(w, h))
        self.dim.setRect(0, 0, w, h)
        self.curtain.setRect(0, 0, w, h)
        self._place_pix()
        self.render_text()

    def _html(self, size):
        ref_size = max(10, int(size * 0.5))

        def text_div(b, i):
            col = self.colors[min(i, 1)]
            return (f'<div align="center" style="font-size:{size}px; color:{col}; '
                    f'line-height:115%;">{b["body"]}</div>')

        def ref_div(r):
            return (f'<div align="center" style="font-size:{ref_size}px; color:{self.ref_color}; '
                    f'font-weight:bold;"><i>{r}</i></div>')

        once_ref = next((b.get("ref", "") for b in self.blocks if b.get("ref")), "")
        each = self.ref_each

        if self.mode == "side" and len(self.blocks) == 2:
            cells = ""
            for i, b in enumerate(self.blocks):
                inner = text_div(b, i) + (ref_div(b["ref"]) if each and b.get("ref") else "")
                cells += f'<td width="50%" align="center" valign="top">{inner}</td>'
            row2 = ""
            if not each and once_ref:
                row2 = f'<tr><td colspan="2" align="center">{ref_div(once_ref)}</td></tr>'
            return (f'<table width="100%" cellspacing="0" cellpadding="12">'
                    f'<tr>{cells}</tr>{row2}</table>')

        gap = f'<div style="font-size:{int(size * 0.4)}px;">&nbsp;</div>'
        parts = []
        for i, b in enumerate(self.blocks):
            part = text_div(b, i)
            if each and b.get("ref"):
                part += ref_div(b["ref"])
            parts.append(part)
        out = gap.join(parts)
        if not each and once_ref:
            out += gap + ref_div(once_ref)
        return out

    def render_text(self):
        w, h = self.viewport().width(), self.viewport().height()
        if not self.blocks or w < 50 or h < 50:
            self.text.setPlainText("")
            return
        avail_w, avail_h = w * 0.86, h * 0.84
        size = max(16, self.max_font * h / 1080)
        self.text.setTextWidth(avail_w)
        while True:
            self.text.setHtml(self._html(int(size)))
            if self.text.boundingRect().height() <= avail_h or size <= 14:
                break
            size *= 0.93
        bh = self.text.boundingRect().height()
        self.text.setPos((w - avail_w) / 2, (h - bh) / 2)
