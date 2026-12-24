"""Register game modules here when adding another tool."""

import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from game_tool.config import PROJECT_ROOT
from game_tool.games.chess.presentation.window import ChessWindow
from game_tool.games.xiangqi.presentation.window import XiangqiWindow
from game_tool.shared.presentation.menu import GameMenu
from game_tool.shared.presentation.theme import apply_theme


def main():
    application = QApplication(sys.argv)
    apply_theme(application)
    application.setWindowIcon(
        QIcon(str(PROJECT_ROOT / "assets" / "game-tool-bordered.ico"))
    )
    menu = GameMenu(
        [
            (
                "Cờ vua",
                QIcon(str(PROJECT_ROOT / "assets" / "chess-menu.png")),
                ChessWindow,
            ),
            (
                "Cờ tướng",
                QIcon(str(PROJECT_ROOT / "assets" / "xiangqi-menu.png")),
                XiangqiWindow,
            ),
        ]
    )
    menu.show()
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
