"""
Streamlit web interface for the grid puzzle game.

Each cell is a styled st.button. Region borders, cell colours, and running
sum margins are all driven by per-button CSS targeting Streamlit's
st-key-* classes (supported since Streamlit ≥ 1.29).
"""
import streamlit as st
from puzzle.models import CellState, GameState
from puzzle.boards import get_board

CELL_H = 60   # px height of each cell button


# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------

def init_state(size: int) -> None:
    board = get_board(size)
    st.session_state.update({
        "board_size": size,
        "board": board,
        "cell_states": {(r, c): CellState.NEUTRAL
                        for r in range(size) for c in range(size)},
        "move_count": 0,
        "won": False,
    })


def get_game() -> GameState:
    board = st.session_state["board"]
    game = GameState(board=board)
    game.import_states(st.session_state["cell_states"])
    game.move_count = st.session_state["move_count"]
    return game


def save_game(game: GameState) -> None:
    st.session_state["cell_states"] = game.export_states()
    st.session_state["move_count"] = game.move_count
    st.session_state["won"] = game.is_solved()


# ---------------------------------------------------------------------------
# CSS generation
# ---------------------------------------------------------------------------

def build_css(board, states: dict) -> str:
    size = board.size
    parts: list[str] = []

    # Base styles: collapse column gaps so cell borders touch
    parts.append(f"""
<style>
/* Collapse Streamlit column gaps for the game grid */
.game-grid .stColumns {{
    gap: 0 !important;
}}
.game-grid .stColumn {{
    padding: 0 !important;
    min-width: 0 !important;
}}
/* Per-cell button base */
.game-grid button {{
    border-radius: 0 !important;
    width: 100% !important;
    height: {CELL_H}px !important;
    min-height: {CELL_H}px !important;
    padding: 0 !important;
    font-size: 20px !important;
    font-weight: bold !important;
    line-height: 1 !important;
    white-space: pre-line !important;
}}
</style>
""")

    for r in range(size):
        for c in range(size):
            key = f"cell_{r}_{c}"
            state = states.get((r, c), CellState.NEUTRAL)
            region = board.region_for_cell(r, c)
            cell_set = set(region.cells) if region else set()

            bg, fg = {
                CellState.NEUTRAL:    ("#ffffff", "#1e1e1e"),
                CellState.ELIMINATED: ("#d8d8d5", "#999999"),
                CellState.CIRCLED:    ("#cce5ff", "#1460bb"),
            }[state]

            def border(side_r, side_c):
                return ("3px solid #1a1a1a" if (side_r, side_c) not in cell_set
                        else "1px solid #c0bfba")

            bt = border(r - 1, c)
            bb = border(r + 1, c)
            bl = border(r, c - 1)
            br = border(r, c + 1)

            parts.append(f"""<style>
.st-key-{key} button {{
    background: {bg} !important;
    color: {fg} !important;
    border-top: {bt} !important;
    border-bottom: {bb} !important;
    border-left: {bl} !important;
    border-right: {br} !important;
}}
.st-key-{key} button:hover {{
    filter: brightness(0.93) !important;
    background: {bg} !important;
}}
</style>""")

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Cell label
# ---------------------------------------------------------------------------

def cell_label(board, states: dict, r: int, c: int) -> str:
    cell = board.get_cell(r, c)
    state = states.get((r, c), CellState.NEUTRAL)
    region = board.region_for_cell(r, c)

    top_line = ""
    if region and region.label_cell() == (r, c):
        top_line = f"[{region.target}]\n"

    if state == CellState.ELIMINATED:
        return f"{top_line}–{cell.value}–"
    elif state == CellState.CIRCLED:
        return f"{top_line}({cell.value})"
    else:
        return f"{top_line}{cell.value}"


# ---------------------------------------------------------------------------
# Margin helpers
# ---------------------------------------------------------------------------

def margin_html(target: int, running: int) -> str:
    if running == 0:
        sub = ""
    elif running == target:
        sub = f'<sub style="color:#1a961a;font-size:0.7em">{running}</sub>'
    elif running > target:
        sub = f'<sub style="color:#c81e1e;font-size:0.7em">{running}</sub>'
    else:
        sub = f'<sub style="color:#6464c8;font-size:0.7em">{running}</sub>'
    return f'<span style="font-weight:bold;font-size:1em">{target}</span>{sub}'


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

    game = get_game()
    board = game.board
    size = board.size
    states = st.session_state["cell_states"]

    # Controls row
    c1, c2 = st.columns([1, 5])
    with c1:
        if st.button("↺ Reset", use_container_width=True):
            init_state(size)
            st.rerun()
    with c2:
        st.caption(
            "**1 click** → –strike– &nbsp;|&nbsp; "
            "**2 clicks** → (circle) &nbsp;|&nbsp; "
            "**3 clicks** → neutral &nbsp;|&nbsp; "
            "Corner **[N]** = region target"
        )

    if st.session_state.get("won"):
        st.success(f"🎉 Puzzle solved in {game.move_count} moves!")

    # Inject per-cell CSS
    st.markdown(build_css(board, states), unsafe_allow_html=True)

    # ---- Column margin header row ----
    margin_cols = st.columns([1] + [1] * size, gap="small")
    with margin_cols[0]:
        st.markdown("<div style='height:30px'></div>", unsafe_allow_html=True)
    for c in range(size):
        with margin_cols[c + 1]:
            html = margin_html(board.col_targets[c], game.running_sum_col(c))
            st.markdown(
                f'<div style="text-align:center;font-size:14px;padding:2px 0">{html}</div>',
                unsafe_allow_html=True,
            )

    # ---- Cell grid rows ----
    with st.container():
        st.markdown('<div class="game-grid">', unsafe_allow_html=True)
        for r in range(size):
            row_cols = st.columns([1] + [1] * size, gap="small")

            # Row margin
            with row_cols[0]:
                html = margin_html(board.row_targets[r], game.running_sum_row(r))
                st.markdown(
                    f'<div style="text-align:right;font-size:14px;'
                    f'height:{CELL_H}px;line-height:{CELL_H}px;padding-right:6px">'
                    f'{html}</div>',
                    unsafe_allow_html=True,
                )

            # Cell buttons
            for c in range(size):
                with row_cols[c + 1]:
                    key = f"cell_{r}_{c}"
                    label = cell_label(board, states, r, c)
                    if st.button(label, key=key, use_container_width=True):
                        game.cycle_cell(r, c)
                        save_game(game)
                        st.rerun()

        st.markdown('</div>', unsafe_allow_html=True)

    # Legend
    st.markdown("---")
    st.markdown(
        "**States:** `5` neutral &nbsp;·&nbsp; `–5–` eliminated &nbsp;·&nbsp; `(5)` circled  \n"
        "**Margins:** target (large) + "
        "<span style='color:#6464c8'>running sum</span> subscript — "
        "turns <span style='color:#1a961a'>green</span> when correct, "
        "<span style='color:#c81e1e'>red</span> if over",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
