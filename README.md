# puzzle-games

A collection of small games and experiments, one folder each.

| Game | Folder | Stack | Run |
|---|---|---|---|
| Grid puzzle | [`grid-puzzle/`](./grid-puzzle) | Python, pygame + Streamlit | `pip install -r requirements.txt && python main.py` (desktop) or `streamlit run streamlit_ui.py` |
| Field game | [`field-game/`](./field-game) | Python, pygame | `pip install -r requirements.txt && python game.py` |

Each game keeps its own `requirements.txt`, so install dependencies from inside the game's folder.

## Play on a phone

[`web/`](./web) has both games as one web page that runs entirely in the
browser, with no Python and no server. See [`web/README.md`](./web/README.md).

## Experiments

[`experiments/`](./experiments) holds small terminal animations that aren't really games:

- `dance.py`: ASCII Clawd dances. Run `python dance.py`.
- `run.py`: Clawd runs through a forest and a mountain range. Run `python run.py`.

## Adding a game

Create a new top-level folder with its own `README.md` and `requirements.txt`, then add a row to the table above.
