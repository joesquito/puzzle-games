# Puzzle Games for the web

Both games (Field and Grid) as a single web page that runs on a phone,
tablet or computer. The game logic is JavaScript that runs in the browser
itself, so nothing needs Python or a server while you play.

## Files

| File | What it is |
|---|---|
| `index.html` | The page: layout, styles and both games' play logic |
| `puzzle-data.js` | The puzzles, generated from the Python games' puzzle files |
| `export_data.py` | Rebuilds `puzzle-data.js` |

Python is still where puzzles are made. If you regenerate either game's
puzzles, run this from the repo root afterwards so the page picks them up:

```bash
python web/export_data.py
```

Only what a player sees is exported (clues, cell values and targets), never
the answers.

## Running it

Opening `index.html` straight from disk works in most browsers. To serve it
on your home network instead, so a phone on the same Wi-Fi can open it:

```bash
python -m http.server 8000 --directory web
```

Then open `http://<your PC's local IP>:8000` on the phone.

To host it publicly for free, turn on GitHub Pages for this repo and point it
at the `web/` folder of the branch you want.

## Progress

Progress is saved in the browser's own storage, per device and per browser.
Clearing the browser's site data, or using a private window, starts fresh.
Saves are keyed on each game's puzzle-bank version, as in the desktop games,
so a regenerated bank starts with a clean slate.

## Differences from the desktop games

- Tap instead of click; no keyboard shortcuts.
- Grid puzzle: puzzles are grouped by difficulty on one screen instead of
  filtered, and there is an Undo button.
- Field game: Bookmark, Restore and Commit work as on the desktop.
