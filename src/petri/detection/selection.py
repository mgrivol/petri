"""The best set of candidates that do not overlap."""

import numpy as np

# A candidate must score more than this. Lower finds more colonies and more mistakes.
CUT = 0.30

WHOLE, NESTED, PIECES = range(3)


def select(parent: np.ndarray, is_piece: np.ndarray, scores: np.ndarray) -> list[int]:
    """The chosen candidates, by index. Parents must come before their children.

    A region counts either as one colony, as the best of the regions nested in it, or
    as the best of the pieces it was cut into, whichever adds up to the most.
    """
    worth = np.zeros((len(scores), 3))
    worth[:, WHOLE] = np.maximum(scores - CUT, 0)
    way = np.where(is_piece, PIECES, NESTED)
    for index in reversed(range(len(scores))):
        if parent[index] >= 0:
            worth[parent[index], way[index]] += worth[index].max()

    choice = worth.argmax(1)
    chosen = []
    # Whether every region around this one gave way to what it contains.
    reached = np.zeros(len(scores), bool)
    for index, above in enumerate(parent):
        reached[index] = above < 0 or (reached[above] and choice[above] == way[index])
        if reached[index] and choice[index] == WHOLE and worth[index, WHOLE] > 0:
            chosen.append(index)
    return chosen
