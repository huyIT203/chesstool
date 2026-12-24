import re
from dataclasses import dataclass

START = "rnbakabnr/9/1c5c1/p1p1p1p1p/9/9/P1P1P1P1P/1C5C1/9/RNBAKABNR"
FILES = "abcdefghi"


def index(square):
    return (9 - int(square[1])) * 9 + FILES.index(square[0])


def square_at(row, column):
    return FILES[column] + str(9 - row)


@dataclass(frozen=True)
class Position:
    cells: tuple
    red: bool = True

    @classmethod
    def start(cls):
        expanded = "".join(
            "." * int(c) if c.isdigit() else c for c in START.replace("/", "")
        )
        return cls(tuple(expanded))

    def fen(self):
        rows = []
        for row in range(10):
            text = "".join(self.cells[row * 9 : (row + 1) * 9])
            rows.append(re.sub(r"\.+", lambda match: str(len(match.group())), text))
        return "/".join(rows) + (" w" if self.red else " b") + " - - 0 1"

    def play(self, move):
        origin, destination = index(move[:2]), index(move[2:])
        cells = list(self.cells)
        if cells[origin] == "." or cells[origin].isupper() != self.red:
            raise ValueError("Quân không hợp lệ.")
        cells[destination], cells[origin] = cells[origin], "."
        return Position(tuple(cells), not self.red)


def plausible_layout(cells):
    if len(cells) != 90 or set(cells) - set(".RNBAKCPrnbakcp"):
        return False
    opening = Position.start().cells
    if any(cells.count(p) > opening.count(p) for p in set(opening) - {"."}):
        return False
    for general, rows in (("K", range(7, 10)), ("k", range(3))):
        if cells.count(general) != 1:
            return False
        row, col = divmod(cells.index(general), 9)
        if row not in rows or col not in (3, 4, 5):
            return False
    black, red = cells.index("k"), cells.index("K")
    return black % 9 != red % 9 or any(p != "." for p in cells[black + 9 : red : 9])
