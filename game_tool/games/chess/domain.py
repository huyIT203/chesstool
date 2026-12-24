import chess


def screen_square(row: int, column: int, black_bottom: bool) -> chess.Square:
    if black_bottom:
        return chess.square(7 - column, row)
    return chess.square(column, 7 - row)


def square_center(
    square: chess.Square, width: float, height: float, black_bottom: bool
):
    column = chess.square_file(square)
    row = 7 - chess.square_rank(square)
    if black_bottom:
        column, row = 7 - column, 7 - row
    return (column + 0.5) * width / 8, (row + 0.5) * height / 8


def board_symbols(board: chess.Board) -> tuple[str, ...]:
    return tuple(
        piece.symbol() if (piece := board.piece_at(square)) else "."
        for square in chess.SQUARES
    )


def placement_fen(symbols: tuple[str, ...]) -> str:
    board = chess.Board.empty()
    for square, symbol in enumerate(symbols):
        if symbol != ".":
            board.set_piece_at(square, chess.Piece.from_symbol(symbol))
    return board.board_fen()


class BoardTracker:
    MAX_RECOVERY_PLIES = 3

    def __init__(self):
        self.board = chess.Board()
        self.unknown_rights = 0

    def reset(self, fen: str = chess.STARTING_FEN, *, unknown_castling=False):
        board = chess.Board(fen)
        if not board.is_valid():
            raise ValueError("FEN không mô tả một thế cờ hợp lệ.")
        self.board = board
        probe = board.copy(stack=False)
        probe.castling_rights = chess.BB_CORNERS if unknown_castling else 0
        self.unknown_rights = probe.clean_castling_rights()

    def castles(self):
        probe = self.board.copy(stack=False)
        probe.castling_rights |= self.unknown_rights
        for move in list(probe.generate_castling_moves()):
            probe.push(move)
            yield move, board_symbols(probe)
            probe.pop()

    def _push(self, move):
        if self.unknown_rights:
            probe = self.board.copy(stack=False)
            probe.castling_rights |= self.unknown_rights
            probe.push(move)
            self.unknown_rights &= probe.castling_rights
        self.board.push(move)

    def update(self, symbols: tuple[str, ...]) -> str:
        if symbols == board_symbols(self.board):
            return "unchanged"
        for move, final in self.castles():
            if final == symbols:
                notation = self.board.san(move)
                self._push(move)
                return notation
        for move in list(self.board.legal_moves):
            candidate = self.board.copy(stack=False)
            candidate.push(move)
            if board_symbols(candidate) == symbols:
                notation = self.board.san(move)
                self._push(move)
                return notation

        target = chess.Board.empty()
        for square, symbol in enumerate(symbols):
            if symbol != ".":
                target.set_piece_at(square, chess.Piece.from_symbol(symbol))

        candidate = self.board.copy(stack=False)
        matches = []

        def difference():
            return (
                (candidate.occupied_co[chess.WHITE] ^ target.occupied_co[chess.WHITE])
                | (candidate.occupied_co[chess.BLACK] ^ target.occupied_co[chess.BLACK])
                | (candidate.pawns ^ target.pawns)
                | (candidate.knights ^ target.knights)
                | (candidate.bishops ^ target.bishops)
                | (candidate.rooks ^ target.rooks)
                | (candidate.queens ^ target.queens)
                | (candidate.kings ^ target.kings)
            )

        def search(path, remaining):
            changed = difference()
            if not changed:
                matches.append(path)
                return
            # A legal move changes at most four squares (castling).
            if not remaining or changed.bit_count() > remaining * 4:
                return
            for move in candidate.legal_moves:
                if remaining == 1 and not (
                    changed & chess.BB_SQUARES[move.from_square]
                    and changed & chess.BB_SQUARES[move.to_square]
                ):
                    continue
                candidate.push(move)
                search(path + (move,), remaining - 1)
                candidate.pop()
                if len(matches) > 1:
                    return

        search((), self.MAX_RECOVERY_PLIES)
        if not matches:
            return "unmatched"
        if len(matches) > 1:
            return "ambiguous"
        notations = []
        for move in matches[0]:
            notations.append(self.board.san(move))
            self._push(move)
        return " ".join(notations)
