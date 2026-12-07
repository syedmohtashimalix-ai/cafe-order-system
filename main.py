"""Entry point of the Corner Cafe order system.

Run this file to start the program:

    python main.py
"""

from pathlib import Path

from cafe.cli import CafeApp
from cafe.storage import DataStore

# Data files live next to this file, whatever folder the program is
# started from.
BASE_DIR = Path(__file__).resolve().parent


def main():
    """Create the data store and start the user interface."""
    store = DataStore(BASE_DIR / "data", BASE_DIR / "receipts")
    CafeApp(store).run()


if __name__ == "__main__":
    main()
