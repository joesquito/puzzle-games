"""
Offline puzzle-catalog generator.

Difficulty definitions
──────────────────────
  easy   – has at least one "gimme" row: the row-margin target is small enough
             that every non-solution cell in that row can be immediately crossed
             off by the player (target ≤ 5 + num_solution_cells_per_row − 1,
             so the maximum possible single circled value ≤ 5, while all
             non-circled cells carry values ≥ 6).
  medium – standard difficulty: values randomly distributed, no obvious gimme.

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


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------

def _num_sol(mask):
    """Number of solution cells per row (same for every row in our layouts)."""
    return sum(mask[0])


def try_generate_easy(size, mask, region_specs, rng):
    """
    Generate an 'easy' puzzle.

    One row is designated the "gimme row":
      • Solution cells  → values 1–3  (sum = target, all very small)
      • Non-sol cells   → values > max_possible_single_solution_value
                           (so the player can cross them off immediately)

    With k solution cells per row and target T:
        max single circled value = T − (k − 1)
    We cap the target at  5 + (k − 1)  so max_single ≤ 5, meaning all
    non-solution cells assigned values ≥ 6 are obviously eliminable.
    """
    k = _num_sol(mask)
    target_cap = 5 + (k - 1)   # 7 for 6×6 (k=3), 8 for 8×8 (k=4)

    for _ in range(400):
        gimme_r  = rng.randrange(size)
        sol_cols = [c for c in range(size) if     mask[gimme_r][c]]
        dis_cols = [c for c in range(size) if not mask[gimme_r][c]]

        if len(dis_cols) < 2:
            continue

        # Solution cells: small values (1–3), sum ≤ target_cap
        sol_vals = [rng.randint(1, 3) for _ in sol_cols]
        target   = sum(sol_vals)
        if target > target_cap:
            continue

        max_single = target - (k - 1)          # largest a single solution cell can be
        low_clear  = max_single + 1             # minimum value that's an obvious elimination

        if low_clear > 9:
            continue
        dis_range = list(range(low_clear, 10))  # values clearly too big to circle
        if not dis_range:
            continue

        dis_vals = [rng.choice(dis_range) for _ in dis_cols]

        # Build value grid
        values = [[0] * size for _ in range(size)]
        for c, v in zip(sol_cols, sol_vals):
            values[gimme_r][c] = v
        for c, v in zip(dis_cols, dis_vals):
            values[gimme_r][c] = v

        # Fill remaining rows with standard distribution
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
            return values, "easy"

    return None


def try_generate_medium(size, mask, region_specs, rng):
    """
    Generate a 'medium' puzzle.

    All solution cells draw values from 5–9, non-solution cells from 1–6,
    giving margin targets that cluster around 20 for 6×6 and 20 for 8×8.
    No single row or column has an obviously small target.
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
        return values, "medium"
    return None


# ---------------------------------------------------------------------------
# Bulk generation for one size
# ---------------------------------------------------------------------------

def generate_for_size(size, layouts, target_easy=15, target_medium=15,
                      seed=0, max_attempts=30000):
    easy, medium = [], []
    rng         = random.Random(seed)
    layout_keys = list(layouts.keys())

    for attempt in range(max_attempts):
        if len(easy) >= target_easy and len(medium) >= target_medium:
            break

        key             = layout_keys[attempt % len(layout_keys)]
        mask, reg_specs = layouts[key]

        # Alternate between trying easy and medium so we don't overgenerate one
        want_easy   = len(easy)   < target_easy
        want_medium = len(medium) < target_medium

        if want_easy and (not want_medium or attempt % 2 == 0):
            result = try_generate_easy(size, mask, reg_specs, rng)
            if result:
                values, diff = result
                easy.append({"layout": key, "values": values, "difficulty": "easy"})
                print(f"  {size}×{size}  easy   #{len(easy):2d}")
        elif want_medium:
            result = try_generate_medium(size, mask, reg_specs, rng)
            if result:
                values, diff = result
                medium.append({"layout": key, "values": values, "difficulty": "medium"})
                print(f"  {size}×{size}  medium #{len(medium):2d}")

    # Interleave so the puzzle list alternates easy → medium → easy → …
    combined = []
    for e, m in zip(easy, medium):
        combined.extend([e, m])
    combined.extend(easy[len(medium):])
    combined.extend(medium[len(easy):])

    print(f"  → {size}×{size}: {len(easy)} easy + {len(medium)} medium = {len(combined)} total")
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
    catalog[6] = generate_for_size(6, LAYOUTS_6,
                                   target_easy=15, target_medium=15,
                                   seed=42)

    print("\n=== 8×8 ===")
    catalog[8] = generate_for_size(8, LAYOUTS_8,
                                   target_easy=15, target_medium=15,
                                   seed=123)

    out = Path(__file__).parent / "puzzle" / "puzzle_catalog.py"
    write_catalog(catalog, out)
    print("Done.")
