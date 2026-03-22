"""
Constraint-propagation + backtracking solver for the grid puzzle.

Primary use: validate that a board has a unique logical solution.
Not needed at runtime by the player.

Logic used:
  - For each group (row/col/region), find ALL subsets of neutral cells that
    sum to the remaining needed value.
  - Any cell present in ALL valid subsets → must be circled.
  - Any cell present in NO valid subsets → must be eliminated.
  - Iterate until no progress, then backtrack if needed to confirm uniqueness.
"""
from __future__ import annotations
import copy
from itertools import combinations
from .models import Board, Cell, CellState, GameState, Region


# ---------------------------------------------------------------------------
# Subset-based deduction engine
# ---------------------------------------------------------------------------

def _find_valid_subsets(neutrals: list[Cell], needed: int) -> list[frozenset]:
    """
    Return all subsets of `neutrals` whose values sum to `needed`.
    Each subset is a frozenset of cell (row,col) pairs.
    """
    result = []
    n = len(neutrals)
    for size in range(0, n + 1):
        for combo in combinations(neutrals, size):
            if sum(c.value for c in combo) == needed:
                result.append(frozenset((c.row, c.col) for c in combo))
    return result


def _apply_group(cells: list[Cell], target: int) -> int:
    """
    Apply logical deductions to a group. Returns number of state changes.
    """
    circled_sum = sum(c.value for c in cells if c.state == CellState.CIRCLED)
    needed = target - circled_sum
    neutrals = [c for c in cells if c.state == CellState.NEUTRAL]

    if needed < 0:
        return -1  # inconsistency

    if not neutrals:
        return 0  # nothing left to determine

    # Quick overflow check: eliminate neutrals whose value > needed
    changed = 0
    for c in neutrals:
        if c.value > needed:
            c.state = CellState.ELIMINATED
            changed += 1

    # Recompute after eliminations
    circled_sum = sum(c.value for c in cells if c.state == CellState.CIRCLED)
    needed = target - circled_sum
    neutrals = [c for c in cells if c.state == CellState.NEUTRAL]

    if not neutrals:
        return changed

    # Find all valid subsets of neutrals summing to needed
    valid = _find_valid_subsets(neutrals, needed)

    if not valid:
        return -1  # no valid completion → inconsistency

    # Intersection: cells in every valid subset must be circled
    intersection = valid[0]
    for s in valid[1:]:
        intersection = intersection & s
    for c in neutrals:
        if (c.row, c.col) in intersection:
            c.state = CellState.CIRCLED
            changed += 1

    # Re-fetch after potential changes
    circled_sum = sum(c.value for c in cells if c.state == CellState.CIRCLED)
    needed = target - circled_sum
    neutrals = [c for c in cells if c.state == CellState.NEUTRAL]

    if not neutrals:
        return changed

    # Union complement: cells not in ANY valid subset must be eliminated
    valid = _find_valid_subsets(neutrals, needed)
    if not valid:
        # Current circled sum already satisfies or nothing works
        if needed == 0:
            for c in neutrals:
                c.state = CellState.ELIMINATED
                changed += 1
        return changed

    union: set = set()
    for s in valid:
        union |= s
    for c in neutrals:
        if (c.row, c.col) not in union:
            c.state = CellState.ELIMINATED
            changed += 1

    return changed


def _propagate(board: Board) -> int:
    """
    Run one full pass of constraint propagation across all groups.
    Returns total changes, or -1 if an inconsistency is detected.
    """
    total = 0
    for r in range(board.size):
        delta = _apply_group(board.cells_in_row(r), board.row_targets[r])
        if delta == -1:
            return -1
        total += delta

    for c in range(board.size):
        delta = _apply_group(board.cells_in_col(c), board.col_targets[c])
        if delta == -1:
            return -1
        total += delta

    for region in board.regions:
        cells = [board.get_cell(r, c) for r, c in region.cells]
        delta = _apply_group(cells, region.target)
        if delta == -1:
            return -1
        total += delta

    return total


def _propagate_to_fixed_point(board: Board) -> bool:
    """Run propagation until no progress. Returns False if inconsistency found."""
    for _ in range(board.size * board.size * 5):
        delta = _propagate(board)
        if delta == -1:
            return False
        if delta == 0:
            break
    return True


# ---------------------------------------------------------------------------
# Backtracking uniqueness checker
# ---------------------------------------------------------------------------

def _count_solutions(board: Board, limit: int = 2) -> int:
    """
    Count solutions up to `limit` using backtracking with constraint propagation.
    Returns 0, 1, or 2 (meaning "2 or more").
    """
    board_copy = copy.deepcopy(board)
    if not _propagate_to_fixed_point(board_copy):
        return 0

    # Check if fully determined
    neutrals = [
        (r, c)
        for r in range(board_copy.size)
        for c in range(board_copy.size)
        if board_copy.cells[r][c].state == CellState.NEUTRAL
    ]

    if not neutrals:
        gs = GameState(board=board_copy)
        return 1 if gs.is_solved() else 0

    # Pick the neutral cell in the most constrained group
    r, c = neutrals[0]

    count = 0
    for state in (CellState.CIRCLED, CellState.ELIMINATED):
        branch = copy.deepcopy(board_copy)
        branch.cells[r][c].state = state
        count += _count_solutions(branch, limit)
        if count >= limit:
            return count

    return count


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def validate_board(board: Board) -> dict:
    """
    Validate a board: check it has exactly one solution.
    Returns dict with 'valid', 'num_solutions', 'solution_matches'.
    """
    num = _count_solutions(board, limit=2)

    # If unique, verify it matches the is_solution flags
    solution_matches = False
    if num == 1:
        solved_board = copy.deepcopy(board)
        _propagate_to_fixed_point(solved_board)
        _count_solutions(solved_board, limit=1)  # fills in the solution
        # Re-solve to get the actual solution
        b2 = copy.deepcopy(board)
        _solve_unique(b2)
        solution_matches = all(
            b2.cells[r][c].state == (
                CellState.CIRCLED if board.cells[r][c].is_solution
                else CellState.ELIMINATED
            )
            for r in range(board.size)
            for c in range(board.size)
        )

    return {
        "valid": num == 1 and solution_matches,
        "num_solutions": num,
        "solution_matches": solution_matches,
    }


def _solve_unique(board: Board) -> bool:
    """Solve in-place assuming unique solution. Returns True on success."""
    if not _propagate_to_fixed_point(board):
        return False

    neutrals = [
        (r, c)
        for r in range(board.size)
        for c in range(board.size)
        if board.cells[r][c].state == CellState.NEUTRAL
    ]
    if not neutrals:
        gs = GameState(board=board)
        return gs.is_solved()

    r, c = neutrals[0]
    for state in (CellState.CIRCLED, CellState.ELIMINATED):
        branch = copy.deepcopy(board)
        branch.cells[r][c].state = state
        if _solve_unique(branch):
            # Copy solution back
            for rr in range(board.size):
                for cc in range(board.size):
                    board.cells[rr][cc].state = branch.cells[rr][cc].state
            return True
    return False
