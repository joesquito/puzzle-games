"""
Offline puzzle-catalog generator.

Difficulty definitions
──────────────────────
  easy   – ALL solution cells have values 1–3, ALL non-solution cells 6–9.
             Every row/col/region target is small; values in any region only
             add up one way (or very few ways), giving many immediate deductions.
  medium – ONE "gimme" row: solution values 1–3 there, non-solution 6–9;
             remaining rows use the standard distribution (5–9 / 1–6).
  hard   – Standard distribution throughout (solution 5–9, non-sol 1–6);
             all margin targets cluster around 20 (6×6) or 27 (8×8).

Run:  python generate_boards.py
"""
import random
from pathlib import Path

from puzzle.models import Cell, CellState, Region, Board
from puzzle.boards import (
    MASK_6, REGIONS_6, MASK_6B, REGIONS_6B,
    MASK_8, REGIONS_8, MASK_8B, REGIONS_8B,
)
from puzzle.solver import _count_solutions


# ---------------------------------------------------------------------------
# Board builder
# ---------------------------------------------------------------------------

def _make_board(size, values, mask, region_specs):
    cells = [
        [Cell(r, c, values[r][c], CellState.NEUTRAL, bool(mask[r][c]))
         for c in range(size)]
        for r in range(size)
    ]
    row_targets = [sum(values[r][c] for c in range(size) if mask[r][c])
                   for r in range(size)]
    col_targets = [sum(values[r][c] for r in range(size) if mask[r][c])
                   for c in range(size)]
    regions, cell_to_region = [], {}
    for rspec in region_specs:
        rc_list = [tuple(x) for x in rspec["cells"]]
        target  = sum(values[r][c] for r, c in rc_list if mask[r][c])
        reg     = Region(rspec["id"], rc_list, target)
        regions.append(reg)
        for rc in rc_list:
            cell_to_region[rc] = reg
    return Board(size, cells, regions, row_targets, col_targets, cell_to_region)


def _num_sol(mask):
    return sum(mask[0])


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------

def try_generate_easy(size, mask, region_specs, rng):
    """
    Easy: ALL solution cells 1–3, ALL non-solution cells 6–9.

    Every row/col/region target is very small (≤ 3×k where k = solution
    cells per line).  Non-solution cells are obviously too large to circle.
    Within each region the small solution values typically add up only one
    way, giving the player many immediate forced moves.
    """
    for _ in range(400):
        values = [[0] * size for _ in range(size)]
        for r in range(size):
            for c in range(size):
                if mask[r][c]:
                    values[r][c] = rng.randint(1, 3)
                else:
                    values[r][c] = rng.randint(6, 9)

        board = _make_board(size, values, mask, region_specs)
        if _count_solutions(board, limit=2) == 1:
            return values, "easy"
    return None


def try_generate_medium(size, mask, region_specs, rng):
    """
    Medium: ONE 'gimme' row with solution cells 1–3 and non-solution 6–9;
    all other rows use the standard distribution (solution 5–9, non-sol 1–6).

    The gimme row's margin target is small enough that values > 5 in that
    row can be immediately crossed off, giving the player a head start.
    """
    k           = _num_sol(mask)
    target_cap  = 5 + (k - 1)   # 7 for 6×6, 8 for 8×8

    for _ in range(400):
        gimme_r  = rng.randrange(size)
        sol_cols = [c for c in range(size) if     mask[gimme_r][c]]
        dis_cols = [c for c in range(size) if not mask[gimme_r][c]]

        if len(dis_cols) < 2:
            continue

        sol_vals = [rng.randint(1, 3) for _ in sol_cols]
        target   = sum(sol_vals)
        if target > target_cap:
            continue

        max_single = target - (k - 1)
        low_clear  = max_single + 1
        if low_clear > 9:
            continue
        dis_range = list(range(low_clear, 10))
        if not dis_range:
            continue

        values = [[0] * size for _ in range(size)]
        for c, v in zip(sol_cols, sol_vals):
            values[gimme_r][c] = v
        for c, v in zip(dis_cols, [rng.choice(dis_range) for _ in dis_cols]):
            values[gimme_r][c] = v

        for r in range(size):
            if r == gimme_r:
                continue
            sol = [c for c in range(size) if     mask[r][c]]
            dis = [c for c in range(size) if not mask[r][c]]
            for c, v in zip(sol, rng.sample(range(5, 10), len(sol))):
                values[r][c] = v
            for c, v in zip(dis, rng.sample(range(1, 7), len(dis))):
                values[r][c] = v

        board = _make_board(size, values, mask, region_specs)
        if _count_solutions(board, limit=2) == 1:
            return values, "medium"
    return None


