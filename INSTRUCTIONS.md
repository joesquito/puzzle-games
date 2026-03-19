# Field Game — Instructions

## Overview

Field Game is a grid-based logic puzzle. Your goal is to paint every cell of the grid
either **Green** or **Blue** so that all numbered clues are satisfied and no same-colored
fields touch each other (except diagonally).

---

## Controls

| Action        | Result                    |
|---------------|---------------------------|
| Tap once      | Paint the cell **Green**  |
| Tap twice     | Paint the cell **Blue**   |
| Tap a third time | Clear the cell (unpainted) |

---

## Core Rules

### 1. Fields
A **field** is a group of orthogonally connected cells (up/down/left/right) that share
the same color. Diagonally adjacent cells of the same color are **not** part of the same
field.

### 2. Number Clues
Each numbered cell tells you the **total size** of the field it belongs to.

- A cell showing **5** means the entire connected group it is part of contains exactly
  5 cells.
- Every cell in the same field must be the same color.
- The number appears in just one cell of the field, but applies to the whole group.

### 3. Adjacency Constraint
**Same-colored fields may not touch each other orthogonally.**

- Two Green fields cannot share an edge.
- Two Blue fields cannot share an edge.
- A Green field and a Blue field *can* share an edge — that's fine.
- Diagonal contact between same-colored fields is **allowed**.

> Think of it like a map-coloring rule applied per color: all Green regions must be
> separated by at least one non-Green cell on each side, and likewise for Blue.

### 4. Win Condition
The puzzle is solved when:
- Every cell is painted Green or Blue (no blank cells remain).
- Every field's cell count exactly matches its number clue.
- No two same-colored fields are orthogonally adjacent.

---

## Mystery Fields

Some cells are marked with **?** instead of a number. This means the size of that field
is unknown — you must deduce it through logic.

- The field still follows all the same rules.
- It will contain **at least 1 cell**.
- Use surrounding clues and the adjacency constraint to narrow down its size.

---

## Game Options

### Grid Size

| Option   | Grid Dimensions |
|----------|-----------------|
| `small`  | 5 × 5           |
| `medium` | 7 × 7           |
| `large`  | 10 × 10         |

The code selects exact puzzle layouts within these ranges.

### Difficulty

| Option   | Description                                                        |
|----------|--------------------------------------------------------------------|
| `easy`   | All fields are numbered. Dense clues leave little ambiguity.       |
| `medium` | ~30% of fields are mystery (`?`). Requires moderate deduction.     |
| `hard`   | ~60% of fields are mystery (`?`). Sparse clues, heavy deduction.   |

---

## Example (5 × 5, Easy)

```
[ ][ ][ ][4][ ]
[ ][ ][5][3][ ]
[ ][ ][ ][ ][ ]
[ ][ ][ ][ ][4]
[ ][ ][ ][ ][ ]
```

- The `4` in row 0, col 3 means its Green/Blue field spans 4 connected cells.
- The `5` in row 1, col 2 belongs to a different field of exactly 5 cells.
- Same-colored fields built from those clues cannot be orthogonally adjacent.

---

## Tips

1. Start with the **largest numbered fields** — they constrain the grid the most.
2. Use the **adjacency rule** to block off impossible colors near existing fields.
3. Mystery `?` fields are bounded by their neighbors — count what's left after all
   numbered fields are placed.
4. Every cell must be colored; there are no "empty" cells in a solved puzzle.
