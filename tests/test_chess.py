import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import chess
import chess.svg
import cv2
import numpy as np
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from game_tool.games.chess.domain import BoardTracker, board_symbols
from game_tool.games.chess.infrastructure.recognition import (
    PieceRecognizer,
    find_board_bounds,
)
from game_tool.games.chess.infrastructure.recording import (
    GameRecording,
    load_recordings,
)
from game_tool.games.chess.presentation.window import ChessWindow as MainWindow

THEMES = {
    "brown": {},
    "green": {
        "square light": "#eeeed2",
        "square dark": "#769656",
        "square light lastmove": "#baca44",
        "square dark lastmove": "#baca44",
    },
    "blue": {
        "square light": "#dee3e6",
        "square dark": "#8ca2ad",
        "square light lastmove": "#facd59",
        "square dark lastmove": "#a6c784",
    },
    "gray": {
        "square light": "#8c8c8c",
        "square dark": "#444444",
        "square light lastmove": "#a18748",
        "square dark lastmove": "#725d22",
    },
}


def render(board, black_bottom=False, theme="brown", size=512, lastmove=None, **kwargs):
    svg = chess.svg.board(
        board,
        orientation=not black_bottom,
        coordinates=False,
        size=size,
        colors=THEMES[theme],
        lastmove=lastmove,
        **kwargs,
    )
    image = QImage(size, size, QImage.Format.Format_RGB888)
    image.fill(0)
    painter = QPainter(image)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    rgb = np.frombuffer(image.bits(), np.uint8).reshape(size, image.bytesPerLine())
    return cv2.cvtColor(rgb[:, : size * 3].reshape(size, size, 3), cv2.COLOR_RGB2BGR)


def position(moves, fen=chess.STARTING_FEN):
    board = chess.Board(fen)
    for move in moves.split():
        board.push_san(move)
    return board


