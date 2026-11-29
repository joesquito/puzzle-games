# Field Game

A grid-based logic puzzle built with pygame. Paint every cell one of two colors
so that each region matches its number clue and no two same-colored regions
touch along an edge.

## Quick Start

```bash
pip install -r requirements.txt
python game.py
```

On first launch the game generates its puzzles, which can take a moment (a
loading state is shown). They are cached in `puzzle_cache.json` next to
`game.py`, so later launches start quickly.

## Playing

From the menu, pick a grid size and a puzzle number, then press **Play** (or
Enter).

| Size     | Grid    | Puzzles |
|----------|---------|---------|
| `small`  | 5 × 5   | 10      |
| `medium` | 7 × 7   | 10      |
| `large`  | 10 × 10 | 10      |

Pre-colored clue cells are fixed. You paint the rest.

The rules and tips are in [INSTRUCTIONS.md](./INSTRUCTIONS.md). The colors are
called Green and Blue in the code and rules, but are drawn as salmon and
steel blue.

### Controls

| Input                | Action                                              |
|----------------------|-----------------------------------------------------|
| Left-click a cell    | Cycle it: empty → Green → Blue → empty              |
| `U` or **Undo**      | Undo the last paint                                 |
| `B` or **Bookmark**  | Start exploring from a restore point (see below)    |
| **Restore**          | Shown while bookmarking; returns to the restore point |
| **Commit**           | Keep your bookmark-mode paints (asks to confirm)    |
| **Reset**            | Clear the whole board and undo history (asks to confirm) |
| `Esc`                | Save and return to the menu (or cancel a dialog)    |

### Bookmark mode

Bookmark mode lets you try out a guess without losing your board. Paints made
while bookmarking are drawn in washed-out "tentative" colors and clue numbers
are dimmed. When you're done:

- **Commit** turns the tentative cells into real paint. The whole bookmark
  session can then be undone as a single step.
- **Restore** throws the tentative cells away and returns the board to how it
  was when you set the bookmark.

Bookmark mode and normal mode keep separate undo histories.

### Progress

Your board for each puzzle is saved automatically when you leave it, and
completed puzzles are marked in the menu. Progress is stored in
`save_data.json` next to `game.py`.

## Project Structure

```
field-game/
├── INSTRUCTIONS.md    # Rules and tips
├── README.md          # This file
├── game.py            # Game, puzzle generator and entry point
├── game_debug.py      # Instrumented wrapper that logs clicks to debug_log.txt
└── requirements.txt   # pygame
```

`game_debug.py` was written to track down a first-click bug. Run it with
`python game_debug.py` if clicks ever seem to be ignored; it writes
`debug_log.txt`.
