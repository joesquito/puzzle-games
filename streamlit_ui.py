"""
Streamlit web interface for the grid puzzle game.

Renders the board as an SVG with an overlaid transparent button grid for
click detection. Cell states are stored in st.session_state.
"""
import streamlit as st
from puzzle.models import CellState, GameState
from puzzle.boards import get_board

# ---------------------------------------------------------------------------
# Layout constants (SVG pixels)
# ---------------------------------------------------------------------------
CELL_PX = 64
MARGIN_PX = 70
REGION_LABEL_SIZE = 11
CELL_FONT_SIZE = 22
MARGIN_FONT_SIZE = 14
SUBSCRIPT_FONT_SIZE = 11

COLORS = {
    "bg": "#f5f5f0",
    "cell_neutral": "#ffffff",
    "cell_elim": "#d4d4d0",
    "cell_circle": "#d2eaff",
    "grid_thin": "#c8c8c4",
    "region_border": "#323232",
    "text_neutral": "#1e1e1e",
    "text_elim": "#a0a0a0",
    "text_circle": "#1a64cc",
    "circle_stroke": "#1a64cc",
    "target": "#3c3c3c",
    "sum_ok": "#1a961a",
    "sum_over": "#c81e1e",
    "sum_pending": "#6464c8",
    "region_label": "#b43c14",
    "strike": "#a0a0a0",
}


# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------

def init_state(size: int) -> None:
    """Initialise or reinitialise session state for a given board size."""
    board = get_board(size)
    st.session_state["game_board_size"] = size
    st.session_state["cell_states"] = {
        (r, c): CellState.NEUTRAL
        for r in range(size)
        for c in range(size)
    }
    st.session_state["move_count"] = 0
    st.session_state["won"] = False
    # Cache board-level data (immutable after init)
    st.session_state["board"] = board


def get_game() -> GameState:
    """Reconstruct a GameState from session_state."""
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
# SVG rendering
# ---------------------------------------------------------------------------

def _cell_xy(row: int, col: int) -> tuple[int, int]:
    return MARGIN_PX + col * CELL_PX, MARGIN_PX + row * CELL_PX


def _region_border_segs(region, _size: int) -> list[tuple]:
    cell_set = set(region.cells)
    segs = []
    for (r, c) in region.cells:
        x, y = _cell_xy(r, c)
        if (r - 1, c) not in cell_set:
            segs.append((x, y, x + CELL_PX, y))
        if (r + 1, c) not in cell_set:
            segs.append((x, y + CELL_PX, x + CELL_PX, y + CELL_PX))
        if (r, c - 1) not in cell_set:
            segs.append((x, y, x, y + CELL_PX))
        if (r, c + 1) not in cell_set:
            segs.append((x + CELL_PX, y, x + CELL_PX, y + CELL_PX))
    return segs


def render_svg(game: GameState) -> str:
    board = game.board
    size = board.size
    total_w = MARGIN_PX + size * CELL_PX + 10
    total_h = MARGIN_PX + size * CELL_PX + 10

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{total_w}" height="{total_h}" '
        f'style="background:{COLORS["bg"]};display:block;">',
    ]

    # Cell backgrounds
    for r in range(size):
        for c in range(size):
            state = st.session_state["cell_states"].get((r, c), CellState.NEUTRAL)
            bg = {
                CellState.NEUTRAL: COLORS["cell_neutral"],
                CellState.ELIMINATED: COLORS["cell_elim"],
                CellState.CIRCLED: COLORS["cell_circle"],
            }[state]
            x, y = _cell_xy(r, c)
            lines.append(
                f'<rect x="{x}" y="{y}" width="{CELL_PX}" height="{CELL_PX}" '
                f'fill="{bg}" stroke="{COLORS["grid_thin"]}" stroke-width="1"/>'
            )

    # Cell content
    for r in range(size):
        for c in range(size):
            cell = board.get_cell(r, c)
            state = st.session_state["cell_states"].get((r, c), CellState.NEUTRAL)
            x, y = _cell_xy(r, c)
            cx = x + CELL_PX // 2
            cy = y + CELL_PX // 2 + 8

            if state == CellState.ELIMINATED:
                lines.append(
                    f'<text x="{cx}" y="{cy}" text-anchor="middle" '
                    f'font-size="{CELL_FONT_SIZE}" font-family="Arial" font-weight="bold" '
                    f'fill="{COLORS["text_elim"]}">{cell.value}</text>'
                )
                # Strikethrough diagonal line
                lines.append(
                    f'<line x1="{x+8}" y1="{y+8}" x2="{x+CELL_PX-8}" y2="{y+CELL_PX-8}" '
                    f'stroke="{COLORS["strike"]}" stroke-width="2"/>'
                )
            elif state == CellState.CIRCLED:
                lines.append(
                    f'<ellipse cx="{cx}" cy="{cy - 4}" rx="{CELL_PX//2-6}" ry="{CELL_PX//2-6}" '
                    f'fill="none" stroke="{COLORS["circle_stroke"]}" stroke-width="2.5"/>'
                )
                lines.append(
                    f'<text x="{cx}" y="{cy}" text-anchor="middle" '
                    f'font-size="{CELL_FONT_SIZE}" font-family="Arial" font-weight="bold" '
                    f'fill="{COLORS["text_circle"]}">{cell.value}</text>'
                )
            else:
                lines.append(
                    f'<text x="{cx}" y="{cy}" text-anchor="middle" '
                    f'font-size="{CELL_FONT_SIZE}" font-family="Arial" font-weight="bold" '
                    f'fill="{COLORS["text_neutral"]}">{cell.value}</text>'
                )

    # Region borders (thick)
    for region in board.regions:
        for x1, y1, x2, y2 in _region_border_segs(region, size):
            lines.append(
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                f'stroke="{COLORS["region_border"]}" stroke-width="3"/>'
            )

    # Region target labels
    for region in board.regions:
        lr, lc = region.label_cell()
        x, y = _cell_xy(lr, lc)
        lines.append(
            f'<text x="{x+3}" y="{y+REGION_LABEL_SIZE+1}" '
            f'font-size="{REGION_LABEL_SIZE}" font-family="Arial" font-weight="bold" '
            f'fill="{COLORS["region_label"]}">{region.target}</text>'
        )

    # Row margin labels (target + running sum subscript)
    for r in range(size):
        x, y = _cell_xy(r, 0)
        cy = y + CELL_PX // 2
        target = board.row_targets[r]
        running = game.running_sum_row(r)

        lines.append(
            f'<text x="{MARGIN_PX - 8}" y="{cy}" text-anchor="end" '
            f'dominant-baseline="middle" font-size="{MARGIN_FONT_SIZE}" '
            f'font-family="Arial" fill="{COLORS["target"]}">{target}</text>'
        )
        if running > 0:
            color = (COLORS["sum_ok"] if running == target
                     else COLORS["sum_over"] if running > target
                     else COLORS["sum_pending"])
            lines.append(
                f'<text x="{MARGIN_PX - 8}" y="{cy + 14}" text-anchor="end" '
                f'font-size="{SUBSCRIPT_FONT_SIZE}" font-family="Arial" '
                f'fill="{color}">{running}</text>'
            )

    # Column margin labels
    for c in range(size):
        x, y = _cell_xy(0, c)
        cx = x + CELL_PX // 2
        target = board.col_targets[c]
        running = game.running_sum_col(c)

        lines.append(
            f'<text x="{cx}" y="{MARGIN_PX - 8}" text-anchor="middle" '
            f'font-size="{MARGIN_FONT_SIZE}" font-family="Arial" '
            f'fill="{COLORS["target"]}">{target}</text>'
        )
        if running > 0:
            color = (COLORS["sum_ok"] if running == target
                     else COLORS["sum_over"] if running > target
                     else COLORS["sum_pending"])
            lines.append(
                f'<text x="{cx + 14}" y="{MARGIN_PX - 8}" text-anchor="start" '
                f'font-size="{SUBSCRIPT_FONT_SIZE}" font-family="Arial" '
                f'fill="{color}">{running}</text>'
            )

    lines.append("</svg>")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main Streamlit app
