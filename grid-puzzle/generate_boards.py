"""
Offline puzzle-catalog generator.

Every puzzle gets its own random answer pattern, its own random regions, and
values drawn from 1-9 the same way whether or not a cell is in the answer, so
a number on its own says nothing about whether to circle it.

Uniqueness by construction
--------------------------
A puzzle is kept only if it can be solved by forced moves alone (no guessing).
If every step was forced, there was never a choice, so the answer is unique.

Difficulty
----------
Graded by the kind of reasoning needed, not by the numbers used:
  easy   - only simple steps: cross off a number bigger than what its row,
           column or region still needs; fill a group when exactly one
           combination of its open numbers adds up.
  medium - also needs at least one step that compares several possible
           combinations ("every way of making 14 here uses this 5").
  hard   - the medium puzzles that needed the most such comparisons.

Run:  python generate_boards.py
"""
import random
from itertools import combinations
from pathlib import Path

from puzzle.boards import build_board
from puzzle.models import CellState

CATALOG_VERSION = 2       # bump when the catalog changes; saves are keyed on it
PER_DIFFICULTY = 15
DENSITY = 0.45            # share of cells that are circled in the answer


# ---------------------------------------------------------------------------
# Random boards
# ---------------------------------------------------------------------------

def random_regions(n: int, rng: random.Random) -> list[dict]:
    """Split the grid into n connected regions of roughly n cells each."""
    cells = [(r, c) for r in range(n) for c in range(n)]
    owner = {s: i for i, s in enumerate(rng.sample(cells, n))}
    sizes = [1] * n
    while len(owner) < n * n:
        frontier = [
            (nb, owner[x]) for x in owner
            for nb in ((x[0] - 1, x[1]), (x[0] + 1, x[1]),
                       (x[0], x[1] - 1), (x[0], x[1] + 1))
            if 0 <= nb[0] < n and 0 <= nb[1] < n and nb not in owner
        ]
        smallest = min(sizes[i] for _, i in frontier)
        cell, i = rng.choice([f for f in frontier if sizes[f[1]] <= smallest + 1])
        owner[cell] = i
        sizes[i] += 1
    return [{"id": i, "cells": sorted(x for x in cells if owner[x] == i)}
            for i in range(n)]


def random_board(n: int, rng: random.Random) -> dict:
    mask = [[int(rng.random() < DENSITY) for _ in range(n)] for _ in range(n)]
    values = [[rng.randint(1, 9) for _ in range(n)] for _ in range(n)]
    return {"size": n, "values": values, "solution_mask": mask,
            "regions": random_regions(n, rng)}


# ---------------------------------------------------------------------------
# Graded solver
# ---------------------------------------------------------------------------

def _groups(board):
    n = board.size
    for r in range(n):
        yield board.cells_in_row(r), board.row_targets[r]
    for c in range(n):
        yield board.cells_in_col(c), board.col_targets[c]
    for region in board.regions:
        yield [board.get_cell(r, c) for r, c in region.cells], region.target


def _status(cells, target):
    neutrals = [c for c in cells if c.state == CellState.NEUTRAL]
    needed = target - sum(c.value for c in cells if c.state == CellState.CIRCLED)
    return neutrals, needed


def _subsets(neutrals, needed):
    """Every set of open cells (as (row, col)) whose values add up to needed."""
    return [{(c.row, c.col) for c in combo} for k in range(len(neutrals) + 1)
            for combo in combinations(neutrals, k)
            if sum(c.value for c in combo) == needed]


def _simple_step(board):
    """Apply every simple deduction once.  Returns changes, or -1 if stuck wrong."""
    changed = 0
    for cells, target in _groups(board):
        neutrals, needed = _status(cells, target)
        if needed < 0:
            return -1
        if not neutrals:
            if needed != 0:
                return -1
            continue
        for c in neutrals:
            if c.value > needed:
                c.state = CellState.ELIMINATED
                changed += 1
        neutrals, needed = _status(cells, target)
        if not neutrals:
            continue
        subs = _subsets(neutrals, needed)
        if not subs:
            return -1
        if len(subs) == 1:
            for c in neutrals:
                c.state = (CellState.CIRCLED if (c.row, c.col) in subs[0]
                           else CellState.ELIMINATED)
                changed += 1
    return changed


