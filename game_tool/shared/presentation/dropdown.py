from PySide6.QtWidgets import QComboBox

from .icon_sound import play_icon_sound


class GameComboBox(QComboBox):
    def showPopup(self):
        was_visible = self.view().isVisible()
        super().showPopup()
        if not was_visible and self.view().isVisible():
            play_icon_sound("download")
