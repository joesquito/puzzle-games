"""
Field Game — Pygame implementation
-----------------------------------
A grid-based logic puzzle. Paint every cell Sand or Plum so that:
  - Every field's cell count matches its number clue.
  - No two same-colored fields share an edge (diagonal contact is fine).

Controls (in-game):
  Left-click  : cycle unlocked cell  empty → Green → Blue → empty
  U / B       : undo / bookmark
  ESC         : return to menu
  R           : play a solved puzzle again

Puzzles come from puzzles.json (see generate_puzzles.py).

Run:
    pip install -r requirements.txt
    python game.py
"""

from __future__ import annotations

import json
import math
import os
import sys
import tempfile
import time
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
# The two paint colours are called GREEN and BLUE in the code; players see sand and plum.
C_GREEN            = (220, 199, 150)   # sand
C_BLUE             = (138, 111, 153)   # plum
C_TENTATIVE_GREEN  = (239, 229, 203)   # bookmark mode — pale sand
C_TENTATIVE_BLUE   = (203, 188, 211)   # bookmark mode — pale plum
C_GRID_LINE   = (100, 110, 120)        # cool gray
C_TEXT_LIGHT  = (255, 248, 235)        # clue text on colored cells
C_TEXT_DARK   = (35,   45,  60)        # clue text on empty/light cells
C_TEXT_ON_GREEN = (58,  48,  36)       # clue text on sand
C_TEXT_ON_BLUE  = (247, 242, 248)      # clue text on plum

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

