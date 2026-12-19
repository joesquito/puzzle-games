# Field Game — Instructions

## Overview

Field Game is a grid-based logic puzzle. Your goal is to paint every cell of the grid
either **Sand** or **Plum** so that all numbered clues are satisfied and no same-colored
fields touch each other (except diagonally).

---

## Controls

| Action | Result |
|--------|--------|
| Click a cell once | Paint it **Sand** |
| Click it again | Paint it **Plum** |
| Click a third time | Clear it |
| `U` or **Undo** | Undo the last paint |
| `B` or **Bookmark** | Try out a guess from a restore point (see the README) |
| `Esc` | Save and go back to the menu |

Cells that show a number are part of the puzzle: their colour is fixed and
clicking them does nothing.

---

## Core Rules

### 1. Fields
A **field** is a group of orthogonally connected cells (up/down/left/right) that share
the same color. Diagonally adjacent cells of the same color are **not** part of the same
field.

### 2. Number Clues
**Every field — both Sand and Plum — contains exactly one number clue** somewhere
among its cells. That number tells you the **total size** of that field.

- A cell showing **5** means the entire connected group it belongs to contains exactly
  5 cells.
- The number sits in one cell of the field, but the size constraint applies to the
  whole group.
- When you paint a cell Sand or Plum, you are assigning it to the field whose number
  clue it carries (or to an adjacent same-colored group).

### 3. Adjacency Constraint
**Same-colored fields may not share an edge (up/down/left/right).**

- Two separate Sand fields cannot be orthogonally adjacent.
- Two separate Plum fields cannot be orthogonally adjacent.
- A Sand field and a Plum field **can** share an edge — different colors are fine.
- Diagonal contact between same-colored fields is **allowed**.

> Note: if two same-colored cells touch orthogonally they automatically become **one
> field**, so this rule really means each same-colored connected region must be
> surrounded on all four cardinal sides by cells of the opposite color (or the grid
> edge). There is no way to have two Sand fields side-by-side without them merging.

### 4. Win Condition
The puzzle is solved when:
- Every cell is painted Sand or Plum (no blank cells remain).
- Every field's cell count exactly matches its number clue.
- No two same-colored fields are orthogonally adjacent.

---


## Puzzles

| Size | Grid | Puzzles |
|------|------|---------|
| Small | 5 × 5 | 20 |
| Medium | 7 × 7 | 20 |
| Large | 10 × 10 | 20 |

Within each size, puzzles run from easier to harder, and each button in the
menu says medium or hard (10 of each). No puzzle can be finished just by
finding one obvious cell after another: each needs some looking ahead, such
as "if this cell were sand, these cells would have to follow, and then a
field gets too big". Harder puzzles need more of those steps. Every puzzle
can be solved by reasoning alone, with no guessing, so each has exactly one
solution. Every field shows its number; there are no hidden (`?`) fields.

---

## Example (5 × 5)

```
[ ][ ][ ][4][ ]
[ ][ ][5][3][ ]
[ ][ ][ ][ ][ ]
[ ][ ][ ][ ][4]
[ ][ ][ ][ ][ ]
```

- The `4` in row 1, column 4 means its Sand/Plum field spans 4 connected cells.
- The `5` in row 2, column 3 belongs to a different field of exactly 5 cells.
- Same-colored fields built from those clues cannot be orthogonally adjacent.

---

## Tips

1. Start with the **largest numbered fields** — they constrain the grid the most.
2. Use the **adjacency rule** to block off impossible colors near existing fields.
3. A cell too far from every number of one colour can't be that colour: it
   could never join a field of that colour without making it too big.
4. Every cell must be colored; there are no "empty" cells in a solved puzzle.
5. The status bar only reports certain mistakes — a field that is already
   too big, holds two numbers, or is walled off at the wrong size.
