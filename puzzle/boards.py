"""Pre-built puzzle board definitions and the build_board() factory."""
from .models import Cell, CellState, Region, Board

# ---------------------------------------------------------------------------
# Board specifications
# ---------------------------------------------------------------------------
# Each spec contains:
#   size           – grid dimension (6 or 8)
#   values         – size×size grid of cell numbers
#   solution_mask  – 1 = solution cell (should be circled), 0 = distractor
#   regions        – list of region dicts; targets are computed automatically
# ---------------------------------------------------------------------------

BOARD_6X6_SPEC = {
    "size": 6,
    "values": [
        [5, 9, 3, 2, 7, 5],
        [6, 5, 6, 5, 1, 7],
        [9, 1, 6, 8, 5, 2],
        [2, 6, 5, 5, 4, 7],
        [3, 6, 1, 8, 7, 2],
        [8, 2, 7, 6, 3, 6],
    ],
    "solution_mask": [
        [1, 1, 0, 0, 1, 0],
        [0, 0, 1, 1, 0, 1],
        [1, 0, 0, 1, 1, 0],
        [0, 1, 1, 0, 0, 1],
        [0, 1, 0, 1, 1, 0],
        [1, 0, 1, 0, 0, 1],
    ],
    "regions": [
        {"id": 0, "cells": [(0, 0), (0, 1), (0, 2), (1, 0)]},
        {"id": 1, "cells": [(0, 3), (0, 4), (0, 5), (1, 5), (2, 5)]},
        {"id": 2, "cells": [(1, 1), (1, 2), (1, 3), (1, 4), (2, 4)]},
        {"id": 3, "cells": [(2, 0), (2, 1), (2, 2), (2, 3), (3, 3)]},
        {"id": 4, "cells": [(3, 0), (3, 1), (3, 2), (4, 0), (4, 1)]},
        {"id": 5, "cells": [(3, 4), (3, 5), (4, 2), (4, 3), (4, 4)]},
        {"id": 6, "cells": [(4, 5), (5, 0), (5, 1), (5, 2), (5, 3), (5, 4), (5, 5)]},
    ],
}

BOARD_8X8_SPEC = {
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
    "solution_mask": [
        [1, 0, 1, 0, 1, 0, 0, 1],
        [0, 1, 0, 1, 0, 1, 1, 0],
        [1, 1, 0, 0, 1, 0, 0, 1],
        [0, 0, 1, 1, 0, 1, 1, 0],
        [1, 0, 0, 1, 1, 0, 1, 0],
        [0, 1, 1, 0, 0, 1, 0, 1],
        [1, 0, 1, 0, 0, 1, 1, 0],
        [0, 1, 0, 1, 1, 0, 0, 1],
    ],
    "regions": [
        {"id": 0, "cells": [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2), (2, 0)]},
        {"id": 1, "cells": [(0, 3), (0, 4), (0, 5), (0, 6), (0, 7), (1, 7), (2, 7)]},
        {"id": 2, "cells": [(1, 3), (1, 4), (1, 5), (1, 6), (2, 6), (3, 6), (3, 7)]},
        {"id": 3, "cells": [(2, 1), (2, 2), (2, 3), (2, 4), (2, 5), (3, 5), (4, 5)]},
        {"id": 4, "cells": [(3, 0), (3, 1), (3, 2), (3, 3), (3, 4), (4, 4), (5, 4)]},
        {"id": 5, "cells": [(4, 0), (4, 1), (4, 2), (4, 3), (5, 3), (6, 3), (7, 3)]},
        {"id": 6, "cells": [(4, 6), (4, 7), (5, 7), (6, 7), (7, 7), (7, 6), (7, 5)]},
        {"id": 7, "cells": [(5, 0), (5, 1), (5, 2), (5, 5), (5, 6), (6, 5), (6, 6)]},
        {"id": 8, "cells": [(6, 0), (6, 1), (6, 2), (6, 4), (7, 0), (7, 1), (7, 2), (7, 4)]},
    ],
}


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def build_board(spec: dict) -> Board:
    """Construct a Board from a spec dict, computing row/col/region targets."""
    size = spec["size"]
    values = spec["values"]
    mask = spec["solution_mask"]

    # Build cells
    cells = []
    for r in range(size):
        row_cells = []
        for c in range(size):
            row_cells.append(Cell(
                row=r,
                col=c,
                value=values[r][c],
                state=CellState.NEUTRAL,
                is_solution=bool(mask[r][c]),
            ))
        cells.append(row_cells)

    # Compute row and column targets from solution mask
    row_targets = [
        sum(values[r][c] for c in range(size) if mask[r][c])
        for r in range(size)
    ]
    col_targets = [
        sum(values[r][c] for r in range(size) if mask[r][c])
        for c in range(size)
    ]

    # Build regions with auto-computed targets
    regions = []
    for rspec in spec["regions"]:
        region_cells = [tuple(rc) for rc in rspec["cells"]]
        target = sum(
            values[r][c]
            for r, c in region_cells
            if mask[r][c]
        )
        regions.append(Region(
            region_id=rspec["id"],
            cells=region_cells,
            target=target,
        ))

    # Build cell→region lookup
    cell_to_region: dict = {}
    for region in regions:
        for rc in region.cells:
            cell_to_region[rc] = region

    board = Board(
        size=size,
        cells=cells,
        regions=regions,
        row_targets=row_targets,
        col_targets=col_targets,
        _cell_to_region=cell_to_region,
    )

    # Validate full coverage
    assert len(cell_to_region) == size * size, (
        f"Regions don't cover all cells: {len(cell_to_region)} of {size * size}"
    )

    return board


def get_board(size: int) -> Board:
    """Return the pre-built board for the given grid size (6 or 8)."""
    if size == 6:
        return build_board(BOARD_6X6_SPEC)
    elif size == 8:
        return build_board(BOARD_8X8_SPEC)
    raise ValueError(f"No pre-built board for size {size}")