# ---------------------------------------------------------------------------

def main() -> None:
    st.set_page_config(page_title="Grid Puzzle", layout="centered")
    st.title("Grid Puzzle")

    # --- Board size selector ---
    size_choice = st.radio("Board size", ["6×6", "8×8"], horizontal=True)
    chosen_size = 6 if size_choice == "6×6" else 8

    # (Re)init if size changed or first run
    if ("game_board_size" not in st.session_state
            or st.session_state["game_board_size"] != chosen_size):
        init_state(chosen_size)
        st.rerun()

    game = get_game()
    board = game.board
    size = board.size

    # --- Controls row ---
    col_reset, col_info = st.columns([1, 4])
    with col_reset:
        if st.button("Reset", use_container_width=True):
            init_state(size)
            st.rerun()
    with col_info:
        st.caption(
            "**Click once** → strike through (eliminate)  |  "
            "**Click twice** → circle (include in sum)  |  "
            "**Click thrice** → reset to neutral"
        )

    won = st.session_state.get("won", False)
    if won:
        st.success(f"Puzzle solved in {game.move_count} moves! 🎉")

    # --- SVG board ---
    svg_html = render_svg(game)
    total_w = MARGIN_PX + size * CELL_PX + 10
    total_h = MARGIN_PX + size * CELL_PX + 10
    st.markdown(svg_html, unsafe_allow_html=True)

    # --- Transparent button grid overlay ---
    # We render buttons in a grid that sits visually below the SVG but logically
    # maps 1:1 to cells. CSS absolute positioning would be ideal but Streamlit
    # doesn't support it directly, so we use a plain st.columns grid with
    # compact buttons styled to look invisible until interacted with.
    st.markdown("""
    <style>
    div[data-testid="column"] > div > div > button {
        width: 100%;
        min-height: 42px;
        padding: 2px 0;
        background: transparent;
        border: none;
        color: transparent;
        font-size: 10px;
    }
    div[data-testid="column"] > div > div > button:hover {
        background: rgba(100,150,255,0.08);
        border: none;
    }
    </style>
    """, unsafe_allow_html=True)

    for r in range(size):
        cols = st.columns(size, gap="small")
        for c in range(size):
            with cols[c]:
                state = st.session_state["cell_states"].get((r, c), CellState.NEUTRAL)
                label = {
                    CellState.NEUTRAL: "·",
                    CellState.ELIMINATED: "✕",
                    CellState.CIRCLED: "○",
                }[state]
                btn_key = f"cell_{r}_{c}"
                if st.button(label, key=btn_key, use_container_width=True):
                    game.cycle_cell(r, c)
                    save_game(game)
                    st.rerun()

    # --- Legend ---
    st.markdown("---")
    st.markdown(
        "**Legend:** "
        "<span style='color:#1e1e1e'>Normal</span> = neutral &nbsp;|&nbsp; "
        "<span style='color:#a0a0a0;text-decoration:line-through'>Struck</span> = eliminated &nbsp;|&nbsp; "
        "<span style='color:#1a64cc'>**Circled**</span> = included in sum",
        unsafe_allow_html=True,
    )
    st.markdown(
        "Margin numbers: **target sum** (large) / "
        "<span style='font-size:0.85em;color:#1a961a'>running sum</span> (small subscript). "
        "Small <span style='color:#b43c14'>red corner labels</span> = region targets.",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
