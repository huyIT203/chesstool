import chess
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

from game_tool.shared.presentation.dropdown import GameComboBox

from .board import BoardPreview, render_board_image


class ReplayDialog(QDialog):
    def __init__(self, recordings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Xem lại thế cờ")
        self.resize(820, 610)
        self.recordings = recordings
        layout = QVBoxLayout(self)
        self.sessions = GameComboBox()
        for session in recordings:
            stamp = session["started"].replace("T", "  ")
            self.sessions.addItem(f"{stamp}  ·  {len(session['positions'])} thế cờ")
        layout.addWidget(self.sessions)
        body = QHBoxLayout()
        self.preview = BoardPreview()
        body.addWidget(self.preview, 3)
        self.moves = QListWidget()
        body.addWidget(self.moves, 2)
        layout.addLayout(body, 1)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)
        navigation = QHBoxLayout()
        self.previous = QPushButton("‹ Nước trước")
        self.following = QPushButton("Nước sau ›")
        self.previous.clicked.connect(
            lambda: self.moves.setCurrentRow(self.moves.currentRow() - 1)
        )
        self.following.clicked.connect(
            lambda: self.moves.setCurrentRow(self.moves.currentRow() + 1)
        )
        navigation.addWidget(self.previous)
        navigation.addWidget(self.following)
        layout.addLayout(navigation)
        self.sessions.currentIndexChanged.connect(self.select_session)
        self.moves.currentRowChanged.connect(self.show_position)
        self.select_session(0)

    def select_session(self, index):
        self.moves.blockSignals(True)
        self.moves.clear()
        for number, entry in enumerate(self.recordings[index]["positions"], 1):
            label = entry.get("san") or entry.get("label", "Thế cờ")
            self.moves.addItem(f"{number:02d}  {label}  {entry.get('grade') or ''}")
        self.moves.blockSignals(False)
        self.moves.setCurrentRow(0)

    def show_position(self, index):
        entries = self.recordings[self.sessions.currentIndex()]["positions"]
        if not 0 <= index < len(entries):
            return
        entry = entries[index]
        board = chess.Board(entry["fen"])
        flipped = self.recordings[self.sessions.currentIndex()]["black_bottom"]
        move = chess.Move.from_uci(entry["move"]) if entry.get("move") else None
        suggestion = (
            chess.Move.from_uci(entry["suggestion"])
            if entry.get("suggestion")
            else None
        )
        self.preview.badge = (
            (move.to_square, entry["grade"]) if move and entry.get("grade") else None
        )
        self.preview.show_image(
            render_board_image(board, flipped, move), flipped, suggestion
        )
        turn = "Trắng" if board.turn else "Đen"
        hint = (
            f"  ·  Gợi ý đã lưu: {board.san(suggestion)}"
            if suggestion and suggestion in board.legal_moves
            else ""
        )
        self.detail.setText(f"{index + 1}/{len(entries)}  ·  Lượt {turn}{hint}")
        self.previous.setEnabled(index > 0)
        self.following.setEnabled(index + 1 < len(entries))
