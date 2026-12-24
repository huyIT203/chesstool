import cv2
from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout, QWidget

from game_tool.shared.palette import FOREST_GREEN, HOT_PINK


def to_pixmap(image):
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    qimage = QImage(
        rgb.data,
        rgb.shape[1],
        rgb.shape[0],
        rgb.strides[0],
        QImage.Format.Format_RGB888,
    )
    return QPixmap.fromImage(qimage.copy())


class SelectionCanvas(QWidget):
    selected = Signal(QRect)

    def __init__(self, image, aspect=(0.9, 1.1)):
        super().__init__()
        self.pixmap = to_pixmap(image)
        self.start = None
        self.end = None
        self.target = QRectF()
        self.aspect = aspect
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(FOREST_GREEN))
        factor = min(
            self.width() / self.pixmap.width(), self.height() / self.pixmap.height()
        )
        width, height = self.pixmap.width() * factor, self.pixmap.height() * factor
        self.target = QRectF(
            (self.width() - width) / 2, (self.height() - height) / 2, width, height
        )
        painter.drawPixmap(self.target, self.pixmap, QRectF(self.pixmap.rect()))
        if self.start is not None and self.end is not None:
            painter.setPen(QPen(QColor(HOT_PINK), 2))
            tint = QColor(HOT_PINK)
            tint.setAlpha(45)
            painter.setBrush(tint)
            painter.drawRect(QRectF(self.start, self.end).normalized())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.target.contains(
            event.position()
        ):
            self.start = self.end = event.position()

    def mouseMoveEvent(self, event):
        if self.start is not None and event.buttons() & Qt.MouseButton.LeftButton:
            point = event.position()
            self.end = QPointF(
                max(self.target.left(), min(point.x(), self.target.right())),
                max(self.target.top(), min(point.y(), self.target.bottom())),
            )
            self.update()

    def mouseReleaseEvent(self, event):
        if self.start is None:
            return
        rect = QRectF(self.start, self.end).normalized()
        self.start = self.end = None
        scale = self.pixmap.width() / self.target.width()
        width, height = round(rect.width() * scale), round(rect.height() * scale)
        if (
            min(width, height) >= 192
            and self.aspect[0] <= width / height <= self.aspect[1]
        ):
            self.selected.emit(
                QRect(
                    round((rect.left() - self.target.left()) * scale),
                    round((rect.top() - self.target.top()) * scale),
                    width,
                    height,
                )
            )
        self.update()


class RegionDialog(QDialog):
    def __init__(self, image, parent, aspect=(0.9, 1.1), instruction=None):
        super().__init__(parent)
        self.setWindowTitle("Chọn vùng bàn cờ")
        self.resize(1050, 670)
        self.selection = None
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                instruction
                or "Kéo chuột từ góc trên trái đến góc dưới phải của 64 ô bàn cờ."
            )
        )
        canvas = SelectionCanvas(image, aspect)
        canvas.selected.connect(self.choose)
        layout.addWidget(canvas, 1)
        cancel = QPushButton("Hủy")
        cancel.clicked.connect(self.reject)
        layout.addWidget(cancel)

    def choose(self, rect):
        self.selection = rect
        self.accept()
