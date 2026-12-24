"""Store confirmed chess positions locally so a session can be reviewed later."""

import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4


class GameRecording:
    def __init__(self, directory: Path, black_bottom: bool):
        directory.mkdir(parents=True, exist_ok=True)
        now = datetime.now()
        self.path = directory / f"{now:%Y-%m-%d_%H-%M-%S}_{uuid4().hex[:6]}.json"
        self.data = {
            "started": now.isoformat(timespec="seconds"),
            "black_bottom": black_bottom,
            "positions": [],
        }

    @property
    def positions(self):
        return self.data["positions"]

    def save(self):
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        temporary.replace(self.path)

    def add_position(self, board):
        fen = board.fen()
        if self.positions and self.positions[-1]["fen"] == fen:
            return
        if not self.positions:
            self.positions.append(
                {"fen": fen, "san": None, "move": None, "label": "Bắt đầu ghi"}
            )
        else:
            # Reuse the tracker's verified move history, including recovered
            # moves. If the board was reselected and history is unavailable,
            # store an explicit new snapshot instead of inventing moves.
            previous_fen = self.positions[-1]["fen"]
            cursor = board.copy()
            moves = []
            while cursor.fen() != previous_fen and cursor.move_stack:
                after = cursor.fen()
                move = cursor.pop()
                moves.append(
                    {"fen": after, "san": cursor.san(move), "move": move.uci()}
                )
            if cursor.fen() == previous_fen:
                self.positions.extend(reversed(moves))
            else:
                self.positions.append(
                    {"fen": fen, "san": None, "move": None, "label": "Đồng bộ lại"}
                )
        self.save()

    def annotate(self, fen, **fields):
        for position in reversed(self.positions):
            if position["fen"] == fen:
                if any(position.get(key) != value for key, value in fields.items()):
                    position.update(fields)
                    self.save()
                return


def load_recordings(directory: Path):
    recordings = []
    for path in sorted(directory.glob("*.json"), reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["positions"]:
                recordings.append(data)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return recordings
