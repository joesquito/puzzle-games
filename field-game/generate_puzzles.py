"""
Rebuild puzzles.json, the puzzle bank Field Game ships with.

Every puzzle is solved by puzzlegen.solve() using forced moves only, so each
one has exactly one solution and never needs a guess.  Each one also needs a
number of look-ahead steps (see puzzlegen), so it can't be finished by
mechanically finding one obvious cell after another.  Within a size, puzzles
are ordered by how many look-ahead steps they need: the first half is
labelled medium and the second half hard.

Generation is slow (the large size takes a long while), so it uses every
processor core.

Run:  python generate_puzzles.py
"""
import json
import multiprocessing as mp
import random
import time
from pathlib import Path

import puzzlegen as pg

BANK_VERSION = 6          # bump when the bank changes; saves are keyed on it
PER_SIZE = 20             # half medium, half hard

SETTINGS = {
    #  n: generator settings
    5:  dict(max_blob=5, max_field=9,  min_fields=4,  min_lookahead=2),
    7:  dict(max_blob=7, max_field=16, min_fields=7,  min_lookahead=3),
    10: dict(max_blob=6, max_field=16, min_fields=20, min_lookahead=4),
}


def _worker(args):
    n, seed, kw = args
    rng = random.Random(seed)
    while True:
        result = pg.generate(n, rng, **kw)
        if result is not None:
            return seed, result


def _score(stats):
    # More look-ahead steps first, then fewer cells settled by basic moves.
    return (stats["lookahead"], stats["basic_left"])


def build_size(n, kw, pool):
    found, seen = [], set()
    t0 = time.time()
    seeds = iter(range(n * 100_000, n * 100_000 + 10_000_000))
    jobs = [pool.apply_async(_worker, ((n, next(seeds), kw),)) for _ in range(pool._processes)]
    while len(found) < PER_SIZE:
        job = jobs.pop(0)
        _, (clues, stats) = job.get()
        jobs.append(pool.apply_async(_worker, ((n, next(seeds), kw),)))
        key = tuple(sorted(clues.items()))
        if key in seen:
            continue
        seen.add(key)
        found.append((stats, clues))
        print(f"  {n}x{n}  #{len(found):2d}  look-ahead steps={stats['lookahead']:2d}  "
              f"open after basic moves={stats['basic_left']:3d}  fields={len(clues)}  "
              f"({time.time() - t0:.0f}s)", flush=True)
    found.sort(key=lambda f: _score(f[0]))
    half = PER_SIZE // 2
    labels = ["medium"] * half + ["hard"] * (PER_SIZE - half)
    return [
        {
            "difficulty": label,
            "lookahead": stats["lookahead"],
            "clues": [[r, c, size, color] for (r, c), (size, color) in sorted(clues.items())],
        }
        for label, (stats, clues) in zip(labels, found)
    ]


def main() -> None:
    bank: dict[str, list] = {}
    with mp.Pool() as pool:
        for n, kw in SETTINGS.items():
            bank[str(n)] = build_size(n, kw, pool)
    out = Path(__file__).with_name("puzzles.json")
    out.write_text(json.dumps({"version": BANK_VERSION, "puzzles": bank}) + "\n")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
