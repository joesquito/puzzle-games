"""
Puzzle generation for Field Game (no pygame dependency).

Uniqueness by construction
--------------------------
A puzzle is only accepted if ``solve()`` can finish it using forced moves
alone, so no step ever involves a choice: the solution is unique and the
puzzle never needs a guess.  Puzzles the solver cannot finish are thrown away.

Two kinds of forced move
------------------------
* basic (``deduce``): painting a cell one colour breaks a rule straight
  away, so it must be the other colour.
* look-ahead (``solve``): painting a cell one colour, and then following
  the basic moves that this causes nearby, ends in a broken rule.

Puzzles that basic moves alone can finish feel mechanical, so the generator
keeps only puzzles that need a number of look-ahead steps.  It also places
the clue numbers deliberately (moving them around inside their fields)
rather than at random, which is what makes sparse boards with large fields
possible.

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


# ---------------------------------------------------------------------------
# Look-ahead solver
# ---------------------------------------------------------------------------

def _near(n: int, r: int, c: int, rad: int) -> set:
    return {(a, b) for a in range(max(0, r - rad), min(n, r + rad + 1))
            for b in range(max(0, c - rad), min(n, c + rad + 1))
            if abs(a - r) + abs(b - c) <= rad}


def _forced(grid, n, clues, r, c):
    """The colour (r, c) is forced to by a basic move, None if neither is,
    False if both colours break a rule."""
    bad = []
    for col in (GREEN, BLUE):
        grid[r][c] = col
        bad.append(contradiction(grid, n, clues))
        grid[r][c] = EMPTY
    if bad[0] and bad[1]:
        return False
    if bad[0]:
        return BLUE
    if bad[1]:
        return GREEN
    return None


def propagate(grid, n: int, clues: Clues, around=None, rad: int = 2) -> bool:
    """Make basic moves until none is left.  Returns False on a dead end.

    With *around* (a set of cells), only cells there and near later moves
    are examined: cheaper, and still sound, since every move is forced.
    """
    every = {(r, c) for r in range(n) for c in range(n)}
    todo = set(around) if around is not None else every
    while todo:
        nxt = set()
        for r, c in sorted(todo):
            if grid[r][c] != EMPTY:
                continue
            f = _forced(grid, n, clues, r, c)
            if f is False:
                return False
            if f:
                grid[r][c] = f
                nxt |= _near(n, r, c, rad) if around is not None else every
        todo = {x for x in nxt if grid[x[0]][x[1]] == EMPTY}
    return True


def solve(n: int, clues: Clues, rad: int = 2):
    """Solve with basic and look-ahead moves.

    Returns (grid, stats).  *grid* is None for an inconsistent puzzle and
    may still hold EMPTY cells if the solver got stuck.  *stats* has
    ``lookahead`` (look-ahead steps used) and ``basic_left`` (cells still
    open after the first round of basic moves).
    """
    grid = [[EMPTY] * n for _ in range(n)]
    for (r, c), (_, col) in clues.items():
        grid[r][c] = col
    if contradiction(grid, n, clues) or not propagate(grid, n, clues):
        return None, None
    stats = {"lookahead": 0, "basic_left": sum(row.count(EMPTY) for row in grid)}
    last = None
    while any(EMPTY in row for row in grid):
        cand = [(r, c) for r in range(n) for c in range(n) if grid[r][c] == EMPTY
                and any(grid[a][b] != EMPTY for a, b in _adj4(n, r, c))]
        if last:     # the next step is usually near the last one
            cand.sort(key=lambda x: abs(x[0] - last[0]) + abs(x[1] - last[1]))
        hit = None
        for r, c in cand:
            for col in (GREEN, BLUE):
                trial = [row[:] for row in grid]
                trial[r][c] = col
                if not propagate(trial, n, clues, _near(n, r, c, rad), rad):
                    hit = (r, c, _OTHER[col])
                    break
            if hit:
                break
        if not hit:
            return grid, stats
        r, c, col = hit
        grid[r][c] = col
        stats["lookahead"] += 1
        last = (r, c)
        if not propagate(grid, n, clues, _near(n, r, c, rad + 1), rad) \
                or not propagate(grid, n, clues):
            return None, None
    return grid, stats


def _open_cells(grid) -> int:
    return sum(row.count(EMPTY) for row in grid)


def place_clues(n: int, grid, fields, rng: random.Random, tries: int):
    """Choose where each field's number sits, by hill climbing.

    Start from random positions and keep moving one number at a time,
    keeping a move when the solver gets at least as far.  Once the solver
    is close, only numbers of fields that hold unsolved cells are moved.
    Returns (open_cells, clues, stats) for the best placement found.
    """
    pos = [rng.choice(f) for f in fields]

    def attempt():
        clues = {p: (len(f), grid[p[0]][p[1]]) for p, f in zip(pos, fields)}
        sol, stats = solve(n, clues)
        return (10 ** 6 if sol is None else _open_cells(sol)), clues, stats, sol

    best, clues, stats, sol = attempt()
    for _ in range(tries):
        if best == 0:
            break
        stuck = [i for i, f in enumerate(fields)
                 if sol is not None and any(sol[r][c] == EMPTY for r, c in f)]
        i = rng.choice(stuck) if stuck and best <= 15 and rng.random() < 0.8 \
            else rng.randrange(len(fields))
        old = pos[i]
        pos[i] = rng.choice(fields[i])
        score, c2, s2, sol2 = attempt()
        if score <= best:
            best, clues, stats, sol = score, c2, s2, sol2
        else:
            pos[i] = old
    return best, clues, stats


def generate(n: int, rng: random.Random, *, max_blob: int, max_field: int,
             min_fields: int, max_singles: int = 1, min_lookahead: int = 2,
             tries: int = 60) -> Optional[tuple[Clues, dict]]:
    """Return (clues, stats) for one puzzle, or None if this board failed.

    The puzzle is solvable by forced moves (so it has one solution) and
    needs at least *min_lookahead* look-ahead steps.
    """
    grid = random_coloring(n, rng, max_blob)
    fields = _fields(grid, n)
    if (len(fields) < min_fields or max(map(len, fields)) > max_field
            or sum(len(f) == 1 for f in fields) > max_singles):
        return None
    left, clues, stats = place_clues(n, grid, fields, rng, tries)
    if left != 0 or stats["lookahead"] < min_lookahead:
        return None
    sol, _ = solve(n, clues)
    assert sol == grid
    return clues, stats
