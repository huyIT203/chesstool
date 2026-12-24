"""The shared entry point for independent game tools."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from game_tool.shared.palette import CREAM_LIGHT, HOT_PINK
from game_tool.shared.presentation.pin import PinButton


class GameTile(QToolButton):
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        bounds = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(bounds, 17, 17)
        painter.setClipPath(path)
        image = self.icon().pixmap(self.size(), self.devicePixelRatioF())
        painter.drawPixmap(bounds, image, QRectF(image.rect()))
        painter.setClipping(False)
        accent = self.underMouse() or self.hasFocus()
        painter.setPen(QPen(QColor(HOT_PINK if accent else CREAM_LIGHT), 2))
        painter.drawPath(path)


class GameMenu(QMainWindow):
    def __init__(self, games):
        super().__init__()
        self.setWindowTitle("Game Tool")
        rows = (len(games) + 1) // 2
        self.resize(405, min(650, 104 + rows * 198))
        self.active_game = None
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(26, 26, 26, 26)
        layout.setSpacing(14)
        title = QLabel("Game Tool")
        title.setObjectName("title")
        header = QHBoxLayout()
        header.addWidget(title, 1)
        self.pin = PinButton(self)
        self.pin.setObjectName("menuPin")
        header.addWidget(self.pin)
        layout.addLayout(header)
        scroll = QScrollArea()
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        container = QWidget()
        grid = QGridLayout(container)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(14)
        grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        for index, (name, icon, factory) in enumerate(games):
            tile = QWidget()
            tile_layout = QVBoxLayout(tile)
            tile_layout.setContentsMargins(0, 0, 0, 0)
            tile_layout.setSpacing(7)
            button = GameTile()
            button.setObjectName("gameTile")
            button.setIcon(icon)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            button.setFixedSize(160, 160)
            button.setAccessibleName(name)
            button.clicked.connect(
                lambda checked=False, make=factory: self.open_game(make)
            )
            tile_layout.addWidget(button)
            label = QLabel(name)
            label.setObjectName("gameName")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tile_layout.addWidget(label)
            grid.addWidget(tile, index // 2, index % 2)
        scroll.setWidget(container)
        layout.addWidget(scroll, 1)

    def open_game(self, factory):
        if self.active_game is not None:
            return
        game = factory()
        game.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        game.back_requested.connect(self.return_to_menu)
        game.closed.connect(self.game_closed)
        self.active_game = game
        game.show()
        self.hide()

    def game_closed(self):
        if self.active_game is not None:
            self.active_game = None
            QApplication.quit()

    def return_to_menu(self):
        game = self.active_game
        self.active_game = None
        self.pin.sync()
        self.show()
        self.raise_()
        self.activateWindow()
        game.close()
