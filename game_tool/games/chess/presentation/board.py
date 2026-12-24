import math

import chess
import chess.svg
import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QSizePolicy, QWidget

from game_tool.games.chess.domain import screen_square, square_center
from game_tool.shared.palette import (
    BOARD_GREEN,
    BUTTER_CREAM,
    CREAM_LIGHT,
    FOREST_GREEN,
    HOT_PINK,
)
from game_tool.shared.presentation.overlay import ScreenOverlay
from game_tool.shared.presentation.selection import to_pixmap

BOARD_COLORS = {"square light": BUTTER_CREAM, "square dark": BOARD_GREEN}


def render_board_image(board, flipped=False, lastmove=None, themed=True):
    sample = QImage(512, 512, QImage.Format.Format_RGB888)
    sample.fill(0)
    painter = QPainter(sample)
    svg = chess.svg.board(
        board,
        orientation=not flipped,
        coordinates=False,
        lastmove=lastmove,
        size=512,
        colors=BOARD_COLORS if themed else {},
    )
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pixels = np.frombuffer(sample.bits(), np.uint8).reshape(512, 512, 3)
    return cv2.cvtColor(pixels, cv2.COLOR_RGB2BGR)


def draw_arrow(painter, rect, move, black_bottom, captured=None):
    x1, y1 = square_center(move.from_square, rect.width(), rect.height(), black_bottom)
    x2, y2 = square_center(move.to_square, rect.width(), rect.height(), black_bottom)
    start = QPointF(rect.left() + x1, rect.top() + y1)
    end = QPointF(rect.left() + x2, rect.top() + y2)
    angle = math.atan2(end.y() - start.y(), end.x() - start.x())
    color = QColor("#49db9b")
    thickness = max(4.0, rect.width() / 100)
    painter.setPen(
        QPen(color, thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    )
    painter.drawLine(start, end)
    length = thickness * 3.2
    points = [
        end,
        QPointF(
            end.x() - length * math.cos(angle - 0.48),
            end.y() - length * math.sin(angle - 0.48),
        ),
        QPointF(
            end.x() - length * math.cos(angle + 0.48),
            end.y() - length * math.sin(angle + 0.48),
        ),
    ]
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawPolygon(QPolygonF(points))
    if captured is not None:
        cx, cy = square_center(captured, rect.width(), rect.height(), black_bottom)
        center = rect.topLeft() + QPointF(cx, cy)
        radius = min(rect.width(), rect.height()) / 48
        for color, width in (
            ("#ffffff", thickness * 0.85),
            ("#ca263b", thickness * 0.5),
        ):
            painter.setPen(
                QPen(
                    QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap
                )
            )
            for slope in (-1, 1):
                offset = QPointF(radius, slope * radius)
                painter.drawLine(center - offset, center + offset)


def draw_grade(painter, rect, badge, flipped):
    if not badge:
        return
    square, label = badge
    x, y = square_center(square, rect.width(), rect.height(), flipped)
    size = min(rect.width(), rect.height()) / 8
    box = QRectF(
        rect.x() + x + size * 0.12, rect.y() + y - size * 0.48, size * 0.36, size * 0.34
    )
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor({"??": "#ae2839", "★": "#327640", "!!": "#087f80"}[label]))
    painter.drawRoundedRect(box, size * 0.09, size * 0.09)
    font = painter.font()
    font.setBold(True)
    font.setPixelSize(max(8, round(size * 0.23)))
    painter.setFont(font)
    painter.setPen(QColor("white"))
    painter.drawText(box, Qt.AlignmentFlag.AlignCenter, label)


class BoardPreview(QWidget):
    badge = None

    def __init__(self):
        super().__init__()
        self.setMinimumSize(300, 300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.image = QPixmap()
        self.last_image = None
        self.last_drawing = None
        self.move = None
        self.black_bottom = False

    def show_image(self, image, black_bottom, move=None, captured=None):
        drawing = (black_bottom, move, captured, self.badge)
        same_image = self.last_image is not None and np.array_equal(
            self.last_image, image
        )
        if same_image and drawing == self.last_drawing:
            return
        self.last_drawing = drawing
        self.captured = captured
        if not same_image:
            self.image = to_pixmap(image)
            self.last_image = image
        self.black_bottom = black_bottom
        self.move = move
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(CREAM_LIGHT))
        size = min(self.width(), self.height())
        rect = QRectF((self.width() - size) / 2, (self.height() - size) / 2, size, size)
        if self.image.isNull():
            painter.setPen(QColor(FOREST_GREEN))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Chưa chọn bàn cờ")
            return
        painter.drawPixmap(rect, self.image, QRectF(self.image.rect()))
        if self.move:
            draw_arrow(painter, rect, self.move, self.black_bottom, self.captured)
        draw_grade(painter, rect, self.badge, self.black_bottom)


class PracticeBoard(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bàn cờ luyện tập · Hai người")
        self.resize(560, 560)
        self.board = chess.Board()
        self.selected = None

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(BUTTER_CREAM))
        size = min(self.width(), self.height())
        fill = {self.selected: HOT_PINK + "80"} if self.selected is not None else {}
        svg = chess.svg.board(
            self.board, coordinates=False, fill=fill, size=512, colors=BOARD_COLORS
        )
        renderer = QSvgRenderer(svg.encode("utf-8"))
        renderer.render(painter, QRectF(0, 0, size, size))

    def mousePressEvent(self, event):
        size = min(self.width(), self.height())
        point = event.position()
        if not (0 <= point.x() < size and 0 <= point.y() < size):
            return
        square = screen_square(
            int(point.y() * 8 / size), int(point.x() * 8 / size), False
        )
        piece = self.board.piece_at(square)
        if piece and piece.color == self.board.turn:
            self.selected = square
        elif self.selected is not None:
            move = chess.Move(self.selected, square)
            if move not in self.board.legal_moves:
                move = chess.Move(self.selected, square, promotion=chess.QUEEN)
            if move in self.board.legal_moves:
                self.board.push(move)
            self.selected = None
        self.update()


class ChessOverlay(ScreenOverlay):
    def paint_annotations(self, painter, rect):
        if self.move:
            draw_arrow(painter, rect, self.move, self.black_bottom, self.captured)
        draw_grade(painter, rect, self.badge, self.black_bottom)
