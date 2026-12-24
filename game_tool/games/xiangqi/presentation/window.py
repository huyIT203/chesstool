import sys
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime

from PySide6.QtCore import QRect, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from game_tool.config import XIANGQI_TEMPLATES
from game_tool.games.xiangqi.application import (
    XiangqiSession,
    move_grade,
    recover_and_analyze,
)
from game_tool.games.xiangqi.domain import Position, index, plausible_layout
from game_tool.games.xiangqi.infrastructure.engine import Pikafish
from game_tool.games.xiangqi.infrastructure.recognition import (
    XiangqiRecognizer,
    board_bounds,
    learn_after_cannon_move,
    opening_orientation,
    turn_from_brackets,
)
from game_tool.games.xiangqi.infrastructure.recording import GameRecord
from game_tool.shared.infrastructure.screen import (
    capture,
    source_visible,
    source_window,
    visible_windows,
)
from game_tool.shared.observation import resolve_partial
from game_tool.shared.presentation.dropdown import GameComboBox
from game_tool.shared.presentation.pin import HeaderButton, PinButton
from game_tool.shared.presentation.selection import RegionDialog

from .board import LocalBoard, XiangqiOverlay


def score_text(score):
    if score is None:
        return ""
    if abs(score) >= 99000:
        return "Đỏ thắng bắt buộc" if score > 0 else "Đen thắng bắt buộc"
    return f"Điểm theo bên Đỏ  {score / 100:+.2f}"


