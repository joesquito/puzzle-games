"""Pre-built puzzle board definitions and the build_board() factory."""
from collections import deque
from .models import Cell, CellState, Region, Board


def _assert_regions_connected(region_specs) -> None:
    """Raise AssertionError if any region has disconnected cells."""
    for rspec in region_specs:
        cells = [tuple(c) for c in rspec["cells"]]
        cell_set = set(cells)
        visited: set = set()
        q: deque = deque([cells[0]])
        visited.add(cells[0])
        while q:
            r, c = q.popleft()
            for nr, nc in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)):
                if (nr,nc) in cell_set and (nr,nc) not in visited:
                    visited.add((nr,nc))
                    q.append((nr,nc))
        assert visited == cell_set, (
            f"Region {rspec['id']} is disconnected: "
            f"unreachable cells = {cell_set - visited}"
        )

# ---------------------------------------------------------------------------
# Layout A — original (used by generate_boards.py and as fallback)
# ---------------------------------------------------------------------------

MASK_6 = [
    [1, 1, 0, 0, 1, 0],
    [0, 0, 1, 1, 0, 1],
    [1, 0, 0, 1, 1, 0],
    [0, 1, 1, 0, 0, 1],
    [0, 1, 0, 1, 1, 0],
    [1, 0, 1, 0, 0, 1],
]

REGIONS_6 = [
    {"id": 0, "cells": [(0,0),(0,1),(0,2),(1,0)]},
    {"id": 1, "cells": [(0,3),(0,4),(0,5),(1,5),(2,5)]},
    {"id": 2, "cells": [(1,1),(1,2),(1,3),(1,4),(2,4)]},
    {"id": 3, "cells": [(2,0),(2,1),(2,2),(2,3),(3,3)]},
    {"id": 4, "cells": [(3,0),(3,1),(3,2),(4,0),(4,1)]},
    {"id": 5, "cells": [(3,4),(3,5),(4,2),(4,3),(4,4)]},
    {"id": 6, "cells": [(4,5),(5,0),(5,1),(5,2),(5,3),(5,4),(5,5)]},
]

MASK_8 = [
    [1, 0, 1, 0, 1, 0, 0, 1],
    [0, 1, 0, 1, 0, 1, 1, 0],
    [1, 1, 0, 0, 1, 0, 0, 1],
    [0, 0, 1, 1, 0, 1, 1, 0],
    [1, 0, 0, 1, 1, 0, 1, 0],
    [0, 1, 1, 0, 0, 1, 0, 1],
    [1, 0, 1, 0, 0, 1, 1, 0],
    [0, 1, 0, 1, 1, 0, 0, 1],
]

REGIONS_8 = [
    {"id": 0, "cells": [(0,0),(0,1),(0,2),(1,0),(1,1),(1,2),(2,0)]},
    {"id": 1, "cells": [(0,3),(0,4),(0,5),(0,6),(0,7),(1,7),(2,7)]},
    {"id": 2, "cells": [(1,3),(1,4),(1,5),(1,6),(2,5),(2,6),(3,6)]},
    {"id": 3, "cells": [(2,1),(2,2),(2,3),(2,4),(3,4),(3,5),(4,5)]},
    {"id": 4, "cells": [(3,0),(3,1),(3,2),(3,3),(4,3),(4,4),(5,4)]},
    {"id": 5, "cells": [(4,0),(4,1),(4,2),(5,2),(5,3),(6,2),(6,3)]},
    {"id": 6, "cells": [(3,7),(4,6),(4,7),(5,7),(6,7),(7,5),(7,6),(7,7)]},
    {"id": 7, "cells": [(5,0),(5,1),(6,0),(6,1),(7,0),(7,1),(7,2)]},
    {"id": 8, "cells": [(5,5),(5,6),(6,4),(6,5),(6,6),(7,3),(7,4)]},
]

# ---------------------------------------------------------------------------
# Layout B — column-mirrored variants (different visual region shapes)
# ---------------------------------------------------------------------------

MASK_6B = [
    [0, 1, 0, 0, 1, 1],
    [1, 0, 1, 1, 0, 0],
    [0, 1, 1, 0, 0, 1],
    [1, 0, 0, 1, 1, 0],
    [0, 1, 1, 0, 1, 0],
    [1, 0, 0, 1, 0, 1],
]

REGIONS_6B = [
    {"id": 0, "cells": [(0,3),(0,4),(0,5),(1,5)]},
    {"id": 1, "cells": [(0,0),(0,1),(0,2),(1,0),(2,0)]},
    {"id": 2, "cells": [(1,1),(1,2),(1,3),(1,4),(2,1)]},
    {"id": 3, "cells": [(2,2),(2,3),(2,4),(2,5),(3,2)]},
    {"id": 4, "cells": [(3,3),(3,4),(3,5),(4,4),(4,5)]},
    {"id": 5, "cells": [(3,0),(3,1),(4,1),(4,2),(4,3)]},
    {"id": 6, "cells": [(4,0),(5,0),(5,1),(5,2),(5,3),(5,4),(5,5)]},
]

MASK_8B = [
    [1, 0, 0, 1, 0, 1, 0, 1],
    [0, 1, 1, 0, 1, 0, 1, 0],
    [1, 0, 0, 1, 0, 0, 1, 1],
    [0, 1, 1, 0, 1, 1, 0, 0],
    [0, 1, 0, 1, 1, 0, 0, 1],
    [1, 0, 1, 0, 0, 1, 1, 0],
    [0, 1, 1, 0, 0, 1, 0, 1],
    [1, 0, 0, 1, 1, 0, 1, 0],
]

