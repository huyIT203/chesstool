import ctypes
import sys
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess
from PySide6.QtCore import QRect, Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from game_tool.config import CHESS_TEMPLATES, RECORDS_DIR, STOCKFISH_DIR
from game_tool.games.chess.application import ChessSession
from game_tool.games.chess.domain import placement_fen
from game_tool.games.chess.infrastructure.engine import (
    LiveStockfish,
    analyze_position,
    grade_move,
)
from game_tool.games.chess.infrastructure.recognition import (
    PieceRecognizer,
    find_board_bounds,
    identify_board,
)
from game_tool.games.chess.infrastructure.recording import (
    GameRecording,
    load_recordings,
)
from game_tool.games.chess.infrastructure.tab_feed import TabBoardFeed
from game_tool.shared.infrastructure.screen import (
    capture,
    source_visible,
    source_window,
    visible_windows,
)
from game_tool.shared.presentation.dropdown import GameComboBox
from game_tool.shared.presentation.pin import HeaderButton, PinButton
from game_tool.shared.presentation.selection import RegionDialog

from .board import BoardPreview, ChessOverlay, PracticeBoard, render_board_image
from .replay import ReplayDialog
from .workers import AnalysisWorker


class ChessWindow(QMainWindow):
    closed = Signal()
    back_requested = Signal()

    def __init__(
        self, *, session=None, analyzer=analyze_position, evaluator=grade_move
    ):
        super().__init__()
        self.live_engine = LiveStockfish() if analyzer is analyze_position else None
        self.analyzer = analyzer
        self.evaluator = evaluator
        self.grader = ThreadPoolExecutor(max_workers=1)
        self.grade_job = None
        self.grade_position = None
        self.grade_badge = None
        self.setWindowTitle("Chess Tool — Trợ lý phân tích cờ vua")
        self.resize(410, 380)
        self.recording = None
        self.records_dir = RECORDS_DIR
        self.region = None
        self.source_hwnd = None
        self.tab_source = None
        self.frame = None
        self.recognizer = PieceRecognizer()
        self.session = session if session is not None else ChessSession()
        self.analysis_matches_frame = False
        self.confirmed_fen = None
        self.active_analysis_fen = None
        self.last_analysis_fen = None
        self.best_move = None
        self.approximate_position = False
        self.overlay = ChessOverlay()
        self.practice = None
        self.analysis_thread = None
        self.timer = QTimer(self, interval=140)
        self.timer.timeout.connect(self.read_board)
        self.build_ui()

    def build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.setSpacing(12)
        title = QLabel("Chess Tool")
        title.setObjectName("title")
        header = QHBoxLayout()
        header.addWidget(title, 1)
        header.addWidget(PinButton(self))
        back = HeaderButton(self, "home", "Về menu game")
        back.clicked.connect(self.back_requested.emit)
        header.addWidget(back)
        outer.addLayout(header)
        self.status = QLabel("Chọn vùng bàn cờ để bắt đầu.")
        self.status.setWordWrap(True)
        self.status.setObjectName("status")
        outer.addWidget(self.status)
        layout = QHBoxLayout()
        outer.addLayout(layout, 1)
        layout.setSpacing(24)
        self.preview = BoardPreview()
        layout.addWidget(self.preview, 3)
        self.preview.hide()

        controls = QVBoxLayout()
        controls.setSpacing(10)
        self.pick_button = QPushButton("Chọn bàn cờ và bắt đầu")
        self.pick_button.setObjectName("primary")
        self.pick_button.clicked.connect(self.select_region)
        controls.addWidget(self.pick_button)
        self.player_side = GameComboBox()
        self.player_side.addItems(["Tôi chơi Trắng", "Tôi chơi Đen"])
        self.player_side.currentIndexChanged.connect(self.player_changed)
        controls.addWidget(self.player_side)
        self.scan_button = QPushButton("Bắt đầu theo dõi")
        self.scan_button.clicked.connect(self.toggle_scan)
        controls.addWidget(self.scan_button)

        heading = QLabel("Lịch sử thế cờ")
        heading.setObjectName("section")
        controls.addWidget(heading)
        recording_actions = QHBoxLayout()
        self.record_button = QPushButton("●  Bắt đầu ghi")
        self.record_button.clicked.connect(self.toggle_recording)
        recording_actions.addWidget(self.record_button)
        review = QPushButton("Xem lại")
        review.clicked.connect(self.open_replay)
        recording_actions.addWidget(review)
        controls.addLayout(recording_actions)
        self.record_status = QLabel("Chưa ghi thế cờ.")
        self.record_status.setWordWrap(True)
        self.record_status.setObjectName("recordStatus")
        controls.addWidget(self.record_status)

        self.advanced_button = QPushButton("Tùy chọn nâng cao  ▾")
        self.advanced_button.setCheckable(True)
        self.advanced_button.toggled.connect(self.toggle_advanced)
        controls.addWidget(self.advanced_button)
        self.advanced_panel = QScrollArea()
        self.advanced_panel.setWidgetResizable(True)
        self.advanced_panel.setFrameShape(QScrollArea.Shape.NoFrame)
        self.advanced_panel.setMinimumHeight(440)
        self.advanced_panel.setMaximumHeight(500)
        self.advanced_panel.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        controls.addWidget(self.advanced_panel)
        advanced_fields = QWidget()
        self.advanced_panel.setWidget(advanced_fields)
        advanced = QVBoxLayout(advanced_fields)
        advanced.setContentsMargins(0, 0, 5, 0)
        advanced.setSpacing(8)
        share = QPushButton("Theo dõi tab Chrome đang chơi với bot")
        share.clicked.connect(self.share_tab)
        advanced.addWidget(share)
        self.black_bottom = QCheckBox("Quân đen ở phía dưới")
        self.black_bottom.toggled.connect(self.orientation_changed)
        advanced.addWidget(self.black_bottom)
        self.calibrate_button = QPushButton("Hiệu chỉnh lại từ thế khai cuộc")
        self.calibrate_button.clicked.connect(self.calibrate)
        advanced.addWidget(self.calibrate_button)
        self.detected = QLabel("Chưa nhận diện thế cờ.")
        self.detected.setWordWrap(True)
        advanced.addWidget(self.detected)
        form = QFormLayout()
        self.fen = QLineEdit(chess.STARTING_FEN)
        self.fen.textEdited.connect(self.pause)
        form.addRow("FEN", self.fen)
        engine_row = QHBoxLayout()
        self.engine = QLineEdit()
        self.engine.setPlaceholderText("Chọn stockfish.exe")
        existing = (
            next(STOCKFISH_DIR.rglob("*.exe"), None) if STOCKFISH_DIR.exists() else None
        )
        if existing:
            self.engine.setText(str(existing.resolve()))
        browse = QPushButton("Chọn")
        browse.clicked.connect(self.pick_engine)
        engine_row.addWidget(self.engine, 1)
        engine_row.addWidget(browse)
        form.addRow("Engine", engine_row)
        advanced.addLayout(form)
        sync = QPushButton("Đồng bộ FEN")
        sync.clicked.connect(self.sync_fen)
        position_actions = QHBoxLayout()
        position_actions.addWidget(sync)
        swap_turn = QPushButton("Đổi lượt")
        swap_turn.clicked.connect(self.swap_turn)
        position_actions.addWidget(swap_turn)
        advanced.addLayout(position_actions)
        self.analyze_button = QPushButton("Phân tích 3 nước đi tốt nhất")
        self.analyze_button.clicked.connect(self.analyze)
        advanced.addWidget(self.analyze_button)
        self.auto_analysis = QCheckBox("Tự động gợi ý khi thế cờ thay đổi")
        self.auto_analysis.setChecked(True)
        self.auto_analysis.toggled.connect(self.auto_analysis_changed)
        advanced.addWidget(self.auto_analysis)
        self.show_overlay = QCheckBox("Hiển thị mũi tên trên vùng bàn cờ")
        self.show_overlay.setChecked(True)
        self.show_overlay.toggled.connect(self.overlay_changed)
        advanced.addWidget(self.show_overlay)
        self.results = QTextEdit(readOnly=True)
        self.results.setPlaceholderText("Kết quả phân tích sẽ xuất hiện tại đây.")
        self.results.setMinimumHeight(115)
        advanced.addWidget(self.results, 1)
        practice = QPushButton("Mở bàn cờ luyện tập hai người")
        practice.clicked.connect(self.open_practice)
        advanced.addWidget(practice)
        self.advanced_panel.hide()
        controls.addStretch(1)
        layout.addLayout(controls, 2)
        self.refresh_controls()

    def toggle_advanced(self, checked):
        self.advanced_panel.setVisible(checked)
        self.advanced_button.setText(
            "Tùy chọn nâng cao  ▴" if checked else "Tùy chọn nâng cao  ▾"
        )
        QTimer.singleShot(30, self.resize_controls)

    def resize_controls(self):
        if not self.preview.isVisible():
            self.centralWidget().layout().activate()
            available = self.screen().availableGeometry()
            width = min(max(410, self.width()), available.width() - 20)
            desired = (
                max(380, self.sizeHint().height())
                if self.advanced_button.isChecked()
                else 380
            )
            height = min(desired, available.height() - 50)
            self.resize(width, height)
            frame = self.frameGeometry()
            x = min(
                max(frame.left(), available.left()),
                available.right() - frame.width() + 1,
            )
            y = min(
                max(frame.top(), available.top()),
                available.bottom() - frame.height() + 1,
            )
            self.move(x, y)

    def toggle_recording(self):
        if self.recording:
            count = len(self.recording.positions)
            self.recording = None
            self.record_button.setText("●  Bắt đầu ghi")
            self.record_button.setObjectName("")
            self.record_button.style().unpolish(self.record_button)
            self.record_button.style().polish(self.record_button)
            self.record_status.setText(
                f"Đã lưu {count} thế cờ." if count else "Chưa nhận diện được thế cờ."
            )
            return
        self.recording = GameRecording(self.records_dir, self.black_bottom.isChecked())
        self.record_button.setText("■  Dừng ghi")
        self.record_button.setObjectName("recordActive")
        self.record_button.style().unpolish(self.record_button)
        self.record_button.style().polish(self.record_button)
        self.record_status.setText("Đang ghi · chờ nhận diện bàn cờ")
        self.record_confirmed()

    def record_confirmed(self):
        if not self.recording or not self.confirmed_fen:
            return
        try:
            if not self.recording.positions:
                self.recording.data["black_bottom"] = self.black_bottom.isChecked()
            self.recording.add_position(self.tracker.board)
            self.record_status.setText(
                f"● Đang ghi · {len(self.recording.positions)} thế cờ"
            )
            if self.best_move and self.best_move in self.tracker.board.legal_moves:
                self.recording.annotate(
                    self.confirmed_fen, suggestion=self.best_move.uci()
                )
        except OSError as error:
            self.record_status.setText(f"Lỗi lưu bản ghi: {error}")

    def open_replay(self):
        sessions = load_recordings(self.records_dir)
        if not sessions:
            QMessageBox.information(
                self, "Xem lại", "Chưa có bản ghi. Bấm Bắt đầu ghi khi theo dõi bàn cờ."
            )
            return
        running = self.timer.isActive()
        if running:
            self.pause()
        ReplayDialog(sessions, self).exec()
        if running:
            self.toggle_scan()

    def refresh_controls(self):
        running = self.timer.isActive()
        busy = self.analysis_thread is not None
        self.pick_button.setEnabled(not busy)
        self.calibrate_button.setEnabled(self.region is not None and not busy)
        self.scan_button.setEnabled(bool(self.recognizer.templates))
        self.scan_button.setText("Dừng theo dõi" if running else "Bắt đầu theo dõi")
        self.analyze_button.setEnabled(not busy)

    def pause(self):
        self.grade_position = self.grade_badge = None
        self.timer.stop()
        self.session.reset_observation()
        self.confirmed_fen = None
        self.last_analysis_fen = None
        self.best_move = None
        self.overlay.hide()
        self.render_suggestion()
        self.refresh_controls()

    def orientation_changed(self):
        self.pause()
        if self.frame is not None and self.recognizer.templates:
            self.initialize_from_frame(force_orientation=True)
        self.refresh_controls()

    def select_region(self):
        self.stop_tab()
        self.pause()
        self.preview.hide()
        self.advanced_button.setChecked(False)
        self.resize(420, self.sizeHint().height())
        self.hide()
        QTimer.singleShot(300, self.select_region_after_hide)

    def stop_tab(self):
        if self.tab_source:
            self.tab_source.close()
            self.tab_source = None

    def share_tab(self):
        self.pause()
        self.stop_tab()
        self.region = self.source_hwnd = None
        self.tab_source = TabBoardFeed()
        self.advanced_button.setChecked(False)
        self.preview.show()
        self.resize(900, 600)
        webbrowser.open(self.tab_source.url)
        self.status.setText("Trong trình duyệt, chọn chia sẻ tab đang mở bàn cờ.")
        self.timer.start()

    def tab_frame(self):
        frame = self.tab_source.poll()
        if frame.state == "stale":
            if self.confirmed_fen:
                self.invalidate_suggestion()
                self.session.reset_observation()
            return None
        if frame.state == "searching":
            self.status.setText("Đang tìm bàn cờ trong tab được chia sẻ…")
            return None
        if frame.state == "initial":
            self.frame = frame.image
            self.initialize_from_frame()
            if not self.confirmed_fen:
                self.tab_source.reset_bounds()
            return None
        return frame.image

    def select_region_after_hide(self):
        try:
            image, monitor = capture()
            windows = visible_windows()
            dialog = RegionDialog(image, self)
            dialog.showMaximized()
            if dialog.exec() == QDialog.DialogCode.Accepted:
                rect = dialog.selection
                # The drag only needs to surround the board approximately. Search
                # a small margin for the true checkerboard boundaries.
                margin = round(min(rect.width(), rect.height()) * 0.07)
                left = max(0, rect.x() - margin)
                top = max(0, rect.y() - margin)
                right = min(image.shape[1], rect.right() + 1 + margin)
                bottom = min(image.shape[0], rect.bottom() + 1 + margin)
                bounds = find_board_bounds(image[top:bottom, left:right])
                if bounds is not None:
                    x, y, width, height = bounds
                    rect = QRect(left + x, top + y, width, height)
                self.region = {
                    "left": monitor["left"] + rect.x(),
                    "top": monitor["top"] + rect.y(),
                    "width": rect.width(),
                    "height": rect.height(),
                }
                self.source_hwnd = source_window(windows, self.region)
                self.frame = image[
                    rect.y() : rect.y() + rect.height(),
                    rect.x() : rect.x() + rect.width(),
                ].copy()
                self.preview.show_image(self.frame, self.black_bottom.isChecked())
                self.detected.setText("Chưa nhận diện thế cờ.")
                self.initialize_from_frame()
        except Exception as error:
            QMessageBox.warning(self, "Lỗi chụp màn hình", str(error))
        finally:
            self.show()
            if self.timer.isActive():
                self.keep_window_off_board()
                if self.source_hwnd and sys.platform == "win32":
                    ctypes.windll.user32.SetForegroundWindow(self.source_hwnd)
            self.refresh_controls()

    def set_orientation(self, black_bottom):
        self.black_bottom.blockSignals(True)
        self.black_bottom.setChecked(black_bottom)
        self.black_bottom.blockSignals(False)

    @property
    def tracker(self):
        return self.session.tracker

    def initialize_from_frame(self, force_orientation=False):
        orientation = self.black_bottom.isChecked() if force_orientation else None
        result = identify_board(
            self.frame,
            self.recognizer,
            CHESS_TEMPLATES,
            lambda: (
                render_board_image(chess.Board()),
                render_board_image(chess.Board(), themed=False),
            ),
            orientation,
        )
        if result is None:
            self.status.setText(
                "Chưa nhận diện được bàn cờ. Kiểm tra vùng chọn hoặc dùng bộ quân Neo, hoặc hiệu chỉnh ở thế khai cuộc."
            )
            return
        self.recognizer = result.recognizer
        self.set_orientation(result.black_bottom)
        self.tracker.reset(
            result.board.fen(en_passant="fen"), unknown_castling=result.approximate
        )
        self.approximate_position = result.approximate
        self.start_tracking()

    def start_tracking(self):
        self.session.reset_observation()
        self.confirmed_fen = self.tracker.board.fen()
        self.last_analysis_fen = None
        self.best_move = None
        self.fen.setText(self.confirmed_fen)
        self.preview.show_image(self.frame, self.black_bottom.isChecked())
        self.detected.setText("Nhận diện: " + self.tracker.board.board_fen())
        self.update_status("Đã nhận diện bàn cờ")
        self.record_confirmed()
        self.timer.start()
        self.request_auto_analysis()
        self.refresh_controls()

    def keep_window_off_board(self):
        if not self.region:
            return
        ratio = QApplication.primaryScreen().devicePixelRatio()
        board_rect = QRect(
            round(self.region["left"] / ratio),
            round(self.region["top"] / ratio),
            round(self.region["width"] / ratio),
            round(self.region["height"] / ratio),
        )
        if not self.frameGeometry().intersects(board_rect):
            return
        available = QApplication.primaryScreen().availableGeometry()
        right_space = available.right() - board_rect.right()
        left_space = board_rect.left() - available.left()
        side_space = max(left_space, right_space)
        if side_space >= 450:
            self.preview.hide()
            self.resize(
                min(440, side_space - 20),
                min(self.sizeHint().height(), available.height() - 30),
            )
            x = (
                board_rect.right() + 10
                if right_space >= left_space
                else available.left()
            )
            self.move(x, available.top() + 10)
            return
        self.showMinimized()

    def update_status(self, prefix):
        turn = "Trắng" if self.tracker.board.turn else "Đen"
        estimate = (
            " · FEN ước tính, kiểm tra lượt/nhập thành"
            if self.approximate_position
            else ""
        )
        self.status.setText(f"{prefix} · Lượt {turn}{estimate}")

    def calibrate(self):
        self.pause()
        self.hide()
        QTimer.singleShot(300, self.calibrate_after_hide)

    def calibrate_after_hide(self):
        try:
            self.frame, _ = capture(self.region)
            recognizer = PieceRecognizer()
            recognizer.calibrate(self.frame, self.black_bottom.isChecked())
            self.recognizer = recognizer
            self.tracker.reset()
            self.approximate_position = False
            self.start_tracking()
        except Exception as error:
            QMessageBox.warning(self, "Hiệu chỉnh thất bại", str(error))
        finally:
            self.show()
            if self.timer.isActive():
                self.keep_window_off_board()
            self.refresh_controls()

    def toggle_scan(self):
        if self.timer.isActive():
            self.pause()
            self.status.setText("Đã dừng theo dõi.")
            return
        self.overlay.hide()
        self.session.reset_observation()
        self.timer.start()
        self.status.setText("Đang theo dõi bàn cờ…")
        self.keep_window_off_board()
        self.refresh_controls()

    def read_board(self):
        try:
            if not source_visible(self.source_hwnd, self.region):
                self.session.reset_observation()
                self.invalidate_suggestion()
                self.status.setText(
                    "Bàn cờ đang bị che hoặc cửa sổ đã thu nhỏ. Quay lại cửa sổ bàn cờ để tiếp tục."
                )
                self.detected.setText("Giữ nguyên ảnh bàn cờ cuối cùng.")
                self.render_suggestion()
                return
            if self.tab_source:
                frame = self.tab_frame()
                if frame is None:
                    return
            else:
                frame, _ = self.overlay.capture_board(self.region)
            recognition = self.recognizer.recognize(
                frame, self.black_bottom.isChecked()
            )
            symbols = recognition.symbols
            if not recognition.confident:
                symbols = self.session.resolve_partial(
                    symbols, recognition.uncertain_squares
                )
            if symbols is None:
                self.session.reset_observation()
                self.invalidate_suggestion()
                self.render_suggestion()
                squares = ", ".join(
                    chess.square_name(s) for s in recognition.uncertain_squares[:8]
                )
                self.detected.setText(
                    f"Ô chưa chắc chắn: {squares}"
                    if squares
                    else "Không nhận diện đủ hai vua."
                )
                self.status.setText(
                    "Ảnh chưa chắc chắn. Đang chờ ảnh rõ hơn, giữ nguyên FEN đã đồng bộ."
                )
                return

            self.frame = frame
            self.detected.setText("Nhận diện: " + placement_fen(symbols))
            observation = self.session.observe(symbols)
            if observation.state == "pending":
                if observation.changed:
                    self.invalidate_suggestion()
                self.status.setText("Đang xác nhận thế cờ…")
                self.render_suggestion()
                return
            if observation.state == "cached":
                self.render_suggestion()
                return
            result = observation.result
            if (
                result not in ("unchanged", "unmatched", "ambiguous")
                and self.timer.isActive()
            ):
                after = self.tracker.board
                before = after.copy(stack=1)
                move = before.pop()
                if self.grade_job:
                    self.grade_job.cancel()
                self.grade_position = after.fen()
                self.grade_badge = None
                self.grade_square = move.to_square
                self.grade_job = self.grader.submit(
                    self.evaluator, self.engine.text().strip(), before, move
                )
            if result == "unmatched":
                self.status.setText(
                    "Mất đồng bộ. Chưa tìm thấy chuỗi nước hợp lệ. Kiểm tra ảnh hoặc đồng bộ FEN."
                )
            elif result == "ambiguous":
                self.status.setText(
                    "Mất đồng bộ. Có nhiều chuỗi nước đi phù hợp. Hãy đồng bộ FEN."
                )
            else:
                self.confirmed_fen = self.tracker.board.fen()
                self.fen.setText(self.confirmed_fen)
                if result == "unchanged":
                    self.update_status("Đã đồng bộ")
                elif " " in result:
                    self.update_status(
                        f"Đã khôi phục {len(result.split())} nước: {result}"
                    )
                else:
                    self.update_status(f"Nước đi: {result}")
                self.record_confirmed()
                self.request_auto_analysis()
            self.render_suggestion()
        except Exception as error:
            self.pause()
            self.status.setText(f"Lỗi nhận diện: {error}")

    def sync_fen(self):
        try:
            self.tracker.reset(self.fen.text().strip())
            self.session.reset_observation()
            self.approximate_position = False
            self.confirmed_fen = self.tracker.board.fen()
            self.last_analysis_fen = None
            self.best_move = None
            self.status.setText("Đã đồng bộ trạng thái FEN.")
            self.record_confirmed()
            if self.region is not None and self.recognizer.templates:
                self.timer.start()
                self.refresh_controls()
        except ValueError as error:
            QMessageBox.warning(self, "FEN không hợp lệ", str(error))

    def swap_turn(self):
        board = self.tracker.board.copy(stack=False)
        board.turn = not board.turn
        board.ep_square = None
        if not board.is_valid():
            self.status.setText("Không thể đổi lượt: thế cờ sẽ không hợp lệ.")
            return
        self.invalidate_suggestion()
        self.tracker.reset(board.fen())
        self.session.reset_observation()
        self.confirmed_fen = board.fen()
        self.fen.setText(self.confirmed_fen)
        self.update_status("Đã đổi lượt")
        self.record_confirmed()
        self.request_auto_analysis()

    def pick_engine(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn Stockfish", "", "Engine (*.exe)"
        )
        if path:
            self.engine.setText(path)

    def analyze(self):
        path = self.engine.text().strip()
        if not Path(path).is_file():
            QMessageBox.information(
                self, "Stockfish", "Hãy chọn file thực thi Stockfish (.exe)."
            )
            return
        try:
            fen = self.fen.text().strip()
            board = chess.Board(fen)
            if not board.is_valid():
                raise ValueError("FEN không hợp lệ.")
        except ValueError as error:
            QMessageBox.warning(self, "FEN không hợp lệ", str(error))
            return
        self.begin_analysis(path, fen, automatic=False)

    def invalidate_suggestion(self):
        self.confirmed_fen = None
        self.last_analysis_fen = None
        self.best_move = None
        self.overlay.hide()
        self.results.setPlainText("Đang chờ xác nhận thế cờ mới…")

    def auto_analysis_changed(self, checked):
        if checked:
            self.last_analysis_fen = None
            self.request_auto_analysis()
        else:
            self.best_move = None
            self.overlay.hide()
            self.render_suggestion()

    def overlay_changed(self, checked):
        if checked:
            self.render_suggestion()
        else:
            self.overlay.hide()

    def render_suggestion(self):
        if self.grade_job and self.grade_job.done():
            try:
                label = self.grade_job.result()
                self.grade_badge = (self.grade_square, label) if label else None
                if label and self.recording and self.grade_position:
                    self.recording.annotate(self.grade_position, grade=label)
            except Exception as error:
                self.status.setText(f"Lỗi đánh giá nước đi: {error}")
            self.grade_job = None
        badge = (
            self.grade_badge
            if self.confirmed_fen and self.confirmed_fen == self.grade_position
            else None
        )
        self.preview.badge = self.overlay.badge = badge
        if self.frame is None:
            return
        captured = None
        board = self.tracker.board
        if self.best_move and board.is_capture(self.best_move):
            captured = self.best_move.to_square
            if board.is_en_passant(self.best_move):
                captured = chess.square(
                    chess.square_file(captured),
                    chess.square_rank(self.best_move.from_square),
                )
        self.preview.show_image(
            self.frame, self.black_bottom.isChecked(), self.best_move, captured
        )
        if (self.best_move or badge) and self.show_overlay.isChecked() and self.region:
            self.overlay.show_move(
                self.region, self.best_move, self.black_bottom.isChecked(), captured
            )
        else:
            self.overlay.hide()

    def player_changed(self):
        self.best_move = None
        self.last_analysis_fen = None
        self.render_suggestion()
        self.request_auto_analysis()

    def my_turn(self):
        return self.tracker.board.turn == (self.player_side.currentIndex() == 0)

    def request_auto_analysis(self):
        if (
            not self.auto_analysis.isChecked()
            or not self.timer.isActive()
            or self.analysis_thread is not None
        ):
            return
        if self.confirmed_fen is None or self.confirmed_fen == self.last_analysis_fen:
            return
        if not self.my_turn():
            self.results.setPlainText("Đang chờ nước đi của đối thủ.")
            return
        path = self.engine.text().strip()
        if not Path(path).is_file():
            self.results.setPlainText(
                "Không tìm thấy Stockfish. Chọn file engine để phân tích."
            )
            return
        self.begin_analysis(path, self.confirmed_fen, automatic=True)

    def begin_analysis(self, path, fen, automatic):
        if self.analysis_thread is not None:
            return
        self.active_analysis_fen = fen
        self.active_automatic = automatic
        self.last_analysis_fen = fen
        self.results.setPlainText("Stockfish đang phân tích…")
        self.analysis_matches_frame = False
        if automatic:
            self.analysis_matches_frame = True
        elif self.frame is not None and self.recognizer.templates:
            recognition = self.recognizer.recognize(
                self.frame, self.black_bottom.isChecked()
            )
            self.analysis_matches_frame = (
                recognition.confident
                and placement_fen(recognition.symbols) == chess.Board(fen).board_fen()
            )
        self.analysis_thread = QThread(self)
        self.worker = AnalysisWorker(
            (self.live_engine or self.analyzer) if automatic else self.analyzer,
            path,
            fen,
            seconds=0.12 if automatic else 0.35,
        )
        self.worker.moveToThread(self.analysis_thread)
        self.analysis_thread.started.connect(self.worker.run)
        self.worker.completed.connect(self.analysis_finished)
        self.worker.failed.connect(self.analysis_failed)
        self.worker.completed.connect(self.analysis_thread.quit)
        self.worker.failed.connect(self.analysis_thread.quit)
        self.analysis_thread.finished.connect(self.worker.deleteLater)
        self.analysis_thread.finished.connect(self.thread_finished)
        self.analysis_thread.start()
        self.refresh_controls()

    def analysis_finished(self, lines):
        if self.active_automatic and (
            self.active_analysis_fen != self.confirmed_fen
            or not self.auto_analysis.isChecked()
            or not self.my_turn()
        ):
            return
        if not lines:
            self.results.setPlainText("Ván cờ đã kết thúc.")
            return
        self.results.setPlainText(
            "\n\n".join(
                f"{index}. {san}  ({score})\n{pv}"
                for index, (_, san, score, pv) in enumerate(lines, 1)
            )
        )
        if self.analysis_matches_frame and (
            not self.timer.isActive() or self.active_analysis_fen == self.confirmed_fen
        ):
            self.best_move = lines[0][0]
            self.record_confirmed()
            self.render_suggestion()

    def analysis_failed(self, error):
        self.results.setPlainText("Lỗi Stockfish: " + error)

    def thread_finished(self):
        self.analysis_thread.deleteLater()
        self.analysis_thread = None
        self.active_analysis_fen = None
        self.refresh_controls()
        self.request_auto_analysis()

    def open_practice(self):
        if self.practice is None:
            self.practice = PracticeBoard()
        self.practice.show()
        self.practice.raise_()

    def closeEvent(self, event):
        if self.analysis_thread is not None:
            self.status.setText("Đợi Stockfish phân tích xong trước khi đóng.")
            event.ignore()
            return
        self.pause()
        self.stop_tab()
        if self.live_engine:
            self.live_engine.close()
        self.grader.shutdown(wait=False, cancel_futures=True)
        if self.practice:
            self.practice.close()
        event.accept()
        self.closed.emit()
