#!/usr/bin/env python3
import time
import os

SCENE_WIDTH = 50

RUN_FRAMES = [
    ["  ◉  ", "↜━┫  ", "  ┃  ", " ╱╲  "],  # stride right, left arm fwd
    ["  ◉  ", " ↜┃  ", "  ╱  ", "   ╲ "],  # push-off, lean fwd
    ["  ◉  ", "  ┣━↝", "  ┃  ", "  ╲╱ "],  # stride left, right arm fwd
    ["  ◉  ", "  ┃↝ ", "  ╲  ", " ╱   "],  # push-off, lean fwd
]

FOREST_BG = [
    "      *         *           *         *           *         *        *      *   ",
    "     ***       ***         ***       ***         ***       ***      ***    ***  ",
    "    *****     *****       *****     *****       *****     *****    *****  *****  ",
    "      |         |           |         |           |         |        |      |    ",
    "~" * 90,
]

MOUNTAIN_BG = [
    "        /\\                   /\\                /\\               /\\              /\\   ",
    "       /  \\                 /  \\              /  \\             /  \\            /  \\  ",
    "      /    \\     /\\        /    \\    /\\      /    \\   /\\     /    \\   /\\   /    \\ ",
    "     /      \\   /  \\      /      \\  /  \\   /      \\ /  \\  /      \\ /  \\ /      \\",
    "_" * 90,
]


def clear():
    os.system("clear" if os.name == "posix" else "cls")


def run_scene(header, bg, scroll_frames=60, frame_delay=0.1):
    for scroll in range(scroll_frames):
        clear()
        print("\n")
        for line in header:
            print(line)
        print()

        ri = scroll % 4
        runner = RUN_FRAMES[ri]
        runner_col = 2

        print("  " + bg[0][scroll: scroll + SCENE_WIDTH].ljust(SCENE_WIDTH))
        for r in range(4):
            bg_line = bg[r + 1][scroll: scroll + SCENE_WIDTH].ljust(SCENE_WIDTH)
            run_line = runner[r]
            composed = bg_line[:runner_col] + run_line + bg_line[runner_col + len(run_line):]
            print("  " + composed)

        time.sleep(frame_delay)


def run():
    run_scene(
        [
            "  ╔══════════════════════════════════╗",
            "  ║  🌲  Clawd: Forest Run!  🌲🌲    ║",
            "  ╚══════════════════════════════════╝",
        ],
        FOREST_BG,
    )
    run_scene(
        [
            "  ╔══════════════════════════════════╗",
            "  ║  ⛰️   Clawd: Mountain Run!  ⛰️    ║",
            "  ╚══════════════════════════════════╝",
        ],
        MOUNTAIN_BG,
    )
    clear()
    print("\n\n")
    print("  ╔══════════════════════════════════════╗")
    print("  ║  🏁  Clawd made it through!  🏁      ║")
    print("  ╚══════════════════════════════════════╝")
    print("""
      ◉
    ↜━╋━↝
      ┃
     ╱ ╲
    """)
    print("  ♪  What a run! Clawd is victorious!  ♪\n")


if __name__ == "__main__":
    run()
