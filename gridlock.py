"""GridLock: a flower logic puzzle made with pygame.

Place flowers on the grid so that every row, every column and every colored pen
holds exactly the required number of flowers, and no two flowers touch (not even
diagonally).  Left-click a cell once for a small circle (a reminder), a second
time for a flower, and a third time to clear it.

Run the game:       python3 gridlock.py
Run the test case:  python3 gridlock.py --test
"""
import colorsys
import json
import math
import os
import sys
import time

import pygame

from gridlock_puzzles import LEVEL_ORDER, PUZZLES

WIDTH, HEIGHT = 1000, 860
PROGRESS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "gridlock_progress.json")


# ------------------------------------------------------------------ game rules
def touching(a, b):
    """Return True if grid positions a and b (row, col) are the same square or
    next to each other, including diagonally."""
    return abs(a[0] - b[0]) <= 1 and abs(a[1] - b[1]) <= 1


def find_conflicts(flowers, puzzle):
    """Return the set of flower positions that break a rule: touching another
    flower, or sitting in a row, column or pen that has too many flowers."""
    k = puzzle["flowers"]
    pens = puzzle["pens"]
    placed = sorted(flowers)
    bad = set()

    for i in range(len(placed)):                  # rule 1: no touching
        for j in range(i + 1, len(placed)):
            if touching(placed[i], placed[j]):
                bad.add(placed[i])
                bad.add(placed[j])

    row_total, col_total, pen_total = {}, {}, {}  # rule 2: not too many
    for (r, c) in placed:
        row_total[r] = row_total.get(r, 0) + 1
        col_total[c] = col_total.get(c, 0) + 1
        pen_total[pens[r][c]] = pen_total.get(pens[r][c], 0) + 1
    for (r, c) in placed:
        if row_total[r] > k or col_total[c] > k or pen_total[pens[r][c]] > k:
            bad.add((r, c))
    return bad


def is_solved(flowers, puzzle):
    """True when there are no conflicts and every row, column and pen holds
    exactly the required number of flowers."""
    n, k, pens = puzzle["size"], puzzle["flowers"], puzzle["pens"]
    if find_conflicts(flowers, puzzle):
        return False
    rows, cols, pen_ids = [0] * n, [0] * n, [0] * n
    for (r, c) in flowers:
        rows[r] += 1
        cols[c] += 1
        pen_ids[pens[r][c]] += 1
    for i in range(n):
        if rows[i] != k or cols[i] != k or pen_ids[i] != k:
            return False
    return True


# -------------------------------------------------------------- progress (file)
def load_progress(path):
    """Read saved progress from a JSON file; start fresh if it is missing."""
    try:
        with open(path) as f:
            data = json.load(f)
        return {"solved": list(data.get("solved", [])),
                "best_times": dict(data.get("best_times", {}))}
    except (OSError, ValueError):
        return {"solved": [], "best_times": {}}


def save_progress(progress, path):
    """Write progress to a JSON file (quietly skips if the folder is read-only)."""
    try:
        with open(path, "w") as f:
            json.dump(progress, f, indent=2)
    except OSError:
        pass


def puzzle_key(level, index):
    return f"{level}-{index + 1}"


def is_unlocked(level, index, progress):
    """Puzzle 1 is always open; puzzle 2 opens after puzzle 1 is solved."""
    return index == 0 or puzzle_key(level, 0) in progress["solved"]


def next_puzzle(level, index):
    """The (level, index) that follows this one, or None after the last."""
    if index == 0:
        return level, 1
    spot = LEVEL_ORDER.index(level)
    if spot + 1 < len(LEVEL_ORDER):
        return LEVEL_ORDER[spot + 1], 0
    return None


# --------------------------------------------------------------------- layout
def menu_rects():
    """Rectangles for each level box and its two puzzle buttons."""
    rects = {}
    for i, level in enumerate(LEVEL_ORDER):
        box = pygame.Rect(100, 170 + i * 125, 800, 105)
        b1 = pygame.Rect(box.right - 240, box.y + 28, 105, 50)
        b2 = pygame.Rect(box.right - 120, box.y + 28, 105, 50)
        rects[level] = (box, b1, b2)
    return rects