REGIONS_8B = [
    {"id": 0, "cells": [(0,5),(0,6),(0,7),(1,5),(1,6),(1,7),(2,7)]},
    {"id": 1, "cells": [(0,0),(0,1),(0,2),(0,3),(0,4),(1,0),(2,0)]},
    {"id": 2, "cells": [(1,1),(1,2),(1,3),(1,4),(2,1),(2,2),(3,1)]},
    {"id": 3, "cells": [(2,3),(2,4),(2,5),(2,6),(3,2),(3,3),(4,2)]},
    {"id": 4, "cells": [(3,4),(3,5),(3,6),(3,7),(4,3),(4,4),(5,3)]},
    {"id": 5, "cells": [(4,5),(4,6),(4,7),(5,4),(5,5),(6,4),(6,5)]},
    {"id": 6, "cells": [(3,0),(4,0),(4,1),(5,0),(6,0),(7,0),(7,1),(7,2)]},
    {"id": 7, "cells": [(5,6),(5,7),(6,6),(6,7),(7,5),(7,6),(7,7)]},
    {"id": 8, "cells": [(5,1),(5,2),(6,1),(6,2),(6,3),(7,3),(7,4)]},
]

# ---------------------------------------------------------------------------
# Layout lookup keyed by (size, "A"/"B")
# ---------------------------------------------------------------------------

_LAYOUTS = {
    (6, "A"): (MASK_6,  REGIONS_6),
    (6, "B"): (MASK_6B, REGIONS_6B),
    (8, "A"): (MASK_8,  REGIONS_8),
    (8, "B"): (MASK_8B, REGIONS_8B),
}

# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def build_board(spec: dict) -> Board:
    """Construct a Board from a spec dict, computing row/col/region targets."""
    size   = spec["size"]
    values = spec["values"]
    mask   = spec["solution_mask"]
    _assert_regions_connected(spec["regions"])

    cells = []
    for r in range(size):
        row_cells = []
        for c in range(size):
            row_cells.append(Cell(
                row=r, col=c, value=values[r][c],
                state=CellState.NEUTRAL,
                is_solution=bool(mask[r][c]),
            ))
        cells.append(row_cells)

    row_targets = [
        sum(values[r][c] for c in range(size) if mask[r][c])
        for r in range(size)
    ]
    col_targets = [
        sum(values[r][c] for r in range(size) if mask[r][c])
        for c in range(size)
    ]

    regions = []
    for rspec in spec["regions"]:
        region_cells = [tuple(rc) for rc in rspec["cells"]]
        target = sum(values[r][c] for r, c in region_cells if mask[r][c])
        regions.append(Region(region_id=rspec["id"], cells=region_cells, target=target))

    cell_to_region: dict = {}
    for region in regions:
        for rc in region.cells:
            cell_to_region[rc] = region

    board = Board(
        size=size, cells=cells, regions=regions,
        row_targets=row_targets, col_targets=col_targets,
        _cell_to_region=cell_to_region,
    )
    assert len(cell_to_region) == size * size, (
        f"Regions don't cover all cells: {len(cell_to_region)} of {size * size}"
    )
    return board


# ---------------------------------------------------------------------------
# Catalog-backed public API
# ---------------------------------------------------------------------------

def _load_catalog() -> dict | None:
    try:
        from .puzzle_catalog import CATALOG  # noqa: PLC0415
        return CATALOG
    except ImportError:
        return None


# Hardcoded single-board fallback (used before catalog is generated)
_FALLBACK = {
    6: {
        "size": 6,
        "values": [
            [5, 9, 3, 2, 7, 5],
            [6, 5, 6, 5, 1, 7],
            [9, 1, 6, 8, 5, 2],
            [2, 6, 5, 5, 4, 7],
            [3, 6, 1, 8, 7, 2],
            [8, 2, 7, 6, 3, 6],
        ],
        "solution_mask": MASK_6,
        "regions": REGIONS_6,
    },
    8: {
        "size": 8,
        "values": [
            [5, 2, 9, 6, 7, 5, 3, 6],
            [1, 5, 6, 9, 5, 7, 6, 4],
            [6, 5, 6, 5, 7, 4, 1, 8],
            [6, 4, 8, 7, 3, 5, 9, 2],
            [6, 1, 4, 9, 8, 6, 5, 2],
            [5, 7, 9, 1, 4, 5, 6, 6],
            [9, 5, 7, 2, 1, 8, 6, 4],
            [1, 6, 4, 7, 5, 3, 2, 8],
        ],
        "solution_mask": MASK_8,
        "regions": REGIONS_8,
    },
}


def get_board(size: int, index: int = 0) -> Board:
    """Return the puzzle board at `index` for the given grid size (6 or 8)."""
    catalog = _load_catalog()
    if catalog and size in catalog:
        entries = catalog[size]
        entry   = entries[index % len(entries)]
        mask, regions = _LAYOUTS[(size, entry["layout"])]
        return build_board({
            "size":          size,
            "values":        entry["values"],
            "solution_mask": mask,
            "regions":       regions,
        })
    if size in _FALLBACK:
        return build_board(_FALLBACK[size])
    raise ValueError(f"No board for size {size}")


def list_puzzles(size: int, difficulty: str | None = None) -> list[int]:
    """Return catalog indices for `size`, optionally filtered by difficulty."""
    catalog = _load_catalog()
    if not catalog or size not in catalog:
        return [0]
    return [
        i for i, e in enumerate(catalog[size])
        if difficulty is None or e["difficulty"] == difficulty
    ]
