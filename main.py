"""Start Aqua Rivals 3D.

Run from the game folder:  python main.py
"""
import os
import sys
import traceback


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        from game import Game
        # The startup intro plays for a real player and is skipped by the
        # verification tools (which build Game() directly).
        game = Game(show_intro=True)
        game.run()
    except Exception:
        traceback.print_exc()
        print("\nAqua Rivals 3D could not start.")
        print("Make sure you installed the requirements:  pip install -r requirements.txt")
        print("Then run this file from the game folder:  python main.py")
        try:
            input("\nPress Enter to close...")
        except Exception:
            pass
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
