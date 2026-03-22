"""
One-time script to generate and verify puzzle boards.
Run: python generate_boards.py
Outputs verified board specs ready to paste into puzzle/boards.py
"""
import random
import copy
from itertools import combinations
from puzzle.models import Cell, CellState, Region, Board, GameState
from puzzle.solver import validate_board, _count_solutions


def make_board_from_spec(size, values, mask, region_cells_list):
    """Helper to construct a Board directly from raw data."""
    cells = []
    for r in range(size):
        row = []
        for c in range(size):
            row.append(Cell(r, c, values[r][c],
                            CellState.NEUTRAL, bool(mask[r][c])))
        cells.append(row)

    row_targets = [
        sum(values[r][c] for c in range(size) if mask[r][c])
        for r in range(size)
    ]
    col_targets = [
        sum(values[r][c] for r in range(size) if mask[r][c])
        for c in range(size)
    ]

    regions = []
    cell_to_region = {}
    for i, rc_list in enumerate(region_cells_list):
        rc_list = [tuple(x) for x in rc_list]
        target = sum(values[r][c] for r, c in rc_list if mask[r][c])
        reg = Region(i, rc_list, target)
        regions.append(reg)
        for rc in rc_list:
            cell_to_region[rc] = reg

    return Board(size, cells, regions, row_targets, col_targets, cell_to_region)


def generate_board(size, solution_mask, region_cells_list,
                   max_attempts=500, seed=None):
    """
    Try random value assignments until we find a board with a unique solution.
    solution_mask: size×size binary list (1=solution)
    region_cells_list: list of cell lists defining regions
    Returns (values, num_solutions) or None if failed.
    """
    rng = random.Random(seed)

    # Count solutions per row/col
    sol_per_row = [sum(solution_mask[r]) for r in range(size)]
    sol_per_col = [sum(solution_mask[r][c] for r in range(size))
                   for c in range(size)]

    for attempt in range(max_attempts):
        values = [[0] * size for _ in range(size)]

        # Assign solution values: aim for unique row/col targets
        # Use values 4-9 for solutions, 1-5 for distractors
        # Try to make each row have a unique sum via random selection
        valid = True
        for r in range(size):
            sol_cols = [c for c in range(size) if solution_mask[r][c]]
            dis_cols = [c for c in range(size) if not solution_mask[r][c]]
            sol_vals = rng.sample(range(5, 10), len(sol_cols))
            dis_vals = rng.sample(range(1, 7), len(dis_cols))
            for c, v in zip(sol_cols, sol_vals):
                values[r][c] = v
            for c, v in zip(dis_cols, dis_vals):
                values[r][c] = v

        board = make_board_from_spec(size, values, solution_mask, region_cells_list)
        n = _count_solutions(board, limit=2)
        if n == 1:
            print(f"  Found unique board at attempt {attempt+1}")
            return values, n

    return None, 0


def print_board_spec(size, values, mask, region_cells_list, var_name):
    """Print a Python dict suitable for pasting into boards.py"""
    print(f'{var_name} = {{')
    print(f'    "size": {size},')
    print(f'    "values": [')
    for row in values:
        print(f'        {row},')
    print(f'    ],')
    print(f'    "solution_mask": [')
    for row in mask:
        print(f'        {row},')
    print(f'    ],')
    print(f'    "regions": [')
    for i, cells in enumerate(region_cells_list):
        print(f'        {{"id": {i}, "cells": {cells}}},')
    print(f'    ],')
    print(f'}}')
    print()


# ---------------------------------------------------------------------------
# 6×6 layout
# ---------------------------------------------------------------------------
MASK_6 = [
    [1, 1, 0, 0, 1, 0],
    [0, 0, 1, 1, 0, 1],
    [1, 0, 0, 1, 1, 0],
    [0, 1, 1, 0, 0, 1],
    [0, 1, 0, 1, 1, 0],
    [1, 0, 1, 0, 0, 1],
]

REGIONS_6 = [
    [(0, 0), (0, 1), (0, 2), (1, 0)],
    [(0, 3), (0, 4), (0, 5), (1, 5), (2, 5)],
    [(1, 1), (1, 2), (1, 3), (1, 4), (2, 4)],
    [(2, 0), (2, 1), (2, 2), (2, 3), (3, 3)],
    [(3, 0), (3, 1), (3, 2), (4, 0), (4, 1)],
    [(3, 4), (3, 5), (4, 2), (4, 3), (4, 4)],
    [(4, 5), (5, 0), (5, 1), (5, 2), (5, 3), (5, 4), (5, 5)],
]

# ---------------------------------------------------------------------------
# 8×8 layout
# ---------------------------------------------------------------------------
MASK_8 = [
    [1, 0, 1, 0, 1, 0, 0, 1],
    [0, 1, 0, 1, 0, 1, 1, 0],
    [1, 1, 0, 0, 1, 0, 0, 1],
    [0, 0, 1, 1, 0, 1, 1, 0],
    [1, 0, 0, 1, 1, 0, 1, 0],
    [0, 1, 1, 0, 0, 1, 0, 1],
    [1, 0, 1, 0, 0, 1, 1, 0],
    [0, 1, 0, 1, 1, 0, 0, 1],
]

REGIONS_8 = [
    [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2), (2, 0)],
    [(0, 3), (0, 4), (0, 5), (0, 6), (0, 7), (1, 7), (2, 7)],
    [(1, 3), (1, 4), (1, 5), (1, 6), (2, 6), (3, 6), (3, 7)],
    [(2, 1), (2, 2), (2, 3), (2, 4), (2, 5), (3, 5), (4, 5)],
    [(3, 0), (3, 1), (3, 2), (3, 3), (3, 4), (4, 4), (5, 4)],
    [(4, 0), (4, 1), (4, 2), (4, 3), (5, 3), (6, 3), (7, 3)],
    [(4, 6), (4, 7), (5, 7), (6, 7), (7, 7), (7, 6), (7, 5)],
    [(5, 0), (5, 1), (5, 2), (5, 5), (5, 6), (6, 5), (6, 6)],
    [(6, 0), (6, 1), (6, 2), (6, 4), (7, 0), (7, 1), (7, 2), (7, 4)],
]


if __name__ == "__main__":
    random.seed(42)

    print("=== Generating 6×6 board ===")
    vals6, n6 = generate_board(6, MASK_6, REGIONS_6, max_attempts=2000, seed=42)
    if vals6:
        print_board_spec(6, vals6, MASK_6, REGIONS_6, "BOARD_6X6_SPEC")
    else:
        print("FAILED to find unique 6×6 board")

    print("=== Generating 8×8 board ===")
    vals8, n8 = generate_board(8, MASK_8, REGIONS_8, max_attempts=2000, seed=42)
    if vals8:
        print_board_spec(8, vals8, MASK_8, REGIONS_8, "BOARD_8X8_SPEC")
    else:
        print("FAILED to find unique 8×8 board")
