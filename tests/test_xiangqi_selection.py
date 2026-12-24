import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from game_tool.games.xiangqi.domain import Position, square_at
from game_tool.games.xiangqi.infrastructure.recognition import (
    XiangqiRecognizer,
    board_bounds,
    learn_after_cannon_move,
    opening_orientation,
    turn_from_brackets,
)
from game_tool.games.xiangqi.presentation.board import LocalBoard, center


class BoardSelectionTest(unittest.TestCase):
    def test_loose_selection_tracks_move_in_both_orientations(self):
        app = QApplication.instance() or QApplication([])

        class FixtureBoard(LocalBoard):
            def paintEvent(self, event):
                super().paintEvent(event)
                painter = QPainter(self)
                cell = self.board_rect().width() / 9
                for i, piece in enumerate(self.position.cells):
                    if piece == ".":
                        continue
                    point = center(
                        square_at(*divmod(i, 9)), self.board_rect(), self.flipped
                    )
                    bits = "RNBAKCP".index(piece.upper()) + 1
                    for bit in range(3):
                        if bits & (1 << bit):
                            painter.fillRect(
                                QRectF(
                                    point.x() + (bit - 1.4) * cell * 0.16,
                                    point.y() - cell * 0.19,
                                    cell * 0.13,
                                    cell * 0.38,
                                ),
                                QColor("red" if piece.isupper() else "black"),
                            )
                painter.end()

        board = FixtureBoard()
        board.GLYPHS = dict.fromkeys(board.GLYPHS, "")
        board.resize(450, 500)

        def screenshot():
            app.processEvents()
            image = board.grab().toImage().convertToFormat(QImage.Format_RGB888)
            pixels = np.frombuffer(image.bits(), np.uint8).reshape(
                image.height(), image.bytesPerLine()
            )
            bgr = cv2.cvtColor(
                pixels[:, : image.width() * 3].reshape(
                    image.height(), image.width(), 3
                ),
                cv2.COLOR_RGB2BGR,
            )
            return cv2.copyMakeBorder(bgr, 30, 30, 30, 30, cv2.BORDER_CONSTANT)

        for flipped in (False, True):
            with self.subTest(flipped=flipped):
                width, height = (540, 600) if flipped else (450, 500)
                board.resize(width, height)
                if flipped:
                    board.theme = ("#efd292", "#203549")
                board.flipped = flipped
                board.position = Position.start()
                frame = screenshot()
                x, y, w, h = board_bounds(frame, (20, 24, width + 20, height + 16))
                crop = frame[y : y + h, x : x + w]
                self.assertEqual(opening_orientation(crop), flipped)
                recognizer = XiangqiRecognizer()
                recognizer.calibrate(crop, flipped)
                with TemporaryDirectory() as directory:
                    path = Path(directory) / "theme.npz"
                    recognizer.save(path)
                    recognizer = XiangqiRecognizer.load(path)
                board.position = Position.start().play("b2b4")
                learned = learn_after_cannon_move(screenshot()[y : y + h, x : x + w])
                self.assertIsNotNone(learned)
                self.assertEqual(learned[1:], (flipped, board.position))
                board.position = Position.start()
                swapped = list(board.position.cells)
                swapped[0], swapped[1] = swapped[1], swapped[0]
                board.position = Position(tuple(swapped))
                with self.assertRaises(ValueError):
                    XiangqiRecognizer().calibrate(
                        screenshot()[y : y + h, x : x + w], flipped
                    )
                covered = crop.copy()
                covered[: h // 5, : w // 4] = 100
                self.assertGreater(recognizer.recognize(covered, flipped)[1], 0)
                board.position = Position.start()
                board.position = board.position.play("a3a4")
                moved = screenshot()[y : y + h, x : x + w]
                self.assertIsNone(opening_orientation(moved))
                self.assertEqual(
                    recognizer.recognize(moved, flipped), (board.position.cells, 0)
                )
                for move in ("b9c7", "b0c2"):
                    board.position = board.position.play(move)
                    clean = screenshot()[y : y + h, x : x + w]
                    for marker in ("brackets", "dot"):
                        marked = clean.copy()
                        for square, radius in ((move[:2], 0.20), (move[2:], 0.47)):
                            point = center(square, QRectF(0, 0, w, h), flipped)
                            cx, cy = round(point.x()), round(point.y())
                            if marker == "dot" and square == move[:2]:
                                cv2.circle(
                                    marked,
                                    (cx, cy),
                                    round(w / 9 * 0.15),
                                    (38, 68, 21),
                                    -1,
                                )
                                continue
                            r = round(w / 9 * radius)
                            for sx in (-1, 1):
                                for sy in (-1, 1):
                                    corner = (cx + sx * r, cy + sy * r)
                                    cv2.line(
                                        marked,
                                        corner,
                                        (cx + sx * (r // 2), corner[1]),
                                        (20, 230, 50),
                                        2,
                                    )
                                    cv2.line(
                                        marked,
                                        corner,
                                        (corner[0], cy + sy * (r // 2)),
                                        (20, 230, 50),
                                        2,
                                    )
                        if marker == "brackets":
                            self.assertEqual(
                                turn_from_brackets(
                                    marked, board.position.cells, flipped
                                ),
                                board.position.red,
                            )
                        self.assertEqual(
                            recognizer.recognize(marked, flipped),
                            (board.position.cells, 0),
                        )
                ranks = [
                    "...a.kb..",
                    "..N......",
                    ".....an..",
                    "p....RN.p",
                    ".......r.",
                    "P...p.P..",
                    "....p...P",
                    ".........",
                    ".......c.",
                    "..BAKABR.",
                ]
                board.position = Position(tuple("".join(ranks)))
                midgame = screenshot()
                mx, my, mw, mh = board_bounds(midgame, (0, 0, width + 60, height + 60))
                self.assertEqual(
                    recognizer.recognize(midgame[my : my + mh, mx : mx + mw], flipped),
                    (board.position.cells, 0),
                )
                with self.assertRaises(ValueError):
                    board_bounds(np.full_like(midgame, 160), (0, 0, width, height))
                marked = midgame[my : my + mh, mx : mx + mw].copy()
                blurred = cv2.GaussianBlur(marked, (5, 5), 0.95)
                self.assertEqual(
                    recognizer.recognize(blurred, flipped), (board.position.cells, 0)
                )
                origin = center("a9", QRectF(0, 0, mw, mh), flipped)
                cv2.circle(
                    marked,
                    (round(origin.x()), round(origin.y())),
                    round(mw / 9 * 0.13),
                    (40, 67, 17),
                    -1,
                )
                self.assertEqual(
                    recognizer.recognize(marked, flipped), (board.position.cells, 0)
                )
                for square in ("a3", "a4"):
                    expected = center(square, QRectF(30, 30, width, height), flipped)
                    actual = center(square, QRectF(x, y, w, h), flipped)
                    self.assertLess((expected - actual).manhattanLength(), 4)
