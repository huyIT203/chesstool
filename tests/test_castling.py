import unittest
from unittest.mock import patch

import chess

from game_tool.games.chess.application import ChessSession
from game_tool.games.chess.domain import board_symbols


class CastleTests(unittest.TestCase):
    def test_animated_castles(self):
        for turn in ("w", "b"):
            for long in (False, True):
                for rook_first in (False, True):
                    board = chess.Board(f"r3k2r/8/8/8/8/8/8/R3K2R {turn} KQkq - 0 1")
                    session = ChessSession()
                    session.tracker.reset(
                        board.fen().replace("KQkq", "-"), unknown_castling=True
                    )
                    partial = board.copy()
                    rank = "1" if turn == "w" else "8"
                    src, dst = (
                        (("a", "d") if long else ("h", "f"))
                        if rook_first
                        else ("e", "c" if long else "g")
                    )
                    piece = partial.remove_piece_at(chess.parse_square(src + rank))
                    partial.set_piece_at(chess.parse_square(dst + rank), piece)
                    for _ in range(3):
                        self.assertEqual(
                            session.observe(board_symbols(partial)).state, "pending"
                        )
                    board.push_san("O-O-O" if long else "O-O")
                    session.observe(board_symbols(board))
                    self.assertEqual(
                        session.observe(board_symbols(board)).result,
                        "O-O-O" if long else "O-O",
                    )
                    self.assertEqual(session.tracker.board.board_fen(), board.board_fen())
                    self.assertEqual(len(session.tracker.board.move_stack), 1)

    def test_real_rook_move(self):
        s = ChessSession()
        s.tracker.reset("4k3/8/8/8/8/8/8/4K2R w K - 0 1")
        b = s.tracker.board.copy()
        b.push_san("Rf1")
        with patch(
            "game_tool.games.chess.application.monotonic", side_effect=[1, 1.2, 2]
        ):
            self.assertEqual(s.observe(board_symbols(b)).state, "pending")
            self.assertEqual(s.observe(board_symbols(b)).state, "pending")
            self.assertEqual(s.observe(board_symbols(b)).result, "Rf1")
