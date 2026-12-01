"""
Pygame desktop interface for the grid puzzle game.

Controls:
  Left-click      – cycle cell state: neutral → eliminated → circled → neutral
  [ / ]           – previous / next puzzle
  D               – cycle difficulty filter: Any → Easy → Medium → Hard → Any
  R               – reset current puzzle
  6 / 8           – switch to 6×6 / 8×8 board (resets to puzzle 1)
  Escape          – quit
"""
import math
import sys
import pygame
from puzzle.models import CellState, GameState
from puzzle.boards import get_board, list_puzzles
import state_store as store

# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
CELL_SIZE    = 70
MARGIN_LEFT  = 90    # left margin: row labels
COL_LABEL_H  = 50    # top margin between control panel and grid: col labels
PAD_RIGHT    = 80    # right margin: breathing room + button overflow space
BTN_H        = 28    # button height
CTRL_ROW1_Y  = 8     # y of size + difficulty row
CTRL_ROW2_Y  = 44    # y of prev / label / next / reset row
CTRL_H       = 80    # total height of control panel
MARGIN_TOP   = CTRL_H + COL_LABEL_H   # total y offset to grid top
HINT_H       = 58    # bottom hint area (two lines + spacing)

FONT_SIZE       = 26
SMALL_FONT_SIZE = 16
TINY_FONT_SIZE  = 13

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
BG_COLOR             = (245, 245, 240)
GRID_COLOR           = (200, 200, 195)
REGION_BORDER_COLOR  = (50, 50, 50)
CELL_NEUTRAL_BG      = (255, 255, 255)
CELL_ELIM_BG         = (210, 210, 210)
CELL_CIRCLE_BG       = (210, 235, 255)
TEXT_COLOR           = (30, 30, 30)
ELIM_TEXT_COLOR      = (160, 160, 160)
CIRCLE_COLOR         = (40, 100, 200)
TARGET_COLOR         = (60, 60, 60)
SUM_OK_COLOR         = (30, 150, 30)
SUM_OVER_COLOR       = (200, 30, 30)
SUM_PENDING_COLOR    = (100, 100, 200)
WIN_OVERLAY_COLOR    = (50, 180, 50, 180)
REGION_LABEL_COLOR   = (180, 60, 20)

BTN_BG           = (220, 220, 215)
BTN_ACTIVE_BG    = (70, 120, 200)
BTN_DISABLED_BG  = (235, 235, 230)
BTN_TEXT_COL     = (30, 30, 30)
BTN_ACTIVE_TEXT  = (255, 255, 255)
BTN_DISABLED_TEXT = (180, 180, 180)
BTN_BORDER       = (175, 175, 170)

DIFF_FILTERS = [None, "easy", "medium", "hard"]   # None = Any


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
# Button widget
# ---------------------------------------------------------------------------

def _draw_btn(screen, font, rect, label, *, active=False, disabled=False,
              icon=False):
    if disabled:
        bg, fg, border = BTN_DISABLED_BG, BTN_DISABLED_TEXT, BTN_BORDER
    elif active:
        bg, fg, border = BTN_ACTIVE_BG, BTN_ACTIVE_TEXT, BTN_ACTIVE_BG
    else:
        bg, fg, border = BTN_BG, BTN_TEXT_COL, BTN_BORDER
    pygame.draw.rect(screen, bg, rect, border_radius=5)
    pygame.draw.rect(screen, border, rect, 1, border_radius=5)
    if icon:
        blit_icon_label(screen, font, rect, label, fg, counterclockwise=True)
    else:
        surf = font.render(label, True, fg)
        screen.blit(surf, surf.get_rect(center=rect.center))
    return rect


# ---------------------------------------------------------------------------
# Control panel (drawn above grid each frame; returns rects for hit-testing)
# ---------------------------------------------------------------------------

def _avail_diffs(size: int) -> set:
    """Return the set of difficulty strings that have at least one puzzle."""
    try:
        from puzzle.puzzle_catalog import CATALOG  # noqa: PLC0415
        return {e["difficulty"] for e in CATALOG.get(size, [])}
    except Exception:
        return {"easy"}


