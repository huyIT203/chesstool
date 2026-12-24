"""Resolve one low-confidence square against the last confirmed game state."""


def resolve_partial(current, observed, uncertain, successors):
    if len(uncertain) != 1 or len(current) != len(observed):
        return None
    square = uncertain[0]
    # Keep both generals/kings visible. Never infer a piece on a changed square.
    if current[square].lower() == "k":
        return None
    repaired = list(observed)
    repaired[square] = current[square]
    repaired = tuple(repaired)
    if repaired == current:
        # A legal move in either game changes at least two squares.
        return current
    matches = []
    for candidate in successors:
        if all(
            i == square or piece == observed[i] for i, piece in enumerate(candidate)
        ):
            matches.append(candidate)
            if len(matches) > 1:
                return None
    return repaired if matches == [repaired] else None
