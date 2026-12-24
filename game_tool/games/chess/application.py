"""Track confirmed chess positions independently of frame capture and Qt."""

from dataclasses import dataclass
from time import monotonic

from game_tool.shared.observation import resolve_partial

from .domain import BoardTracker, board_symbols


@dataclass(frozen=True)
class Observation:
    state: str
    changed: bool = False
    result: str | None = None


class ChessSession:
    def __init__(self, tracker=None):
        self.tracker = tracker if tracker is not None else BoardTracker()
        self.reset_observation()

    def reset_observation(self):
        self._last_symbols = None
        self._last_result = None

    def resolve_partial(self, symbols, uncertain):
        board = self.tracker.board

        def successors():
            for move in board.legal_moves:
                candidate = board.copy(stack=False)
                candidate.push(move)
                yield board_symbols(candidate)

        return resolve_partial(board_symbols(board), symbols, uncertain, successors())

    def observe(self, symbols):
        """Require two matching frames; never search a stable position twice."""
        if symbols != self._last_symbols:
            self._first_seen = monotonic()
            self._last_symbols = symbols
            self._last_result = None
            return Observation(
                "pending", changed=symbols != board_symbols(self.tracker.board)
            )
        if self._last_result is not None:
            return Observation("cached")
        # A rook-first animation briefly resembles an ordinary rook move.
        if monotonic() - self._first_seen < 0.75:
            before = board_symbols(self.tracker.board)
            if symbols != before:
                for _, final in self.tracker.castles():
                    if symbols != final and all(
                        seen in (old, new)
                        for seen, old, new in zip(symbols, before, final)
                    ):
                        return Observation("pending", changed=True)
        self._last_result = self.tracker.update(symbols)
        return Observation("resolved", result=self._last_result)
