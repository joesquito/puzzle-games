"""
Rebuild puzzles.json, the puzzle bank Field Game ships with.

Every puzzle is solved by puzzlegen.deduce() using forced moves only, so each
one has exactly one solution and never needs a guess.  Within a size, puzzles
are ordered from fewest to most deduction passes and labelled easy / medium /
hard by that order (a rough difficulty curve: more passes means a longer
chain of steps where each one depends on the last).

Run:  python generate_puzzles.py
"""
import json
import random
import time
from pathlib import Path

import puzzlegen as pg

BANK_VERSION = 5          # bump when the bank changes; saves are keyed on it
PER_SIZE = 20             # labelled 40% easy, 30% medium, 30% hard

SETTINGS = {
    #  n: generator settings
    5:  dict(max_blob=3, max_field=8,  min_fields=7,  max_singles=1),
    7:  dict(max_blob=4, max_field=12, min_fields=11, max_singles=2),
    10: dict(max_blob=4, max_field=16, min_fields=20, max_singles=2),
}


def main() -> None:
    bank: dict[str, list] = {}
    for n, kw in SETTINGS.items():
        rng = random.Random(1000 + n)
        found, seen = [], set()
        t0 = time.time()
        while len(found) < PER_SIZE:
            result = pg.generate(n, rng, **kw)
            if result is None:
                continue
            clues, passes = result
            key = tuple(sorted(clues.items()))
            if key in seen:
                continue
            seen.add(key)
            found.append((passes, clues))
            print(f"  {n}x{n}  #{len(found):2d}  passes={passes}  "
                  f"fields={len(clues)}  ({time.time() - t0:.0f}s)", flush=True)
        found.sort(key=lambda p: p[0])
        n_easy = round(PER_SIZE * 0.4)
        n_hard = round(PER_SIZE * 0.3)
        labels = (["easy"] * n_easy + ["medium"] * (PER_SIZE - n_easy - n_hard)
                  + ["hard"] * n_hard)
        bank[str(n)] = [
            {
                "difficulty": label,
                "passes": passes,
                "clues": [[r, c, size, color]
                          for (r, c), (size, color) in sorted(clues.items())],
            }
            for label, (passes, clues) in zip(labels, found)
        ]
    out = Path(__file__).with_name("puzzles.json")
    out.write_text(json.dumps({"version": BANK_VERSION, "puzzles": bank}) + "\n")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
