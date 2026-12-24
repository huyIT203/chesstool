import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from game_tool.config import PIKAFISH_DIR
from game_tool.games.xiangqi.application import XiangqiSession, move_grade, recover_pair
from game_tool.games.xiangqi.domain import Position
from game_tool.games.xiangqi.infrastructure.engine import Pikafish
from game_tool.games.xiangqi.infrastructure.recording import GameRecord


class TrainingTests(unittest.TestCase):
    @unittest.skipUnless(any(PIKAFISH_DIR.glob("*.exe")), "Pikafish unavailable")
    def test_live_engine_rules_recovery_and_restart(self):
        engine = Pikafish()
        self.addCleanup(engine.close)
        start = Position.start()
        legal, best, score = engine.evaluate(start, milliseconds=100)
        self.assertIsInstance(score, int)
        self.assertIn(best, legal)
        self.assertNotIn("a3b3", legal)  # A pawn cannot move sideways before crossing.
        process = engine.process
        mid = start.play("a3a4")
        first, second, replies = recover_pair(
            start, legal, mid.play("a6a5").cells, engine.legal_moves, ()
        )
        self.assertEqual((first, second), ("a3a4", "a6a5"))
        self.assertIn(second, replies)
        self.assertFalse(
            recover_pair(start, legal, mid.play("a6b6").cells, engine.legal_moves)
        )
        self.assertIs(process, engine.process)
        process.kill()
        process.wait()
        with self.assertRaises((RuntimeError, OSError)):
            engine.legal_moves(mid)
        self.assertIsNone(engine.process)
        self.assertIn("a6a5", engine.legal_moves(mid))

    def test_saved_review_scores_from_both_sides(self):
        session = XiangqiSession()
        session.accept_analysis(session.position, ["a3a4"], "a3a4", 80)
        session.play("a3a4")
        session.accept_analysis(session.position, ["a6a5"], "a6a5", 160)
        session.play("a6a5")
        session.accept_analysis(session.position, [], None, 0)
        with TemporaryDirectory() as folder:
            record = GameRecord()
            record.directory = Path(folder)
            record.path = record.directory / "game.json"
            record.save(session)
            positions, moves, scores = record.load(record.path)
        self.assertEqual(
            (positions, moves, scores),
            (session.positions, session.moves, [80, -160, 0]),
        )
        self.assertNotEqual(
            move_grade(*scores[:2], True), move_grade(*scores[1:], False)
        )

    @unittest.skipUnless(any(PIKAFISH_DIR.glob("*.exe")), "Pikafish unavailable")
    def test_training_window_bot_record_and_review(self):
        import time
        from unittest.mock import patch

        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication, QSpinBox

        from game_tool.games.xiangqi.presentation.board import LocalBoard
        from game_tool.games.xiangqi.presentation.window import XiangqiWindow

        app = QApplication.instance() or QApplication([])
        window = XiangqiWindow()
        self.addCleanup(window.close)
        window.local_reset()
        with TemporaryDirectory() as tmp:
            window.record.directory = Path(tmp)
            window.record.path = Path(tmp) / "practice.json"
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                app.processEvents()
                if len(window.session.moves) == 2 and window.job is None:
                    break
                if not window.session.moves and window.board.hint:
                    window.local_move(window.board.hint)
                time.sleep(0.02)
            self.assertEqual(len(window.session.moves), 2)
            self.assertIsNotNone(window.board.hint)
            self.assertTrue(window.score.text())
            seen = []

            def inspect():
                dialog = app.activeModalWidget()
                try:
                    dialog.findChild(QSpinBox).setValue(2)
                    seen.append(dialog.findChild(LocalBoard).position)
                finally:
                    dialog.accept()

            with patch(
                "game_tool.games.xiangqi.presentation.window.QFileDialog.getOpenFileName",
                return_value=(str(window.record.path), ""),
            ):
                QTimer.singleShot(50, inspect)
                window.review()
            self.assertEqual(seen, [window.session.position])
