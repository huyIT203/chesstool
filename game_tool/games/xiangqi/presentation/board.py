import math
from typing import ClassVar

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from game_tool.games.xiangqi.domain import Position, index, square_at
from game_tool.shared.palette import BUTTER_CREAM, CREAM_LIGHT, FOREST_GREEN, HOT_PINK
from game_tool.shared.presentation.overlay import ScreenOverlay


def center(square, rect, flipped=False):
    row, col = divmod(index(square), 9)
    if flipped:
        row, col = 9 - row, 8 - col
    return QPointF(
        rect.left() + (col + 0.5) * rect.width() / 9,
        rect.top() + (row + 0.5) * rect.height() / 10,
    )


def arrow(painter, rect, move, flipped, captured=False):
    if not move:
        return
    start, end = center(move[:2], rect, flipped), center(move[2:], rect, flipped)
    cell = min(rect.width() / 9, rect.height() / 10)
    color = QColor("#21b76e")
    painter.setPen(
        QPen(color, max(3, cell * 0.09), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    )
    painter.drawLine(start, end)
    angle = math.atan2(end.y() - start.y(), end.x() - start.x())
    points = [
        end,
        *(
            end
            - QPointF(
                cell * 0.28 * math.cos(angle + offset),
                cell * 0.28 * math.sin(angle + offset),
            )
            for offset in (-0.5, 0.5)
        ),
    ]
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawPolygon(QPolygonF(points))
    if captured:
        painter.setPen(
            QPen(
                QColor("#d53344"),
                cell * 0.065,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        for slope in (-1, 1):
            delta = QPointF(cell * 0.14, slope * cell * 0.14)
            painter.drawLine(end - delta, end + delta)


class LocalBoard(QWidget):
    move_requested = Signal(str)
    GLYPHS: ClassVar[dict[str, str]] = dict(
        zip("RNBAKCP rnbakcp".replace(" ", ""), "俥傌相仕帥炮兵車馬象士将砲卒")
    )

    def __init__(self):
        super().__init__()
        self.setMinimumSize(360, 400)
        self.position = Position.start()
        self.selected = None
        self.hint = None
        self.flipped = False
        self.theme = (BUTTER_CREAM, FOREST_GREEN)

    def board_rect(self):
        cell = min(self.width() / 9, self.height() / 10)
        return QRectF(
            (self.width() - 9 * cell) / 2,
            (self.height() - 10 * cell) / 2,
            9 * cell,
            10 * cell,
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.board_rect()
        painter.fillRect(rect, QColor(self.theme[0]))
        cell = rect.width() / 9
        red = QColor("#aa3028")
        dark = QColor(self.theme[1])
        painter.setPen(QPen(dark, max(1, cell * 0.025)))

        def at(row, col):
            return QPointF(
                rect.left() + (col + 0.5) * cell, rect.top() + (row + 0.5) * cell
            )

        for row in range(10):
            painter.drawLine(at(row, 0), at(row, 8))
        for col in range(9):
            if col in (0, 8):
                painter.drawLine(at(0, col), at(9, col))
            else:
                painter.drawLine(at(0, col), at(4, col))
                painter.drawLine(at(5, col), at(9, col))
        for row in (0, 7):
            painter.drawLine(at(row, 3), at(row + 2, 5))
            painter.drawLine(at(row, 5), at(row + 2, 3))
        font = QFont("Microsoft YaHei")
        font.setPixelSize(int(cell * 0.32))
        painter.setFont(font)
        painter.drawText(
            QRectF(rect.x(), rect.y() + 4.55 * cell, rect.width() / 2, cell * 0.9),
            Qt.AlignmentFlag.AlignCenter,
            "楚 河",
        )
        painter.drawText(
            QRectF(
                rect.center().x(), rect.y() + 4.55 * cell, rect.width() / 2, cell * 0.9
            ),
            Qt.AlignmentFlag.AlignCenter,
            "漢 界",
        )
        pieces = self.position.cells
        for i, piece in enumerate(pieces):
            if piece == ".":
                continue
            row, col = divmod(i, 9)
            square = square_at(row, col)
            p = center(square, rect, self.flipped)
            color = red if piece.isupper() else dark
            radius = cell * 0.42
            painter.setBrush(QColor(CREAM_LIGHT))
            painter.setPen(
                QPen(
                    QColor(HOT_PINK) if square == self.selected else color,
                    max(2, cell * 0.035),
                )
            )
            painter.drawEllipse(p, radius, radius)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(p, radius * 0.86, radius * 0.86)
            font.setBold(True)
            font.setPixelSize(int(cell * 0.50))
            painter.setFont(font)
            painter.setPen(color)
            painter.drawText(
                QRectF(p.x() - radius, p.y() - radius, 2 * radius, 2 * radius),
                Qt.AlignmentFlag.AlignCenter,
                self.GLYPHS[piece],
            )
        arrow(
            painter,
            rect,
            self.hint,
            self.flipped,
            self.hint is not None and pieces[index(self.hint[2:])] != ".",
        )

    def mousePressEvent(self, event):
        rect = self.board_rect()
        point = event.position()
        if not rect.contains(point):
            return
        row = min(9, int((point.y() - rect.top()) * 10 / rect.height()))
        col = min(8, int((point.x() - rect.left()) * 9 / rect.width()))
        if self.flipped:
            row, col = 9 - row, 8 - col
        square = square_at(row, col)
        piece = self.position.cells[index(square)]
        if piece != "." and piece.isupper() == self.position.red:
            self.selected = square
        elif self.selected:
            self.move_requested.emit(self.selected + square)
            self.selected = None
        self.update()


class XiangqiOverlay(ScreenOverlay):
    def paint_annotations(self, painter, rect):
        arrow(painter, rect, self.move, self.black_bottom, self.captured)
