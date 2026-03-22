"""
Streamlit web interface for the grid puzzle game.

Renders the board as an SVG (full visual fidelity: region borders, margin
labels, running-sum subscripts, cell state decorations).  Cell clicks are
detected via st-click-detector, which overlays transparent <a> tags on each
cell and returns the href of the one that was clicked.

Install:  pip install st-click-detector
Run:      streamlit run streamlit_ui.py
"""
import streamlit as st
from st_click_detector import click_detector
from puzzle.models import CellState, GameState
from puzzle.boards import get_board

# ---------------------------------------------------------------------------
# Layout constants (SVG pixels)
# ---------------------------------------------------------------------------
CELL_PX = 68
MARGIN_PX = 72

COLORS = {
    "bg":            "#f5f5f0",
    "cell_neutral":  "#ffffff",
    "cell_elim":     "#d8d8d4",
    "cell_circle":   "#cce5ff",
    "grid_thin":     "#c8c8c4",
    "region_border": "#1e1e1e",
    "text_neutral":  "#1e1e1e",
    "text_elim":     "#a0a0a0",
    "text_circle":   "#1460bb",
    "circle_stroke": "#1460bb",
    "target":        "#3c3c3c",
    "sum_ok":        "#1a961a",
    "sum_over":      "#c81e1e",
    "sum_pending":   "#5050c8",
    "region_label":  "#b43c14",
    "strike":        "#a0a0a0",
}


# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------

def init_state(size: int) -> None:
    board = get_board(size)
    st.session_state.update({
        "board_size": size,
        "board":      board,
        "cell_states": {(r, c): CellState.NEUTRAL
                        for r in range(size) for c in range(size)},
        "move_count": 0,
        "won":        False,
    })


def get_game() -> GameState:
    board = st.session_state["board"]
    game  = GameState(board=board)
    game.import_states(st.session_state["cell_states"])
    game.move_count = st.session_state["move_count"]
    return game


def save_game(game: GameState) -> None:
    st.session_state["cell_states"] = game.export_states()
    st.session_state["move_count"]  = game.move_count
    st.session_state["won"]         = game.is_solved()


# ---------------------------------------------------------------------------
# SVG helpers
# ---------------------------------------------------------------------------

def _xy(row: int, col: int) -> tuple[int, int]:
    return MARGIN_PX + col * CELL_PX, MARGIN_PX + row * CELL_PX


def _region_border_segs(region) -> list[tuple]:
    cs = set(region.cells)
    segs = []
    for r, c in region.cells:
        x, y = _xy(r, c)
        if (r - 1, c) not in cs: segs.append((x, y, x + CELL_PX, y))
        if (r + 1, c) not in cs: segs.append((x, y + CELL_PX, x + CELL_PX, y + CELL_PX))
        if (r, c - 1) not in cs: segs.append((x, y, x, y + CELL_PX))
        if (r, c + 1) not in cs: segs.append((x + CELL_PX, y, x + CELL_PX, y + CELL_PX))
    return segs


# ---------------------------------------------------------------------------
# SVG renderer
# ---------------------------------------------------------------------------

