from dataclasses import dataclass
from pathlib import Path

import chess
import cv2
import numpy as np

from game_tool.games.chess.domain import board_symbols, placement_fen, screen_square


def find_board_bounds(
    image: np.ndarray, min_fraction=0.35
) -> tuple[int, int, int, int] | None:
    """Locate the flat two-color 8×8 grid inside an approximate screen region."""
    height, width = image.shape[:2]
    if min(width, height) < 192:
        return None
    sample = image[::2, ::2].reshape(-1, 3)
    quantized = sample // 16
    codes = (
        quantized[:, 0].astype(np.int32) * 256
        + quantized[:, 1].astype(np.int32) * 16
        + quantized[:, 2].astype(np.int32)
    )
    counts = np.bincount(codes, minlength=4096)
    common = np.argsort(counts)[-6:][::-1]
    colors = [
        np.median(sample[codes == code], axis=0)
        for code in common
        if counts[code] > len(sample) * 0.035
    ]
    masks = [
        cv2.inRange(
            image,
            np.clip(color - 12, 0, 255).astype(np.uint8),
            np.clip(color + 12, 0, 255).astype(np.uint8),
        )
        for color in colors
    ]
    kernel_size = max(3, min(width, height) // 70)
    kernel = np.ones((kernel_size, kernel_size), np.uint8)
    best = None
    best_score = 0.0
    for first in range(len(colors)):
        for second in range(first + 1, len(colors)):
            if np.linalg.norm(colors[first] - colors[second]) < 35:
                continue
            raw_mask = masks[first] | masks[second]
            mask = cv2.morphologyEx(raw_mask, cv2.MORPH_CLOSE, kernel)
            contours, _ = cv2.findContours(
                mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            for contour in contours:
                x, y, w, h = cv2.boundingRect(contour)
                if min(w, h) < 180:
                    continue
                # Closing can extend a contour by a few pixels. Recover the
                # actual outer edges from original board-colored pixels.
                left, top = max(0, x - kernel_size), max(0, y - kernel_size)
                right, bottom = (
                    min(width, x + w + kernel_size),
                    min(height, y + h + kernel_size),
                )
                edges = raw_mask[top:bottom, left:right] != 0
                rows = np.flatnonzero(edges.mean(axis=1) > 0.3)
                columns = np.flatnonzero(edges.mean(axis=0) > 0.3)
                if not len(rows) or not len(columns):
                    continue
                x, y = left + int(columns[0]), top + int(rows[0])
                w, h = int(columns[-1] - columns[0] + 1), int(rows[-1] - rows[0] + 1)
                if (
                    min(w, h) < 192
                    or not 0.85 <= w / h <= 1.15
                    or w * h < width * height * min_fraction
                ):
                    continue
                backgrounds = PieceRecognizer.square_backgrounds(
                    image[y : y + h, x : x + w]
                )
                parity = np.indices((8, 8)).sum(axis=0) % 2
                distance_a = np.linalg.norm(backgrounds - colors[first], axis=2)
                distance_b = np.linalg.norm(backgrounds - colors[second], axis=2)
                match_a = np.sum(np.where(parity == 0, distance_a, distance_b) < 25)
                match_b = np.sum(np.where(parity == 0, distance_b, distance_a) < 25)
                agreement = max(match_a, match_b)
                if agreement < 52:
                    continue
                score = agreement / 64 + w * h / (width * height) * 0.2
                if score > best_score:
                    best_score, best = score, (x, y, w, h)
    return best


@dataclass
class Recognition:
    symbols: tuple[str, ...]
    distances: dict[int, float]
    uncertain_squares: tuple[chess.Square, ...]

    @property
    def confident(self) -> bool:
        return (
            not self.uncertain_squares
            and self.symbols.count("K") == 1
            and self.symbols.count("k") == 1
        )


class PieceRecognizer:
    """Learn a piece set from a screenshot of the starting position."""

    SIZE = 48

    def __init__(self):
        self.templates: dict[str, list[np.ndarray]] = {}

    def _features(self, image: np.ndarray) -> np.ndarray:
        patch = cv2.resize(image, (self.SIZE, self.SIZE), interpolation=cv2.INTER_AREA)
        lab = cv2.cvtColor(patch, cv2.COLOR_BGR2LAB).astype(np.float32) / 255
        corners = np.concatenate(
            [lab[3:8, 3:8], lab[3:8, -8:-3], lab[-8:-3, 3:8], lab[-8:-3, -8:-3]]
        )
        background = np.median(corners.reshape(-1, 3), axis=0)
        distance = np.linalg.norm(lab - background, axis=2)
        mask = np.clip((distance - 0.035) * 12, 0, 1)
        # Lichess paints a red radial gradient behind the king in check.
        # A pixel cannot match the neutral Cburnett ink while it is strongly
        # red. Suppress the gradient, including its brown outer transition.
        b, g, r = cv2.split(patch.astype(np.int16))
        bright_red = (r - g > 80) & (r - b > 80)
        if bright_red.mean() > 0.04 and np.ptp(r - g) > 80:
            warm_background = (r - g > 18) & (r - b > 25)
            mask[warm_background] = 0
        mask[:4, :] = mask[-4:, :] = 0
        mask[:, :4] = mask[:, -4:] = 0
        # Board coordinates can be printed in the corners of edge squares.
        mask[:10, :10] = mask[:10, -10:] = mask[-10:, :10] = mask[-10:, -10:] = 0
        # Combine silhouette and luminance so a black and white piece of the
        # same shape remain distinguishable on different square colors.
        return np.stack([mask, mask * lab[:, :, 0]], axis=2)

    def _cells(self, image, black_bottom):
        height, width = image.shape[:2]
        if min(height, width) < 192:
            raise ValueError("Vùng bàn cờ phải rộng ít nhất 192 pixel.")
        # Normalize the whole board first so all cells share the same sampling
        # grid, including regions whose width is not divisible by eight.
        size = self.SIZE * 8
        image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
        for row in range(8):
            for column in range(8):
                cell = image[
                    row * self.SIZE : (row + 1) * self.SIZE,
                    column * self.SIZE : (column + 1) * self.SIZE,
                ]
                yield screen_square(row, column, black_bottom), self._features(cell)

    def calibrate(self, image: np.ndarray, black_bottom: bool):
        initial = board_symbols(chess.Board())
        templates: dict[str, list[np.ndarray]] = {}
        for square, feature in self._cells(image, black_bottom):
            symbol = initial[square]
            templates.setdefault(symbol, []).append(feature)
        empty_strength = max(np.mean(feature[:, :, 0]) for feature in templates["."])
        piece_strength = min(
            np.mean(feature[:, :, 0])
            for symbol, features in templates.items()
            if symbol != "."
            for feature in features
        )
        if empty_strength > 0.055 or piece_strength < empty_strength + 0.055:
            raise ValueError(
                "Các ô trống và ô có quân không khớp thế khai cuộc. Kiểm tra vùng chọn."
            )

        for symbol, features in templates.items():
            if symbol == "." or len(features) == 1:
                continue
            # Repeated pieces should resemble each other more than other pieces
            # of their own color, even on opposite square colors.
            others = [
                feature
                for other, group in templates.items()
                if other != "."
                and other != symbol
                and other.isupper() == symbol.isupper()
                for feature in group
            ]
            for feature in features:
                same = min(
                    self._distance(feature, peer)
                    for peer in features
                    if peer is not feature
                )
                different = min(self._distance(feature, peer) for peer in others)
                if same > 0.12 or same >= different + 0.015:
                    raise ValueError(
                        "Mẫu quân giống nhau không nhất quán. Kiểm tra thế khai cuộc và vùng chọn."
                    )

        # Conventional 2D sets use lighter white pieces. This catches a common
        # 180-degree orientation error; very low-contrast sets may need another theme.
        brightness = {
            symbol: np.median(
                [np.sum(f[:, :, 1]) / np.sum(f[:, :, 0]) for f in features]
            )
            for symbol, features in templates.items()
            if symbol != "."
        }
        if np.median([brightness[s] - brightness[s.lower()] for s in "PNBRQK"]) < 0.08:
            raise ValueError(
                "Không phân biệt được màu quân cờ. Kiểm tra chiều bàn cờ và theme."
            )

        for symbol in "KQ":
            # The king and queen have only one sample per side. Check their
            # silhouettes against the corresponding pieces of the opposite color.
            white = templates[symbol][0][:, :, 0]
            same = self._distance(white, templates[symbol.lower()][0][:, :, 0])
            different = min(
                self._distance(white, f[:, :, 0])
                for other in "kq"
                if other != symbol.lower()
                for f in templates[other]
            )
            if same >= different:
                raise ValueError(
                    "Mẫu vua và hậu không khớp. Hãy kiểm tra lại thế khai cuộc."
                )
        self.templates = templates

    @staticmethod
    def square_backgrounds(image: np.ndarray) -> np.ndarray:
        size = PieceRecognizer.SIZE * 8
        image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
        colors = np.empty((8, 8, 3), dtype=np.float32)
        for row in range(8):
            for column in range(8):
                cell = image[row * 48 : (row + 1) * 48, column * 48 : (column + 1) * 48]
                corners = np.concatenate(
                    [
                        cell[3:8, 3:8],
                        cell[3:8, -8:-3],
                        cell[-8:-3, 3:8],
                        cell[-8:-3, -8:-3],
                    ]
                )
                colors[row, column] = np.median(corners.reshape(-1, 3), axis=0)
        return colors

    def calibrate_reference(self, image: np.ndarray, directory: Path):
        """Match the Neo piece set using the colors of the selected board."""
        colors = self.square_backgrounds(image)
        backgrounds = []
        for color in colors.reshape(-1, 3):
            if all(np.linalg.norm(color - known) > 12 for known in backgrounds):
                backgrounds.append(color)
        if len(backgrounds) > 12:
            raise ValueError("Vùng chọn không có màu ô cờ nhất quán.")
        templates = {
            ".": [
                self._features(np.broadcast_to(color, (150, 150, 3)).astype(np.uint8))
                for color in backgrounds
            ]
        }
        for symbol in "PNBRQKpnbrqk":
            filename = ("w" if symbol.isupper() else "b") + symbol.lower() + ".png"
            piece = cv2.imread(str(directory / filename), cv2.IMREAD_UNCHANGED)
            if piece is None or piece.shape[2] != 4:
                raise ValueError("Thiếu mẫu quân cờ Neo.")
            alpha = piece[:, :, 3:4].astype(np.float32) / 255
            templates[symbol] = [
                self._features(
                    (piece[:, :, :3] * alpha + color * (1 - alpha)).astype(np.uint8)
                )
                for color in backgrounds
            ]
        self.templates = templates

    @staticmethod
    def _distance(feature: np.ndarray, template: np.ndarray) -> float:
        return float(np.mean(np.abs(feature - template)))

    def recognize(self, image: np.ndarray, black_bottom: bool) -> Recognition:
        if not self.templates:
            raise ValueError("Cần hiệu chỉnh mẫu quân cờ trước.")
        symbols = ["."] * 64
        distances = {}
        uncertain_squares = []
        for square, feature in self._cells(image, black_bottom):
            # Chess.com marks legal destinations with a small central dot.
            # Empty cells with that marker have no silhouette outside it.
            silhouette = feature[:, :, 0]
            outside = silhouette.copy()
            outside[16:32, 16:32] = 0
            if silhouette.sum() > 8 and outside.sum() < 1:
                distances[square] = 0.0
                continue
            scores = sorted(
                (
                    min(self._distance(feature, template) for template in templates),
                    symbol,
                )
                for symbol, templates in self.templates.items()
            )
            (distance, symbol), (runner_up, _) = scores[:2]
            symbols[square], distances[square] = symbol, distance
            # Reject both poor absolute matches and close races between classes.
            limit = 0.025 if symbol == "." else 0.075
            if (
                distance > limit
                or runner_up - distance < 0.018
                or distance > 0.80 * runner_up
            ):
                uncertain_squares.append(square)
        return Recognition(tuple(symbols), distances, tuple(uncertain_squares))


def infer_orientation(symbols: tuple[str, ...]) -> bool:
    """Infer which color is on the bottom from a white-bottom reading."""
    white = [
        chess.square_rank(square)
        for square, symbol in enumerate(symbols)
        if symbol.isupper()
    ]
    black = [
        chess.square_rank(square)
        for square, symbol in enumerate(symbols)
        if symbol.islower()
    ]
    return bool(white and black and np.mean(white) > np.mean(black))


def infer_visible_position(
    image: np.ndarray, symbols: tuple[str, ...], black_bottom: bool
):
    """Recover a playable position; historical rights can only be inferred from tracked moves."""
    if symbols == board_symbols(chess.Board()):
        return chess.Board(), False
    colors = PieceRecognizer.square_backgrounds(image)
    highlighted = []
    for parity in (0, 1):
        cells = [
            (row, column)
            for row in range(8)
            for column in range(8)
            if (row + column) % 2 == parity
        ]
        normal = np.median([colors[r, c] for r, c in cells], axis=0)
        highlighted.extend(
            screen_square(r, c, black_bottom)
            for r, c in cells
            if np.linalg.norm(colors[r, c] - normal) > 45
        )
    occupied = [square for square in highlighted if symbols[square] != "."]
    empty = [square for square in highlighted if symbols[square] == "."]
    last_move_known = len(highlighted) == 2 and len(occupied) == len(empty) == 1
    turn = (not symbols[occupied[0]].isupper()) if last_move_known else not black_bottom
    board = chess.Board(placement_fen(symbols) + (" w" if turn else " b") + " - - 0 1")
    if last_move_known:
        origin, destination = empty[0], occupied[0]
        pawn = symbols[destination]
        if pawn.lower() == "p" and chess.square_file(origin) == chess.square_file(
            destination
        ):
            if (
                pawn == "P"
                and chess.square_rank(origin) == 1
                and destination - origin == 16
            ) or (
                pawn == "p"
                and chess.square_rank(origin) == 6
                and origin - destination == 16
            ):
                board.ep_square = (origin + destination) // 2
    if not board.is_valid():
        board.turn = not board.turn
        board.ep_square = None
        if not board.is_valid():
            raise ValueError("Thế cờ nhận diện chưa hợp lệ. Kiểm tra vùng chọn.")
    return board, True


@dataclass
class RecognizedBoard:
    recognizer: PieceRecognizer
    board: chess.Board
    black_bottom: bool
    approximate: bool


def identify_board(
    image, previous, reference_directory, local_references, orientation=None
):
    """Try an opening calibration, then existing and built-in reference sets."""
    orientations = (False, True) if orientation is None else (orientation,)
    for flipped in orientations:
        recognizer = PieceRecognizer()
        try:
            recognizer.calibrate(image, flipped)
        except ValueError:
            continue
        return RecognizedBoard(recognizer, chess.Board(), flipped, False)

    candidates = [previous] if previous.templates else []
    for reference_image in local_references():
        local = PieceRecognizer()
        local.calibrate(reference_image, False)
        candidates.append(local)
    reference = PieceRecognizer()
    try:
        reference.calibrate_reference(image, reference_directory)
        candidates.append(reference)
    except ValueError:
        pass
    for recognizer in candidates:
        reading = recognizer.recognize(image, False)
        if not reading.confident:
            continue
        flipped = (
            infer_orientation(reading.symbols) if orientation is None else orientation
        )
        reading = recognizer.recognize(image, flipped)
        try:
            board, approximate = infer_visible_position(image, reading.symbols, flipped)
        except ValueError:
            continue
        return RecognizedBoard(recognizer, board, flipped, approximate)
    return None
