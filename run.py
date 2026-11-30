"""Entry point used for `python run.py` and PyInstaller builds."""
import sys

from gesturedrive.app import main

if __name__ == "__main__":
    sys.exit(main())
