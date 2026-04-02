"""
Field Game — Pygame implementation
-----------------------------------
A grid-based logic puzzle. Paint every cell Green or Blue so that:
  - Every field's cell count matches its number clue.
  - No two same-colored fields share an edge (diagonal contact is fine).

Controls (in-game):
  Left-click  : cycle unlocked cell  empty → Green → Blue → empty
  ESC         : return to menu

Run:
    pip install pygame
    python game.py
"""

from __future__ import annotations

import json
import random
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pygame

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SIZES: dict[str, int] = {
    "small":  5,
    "medium": 7,
    "large":  10,
}

# Cell color IDs
EMPTY            = 0
GREEN            = 1
BLUE             = 2
TENTATIVE_GREEN  = 3   # bookmark mode — washed-out green
TENTATIVE_BLUE   = 4   # bookmark mode — washed-out blue

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

C_BG               = (238, 244, 252)   # cool light blue-white
C_EMPTY            = (255, 255, 255)
C_GREEN            = (250, 128, 114)   # salmon
C_BLUE             = (70,  130, 180)   # steelblue
C_TENTATIVE_GREEN  = (252, 164, 153)   # bookmark mode — halfway between washed-out and solid salmon
C_TENTATIVE_BLUE   = (125, 170, 205)   # bookmark mode — halfway between washed-out and solid steelblue
C_GRID_LINE   = (100, 110, 120)        # cool gray
C_TEXT_LIGHT  = (255, 248, 235)        # clue text on colored cells
C_TEXT_DARK   = (35,   45,  60)        # clue text on empty/light cells

C_HEADER_BG   = (35,   90, 140)        # dark steelblue
C_HEADER_TXT  = (255, 248, 235)
C_HEADER_DIM  = (140, 185, 215)        # light steelblue

C_BTN         = (160, 200, 225)        # light steelblue (unselected)
C_BTN_HOVER   = (130, 175, 205)        # slightly darker
C_BTN_TXT     = (35,   60,  90)        # dark blue text on light button
C_SEL_BG      = (35,   90, 140)        # dark steelblue (selected)
C_SEL_TXT     = (255, 248, 235)

C_STATUS_OK   = (70,  130, 180)        # steelblue
C_STATUS_ERR  = (190,  60,  50)
C_STATUS_DIM  = (120, 140, 160)        # cool blue-gray

C_WIN_OVERLAY = (250, 128, 114, 70)    # RGBA — needs SRCALPHA surface

# Maps color ID → fill color and text color
CELL_COLORS = {
    EMPTY:           C_EMPTY,
    GREEN:           C_GREEN,
    BLUE:            C_BLUE,
    TENTATIVE_GREEN: C_TENTATIVE_GREEN,
    TENTATIVE_BLUE:  C_TENTATIVE_BLUE,
}
TEXT_COLORS = {
    EMPTY:           C_TEXT_DARK,
    GREEN:           C_TEXT_DARK,
    BLUE:            C_TEXT_DARK,
    TENTATIVE_GREEN: C_TEXT_DARK,
    TENTATIVE_BLUE:  C_TEXT_DARK,
}
# Faded clue text — used when the region size exactly matches the clue value
TEXT_FADED_COLORS = {
    GREEN: (164,  95,  92),   # C_TEXT_DARK blended 40% into salmon
    BLUE:  ( 56,  96, 132),   # C_TEXT_DARK blended 40% into steelblue
}
# Bookmark-mode clue text — dimmed to match the tentative / exploratory feel
TEXT_BOOKMARK_COLORS = {
    GREEN: (143,  87,  87),   # C_TEXT_DARK blended 50% into salmon
    BLUE:  ( 53,  88, 120),   # C_TEXT_DARK blended 50% into steelblue
}
# Bookmark-mode clue text when region is satisfied (solid + tentative cells counted)
# 80% blend into the cell background — barely visible, signals "done" exploratorily
TEXT_BOOKMARK_SATISFIED_COLORS = {
    GREEN: (207, 111, 103),   # C_TEXT_DARK blended 80% into salmon
    BLUE:  ( 63, 113, 156),   # C_TEXT_DARK blended 80% into steelblue
}

# Cycle table for bookmark mode (tentative paints)
_BOOKMARK_CYCLE = {
    EMPTY:           TENTATIVE_GREEN,
    TENTATIVE_GREEN: TENTATIVE_BLUE,
    TENTATIVE_BLUE:  EMPTY,
    GREEN:           TENTATIVE_GREEN,   # override existing real color
    BLUE:            TENTATIVE_GREEN,
}

# Layout constants
HEADER_H  = 52
TOOLBAR_H = 40
STATUS_H  = 36
PADDING   = 18
MAX_UNDO  = 100

C_BTN_DISABLED     = (180, 185, 200)
C_BTN_DISABLED_TXT = (210, 213, 225)

SAVE_FILE = Path(__file__).with_name("save_data.json")

# ---------------------------------------------------------------------------
# Puzzle generator
# ---------------------------------------------------------------------------

def _adj4(n: int, r: int, c: int):
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < n and 0 <= nc < n:
            yield nr, nc


def _flood_gen(grid: list[list[int]], n: int, r: int, c: int) -> frozenset:
    color, seen, stack = grid[r][c], set(), [(r, c)]
    while stack:
        cr, cc = stack.pop()
        if (cr, cc) in seen or grid[cr][cc] != color:
            continue
        seen.add((cr, cc))
        for nr, nc in _adj4(n, cr, cc):
            stack.append((nr, nc))
    return frozenset(seen)


def _prune(grid: list[list[int]], n: int, r: int, c: int,
           clues: dict) -> bool:
    """Return True if placing grid[r][c] already violates a constraint."""
    color = grid[r][c]
    comp  = _flood_gen(grid, n, r, c)
    size  = len(comp)
    comp_clues = [clues[cell] for cell in comp
                  if cell in clues and clues[cell][1] == color]
    if len(comp_clues) > 1:
        return True                          # two clue cells in one region
    if comp_clues:
        need = comp_clues[0][0]
        if size > need:
            return True                      # region already too large
        closed = not any(
            grid[nr][nc] == EMPTY
            for cr, cc in comp
            for nr, nc in _adj4(n, cr, cc)
        )
        if closed and size != need:
            return True                      # sealed region with wrong size
    return False


def _verify_gen(grid: list[list[int]], n: int, clues: dict) -> bool:
    """Check a fully-painted grid satisfies all clue constraints."""
    seen: set = set()
    for r in range(n):
        for c in range(n):
            if (r, c) in seen:
                continue
            comp  = _flood_gen(grid, n, r, c)
            seen |= set(comp)
            color = grid[r][c]
            cc    = [clues[cell] for cell in comp
                     if cell in clues and clues[cell][1] == color]
            if len(cc) != 1 or cc[0][0] != len(comp):
                return False
    return True


