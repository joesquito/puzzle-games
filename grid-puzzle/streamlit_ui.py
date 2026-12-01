"""
Streamlit web interface for the grid puzzle game.

The board is rendered by a minimal custom component (_board_component/)
that uses the Streamlit component postMessage protocol to return click
events bidirectionally.  No third-party click-detection packages needed.

Run:  streamlit run streamlit_ui.py
"""
import streamlit as st
import streamlit.components.v1 as components
from pathlib import Path

from puzzle.models import CellState, GameState
from puzzle.boards import get_board, list_puzzles
import state_store as store

# ---------------------------------------------------------------------------
# Custom board component
# ---------------------------------------------------------------------------
_COMPONENT_DIR = Path(__file__).parent / "_board_component"
_board_component = components.declare_component(
    "grid_puzzle_board", path=str(_COMPONENT_DIR)
)


# ---------------------------------------------------------------------------
# Username / session sidebar
# ---------------------------------------------------------------------------

def _sidebar_login() -> bool:
    """Render the sidebar user panel.  Returns True when a user is logged in."""
    with st.sidebar:
        st.header("Player")

        if "username" not in st.session_state:
            st.caption(
                "Enter a username to save your progress. "
                "Use the same name (and passphrase, if set) next time to pick up where you left off."
            )
            username   = st.text_input("Username", key="_username_input",
                                       placeholder="e.g. alice")
            passphrase = st.text_input("Passphrase *(optional)*",
                                       key="_passphrase_input",
                                       type="password",
                                       placeholder="leave blank for no passphrase")
            st.caption(
                ":lock: The passphrase is **never stored** — only a derived key "
                "is saved. If you forget it your progress cannot be recovered."
            )
            if st.button("Start", width="stretch"):
                username = username.strip()
                if username:
                    _do_login(username, passphrase=passphrase)
                    st.rerun()
                else:
                    st.warning("Please enter a username.")
            st.markdown("---")
            st.caption("You can also play as a guest (progress not saved).")
            if st.button("Play as guest", width="stretch"):
                _do_login("guest", guest=True)
                st.rerun()
            return False

        # ── Logged in ─────────────────────────────────────────────────────
        username   = st.session_state["username"]
        has_phrase = st.session_state.get("has_passphrase", False)
        tag        = " *(guest)*" if st.session_state.get("is_guest") else (
                     " :lock:" if has_phrase else "")
        st.markdown(f"**{username}**{tag}")

        session  = st.session_state["store_session"]
        n_solved = len(session.get("solved", []))
        st.caption(f"Puzzles solved: {n_solved}")

        if st.button("Change user", width="stretch"):
            for k in ("username", "store_session", "store_key", "is_guest",
                      "has_passphrase"):
                st.session_state.pop(k, None)
            _forget_board()
            st.rerun()

        return True


def _do_login(username: str, *, passphrase: str = "", guest: bool = False) -> None:
    if guest:
        key     = f"guest_{id(st.session_state)}"   # ephemeral per-tab key
        session = {"solved": [], "in_progress": {}, "last_puzzle": None}
    else:
        key     = store.session_key_for_username(username, passphrase)
        session = store.load_session(key)

    _forget_board()   # the next run loads this user's own board
    st.session_state["username"]       = username
    st.session_state["store_key"]      = key
    st.session_state["store_session"]  = session
    st.session_state["is_guest"]       = guest
    st.session_state["has_passphrase"] = bool(passphrase and not guest)

    # Reopen where this player left off.  The size and difficulty radios
    # haven't been drawn yet in this run, so their values can be set here.
    size, index, diff = store.load_last_puzzle(session)
    if size not in (6, 8):
        size, index, diff = 6, 0, None
    st.session_state["size_radio"] = f"{size}×{size}"
    st.session_state["diff_radio"] = diff.capitalize() if diff else "Any"
    st.session_state["restore_index"] = index


def _forget_board() -> None:
    """Drop the loaded board so the next run reloads it for the current user."""
    for k in ("board_size", "diff_filter", "filtered_pos", "board",
              "cell_states", "move_count", "won"):
        st.session_state.pop(k, None)


def _persist() -> None:
    """Write current store_session to disk (no-op for guests)."""
    if st.session_state.get("is_guest"):
        return
    key     = st.session_state.get("store_key")
    session = st.session_state.get("store_session")
    if key and session is not None:
        store.save_session(key, session)


# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------

def init_state(size: int, puzzle_index: int = 0,
               restore: bool = True) -> None:
    board = get_board(size, puzzle_index)
    cell_states = {(r, c): CellState.NEUTRAL
                   for r in range(size) for c in range(size)}
    move_count = 0

    won_flag = False
    session  = st.session_state.get("store_session")

    if restore and session is not None:
        saved = store.load_progress(session, size, puzzle_index)
        if saved is not None:
            cell_states, move_count, won_flag = saved
    elif not restore and session is not None:
        # Reset: wipe saved state for this puzzle
        store.clear_puzzle(session, size, puzzle_index)
        _persist()

    st.session_state.update({
        "board_size":    size,
        "puzzle_index":  puzzle_index,
        "board":         board,
        "cell_states":   cell_states,
        "move_count":    move_count,
        "won":           won_flag,
        "click_seq":     0,
        # A new widget key for every board load or reset.  Streamlit keeps a
        # widget's last value per key, so reusing one key would replay the
        # previous board's last click onto the new board.
        "board_nonce":   st.session_state.get("board_nonce", 0) + 1,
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
    won = game.is_solved()
    st.session_state["won"] = won

    session = st.session_state.get("store_session")
    if session is not None:
        size  = st.session_state["board_size"]
        index = st.session_state["puzzle_index"]
        if won:
            store.mark_solved(session, size, index,
                              game.export_states(), game.move_count)
        else:
            store.save_progress(session, size, index,
                                game.export_states(), game.move_count)
        _persist()


# ---------------------------------------------------------------------------
# Board args builder
# ---------------------------------------------------------------------------

def _board_args(game: GameState) -> dict:
    board  = game.board
    size   = board.size
    states = game.export_states()

    label_cells: dict[tuple, int] = {}
    for region in board.regions:
        lr, lc = region.label_cell()
        label_cells[(lr, lc)] = region.target

    cells = []
    for r in range(size):
        for c in range(size):
            cell = board.get_cell(r, c)
            cells.append({
                "value":        cell.value,
                "region_label": label_cells.get((r, c)),
            })

    cell_states = {
        f"{r}_{c}": states[(r, c)].name.lower()
        for r in range(size) for c in range(size)
    }

    region_borders: dict[str, dict] = {}
    for r in range(size):
        for c in range(size):
            reg = board.region_for_cell(r, c)
            def _same(r2: int, c2: int) -> bool:
                if 0 <= r2 < size and 0 <= c2 < size:
                    return board.region_for_cell(r2, c2) is reg
                return False
            region_borders[f"{r}_{c}"] = {
                "top":    not _same(r - 1, c),
                "bottom": not _same(r + 1, c),
                "left":   not _same(r, c - 1),
                "right":  not _same(r, c + 1),
            }

    return {
        "size":           size,
        "cells":          cells,
        "cell_states":    cell_states,
        "row_targets":    list(board.row_targets),
        "col_targets":    list(board.col_targets),
        "row_sums":       [game.running_sum_row(r) for r in range(size)],
        "col_sums":       [game.running_sum_col(c) for c in range(size)],
        "region_borders": region_borders,
        "click_seq":      st.session_state.get("click_seq", 0),
        "locked":         bool(st.session_state.get("won")),
    }


# ---------------------------------------------------------------------------
# Board fragment — reruns in isolation on every cell click, so the outer
# page (and its set_page_config title) is never touched during gameplay.
# ---------------------------------------------------------------------------

@st.fragment
def board_fragment() -> None:
    if st.session_state.get("won"):
        st.success(f"🎉 Puzzle solved in {st.session_state['move_count']} moves!")

    game    = get_game()
    size    = game.board.size
    board_h = 64 + size * 68 + 20
    key     = f"board_grid_{st.session_state['board_nonce']}"
    result  = _board_component(**_board_args(game), key=key,
                               default=None, height=board_h)

    click_seq = st.session_state.get("click_seq", 0)
    if result and isinstance(result, dict):
        if result.get("seq", 0) > click_seq:
            st.session_state["click_seq"] = result["seq"]
            if st.session_state.get("won"):
                return   # solved boards are read-only until Reset
            r_str, c_str = result["cell"].split("_")
            game.cycle_cell(int(r_str), int(c_str))
            save_game(game)
            if st.session_state["won"]:
                # Full rerun so the page-level ✅ badge updates too.
                st.rerun()
            try:
                st.rerun(scope="fragment")
            except st.errors.StreamlitAPIException:
                st.rerun()


# ---------------------------------------------------------------------------
# Main Streamlit app
# ---------------------------------------------------------------------------

def main() -> None:
    st.set_page_config(page_title="Grid Puzzle", layout="centered")
    st.title("Grid Puzzle")

    logged_in = _sidebar_login()
    if not logged_in:
        st.info("Enter a username in the sidebar to start playing.")
        return

    # ── Top controls: size + difficulty filter ────────────────────────────
    col_size, col_diff = st.columns([1, 2])
    with col_size:
        size_choice = st.radio("Size", ["6×6", "8×8"], horizontal=True,
                               label_visibility="collapsed", key="size_radio")
    with col_diff:
        diff_choice = st.radio(
            "Difficulty", ["Any", "Easy", "Medium", "Hard"],
            horizontal=True, label_visibility="collapsed", key="diff_radio",
        )

    chosen_size = 6 if size_choice == "6×6" else 8
    diff_filter = None if diff_choice == "Any" else diff_choice.lower()

    # Compute the filtered list of puzzle indices for navigation
    filtered = list_puzzles(chosen_size, diff_filter)
    if not filtered:
        filtered = list_puzzles(chosen_size)  # fallback: ignore filter

    # Detect size or difficulty change → reinitialise at puzzle 0 (or, right
    # after login, at the puzzle the player was last on)
    prev_size   = st.session_state.get("board_size")
    prev_filter = st.session_state.get("diff_filter")
    if prev_size != chosen_size or prev_filter != diff_filter:
        restore = st.session_state.pop("restore_index", None)
        pos = filtered.index(restore) if restore in filtered else 0
        st.session_state["diff_filter"]  = diff_filter
        st.session_state["filtered_pos"] = pos
        init_state(chosen_size, filtered[pos])

    filtered_pos = st.session_state.get("filtered_pos", 0)
    filtered_pos = max(0, min(filtered_pos, len(filtered) - 1))
    puzzle_index = filtered[filtered_pos]

    # Save navigation position to store
    session = st.session_state.get("store_session")
    if session is not None:
        before = session.get("last_puzzle")
        store.save_last_puzzle(session, chosen_size, puzzle_index, diff_filter)
        if session["last_puzzle"] != before:
            _persist()   # remember it even if no cell is clicked

    # ── Puzzle navigation row ─────────────────────────────────────────────
    from puzzle.puzzle_catalog import CATALOG  # noqa: PLC0415
    current_diff = CATALOG[chosen_size][puzzle_index]["difficulty"]

    solved_flag  = store.is_solved(session or {}, chosen_size, puzzle_index)
    diff_badge   = ("🟢 easy"   if current_diff == "easy"   else
                    "🟡 medium" if current_diff == "medium" else
                    "🔴 hard")
    solved_badge = " ✅" if solved_flag else ""

    nav_prev, nav_label, nav_next, nav_reset = st.columns([1, 3, 1, 1])
    with nav_prev:
        if st.button("← Prev", width="stretch",
                     disabled=filtered_pos == 0):
            filtered_pos -= 1
            st.session_state["filtered_pos"] = filtered_pos
            init_state(chosen_size, filtered[filtered_pos])
            st.rerun()
    with nav_label:
        st.markdown(
            f"<div style='text-align:center;padding-top:6px'>"
            f"Puzzle {filtered_pos + 1} of {len(filtered)} &nbsp;"
            f"{diff_badge}{solved_badge}"
            f"</div>",
            unsafe_allow_html=True,
        )
    with nav_next:
        if st.button("Next →", width="stretch",
                     disabled=filtered_pos == len(filtered) - 1):
            filtered_pos += 1
            st.session_state["filtered_pos"] = filtered_pos
            init_state(chosen_size, filtered[filtered_pos])
            st.rerun()
    with nav_reset:
        if st.button("Reset", icon=":material/restart_alt:", width="stretch"):
            init_state(chosen_size, puzzle_index, restore=False)
            st.rerun()

    # Hint line
    st.caption(
        "**1 click** → strikethrough  |  **2 clicks** → circle  |  "
        "**3 clicks** → neutral  |  Small red corner = region target"
    )

    # ── Board (fragment: reruns on clicks without touching the page title) ──
    board_fragment()

    # ── Legend ────────────────────────────────────────────────────────────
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
