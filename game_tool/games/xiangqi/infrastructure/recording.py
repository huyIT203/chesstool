import json
import os
from pathlib import Path
from uuid import uuid4

from game_tool.config import RECORDS_DIR


class GameRecord:
    def __init__(self):
        self.directory = RECORDS_DIR / "xiangqi"
        self.path = self.directory / f"{uuid4().hex}.json"

    def save(self, session):
        data = {
            "start": "".join(session.positions[0].cells),
            "red": session.positions[0].red,
            "moves": session.moves,
            "scores": session.scores,
        }
        self.directory.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(data), encoding="utf8")
        os.replace(temp, self.path)

    @staticmethod
    def load(path):
        from game_tool.games.xiangqi.domain import Position

        data = json.loads(Path(path).read_text(encoding="utf8"))
        start = data["start"]
        if len(start) != 90 or set(start) - set(".rnbakcpRNBAKCP"):
            raise ValueError("Bản ghi không hợp lệ.")
        positions = [Position(tuple(start), data["red"])]
        for move in data["moves"]:
            positions.append(positions[-1].play(move))
        if len(data["scores"]) != len(positions):
            raise ValueError("Thiếu dữ liệu thế cờ.")
        return positions, data["moves"], data["scores"]
