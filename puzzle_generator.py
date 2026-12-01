"""Builds gridlock_puzzles.py: two puzzles for each of the five GridLock levels.

Method for each puzzle:
  1. Randomly place k flowers in every row and column with no two touching.
  2. Grow n connected pens so that every pen holds exactly k flowers.
  3. For the small levels, count solutions to prefer a puzzle with ONE solution.

Run:  python3 puzzle_generator.py
"""
import pprint
import random
import time

# (name, grid size, flowers per row/column/pen)
LEVELS = [("Easy", 6, 1), ("Medium", 9, 2), ("Hard", 15, 3),
          ("Difficult", 20, 4), ("Impossible", 25, 5)]
SEED = 128
NEIGHBORS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


def place_flowers(n, k, rng, node_limit=30000):
    """Return a list of (row, col) with k flowers per row/col, none touching."""
    cols = [0] * n
    chosen = []
    nodes = [0]

    def row_choices(prev, need_order):
        """Yield lists of k mutually non-adjacent columns for one row."""
        avail = [c for c in need_order
                 if cols[c] < k and all(abs(c - p) > 1 for p in prev)]

        def pick(start, picked):
            if len(picked) == k:
                yield list(picked)
                return
            for i in range(start, len(avail)):
                c = avail[i]
                if all(abs(c - p) > 1 for p in picked):
                    picked.append(c)
                    yield from pick(i + 1, picked)
                    picked.pop()
        yield from pick(0, [])

    def feasible(r, row_cols):
        left = n - r - 1
        for c in range(n):
            deficit = k - cols[c]
            room = left // 2 if c in row_cols else (left + 1) // 2
            if deficit > room:
                return False
        return True

    def solve(r):
        if r == n:
            return all(c == k for c in cols)
        prev = chosen[r - 1][1] if r > 0 else []
        order = sorted(range(n), key=lambda c: -(k - cols[c]) + rng.random() * 1.6)
        for row_cols in row_choices(prev, order):
            nodes[0] += 1
            if nodes[0] > node_limit:
                return False
            for c in row_cols:
                cols[c] += 1
            if feasible(r, row_cols):
                chosen.append((r, row_cols))
                if solve(r + 1):
                    return True
                chosen.pop()
            for c in row_cols:
                cols[c] -= 1
        return False

    if solve(0):
        return [(r, c) for r, cs in chosen for c in cs]
    return None


def build_pens(n, k, flowers, rng):
    """Grow n connected pens, each containing exactly k flowers."""
    owner = [[-1] * n for _ in range(n)]
    flower_set = set(flowers)
    seeds = rng.sample(sorted(flower_set), n)
    count = [1] * n
    for i, (r, c) in enumerate(seeds):
        owner[r][c] = i

    while any(x < k for x in count):
        open_pens = [i for i in range(n) if count[i] < k]
        fewest = min(count[i] for i in open_pens)
        pen = rng.choice([i for i in open_pens if count[i] == fewest])
        # breadth-first search from the pen to the nearest unclaimed flower
        frontier = [(r, c) for r in range(n) for c in range(n) if owner[r][c] == pen]
        parent = {cell: None for cell in frontier}
        target = None
        while frontier and target is None:
            nxt = []
            rng.shuffle(frontier)
            for (r, c) in frontier:
                dirs = NEIGHBORS[:]
                rng.shuffle(dirs)
                for dr, dc in dirs:
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < n and 0 <= cc < n and owner[rr][cc] == -1 \
                            and (rr, cc) not in parent:
                        parent[(rr, cc)] = (r, c)
                        if (rr, cc) in flower_set:
                            target = (rr, cc)
                            break
                        nxt.append((rr, cc))
                if target:
                    break
            frontier = nxt
        if target is None:
            return None
        cell = target
        while parent[cell] is not None:
            owner[cell[0]][cell[1]] = pen
            cell = parent[cell]
        count[pen] += 1

    # flood the leftover cells into neighboring pens
    unclaimed = [(r, c) for r in range(n) for c in range(n) if owner[r][c] == -1]
    while unclaimed:
        rng.shuffle(unclaimed)
        still = []
        for (r, c) in unclaimed:
            near = [owner[r + dr][c + dc] for dr, dc in NEIGHBORS
                    if 0 <= r + dr < n and 0 <= c + dc < n
                    and owner[r + dr][c + dc] != -1]
            if near:
                owner[r][c] = rng.choice(near)
            else:
                still.append((r, c))
        if len(still) == len(unclaimed):
            return None
        unclaimed = still
    return owner