def board_geometry(puzzle):
    """Return (cell size, left, top) so the board fits and is centered."""
    n = puzzle["size"]
    top = 150
    cell = min(46, (WIDTH - 60) // n, (HEIGHT - top - 30) // n)
    left = (WIDTH - cell * n) // 2
    return cell, left, top


BACK_RECT = pygame.Rect(30, 25, 100, 40)
RESET_RECT = pygame.Rect(140, 25, 100, 40)
NEXT_RECT = pygame.Rect(WIDTH - 250, 25, 220, 40)


# ------------------------------------------------------------------- game state
def new_state():
    return {"screen": "menu", "level": None, "index": 0, "flowers": set(),
            "dots": set(), "start": 0.0, "solved": False, "final_time": 0.0}


def start_puzzle(state, level, index):
    state.update(screen="play", level=level, index=index, flowers=set(),
                 dots=set(), start=time.time(), solved=False, final_time=0.0)


def cycle_cell(state, cell):
    """Advance one cell: empty -> small circle -> flower -> empty.

    Every cell remembers its own state, so clicking other cells in between
    does not matter.  Circles are only reminders; they are not flowers."""
    if cell in state["flowers"]:
        state["flowers"].remove(cell)
    elif cell in state["dots"]:
        state["dots"].remove(cell)
        state["flowers"].add(cell)
    else:
        state["dots"].add(cell)


def handle_click(state, pos, progress):
    """React to a left click at pos (x, y)."""
    if state["screen"] == "menu":
        for level, (box, b1, b2) in menu_rects().items():
            for index, button in ((0, b1), (1, b2)):
                if button.collidepoint(pos) and is_unlocked(level, index, progress):
                    start_puzzle(state, level, index)
        return

    if BACK_RECT.collidepoint(pos):
        state["screen"] = "menu"
        return
    if RESET_RECT.collidepoint(pos):
        start_puzzle(state, state["level"], state["index"])
        return
    if state["solved"]:
        following = next_puzzle(state["level"], state["index"])
        if NEXT_RECT.collidepoint(pos) and following:
            start_puzzle(state, *following)
        return

    puzzle = PUZZLES[state["level"]][state["index"]]
    cell, left, top = board_geometry(puzzle)
    col, row = (pos[0] - left) // cell, (pos[1] - top) // cell
    n = puzzle["size"]
    if 0 <= row < n and 0 <= col < n and pos[0] >= left and pos[1] >= top:
        cycle_cell(state, (row, col))
        if is_solved(state["flowers"], puzzle):
            state["solved"] = True
            state["final_time"] = time.time() - state["start"]
            key = puzzle_key(state["level"], state["index"])
            if key not in progress["solved"]:
                progress["solved"].append(key)
            best = progress["best_times"].get(key)
            if best is None or state["final_time"] < best:
                progress["best_times"][key] = round(state["final_time"], 1)
            save_progress(progress, PROGRESS_FILE)


# --------------------------------------------------------------------- drawing
def make_fonts():
    names = "helvetica,arial,dejavusans,freesans"
    return {"title": pygame.font.SysFont(names, 44, bold=True),
            "big": pygame.font.SysFont(names, 30, bold=True),
            "mid": pygame.font.SysFont(names, 22),
            "small": pygame.font.SysFont(names, 16)}


def pen_color(i):
    """A soft, distinct color for pen number i."""
    hue = (i * 0.618034) % 1.0
    sat = 0.32 + 0.16 * (i % 2)
    val = 0.97 - 0.07 * ((i // 2) % 2)
    r, g, b = colorsys.hsv_to_rgb(hue, sat, val)
    return int(r * 255), int(g * 255), int(b * 255)


def draw_text(screen, font, text, color, **place):
    image = font.render(text, True, color)
    screen.blit(image, image.get_rect(**place))


def draw_button(screen, fonts, rect, label, fill=(255, 255, 255), ink=(40, 40, 40)):
    pygame.draw.rect(screen, fill, rect, border_radius=8)
    pygame.draw.rect(screen, (60, 60, 60), rect, 2, border_radius=8)
    draw_text(screen, fonts["mid"], label, ink, center=rect.center)


def draw_flower(screen, center, size):
    """A five-petal flower with a yellow middle."""
    for p in range(5):
        angle = p * 2 * math.pi / 5 - math.pi / 2
        petal = (center[0] + math.cos(angle) * size * 0.5,
                 center[1] + math.sin(angle) * size * 0.5)
        pygame.draw.circle(screen, (255, 140, 185), petal, size * 0.34)
        pygame.draw.circle(screen, (190, 70, 120), petal, size * 0.34, 1)
    pygame.draw.circle(screen, (255, 214, 60), center, size * 0.26)
    pygame.draw.circle(screen, (170, 120, 0), center, size * 0.26, 1)


def draw_menu(screen, fonts, progress):
    screen.fill((247, 244, 238))
    draw_text(screen, fonts["title"], "GridLock", (50, 50, 60), center=(WIDTH // 2, 65))
    draw_text(screen, fonts["mid"],
              "Plant flowers so every row, column and pen has the right number, "
              "and no two flowers touch.", (90, 90, 100), center=(WIDTH // 2, 118))
    for level, (box, b1, b2) in menu_rects().items():
        puzzle = PUZZLES[level][0]
        pygame.draw.rect(screen, (255, 255, 255), box, border_radius=12)
        pygame.draw.rect(screen, (70, 70, 80), box, 3, border_radius=12)
        draw_text(screen, fonts["big"], level, (40, 40, 50), topleft=(box.x + 25, box.y + 18))
        plural = "flower" if puzzle["flowers"] == 1 else "flowers"
        draw_text(screen, fonts["mid"],
                  f"{puzzle['size']} x {puzzle['size']} grid  -  {puzzle['flowers']} {plural} "
                  f"per row, column and pen", (100, 100, 110),
                  topleft=(box.x + 25, box.y + 62))
        for index, button in ((0, b1), (1, b2)):
            key = puzzle_key(level, index)
            if not is_unlocked(level, index, progress):
                draw_button(screen, fonts, button, "Locked", (225, 225, 225), (140, 140, 140))
            elif key in progress["solved"]:
                draw_button(screen, fonts, button, f"{index + 1}  Done", (200, 240, 200))
            else:
                draw_button(screen, fonts, button, f"Puzzle {index + 1}")


def draw_play(screen, fonts, state):
    screen.fill((247, 244, 238))
    level, index = state["level"], state["index"]
    puzzle = PUZZLES[level][index]
    n, k, pens = puzzle["size"], puzzle["flowers"], puzzle["pens"]
    cell, left, top = board_geometry(puzzle)
    flowers = state["flowers"]
    bad = find_conflicts(flowers, puzzle)

    draw_button(screen, fonts, BACK_RECT, "Menu")
    draw_button(screen, fonts, RESET_RECT, "Reset")
    draw_text(screen, fonts["big"], f"{level} - Puzzle {index + 1}", (40, 40, 50),
              center=(WIDTH // 2, 45))
    elapsed = state["final_time"] if state["solved"] else time.time() - state["start"]
    plural = "flower" if k == 1 else "flowers"
    draw_text(screen, fonts["mid"],
              f"Need {k} {plural} in every row, column and pen.   "
              f"Placed: {len(flowers)} / {n * k}   Time: {int(elapsed // 60)}:{int(elapsed % 60):02d}",
              (90, 90, 100), center=(WIDTH // 2, 100))

    first_cell = {}
    for r in range(n):
        for c in range(n):
            rect = pygame.Rect(left + c * cell, top + r * cell, cell, cell)
            pygame.draw.rect(screen, pen_color(pens[r][c]), rect)
            first_cell.setdefault(pens[r][c], (r, c))
    for r in range(n):
        for c in range(n):
            rect = pygame.Rect(left + c * cell, top + r * cell, cell, cell)
            pygame.draw.rect(screen, (255, 255, 255), rect, 1)
            if (r, c) in bad:
                shade = pygame.Surface((cell, cell), pygame.SRCALPHA)
                shade.fill((230, 40, 40, 150))
                screen.blit(shade, rect.topleft)
    for pen_id, (r, c) in first_cell.items():
        draw_text(screen, fonts["small"], str(pen_id + 1), (70, 70, 80),
                  topleft=(left + c * cell + 3, top + r * cell + 1))

    for r in range(n):                              # thick walls between pens
        for c in range(n):
            x, y = left + c * cell, top + r * cell
            if c + 1 < n and pens[r][c] != pens[r][c + 1]:
                pygame.draw.line(screen, (30, 30, 40), (x + cell, y), (x + cell, y + cell), 3)
            if r + 1 < n and pens[r][c] != pens[r + 1][c]:
                pygame.draw.line(screen, (30, 30, 40), (x, y + cell), (x + cell, y + cell), 3)
    pygame.draw.rect(screen, (30, 30, 40), (left, top, cell * n, cell * n), 4)

    for (r, c) in state["dots"]:
        center = (left + c * cell + cell / 2, top + r * cell + cell / 2)
        pygame.draw.circle(screen, (60, 60, 70), center, max(3, cell * 0.12))
    for (r, c) in flowers:
        draw_flower(screen, (left + c * cell + cell / 2, top + r * cell + cell / 2), cell * 0.45)

    if state["solved"]:
        banner = pygame.Rect(WIDTH // 2 - 170, HEIGHT // 2 - 45, 340, 90)
        pygame.draw.rect(screen, (60, 160, 90), banner, border_radius=14)
        pygame.draw.rect(screen, (255, 255, 255), banner, 3, border_radius=14)
        draw_text(screen, fonts["big"], "Puzzle Solved!", (255, 255, 255), center=banner.center)
        following = next_puzzle(level, index)
        if following:
            label = "Next puzzle" if following[0] == level else f"Next: {following[0]}"
            draw_button(screen, fonts, NEXT_RECT, label, (200, 240, 200))


def draw(screen, fonts, state, progress):
    if state["screen"] == "menu":
        draw_menu(screen, fonts, progress)
    else:
        draw_play(screen, fonts, state)


# ------------------------------------------------------------------- test case
def run_test_case():
    """Prints results for the proposal test case and a full-puzzle check."""
    print("touching((2, 3), (3, 4)) ->", touching((2, 3), (3, 4)))
    print("touching((0, 0), (0, 2)) ->", touching((0, 0), (0, 2)))
    print("touching((5, 5), (5, 5)) ->", touching((5, 5), (5, 5)))
    puzzle = PUZZLES["Easy"][0]
    answer = set(map(tuple, puzzle["solution"]))
    print("Easy puzzle 1, stored solution solved ->", is_solved(answer, puzzle))
    broken = set(answer)
    row, col = min(answer)
    broken.remove((row, col))
    broken.add((row, (col + 1) % puzzle["size"]))
    print("Easy puzzle 1, one flower moved solved ->", is_solved(broken, puzzle))


# ------------------------------------------------------------------------ main
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("GridLock")
    fonts = make_fonts()
    progress = load_progress(PROGRESS_FILE)
    state = new_state()
    clock = pygame.time.Clock()
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                handle_click(state, event.pos, progress)
        draw(screen, fonts, state, progress)
        pygame.display.flip()
        clock.tick(30)
    pygame.quit()


if __name__ == "__main__":
    if "--test" in sys.argv:
        run_test_case()
    else:
        main()
