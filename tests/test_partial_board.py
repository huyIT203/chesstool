import unittest

import chess

from game_tool.games.chess.application import ChessSession
from game_tool.games.chess.domain import board_symbols
from game_tool.games.xiangqi.domain import Position, index
from game_tool.shared.observation import resolve_partial


class PartialBoardTests(unittest.TestCase):
    def test_chess_ignores_one_unrelated_square_but_requires_move_evidence(self):
        session = ChessSession()
        board = chess.Board()
        board.push_uci("e2e4")
        target = board_symbols(board)
        read = list(target)
        read[chess.A1] = "."
        self.assertEqual(session.resolve_partial(read, (chess.A1,)), target)
        self.assertIsNone(session.resolve_partial(target, (chess.E4,)))
        self.assertIsNone(session.resolve_partial(target, (chess.E1,)))
        self.assertIsNone(session.resolve_partial(target, (chess.A1, chess.B1)))

    def test_xiangqi_preserves_unique_move_with_unrelated_marker(self):
        start = Position.start()
        successors = [start.play(m).cells for m in ("b0c2", "b0a2", "a3a4")]
        target = successors[0]
        read = list(target)
        read[index("i9")] = "."
        self.assertEqual(
            resolve_partial(start.cells, read, (index("i9"),), successors), target
        )
        self.assertIsNone(
            resolve_partial(start.cells, target, (index("b0"),), successors)
        )
