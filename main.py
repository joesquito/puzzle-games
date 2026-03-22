"""
Entry point — choose interface at launch.

  python main.py          → Pygame (desktop)
  python main.py pygame   → Pygame (desktop)
  python main.py streamlit → prints the streamlit run command
"""
import sys


def main():
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "pygame"

    if mode == "streamlit":
        print("Run the Streamlit interface with:")
        print("  streamlit run streamlit_ui.py")
    else:
        import pygame_ui
        pygame_ui.main()


if __name__ == "__main__":
    main()
