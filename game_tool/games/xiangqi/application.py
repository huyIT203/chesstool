"""Verified Xiangqi moves and analysis results, independent of the UI or engine."""

from .domain import Position, square_at


class XiangqiSession:
    def __init__(self):
        self.reset(Position.start())

    def reset(self, position):
        self.positions = [position]
        self.moves = []
        self.scores = [None]
        self.position = position
        # Preserve the complete game history when the start is known.
        self.history = [] if position == Position.start() else None
        self.clear_analysis()
        self.reset_observation()

    def clear_analysis(self):
        self.legal = ()
        self.best = None

    def accept_analysis(self, position, legal, best, score=None):
        if position == self.position:
            self.legal, self.best = legal, best
            self.scores[-1] = score if position.red or score is None else -score

    def play(self, move):
        if move not in self.legal:
            raise ValueError("Nước đi không hợp lệ.")
        self.position = self.position.play(move)
        self.moves.append(move)
        self.positions.append(self.position)
        self.scores.append(None)
        if self.history is not None:
            self.history.append(move)
        self.clear_analysis()
        self.reset_observation()

    def reset_observation(self):
        self._last_read = None
        self.confirmed_frames = 0

    def observe(self, cells, analyzing=False):
        if cells == self.position.cells:
            self._last_read = None
            self.confirmed_frames = min(3, self.confirmed_frames + 1)
            return "unchanged", None
        self.confirmed_frames = 0
        if cells != self._last_read:
            self._last_read = cells
            return "pending", None
        if analyzing:
            return "pending", None
        matches = [
            move for move in self.legal if self.position.play(move).cells == cells
        ]
        if len(matches) == 1:
            return "matched", matches[0]
        return "unmatched", None


def recover_pair(position, legal, cells, legal_moves, history=None):
    """Return a unique two-ply path verified by the engine, or an empty tuple."""
    found = None
    for first in legal:
        middle = position.play(first)
        changes = [i for i, (a, b) in enumerate(zip(middle.cells, cells)) if a != b]
        if len(changes) != 2:
            continue
        for origin, dest in (changes, changes[::-1]):
            piece = middle.cells[origin]
            if (
                cells[origin] != "."
                or piece == "."
                or piece != cells[dest]
                or piece.isupper() != middle.red
            ):
                continue
            second = square_at(*divmod(origin, 9)) + square_at(*divmod(dest, 9))
            path = (*history, first) if history is not None else ()
            replies = legal_moves(middle, path)
            if second in replies:
                if found:
                    return ()
                found = first, second, replies
    return found or ()


def move_grade(before, after, red):
    if before is None or after is None:
        return ""
    loss = (before - after) * (1 if red else -1)
    if loss >= 200:
        return "Sai lầm"
    if loss >= 80:
        return "Thiếu chính xác"
    return "Tốt"


def recover_and_analyze(position, legal, cells, history, legal_moves, evaluate):
    path = recover_pair(position, legal, cells, legal_moves, history)
    if not path:
        return None
    first, second, _ = path
    intermediate = position.play(first)
    moves = (*history, first) if history is not None else ()
    analysis = evaluate(intermediate, moves)
    return first, second, analysis