class XiangqiWindow(QMainWindow):
    closed = Signal()
    back_requested = Signal()

    def __init__(self, *, session=None, analyzer=None):
        super().__init__()
        self.engine = None if analyzer else Pikafish()
        self.analyzer = analyzer or self.engine.evaluate
        self.record = GameRecord()
        self.recovery = None
        self.recovery_key = None
        self.setWindowTitle("Cờ tướng — Game Tool")
        self.resize(390, 380)
        self.session = session if session is not None else XiangqiSession()
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.legal_ready = None
        self.job_position = None
        self.region = None
        self.source_hwnd = None
        self.recognizer = None
        self.session.reset_observation()
        self.running = False
        self.overlay = XiangqiOverlay()
        self.timer = QTimer(self, interval=140)
        self.timer.timeout.connect(self.tick)
        self.build_ui()
        self.board.hide()
        self.bot.hide()
        self.flipped.hide()
        self.pause_button.setEnabled(False)
        self.status.setText("Chọn bàn cờ để bắt đầu theo dõi.")
        self.hint.clear()
        self.timer.start()

    def build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 20, 20, 20)
        header = QHBoxLayout()
        title = QLabel("Cờ tướng")
        title.setObjectName("title")
        header.addWidget(title, 1)
        header.addWidget(PinButton(self))
        back = HeaderButton(self, "home", "Về menu game")
        back.clicked.connect(self.back_requested.emit)
        header.addWidget(back)
        layout.addLayout(header)
        self.status = QLabel("Đang chuẩn bị Pikafish…")
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        body = QHBoxLayout()
        self.board = LocalBoard()
        self.board.move_requested.connect(self.local_move)
        body.addWidget(self.board, 3)
        controls = QVBoxLayout()
        choose = QPushButton("Chọn bàn cờ trên màn hình")
        choose.setObjectName("primary")
        choose.clicked.connect(self.select_screen)
        controls.addWidget(choose)
        self.side = GameComboBox()
        self.side.addItems(["Tôi chơi Đỏ", "Tôi chơi Đen"])
        self.side.currentIndexChanged.connect(self.side_changed)
        controls.addWidget(self.side)
        self.turn = GameComboBox()
        self.turn.addItems(["Chọn lượt hiện tại…", "Lượt Đỏ", "Lượt Đen"])
        self.turn_candidate = None
        self.turn.activated.connect(self.confirm_turn)
        controls.addWidget(self.turn)
        self.turn.hide()
        self.flipped = QCheckBox("Quân đen ở dưới")
        self.flipped.toggled.connect(self.orientation_changed)
        controls.addWidget(self.flipped)
        self.bot = QCheckBox("Đấu với bot trong bàn cờ cục bộ")
        self.bot.setChecked(True)
        self.bot.toggled.connect(lambda _: self.refresh_hint())
        controls.addWidget(self.bot)
        self.pause_button = QPushButton("Dừng theo dõi")
        self.pause_button.clicked.connect(self.toggle)
        controls.addWidget(self.pause_button)
        local = QPushButton("Ván mới cục bộ")
        local.clicked.connect(self.local_reset)
        controls.addWidget(local)
        self.hint = QLabel("Chờ phân tích…")
        self.hint.setWordWrap(True)
        self.hint.setObjectName("section")
        controls.addWidget(self.hint)
        self.score = QLabel()
        controls.addWidget(self.score)
        review = QPushButton("Xem lại ván đã ghi")
        review.clicked.connect(self.review)
        controls.addWidget(review)
        controls.addStretch()
        body.addLayout(controls, 2)
        layout.addLayout(body, 1)

    def review(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn ván đã ghi", str(self.record.directory), "Ván cờ (*.json)"
        )
        if not path:
            return
        try:
            positions, moves, scores = GameRecord.load(path)
        except (ValueError, KeyError, IndexError, TypeError, OSError) as error:
            self.status.setText(str(error))
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Xem lại ván cờ tướng")
        layout = QVBoxLayout(dialog)
        board = LocalBoard()
        board.setEnabled(False)
        layout.addWidget(board)
        step = QSpinBox()
        step.setRange(0, len(moves))
        step.setPrefix("Nửa nước ")
        layout.addWidget(step)
        detail = QLabel()
        layout.addWidget(detail)

        def display(i):
            board.position = positions[i]
            board.update()
            move = moves[i - 1] if i else "Thế ban đầu"
            grade = (
                move_grade(scores[i - 1], scores[i], positions[i - 1].red) if i else ""
            )
            detail.setText(f"{move}   {grade}   {score_text(scores[i])}")

        step.valueChanged.connect(display)
        display(0)
        dialog.exec()

    def save_record(self):
        if self.session.moves:
            try:
                self.record.save(self.session)
            except OSError as error:
                self.status.setText(f"Lỗi lưu ván: {error}")

    def confirm_turn(self, choice):
        if choice:
            self.turn.hide()
            self.session.reset(Position(self.session.position.cells, choice == 1))
            self.running = True
            self.pause_button.setEnabled(True)
            self.analyze()

    def observe_turn(self):
        if not source_visible(self.source_hwnd, self.region):
            self.turn_candidate = None
            return
        frame, _ = self.overlay.capture_board(self.region)
        cells, uncertain = self.recognizer.recognize(frame, self.flipped.isChecked())
        previous = self.session.position.cells
        red = None
        if not uncertain and cells == previous:
            red = turn_from_brackets(frame, cells, self.flipped.isChecked())
        elif not uncertain:
            changes = [i for i in range(90) if previous[i] != cells[i]]
            if len(changes) == 2:
                for src, dst in (changes, changes[::-1]):
                    if (
                        cells[src] == "."
                        and cells[dst] != "."
                        and previous[src] == cells[dst]
                    ):
                        # Start from the previous position; scan() validates the move with Pikafish.
                        red = previous[src].isupper()
        candidate = (cells, red) if red is not None else None
        if candidate and candidate == self.turn_candidate:
            self.confirm_turn(1 if red else 2)
        self.turn_candidate = candidate

    def side_changed(self):
        self.refresh_hint()

    def orientation_changed(self, flipped):
        self.board.flipped = flipped
        if self.region:
            self.running = False
            self.overlay.hide()
            self.pause_button.setText("Bắt đầu theo dõi")
            self.status.setText("Chọn lại vùng để hiệu chỉnh theo chiều mới.")
        self.board.update()

    def toggle(self):
        self.running = not self.running
        self.pause_button.setText(
            "Dừng theo dõi" if self.running else "Bắt đầu theo dõi"
        )
        self.session.reset_observation()
        if self.running:
            if self.job is None and not self.session.legal:
                self.analyze()
            self.refresh_hint()
        else:
            self.overlay.hide()
            self.board.hint = None
            self.board.update()
            self.hint.setText("Đã tạm dừng")

    def local_reset(self):
        self.overlay.hide()
        self.region = None
        self.source_hwnd = None
        self.turn.hide()
        self.flipped.show()
        self.pause_button.setEnabled(True)
        self.board.show()
        self.bot.show()
        self.resize(850, 640)
        self.record = GameRecord()
        self.session.reset(Position.start())
        self.running = True
        self.pause_button.setText("Dừng theo dõi")
        self.analyze()

    def analyze(self):
        self.recovery_key = None
        if self.recovery:
            self.recovery.cancel()
            self.recovery = None
        self.score.show()
        self.score.clear()
        self.session.clear_analysis()
        self.overlay.hide()
        self.board.position = self.session.position
        self.board.hint = None
        self.board.update()
        self.status.setText("Pikafish đang phân tích…")
        self.hint.setText("Chờ phân tích…")
        if self.job is not None:
            self.job.cancel()
        self.job_position = self.session.position
        position, history = self.session.position, tuple(self.session.history or ())
        self.legal_ready = None
        if self.region and self.engine:
            self.legal_ready = Future()
            self.job = self.executor.submit(
                self.engine.evaluate, position, history, 120, self.legal_ready
            )
        else:
            self.job = self.executor.submit(self.analyzer, position, history)

    def local_move(self, move):
        if (
            self.region
            or not self.running
            or (
                self.bot.isChecked()
                and self.session.position.red != (self.side.currentIndex() == 0)
            )
        ):
            return
        if move in self.session.legal:
            self.play(move)

    def play(self, move):
        self.session.play(move)
        self.save_record()
        self.analyze()

    def refresh_hint(self):
        if self.region and self.session.confirmed_frames < 3:
            self.overlay.hide()
            return
        own = self.session.position.red == (self.side.currentIndex() == 0)
        color = "Đỏ" if self.session.position.red else "Đen"
        self.status.setText(f"Lượt {color}")
        move = self.session.best if self.running and own else None
        self.hint.setText(
            f"Gợi ý  {move[:2].upper()} → {move[2:].upper()}"
            if move
            else "Đang chờ nước đi"
            if self.session.legal
            else "Chờ phân tích…"
        )
        self.board.hint = move
        self.board.update()
        if self.region and move:
            self.overlay.show_move(
                self.region,
                move,
                self.flipped.isChecked(),
                self.session.position.cells[index(move[2:])] != ".",
            )
        else:
            self.overlay.hide()

    def tick(self):
        if self.job and self.legal_ready and self.legal_ready.done():
            self.session.legal = self.legal_ready.result()
            self.legal_ready = None
        if self.job and self.job.done():
            job, self.job = self.job, None
            try:
                self.session.accept_analysis(self.job_position, *job.result())
                scores = self.session.scores
                grade = (
                    move_grade(scores[-2], scores[-1], self.session.positions[-2].red)
                    if len(scores) > 1
                    else ""
                )
                self.score.setText(f"{score_text(scores[-1])}   {grade}".strip())
                self.save_record()
            except Exception as error:
                self.running = False
                self.overlay.hide()
                self.pause_button.setText("Thử lại")
                self.status.setText(str(error))
                return
            if self.running and not self.region:
                self.refresh_hint()
        if not self.running:
            if self.region and self.isVisible() and not self.turn.isHidden():
                try:
                    self.observe_turn()
                except (RuntimeError, OSError, ValueError):
                    self.turn_candidate = None
            return
        if self.region:
            self.scan()
        elif (
            self.bot.isChecked()
            and self.session.best
            and self.session.position.red != (self.side.currentIndex() == 0)
        ):
            self.play(self.session.best)

    def select_screen(self):
        self.was_running = self.running
        self.running = False
        self.overlay.hide()
        self.hide()
        QTimer.singleShot(250, self.select_hidden)

    def select_hidden(self):
        selected = False
        try:
            image, monitor = capture()
            windows = visible_windows()
            dialog = RegionDialog(
                image,
                self,
                aspect=(0.72, 1.12),
                instruction="Kéo bao quanh toàn bộ bàn cờ, gồm cả quân ở bốn góc.",
            )
            dialog.showMaximized()
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            rect = dialog.selection
            x, y, w, h = board_bounds(image, rect.getRect())
            frame = image[y : y + h, x : x + w]
            region = {
                "left": monitor["left"] + x,
                "top": monitor["top"] + y,
                "width": w,
                "height": h,
            }
            flipped = self.flipped.isChecked()
            saved = sorted(XIANGQI_TEMPLATES.glob("*.npz"), reverse=True)
            position = None
            recognizer = None
            opening = opening_orientation(frame)
            for path in saved:
                try:
                    candidate = XiangqiRecognizer.load(path)
                except (ValueError, OSError, EOFError):
                    continue
                for orientation in (False, True) if opening is None else (opening,):
                    cells, uncertain = candidate.recognize(frame, orientation)
                    if opening is not None and cells != Position.start().cells:
                        continue
                    if not uncertain and plausible_layout(cells):
                        if position and (
                            position.cells != cells or flipped != orientation
                        ):
                            raise ValueError(
                                "Các bộ mẫu cho kết quả khác nhau. Chọn lại bàn khi ảnh rõ hơn."
                            )
                        recognizer, flipped = candidate, orientation
                        position = Position(cells)
                        break
            learned_move = None
            if position is None and opening is None:
                learned_move = learn_after_cannon_move(frame)
                if learned_move:
                    recognizer, flipped, position = learned_move
            if position is None:
                flipped = opening
                if flipped is None:
                    raise ValueError(
                        "Chưa xác định được bộ quân. Với mẫu bàn mới, hãy chọn toàn bàn ở thế khai cuộc."
                    )
                recognizer = XiangqiRecognizer()
                recognizer.calibrate(frame, flipped)
                cells, uncertain = recognizer.recognize(frame, flipped)
                if uncertain or cells != Position.start().cells:
                    raise ValueError("Các quân chưa đủ rõ để học mẫu.")
                position = Position.start()
                learned_opening = True
            else:
                learned_opening = False
            if learned_opening or learned_move:
                recognizer.save(
                    XIANGQI_TEMPLATES / f"{datetime.now():%Y%m%d-%H%M%S}.npz"
                )
            needs_turn = not learned_move and position.cells != Position.start().cells
            continuing = (
                self.region
                and position.cells == self.session.position.cells
                and self.turn.isHidden()
            )
            if continuing:
                position = self.session.position
                needs_turn = False
            self.flipped.blockSignals(True)
            self.flipped.setChecked(flipped)
            self.flipped.blockSignals(False)
            self.board.flipped = flipped
            self.flipped.hide()
            self.turn.setCurrentIndex(0)
            self.turn.setVisible(needs_turn)
            self.pause_button.setEnabled(not needs_turn)
            if not continuing:
                self.record = GameRecord()
                self.session.reset(position)
            self.region = region
            self.source_hwnd = source_window(windows, region)
            self.recognizer = recognizer
            self.session.reset_observation()
            self.board.hide()
            self.bot.hide()
            self.running = True
            self.pause_button.setText("Dừng theo dõi")
            self.resize(390, 380)
            if needs_turn:
                self.running = False
                self.job = None
                self.turn_candidate = None
                self.status.setText(
                    "Đang tự nhận lượt. Bạn cũng có thể chọn lượt bên dưới."
                )
                self.hint.clear()
            else:
                self.analyze()
            selected = True
        except Exception as error:
            self.status.setText(f"Lỗi nhận diện: {error}")
        finally:
            self.show()
            if selected:
                self.move_off_board()
                if self.source_hwnd and sys.platform == "win32":
                    import ctypes

                    ctypes.windll.user32.SetForegroundWindow(self.source_hwnd)
            elif not selected:
                self.running = self.was_running

    def move_off_board(self):
        ratio = self.screen().devicePixelRatio()
        board = QRect(
            round(self.region["left"] / ratio),
            round(self.region["top"] / ratio),
            round(self.region["width"] / ratio),
            round(self.region["height"] / ratio),
        )
        available = self.screen().availableGeometry()
        left = board.left() - available.left()
        right = available.right() - board.right()
        if max(left, right) >= self.width() + 16:
            x = board.right() + 10 if right >= left else available.left() + 8
            self.move(x, available.top() + 10)
        else:
            self.showMinimized()

    def scan(self):
        if not source_visible(self.source_hwnd, self.region):
            self.overlay.hide()
            self.status.setText("Quay lại cửa sổ chứa bàn cờ để tiếp tục.")
            self.hint.setText("Tạm dừng gợi ý")
            self.session.reset_observation()
            return
        try:
            image, _ = self.overlay.capture_board(self.region)
            cells, uncertain = self.recognizer.recognize(
                image, self.flipped.isChecked()
            )
            if uncertain and self.session.legal:
                position = self.session.position
                resolved = resolve_partial(
                    position.cells,
                    cells,
                    self.recognizer.uncertain_squares,
                    (position.play(m).cells for m in self.session.legal),
                )
                if resolved is not None:
                    cells, uncertain = resolved, 0
            if uncertain:
                self.score.hide()
                self.overlay.hide()
                self.session.reset_observation()
                self.status.setText("Đang chờ ảnh quân cờ rõ hơn.")
                self.hint.setText("Tạm dừng gợi ý")
                return
            state, move = self.session.observe(
                cells, analyzing=self.job is not None and not self.session.legal
            )
            if state == "unchanged":
                self.score.setVisible(self.session.confirmed_frames >= 3)
                if self.job is None:
                    self.refresh_hint()
                return
            self.score.hide()
            self.overlay.hide()
            self.hint.setText("Đang xác nhận nước đi…")
            if state == "matched":
                self.play(move)
            elif state == "unmatched":
                self.recover(cells)
                self.hint.setText("Tạm dừng gợi ý")
        except Exception as error:
            self.running = False
            self.overlay.hide()
            self.status.setText(str(error))
            self.pause_button.setText("Bắt đầu theo dõi")

    def recover(self, cells):
        if self.engine is None:
            return
        key = self.session.position, cells
        if key != self.recovery_key:
            if self.recovery:
                self.recovery.cancel()
            self.recovery_key = key
            history = self.session.history
            self.recovery = self.executor.submit(
                recover_and_analyze,
                self.session.position,
                tuple(self.session.legal),
                cells,
                None if history is None else tuple(history),
                self.engine.legal_moves,
                self.analyzer,
            )
            self.status.setText("Đang kiểm tra hai nước vừa qua…")
        elif self.recovery and self.recovery.done():
            job, self.recovery = self.recovery, None
            result = job.result()
            if result:
                first, second, analysis = result
                self.session.play(first)
                self.session.accept_analysis(self.session.position, *analysis)
                self.play(second)
            elif plausible_layout(cells):
                # Start a separate segment: the intervening moves are unknown.
                self.save_record()
                self.record = GameRecord()
                self.session.reset(Position(cells))
                self.running = False
                self.pause_button.setEnabled(False)
                self.overlay.hide()
                self.score.clear()
                self.turn.setCurrentIndex(0)
                self.turn.show()
                self.turn_candidate = None
                self.status.setText("Đã đọc lại bàn. Đang tự nhận lượt…")
            else:
                self.score.hide()
                self.status.setText("Thế cờ chưa hợp lệ. Đang chờ ảnh bàn rõ hơn.")

    def closeEvent(self, event):
        self.running = False
        self.timer.stop()
        self.overlay.close()
        for job in (self.job, self.recovery):
            if job:
                job.cancel()
        if self.engine:
            self.executor.submit(self.engine.close)
        self.executor.shutdown(wait=False)
        event.accept()
        self.closed.emit()
