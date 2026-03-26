"""
game_debug.py — instrumented wrapper around game.py for diagnosing the first-click bug.

Run:   python game_debug.py
Log:   debug_log.txt  (also printed to console)

What it captures:
  • Every MOUSEBUTTONDOWN event: when, where, which game state was active
  • Every _resize() call
  • Every _start_game() call
  • Exactly what _game_click() does with each click:
      - computed (row, col) from pixel coords
      - cell locked/color before paint
      - whether a snapshot / cell-log entry was pushed
      - color after paint
  • Frame counter so you can see how many frames elapsed between events
"""

import sys
import time
import pygame

# Import everything from the real game so we don't duplicate puzzle/grid logic.
# We only override the three methods that matter for this bug.
from game import (
    FieldGame, PADDING, HEADER_H, TOOLBAR_H,
    EMPTY, GREEN, BLUE, TENTATIVE_GREEN, TENTATIVE_BLUE,
)

# ---------------------------------------------------------------------------
# Log helpers
# ---------------------------------------------------------------------------

_log_file = open("debug_log.txt", "w", buffering=1)

_COLOR_NAMES = {
    EMPTY: "EMPTY",
    GREEN: "GREEN",
    BLUE: "BLUE",
    TENTATIVE_GREEN: "TENTATIVE_GREEN",
    TENTATIVE_BLUE: "TENTATIVE_BLUE",
}

def _cn(c):
    return _COLOR_NAMES.get(c, f"UNKNOWN({c})")


def log(msg: str) -> None:
    line = msg
    print(line)
    _log_file.write(line + "\n")


# ---------------------------------------------------------------------------
# Instrumented subclass
# ---------------------------------------------------------------------------

class DebugFieldGame(FieldGame):

    def __init__(self):
        self._frame = 0
        self._t0 = time.monotonic()
        super().__init__()
        log("=== DebugFieldGame started ===")

    # ------------------------------------------------------------------
    # Instrumented run loop — count frames and log every MOUSEBUTTONDOWN
    # ------------------------------------------------------------------

    def run(self) -> None:
        while True:
            mouse_pos = pygame.mouse.get_pos()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    log("QUIT event — exiting")
                    _log_file.close()
                    pygame.quit()
                    sys.exit()

                # Log focus events
                if event.type == pygame.ACTIVEEVENT:
                    t = time.monotonic() - self._t0
                    gained = bool(event.gain)
                    focus_type = []
                    if event.state & 1: focus_type.append("mouse")
                    if event.state & 2: focus_type.append("keyboard")
                    if event.state & 4: focus_type.append("minimized")
                    log(
                        f"[frame={self._frame:5d}  t={t:.3f}s]  "
                        f"ACTIVEEVENT  {'gained' if gained else 'lost'} "
                        f"{'+'.join(focus_type) if focus_type else '?'}  state={self.state!r}"
                    )
                # pygame 2.x focus events (harmless no-op on pygame 1.x)
                elif event.type in (
                    getattr(pygame, 'WINDOWFOCUSGAINED', -1),
                    getattr(pygame, 'WINDOWFOCUSLOST', -2),
                ):
                    t = time.monotonic() - self._t0
                    kind = "WINDOWFOCUSGAINED" if event.type == getattr(pygame, 'WINDOWFOCUSGAINED', -1) else "WINDOWFOCUSLOST"
                    log(f"[frame={self._frame:5d}  t={t:.3f}s]  {kind}  state={self.state!r}")

                # Log every mouse click with full context BEFORE handling it
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    t = time.monotonic() - self._t0
                    focused = pygame.key.get_focused()
                    log(
                        f"[frame={self._frame:5d}  t={t:.3f}s]  "
                        f"MOUSEBUTTONDOWN  pos={event.pos}  state={self.state!r}  "
                        f"window_focused={focused}"
                    )

                self._handle_event(event)

            self._update_hover(mouse_pos)
            self.screen.fill((238, 244, 252))

            if self.state == "menu":
                self._draw_menu(mouse_pos)
            else:
                self._draw_game()

            pygame.display.flip()
            self.clock.tick(60)
            self._frame += 1

    # ------------------------------------------------------------------
    # Instrumented _resize
    # ------------------------------------------------------------------

    def _resize(self, w: int, h: int) -> None:
        log(f"  _resize({w}, {h})  [frame={self._frame}  state={self.state!r}]")
        super()._resize(w, h)
        # pump() moves OS-level events into the pygame queue; peek() checks
        # without draining so the events still reach _game_click normally.
        pygame.event.pump()
        pending = pygame.event.peek(pygame.MOUSEBUTTONDOWN)
        log(f"  _resize done — MOUSEBUTTONDOWN pending in queue after pump(): {pending}")

    # ------------------------------------------------------------------
    # Instrumented _start_game
    # ------------------------------------------------------------------

    def _start_game(self) -> None:
        log(f"  _start_game()  [frame={self._frame}]")
        super()._start_game()
        log(f"  _start_game done — state={self.state!r}")

    # ------------------------------------------------------------------
    # Instrumented _game_click
    # ------------------------------------------------------------------

    def _game_click(self, pos) -> None:
        from game import HEADER_H, TOOLBAR_H, PADDING

        # Replicate the toolbar-button check so we can log it before super()
        undo_rect     = pygame.Rect(PADDING, HEADER_H + 5, 90, 30)
        bookmark_rect = pygame.Rect(PADDING + 98, HEADER_H + 5, 110, 30)
        if undo_rect.collidepoint(pos):
            log(f"    _game_click({pos}) → hit UNDO button")
            super()._game_click(pos)
            return
        if bookmark_rect.collidepoint(pos):
            log(f"    _game_click({pos}) → hit BOOKMARK button  "
                f"(bookmark was {'ACTIVE' if self.bookmark_state is not None else 'inactive'})")
            super()._game_click(pos)
            return

        mx, my = pos
        ox = PADDING
        oy = HEADER_H + TOOLBAR_H + PADDING
        col = (mx - ox) // self.cell_px
        row = (my - oy) // self.cell_px

        if not (self.grid and 0 <= row < self.grid.size and 0 <= col < self.grid.size):
            log(f"    _game_click({pos}) → OUTSIDE GRID  "
                f"(computed row={row} col={col}  grid_size={getattr(self.grid, 'size', 'N/A')})")
            return

        cell = self.grid.cells[row][col]
        in_bm = self.bookmark_state is not None
        color_before = cell.color

        log(
            f"    _game_click({pos}) → cell({row},{col})  "
            f"locked={cell.locked}  color_before={_cn(color_before)}  "
            f"bookmark={'ON' if in_bm else 'off'}"
        )

        super()._game_click(pos)

        color_after = cell.color
        if color_before != color_after:
            log(f"      → painted: {_cn(color_before)} → {_cn(color_after)}")
        else:
            log(f"      → NO COLOR CHANGE (cell.locked={cell.locked})")

        log(f"      undo_stack len={len(self.undo_stack)}  "
            f"bookmark_undo_stack len={len(self.bookmark_undo_stack)}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    log("Starting — log will also be written to debug_log.txt")
    log("Steps to reproduce: start the game, click Play, then click a cell.")
    log("If the first-click bug appears, share the full contents of debug_log.txt.")
    log("")
    game = DebugFieldGame()
    game.run()
