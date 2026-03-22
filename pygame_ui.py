"""
Pygame desktop interface for the grid puzzle game.

Controls:
  Left-click      – cycle cell state: neutral → eliminated → circled → neutral
  [ / ]           – previous / next puzzle
  D               – cycle difficulty filter: Any → Easy → Medium → Any
  R               – reset current puzzle
  6 / 8           – switch to 6×6 / 8×8 board (resets to puzzle 1)
  Escape          – quit
"""
import sys
import pygame
from puzzle.models import CellState, GameState
from puzzle.boards import get_board, list_puzzles

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
CELL_SIZE = 70
MARGIN = 90          # space for row/col labels (left and top)
FONT_SIZE = 26
SMALL_FONT_SIZE = 16
TINY_FONT_SIZE = 13
BG_COLOR = (245, 245, 240)
GRID_COLOR = (200, 200, 195)
REGION_BORDER_COLOR = (50, 50, 50)
CELL_NEUTRAL_BG = (255, 255, 255)
CELL_ELIM_BG = (210, 210, 210)
CELL_CIRCLE_BG = (210, 235, 255)
TEXT_COLOR = (30, 30, 30)
ELIM_TEXT_COLOR = (160, 160, 160)
CIRCLE_COLOR = (40, 100, 200)
TARGET_COLOR = (60, 60, 60)
SUM_OK_COLOR = (30, 150, 30)
SUM_OVER_COLOR = (200, 30, 30)
SUM_PENDING_COLOR = (100, 100, 200)
WIN_OVERLAY_COLOR = (50, 180, 50, 180)
REGION_LABEL_COLOR = (180, 60, 20)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def cell_rect(row: int, col: int) -> pygame.Rect:
    x = MARGIN + col * CELL_SIZE
    y = MARGIN + row * CELL_SIZE
    return pygame.Rect(x, y, CELL_SIZE, CELL_SIZE)


def get_cell_from_pos(pos: tuple[int, int], size: int) -> tuple[int, int] | None:
    x, y = pos
    col = (x - MARGIN) // CELL_SIZE
    row = (y - MARGIN) // CELL_SIZE
    if 0 <= row < size and 0 <= col < size:
        if x >= MARGIN and y >= MARGIN:
            return row, col
    return None


def get_region_border_segments(region, board_size: int) -> list[tuple]:
    """
    Return line segments that form the outer border of a region.
    Each segment is ((x1,y1),(x2,y2)) in screen coordinates.
    """
    cell_set = set(region.cells)
    segments = []
    for (r, c) in region.cells:
        x = MARGIN + c * CELL_SIZE
        y = MARGIN + r * CELL_SIZE
        # Top edge: draw if cell above is NOT in region
        if (r - 1, c) not in cell_set:
            segments.append(((x, y), (x + CELL_SIZE, y)))
        # Bottom edge
        if (r + 1, c) not in cell_set:
            segments.append(((x, y + CELL_SIZE), (x + CELL_SIZE, y + CELL_SIZE)))
        # Left edge
        if (r, c - 1) not in cell_set:
            segments.append(((x, y), (x, y + CELL_SIZE)))
        # Right edge
        if (r, c + 1) not in cell_set:
            segments.append(((x + CELL_SIZE, y), (x + CELL_SIZE, y + CELL_SIZE)))
    return segments


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

def draw_board(screen: pygame.Surface, game: GameState,
               font, small_font, tiny_font) -> None:
    board = game.board
    size = board.size
    screen.fill(BG_COLOR)

    # --- Cell backgrounds ---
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

    # --- Thin grid lines (intra-region) ---
    for r in range(size):
        for c in range(size):
            rect = cell_rect(r, c)
            pygame.draw.rect(screen, GRID_COLOR, rect, 1)

    # --- Region borders (thick) ---
    for region in board.regions:
        for seg in get_region_border_segments(region, size):
            pygame.draw.line(screen, REGION_BORDER_COLOR, seg[0], seg[1], 3)

    # --- Cell content ---
    for r in range(size):
        for c in range(size):
            cell = board.get_cell(r, c)
            rect = cell_rect(r, c)
            cx, cy = rect.center

            if cell.state == CellState.ELIMINATED:
                # Draw number in gray with diagonal strikethrough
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

    # --- Region target labels (upper-left corner of label cell) ---
    for region in board.regions:
        lr, lc = region.label_cell()
        rect = cell_rect(lr, lc)
        lbl = tiny_font.render(str(region.target), True, REGION_LABEL_COLOR)
        screen.blit(lbl, (rect.left + 3, rect.top + 2))

    # --- Row margin labels ---
    for r in range(size):
        rect = cell_rect(r, 0)
        cy = rect.centery
        target = board.row_targets[r]
        running = game.running_sum_row(r)

        # Target
        t_surf = small_font.render(str(target), True, TARGET_COLOR)
        screen.blit(t_surf, t_surf.get_rect(midright=(MARGIN - 8, cy - 6)))

        # Running sum subscript
        if running > 0:
            color = SUM_OK_COLOR if running == target else (
                SUM_OVER_COLOR if running > target else SUM_PENDING_COLOR)
            r_surf = tiny_font.render(str(running), True, color)
            screen.blit(r_surf, r_surf.get_rect(midright=(MARGIN - 8, cy + 9)))

    # --- Column margin labels ---
    for c in range(size):
        rect = cell_rect(0, c)
        cx = rect.centerx
        target = board.col_targets[c]
        running = game.running_sum_col(c)

        t_surf = small_font.render(str(target), True, TARGET_COLOR)
        screen.blit(t_surf, t_surf.get_rect(midbottom=(cx - 5, MARGIN - 6)))

        if running > 0:
            color = SUM_OK_COLOR if running == target else (
                SUM_OVER_COLOR if running > target else SUM_PENDING_COLOR)
            r_surf = tiny_font.render(str(running), True, color)
            screen.blit(r_surf, r_surf.get_rect(midbottom=(cx + 10, MARGIN - 6)))

    # --- Hint bar at bottom ---
    hint = small_font.render(
        "Click: strike | 2×click: circle | [/]: prev/next | D: difficulty | R=reset | 6/8=size | Esc=quit",
        True, (130, 130, 130))
    total_h = MARGIN + size * CELL_SIZE
    screen.blit(hint, hint.get_rect(midbottom=(MARGIN + size * CELL_SIZE // 2,
                                                total_h + 30)))