def draw_controls(screen, small_font, grid_x, ctrl_w,
                  current_size, diff_filter, filtered_pos, total, difficulty,
                  avail_diffs, solved=False):
    """
    grid_x  – left edge of the usable control area (= MARGIN_LEFT)
    ctrl_w  – total usable width (grid width + most of PAD_RIGHT)
    """
    rects = {}
    GAP = 8   # slightly more air between buttons

    # ── Row 1: size buttons (left) + difficulty buttons (right) ──────────
    y1 = CTRL_ROW1_Y

    # Size
    bw = 54
    rects["btn_6"] = _draw_btn(screen, small_font,
        pygame.Rect(grid_x, y1, bw, BTN_H), "6×6", active=(current_size == 6))
    rects["btn_8"] = _draw_btn(screen, small_font,
        pygame.Rect(grid_x + bw + GAP, y1, bw, BTN_H), "8×8",
        active=(current_size == 8))

    # Difficulty (right-aligned to control area) — Any / Easy / Medium / Hard
    dw = 68   # wide enough for "Medium" at 16 px
    dx = grid_x + ctrl_w - 4 * dw - 3 * GAP
    rects["btn_any"] = _draw_btn(screen, small_font,
        pygame.Rect(dx, y1, dw, BTN_H), "Any",
        active=(diff_filter is None))
    rects["btn_easy"] = _draw_btn(screen, small_font,
        pygame.Rect(dx + (dw + GAP), y1, dw, BTN_H), "Easy",
        active=(diff_filter == "easy"),
        disabled=("easy" not in avail_diffs))
    rects["btn_medium"] = _draw_btn(screen, small_font,
        pygame.Rect(dx + 2 * (dw + GAP), y1, dw, BTN_H), "Medium",
        active=(diff_filter == "medium"),
        disabled=("medium" not in avail_diffs))
    rects["btn_hard"] = _draw_btn(screen, small_font,
        pygame.Rect(dx + 3 * (dw + GAP), y1, dw, BTN_H), "Hard",
        active=(diff_filter == "hard"),
        disabled=("hard" not in avail_diffs))

    # ── Row 2: ← Prev | centred label | Next → | Reset ─────────────────
    y2 = CTRL_ROW2_Y
    nw = 76   # nav button width
    rw = 76   # reset button width

    rects["btn_prev"] = _draw_btn(screen, small_font,
        pygame.Rect(grid_x, y2, nw, BTN_H), "← Prev",
        disabled=(filtered_pos == 0))
    rects["btn_next"] = _draw_btn(screen, small_font,
        pygame.Rect(grid_x + ctrl_w - rw - GAP - nw, y2, nw, BTN_H), "Next →",
        disabled=(filtered_pos == total - 1))
    rects["btn_reset"] = _draw_btn(screen, small_font,
        pygame.Rect(grid_x + ctrl_w - rw, y2, rw, BTN_H), "Reset", icon=True)

    # Centre label between Prev and Next
    prev_right = grid_x + nw + GAP
    next_left  = grid_x + ctrl_w - rw - GAP - nw
    label_cx   = (prev_right + next_left) // 2
    badge = difficulty + (" ✓" if solved else "")
    lbl = small_font.render(
        f"Puzzle {filtered_pos + 1} of {total}   [{badge}]", True, TARGET_COLOR)
    screen.blit(lbl, lbl.get_rect(center=(label_cx, y2 + BTN_H // 2)))

    return rects


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def cell_rect(row: int, col: int) -> pygame.Rect:
    return pygame.Rect(
        MARGIN_LEFT + col * CELL_SIZE,
        MARGIN_TOP  + row * CELL_SIZE,
        CELL_SIZE, CELL_SIZE)


def get_cell_from_pos(pos, size):
    x, y = pos
    col = (x - MARGIN_LEFT) // CELL_SIZE
    row = (y - MARGIN_TOP)  // CELL_SIZE
    if 0 <= row < size and 0 <= col < size and x >= MARGIN_LEFT and y >= MARGIN_TOP:
        return row, col
    return None


def get_region_border_segments(region, board_size):
    cell_set = set(region.cells)
    segments = []
    for (r, c) in region.cells:
        x = MARGIN_LEFT + c * CELL_SIZE
        y = MARGIN_TOP  + r * CELL_SIZE
        if (r - 1, c) not in cell_set:
            segments.append(((x, y), (x + CELL_SIZE, y)))
        if (r + 1, c) not in cell_set:
            segments.append(((x, y + CELL_SIZE), (x + CELL_SIZE, y + CELL_SIZE)))
        if (r, c - 1) not in cell_set:
            segments.append(((x, y), (x, y + CELL_SIZE)))
        if (r, c + 1) not in cell_set:
            segments.append(((x + CELL_SIZE, y), (x + CELL_SIZE, y + CELL_SIZE)))
    return segments


# ---------------------------------------------------------------------------
# Board drawing
# ---------------------------------------------------------------------------

def draw_board(screen, game, font, small_font, tiny_font):
    board = game.board
    size  = board.size
    screen.fill(BG_COLOR)

    # Cell backgrounds
    for r in range(size):
        for c in range(size):
            cell = board.get_cell(r, c)
            rect = cell_rect(r, c)
            if cell.state == CellState.NEUTRAL:
                bg = CELL_NEUTRAL_BG
            elif cell.state == CellState.ELIMINATED:
                bg = CELL_ELIM_BG
            else:
                bg = CELL_CIRCLE_BG
            pygame.draw.rect(screen, bg, rect)

    # Thin grid lines
    for r in range(size):
        for c in range(size):
            pygame.draw.rect(screen, GRID_COLOR, cell_rect(r, c), 1)

    # Region borders (thick)
    for region in board.regions:
        for seg in get_region_border_segments(region, size):
            pygame.draw.line(screen, REGION_BORDER_COLOR, seg[0], seg[1], 3)

    # Cell content
    for r in range(size):
        for c in range(size):
            cell = board.get_cell(r, c)
            rect = cell_rect(r, c)
            cx, cy = rect.center
            if cell.state == CellState.ELIMINATED:
                surf = font.render(str(cell.value), True, ELIM_TEXT_COLOR)
                screen.blit(surf, surf.get_rect(center=(cx, cy)))
                pygame.draw.line(screen, ELIM_TEXT_COLOR,
                                 (rect.left + 8, rect.top + 8),
                                 (rect.right - 8, rect.bottom - 8), 2)
            elif cell.state == CellState.CIRCLED:
                surf = font.render(str(cell.value), True, CIRCLE_COLOR)
                screen.blit(surf, surf.get_rect(center=(cx, cy)))
                pygame.draw.ellipse(screen, CIRCLE_COLOR, rect.inflate(-8, -8), 3)
            else:
                surf = font.render(str(cell.value), True, TEXT_COLOR)
                screen.blit(surf, surf.get_rect(center=(cx, cy)))

    # Region target labels (tiny, upper-left of label cell)
    for region in board.regions:
        lr, lc = region.label_cell()
        rect = cell_rect(lr, lc)
        lbl = tiny_font.render(str(region.target), True, REGION_LABEL_COLOR)
        screen.blit(lbl, (rect.left + 3, rect.top + 2))

    # Row margin labels
    for r in range(size):
        rect    = cell_rect(r, 0)
        cy      = rect.centery
        target  = board.row_targets[r]
        running = game.running_sum_row(r)
        t_surf  = small_font.render(str(target), True, TARGET_COLOR)
        screen.blit(t_surf, t_surf.get_rect(midright=(MARGIN_LEFT - 8, cy - 6)))
        if running > 0:
            color  = SUM_OK_COLOR if running == target else (
                SUM_OVER_COLOR if running > target else SUM_PENDING_COLOR)
            r_surf = tiny_font.render(str(running), True, color)
            screen.blit(r_surf, r_surf.get_rect(midright=(MARGIN_LEFT - 8, cy + 9)))

    # Column margin labels
    for c in range(size):
        rect    = cell_rect(0, c)
        cx      = rect.centerx
        target  = board.col_targets[c]
        running = game.running_sum_col(c)
        # Target on top, running sum stacked under it (side by side, the two
        # numbers read as one: "26" next to "13" looked like "2613").
        t_surf  = small_font.render(str(target), True, TARGET_COLOR)
        screen.blit(t_surf, t_surf.get_rect(midbottom=(cx, MARGIN_TOP - 20)))
        if running > 0:
            color  = SUM_OK_COLOR if running == target else (
                SUM_OVER_COLOR if running > target else SUM_PENDING_COLOR)
            r_surf = tiny_font.render(str(running), True, color)
            screen.blit(r_surf, r_surf.get_rect(midbottom=(cx, MARGIN_TOP - 4)))

    # Hint bar — two compact lines, left-aligned so they never clip the right edge
    grid_bot = MARGIN_TOP + size * CELL_SIZE
    h1 = tiny_font.render(
        "Click: cross off  |  2×: circle  |  3×: clear  |  Red corner = region target",
        True, (150, 150, 145))
    h2 = tiny_font.render(
        "[/]: prev/next  |  D: difficulty  |  R: reset  |  6/8: size  |  Esc: quit",
        True, (150, 150, 145))
    screen.blit(h1, (MARGIN_LEFT, grid_bot + 10))
    screen.blit(h2, (MARGIN_LEFT, grid_bot + 30))


def draw_win_overlay(screen, game, font):
    size = game.board.size
    w    = size * CELL_SIZE
    h    = size * CELL_SIZE
    overlay = pygame.Surface((w, h), pygame.SRCALPHA)
    overlay.fill(WIN_OVERLAY_COLOR)
    screen.blit(overlay, (MARGIN_LEFT, MARGIN_TOP))
    cx = MARGIN_LEFT + w // 2
    cy = MARGIN_TOP  + h // 2
    msg = font.render("Puzzle Solved!", True, (255, 255, 255))
    screen.blit(msg, msg.get_rect(center=(cx, cy)))
    sub = font.render(f"Moves: {game.move_count}   Next → or Reset", True, (220, 255, 220))
    screen.blit(sub, sub.get_rect(center=(cx, cy + 40)))


def _get_difficulty(size: int, idx: int) -> str:
    try:
        from puzzle.puzzle_catalog import CATALOG  # noqa: PLC0415
        return CATALOG[size][idx]["difficulty"]
    except Exception:
        return "easy"


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main() -> None:
    pygame.init()

    # ── Persistent session ────────────────────────────────────────────────
    session = store.load_session(store.PYGAME_KEY)
    last_size, last_idx, last_diff = store.load_last_puzzle(session)

    current_size = last_size
    diff_filter  = last_diff
    all_indices  = list_puzzles(current_size, diff_filter) or list_puzzles(current_size)

    # Restore filtered_pos from the saved index
    filtered_pos = all_indices.index(last_idx) if last_idx in all_indices else 0

    def _rebuild_list():
        nonlocal all_indices, filtered_pos
        all_indices  = list_puzzles(current_size, diff_filter) or list_puzzles(current_size)
        filtered_pos = 0

    def _load_puzzle(restore: bool = True):
        """Load a puzzle, optionally restoring saved progress."""
        idx   = all_indices[filtered_pos]
        diff  = _get_difficulty(current_size, idx)
        board = get_board(current_size, idx)
        g     = GameState(board=board)
        was_solved = False
        if restore:
            saved = store.load_progress(session, current_size, idx)
            if saved is not None:
                states, moves, was_solved = saved
                g.import_states(states)
                g.move_count = moves
        return g, diff, was_solved

    # Saving rewrites the whole save file, so clicks only mark the session
    # as changed; it is written at most every SAVE_DELAY_MS while playing,
    # and always when leaving a puzzle, solving one, or quitting.
    SAVE_DELAY_MS = 2000
    dirty_since: int | None = None

    def _record(g: GameState, solved: bool) -> None:
        """Update the in-memory session for the current puzzle."""
        idx = all_indices[filtered_pos]
        if solved:
            store.mark_solved(session, current_size, idx,
                              g.export_states(), g.move_count)
        else:
            store.save_progress(session, current_size, idx,
                                g.export_states(), g.move_count)
        store.save_last_puzzle(session, current_size, idx, diff_filter)

    def _flush() -> None:
        nonlocal dirty_since
        store.save_session(store.PYGAME_KEY, session)
        dirty_since = None

    def _save_current(g: GameState, solved: bool) -> None:
        _record(g, solved)
        _flush()

    def _clear_and_reset(g: GameState) -> None:
        """Wipe saved state for the current puzzle and reset the board."""
        idx = all_indices[filtered_pos]
        store.clear_puzzle(session, current_size, idx)
        store.save_last_puzzle(session, current_size, idx, diff_filter)
        _flush()
        g.reset()

    game, current_diff, won = _load_puzzle()

    def make_window():
        w = MARGIN_LEFT + game.board.size * CELL_SIZE + PAD_RIGHT
        h = MARGIN_TOP  + game.board.size * CELL_SIZE + HINT_H
        return pygame.display.set_mode((w, h))

    screen = make_window()
    pygame.display.set_caption("Grid Puzzle")
    clock = pygame.time.Clock()

    font       = pygame.font.SysFont("Arial", FONT_SIZE, bold=True)
    small_font = pygame.font.SysFont("Arial", SMALL_FONT_SIZE)
    tiny_font  = pygame.font.SysFont("Arial", TINY_FONT_SIZE)

    ctrl_rects: dict = {}
    avail_diffs: set = _avail_diffs(current_size)

    def quit_game() -> None:
        _save_current(game, won)
        pygame.quit()
        sys.exit()

    def switch_size(size: int) -> None:
        nonlocal current_size, avail_diffs, diff_filter, game, current_diff, won, screen
        _save_current(game, won)
        current_size = size
        avail_diffs = _avail_diffs(current_size)
        if diff_filter not in avail_diffs:
            diff_filter = None
        _rebuild_list()
        game, current_diff, won = _load_puzzle()
        screen = make_window()

    def set_filter(new_filter) -> None:
        nonlocal diff_filter, game, current_diff, won
        _save_current(game, won)
        diff_filter = new_filter
        _rebuild_list()
        game, current_diff, won = _load_puzzle()

    def step(delta: int) -> None:
        nonlocal filtered_pos, game, current_diff, won
        new_pos = filtered_pos + delta
        if 0 <= new_pos < len(all_indices):
            _save_current(game, won)
            filtered_pos = new_pos
            game, current_diff, won = _load_puzzle()

    def reset() -> None:
        nonlocal won
        _clear_and_reset(game)
        won = False

    def cycle_filter() -> None:
        valid = [f for f in DIFF_FILTERS if f is None or f in avail_diffs]
        cur = valid.index(diff_filter) if diff_filter in valid else 0
        set_filter(valid[(cur + 1) % len(valid)])

    key_actions = {
        pygame.K_ESCAPE:       quit_game,
        pygame.K_r:            reset,
        pygame.K_6:            lambda: switch_size(6),
        pygame.K_KP6:          lambda: switch_size(6),
        pygame.K_8:            lambda: switch_size(8),
        pygame.K_KP8:          lambda: switch_size(8),
        pygame.K_d:            cycle_filter,
        pygame.K_LEFTBRACKET:  lambda: step(-1),
        pygame.K_RIGHTBRACKET: lambda: step(+1),
    }
    button_actions = {
        "btn_6":      lambda: switch_size(6),
        "btn_8":      lambda: switch_size(8),
        "btn_any":    lambda: set_filter(None),
        "btn_easy":   lambda: set_filter("easy"),
        "btn_medium": lambda: set_filter("medium"),
        "btn_hard":   lambda: set_filter("hard"),
        "btn_prev":   lambda: step(-1),
        "btn_next":   lambda: step(+1),
        "btn_reset":  reset,
    }
    filter_of = {"btn_easy": "easy", "btn_medium": "medium", "btn_hard": "hard"}

    # Nothing animates, so redraw only after an event; idle, the loop sleeps.
    redraw = True
    while True:
        for event in pygame.event.get():
            redraw = True
            if event.type == pygame.QUIT:
                quit_game()

            elif event.type == pygame.KEYDOWN and event.key in key_actions:
                key_actions[event.key]()

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                hit = next((name for name, r in ctrl_rects.items()
                            if r.collidepoint(event.pos)), None)
                if hit is not None:
                    # Difficulty buttons with no puzzles are drawn disabled.
                    if hit not in filter_of or filter_of[hit] in avail_diffs:
                        button_actions[hit]()
                elif not won:
                    rc = get_cell_from_pos(event.pos, game.board.size)
                    if rc:
                        game.cycle_cell(*rc)
                        won = game.is_solved()
                        _record(game, won)
                        if won:
                            _flush()
                        elif dirty_since is None:
                            dirty_since = pygame.time.get_ticks()

        if dirty_since is not None and pygame.time.get_ticks() - dirty_since >= SAVE_DELAY_MS:
            _flush()

        if redraw:
            grid_w = game.board.size * CELL_SIZE
            draw_board(screen, game, font, small_font, tiny_font)
            ctrl_rects = draw_controls(
                screen, small_font, MARGIN_LEFT, grid_w + PAD_RIGHT - 10,
                current_size, diff_filter, filtered_pos, len(all_indices),
                current_diff, avail_diffs, solved=won)
            if won:
                draw_win_overlay(screen, game, font)
            pygame.display.flip()
            redraw = False
        clock.tick(60)

if __name__ == "__main__":
    main()
