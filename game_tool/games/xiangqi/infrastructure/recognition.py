from pathlib import Path
from tempfile import NamedTemporaryFile

import cv2
import numpy as np

from game_tool.games.xiangqi.domain import Position, square_at


def remove_move_brackets(image):
    """Mask sparse corner strokes by their size and location on the grid."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    green = cv2.inRange(hsv, (36, 110, 115), (86, 255, 255))
    if not cv2.countNonZero(green):
        return image
    count, labels, stats, centers = cv2.connectedComponentsWithStats(green)
    height, width = green.shape
    dx, dy = width / 9, height / 10
    keep = np.zeros(count, np.uint8)
    for i in range(1, count):
        _, _, w, h, area = stats[i]
        x, y = centers[i]
        # Markers occupy corners around an intersection. Leave the character,
        # circular rim and long grid lines intact, even on green board themes.
        off_x = abs((x / dx) % 1 - 0.5)
        off_y = abs((y / dy) % 1 - 0.5)
        if (
            w <= 0.38 * dx
            and h <= 0.38 * dy
            and area <= 0.075 * dx * dy
            and min(off_x, off_y) >= 0.09
        ):
            keep[i] = 255
    mask = keep[labels]
    if not 0 < cv2.countNonZero(mask) < mask.size * 0.012:
        return image
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8))
    return cv2.inpaint(image, mask, 3, cv2.INPAINT_TELEA)


class XiangqiRecognizer:
    """Calibrate against a known opening layout, one sample set per board theme."""

    SIZE = 40

    def __init__(self):
        self.uncertain_squares = ()
        self.templates = {}
        yy, xx = np.ogrid[: self.SIZE, : self.SIZE]
        radius2 = (xx - (self.SIZE - 1) / 2) ** 2 + (yy - (self.SIZE - 1) / 2) ** 2
        self.outer_pixels = (
            radius2[radius2 <= (self.SIZE * 0.39) ** 2] > (self.SIZE * 0.19) ** 2
        )

    def features(self, image, flipped=False):
        size = self.SIZE
        image = cv2.resize(image, (9 * size, 10 * size), interpolation=cv2.INTER_AREA)
        yy, xx = np.ogrid[:size, :size]
        mask = (xx - (size - 1) / 2) ** 2 + (yy - (size - 1) / 2) ** 2 <= (
            size * 0.39
        ) ** 2
        cells = []
        for row in range(10):
            for col in range(9):
                tile = image[
                    row * size : (row + 1) * size, col * size : (col + 1) * size
                ]
                lab = cv2.cvtColor(tile, cv2.COLOR_BGR2LAB).astype(np.float32) / 255
                # Weight the center character more than the circular rim.
                lab[10:30, 10:30] *= 1.8
                cells.append(lab[mask])
        return list(reversed(cells)) if flipped else cells

    def calibrate(self, image, flipped=False):
        image = remove_move_brackets(image)
        if opening_orientation(image) != flipped:
            raise ValueError("Chưa xác minh được thế khai cuộc và chiều bàn.")
        templates = {}
        for symbol, feature in zip(
            Position.start().cells, self.features(image, flipped)
        ):
            templates.setdefault(symbol, []).append(feature)
        # Compare each repeated opening piece with independent exemplars.
        # A training tile is always an exact match for itself.
        for symbol, samples in templates.items():
            if symbol == "." or len(samples) < 2:
                continue
            rivals = np.concatenate([v for k, v in templates.items() if k != symbol])
            for i, sample in enumerate(samples):
                same = min(
                    np.abs(sample - other).mean()
                    for j, other in enumerate(samples)
                    if i != j
                )
                other = np.abs(rivals - sample).mean(axis=(1, 2)).min()
                if other <= same:
                    raise ValueError("Quân cùng loại không khớp ở thế khai cuộc.")
        self.templates = {key: np.asarray(values) for key, values in templates.items()}

    def recognize(self, image, flipped=False):
        image = remove_move_brackets(image)
        symbols = []
        unresolved = []
        features = self.features(image, flipped)
        for i, cell in enumerate(features):
            distance, symbol, margin = self.match(cell)
            symbols.append(symbol)
            if not self.confident(distance, margin):
                unresolved.append(i)
        self.uncertain_squares = ()
        if not unresolved:
            return tuple(symbols), 0

        # Small changes in scale or grid-line thickness can shift the character
        # within its tile. Require agreement across independently aligned crops.
        votes = {i: [] for i in unresolved}
        normalized = cv2.resize(image, (360, 400), interpolation=cv2.INTER_AREA)
        # Restore faint character edges before downsampling the native capture.
        # Only unresolved tiles vote, and one sharpened match alone cannot decide.
        sigma = max(0.7, min(image.shape[1] / 9, image.shape[0] / 10) * 0.023)
        low_pass = cv2.GaussianBlur(image, (0, 0), sigma)
        sharpened = cv2.addWeighted(image, 1.65, low_pass, -0.65, 0)
        enhanced = self.features(sharpened, flipped)
        for i in unresolved:
            distance, symbol, margin = self.match(enhanced[i])
            if self.confident(distance, margin):
                votes[i].append(symbol)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            shifted = self.features(np.roll(normalized, (dy, dx), axis=(0, 1)), flipped)
            for i in unresolved:
                distance, symbol, margin = self.match(shifted[i])
                if self.confident(distance, margin):
                    votes[i].append(symbol)
        remaining = []
        for i, choices in votes.items():
            if len(choices) >= 2 and len(set(choices)) == 1:
                symbols[i] = choices[0]
            elif not choices and self.matches_marked_empty(features[i]):
                symbols[i] = "."
            else:
                remaining.append(i)
        self.uncertain_squares = tuple(remaining)
        return tuple(symbols), len(remaining)

    def matches_marked_empty(self, cell):
        # A last-move dot covers the center, leaving the surrounding board visible.
        # Require the ring to agree with an empty sample and exclude piece rims.
        ring = cell[self.outer_pixels]
        distances = {
            symbol: np.abs(group[:, self.outer_pixels] - ring).mean(axis=(1, 2)).min()
            for symbol, group in self.templates.items()
        }
        empty = distances.pop(".")
        return empty < 0.025 and min(distances.values()) - empty > 0.025

    def match(self, cell):
        scores = sorted(
            (float(np.abs(group - cell).mean(axis=(1, 2)).min()), symbol)
            for symbol, group in self.templates.items()
        )
        (distance, symbol), (runner, _) = scores[:2]
        return distance, symbol, runner - distance

    @staticmethod
    def confident(distance, margin):
        return distance <= 0.13 and margin >= (0.005 if distance > 0.018 else 0.0005)

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as stream:
            temp = Path(stream.name)
        try:
            with temp.open("wb") as stream:
                np.savez_compressed(
                    stream,
                    **{
                        ("empty" if k == "." else k): v
                        for k, v in self.templates.items()
                    },
                )
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)

    @classmethod
    def load(cls, path):
        recognizer = cls()
        with np.load(path) as data:
            recognizer.templates = {
                ("." if key == "empty" else key): data[key] for key in data.files
            }
        if set(recognizer.templates) != set(Position.start().cells):
            raise ValueError("Bộ mẫu thiếu quân.")
        shape = recognizer.features(np.zeros((40, 40, 3), np.uint8))[0].shape
        if any(
            v.ndim != 3
            or not len(v)
            or v.shape[1:] != shape
            or not np.isfinite(v).all()
            for v in recognizer.templates.values()
        ):
            raise ValueError("Dữ liệu mẫu không hợp lệ.")
        return recognizer


def _axis_grid(gray, count, axis):
    # Long straight grid lines have consistent directional contrast across the board.
    grad = cv2.Sobel(gray, cv2.CV_32F, int(axis == 0), int(axis == 1), ksize=3)
    strength = np.minimum(abs(grad), 120)
    # Keep continuous edges along the grid direction. Piece outlines and
    # characters have strong gradients too, but only over short segments.
    span = max(5, gray.shape[axis] // 25)
    kernel = np.ones((span, 1) if axis == 0 else (1, span), np.uint8)
    straight = cv2.morphologyEx(strength, cv2.MORPH_OPEN, kernel)
    projection = (0.15 * straight + strength).mean(axis=axis)
    projection = np.convolve(projection, [0.25, 0.5, 0.25], mode="same")
    length = len(projection)
    best = None
    nominal = length / (count + 2)
    extra_steps = int((nominal - length / (count + 4)) / 0.25)
    for step in np.arange(
        nominal - extra_steps * 0.25, length / (count - 1) + 0.25, 0.25
    ):
        starts = np.arange(max(0, int(length - 1 - (count - 1) * step)) + 1)
        points = np.rint(starts[:, None] + np.arange(count) * step).astype(int)
        values = projection[np.clip(points, 0, length - 1)]
        scores = np.median(values, axis=1) + values.mean(axis=1)
        i = scores.argmax()
        if best is None or scores[i] > best[0]:
            best = scores[i], starts[i], step
    if best is None or best[0] < 5 or best[0] < 2.5 * np.median(projection):
        raise ValueError("Chưa thấy đủ đường lưới. Hãy chọn toàn bộ bàn cờ.")
    return best[1:]


def board_bounds(image, rect):
    x, y, w, h = rect
    gray = cv2.cvtColor(image[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY)
    col, dx = _axis_grid(gray, 9, 0)
    row, dy = _axis_grid(gray, 10, 1)
    left, top = round(x + col - dx / 2), round(y + row - dy / 2)
    width, height = round(9 * dx), round(10 * dy)
    if (
        min(left, top) < 0
        or left + width > image.shape[1]
        or top + height > image.shape[0]
    ):
        raise ValueError("Vùng chọn thiếu mép bàn.")
    return left, top, width, height


def disc_positions(image):
    # Verify a disc at every occupied opening intersection and none elsewhere.
    gray = cv2.cvtColor(cv2.resize(image, (450, 500)), cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 35, 100)
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    occupied = set()
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if not (24 <= w <= 50 and 24 <= h <= 50 and 0.8 <= w / h <= 1.22):
            continue
        cx, cy = x + w / 2, y + h / 2
        col, row = int(cx // 50), int(cy // 50)
        if abs(cx % 50 - 25) < 6 and abs(cy % 50 - 25) < 6:
            occupied.add(row * 9 + col)
    expected = {i for i, p in enumerate(Position.start().cells) if p != "."}
    if occupied != expected:
        # Shaded discs can have broken contours even with a clearly visible rim.
        circles = cv2.HoughCircles(
            gray,
            cv2.HOUGH_GRADIENT,
            1,
            32,
            param1=100,
            param2=24,
            minRadius=16,
            maxRadius=24,
        )
        if circles is None:
            return occupied
        discs = {
            int(y // 50) * 9 + int(x // 50)
            for x, y, _ in circles[0]
            if abs(x % 50 - 25) < 6 and abs(y % 50 - 25) < 6
        }
        if discs == expected or len(discs ^ expected) < len(occupied ^ expected):
            occupied = discs
    return occupied


def opening_orientation(image):
    expected = {i for i, p in enumerate(Position.start().cells) if p != "."}
    if disc_positions(image) != expected:
        return None
    # Compare corresponding occupied intersections. Sampling the entire half
    # board also measures warm wood, river banners and decorative artwork.
    normalized = cv2.resize(image, (450, 500), interpolation=cv2.INTER_AREA)
    b, g, r = cv2.split(normalized.astype(np.float32))
    redness = np.maximum(0, r - np.maximum(g, b) - 18)
    contrasts = []
    for i in sorted(expected):
        if i >= 45:
            break
        row, col = divmod(i, 9)
        cx, cy = col * 50 + 25, row * 50 + 25
        opposite_y = 499 - cy
        upper = redness[cy - 12 : cy + 13, cx - 12 : cx + 13]
        lower = redness[opposite_y - 12 : opposite_y + 13, cx - 12 : cx + 13]
        contrasts.append(float(upper.mean() - lower.mean()))
    delta = float(np.median(contrasts))
    return None if abs(delta) < 0.4 else bool(delta > 0)


def learn_after_cannon_move(frame):
    """Recover a new theme when the only change is a non-capturing opening cannon move."""
    start = Position.start()
    expected = {i for i, piece in enumerate(start.cells) if piece != "."}
    image = remove_move_brackets(frame)
    occupied = disc_positions(image)
    missing, added = expected - occupied, occupied - expected
    if len(missing) != 1 or len(added) != 1:
        return None
    source, target = missing.pop(), added.pop()
    sr, sc = divmod(source, 9)
    tr, tc = divmod(target, 9)
    if sr != tr and sc != tc:
        return None
    step = (9 if sc == tc else 1) * (1 if target > source else -1)
    if any(i in expected for i in range(source + step, target, step)):
        return None
    # Reconstruct an opening image for the existing independent same-piece checks.
    h, w = image.shape[:2]
    dx, dy = round(w / 9), round(h / 10)
    restored = cv2.resize(image, (9 * dx, 10 * dy))
    tiles = restored.reshape(10, dy, 9, dx, 3)
    tiles[sr, :, sc], tiles[tr, :, tc] = (
        tiles[tr, :, tc].copy(),
        tiles[sr, :, sc].copy(),
    )
    flipped = opening_orientation(restored)
    if flipped is None:
        return None
    origin, destination = (89 - source, 89 - target) if flipped else (source, target)
    if start.cells[origin] != "C":
        return None
    position = start.play(
        square_at(*divmod(origin, 9)) + square_at(*divmod(destination, 9))
    )
    recognizer = XiangqiRecognizer()
    recognizer.calibrate(restored, flipped)
    if recognizer.recognize(frame, flipped) != (position.cells, 0):
        return None
    return recognizer, flipped, position


def turn_from_brackets(frame, cells, flipped):
    """Two green corner markers: the empty origin and the occupied destination."""
    sample = cv2.resize(frame, (450, 500), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(sample, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (36, 155, 150), (85, 255, 255))
    marked = []
    for row in range(10):
        for col in range(9):
            y, x = np.nonzero(
                mask[row * 50 : (row + 1) * 50, col * 50 : (col + 1) * 50]
            )
            if not 8 <= len(x) <= 440:
                continue
            if min(np.count_nonzero((x < 25) == side) for side in (True, False)) < 4:
                continue
            if all(
                np.any(((x < 25) == left) & ((y < 25) == top))
                for left in (True, False)
                for top in (True, False)
            ):
                i = row * 9 + col
                marked.append(cells[89 - i if flipped else i])
    if len(marked) == 2 and marked.count(".") == 1:
        return next(p for p in marked if p != ".").islower()
    return None
