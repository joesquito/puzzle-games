# Field Game

A grid-based logic puzzle built with pygame. Paint every cell one of two colors
so that each region matches its number clue and no two same-colored regions
touch along an edge.

## Quick Start

```bash
pip install -r requirements.txt
python game.py
```

The puzzles ship in `puzzles.json`. Every one of them can be solved by
reasoning alone (no guessing), which also means each has exactly one
solution. None of them can be finished just by spotting one obvious cell
after another: each needs some looking ahead ("if this cell were sand, these
three would follow, and that breaks a rule"). To build a fresh set, run
`python generate_puzzles.py`; it takes a long while.

## Playing

From the menu, pick a grid size and a puzzle number, then press **Play** (or
Enter). Each puzzle button shows its difficulty (medium or hard); within a
size they run from easiest to hardest.

| Size     | Grid    | Puzzles |
|----------|---------|---------|
| `small`  | 5 × 5   | 20      |
| `medium` | 7 × 7   | 20      |
| `large`  | 10 × 10 | 20      |

Pre-colored clue cells are fixed. You paint the rest.

The rules and tips are in [INSTRUCTIONS.md](./INSTRUCTIONS.md). The colors are
Sand and Plum. (Inside the code they are still named GREEN and BLUE.)

### Controls

| Input                | Action                                              |
|----------------------|-----------------------------------------------------|
| Left-click a cell    | Cycle it: empty → Sand → Plum → empty              |
| `U` or **Undo**      | Undo the last paint                                 |
| `B` or **Bookmark**  | Start exploring from a restore point (see below)    |
| **Restore**          | Shown while bookmarking; returns to the restore point |
| **Commit**           | Keep your bookmark-mode paints (asks to confirm)    |
| **Reset**            | Clear the whole board and undo history (asks to confirm) |
| `Esc`                | Save and return to the menu (or cancel a dialog)    |
| `R` or **Reset**     | On a solved puzzle: play it again                    |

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
completed puzzles are marked in the menu (the mark stays if you replay one).
Progress is stored in `save_data.json` next to `game.py`.

## Project Structure

```
field-game/
├── INSTRUCTIONS.md    # Rules and tips
├── README.md          # This file
├── game.py              # The game and entry point
├── game_debug.py        # Instrumented wrapper that logs clicks to debug_log.txt
├── generate_puzzles.py  # Rebuilds puzzles.json
├── puzzlegen.py         # Puzzle generator and forced-move solver
├── puzzles.json         # The shipped puzzle bank
└── requirements.txt     # pygame-ce
```

`game_debug.py` was written to track down a first-click bug. Run it with
`python game_debug.py` if clicks ever seem to be ignored; it writes
`debug_log.txt`.
