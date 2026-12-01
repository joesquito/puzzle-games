"""
Puzzle generation for Field Game (no pygame dependency).

Uniqueness by construction
--------------------------
A puzzle is only accepted if ``deduce()`` can solve it completely using forced
moves alone: a cell is painted a colour only when the *other* colour leads
straight to a rule violation.  Because no step ever involves a choice, the
solution is unique, and the puzzle is solvable by reasoning without guessing.
Puzzles the deduction engine cannot finish are thrown away.

Run ``python generate_puzzles.py`` to rebuild ``puzzles.json``.
"""
from __future__ import annotations

import random
from typing import Optional

EMPTY = 0
GREEN = 1
BLUE  = 2
_OTHER = {GREEN: BLUE, BLUE: GREEN}

Clues = dict[tuple[int, int], tuple[int, int]]   # (r, c) -> (size, colour)


def _adj4(n: int, r: int, c: int):
    if r > 0:
        yield r - 1, c
    if r < n - 1:
        yield r + 1, c
    if c > 0:
        yield r, c - 1
    if c < n - 1:
        yield r, c + 1


# ---------------------------------------------------------------------------
# Contradiction check
# ---------------------------------------------------------------------------

def _components(grid: list[list[int]], n: int):
    """Yield (colour, cells) for each connected block of painted cells."""
    seen = [[False] * n for _ in range(n)]
    for r in range(n):
        for c in range(n):
            if seen[r][c] or grid[r][c] == EMPTY:
                continue
            col = grid[r][c]
            cells, stack = [], [(r, c)]
            seen[r][c] = True
            while stack:
                cr, cc = stack.pop()
                cells.append((cr, cc))
                for nr, nc in _adj4(n, cr, cc):
                    if not seen[nr][nc] and grid[nr][nc] == col:
                        seen[nr][nc] = True
                        stack.append((nr, nc))
            yield col, cells


def contradiction(grid: list[list[int]], n: int, clues: Clues) -> bool:
    """True if the partly painted *grid* can no longer be completed legally.

    Every check here is sound (it only fires on a real dead end), so any
    deduction built on it is a forced move.
    """
    comps = list(_components(grid, n))
    comp_id: dict[tuple[int, int], int] = {}
    comp_clue: list[Optional[int]] = []
    for i, (col, cells) in enumerate(comps):
        sizes = [clues[x][0] for x in cells if x in clues]
        if len(sizes) > 1:
            return True                       # two clues in one field
        comp_clue.append(sizes[0] if sizes else None)
        for x in cells:
            comp_id[x] = i

    for i, (col, cells) in enumerate(comps):
        need = comp_clue[i]
        base = len(cells)
        if need is not None and base > need:
            return True                       # field already too big

        # Breadth-first growth.  Every cell on the way would become part of
        # this field, so a cell d steps out means the field has at least
        # base + d cells.  That bounds how far a field can reach.
        own = set(cells)
        dist = {x: 0 for x in cells}
        queue = list(cells)
        closed = True
        joinable = need is not None           # unclued: can it reach a clue?
        for cr, cc in queue:                  # queue grows while iterating
            d = dist[(cr, cc)]
            for nr, nc in _adj4(n, cr, cc):
                if (nr, nc) in dist:
                    continue
                v = grid[nr][nc]
                if v == _OTHER[col]:
                    continue
                if v == EMPTY and (cr, cc) in own:
                    closed = False
                if v == col and comp_clue[comp_id[(nr, nc)]] is not None:
                    # Reached a clued field of the same colour.
                    j = comp_id[(nr, nc)]
                    if need is None and base + d + len(comps[j][1]) <= comp_clue[j]:
                        joinable = True
                    continue
                if need is not None:
                    if base + d + 1 > need:
                        continue              # out of budget
                    if v == EMPTY and any(
                        grid[ar][ac] == col
                        and comp_id[(ar, ac)] != i
                        and comp_clue[comp_id[(ar, ac)]] is not None
                        for ar, ac in _adj4(n, nr, nc)
                    ):
                        continue              # would merge two clues
                dist[(nr, nc)] = d + 1
                queue.append((nr, nc))

        if closed and (need is None or base != need):
            return True                       # sealed off at the wrong size
        if need is not None and len(dist) < need:
            return True                       # can never grow big enough
        if not joinable:
            return True                       # can never join a clue
    return False


# ---------------------------------------------------------------------------
# Deduction-only solver
# ---------------------------------------------------------------------------

