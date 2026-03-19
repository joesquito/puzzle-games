"""
Field Game
----------
A grid-based logic puzzle where players paint cells Green or Blue guided by
numbered clues. Same-colored fields may not touch orthogonally. Mystery fields
(marked '?') have unknown sizes that the player must deduce.

Run:
    python game.py
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SIZES: dict[str, int] = {
    "small": 5,
    "medium": 7,
    "large": 10,
}

DIFFICULTIES = ["easy", "medium", "hard"]

# Fraction of fields that become mystery ('?') per difficulty
MYSTERY_RATIO: dict[str, float] = {
    "easy": 0.0,
    "medium": 0.30,
    "hard": 0.60,
}

# Cell color constants
EMPTY = 0
GREEN = 1
BLUE = 2

COLOR_LABELS = {EMPTY: "[ ]", GREEN: "[G]", BLUE: "[B]"}

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Cell:
    row: int
    col: int
    color: int = EMPTY
    # clue is an int (field size) or '?' for mystery fields, or None if no clue
    clue: Optional[int | str] = None

    def display_clue(self) -> str:
        if self.clue is None:
            return "   "
        if self.clue == "?":
            return " ? "
        return f"{self.clue:^3}"


@dataclass
class Grid:
    size: int
    difficulty: str
    cells: list[list[Cell]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.cells = [
            [Cell(row=r, col=c) for c in range(self.size)]
            for r in range(self.size)
        ]

    # ------------------------------------------------------------------
    # Puzzle loading (placeholder — real puzzles to be generated later)
    # ------------------------------------------------------------------

    def load_puzzle(self) -> None:
        """Load or generate a puzzle for the current size and difficulty."""
        # TODO: implement puzzle generator / loader
        print(f"[INFO] Loading {self.difficulty} puzzle ({self.size}×{self.size}) …")

    # ------------------------------------------------------------------
    # Player interaction
    # ------------------------------------------------------------------

    def paint_cell(self, row: int, col: int) -> None:
        """Cycle the cell color: EMPTY → GREEN → BLUE → EMPTY."""
        cell = self.cells[row][col]
        cell.color = (cell.color + 1) % 3

    # ------------------------------------------------------------------
    # Validation helpers
    # ------------------------------------------------------------------

    def get_neighbors(self, row: int, col: int) -> list[Cell]:
        """Return orthogonal neighbors of (row, col)."""
        neighbors = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            r, c = row + dr, col + dc
            if 0 <= r < self.size and 0 <= c < self.size:
                neighbors.append(self.cells[r][c])
        return neighbors

    def flood_fill(self, row: int, col: int, target_color: int) -> list[Cell]:
        """Return all cells in the connected field of target_color at (row, col)."""
        if self.cells[row][col].color != target_color:
            return []
        visited: set[tuple[int, int]] = set()
        stack = [(row, col)]
        result = []
        while stack:
            r, c = stack.pop()
            if (r, c) in visited:
                continue
            visited.add((r, c))
            cell = self.cells[r][c]
            if cell.color != target_color:
                continue
            result.append(cell)
            for neighbor in self.get_neighbors(r, c):
                if (neighbor.row, neighbor.col) not in visited:
                    stack.append((neighbor.row, neighbor.col))
        return result

    def validate(self) -> list[str]:
        """
        Check all constraints. Returns a list of violation messages.
        An empty list means the current state has no detected violations
        (but the puzzle may not be fully solved yet).
        """
        violations: list[str] = []
        visited: set[tuple[int, int]] = set()

        for r in range(self.size):
            for c in range(self.size):
                cell = self.cells[r][c]
                if cell.color == EMPTY or (r, c) in visited:
                    continue

                field_cells = self.flood_fill(r, c, cell.color)
                for fc in field_cells:
                    visited.add((fc.row, fc.col))

                # Check clue matches field size
                for fc in field_cells:
                    if fc.clue is not None and fc.clue != "?":
                        if fc.clue != len(field_cells):
                            violations.append(
                                f"Field at ({fc.row},{fc.col}) clue={fc.clue} "
                                f"but field size={len(field_cells)}"
                            )

                # Check adjacency: no same-colored neighbor field
                for fc in field_cells:
                    for neighbor in self.get_neighbors(fc.row, fc.col):
                        if neighbor.color == cell.color and (neighbor.row, neighbor.col) not in {(x.row, x.col) for x in field_cells}:
                            violations.append(
                                f"Same-color adjacency violation near "
                                f"({fc.row},{fc.col}) and ({neighbor.row},{neighbor.col})"
                            )

        return violations

    def is_solved(self) -> bool:
        """Return True if every cell is painted and there are no violations."""
        all_painted = all(
            self.cells[r][c].color != EMPTY
            for r in range(self.size)
            for c in range(self.size)
        )
        return all_painted and len(self.validate()) == 0

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def render(self) -> None:
        """Print the grid to stdout."""
        col_header = "    " + "  ".join(f"{c:^3}" for c in range(self.size))
        print(col_header)
        print("   " + "─" * (self.size * 5))
        for r in range(self.size):
            row_parts = []
            for c in range(self.size):
                cell = self.cells[r][c]
                base = COLOR_LABELS[cell.color]
                clue = cell.display_clue().strip()
                row_parts.append(f"{base[0]}{clue or ' '}{base[-1]}")
            print(f"{r:2} │ " + "  ".join(row_parts))
        print()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def prompt_choice(prompt: str, choices: list[str]) -> str:
    choices_str = ", ".join(choices)
    while True:
        answer = input(f"{prompt} [{choices_str}]: ").strip().lower()
        if answer in choices:
            return answer
        print(f"  Please enter one of: {choices_str}")


def main() -> None:
    print("=" * 50)
    print("          FIELD GAME")
    print("=" * 50)
    print("Paint every cell Green or Blue.")
    print("Same-colored fields may not touch. Numbers show field sizes.")
    print("See INSTRUCTIONS.md for full rules.\n")

    size_key = prompt_choice("Grid size", list(SIZES.keys()))
    difficulty = prompt_choice("Difficulty", DIFFICULTIES)

    grid = Grid(size=SIZES[size_key], difficulty=difficulty)
    grid.load_puzzle()
    grid.render()

    print("Game skeleton ready. Full interaction loop coming soon!")


if __name__ == "__main__":
    main()