def _hard_step(board):
    """One sweep of combination-comparing deductions.

    Returns (changes, combinations weighed in groups that made progress)."""
    changed = weighed = 0
    for cells, target in _groups(board):
        neutrals, needed = _status(cells, target)
        if len(neutrals) < 2 or needed < 0:
            continue
        subs = _subsets(neutrals, needed)
        if len(subs) < 2:
            continue
        always = set.intersection(*subs)
        anywhere = set.union(*subs)
        never = {(c.row, c.col) for c in neutrals} - anywhere
        for c in neutrals:
            if (c.row, c.col) in always:
                c.state = CellState.CIRCLED
            elif (c.row, c.col) in never:
                c.state = CellState.ELIMINATED
        if always or never:
            changed += len(always) + len(never)
            weighed += len(subs)
    return changed, weighed


def grade(spec: dict):
    """Solve by forced moves only.  Returns (hard_steps, weighed) or None."""
    board = build_board(spec)
    hard_steps = weighed = 0
    while True:
        while (d := _simple_step(board)) > 0:
            pass
        if d < 0:
            return None
        if all(c.state != CellState.NEUTRAL for row in board.cells for c in row):
            break
        changed, w = _hard_step(board)
        if changed == 0:
            return None                       # would need a guess
        hard_steps += 1
        weighed += w
    for row in board.cells:
        for c in row:
            assert (c.state == CellState.CIRCLED) == c.is_solution
    return hard_steps, weighed


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------

def generate_for_size(n: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    easy, harder = [], []
    while len(easy) < PER_DIFFICULTY or len(harder) < 2 * PER_DIFFICULTY:
        spec = random_board(n, rng)
        result = grade(spec)
        if result is None:
            continue
        hard_steps, weighed = result
        if hard_steps == 0:
            if len(easy) < PER_DIFFICULTY:
                easy.append(spec)
        elif len(harder) < 2 * PER_DIFFICULTY:
            harder.append((weighed, hard_steps, spec))
    harder.sort(key=lambda h: (h[0], h[1]))
    buckets = {
        "easy":   easy,
        "medium": [h[2] for h in harder[:PER_DIFFICULTY]],
        "hard":   [h[2] for h in harder[PER_DIFFICULTY:]],
    }
    print(f"  {n}x{n}: easy {len(easy)}, medium/hard split at "
          f"{harder[PER_DIFFICULTY][0]} combinations weighed")

    # Interleave easy -> medium -> hard -> easy ...
    entries = []
    for trio in zip(buckets["easy"], buckets["medium"], buckets["hard"]):
        for diff, spec in zip(("easy", "medium", "hard"), trio):
            entries.append({
                "values": spec["values"],
                "mask": spec["solution_mask"],
                "regions": [r["cells"] for r in spec["regions"]],
                "difficulty": diff,
            })
    return entries


def write_catalog(catalog: dict, path: Path) -> None:
    lines = [
        "# Auto-generated by generate_boards.py -- do not edit by hand.",
        "# Re-run:  python generate_boards.py",
        "",
        f"CATALOG_VERSION = {CATALOG_VERSION}",
        "",
        "CATALOG: dict = {",
    ]
    for size, entries in sorted(catalog.items()):
        lines.append(f"    {size}: [")
        for e in entries:
            regions = [[list(rc) for rc in cells] for cells in e["regions"]]
            lines.append(
                f'        {{"difficulty": {e["difficulty"]!r}, '
                f'"values": {e["values"]}, "mask": {e["mask"]}, '
                f'"regions": {regions}}},'
            )
        lines.append("    ],")
    lines.append("}")
    path.write_text("\n".join(lines) + "\n")
    print(f"Wrote {path}")


if __name__ == "__main__":
    catalog = {6: generate_for_size(6, seed=42), 8: generate_for_size(8, seed=123)}
    write_catalog(catalog, Path(__file__).parent / "puzzle" / "puzzle_catalog.py")