def count_solutions(pens, n, k, cap=2, node_limit=200000):
    """Count solutions (stops at cap). Returns None if node_limit is exceeded."""
    cols = [0] * n
    pen_count = [0] * n
    cells_below = [[0] * n for _ in range(n + 1)]
    for r in range(n - 1, -1, -1):
        for p in range(n):
            cells_below[r][p] = cells_below[r + 1][p]
        for c in range(n):
            cells_below[r][pens[r][c]] += 1
    found = [0]
    nodes = [0]

    def rows_from(r, prev):
        def pick(start, picked):
            if len(picked) == k:
                yield list(picked)
                return
            for c in range(start, n):
                if cols[c] < k and pen_count[pens[r][c]] < k \
                        and all(abs(c - p) > 1 for p in prev) \
                        and all(abs(c - p) > 1 for p in picked):
                    picked.append(c)
                    pen_count[pens[r][c]] += 1
                    yield from pick(c + 2, picked)
                    pen_count[pens[r][c]] -= 1
                    picked.pop()
        yield from pick(0, [])

    def solve(r, prev):
        if found[0] >= cap or nodes[0] > node_limit:
            return
        if r == n:
            if all(x == k for x in cols) and all(x == k for x in pen_count):
                found[0] += 1
            return
        for row_cols in rows_from(r, prev):
            nodes[0] += 1
            for c in row_cols:
                cols[c] += 1
                # (pen_count already bumped by the generator above)
            ok = all(k - pen_count[p] <= cells_below[r + 1][p] for p in range(n))
            left = n - r - 1
            ok = ok and all(k - cols[c] <= (left // 2 if c in row_cols else (left + 1) // 2)
                            for c in range(n))
            if ok:
                solve(r + 1, row_cols)
            for c in row_cols:
                cols[c] -= 1
            if found[0] >= cap:
                return

    solve(0, [])
    return None if nodes[0] > node_limit else found[0]


def make_puzzle(name, n, k, rng, seconds, check_unique):
    """Return one puzzle dict; keeps the best (fewest solutions) within the time."""
    best = None
    start = time.time()
    while time.time() - start < seconds or best is None:
        flowers = place_flowers(n, k, rng)
        if flowers is None:
            continue
        pens = build_pens(n, k, flowers, rng)
        if pens is None:
            continue
        sols = count_solutions(pens, n, k, cap=2) if check_unique else None
        puzzle = {"size": n, "flowers": k, "pens": pens,
                  "solution": sorted(flowers),
                  "unique": (sols == 1) if check_unique and sols is not None else None}
        score = 0 if sols == 1 else 1
        if best is None or score < best[0]:
            best = (score, puzzle)
        if not check_unique or sols == 1:
            break
    return best[1]


def main():
    rng = random.Random(SEED)
    data = {}
    for name, n, k in LEVELS:
        data[name] = []
        for number in (1, 2):
            t0 = time.time()
            puzzle = make_puzzle(name, n, k, rng, seconds=25,
                                 check_unique=(n <= 9))
            data[name].append(puzzle)
            print(f"{name} #{number}: {n}x{n}, {k} flower(s) per row/col/pen, "
                  f"unique={puzzle['unique']}, {time.time() - t0:.1f}s")
    with open("gridlock_puzzles.py", "w") as f:
        f.write("LEVEL_ORDER = " + repr([name for name, _, _ in LEVELS]) + "\n")
        f.write("PUZZLES = " + pprint.pformat(data, width=100, compact=True) + "\n")
    print("wrote gridlock_puzzles.py")


if __name__ == "__main__":
    main()
