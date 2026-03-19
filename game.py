"""
Field Game — Pygame implementation
-----------------------------------
A grid-based logic puzzle. Paint every cell Green or Blue so that:
  - Every field's cell count matches its number clue.
  - No two same-colored fields share an edge (diagonal contact is fine).

Controls (in-game):
  Left-click  : cycle cell color  empty → Green → Blue → empty
  ESC         : return to menu

Run:
    pip install pygame
    python game.py
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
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

DIFFICULTIES = ["easy", "medium", "hard"]

MYSTERY_RATIO: dict[str, float] = {
    "easy":   0.0,
    "medium": 0.30,
    "hard":   0.60,
}

# Cell color IDs
EMPTY = 0
GREEN = 1
BLUE  = 2

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

C_BG          = (232, 244, 238)
C_EMPTY       = (255, 255, 255)
C_GREEN       = (0,   168, 107)   # teal-green, close to the reference image
C_BLUE        = (100, 194, 220)   # medium sky-blue
C_GRID_LINE   = (90,  90,  90)
C_TEXT_LIGHT  = (255, 255, 255)   # clue text on colored cells
C_TEXT_DARK   = (40,  40,  40)    # clue text on empty cells

C_HEADER_BG   = (30,  110,  80)
C_HEADER_TXT  = (255, 255, 255)
C_HEADER_DIM  = (160, 220, 190)

C_BTN         = (30,  110,  80)
C_BTN_HOVER   = (20,   90,  65)
C_BTN_TXT     = (255, 255, 255)
C_SEL_BG      = (255, 205,  55)
C_SEL_TXT     = (40,   40,  40)

C_STATUS_OK   = (20,  130,  70)
C_STATUS_ERR  = (190,  50,  50)
C_STATUS_DIM  = (100, 100, 100)

C_WIN_OVERLAY = (0,   168, 107, 70)   # RGBA — needs SRCALPHA surface

CELL_COLORS = {EMPTY: C_EMPTY, GREEN: C_GREEN, BLUE: C_BLUE}
TEXT_COLORS = {EMPTY: C_TEXT_DARK, GREEN: C_TEXT_LIGHT, BLUE: C_TEXT_DARK}

# Layout constants
HEADER_H = 52
STATUS_H  = 36
PADDING   = 18

# ---------------------------------------------------------------------------
# Demo puzzles  (placeholder until the generator is built)
# ---------------------------------------------------------------------------

# Each entry: dict mapping (row, col) → clue value (int or "?")
DEMO_PUZZLES: dict[int, dict[tuple[int, int], int | str]] = {
    5: {
        (0, 1): 3,
        (0, 4): 5,
        (2, 0): 4,
        (2, 3): 5,
        (4, 2): 4,
        (4, 4): 4,
    },
    7: {
        (0, 2): 5,
        (1, 5): 3,
        (3, 0): 7,
        (3, 3): "?",
        (5, 1): 4,
        (5, 5): 6,
        (6, 3): 5,
    },
    10: {
        (0, 3): 6,
        (1, 7): 4,
        (2, 1): 8,
        (3, 5): "?",
        (4, 8): 5,
        (5, 2): 7,
        (6, 6): 9,
        (7, 0): 4,
        (8, 4): "?",
        (9, 8): 6,
    },
}

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Cell:
    row: int
    col: int
    color: int = EMPTY
    clue: Optional[int | str] = None

    def clue_str(self) -> str:
        if self.clue is None:
            return ""
        return str(self.clue)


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
    # Puzzle loading
    # ------------------------------------------------------------------

    def load_puzzle(self) -> None:
        """Load a demo puzzle for the current grid size."""
        clues = DEMO_PUZZLES.get(self.size, {})
        for (r, c), clue in clues.items():
            # Apply mystery ratio for difficulty
            if clue != "?" and self.difficulty != "easy":
                import random
                ratio = MYSTERY_RATIO[self.difficulty]
                if random.random() < ratio:
                    clue = "?"
            self.cells[r][c].clue = clue

    # ------------------------------------------------------------------
    # Player interaction
    # ------------------------------------------------------------------

    def paint_cell(self, row: int, col: int) -> None:
        """Cycle: EMPTY → GREEN → BLUE → EMPTY."""
        cell = self.cells[row][col]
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

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def validate(self) -> list[str]:
        """Return a list of violation strings (empty = no violations)."""
        violations: list[str] = []
        visited: set[tuple[int, int]] = set()

        for r in range(self.size):
            for c in range(self.size):
                cell = self.cells[r][c]
                if cell.color == EMPTY or (r, c) in visited:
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
                                f"clue={x.clue} but size={len(region)}"
                            )

                # Adjacency check — same-color field touching
                for x in region:
                    for nb in self.neighbors(x.row, x.col):
                        if nb.color == cell.color and (nb.row, nb.col) not in region_set:
                            violations.append(
                                f"Same-color fields touch: "
                                f"({x.row},{x.col}) ↔ ({nb.row},{nb.col})"
                            )

        return violations

    def is_solved(self) -> bool:
        all_painted = all(
            self.cells[r][c].color != EMPTY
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
        self.screen = pygame.display.set_mode((620, 520), pygame.RESIZABLE)
        pygame.display.set_caption("Field Game")

        self.state: str = "menu"        # "menu" | "playing" | "won"
        self.grid: Optional[Grid] = None
        self.cell_px: int = 80

        # Menu state
        self.sel_size: str = "small"
        self.sel_diff: str = "easy"

        # Hover tracking
        self._hover_size: Optional[str] = None
        self._hover_diff: Optional[str] = None
        self._hover_play: bool = False

    # ------------------------------------------------------------------
    # Font helpers
    # ------------------------------------------------------------------

    def _font(self, size: int, bold: bool = False) -> pygame.font.Font:
        families = "Segoe UI,Helvetica Neue,Arial,sans-serif"
        return pygame.font.SysFont(families, size, bold=bold)

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------

    def run(self) -> None:
        while True:
            mouse_pos = pygame.mouse.get_pos()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                self._handle_event(event)

            self._update_hover(mouse_pos)
            self.screen.fill(C_BG)

            if self.state == "menu":
                self._draw_menu(mouse_pos)
            else:
                self._draw_game()

            pygame.display.flip()
            self.clock.tick(60)

    # ------------------------------------------------------------------
    # Event handling
    # ------------------------------------------------------------------

    def _handle_event(self, event: pygame.event.Event) -> None:
        if self.state == "menu":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._menu_click(event.pos)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                self._start_game()

        elif self.state == "playing":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._game_click(event.pos)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.state = "menu"
                self._resize(620, 520)

        elif self.state == "won":
            if event.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN):
                self.state = "menu"
                self._resize(620, 520)

    def _update_hover(self, pos: tuple[int, int]) -> None:
        if self.state != "menu":
            return
        w, h = self.screen.get_size()
        cx = w // 2
        btn_w, btn_h, gap = 120, 46, 12

        sizes = list(SIZES.keys())
        tw = len(sizes) * btn_w + (len(sizes) - 1) * gap
        sx = cx - tw // 2
        sy = h // 2 - 80
        self._hover_size = None
        for i, s in enumerate(sizes):
            r = pygame.Rect(sx + i * (btn_w + gap), sy, btn_w, btn_h)
            if r.collidepoint(pos):
                self._hover_size = s

        diffs = DIFFICULTIES
        tw2 = len(diffs) * btn_w + (len(diffs) - 1) * gap
        sx2 = cx - tw2 // 2
        sy2 = sy + btn_h + 56
        self._hover_diff = None
        for i, d in enumerate(diffs):
            r = pygame.Rect(sx2 + i * (btn_w + gap), sy2, btn_w, btn_h)
            if r.collidepoint(pos):
                self._hover_diff = d

        play_rect = pygame.Rect(cx - 90, sy2 + btn_h + 44, 180, 52)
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
        sy = h // 2 - 80
        for i, s in enumerate(sizes):
            r = pygame.Rect(sx + i * (btn_w + gap), sy, btn_w, btn_h)
            if r.collidepoint(pos):
                self.sel_size = s

        diffs = DIFFICULTIES
        tw2 = len(diffs) * btn_w + (len(diffs) - 1) * gap
        sx2 = cx - tw2 // 2
        sy2 = sy + btn_h + 56
        for i, d in enumerate(diffs):
            r = pygame.Rect(sx2 + i * (btn_w + gap), sy2, btn_w, btn_h)
            if r.collidepoint(pos):
                self.sel_diff = d

        play_rect = pygame.Rect(cx - 90, sy2 + btn_h + 44, 180, 52)
        if play_rect.collidepoint(pos):
            self._start_game()

    def _start_game(self) -> None:
        n = SIZES[self.sel_size]
        self.grid = Grid(size=n, difficulty=self.sel_diff)
        self.grid.load_puzzle()
        self.cell_px = max(48, min(88, 500 // n))
        grid_px = n * self.cell_px
        w = grid_px + PADDING * 2
        h = grid_px + HEADER_H + STATUS_H + PADDING * 2
        self._resize(w, h)
        self.state = "playing"

    def _resize(self, w: int, h: int) -> None:
        self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)

    # ------------------------------------------------------------------
    # Game click
    # ------------------------------------------------------------------

    def _game_click(self, pos: tuple[int, int]) -> None:
        mx, my = pos
        ox = PADDING
        oy = HEADER_H + PADDING
        col = (mx - ox) // self.cell_px
        row = (my - oy) // self.cell_px
        if self.grid and 0 <= row < self.grid.size and 0 <= col < self.grid.size:
            self.grid.paint_cell(row, col)
            if self.grid.is_solved():
                self.state = "won"

    # ------------------------------------------------------------------
    # Drawing — menu
    # ------------------------------------------------------------------

    def _draw_menu(self, mouse_pos: tuple[int, int]) -> None:
        w, h = self.screen.get_size()
        cx = w // 2

        f_title = self._font(40, bold=True)
        f_sub   = self._font(15)
        f_label = self._font(16, bold=True)
        f_btn   = self._font(16)

        # Title
        title_surf = f_title.render("FIELD GAME", True, C_HEADER_BG)
        self.screen.blit(title_surf, title_surf.get_rect(center=(cx, h // 2 - 180)))

        sub_surf = f_sub.render(
            "Paint every cell Green or Blue  •  match all field sizes  •  no same-color edges",
            True, (90, 110, 100),
        )
        self.screen.blit(sub_surf, sub_surf.get_rect(center=(cx, h // 2 - 138)))

        # Divider
        pygame.draw.line(self.screen, (180, 210, 195), (cx - 200, h // 2 - 112), (cx + 200, h // 2 - 112), 1)

        btn_w, btn_h, gap = 120, 46, 12

        # --- Size buttons ---
        sizes = list(SIZES.keys())
        tw = len(sizes) * btn_w + (len(sizes) - 1) * gap
        sx = cx - tw // 2
        sy = h // 2 - 80

        lbl = f_label.render("Grid Size", True, (60, 80, 70))
        self.screen.blit(lbl, lbl.get_rect(center=(cx, sy - 22)))

        for i, s in enumerate(sizes):
            rect = pygame.Rect(sx + i * (btn_w + gap), sy, btn_w, btn_h)
            is_sel   = s == self.sel_size
            is_hover = s == self._hover_size and not is_sel
            if is_sel:
                bg, tc = C_SEL_BG, C_SEL_TXT
            elif is_hover:
                bg, tc = C_BTN_HOVER, C_BTN_TXT
            else:
                bg, tc = C_BTN, C_BTN_TXT
            pygame.draw.rect(self.screen, bg, rect, border_radius=8)
            label_str = f"{s.capitalize()}  {SIZES[s]}×{SIZES[s]}"
            t = f_btn.render(label_str, True, tc)
            self.screen.blit(t, t.get_rect(center=rect.center))

        # --- Difficulty buttons ---
        diffs = DIFFICULTIES
        tw2 = len(diffs) * btn_w + (len(diffs) - 1) * gap
        sx2 = cx - tw2 // 2
        sy2 = sy + btn_h + 56

        lbl2 = f_label.render("Difficulty", True, (60, 80, 70))
        self.screen.blit(lbl2, lbl2.get_rect(center=(cx, sy2 - 22)))

        for i, d in enumerate(diffs):
            rect = pygame.Rect(sx2 + i * (btn_w + gap), sy2, btn_w, btn_h)
            is_sel   = d == self.sel_diff
            is_hover = d == self._hover_diff and not is_sel
            if is_sel:
                bg, tc = C_SEL_BG, C_SEL_TXT
            elif is_hover:
                bg, tc = C_BTN_HOVER, C_BTN_TXT
            else:
                bg, tc = C_BTN, C_BTN_TXT
            pygame.draw.rect(self.screen, bg, rect, border_radius=8)
            t = f_btn.render(d.capitalize(), True, tc)
            self.screen.blit(t, t.get_rect(center=rect.center))

        # --- Play button ---
        play_rect = pygame.Rect(cx - 90, sy2 + btn_h + 44, 180, 52)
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
        ox = PADDING
        oy = HEADER_H + PADDING
        px = self.cell_px
        w, total_h = self.screen.get_size()

        f_clue   = self._font(max(12, int(px * 0.40)), bold=True)
        f_header = self._font(16, bold=True)
        f_status = self._font(14)

        # ---- Header ----
        pygame.draw.rect(self.screen, C_HEADER_BG, (0, 0, w, HEADER_H))
        ht = f_header.render(
            f"Field Game  •  {self.sel_size.capitalize()} ({g.size}×{g.size})  •  {self.sel_diff.capitalize()}",
            True, C_HEADER_TXT,
        )
        self.screen.blit(ht, ht.get_rect(midleft=(14, HEADER_H // 2)))
        esc = self._font(13).render("ESC = menu", True, C_HEADER_DIM)
        self.screen.blit(esc, esc.get_rect(midright=(w - 14, HEADER_H // 2)))

        # ---- Grid ----
        for r in range(g.size):
            for c in range(g.size):
                cell = g.cells[r][c]
                rect = pygame.Rect(ox + c * px, oy + r * px, px, px)

                # Fill
                pygame.draw.rect(self.screen, CELL_COLORS[cell.color], rect)

                # Subtle inner highlight on colored cells
                if cell.color != EMPTY:
                    pygame.draw.rect(self.screen, (*CELL_COLORS[cell.color][:3],), rect)

                # Grid border
                pygame.draw.rect(self.screen, C_GRID_LINE, rect, 1)

                # Clue number
                if cell.clue is not None:
                    txt = f_clue.render(cell.clue_str(), True, TEXT_COLORS[cell.color])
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
                    if g.cells[r][c].color == EMPTY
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
            # Drop shadow
            ws = f_big.render("You Win!", True, (0, 70, 45))
            self.screen.blit(ws, wr.move(3, 4))
            self.screen.blit(wt, wr)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    game = FieldGame()
    game.run()


if __name__ == "__main__":
    main()
