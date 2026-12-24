"""Compatibility entry point; the game menu lives in launcher.py."""

import sys

from game_tool.games.chess.presentation.window import ChessWindow as MainWindow
from launcher import main

__all__ = ["MainWindow", "main"]

if __name__ == "__main__":
    sys.exit(main())
