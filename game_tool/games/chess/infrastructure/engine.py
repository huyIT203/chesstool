import subprocess


def grade_move(path, before, move):
    import chess.engine

    options = (
        {"creationflags": subprocess.CREATE_NO_WINDOW}
        if hasattr(subprocess, "CREATE_NO_WINDOW")
        else {}
    )
    with chess.engine.SimpleEngine.popen_uci(path, timeout=15, **options) as engine:
        limit = chess.engine.Limit(depth=11)
        choices = engine.analyse(before, limit, multipv=2)
        scores = [
            item["score"].pov(before.turn).score(mate_score=100000) for item in choices
        ]
        for index, item in enumerate(choices):
            if item["pv"][0] == move:
                played = scores[index]
                break
        else:
            item = engine.analyse(before, limit, root_moves=[move])
            played = item["score"].pov(before.turn).score(mate_score=100000)
    if scores[0] - played >= 200:
        return "??"
    if (
        move == choices[0]["pv"][0]
        and len(scores) == 2
        and scores[0] - scores[1] >= 150
    ):
        return "!!"
    if scores[0] - played <= 40:
        return "★"
    return None


def analyze_position(path: str, fen: str, seconds: float = 1.0):
    import chess.engine

    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError("FEN không hợp lệ.")
    if board.is_game_over():
        return []
    options = (
        {"creationflags": subprocess.CREATE_NO_WINDOW}
        if hasattr(subprocess, "CREATE_NO_WINDOW")
        else {}
    )
    with chess.engine.SimpleEngine.popen_uci(path, timeout=15, **options) as engine:
        results = engine.analyse(board, chess.engine.Limit(time=seconds), multipv=3)
    return format_lines(board, results)


def format_lines(board, results):
    lines = []
    for result in results:
        moves = result.get("pv", [])
        if not moves:
            continue
        score = result["score"].white()
        if score.is_mate():
            evaluation = f"M{score.mate():+d}"
        else:
            evaluation = f"{score.score() / 100:+.2f}"
        lines.append(
            (moves[0], board.san(moves[0]), evaluation, board.variation_san(moves[:6]))
        )
    return lines


class LiveStockfish:
    """Owned by one window and used by one analysis worker at a time."""

    def __init__(self):
        self.engine = None
        self.path = None

    def __call__(self, path, fen, seconds=0.12):
        import chess.engine

        board = chess.Board(fen)
        if board.is_game_over():
            return []
        if self.engine is None or path != self.path:
            self.close()
            self.engine = chess.engine.SimpleEngine.popen_uci(
                path,
                timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            self.path = path
        try:
            result = self.engine.analyse(board, chess.engine.Limit(time=seconds))
            return format_lines(board, [result])
        except Exception:
            self.close()
            raise

    def close(self):
        if self.engine is not None:
            self.engine.close()
            self.engine = None