def deduce(n: int, clues: Clues) -> tuple[Optional[list[list[int]]], int]:
    """Solve using forced moves only.

    Returns (solved_grid or None, passes).  *passes* is how many sweeps over
    the board were needed, a rough measure of difficulty.
    """
    grid = [[EMPTY] * n for _ in range(n)]
    for (r, c), (_, col) in clues.items():
        grid[r][c] = col
    if contradiction(grid, n, clues):
        return None, 0

    passes = 0
    while True:
        passes += 1
        progress = False
        for r in range(n):
            for c in range(n):
                if grid[r][c] != EMPTY:
                    continue
                for col in (GREEN, BLUE):
                    grid[r][c] = col
                    bad = contradiction(grid, n, clues)
                    grid[r][c] = EMPTY
                    if bad:
                        grid[r][c] = _OTHER[col]
                        if contradiction(grid, n, clues):
                            return None, passes   # inconsistent puzzle
                        progress = True
                        break
        if not progress:
            break
    if any(EMPTY in row for row in grid):
        return None, passes
    return grid, passes


# ---------------------------------------------------------------------------
# Random boards
# ---------------------------------------------------------------------------

def random_coloring(n: int, rng: random.Random, max_sz: int) -> list[list[int]]:
    """Paint every cell by growing random fields of 1..max_sz cells.

    A field never grows into a cell that touches a *different* field of its
    own colour, so fields keep the size they were grown to instead of
    merging into a few huge ones.  Cells that end up boxed in by both
    colours join a neighbouring field.
    """
    grid = [[EMPTY] * n for _ in range(n)]
    remaining = {(r, c) for r in range(n) for c in range(n)}

    def touches_other(r: int, c: int, color: int, mine: set) -> bool:
        return any(grid[nr][nc] == color and (nr, nc) not in mine
                   for nr, nc in _adj4(n, r, c))

    while remaining:
        border = [x for x in sorted(remaining)
                  if any(grid[nr][nc] for nr, nc in _adj4(n, *x))]
        sr, sc = rng.choice(border or sorted(remaining))
        options = [col for col in (GREEN, BLUE)
                   if not touches_other(sr, sc, col, set())]
        if not options:
            # Boxed in by both colours: join an adjacent field.
            nr, nc = rng.choice([x for x in _adj4(n, sr, sc) if grid[x[0]][x[1]]])
            grid[sr][sc] = grid[nr][nc]
            remaining.discard((sr, sc))
            continue
        color = rng.choice(options)
        target = rng.randint(min(2, len(remaining)), max_sz)
        mine: set = set()
        frontier = [(sr, sc)]
        while frontier and len(mine) < target:
            i = rng.randrange(len(frontier))
            frontier[i], frontier[-1] = frontier[-1], frontier[i]
            r, c = frontier.pop()
            if (r, c) not in remaining or touches_other(r, c, color, mine):
                continue
            remaining.discard((r, c))
            grid[r][c] = color
            mine.add((r, c))
            frontier.extend(x for x in _adj4(n, r, c) if x in remaining)
    _absorb_singletons(grid, n)
    return grid


def _absorb_singletons(grid: list[list[int]], n: int) -> None:
    """Fold 1-cell fields into their neighbour where that is clean.

    A 1-cell field is surrounded by the other colour.  If all of those
    neighbours belong to one field, flipping the cell's colour just adds it
    to that field; nothing else merges.
    """
    changed = True
    while changed:
        changed = False
        owner = {}
        for i, (_, cells) in enumerate(_components(grid, n)):
            for x in cells:
                owner[x] = i
        sizes: dict[int, int] = {}
        for i in owner.values():
            sizes[i] = sizes.get(i, 0) + 1
        for (r, c), i in owner.items():
            if sizes[i] != 1:
                continue
            around = {owner[x] for x in _adj4(n, r, c)}
            if len(around) == 1:
                grid[r][c] = _OTHER[grid[r][c]]
                changed = True
                break


def _fields(grid: list[list[int]], n: int) -> list[list[tuple[int, int]]]:
    return [cells for _, cells in _components(grid, n)]


def generate(n: int, rng: random.Random, *, max_blob: int, max_field: int,
             min_fields: int, max_singles: int = 99, placements: int = 12,
             attempts: int = 2000) -> Optional[tuple[Clues, int]]:
    """Return (clues, passes) for a puzzle that ``deduce`` solves, or None.

    *max_singles* caps how many 1-cell fields a board may have: a "1" clue
    gives itself away, so too many of them make a puzzle feel thin.
    """
    for _ in range(attempts):
        grid = random_coloring(n, rng, max_blob)
        fields = _fields(grid, n)
        if len(fields) < min_fields or max(map(len, fields)) > max_field:
            continue
        if sum(len(f) == 1 for f in fields) > max_singles:
            continue
        # The same colouring can be easy or impossible depending on where the
        # clue numbers sit, so try a few placements before giving up on it.
        for _ in range(placements):
            clues: Clues = {}
            for cells in fields:
                r, c = rng.choice(cells)
                clues[(r, c)] = (len(cells), grid[r][c])
            solved, passes = deduce(n, clues)
            if solved is not None:
                assert solved == grid
                return clues, passes
    return None
