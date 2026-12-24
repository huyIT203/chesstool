import unittest

import chess

from game_tool.config import PIKAFISH_DIR, STOCKFISH_DIR
from game_tool.games.chess.application import ChessSession
from game_tool.games.chess.domain import board_symbols
from game_tool.games.chess.infrastructure.engine import analyze_position
from game_tool.games.xiangqi.application import XiangqiSession
from game_tool.games.xiangqi.domain import Position
from game_tool.games.xiangqi.infrastructure.engine import Pikafish


class SessionTests(unittest.TestCase):
    def test_chess_confirmed_move_is_processed_once(self):
        session = ChessSession()
        target = chess.Board()
        target.push_san("e4")
        symbols = board_symbols(target)
        self.assertEqual(session.observe(symbols).state, "pending")
        self.assertEqual(session.observe(symbols).result, "e4")
        self.assertEqual(session.observe(symbols).state, "cached")
        self.assertEqual(session.tracker.board.fen(), target.fen())

    def test_xiangqi_rejects_old_analysis_and_tracks_legal_move(self):
        session = XiangqiSession()
        opening = session.position
        session.accept_analysis(opening, ("a3a4",), "a3a4")
        target = opening.play("a3a4")
        self.assertEqual(session.observe(target.cells), ("pending", None))
        self.assertEqual(session.observe(target.cells), ("matched", "a3a4"))
        session.play("a3a4")
        session.accept_analysis(opening, ("a3a4",), "a3a4")
        self.assertEqual(session.legal, ())
        self.assertEqual(session.history, ["a3a4"])

    @unittest.skipUnless(any(STOCKFISH_DIR.rglob("*.exe")), "Stockfish not installed")
    def test_stockfish_adapter(self):
        executable = next(STOCKFISH_DIR.rglob("*.exe"))
        choices = analyze_position(str(executable), chess.STARTING_FEN, seconds=0.15)
        self.assertTrue(choices)
        self.assertIn(choices[0][0], chess.Board().legal_moves)

    @unittest.skipUnless(any(PIKAFISH_DIR.glob("*.exe")), "Pikafish not installed")
    def test_pikafish_adapter(self):
        legal, best = Pikafish().analyze(Position.start(), milliseconds=150)
        self.assertEqual(len(legal), 44)
        self.assertIn(best, legal)
