from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional


class CellState(Enum):
    NEUTRAL = auto()
    ELIMINATED = auto()  # strikethrough
    CIRCLED = auto()     # included in sum


@dataclass
class Cell:
    row: int
    col: int
    value: int
    state: CellState = CellState.NEUTRAL
    is_solution: bool = False  # internal — never exposed to player


@dataclass
class Region:
    region_id: int
    cells: list[tuple[int, int]]  # (row, col) pairs
    target: int

    def label_cell(self) -> tuple[int, int]:
        """Top-most, left-most cell — where the region target label is drawn."""
        return min(self.cells)


@dataclass
class Board:
    size: int
    cells: list[list[Cell]]       # [row][col]
    regions: list[Region]
    row_targets: list[int]
    col_targets: list[int]
    _cell_to_region: dict = field(default_factory=dict, repr=False)

    def get_cell(self, row: int, col: int) -> Cell:
        return self.cells[row][col]

    def cells_in_row(self, row: int) -> list[Cell]:
        return self.cells[row]

    def cells_in_col(self, col: int) -> list[Cell]:
        return [self.cells[r][col] for r in range(self.size)]

    def region_for_cell(self, row: int, col: int) -> Optional[Region]:
        return self._cell_to_region.get((row, col))


@dataclass
class GameState:
    board: Board
    move_count: int = 0

    def cycle_cell(self, row: int, col: int) -> None:
        cell = self.board.get_cell(row, col)
        states = [CellState.NEUTRAL, CellState.ELIMINATED, CellState.CIRCLED]
        idx = states.index(cell.state)
        cell.state = states[(idx + 1) % 3]
        self.move_count += 1

    def running_sum_row(self, row: int) -> int:
        return sum(c.value for c in self.board.cells_in_row(row)
                   if c.state == CellState.CIRCLED)

    def running_sum_col(self, col: int) -> int:
        return sum(c.value for c in self.board.cells_in_col(col)
                   if c.state == CellState.CIRCLED)

    def running_sum_region(self, region: Region) -> int:
        return sum(self.board.get_cell(r, c).value
                   for r, c in region.cells
                   if self.board.get_cell(r, c).state == CellState.CIRCLED)

    def is_solved(self) -> bool:
        b = self.board
        for r in range(b.size):
            if self.running_sum_row(r) != b.row_targets[r]:
                return False
        for c in range(b.size):
            if self.running_sum_col(c) != b.col_targets[c]:
                return False
        for region in b.regions:
            if self.running_sum_region(region) != region.target:
                return False
        return True

    def reset(self) -> None:
        for row in self.board.cells:
            for cell in row:
                cell.state = CellState.NEUTRAL
        self.move_count = 0

    def export_states(self) -> dict[tuple[int, int], CellState]:
        """Serialize cell states for Streamlit session_state."""
        return {
            (r, c): self.board.cells[r][c].state
            for r in range(self.board.size)
            for c in range(self.board.size)
        }

    def import_states(self, states: dict[tuple[int, int], CellState]) -> None:
        """Restore cell states from Streamlit session_state."""
        for (r, c), state in states.items():
            self.board.cells[r][c].state = state