def draw_win_overlay(screen: pygame.Surface, game: GameState, font) -> None:
    size = game.board.size
    w = size * CELL_SIZE
    h = size * CELL_SIZE
    overlay = pygame.Surface((w, h), pygame.SRCALPHA)
    overlay.fill(WIN_OVERLAY_COLOR)
    screen.blit(overlay, (MARGIN, MARGIN))
    msg = font.render("Puzzle Solved!", True, (255, 255, 255))
    cx = MARGIN + w // 2
    cy = MARGIN + h // 2
    screen.blit(msg, msg.get_rect(center=(cx, cy)))
    sub = font.render(f"Moves: {game.move_count}   [/]=next  R=reset", True, (220, 255, 220))
    screen.blit(sub, sub.get_rect(center=(cx, cy + 40)))


def _get_difficulty(size: int, idx: int) -> str:
    try:
        from puzzle.puzzle_catalog import CATALOG  # noqa: PLC0415
        return CATALOG[size][idx]["difficulty"]
    except Exception:
        return "easy"


DIFF_FILTERS = [None, "easy", "medium"]   # None = Any


def draw_puzzle_label(screen: pygame.Surface, small_font,
                      pos: int, total: int, difficulty: str,
                      diff_filter) -> None:
    badge       = difficulty
    filter_name = "Any" if diff_filter is None else diff_filter.capitalize()
    text = small_font.render(
        f"Puzzle {pos + 1}/{total}  [{badge}]  |  D: {filter_name}",
        True, TARGET_COLOR)
    screen.blit(text, (MARGIN, 6))


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main() -> None:
    pygame.init()

    current_size  = 6
    diff_filter   = None   # None=Any, "easy", "medium"
    all_indices   = list_puzzles(current_size, diff_filter)
    filtered_pos  = 0   # position within all_indices

    def _rebuild_list():
        nonlocal all_indices, filtered_pos
        all_indices  = list_puzzles(current_size, diff_filter) or list_puzzles(current_size)
        filtered_pos = 0

    def _load_puzzle():
        idx  = all_indices[filtered_pos]
        diff = _get_difficulty(current_size, idx)
        return GameState(board=get_board(current_size, idx)), diff

    game, current_diff = _load_puzzle()
    won = False

    def make_window():
        size = game.board.size
        w = MARGIN + size * CELL_SIZE + 20
        h = MARGIN + size * CELL_SIZE + 50
        return pygame.display.set_mode((w, h))

    screen = make_window()
    pygame.display.set_caption("Grid Puzzle")
    clock = pygame.time.Clock()

    font = pygame.font.SysFont("Arial", FONT_SIZE, bold=True)
    small_font = pygame.font.SysFont("Arial", SMALL_FONT_SIZE)
    tiny_font = pygame.font.SysFont("Arial", TINY_FONT_SIZE)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()
                elif event.key == pygame.K_r:
                    game.reset()
                    won = False
                elif event.key == pygame.K_6:
                    current_size = 6
                    _rebuild_list()
                    game, current_diff = _load_puzzle()
                    screen = make_window()
                    won = False
                elif event.key == pygame.K_8:
                    current_size = 8
                    _rebuild_list()
                    game, current_diff = _load_puzzle()
                    screen = make_window()
                    won = False
                elif event.key == pygame.K_d:
                    diff_filter = DIFF_FILTERS[
                        (DIFF_FILTERS.index(diff_filter) + 1) % len(DIFF_FILTERS)]
                    _rebuild_list()
                    game, current_diff = _load_puzzle()
                    won = False
                elif event.key == pygame.K_LEFTBRACKET and filtered_pos > 0:
                    filtered_pos -= 1
                    game, current_diff = _load_puzzle()
                    won = False
                elif event.key == pygame.K_RIGHTBRACKET and filtered_pos < len(all_indices) - 1:
                    filtered_pos += 1
                    game, current_diff = _load_puzzle()
                    won = False

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if not won:
                    rc = get_cell_from_pos(event.pos, game.board.size)
                    if rc:
                        game.cycle_cell(*rc)
                        if game.is_solved():
                            won = True

        draw_board(screen, game, font, small_font, tiny_font)
        draw_puzzle_label(screen, small_font, filtered_pos,
                          len(all_indices), current_diff, diff_filter)
        if won:
            draw_win_overlay(screen, game, font)

        pygame.display.flip()
        clock.tick(60)


if __name__ == "__main__":
    main()
