#!/usr/bin/env python3
import time
import sys
import os

FRAMES = [
    r"""
     \o/
      |
     / \
    """,
    r"""
      o/
      |
     / \
    """,
    r"""
     \o
      |
     / \
    """,
    r"""
      o/
     /|
       \
    """,
    r"""
     \o
      |\
     /
    """,
    r"""
      o
     \|/
     / \
    """,
    r"""
      o
      |
     / \
    """,
    r"""
      o
     /|\
     / \
    """,
]

CAPTIONS = [
    "Clawd gonna dance!",
    "Boogie woogie!",
    "Check those moves!",
    "Left foot! Right foot!",
    "Arms up!",
    "Spin it!",
    "Down low!",
    "Jazz hands!",
]

def clear():
    os.system("clear" if os.name == "posix" else "cls")

def dance(loops=3):
    for _ in range(loops):
        for i, frame in enumerate(FRAMES):
            clear()
            print("\n" * 2)
            print("  ╔══════════════════════╗")
            print("  ║   🎶  C L A W D  🎶  ║")
            print("  ╚══════════════════════╝")
            print(frame)
            print(f"  ♪  {CAPTIONS[i % len(CAPTIONS)]}  ♪")
            print()
            time.sleep(0.75)

    clear()
    print("\n\n")
    print("  ╔══════════════════════════╗")
    print("  ║   🎶  C L A W D  🎶     ║")
    print("  ╚══════════════════════════╝")
    print(r"""
      o
     \|/
     / \
    """)
    print("  ♪  That's a wrap! Clawd out!  ♪\n")

if __name__ == "__main__":
    dance()