C_WIN_OVERLAY = (220, 199, 150, 70)    # RGBA — needs SRCALPHA surface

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
    GREEN:           C_TEXT_ON_GREEN,
    BLUE:            C_TEXT_ON_BLUE,
    TENTATIVE_GREEN: C_TEXT_DARK,
    TENTATIVE_BLUE:  C_TEXT_DARK,
}
# Faded clue text — used when the region size exactly matches the clue value
TEXT_FADED_COLORS = {
    GREEN: (155, 139, 104),   # clue text blended 60% into sand
    BLUE:  (182, 163, 191),   # clue text blended 60% into plum
}
# Bookmark-mode clue text — dimmed to match the tentative / exploratory feel
TEXT_BOOKMARK_COLORS = {
    GREEN: (139, 124,  93),   # clue text blended 50% into sand
    BLUE:  (192, 176, 200),   # clue text blended 50% into plum
}
# Bookmark-mode clue text when region is satisfied (solid + tentative cells counted)
# 80% blend into the cell background — barely visible, signals "done" exploratorily
TEXT_BOOKMARK_SATISFIED_COLORS = {
    GREEN: (188, 169, 127),   # clue text blended 80% into sand
    BLUE:  (160, 137, 172),   # clue text blended 80% into plum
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


def _read_json(path: Path) -> dict:
    """Read a JSON save file.  A missing file is empty; a corrupt one is moved
    aside (not overwritten) so no progress is silently thrown away."""
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return {}
    except (json.JSONDecodeError, UnicodeDecodeError):
        try:
            path.replace(path.with_name(f"{path.name}.corrupt-{int(time.time())}"))
        except OSError:
            pass
        return {}
    except OSError:
        return {}


def _pack(snap: list[list[int]]) -> str:
    """Board snapshot -> compact string, one digit per cell (colours are 0-4)."""
    return "".join(str(v) for row in snap for v in row)


def _unpack(snap, n: int) -> list[list[int]]:
    """Inverse of _pack; also accepts the older nested-list format."""
    if isinstance(snap, list):
        return snap
    return [[int(snap[r * n + c]) for c in range(n)] for r in range(n)]


def _write_json(path: Path, data: dict) -> None:
    """Write atomically: a crash mid-write leaves the old file intact."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise

def draw_cycle_arrow(surface, center: tuple[int, int], radius: int,
                     color, counterclockwise: bool = True) -> None:
    """Draw a circular arrow icon (undo / reset) with shapes, not a font
    glyph, so it looks the same whatever fonts the computer has."""
    cx, cy = center
    # A 270-degree arc with the gap at the top right; the arrowhead sits at
    # one end of the gap.  Angles are maths-style (counter-clockwise, y up).
    start, stop = math.radians(90), math.radians(360)
    steps = 24
    pts = [
        (cx + radius * math.cos(a), cy - radius * math.sin(a))
        for a in (start + (stop - start) * k / steps for k in range(steps + 1))
    ]
    pygame.draw.lines(surface, color, False, pts, 2)
    end = stop if counterclockwise else start
    px, py = cx + radius * math.cos(end), cy - radius * math.sin(end)
    # Direction of travel at the tip, in screen coordinates (y down).
    sign = 1 if counterclockwise else -1
    tx, ty = -math.sin(end) * sign, -math.cos(end) * sign
    nx, ny = -ty, tx
    h = radius * 0.8          # arrowhead length
    w = radius * 0.55         # half its width
    pygame.draw.polygon(surface, color, [
        (px + tx * h * 0.6, py + ty * h * 0.6),
        (px - tx * h * 0.4 + nx * w, py - ty * h * 0.4 + ny * w),
        (px - tx * h * 0.4 - nx * w, py - ty * h * 0.4 - ny * w),
    ])


def blit_icon_label(surface, font, rect, text: str, color,
                    counterclockwise: bool) -> None:
    """Draw a cycle-arrow icon followed by *text*, centred in *rect*."""
    label = font.render(text, True, color)
    r = max(5, round(label.get_height() * 0.36))
    gap = 8
    total = 2 * r + gap + label.get_width()
    x = rect.centerx - total // 2
    draw_cycle_arrow(surface, (x + r, rect.centery), r, color, counterclockwise)
    surface.blit(label, label.get_rect(midleft=(x + 2 * r + gap, rect.centery)))


# ---------------------------------------------------------------------------
# Puzzle bank
# ---------------------------------------------------------------------------
# puzzles.json is built offline by generate_puzzles.py.  Every puzzle in it
# was solved by forced moves alone, so each has exactly one solution.

PUZZLE_FILE = Path(__file__).with_name("puzzles.json")


def _load_puzzles() -> tuple[int, dict[int, list], dict[int, list[str]]]:
    """Return (bank_version, {n: [clue dict, ...]}, {n: [difficulty, ...]})."""
    raw = json.loads(PUZZLE_FILE.read_text())
    puzzles, difficulty = {}, {}
    for n_str, plist in raw["puzzles"].items():
        n = int(n_str)
        puzzles[n] = [
            {(r, c): (size, color) for r, c, size, color in p["clues"]}
            for p in plist
        ]
        difficulty[n] = [p["difficulty"] for p in plist]
    return raw["version"], puzzles, difficulty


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
        """Return the rule breaks that are already certain (empty = none).

        An unfinished field is not an error: a field is only reported if it
        is already too big, holds two numbers, or is walled off (no unpainted
        neighbour left) at the wrong size or with no number.  Tentative cells
        (bookmark mode) count as unpainted.  Once every cell is painted every
        field is walled off, so this also enforces "exactly one number per
        field, at exactly that size".  Positions are 1-based for players.
        """
        unpainted = (EMPTY, TENTATIVE_GREEN, TENTATIVE_BLUE)
        problems: list[str] = []
        visited: set[tuple[int, int]] = set()

        for r in range(self.size):
            for c in range(self.size):
                cell = self.cells[r][c]
                if cell.color in unpainted or (r, c) in visited:
                    continue
                region = self.flood_fill(r, c, cell.color)
                visited.update((x.row, x.col) for x in region)
                size = len(region)
                clued = [x for x in region if x.clue is not None]
                closed = not any(
                    nb.color in unpainted
                    for x in region for nb in self.neighbors(x.row, x.col)
                )
                first = min(region, key=lambda x: (x.row, x.col))
                where = clued[0] if clued else first
                at = f"(row {where.row + 1}, column {where.col + 1})"

                if len(clued) > 1:
                    nums = " and ".join(x.clue_str() for x in clued)
                    problems.append(f"One field holds two numbers ({nums}) {at}")
                    continue
                clue = clued[0].clue if clued else None
                if isinstance(clue, int) and size > clue:
                    problems.append(f"The {clue} field is too big: {size} cells {at}")
                elif closed and clue is None:
                    problems.append(f"A field with no number is walled off {at}")
                elif closed and isinstance(clue, int) and size != clue:
                    problems.append(f"The {clue} field is walled off at {size} cells {at}")
        return problems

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

        self.state: str = "menu"         # "menu" | "playing" | "won"

        self.bank_version, self.puzzles, self.difficulty = _load_puzzles()
        self._fonts: dict[tuple[int, bool], pygame.font.Font] = {}
        self.grid: Optional[Grid] = None
        self._grid_key: Optional[str] = None   # save key of the open puzzle
        self._status_cache: Optional[tuple] = None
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
        # SysFont looks the font up and loads it from disk, so build each
        # size once instead of on every frame.
        key = (size, bold)
        font = self._fonts.get(key)
        if font is None:
            families = "Segoe UI,Helvetica Neue,Arial,sans-serif"
            font = self._fonts[key] = pygame.font.SysFont(families, size, bold=bold)
        return font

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

    def _puzzle_key(self, size_name: str, puzzle_idx: int) -> str:
        # Keyed on the bank version so progress from an older puzzle bank is
        # never painted onto a different puzzle with the same number.
        return f"v{self.bank_version}:{size_name}:{puzzle_idx}"

    def _load_all_saves(self) -> dict:
        return _read_json(SAVE_FILE)

    def _save_state(self) -> None:
        """Persist the open puzzle's state to disk."""
        if self.grid is None or self._grid_key is None:
            return
        key = self._grid_key
        saves = self._load_all_saves()

        # Extract only unlocked cell colors (locked cells are fixed by the puzzle)
        colors = [
            [cell.color for cell in row]
            for row in self.grid.cells
        ]
        solved = self.state == "won"
        entry: dict = {
            "colors": colors,
            "solved": solved,
            # Kept after "Play again" so the menu tick survives a replay.
            "ever_solved": solved or saves.get(key, {}).get("ever_solved", False),
            # Board snapshots are stored as digit strings ("0120..."), about
            # a third of the size of nested JSON lists.
            "undo_stack": [_pack(snap) for snap in self.undo_stack],
            "bookmark_state": (_pack(self.bookmark_state)
                               if self.bookmark_state is not None else None),
            "bookmark_undo_stack": [list(e) for e in self.bookmark_undo_stack],
        }
        saves[key] = entry
        try:
            _write_json(SAVE_FILE, saves)
        except OSError:
            pass

    def _load_state(self) -> bool:
        """Restore saved state for the current puzzle. Returns True if loaded."""
        if self.grid is None:
            return False
        saves = self._load_all_saves()
        entry = saves.get(self._grid_key)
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

        n = self.grid.size
        self.undo_stack = [_unpack(snap, n) for snap in entry.get("undo_stack", [])]
        bm = entry.get("bookmark_state")
        self.bookmark_state = _unpack(bm, n) if bm is not None else None
        self.bookmark_undo_stack = [
            tuple(e) for e in entry.get("bookmark_undo_stack", [])
        ]

        if entry.get("solved"):
            self.state = "won"
        return True

    def _is_puzzle_solved(self, size_name: str, puzzle_idx: int) -> bool:
        """Check if a puzzle was previously completed, from cached save data."""
        entry = self._solved_cache.get(self._puzzle_key(size_name, puzzle_idx))
        return bool(entry and (entry.get("solved") or entry.get("ever_solved")))

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------

    def run(self) -> None:
        # Nothing on screen animates, so only redraw after an event (a click,
        # key, mouse move, resize, or the window being uncovered).  Idle, the
        # game sleeps instead of drawing the same frame 60 times a second.
        redraw = True
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._save_state()
                    pygame.quit()
                    sys.exit()
                self._handle_event(event)
                redraw = True

            if redraw:
                mouse_pos = pygame.mouse.get_pos()
                self._update_hover(mouse_pos)
                self.screen.fill(C_BG)
                if self.state == "menu":
                    self._draw_menu(mouse_pos)
                else:
                    self._draw_game()
                pygame.display.flip()
                redraw = False
            self.clock.tick(60)

    # ------------------------------------------------------------------
    # Event handling
    # ------------------------------------------------------------------

    def _handle_event(self, event: pygame.event.Event) -> None:
        # User-initiated window resize (dragging the window edge).  The
        # window is never recreated on state changes (that ate the first
        # click on some window managers); layout adapts to its size instead.
        if event.type == pygame.VIDEORESIZE:
            self.screen = pygame.display.set_mode(
                (event.w, event.h), pygame.RESIZABLE
            )
            return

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
                elif event.key == pygame.K_u:
                    self.undo()
                elif event.key == pygame.K_b:
                    self.toggle_bookmark()

        elif self.state == "won":
            # R or the Reset button replays the puzzle; anything else
            # returns to the menu.
            replay = (
                (event.type == pygame.KEYDOWN and event.key == pygame.K_r)
                or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                    and self._toolbar_rects()[3].collidepoint(event.pos))
            )
            if replay:
                self._do_reset()
                self.state = "playing"
                self._save_state()
            elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN):
                self._save_state()
                self._solved_cache = self._load_all_saves()
                self.state = "menu"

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
        layout = self._menu_layout()
        self._hover_size = next(
            (name for name, r in layout["sizes"].items() if r.collidepoint(pos)), None)
        self._hover_puzzle = next(
            (i for i, r in enumerate(layout["puzzles"]) if r.collidepoint(pos)), None)
        self._hover_play = layout["play"].collidepoint(pos)

    # ------------------------------------------------------------------
    # Menu
    # ------------------------------------------------------------------

    def _menu_layout(self) -> dict:
        """Button rectangles for the menu, shared by drawing, hover and clicks."""
        w, h = self.screen.get_size()
        cx = w // 2
        mid = h // 2 - 40   # content sits slightly above dead centre
        btn_w, btn_h, gap = 120, 46, 12
        sizes = list(SIZES.keys())
        sx = cx - (len(sizes) * btn_w + (len(sizes) - 1) * gap) // 2
        sy = mid - 80
        pw, ph, pg = 56, 46, 8          # puzzle buttons: rows of 5
        count = max(len(v) for v in self.puzzles.values())
        rows = -(-count // 5)
        psx = cx - (5 * pw + 4 * pg) // 2
        psy = sy + btn_h + 56
        return {
            "cx": cx, "mid": mid, "size_y": sy, "puzzle_y": psy,
            "sizes": {s: pygame.Rect(sx + i * (btn_w + gap), sy, btn_w, btn_h)
                      for i, s in enumerate(sizes)},
            "puzzles": [pygame.Rect(psx + (i % 5) * (pw + pg),
                                    psy + (i // 5) * (ph + pg), pw, ph)
                        for i in range(count)],
            "play": pygame.Rect(cx - 90, psy + rows * (ph + pg) + 20, 180, 52),
        }

    def _menu_click(self, pos: tuple[int, int]) -> None:
        layout = self._menu_layout()
        for name, r in layout["sizes"].items():
            if r.collidepoint(pos):
                self.sel_size = name
        available = len(self.puzzles.get(SIZES[self.sel_size], []))
        for i, r in enumerate(layout["puzzles"]):
            if r.collidepoint(pos) and i < available:
                self.sel_puzzle = i
        if layout["play"].collidepoint(pos):
            self._start_game()

    def _start_game(self) -> None:
        n = SIZES[self.sel_size]
        puzzles = self.puzzles.get(n, [])
        if not puzzles or self.sel_puzzle >= len(puzzles):
            return
        self.grid = Grid(size=n)
        self.grid.load_puzzle(puzzles[self.sel_puzzle])
        self._grid_key = self._puzzle_key(self.sel_size, self.sel_puzzle)
        self.undo_stack = []
        self.bookmark_undo_stack = []
        self.bookmark_state = None
        self._confirm_action = None
        self._last_paint_cell = None
        # Restore saved progress (or solved state) if available
        self._load_state()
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

    # Drawing — menu
    # ------------------------------------------------------------------

    def _draw_menu(self, mouse_pos: tuple[int, int]) -> None:
        layout = self._menu_layout()
        cx, mid = layout["cx"], layout["mid"]

        f_title = self._font(40, bold=True)
        f_sub   = self._font(15)
        f_label = self._font(16, bold=True)
        f_btn   = self._font(16)

        # Title
        title_surf = f_title.render("FIELD GAME", True, C_HEADER_BG)
        self.screen.blit(title_surf, title_surf.get_rect(center=(cx, mid - 180)))

        sub_surf = f_sub.render(
            "Paint every cell Sand or Plum  •  match all field sizes  •  no same-color edges",
            True, (80, 90, 120),
        )
        self.screen.blit(sub_surf, sub_surf.get_rect(center=(cx, mid - 138)))

        # Divider
        pygame.draw.line(
            self.screen, (180, 195, 220),
            (cx - 200, mid - 112), (cx + 200, mid - 112), 1,
        )

        # --- Size buttons ---
        sy = layout["size_y"]

        lbl = f_label.render("Grid Size", True, (50, 70, 130))
        self.screen.blit(lbl, lbl.get_rect(center=(cx, sy - 22)))

        for s, rect in layout["sizes"].items():
            has_puzzle = bool(self.puzzles.get(SIZES[s]))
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
        available = len(self.puzzles.get(n_cur, []))
        psy = layout["puzzle_y"]

        lbl2 = f_label.render("Puzzle", True, (50, 70, 130))
        self.screen.blit(lbl2, lbl2.get_rect(center=(cx, psy - 22)))

        f_check = self._font(11)
        f_diff  = self._font(10)
        for i, rect in enumerate(layout["puzzles"]):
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
            self.screen.blit(t, t.get_rect(center=(rect.centerx, rect.centery - 5)))
            if has_puzzle:
                level = self.difficulty[n_cur][i]
                d = f_diff.render(level, True, tc)
                self.screen.blit(d, d.get_rect(midbottom=(rect.centerx, rect.bottom - 3)))
            if solved:
                check = f_check.render("\u2713", True, C_STATUS_OK if not is_sel else C_SEL_TXT)
                self.screen.blit(check, check.get_rect(topright=(rect.right - 3, rect.top + 2)))

        # --- Play button ---
        play_rect = layout["play"]
        play_bg = C_BTN_HOVER if self._hover_play else C_BTN
        pygame.draw.rect(self.screen, play_bg, play_rect, border_radius=10)
        pt = self._font(20, bold=True).render("▶   Play", True, C_BTN_TXT)
        self.screen.blit(pt, pt.get_rect(center=play_rect.center))

    # ------------------------------------------------------------------
    # Drawing — game
    # ------------------------------------------------------------------

    def _status_line(self, g: Grid) -> tuple[str, tuple[int, int, int]]:
        """Status text for the board, recomputed only when the board changes."""
        key = tuple(cell.color for row in g.cells for cell in row)
        if self._status_cache is not None and self._status_cache[0] == key:
            return self._status_cache[1]
        problems = g.validate()
        if problems:
            result = (problems[0], C_STATUS_ERR)
        else:
            blank = sum(
                1 for row in g.cells for cell in row
                if cell.color in (EMPTY, TENTATIVE_GREEN, TENTATIVE_BLUE)
            )
            result = (f"{blank} cell{'s' if blank != 1 else ''} left to paint", C_STATUS_DIM)
        self._status_cache = (key, result)
        return result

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
            f"Field Game  •  {self.sel_size.capitalize()} ({g.size}×{g.size})"
            f"  •  Puzzle {self.sel_puzzle + 1} ({self.difficulty[g.size][self.sel_puzzle]})",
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
        blit_icon_label(self.screen, self._font(14), undo_rect, "Undo", undo_tc,
                        counterclockwise=True)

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
        blit_icon_label(self.screen, self._font(14), reset_rect, "Reset", C_BTN_TXT,
                        counterclockwise=True)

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
            msg   = "Solved!  R or Reset: play again  •  any other key or click: menu"
            color = C_STATUS_OK
        else:
            msg, color = self._status_line(g)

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
