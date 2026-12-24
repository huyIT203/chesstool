"""Decode browser frames and locate the chess grid as a single frame feed."""

import time
from dataclasses import dataclass

import cv2
import numpy as np

from game_tool.shared.infrastructure.tab import TabCapture

from .recognition import find_board_bounds


@dataclass(frozen=True)
class TabFrame:
    state: str
    image: np.ndarray | None = None


class TabBoardFeed:
    def __init__(self, source=None):
        self.source = source if source is not None else TabCapture()
        self._bounds = None
        self._stamp = None

    @property
    def url(self):
        return self.source.url

    def close(self):
        self.source.close()

    def reset_bounds(self):
        self._bounds = None

    def poll(self):
        latest = self.source.latest
        if not latest or time.monotonic() - latest[0] > 5:
            return TabFrame("stale")
        if latest[0] == self._stamp:
            return TabFrame("unchanged")
        self._stamp, data = latest
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            return TabFrame("unchanged")
        initial = self._bounds is None
        if initial:
            self._bounds = find_board_bounds(image, min_fraction=0.05)
            if not self._bounds:
                return TabFrame("searching")
        x, y, w, h = self._bounds
        return TabFrame("initial" if initial else "frame", image[y : y + h, x : x + w])
