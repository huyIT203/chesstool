import ctypes
import sys
from ctypes import wintypes

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QApplication, QWidget

from game_tool.shared.infrastructure.screen import capture


class ScreenOverlay(QWidget):
    badge = None

    def __init__(self):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setStyleSheet("background: transparent;")
        self.move = None
        self.black_bottom = False
        self.last_drawing = None

    def show_move(self, region, move, black_bottom, captured=None):
        drawing = (
            region["left"],
            region["top"],
            region["width"],
            region["height"],
            move,
            black_bottom,
            captured,
            self.badge,
        )
        if self.isVisible() and drawing == self.last_drawing:
            return
        self.last_drawing = drawing
        self.captured = captured
        ratio = QApplication.primaryScreen().devicePixelRatio()
        self.setGeometry(
            round(region["left"] / ratio),
            round(region["top"] / ratio),
            round(region["width"] / ratio),
            round(region["height"] / ratio),
        )
        self.move, self.black_bottom = move, black_bottom
        self.show()
        self.update()

    def capture_board(self, region):
        if self.isVisible() and sys.platform == "win32":
            user32 = ctypes.windll.user32
            set_affinity = user32.SetWindowDisplayAffinity
            set_affinity.argtypes = [wintypes.HWND, wintypes.DWORD]
            set_affinity.restype = wintypes.BOOL
            hwnd = int(self.winId())
            # Exclude only this overlay from the recognition screenshot.
            # Restore regular capture behavior immediately afterwards so
            # user screenshots can still include the annotations.
            if set_affinity(hwnd, 0x11):
                try:
                    ctypes.windll.dwmapi.DwmFlush()
                    return capture(region)
                finally:
                    set_affinity(hwnd, 0)
                    ctypes.windll.dwmapi.DwmFlush()
        if self.isVisible():
            self.hide()
            if sys.platform == "win32":
                ctypes.windll.dwmapi.DwmFlush()
        return capture(region)

    def paintEvent(self, event):
        if self.move or self.badge:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            self.paint_annotations(painter, QRectF(self.rect()))

    def paint_annotations(self, painter, rect):
        raise NotImplementedError