def _solve_gen(grid: list[list[int]], n: int, clues: dict,
               sols: list, limit: int, nodes: list,
               node_limit: int = 40_000) -> None:
    """Backtracking solver; fills *sols* up to *limit* complete solutions."""
    if nodes[0] > node_limit:
        return
    nodes[0] += 1
    for r in range(n):
        for c in range(n):
            if grid[r][c] != EMPTY:
                continue
            for color in (GREEN, BLUE):
                grid[r][c] = color
                if not _prune(grid, n, r, c, clues):
                    _solve_gen(grid, n, clues, sols, limit, nodes, node_limit)
                grid[r][c] = EMPTY
                if len(sols) >= limit:
                    return
            return                           # backtrack: no color worked
    if _verify_gen(grid, n, clues):
        sols.append(True)


def _random_coloring(n: int, rng: random.Random,
                     max_sz: int = 0) -> list[list[int]]:
    """
    Paint every cell GREEN or BLUE by growing random blobs.
    Seeds adjacent to existing fields get the *opposite* colour to reduce
    same-colour merging; _generate_puzzle's filters handle quality control.
    """
    if max_sz <= 0:
        max_sz = max(3, n * n // (n + 2))
    grid      = [[EMPTY] * n for _ in range(n)]
    remaining = {(r, c) for r in range(n) for c in range(n)}
    counts    = {GREEN: 0, BLUE: 0}

    while remaining:
        border = [(r, c) for r, c in remaining
                  if any(grid[nr][nc] != EMPTY for nr, nc in _adj4(n, r, c))]
        if border:
            sr, sc = rng.choice(border)
            adj = {grid[nr][nc] for nr, nc in _adj4(n, sr, sc)
                   if grid[nr][nc] != EMPTY}
            color = (BLUE   if adj == {GREEN}
                     else GREEN if adj == {BLUE}
                     else min(counts, key=counts.get))
        else:
            sr, sc = rng.choice(sorted(remaining))
            color  = rng.choice([GREEN, BLUE])

        lo     = min(2, len(remaining))
        target = rng.randint(lo, min(max_sz, len(remaining)))
        frontier = [(sr, sc)]
        while frontier and target > 0:
            i = rng.randrange(len(frontier))
            frontier[i], frontier[-1] = frontier[-1], frontier[i]
            r, c = frontier.pop()
            if (r, c) not in remaining:
                continue
            remaining.discard((r, c))
            grid[r][c] = color
            counts[color] += 1
            target -= 1
            for nr, nc in _adj4(n, r, c):
                if (nr, nc) in remaining:
                    frontier.append((nr, nc))
    return grid


def _generate_puzzle(n: int, seed: int, verify_unique: bool = True,
                     blob_sz: int = 0, min_comp: int = 0,
                     max_comp: int = 0, node_limit: int = 40_000):
    """Return a clue dict ``{(r,c): (size, color)}`` or ``{}`` on failure.

    *blob_sz*  — max target size for each random blob (0 = auto).
    *min_comp* — minimum number of distinct fields required (0 = auto).
    *max_comp* — reject if any single field exceeds this (0 = auto).
    """
    rng = random.Random(seed)
    if blob_sz <= 0:
        blob_sz = max(2, n // 2)
    if min_comp <= 0:
        min_comp = n + 2
    if max_comp <= 0:
        max_comp = n * n // 3
    for _ in range(400):
        grid = _random_coloring(n, rng, max_sz=blob_sz)
        # Extract connected components (the actual fields)
        seen: set = set()
        comps: list = []
        for r in range(n):
            for c in range(n):
                if (r, c) not in seen:
                    comp = _flood_gen(grid, n, r, c)
                    seen |= set(comp)
                    comps.append(comp)
        if len(comps) < min_comp:
            continue                              # too few fields
        if max(len(c) for c in comps) > max_comp:
            continue                              # one field is too dominant
        # One clue cell per component
        clues: dict = {}
        for comp in comps:
            cells    = list(comp)
            r, c     = rng.choice(cells)
            color    = grid[r][c]
            clues[(r, c)] = (len(comp), color)
        if verify_unique:
            test = [[EMPTY] * n for _ in range(n)]
            for (r, c), (sz, col) in clues.items():
                test[r][c] = col
            sols, nodes = [], [0]
            _solve_gen(test, n, clues, sols, 2, nodes, node_limit)
            if len(sols) != 1:
                continue                          # not uniquely solvable
        return clues
    return {}


# ---------------------------------------------------------------------------
# Puzzle bank  (10 puzzles per grid size, cached after first generation)
# ---------------------------------------------------------------------------

PUZZLE_CACHE = Path(__file__).with_name("puzzle_cache.json")

# Generation config version — bump when generation parameters change so
# stale caches are regenerated automatically.
_GEN_VERSION = 2

def _init_puzzles() -> dict[int, list]:
    """Load puzzles from cache, or generate and cache them."""
    # Try loading from cache
    try:
        raw = json.loads(PUZZLE_CACHE.read_text())
        if raw.get("version") == _GEN_VERSION:
            out: dict[int, list] = {}
            for n_str, puzzle_list in raw["puzzles"].items():
                n = int(n_str)
                out[n] = [
                    {(int(k.split(",")[0]), int(k.split(",")[1])): tuple(v)
                     for k, v in p.items()}
                    for p in puzzle_list
                ]
            return out
    except (FileNotFoundError, json.JSONDecodeError, OSError, KeyError):
        pass

    # Generate fresh puzzles
    out = {5: [], 7: [], 10: []}
    # 7×7 uses smaller blobs and more fields so puzzles are full of 2s and 3s
    # that let the player make incremental progress by deduction.
    cfg: list[tuple] = [
        (5,  range(0,    100), True,  {}),
        (7,  range(100,  600), True,  {"blob_sz": 3, "min_comp": 13,
                                       "max_comp": 7, "node_limit": 60_000}),
        (10, range(600, 1000), False, {}),
    ]
    for n, seeds, unique, kwargs in cfg:
        for seed in seeds:
            if len(out[n]) >= 10:
                break
            clues = _generate_puzzle(n, seed, verify_unique=unique, **kwargs)
            if clues:
                out[n].append(clues)

    # Write cache
    serializable = {
        "version": _GEN_VERSION,
        "puzzles": {
            str(n): [
                {f"{r},{c}": list(v) for (r, c), v in p.items()}
                for p in puzzles
            ]
            for n, puzzles in out.items()
        },
    }
    try:
        PUZZLE_CACHE.write_text(json.dumps(serializable))
    except OSError:
        pass
    return out


# Populated lazily in FieldGame.__init__ via a background thread.
PUZZLES: dict[int, list] = {5: [], 7: [], 10: []}

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Cell:
    row: int
    col: int
    color: int = EMPTY
    clue: Optional[int | str] = None
    locked: bool = False            # True for pre-colored clue cells

    def clue_str(self) -> str:
        if self.clue is None:
            return ""
        return str(self.clue)


@dataclass
class Grid:
    size: int
    cells: list[list[Cell]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.cells = [
            [Cell(row=r, col=c) for c in range(self.size)]
            for r in range(self.size)
        ]

    # ------------------------------------------------------------------
    # Puzzle loading
    # ------------------------------------------------------------------

    def load_puzzle(self, clues: dict) -> None:
        """Populate clue cells from the supplied clue dict."""
        for (r, c), (clue, color) in clues.items():
            cell = self.cells[r][c]
            cell.clue   = clue
            cell.color  = color
            cell.locked = True

    # ------------------------------------------------------------------
    # Player interaction
    # ------------------------------------------------------------------

    def paint_cell(self, row: int, col: int, bookmark_mode: bool = False) -> None:
        """Cycle unlocked cell color.

        Normal mode:   EMPTY → GREEN → BLUE → EMPTY
        Bookmark mode: EMPTY → TENTATIVE_GREEN → TENTATIVE_BLUE → EMPTY
                       (existing real colors are also cycled through tentative)
        """
        cell = self.cells[row][col]
        if cell.locked:
            return
        if bookmark_mode:
            cell.color = _BOOKMARK_CYCLE[cell.color]
        else:
            cell.color = (cell.color + 1) % 3

    # ------------------------------------------------------------------
    # Graph helpers
    # ------------------------------------------------------------------

    def neighbors(self, row: int, col: int) -> list[Cell]:
        result = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            r, c = row + dr, col + dc
            if 0 <= r < self.size and 0 <= c < self.size:
                result.append(self.cells[r][c])
        return result

    def flood_fill(self, row: int, col: int, target: int) -> list[Cell]:
        if self.cells[row][col].color != target:
            return []
        visited: set[tuple[int, int]] = set()
        stack = [(row, col)]
        region: list[Cell] = []
        while stack:
            r, c = stack.pop()
            if (r, c) in visited:
                continue
            visited.add((r, c))
            cell = self.cells[r][c]
            if cell.color != target:
                continue
            region.append(cell)
            for nb in self.neighbors(r, c):
                if (nb.row, nb.col) not in visited:
                    stack.append((nb.row, nb.col))
        return region

    def satisfied_clues(self) -> set[tuple[int, int]]:
        """Return (row, col) of clue cells whose region size == clue value."""
        result: set[tuple[int, int]] = set()
        visited: set[tuple[int, int]] = set()
        for r in range(self.size):
            for c in range(self.size):
                if (r, c) in visited:
                    continue
                cell = self.cells[r][c]
                if cell.color in (EMPTY, TENTATIVE_GREEN, TENTATIVE_BLUE):
                    continue
                region = self.flood_fill(r, c, cell.color)
                for x in region:
                    visited.add((x.row, x.col))
                size = len(region)
                for x in region:
                    if x.clue is not None and x.clue != "?" and x.clue == size:
                        result.add((x.row, x.col))
        return result

    def satisfied_clues_bookmark(self) -> set[tuple[int, int]]:
        """Like satisfied_clues() but counts tentative cells as their real counterparts.

        TENTATIVE_GREEN is treated as GREEN and TENTATIVE_BLUE as BLUE, so a
        clue is considered satisfied when the combined region of solid + tentative
        same-colour cells has exactly the right size.
        """
        _map = {
            EMPTY: EMPTY,
            GREEN: GREEN, BLUE: BLUE,
            TENTATIVE_GREEN: GREEN, TENTATIVE_BLUE: BLUE,
        }
        result: set[tuple[int, int]] = set()
        visited: set[tuple[int, int]] = set()
        for r in range(self.size):
            for c in range(self.size):
                if (r, c) in visited:
                    continue
                mapped = _map[self.cells[r][c].color]
                if mapped == EMPTY:
                    continue
                # Flood-fill using mapped colours so solid and tentative connect
                region: list[Cell] = []
                stack = [(r, c)]
                seen: set[tuple[int, int]] = set()
                while stack:
                    cr, cc = stack.pop()
                    if (cr, cc) in seen:
                        continue
                    if _map[self.cells[cr][cc].color] != mapped:
                        continue
                    seen.add((cr, cc))
                    region.append(self.cells[cr][cc])
                    for nb in self.neighbors(cr, cc):
                        if (nb.row, nb.col) not in seen:
                            stack.append((nb.row, nb.col))
                visited |= seen
                size = len(region)
                for x in region:
                    if x.clue is not None and x.clue != "?" and x.clue == size:
                        result.add((x.row, x.col))
        return result

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def validate(self) -> list[str]:
        """Return violation strings (empty list = no violations).

        Tentative cells (bookmark mode) are treated as EMPTY and ignored.
        """
        violations: list[str] = []
        visited: set[tuple[int, int]] = set()

        for r in range(self.size):
            for c in range(self.size):
                cell = self.cells[r][c]
                if cell.color in (EMPTY, TENTATIVE_GREEN, TENTATIVE_BLUE) or (r, c) in visited:
                    continue

                region = self.flood_fill(r, c, cell.color)
                region_set = {(x.row, x.col) for x in region}
                for x in region:
                    visited.add((x.row, x.col))

                # Clue check
                for x in region:
                    if x.clue is not None and x.clue != "?":
                        if x.clue != len(region):
                            violations.append(
                                f"Field at ({x.row},{x.col}): "
                                f"clue={x.clue} but field size={len(region)}"
                            )

                # Adjacency check — same-color fields must not share an edge
                for x in region:
                    for nb in self.neighbors(x.row, x.col):
                        if nb.color == cell.color and (nb.row, nb.col) not in region_set:
                            violations.append(
                                f"Same-color fields touch at "
                                f"({x.row},{x.col}) ↔ ({nb.row},{nb.col})"
                            )

        return violations

    def is_solved(self) -> bool:
        all_painted = all(
            self.cells[r][c].color not in (EMPTY, TENTATIVE_GREEN, TENTATIVE_BLUE)
            for r in range(self.size)
            for c in range(self.size)
        )
        return all_painted and not self.validate()


# ---------------------------------------------------------------------------
# Pygame application
# ---------------------------------------------------------------------------

class FieldGame:
    def __init__(self) -> None:
        pygame.init()
        self.clock = pygame.time.Clock()
        # Open one window large enough for any game state and never recreate it.
        # Recreating the window on state transitions destroys the X11 window,
        # causing the first post-transition click to be eaten by the WM for
        # focus restoration instead of reaching pygame.
        # Largest game state needs ~620 × 664 (large 10×10 puzzle); 700 gives
        # a small amount of breathing room without looking oversized.
        self.screen = pygame.display.set_mode((620, 700), pygame.RESIZABLE)
        pygame.display.set_caption("Field Game")

        self.state: str = "loading"      # "loading" | "menu" | "playing" | "won"
        self._loading_dots: int = 0
        self._loading_tick: int = 0

        # Generate puzzles on a background thread so the UI stays responsive.
        def _bg_generate() -> None:
            global PUZZLES
            PUZZLES = _init_puzzles()
        self._gen_thread = threading.Thread(target=_bg_generate, daemon=True)
        self._gen_thread.start()
        self.grid: Optional[Grid] = None
        self.cell_px: int = 80

        # Menu state
        self._solved_cache: dict = self._load_all_saves()
        self.sel_size:   str = "small"
        self.sel_puzzle: int = 0          # 0-indexed

        # Undo stacks — one for normal mode, one for bookmark mode
        self.undo_stack: list = []
        # Bookmark undo: list of (row, col, prev_color) — lightweight cell log
        self.bookmark_undo_stack: list = []

        # Bookmark state (None = inactive)
        self.bookmark_state: Optional[list] = None

        # Hover tracking
        self._hover_size:   Optional[str] = None
        self._hover_puzzle: Optional[int] = None
        self._hover_play:   bool = False
        self._hover_undo:   bool = False
        self._hover_bookmark: bool = False
        self._hover_commit:   bool = False
        self._hover_reset:    bool = False

        # Confirm dialog: None | 'commit' | 'reset'
        self._confirm_action: Optional[str] = None

        # Round-trip collapse: last cell painted — touching a different cell
        # resets this so only consecutive paints of the same cell can collapse.
        self._last_paint_cell: Optional[tuple[int, int]] = None

        # Cached dim overlay for the confirm dialog — recreated on resize.
        self._overlay_surf: Optional[pygame.Surface] = None
        self._overlay_size: tuple[int, int] = (0, 0)

    # ------------------------------------------------------------------
    # Font helpers
    # ------------------------------------------------------------------

    def _font(self, size: int, bold: bool = False) -> pygame.font.Font:
        families = "Segoe UI,Helvetica Neue,Arial,sans-serif"
        return pygame.font.SysFont(families, size, bold=bold)

    @staticmethod
    def _toolbar_rects() -> tuple[pygame.Rect, pygame.Rect, pygame.Rect, pygame.Rect]:
        """Return (undo, bookmark, commit, reset) rects for the toolbar."""
        y, h = HEADER_H + 5, 30
        return (
            pygame.Rect(PADDING,       y, 90,  h),
            pygame.Rect(PADDING + 98,  y, 110, h),
            pygame.Rect(PADDING + 216, y, 86,  h),
            pygame.Rect(PADDING + 310, y, 72,  h),
        )

    def _exit_bookmark(self) -> None:
        """Restore the pre-bookmark snapshot and clear bookmark state."""
        if self.bookmark_state is not None:
            self._restore(self.bookmark_state)
        self.bookmark_undo_stack = []
        self.bookmark_state = None

    # ------------------------------------------------------------------
    # Save / load
    # ------------------------------------------------------------------

    @staticmethod
    def _puzzle_key(size_name: str, puzzle_idx: int) -> str:
        return f"{size_name}:{puzzle_idx}"

    def _load_all_saves(self) -> dict:
        """Load the save file, returning {} on any error."""
        try:
            return json.loads(SAVE_FILE.read_text())
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return {}

    def _save_state(self) -> None:
        """Persist current game state to disk."""
        if self.grid is None:
            return
        key = self._puzzle_key(self.sel_size, self.sel_puzzle)
        saves = self._load_all_saves()

        # Extract only unlocked cell colors (locked cells are fixed by the puzzle)
        colors = [
            [cell.color for cell in row]
            for row in self.grid.cells
        ]
        entry: dict = {
            "colors": colors,
            "solved": self.state == "won",
            "undo_stack": self.undo_stack,
            "bookmark_state": self.bookmark_state,
            "bookmark_undo_stack": [list(e) for e in self.bookmark_undo_stack],
        }
        saves[key] = entry
        try:
            SAVE_FILE.write_text(json.dumps(saves))
        except OSError:
            pass

    def _load_state(self) -> bool:
        """Restore saved state for the current puzzle. Returns True if loaded."""
        if self.grid is None:
            return False
        key = self._puzzle_key(self.sel_size, self.sel_puzzle)
        saves = self._load_all_saves()
        entry = saves.get(key)
        if entry is None:
            return False
        colors = entry.get("colors")
        if not colors:
            return False

        # Restore unlocked cell colors
        for r, row in enumerate(self.grid.cells):
            for c, cell in enumerate(row):
                if not cell.locked and r < len(colors) and c < len(colors[r]):
                    cell.color = colors[r][c]

        self.undo_stack = entry.get("undo_stack", [])
        self.bookmark_state = entry.get("bookmark_state")
        self.bookmark_undo_stack = [
            tuple(e) for e in entry.get("bookmark_undo_stack", [])
        ]

        if entry.get("solved"):
            self.state = "won"
        return True

    def _is_puzzle_solved(self, size_name: str, puzzle_idx: int) -> bool:
        """Check if a puzzle was previously completed, from cached save data."""
        entry = self._solved_cache.get(self._puzzle_key(size_name, puzzle_idx))
        return bool(entry and entry.get("solved"))

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------

    def run(self) -> None:
        while True:
            mouse_pos = pygame.mouse.get_pos()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._save_state()
                    pygame.quit()
                    sys.exit()
                self._handle_event(event)

            # Check if background generation has finished
            if self.state == "loading" and not self._gen_thread.is_alive():
                self._solved_cache = self._load_all_saves()
                self.state = "menu"

            self._update_hover(mouse_pos)
            self.screen.fill(C_BG)

            if self.state == "loading":
                self._draw_loading()
            elif self.state == "menu":
                self._draw_menu(mouse_pos)
            else:
                self._draw_game()

            pygame.display.flip()
            self.clock.tick(60)

    # ------------------------------------------------------------------
    # Event handling
    # ------------------------------------------------------------------

    def _handle_event(self, event: pygame.event.Event) -> None:
        # User-initiated window resize (dragging the window edge).
        # We handle this ourselves because _resize() is now a no-op for
        # state transitions, but we still want manual resizes to work.
        if event.type == pygame.VIDEORESIZE:
            self.screen = pygame.display.set_mode(
                (event.w, event.h), pygame.RESIZABLE
            )
            return

        if self.state == "loading":
            return   # ignore all input while generating

        if self.state == "menu":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._menu_click(event.pos)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                self._start_game()

        elif self.state == "playing":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._game_click(event.pos)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self._confirm_action is not None:
                        self._confirm_action = None
                    else:
                        self._save_state()
                        self._solved_cache = self._load_all_saves()
                        self.state = "menu"
                        self._resize(620, 520)
                elif event.key == pygame.K_u:
                    self.undo()
                elif event.key == pygame.K_b:
                    self.toggle_bookmark()

        elif self.state == "won":
            if event.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN):
                self._save_state()
                self._solved_cache = self._load_all_saves()
                self.state = "menu"
                self._resize(620, 520)

    def _update_hover(self, pos: tuple[int, int]) -> None:
        if self.state == "playing":
            undo_r, bookmark_r, commit_r, reset_r = self._toolbar_rects()
            self._hover_undo     = undo_r.collidepoint(pos)
            self._hover_bookmark = bookmark_r.collidepoint(pos)
            self._hover_commit   = commit_r.collidepoint(pos) and self.bookmark_state is not None
            self._hover_reset    = reset_r.collidepoint(pos)
            return
        if self.state != "menu":
            return
        w, h = self.screen.get_size()
        cx = w // 2
        btn_w, btn_h, gap = 120, 46, 12

        sizes = list(SIZES.keys())
        tw = len(sizes) * btn_w + (len(sizes) - 1) * gap
        sx = cx - tw // 2
        mid = h // 2 - 40
        sy = mid - 80
        self._hover_size = None
        for i, s in enumerate(sizes):
            r = pygame.Rect(sx + i * (btn_w + gap), sy, btn_w, btn_h)
            if r.collidepoint(pos):
                self._hover_size = s

        # Puzzle number buttons — two rows of 5
        pw, ph, pg = 52, 40, 8
        ptw = 5 * pw + 4 * pg
        psx = cx - ptw // 2
        psy = sy + btn_h + 56
        self._hover_puzzle = None
        for i in range(10):
            row_i, col_i = divmod(i, 5)
            pr = pygame.Rect(psx + col_i * (pw + pg), psy + row_i * (ph + pg), pw, ph)
            if pr.collidepoint(pos):
                self._hover_puzzle = i

        play_rect = pygame.Rect(cx - 90, psy + 2 * (ph + pg) + 20, 180, 52)
        self._hover_play = play_rect.collidepoint(pos)

    # ------------------------------------------------------------------
    # Menu
    # ------------------------------------------------------------------

    def _menu_click(self, pos: tuple[int, int]) -> None:
        w, h = self.screen.get_size()
        cx = w // 2
        btn_w, btn_h, gap = 120, 46, 12

        sizes = list(SIZES.keys())
        tw = len(sizes) * btn_w + (len(sizes) - 1) * gap
        sx = cx - tw // 2
        mid = h // 2 - 40
        sy = mid - 80
        for i, s in enumerate(sizes):
            r = pygame.Rect(sx + i * (btn_w + gap), sy, btn_w, btn_h)
            if r.collidepoint(pos):
                self.sel_size = s

        # Puzzle number buttons
        n = SIZES[self.sel_size]
        pw, ph, pg = 52, 40, 8
        ptw = 5 * pw + 4 * pg
        psx = cx - ptw // 2
        psy = sy + btn_h + 56
        for i in range(10):
            row_i, col_i = divmod(i, 5)
            pr = pygame.Rect(psx + col_i * (pw + pg), psy + row_i * (ph + pg), pw, ph)
            if pr.collidepoint(pos) and i < len(PUZZLES.get(n, [])):
                self.sel_puzzle = i

        play_rect = pygame.Rect(cx - 90, psy + 2 * (ph + pg) + 20, 180, 52)
        if play_rect.collidepoint(pos):
            self._start_game()

    def _start_game(self) -> None:
        n = SIZES[self.sel_size]
        puzzles = PUZZLES.get(n, [])
        if not puzzles or self.sel_puzzle >= len(puzzles):
            return
        self.grid = Grid(size=n)
        self.grid.load_puzzle(puzzles[self.sel_puzzle])
        self.undo_stack = []
        self.bookmark_undo_stack = []
        self.bookmark_state = None
        self._confirm_action = None
        self._last_paint_cell = None
        # Restore saved progress (or solved state) if available
        self._load_state()
        self.cell_px = max(48, min(88, 500 // n))
        grid_px = n * self.cell_px
        w = grid_px + PADDING * 2
        h = grid_px + HEADER_H + TOOLBAR_H + STATUS_H + PADDING * 2
        self._resize(w, h)
        if self.state != "won":
            self.state = "playing"

    def _grid_layout(self) -> tuple[int, int, int]:
        """Return (cell_px, ox, oy) sized to fill the window and centred.

        cell_px grows to consume all available space, capped so cells
        never look absurdly large on a very wide monitor.  The grid is
        centred horizontally and vertically in the area below the chrome.
        """
        assert self.grid is not None
        w, total_h = self.screen.get_size()
        n = self.grid.size
        avail_w = w - 2 * PADDING
        avail_h = total_h - HEADER_H - TOOLBAR_H - STATUS_H - 2 * PADDING
        px = max(32, min(120, avail_w // n, avail_h // n))
        ox = (w - n * px) // 2
        oy = HEADER_H + TOOLBAR_H + PADDING + max(0, (avail_h - n * px) // 2)
        return px, ox, oy

    def _resize(self, w: int, h: int) -> None:
        # Intentionally does nothing on state transitions — the window stays
        # open and focused.  The drawing code already reads self.screen.get_size()
        # and lays out content dynamically, so no resize is needed.
        pass

    # ------------------------------------------------------------------
    # Game click
    # ------------------------------------------------------------------

    def _snapshot(self) -> list[list[int]]:
        """Return a 2D list of current cell colors."""
        assert self.grid is not None
        return [[cell.color for cell in row] for row in self.grid.cells]

    def _restore(self, snap: list[list[int]]) -> None:
        """Restore unlocked cell colors from snapshot."""
        assert self.grid is not None
        for r, row in enumerate(self.grid.cells):
            for c, cell in enumerate(row):
                if not cell.locked:
                    cell.color = snap[r][c]

    def undo(self) -> None:
        """Undo the last paint in the active mode.

        Bookmark mode and normal mode have separate undo histories and
        never interfere with each other.  Bookmark undo uses a lightweight
        per-cell log (row, col, prev_color) instead of full board snapshots,
        so the normal-mode snapshot path is untouched.
        """
        self._last_paint_cell = None
        if self.bookmark_state is not None:
            if self.bookmark_undo_stack:
                row, col, prev_color = self.bookmark_undo_stack.pop()
                self.grid.cells[row][col].color = prev_color
        else:
            if self.undo_stack:
                snap = self.undo_stack.pop()
                self._restore(snap)

    def toggle_bookmark(self) -> None:
        """Activate bookmark (save restore point) or restore to it."""
        self._last_paint_cell = None
        if self.bookmark_state is None:
            # Activate: save current state as restore point, start fresh bookmark history
            self.bookmark_state = self._snapshot()
            self.bookmark_undo_stack = []
        else:
            self._exit_bookmark()

    def _do_commit(self) -> None:
        """Convert all tentative cells to real and exit bookmark mode."""
        assert self.grid is not None
        # Push the pre-bookmark state so normal-mode undo can revert the whole session
        if self.bookmark_state is not None:
            self.undo_stack.append(self.bookmark_state)
            if len(self.undo_stack) > MAX_UNDO:
                self.undo_stack.pop(0)
        _map = {TENTATIVE_GREEN: GREEN, TENTATIVE_BLUE: BLUE}
        for row in self.grid.cells:
            for cell in row:
                if not cell.locked and cell.color in _map:
                    cell.color = _map[cell.color]
        self.bookmark_undo_stack = []
        self.bookmark_state = None
        if self.grid.is_solved():
            self.state = "won"
            self._save_state()

    def _do_reset(self) -> None:
        """Exit bookmark mode (discarding tentative changes), then clear all unlocked cells."""
        assert self.grid is not None
        self._exit_bookmark()
        for row in self.grid.cells:
            for cell in row:
                if not cell.locked:
                    cell.color = EMPTY
        self.undo_stack = []

    def _confirm_rects(self) -> tuple[pygame.Rect, pygame.Rect]:
        """Return (yes_rect, no_rect) for the confirm dialog, centred on the window."""
        w, h = self.screen.get_size()
        cx, cy = w // 2, h // 2
        yes_rect = pygame.Rect(cx - 110, cy + 20, 90, 36)
        no_rect  = pygame.Rect(cx + 20,  cy + 20, 90, 36)
        return yes_rect, no_rect

    def _draw_confirm_dialog(self) -> None:
        """Draw a semi-transparent modal overlay with Yes / Cancel buttons."""
        w, h = self.screen.get_size()
        cx, cy = w // 2, h // 2

        if self._overlay_size != (w, h) or self._overlay_surf is None:
            self._overlay_surf = pygame.Surface((w, h), pygame.SRCALPHA)
            self._overlay_surf.fill((30, 40, 60, 160))
            self._overlay_size = (w, h)
        self.screen.blit(self._overlay_surf, (0, 0))

        card = pygame.Rect(cx - 150, cy - 65, 300, 140)
        pygame.draw.rect(self.screen, (245, 247, 252), card, border_radius=12)
        pygame.draw.rect(self.screen, C_GRID_LINE, card, 1, border_radius=12)

        if self._confirm_action == "commit":
            msg = "Commit tentative cells?"
            sub = "Converts bookmarked paints to real."
        else:
            msg = "Reset all cells?"
            sub = "Clears the board and undo history."
        f_msg = self._font(16, bold=True)
        f_sub = self._font(12)
        mt = f_msg.render(msg, True, C_TEXT_DARK)
        self.screen.blit(mt, mt.get_rect(center=(cx, cy - 30)))
        st = f_sub.render(sub, True, (100, 110, 130))
        self.screen.blit(st, st.get_rect(center=(cx, cy - 8)))

        yes_rect, no_rect = self._confirm_rects()
        pygame.draw.rect(self.screen, C_SEL_BG, yes_rect, border_radius=8)
        yt = self._font(15).render("Yes", True, C_SEL_TXT)
        self.screen.blit(yt, yt.get_rect(center=yes_rect.center))

        pygame.draw.rect(self.screen, C_BTN, no_rect, border_radius=8)
        nt = self._font(15).render("Cancel", True, C_BTN_TXT)
        self.screen.blit(nt, nt.get_rect(center=no_rect.center))

    def _game_click(self, pos: tuple[int, int]) -> None:
        # Confirm dialog intercepts all clicks while open
        if self._confirm_action is not None:
            yes_rect, no_rect = self._confirm_rects()
            if yes_rect.collidepoint(pos):
                if self._confirm_action == "commit":
                    self._do_commit()
                else:
                    self._do_reset()
                self._confirm_action = None
            elif no_rect.collidepoint(pos):
                self._confirm_action = None
            return

        # Toolbar buttons
        undo_r, bookmark_r, commit_r, reset_r = self._toolbar_rects()
        if undo_r.collidepoint(pos):
            self.undo()
            return
        if bookmark_r.collidepoint(pos):
            self.toggle_bookmark()
            return
        if commit_r.collidepoint(pos):
            if self.bookmark_state is not None:
                self._confirm_action = "commit"
            return
        if reset_r.collidepoint(pos):
            self._confirm_action = "reset"
            return

        mx, my = pos
        px, ox, oy = self._grid_layout()
        col = (mx - ox) // px
        row = (my - oy) // px
        if self.grid and 0 <= row < self.grid.size and 0 <= col < self.grid.size:
            cell = self.grid.cells[row][col]
            in_bookmark = self.bookmark_state is not None
            if not cell.locked and not in_bookmark:
                snap = self._snapshot()
                self.undo_stack.append(snap)
                if len(self.undo_stack) > MAX_UNDO:
                    self.undo_stack.pop(0)
            elif not cell.locked and in_bookmark:
                self.bookmark_undo_stack.append((row, col, cell.color))
                if len(self.bookmark_undo_stack) > MAX_UNDO:
                    self.bookmark_undo_stack.pop(0)
            self.grid.paint_cell(row, col, bookmark_mode=in_bookmark)
            same_cell = (self._last_paint_cell == (row, col))
            self._last_paint_cell = (row, col)
            # Round-trip collapse only fires when the same cell was painted
            # consecutively.  Touching a different cell resets eligibility.
            if same_cell and not cell.locked and not in_bookmark:
                current = self._snapshot()
                for i in range(len(self.undo_stack) - 2, -1, -1):
                    if self.undo_stack[i] == current:
                        del self.undo_stack[i:]
                        break
            elif same_cell and not cell.locked and in_bookmark and self.bookmark_undo_stack:
                first_idx = next(
                    (i for i, e in enumerate(self.bookmark_undo_stack)
                     if e[0] == row and e[1] == col),
                    None,
                )
                if first_idx is not None and cell.color == self.bookmark_undo_stack[first_idx][2]:
                    self.bookmark_undo_stack = [
                        e for e in self.bookmark_undo_stack
                        if not (e[0] == row and e[1] == col)
                    ]
            if self.grid.is_solved():
                self.state = "won"
                self._save_state()

    # ------------------------------------------------------------------
    # Drawing — loading
    # ------------------------------------------------------------------

    def _draw_loading(self) -> None:
        w, h = self.screen.get_size()
        cx, cy = w // 2, h // 2

        title = self._font(40, bold=True).render("FIELD GAME", True, C_HEADER_BG)
        self.screen.blit(title, title.get_rect(center=(cx, cy - 60)))

        self._loading_tick += 1
        if self._loading_tick >= 20:
            self._loading_tick = 0
            self._loading_dots = (self._loading_dots + 1) % 4
        dots = "." * self._loading_dots + " " * (3 - self._loading_dots)
        msg = self._font(18).render(f"Generating puzzles{dots}", True, C_STATUS_DIM)
        self.screen.blit(msg, msg.get_rect(center=(cx, cy + 10)))

        sub = self._font(13).render("(only on first launch — results are cached)", True, (150, 160, 180))
        self.screen.blit(sub, sub.get_rect(center=(cx, cy + 38)))

    # Drawing — menu
    # ------------------------------------------------------------------

    def _draw_menu(self, mouse_pos: tuple[int, int]) -> None:
        w, h = self.screen.get_size()
        cx = w // 2
        mid = h // 2 - 40   # shift content slightly above dead centre

        f_title = self._font(40, bold=True)
        f_sub   = self._font(15)
        f_label = self._font(16, bold=True)
        f_btn   = self._font(16)

        # Title
        title_surf = f_title.render("FIELD GAME", True, C_HEADER_BG)
        self.screen.blit(title_surf, title_surf.get_rect(center=(cx, mid - 180)))

        sub_surf = f_sub.render(
            "Paint every cell Blue or Salmon  •  match all field sizes  •  no same-color edges",
            True, (80, 90, 120),
        )
        self.screen.blit(sub_surf, sub_surf.get_rect(center=(cx, mid - 138)))

        # Divider
        pygame.draw.line(
            self.screen, (180, 195, 220),
            (cx - 200, mid - 112), (cx + 200, mid - 112), 1,
        )

        btn_w, btn_h, gap = 120, 46, 12

        # --- Size buttons ---
        sizes = list(SIZES.keys())
        tw = len(sizes) * btn_w + (len(sizes) - 1) * gap
        sx = cx - tw // 2
        sy = mid - 80

        lbl = f_label.render("Grid Size", True, (50, 70, 130))
        self.screen.blit(lbl, lbl.get_rect(center=(cx, sy - 22)))

        for i, s in enumerate(sizes):
            rect = pygame.Rect(sx + i * (btn_w + gap), sy, btn_w, btn_h)
            has_puzzle = bool(PUZZLES.get(SIZES[s]))
            is_sel   = s == self.sel_size
            is_hover = s == self._hover_size and not is_sel
            if is_sel:
                bg, tc = C_SEL_BG, C_SEL_TXT
            elif is_hover and has_puzzle:
                bg, tc = C_BTN_HOVER, C_BTN_TXT
            elif has_puzzle:
                bg, tc = C_BTN, C_BTN_TXT
            else:
                bg, tc = (160, 160, 170), (200, 200, 210)   # greyed out — no puzzle yet
            pygame.draw.rect(self.screen, bg, rect, border_radius=8)
            label_str = f"{s.capitalize()}  {SIZES[s]}×{SIZES[s]}"
            t = f_btn.render(label_str, True, tc)
            self.screen.blit(t, t.get_rect(center=rect.center))
            if not has_puzzle:
                soon = self._font(10).render("soon", True, (230, 230, 240))
                self.screen.blit(soon, soon.get_rect(midbottom=(rect.centerx, rect.bottom - 4)))

        # --- Puzzle number buttons (two rows of 5) ---
        n_cur = SIZES[self.sel_size]
        available = len(PUZZLES.get(n_cur, []))
        pw, ph, pg = 52, 40, 8
        ptw = 5 * pw + 4 * pg
        psx = cx - ptw // 2
        psy = sy + btn_h + 56

        lbl2 = f_label.render("Puzzle", True, (50, 70, 130))
        self.screen.blit(lbl2, lbl2.get_rect(center=(cx, psy - 22)))

        f_check = self._font(11)
        for i in range(10):
            row_i, col_i = divmod(i, 5)
            rect = pygame.Rect(psx + col_i * (pw + pg), psy + row_i * (ph + pg), pw, ph)
            has_puzzle = i < available
            solved     = has_puzzle and self._is_puzzle_solved(self.sel_size, i)
            is_sel     = i == self.sel_puzzle and has_puzzle
            is_hover   = i == self._hover_puzzle and not is_sel and has_puzzle
            if is_sel:
                bg, tc = C_SEL_BG, C_SEL_TXT
            elif is_hover:
                bg, tc = C_BTN_HOVER, C_BTN_TXT
            elif has_puzzle:
                bg, tc = C_BTN, C_BTN_TXT
            else:
                bg, tc = (160, 160, 170), (200, 200, 210)
            pygame.draw.rect(self.screen, bg, rect, border_radius=8)
            t = f_btn.render(str(i + 1), True, tc)
            self.screen.blit(t, t.get_rect(center=rect.center))
            if solved:
                check = f_check.render("\u2713", True, C_STATUS_OK if not is_sel else C_SEL_TXT)
                self.screen.blit(check, check.get_rect(topright=(rect.right - 3, rect.top + 2)))

        # --- Play button ---
        play_rect = pygame.Rect(cx - 90, psy + 2 * (ph + pg) + 20, 180, 52)
        play_bg = C_BTN_HOVER if self._hover_play else C_BTN
        pygame.draw.rect(self.screen, play_bg, play_rect, border_radius=10)
        pt = self._font(20, bold=True).render("▶   Play", True, C_BTN_TXT)
        self.screen.blit(pt, pt.get_rect(center=play_rect.center))

    # ------------------------------------------------------------------
    # Drawing — game
    # ------------------------------------------------------------------

    def _draw_game(self) -> None:
        g = self.grid
        assert g is not None
        w, total_h = self.screen.get_size()
        px, ox, oy = self._grid_layout()
        self.cell_px = px   # keep in sync so external code still works

        f_clue   = self._font(max(12, int(px * 0.40)), bold=True)
        f_header = self._font(16, bold=True)
        f_status = self._font(14)

        # ---- Header ----
        pygame.draw.rect(self.screen, C_HEADER_BG, (0, 0, w, HEADER_H))
        ht = f_header.render(
            f"Field Game  •  {self.sel_size.capitalize()} ({g.size}×{g.size})  •  Puzzle {self.sel_puzzle + 1}",
            True, C_HEADER_TXT,
        )
        self.screen.blit(ht, ht.get_rect(midleft=(14, HEADER_H // 2)))
        esc = self._font(13).render("ESC = menu", True, C_HEADER_DIM)
        self.screen.blit(esc, esc.get_rect(midright=(w - 14, HEADER_H // 2)))

        # ---- Toolbar ----
        pygame.draw.rect(self.screen, (220, 225, 240), (0, HEADER_H, w, TOOLBAR_H))
        pygame.draw.line(
            self.screen, (180, 195, 220),
            (0, HEADER_H + TOOLBAR_H - 1), (w, HEADER_H + TOOLBAR_H - 1), 1,
        )
        undo_rect, bookmark_rect, commit_rect, reset_rect = self._toolbar_rects()

        # Undo button
        active_undo_stack = self.bookmark_undo_stack if self.bookmark_state is not None else self.undo_stack
        if active_undo_stack:
            undo_bg = C_BTN_HOVER if self._hover_undo else C_BTN
            undo_tc = C_BTN_TXT
        else:
            undo_bg = C_BTN_DISABLED
            undo_tc = C_BTN_DISABLED_TXT
        pygame.draw.rect(self.screen, undo_bg, undo_rect, border_radius=6)
        ut = self._font(14).render("⟲  Undo", True, undo_tc)
        self.screen.blit(ut, ut.get_rect(center=undo_rect.center))

        # Bookmark button
        bookmark_active = self.bookmark_state is not None
        if bookmark_active:
            bm_bg = C_SEL_BG
            bm_tc = C_SEL_TXT
        elif self._hover_bookmark:
            bm_bg = C_BTN_HOVER
            bm_tc = C_BTN_TXT
        else:
            bm_bg = C_BTN
            bm_tc = C_BTN_TXT
        pygame.draw.rect(self.screen, bm_bg, bookmark_rect, border_radius=6)
        bm_label = "◆  Restore" if bookmark_active else "◆  Bookmark"
        bt = self._font(14).render(bm_label, True, bm_tc)
        self.screen.blit(bt, bt.get_rect(center=bookmark_rect.center))

        # Commit button — only active in bookmark mode
        if bookmark_active:
            cm_bg = C_BTN_HOVER if self._hover_commit else C_BTN
            cm_tc = C_BTN_TXT
        else:
            cm_bg = C_BTN_DISABLED
            cm_tc = C_BTN_DISABLED_TXT
        pygame.draw.rect(self.screen, cm_bg, commit_rect, border_radius=6)
        ct = self._font(14).render("\u2713  Commit", True, cm_tc)
        self.screen.blit(ct, ct.get_rect(center=commit_rect.center))

        # Reset button — always active
        rs_bg = C_BTN_HOVER if self._hover_reset else C_BTN
        pygame.draw.rect(self.screen, rs_bg, reset_rect, border_radius=6)
        rt = self._font(14).render("\u21ba  Reset", True, C_BTN_TXT)
        self.screen.blit(rt, rt.get_rect(center=reset_rect.center))

        # ---- Grid ----
        in_bookmark = self.bookmark_state is not None
        satisfied = g.satisfied_clues_bookmark() if in_bookmark else g.satisfied_clues()
        for r in range(g.size):
            for c in range(g.size):
                cell = g.cells[r][c]
                rect = pygame.Rect(ox + c * px, oy + r * px, px, px)

                # Fill cell
                pygame.draw.rect(self.screen, CELL_COLORS[cell.color], rect)

                # Locked clue cells get a subtle inset border so the player
                # can see they can't be changed
                if cell.locked:
                    inner = rect.inflate(-6, -6)
                    pygame.draw.rect(self.screen, C_GRID_LINE, inner, 2)

                # Outer grid border
                pygame.draw.rect(self.screen, C_GRID_LINE, rect, 1)

                # Clue number
                if cell.clue is not None:
                    if in_bookmark and (r, c) in satisfied:
                        clue_color = TEXT_BOOKMARK_SATISFIED_COLORS.get(cell.color, TEXT_COLORS[cell.color])
                    elif in_bookmark:
                        clue_color = TEXT_BOOKMARK_COLORS.get(cell.color, TEXT_COLORS[cell.color])
                    elif (r, c) in satisfied:
                        clue_color = TEXT_FADED_COLORS.get(cell.color, TEXT_COLORS[cell.color])
                    else:
                        clue_color = TEXT_COLORS[cell.color]
                    txt = f_clue.render(cell.clue_str(), True, clue_color)
                    self.screen.blit(txt, txt.get_rect(center=rect.center))

        # ---- Status bar ----
        bar_y = oy + g.size * px + 8
        if self.state == "won":
            msg   = "Puzzle solved!  Click or press any key to return to menu."
            color = C_STATUS_OK
        else:
            errors = g.validate()
            if not errors:
                blank = sum(
                    1 for r in range(g.size) for c in range(g.size)
                    if g.cells[r][c].color in (EMPTY, TENTATIVE_GREEN, TENTATIVE_BLUE)
                )
                if blank:
                    msg   = f"{blank} cell{'s' if blank != 1 else ''} remaining — no violations"
                    color = C_STATUS_DIM
                else:
                    msg   = "All cells painted — no violations"
                    color = C_STATUS_OK
            else:
                msg   = errors[0]
                color = C_STATUS_ERR

        st = f_status.render(msg, True, color)
        self.screen.blit(st, (PADDING, bar_y))

        # ---- Win overlay ----
        if self.state == "won":
            overlay = pygame.Surface((w, total_h), pygame.SRCALPHA)
            overlay.fill(C_WIN_OVERLAY)
            self.screen.blit(overlay, (0, 0))

            f_big = self._font(54, bold=True)
            wt    = f_big.render("You Win!", True, (255, 255, 255))
            wr    = wt.get_rect(center=(w // 2, (HEADER_H + HEADER_H + g.size * px) // 2))
            ws    = f_big.render("You Win!", True, (20, 40, 100))
            self.screen.blit(ws, wr.move(3, 4))
            self.screen.blit(wt, wr)

        # ---- Confirm dialog (always on top) ----
        if self._confirm_action is not None:
            self._draw_confirm_dialog()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    game = FieldGame()
    game.run()


if __name__ == "__main__":
    main()