class RecognitionTests(unittest.TestCase):
    def test_lichess_midgame_with_checked_king(self):
        from game_tool.config import CHESS_TEMPLATES
        from game_tool.games.chess.infrastructure.recognition import identify_board

        for rook, last in (("4", "d8d4"), ("2", "d4d2")):
            board = chess.Board(
                "1n4k1/6p1/1p2Rq1p/1P3p2/5b2/PQ3N2/2R2PPP/1N1K4 w - - 0 1"
            )
            board.set_piece_at(
                chess.parse_square("d" + rook), chess.Piece.from_symbol("r")
            )
            frame = render(
                board, size=704, lastmove=chess.Move.from_uci(last), check=chess.D1
            )
            result = identify_board(
                frame,
                PieceRecognizer(),
                CHESS_TEMPLATES,
                lambda: [render(chess.Board())],
            )
            self.assertIsNotNone(result)
            self.assertEqual(result.board.board_fen(), board.board_fen())
            self.assertEqual(result.board.turn, chess.WHITE)

    def test_detect_board_inside_imprecise_selection(self):
        board = chess.Board()
        exact = render(board, theme="green", size=512)
        padded = np.full((565, 552, 3), (31, 35, 40), dtype=np.uint8)
        padded[13:525, 18:530] = exact
        bounds = find_board_bounds(padded)
        self.assertEqual(bounds, (18, 13, 512, 512))
        x, y, width, height = bounds
        selection = padded[y : y + height, x : x + width]
        recognizer = PieceRecognizer()
        recognizer.calibrate(selection, False)
        result = recognizer.recognize(selection, False)
        self.assertTrue(result.confident)
        self.assertEqual(result.symbols, board_symbols(board))

    def test_themes_orientations_and_highlights(self):
        for theme in THEMES:
            for black_bottom in (False, True):
                for size in (192, 321, 512):
                    with self.subTest(
                        theme=theme, black_bottom=black_bottom, size=size
                    ):
                        board = chess.Board()
                        recognizer = PieceRecognizer()
                        recognizer.calibrate(
                            render(board, black_bottom, theme, size), black_bottom
                        )
                        for san in "e4 e5 Nf3 Nc6 Bb5 a6 Bxc6 dxc6 O-O".split():
                            move = board.push_san(san)
                            result = recognizer.recognize(
                                render(board, black_bottom, theme, size, move),
                                black_bottom,
                            )
                            self.assertEqual(result.symbols, board_symbols(board), san)
                            self.assertTrue(
                                result.confident, (san, result.uncertain_squares)
                            )

    def test_bad_calibrations_preserve_good_templates(self):
        board = chess.Board()
        recognizer = PieceRecognizer()
        image = render(board)
        recognizer.calibrate(image, False)
        original = recognizer.templates
        swapped = board.copy()
        swapped.set_piece_at(chess.B1, chess.Piece(chess.BISHOP, chess.WHITE))
        swapped.set_piece_at(chess.C1, chess.Piece(chess.KNIGHT, chess.WHITE))
        swapped_royals = board.copy()
        swapped_royals.set_piece_at(chess.D1, chess.Piece(chess.KING, chess.WHITE))
        swapped_royals.set_piece_at(chess.E1, chess.Piece(chess.QUEEN, chess.WHITE))
        bad_images = [
            np.zeros_like(image),
            render(position("e4")),
            render(swapped),
            render(swapped_royals),
            render(board, True),
            image[30:, 30:],
        ]
        for index, bad in enumerate(bad_images):
            with self.subTest(index=index):
                with self.assertRaises(ValueError):
                    recognizer.calibrate(bad, False)
                self.assertIs(recognizer.templates, original)

    def test_obscured_and_noisy_frames(self):
        image = render(chess.Board())
        recognizer = PieceRecognizer()
        recognizer.calibrate(image, False)
        noisy = np.clip(
            image.astype(np.int16) + np.random.default_rng(5).normal(0, 3, image.shape),
            0,
            255,
        ).astype(np.uint8)
        result = recognizer.recognize(noisy, False)
        self.assertTrue(result.confident)
        self.assertEqual(result.symbols, board_symbols(chess.Board()))
        obscured = image.copy()
        cv2.rectangle(obscured, (245, 370), (295, 435), (235, 60, 45), -1)
        self.assertFalse(recognizer.recognize(obscured, False).confident)
        self.assertFalse(recognizer.recognize(np.zeros_like(image), False).confident)
        self.assertNotEqual(
            recognizer.recognize(image, True).symbols, board_symbols(chess.Board())
        )

    def test_special_move_images(self):
        positions = [
            position("d5 exd6", "4k3/3p4/8/4P3/8/8/8/4K3 b - - 0 1"),
            position("a8=N", "4k3/P7/8/8/8/8/8/4K3 w - - 0 1"),
            position("O-O O-O-O", "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"),
        ]
        for theme in THEMES:
            for black_bottom in (False, True):
                recognizer = PieceRecognizer()
                recognizer.calibrate(
                    render(chess.Board(), black_bottom, theme), black_bottom
                )
                for board in positions:
                    with self.subTest(
                        theme=theme, black_bottom=black_bottom, move=board.peek()
                    ):
                        result = recognizer.recognize(
                            render(board, black_bottom, theme, lastmove=board.peek()),
                            black_bottom,
                        )
                        self.assertEqual(result.symbols, board_symbols(board))
                        self.assertTrue(result.confident)