def render_svg(game: GameState, states: dict) -> str:
    board = game.board
    size  = board.size
    W = MARGIN_PX + size * CELL_PX + 4
    H = MARGIN_PX + size * CELL_PX + 4

    ln: list[str] = []
    ln.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'style="background:{COLORS["bg"]};display:block;font-family:Arial,sans-serif">'
    )

    # --- Cell backgrounds ---
    for r in range(size):
        for c in range(size):
            state = states.get((r, c), CellState.NEUTRAL)
            bg = {CellState.NEUTRAL:   COLORS["cell_neutral"],
                  CellState.ELIMINATED: COLORS["cell_elim"],
                  CellState.CIRCLED:   COLORS["cell_circle"]}[state]
            x, y = _xy(r, c)
            ln.append(f'<rect x="{x}" y="{y}" width="{CELL_PX}" height="{CELL_PX}" '
                      f'fill="{bg}" stroke="{COLORS["grid_thin"]}" stroke-width="1"/>')

    # --- Cell content (numbers + state decorations) ---
    for r in range(size):
        for c in range(size):
            cell  = board.get_cell(r, c)
            state = states.get((r, c), CellState.NEUTRAL)
            x, y  = _xy(r, c)
            cx    = x + CELL_PX // 2
            cy    = y + CELL_PX // 2 + 8

            if state == CellState.ELIMINATED:
                ln.append(f'<text x="{cx}" y="{cy}" text-anchor="middle" '
                          f'font-size="24" font-weight="bold" '
                          f'fill="{COLORS["text_elim"]}">{cell.value}</text>')
                ln.append(f'<line x1="{x+8}" y1="{y+8}" x2="{x+CELL_PX-8}" '
                          f'y2="{y+CELL_PX-8}" stroke="{COLORS["strike"]}" stroke-width="2"/>')

            elif state == CellState.CIRCLED:
                r2 = CELL_PX // 2 - 6
                ln.append(f'<ellipse cx="{cx}" cy="{cy-5}" rx="{r2}" ry="{r2}" '
                          f'fill="none" stroke="{COLORS["circle_stroke"]}" stroke-width="2.5"/>')
                ln.append(f'<text x="{cx}" y="{cy}" text-anchor="middle" '
                          f'font-size="24" font-weight="bold" '
                          f'fill="{COLORS["text_circle"]}">{cell.value}</text>')

            else:
                ln.append(f'<text x="{cx}" y="{cy}" text-anchor="middle" '
                          f'font-size="24" font-weight="bold" '
                          f'fill="{COLORS["text_neutral"]}">{cell.value}</text>')

    # --- Region borders (thick) ---
    for region in board.regions:
        for x1, y1, x2, y2 in _region_border_segs(region):
            ln.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                      f'stroke="{COLORS["region_border"]}" stroke-width="3"/>')

    # --- Region target labels ---
    for region in board.regions:
        lr, lc = region.label_cell()
        x, y   = _xy(lr, lc)
        ln.append(f'<text x="{x+3}" y="{y+12}" font-size="11" font-weight="bold" '
                  f'fill="{COLORS["region_label"]}">{region.target}</text>')

    # --- Row margin labels ---
    for r in range(size):
        x, y   = _xy(r, 0)
        cy     = y + CELL_PX // 2
        target  = board.row_targets[r]
        running = game.running_sum_row(r)
        ln.append(f'<text x="{MARGIN_PX-8}" y="{cy}" text-anchor="end" '
                  f'dominant-baseline="middle" font-size="15" font-weight="bold" '
                  f'fill="{COLORS["target"]}">{target}</text>')
        if running > 0:
            col = (COLORS["sum_ok"]   if running == target else
                   COLORS["sum_over"] if running > target  else
                   COLORS["sum_pending"])
            ln.append(f'<text x="{MARGIN_PX-8}" y="{cy+15}" text-anchor="end" '
                      f'font-size="11" fill="{col}">{running}</text>')

    # --- Column margin labels ---
    for c in range(size):
        x, y    = _xy(0, c)
        cx      = x + CELL_PX // 2
        target  = board.col_targets[c]
        running = game.running_sum_col(c)
        ln.append(f'<text x="{cx}" y="{MARGIN_PX-10}" text-anchor="middle" '
                  f'font-size="15" font-weight="bold" '
                  f'fill="{COLORS["target"]}">{target}</text>')
        if running > 0:
            col = (COLORS["sum_ok"]   if running == target else
                   COLORS["sum_over"] if running > target  else
                   COLORS["sum_pending"])
            ln.append(f'<text x="{cx+16}" y="{MARGIN_PX-10}" '
                      f'font-size="11" fill="{col}">{running}</text>')

    ln.append("</svg>")
    svg = "\n".join(ln)

    # Wrap SVG in a relative-positioned div, then layer HTML <a> tags on top.
    # st_click_detector reads the `id` attribute of clicked <a> elements.
    # Using href="#" prevents iframe navigation errors.
    parts = [f'<div style="position:relative;display:inline-block">{svg}']
    for r in range(size):
        for c in range(size):
            x, y = _xy(r, c)
            parts.append(
                f'<a href="#" id="cell_{r}_{c}" '
                f'style="position:absolute;left:{x}px;top:{y}px;'
                f'width:{CELL_PX}px;height:{CELL_PX}px;display:block;'
                f'cursor:pointer;"></a>'
            )
    parts.append("</div>")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Main Streamlit app
# ---------------------------------------------------------------------------

def main() -> None:
    st.set_page_config(page_title="Grid Puzzle", layout="centered")
    st.title("Grid Puzzle")

    # Board size selector
    size_choice = st.radio("Board size", ["6×6", "8×8"], horizontal=True)
    chosen_size = 6 if size_choice == "6×6" else 8

    if ("board_size" not in st.session_state
            or st.session_state["board_size"] != chosen_size):
        init_state(chosen_size)

    game   = get_game()
    board  = game.board
    size   = board.size
    states = st.session_state["cell_states"]

    # Controls
    c1, c2 = st.columns([1, 5])
    with c1:
        if st.button("↺ Reset", use_container_width=True):
            init_state(size)
            st.rerun()
    with c2:
        st.caption(
            "**1 click** → strikethrough  |  **2 clicks** → circle  |  "
            "**3 clicks** → neutral  |  Small red corner = region target"
        )

    if st.session_state.get("won"):
        st.success(f"🎉 Puzzle solved in {game.move_count} moves!")

    # SVG board with click detection
    total_h = MARGIN_PX + size * CELL_PX + 8
    svg     = render_svg(game, states)
    clicked = click_detector(svg, key="grid_clicks")

    if clicked and clicked.startswith("cell_"):
        parts = clicked.split("_")          # ["cell", r, c]
        game.cycle_cell(int(parts[1]), int(parts[2]))
        save_game(game)
        st.rerun()

    # Legend
    st.markdown("---")
    st.markdown(
        "Margin: **target** + "
        "<span style='color:#5050c8'>running sum</span> subscript "
        "(turns <span style='color:#1a961a'>green</span> ✓ or "
        "<span style='color:#c81e1e'>red</span> if over)",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
