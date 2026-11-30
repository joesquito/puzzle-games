"""Persistent puzzle progress storage.

Save file: ~/.claud-games/save.json

Session keys:
  "pygame"        – desktop (pygame) session, always the same
  12-char hex     – streamlit session, derived from username via SHA-256

Puzzle key format: "v2_6x6_3" (catalog version, size, index)

Session dict schema:
  {
    "solved":      ["v2_6x6_0", "v2_8x8_2", ...],
    "in_progress": {
      "v2_6x6_1": {"states": {"0_2": "circled", "1_1": "eliminated"},
              "moves": 7, "solved": false},
      ...
    },
    "last_puzzle": {"size": 6, "index": 1, "diff_filter": null}
  }
"""
import hashlib
import json
import os
import tempfile
import threading
import time
from pathlib import Path

from puzzle.models import CellState

_SAVE_DIR  = Path.home() / ".claud-games"
_SAVE_FILE = _SAVE_DIR / "save.json"

PYGAME_KEY = "pygame"

# ---------------------------------------------------------------------------
# File I/O
# ---------------------------------------------------------------------------

# Streamlit serves every browser session from threads in one process, and
# each save is read-modify-write of the whole file, so serialise them.
_LOCK = threading.Lock()


def _load_file() -> dict:
    try:
        return json.loads(_SAVE_FILE.read_text())
    except FileNotFoundError:
        return {"sessions": {}}
    except (json.JSONDecodeError, UnicodeDecodeError):
        # Move a damaged file aside rather than letting the next save
        # overwrite every player's progress with an empty file.
        try:
            _SAVE_FILE.replace(
                _SAVE_FILE.with_name(f"save.json.corrupt-{int(time.time())}"))
        except OSError:
            pass
        return {"sessions": {}}


def _write_file(data: dict) -> None:
    """Write atomically: a crash mid-write leaves the old file intact."""
    _SAVE_DIR.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=_SAVE_DIR, prefix="save.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, _SAVE_FILE)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Session key
# ---------------------------------------------------------------------------

def session_key_for_username(username: str, passphrase: str = "") -> str:
    """Return a stable 12-char hex session key.

    Derivation (passphrase provided):
        inner = sha256(passphrase)          # isolate passphrase first
        key   = sha256(username + ":" + inner)[:12]

    Without passphrase, falls back to sha256(username)[:12].
    The passphrase is never stored — only the derived key is written to disk.
    """
    name = username.strip().lower()
    if passphrase:
        inner = hashlib.sha256(passphrase.encode()).hexdigest()
        return hashlib.sha256(f"{name}:{inner}".encode()).hexdigest()[:12]
    return hashlib.sha256(name.encode()).hexdigest()[:12]


# ---------------------------------------------------------------------------
# Puzzle key
# ---------------------------------------------------------------------------

def _catalog_version() -> int:
    try:
        from puzzle.puzzle_catalog import CATALOG_VERSION
        return CATALOG_VERSION
    except ImportError:
        return 0


def puzzle_key(size: int, index: int) -> str:
    # Keyed on the catalog version so progress saved against an older
    # catalog is never painted onto a different puzzle with the same number.
    return f"v{_catalog_version()}_{size}x{size}_{index}"


# ---------------------------------------------------------------------------
# Load / save whole session
# ---------------------------------------------------------------------------

def load_session(key: str) -> dict:
    """Return the mutable session dict for *key* (empty dict if new)."""
    with _LOCK:
        data = _load_file()
    raw  = data.get("sessions", {}).get(key, {})
    # Ensure expected keys exist
    raw.setdefault("solved",      [])
    raw.setdefault("in_progress", {})
    raw.setdefault("last_puzzle", None)
    return raw


def save_session(key: str, session: dict) -> None:
    """Persist the session dict for *key*, leaving other players' data alone."""
    with _LOCK:
        data = _load_file()
        data.setdefault("sessions", {})[key] = session
        _write_file(data)


# ---------------------------------------------------------------------------
# Solved tracking
# ---------------------------------------------------------------------------

def mark_solved(session: dict, size: int, index: int,
                states: dict, move_count: int) -> None:
    """Record a puzzle as solved, keeping the final board state for display."""
    pk = puzzle_key(size, index)
    if pk not in session["solved"]:
        session["solved"].append(pk)
    # Keep the solved cell states so the board can be shown completed on return
    session["in_progress"][pk] = {
        "states": _states_to_json(states),
        "moves":  move_count,
        "solved": True,
    }


def clear_puzzle(session: dict, size: int, index: int) -> None:
    """Remove solved/progress record for a puzzle (called on reset)."""
    pk = puzzle_key(size, index)
    session["solved"] = [s for s in session["solved"] if s != pk]
    session["in_progress"].pop(pk, None)


def is_solved(session: dict, size: int, index: int) -> bool:
    return puzzle_key(size, index) in session["solved"]


# ---------------------------------------------------------------------------
# In-progress cell states
# ---------------------------------------------------------------------------

def _states_to_json(states: dict) -> dict:
    """Convert {(r,c): CellState} → {"r_c": "circled"} for JSON storage."""
    result = {}
    for (r, c), state in states.items():
        if state != CellState.NEUTRAL:
            result[f"{r}_{c}"] = state.name.lower()
    return result


def _states_from_json(raw: dict, size: int) -> dict:
    """Convert {"r_c": "circled"} back to {(r,c): CellState}."""
    name_map = {s.name.lower(): s for s in CellState}
    states = {(r, c): CellState.NEUTRAL for r in range(size) for c in range(size)}
    for key, val in raw.items():
        r_str, c_str = key.split("_")
        states[(int(r_str), int(c_str))] = name_map.get(val, CellState.NEUTRAL)
    return states


def save_progress(session: dict, size: int, index: int,
                  states: dict, move_count: int) -> None:
    """Store partial progress for a puzzle (skip if all neutral)."""
    pk       = puzzle_key(size, index)
    as_json  = _states_to_json(states)
    if as_json:
        session["in_progress"][pk] = {"states": as_json, "moves": move_count}
    else:
        session["in_progress"].pop(pk, None)


def load_progress(session: dict, size: int, index: int) -> tuple | None:
    """Return (states_dict, move_count, was_solved) or None if no saved progress."""
    pk  = puzzle_key(size, index)
    raw = session["in_progress"].get(pk)
    if raw is None:
        return None
    states = _states_from_json(raw.get("states", {}), size)
    return states, raw.get("moves", 0), raw.get("solved", False)


# ---------------------------------------------------------------------------
# Last-visited puzzle (navigation restore)
# ---------------------------------------------------------------------------

def save_last_puzzle(session: dict, size: int, index: int,
                     diff_filter: str | None) -> None:
    session["last_puzzle"] = {
        "size": size, "index": index, "diff_filter": diff_filter
    }


def load_last_puzzle(session: dict) -> tuple:
    """Return (size, index, diff_filter) or defaults (6, 0, None)."""
    lp = session.get("last_puzzle") or {}
    return lp.get("size", 6), lp.get("index", 0), lp.get("diff_filter")