class TrackingTests(unittest.TestCase):
    def check_moves(self, fen, moves, expected):
        tracker = BoardTracker()
        tracker.reset(fen)
        target = position(moves, fen)
        self.assertEqual(tracker.update(board_symbols(target)), expected)
        self.assertEqual(
            tracker.board.fen(en_passant="fen"), target.fen(en_passant="fen")
        )
        self.assertEqual(tracker.board.move_stack, target.move_stack)
        self.assertEqual(tracker.update(board_symbols(target)), "unchanged")

    def test_recovery(self):
        self.check_moves(chess.STARTING_FEN, "Nf3 Nc6", "Nf3 Nc6")
        self.check_moves(chess.STARTING_FEN, "e4 d5 exd5", "e4 d5 exd5")

    def test_ambiguous_or_unmatched_preserves_history(self):
        tracker = BoardTracker()
        # e4 e5 and e3 e5 e4 have the same placement but a different turn.
        self.assertEqual(tracker.update(board_symbols(position("e4 e5"))), "ambiguous")
        self.assertEqual(tracker.board.fen(), chess.STARTING_FEN)
        tracker.board.push_san("e4")
        original = tracker.board.copy()
        for moves, expected in [
            ("e5 Nf3 Nc6", "ambiguous"),
            ("e5 Nf3 Nc6 Bb5", "unmatched"),
        ]:
            target = position("e4 " + moves)
            self.assertEqual(tracker.update(board_symbols(target)), expected)
            self.assertEqual(
                tracker.board.fen(en_passant="fen"), original.fen(en_passant="fen")
            )
            self.assertEqual(tracker.board.move_stack, original.move_stack)

    def test_special_moves(self):
        castle = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"
        ep = "4k3/3p4/8/4P3/8/8/8/4K3 b - - 0 1"
        promotion = "4k3/P7/8/8/8/8/8/4K3 w - - 0 1"
        self.check_moves(castle, "O-O", "O-O")
        self.check_moves(castle, "O-O O-O-O", "O-O O-O-O")
        self.check_moves(position("d5", ep).fen(), "exd6", "exd6")
        # The image alone cannot distinguish en passant from d6 exd6.
        tracker = BoardTracker()
        tracker.reset(ep)
        self.assertEqual(
            tracker.update(board_symbols(position("d5 exd6", ep))), "ambiguous"
        )
        self.assertEqual(tracker.board.fen(), ep)
        self.check_moves(promotion, "a8=N", "a8=N")


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_confidence_stability_recovery_and_manual_sync(self):
        window = MainWindow()
        self.addCleanup(window.close)
        window.region = {"left": 0, "top": 0, "width": 512, "height": 512}
        window.recognizer.calibrate(render(chess.Board()), False)
        target = position("Nf3 Nc6")
        image = render(target)
        with patch(
            "game_tool.shared.presentation.overlay.capture",
            side_effect=[
                (image, window.region),
                (np.zeros_like(image), window.region),
                (image, window.region),
                (image, window.region),
                (image, window.region),
            ],
        ):
            for _ in range(3):
                window.read_board()
                self.assertEqual(window.fen.text(), chess.STARTING_FEN)
            window.read_board()
            self.assertEqual(window.fen.text(), target.fen())
            self.assertIn("khôi phục 2 nước", window.status.text())
            with patch.object(
                window.tracker, "update", wraps=window.tracker.update
            ) as update:
                window.read_board()
                update.assert_not_called()
        # Two different black moves in opposite orders produce the same image.
        ambiguous = position("e4 e5 Nf3 Nc6 Bb5 a6")
        window.fen.setText(position("e4 e5 Nf3").fen())
        window.sync_fen()
        with patch(
            "game_tool.shared.presentation.overlay.capture",
            return_value=(render(ambiguous), window.region),
        ):
            window.read_board()
            window.read_board()
        self.assertIn("nhiều chuỗi", window.status.text())
        self.assertEqual(window.fen.text(), position("e4 e5 Nf3").fen())
        window.fen.setText(ambiguous.fen())
        window.sync_fen()
        self.assertEqual(window.tracker.board.fen(), ambiguous.fen())

    def test_recording_confirmed_positions_and_replay(self):
        from game_tool.games.chess.presentation.replay import ReplayDialog

        window = MainWindow()
        self.addCleanup(window.close)
        with TemporaryDirectory() as directory:
            window.records_dir = Path(directory)
            window.confirmed_fen = chess.STARTING_FEN
            window.toggle_recording()
            self.assertEqual(len(window.recording.positions), 1)
            window.region = {"left": 0, "top": 0, "width": 512, "height": 512}
            window.recognizer.calibrate(render(chess.Board()), False)
            target = position("Nf3 Nc6")
            with patch(
                "game_tool.shared.presentation.overlay.capture",
                return_value=(render(target), window.region),
            ):
                window.read_board()
                window.read_board()
                window.read_board()
            self.assertEqual(
                [entry["san"] for entry in window.recording.positions],
                [None, "Nf3", "Nc6"],
            )
            window.recording.annotate(target.fen(), grade="★")
            window.toggle_recording()
            sessions = load_recordings(window.records_dir)
            self.assertEqual(len(sessions), 1)
            dialog = ReplayDialog(sessions)
            dialog.moves.setCurrentRow(2)
            self.assertEqual(dialog.preview.badge, (chess.C6, "★"))
            self.assertIn("3/3", dialog.detail.text())
            self.assertFalse(dialog.following.isEnabled())
            dialog.close()

    def test_recording_marks_discontinuous_positions(self):
        with TemporaryDirectory() as directory:
            recording = GameRecording(Path(directory), False)
            recording.add_position(chess.Board())
            board = position("e4 e5 Nf3")
            recording.add_position(chess.Board(board.fen()))
            self.assertEqual(recording.positions[-1]["label"], "Đồng bộ lại")
            self.assertIsNone(recording.positions[-1]["move"])
            recording.add_position(chess.Board(board.fen()))
            self.assertEqual(len(recording.positions), 2)


if __name__ == "__main__":
    unittest.main()
