# Field Game

A grid-based logic puzzle implemented in Python.

## How to Play

See [INSTRUCTIONS.md](./INSTRUCTIONS.md) for full rules and gameplay details.

## Quick Start

```bash
python game.py
```

You will be prompted to choose:
- **Size**: `small` (5×5), `medium` (7×7), or `large` (10×10)
- **Difficulty**: `easy`, `medium`, or `hard`

## Project Structure

```
field-game/
├── INSTRUCTIONS.md   # Full game rules and reference
├── README.md         # This file
└── game.py           # Main game logic and entry point
```

## Planned Features

- [ ] Terminal-based interactive grid rendering
- [ ] Puzzle generator for all size/difficulty combinations
- [ ] Constraint validator (field sizes + adjacency rule)
- [ ] Mystery field (`?`) support with deduction hints
- [ ] Win detection and score/time tracking
- [ ] Saved puzzle states
