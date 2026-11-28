"""The TULKIT banner: rolled at random once, then reused."""
import json
import random
from pathlib import Path

BANNER_FILE = Path(__file__).resolve().parent / "banner.json"
LETTERS = {
    "T": ["#####", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", ".###."],
    "L": ["#....", "#....", "#....", "#....", "#####"],
    "K": ["#...#", "#..#.", "###..", "#..#.", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "#####"],
}
FILLS = ["#", "@", "$", "%", "&", "8", "0", "="]
COLORS = {"red": 91, "green": 92, "yellow": 93, "blue": 94,
          "magenta": 95, "cyan": 96, "white": 97}
STYLES = ["solid", "shadow", "slant"]


def roll():
    """Pick a new random style and try to save it."""
    cfg = {"fill": random.choice(FILLS), "color": random.choice(list(COLORS)),
           "style": random.choice(STYLES)}
    try:
        BANNER_FILE.write_text(json.dumps(cfg), encoding="utf-8")
    except OSError:
        print("Warning: could not save the banner style.")
    return cfg


def load():
    """The saved style, or a freshly rolled one."""
    try:
        cfg = json.loads(BANNER_FILE.read_text(encoding="utf-8"))
        if (cfg["fill"] in FILLS and cfg["color"] in COLORS
                and cfg["style"] in STYLES):
            return cfg
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return roll()


def draw(cfg, scale):
    gap = "." * (1 if scale == 1 else 2)
    grid = [gap.join(LETTERS[ch][row] for ch in "TULKIT") for row in range(5)]
    grid = ["".join(c * scale for c in line) for line in grid]
    height, width = len(grid), len(grid[0])
    canvas = [[" "] * (width + 1) for _ in range(height + 1)]
    if cfg["style"] == "shadow":
        for y in range(height):
            for x in range(width):
                if grid[y][x] == "#":
                    canvas[y + 1][x + 1] = ":"
    for y in range(height):
        for x in range(width):
            if grid[y][x] == "#":
                canvas[y][x] = cfg["fill"]
    lines = ["".join(row).rstrip() for row in canvas]
    if cfg["style"] == "slant":
        lines = [" " * (height - y) + line for y, line in enumerate(lines)]
    return ["  " + line for line in lines if line.strip()]


def render(cfg, columns):
    """The biggest banner that fits in the window."""
    for scale in (2, 1):
        lines = draw(cfg, scale)
        if max(map(len, lines)) < columns:
            return "\n".join(lines)
    return "  TULKIT"