def try_generate_hard(size, mask, region_specs, rng):
    """
    Hard: standard distribution (solution cells 5–9, non-solution 1–6).
    All margins cluster around 20 (6×6) or 27 (8×8); no obvious gimme row.
    """
    values = [[0] * size for _ in range(size)]
    for r in range(size):
        sol = [c for c in range(size) if     mask[r][c]]
        dis = [c for c in range(size) if not mask[r][c]]
        for c, v in zip(sol, rng.sample(range(5, 10), len(sol))):
            values[r][c] = v
        for c, v in zip(dis, rng.sample(range(1, 7), len(dis))):
            values[r][c] = v
    board = _make_board(size, values, mask, region_specs)
    if _count_solutions(board, limit=2) == 1:
        return values, "hard"
    return None


# ---------------------------------------------------------------------------
# Bulk generation for one size
# ---------------------------------------------------------------------------

TARGETS = {"easy": 15, "medium": 15, "hard": 15}


def generate_for_size(size, layouts, seed=0, max_attempts=60000):
    buckets     = {d: [] for d in TARGETS}
    rng         = random.Random(seed)
    layout_keys = list(layouts.keys())
    generators  = {
        "easy":   try_generate_easy,
        "medium": try_generate_medium,
        "hard":   try_generate_hard,
    }

    for attempt in range(max_attempts):
        if all(len(buckets[d]) >= TARGETS[d] for d in TARGETS):
            break

        key             = layout_keys[attempt % len(layout_keys)]
        mask, reg_specs = layouts[key]

        # Pick which difficulty to try next (round-robin over unfilled buckets)
        remaining = [d for d in ("easy", "medium", "hard")
                     if len(buckets[d]) < TARGETS[d]]
        if not remaining:
            break
        diff = remaining[attempt % len(remaining)]

        result = generators[diff](size, mask, reg_specs, rng)
        if result:
            values, _ = result
            buckets[diff].append({"layout": key, "values": values, "difficulty": diff})
            n = len(buckets[diff])
            print(f"  {size}×{size}  {diff:6s} #{n:2d}")

    # Interleave: easy → medium → hard → easy → …
    combined = []
    iters = [iter(buckets[d]) for d in ("easy", "medium", "hard")]
    while True:
        added = False
        for it in iters:
            try:
                combined.append(next(it))
                added = True
            except StopIteration:
                pass
        if not added:
            break

    totals = {d: len(buckets[d]) for d in TARGETS}
    print(f"  → {size}×{size}: {totals}")
    return combined


# ---------------------------------------------------------------------------
# Catalog writer
# ---------------------------------------------------------------------------

def write_catalog(catalog: dict, path: Path) -> None:
    lines = [
        "# Auto-generated by generate_boards.py -- do not edit by hand.",
        "# Re-run:  python generate_boards.py",
        "",
        "CATALOG: dict = {",
    ]
    for size, entries in sorted(catalog.items()):
        lines.append(f"    {size}: [")
        for e in entries:
            rows_repr = "[" + ", ".join(str(row) for row in e["values"]) + "]"
            lines.append(
                f'        {{"layout": {e["layout"]!r}, '
                f'"values": {rows_repr}, '
                f'"difficulty": {e["difficulty"]!r}}},'
            )
        lines.append("    ],")
    lines.append("}")
    path.write_text("\n".join(lines) + "\n")
    print(f"\nWrote {path}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    LAYOUTS_6 = {"A": (MASK_6, REGIONS_6), "B": (MASK_6B, REGIONS_6B)}
    LAYOUTS_8 = {"A": (MASK_8, REGIONS_8), "B": (MASK_8B, REGIONS_8B)}

    catalog: dict = {}

    print("=== 6×6 ===")
    catalog[6] = generate_for_size(6, LAYOUTS_6, seed=42)

    print("\n=== 8×8 ===")
    catalog[8] = generate_for_size(8, LAYOUTS_8, seed=123)

    out = Path(__file__).parent / "puzzle" / "puzzle_catalog.py"
    write_catalog(catalog, out)
    print("Done.")
