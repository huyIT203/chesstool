from PySide6.QtCore import QSettings, QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QPushButton

from game_tool.config import PROJECT_ROOT

from .icon_sound import play_icon_sound


class HeaderButton(QPushButton):
    def __init__(self, window, icon, label):
        super().__init__(window)
        assets = PROJECT_ROOT / "assets" / "jiggicons"
        self.setIcon(QIcon(str(assets / f"{icon}.svg")))
        self.setIconSize(QSize(21, 21))
        self.setFixedSize(36, 36)
        self.setStyleSheet(
            "QPushButton { padding: 0; } QPushButton:checked { border-bottom: 3px solid #FF3EA5; }"
        )
        self.setToolTip(label)
        self.setAccessibleName(label)
        self.clicked.connect(lambda: play_icon_sound(icon))


class PinButton(HeaderButton):
    def __init__(self, window):
        super().__init__(window, "pin", "Ghim cửa sổ")
        self.target = window
        self.settings = QSettings("GameTool", "Launcher")
        self.setCheckable(True)
        self.setToolTip("Giữ cửa sổ phía trên các ứng dụng khác")
        self.sync()
        self.clicked.connect(self.toggle_pin)

    def sync(self):
        pinned = self.settings.value("windows/pinned", True, type=bool)
        self.setChecked(pinned)
        label = "Bỏ ghim cửa sổ" if pinned else "Ghim cửa sổ"
        self.setToolTip(label)
        self.setAccessibleName(label)
        self.target.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, pinned)

    def toggle_pin(self, pinned):
        self.settings.setValue("windows/pinned", pinned)
        self.sync()
        self.target.show()
