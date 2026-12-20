"""Create the SQLite database and all tables (safe to run many times; data is kept).

Run from the project folder:   python scripts/init_db.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import settings  # noqa: E402
from services.container import AppContext  # noqa: E402


def main() -> None:
    ctx = AppContext()
    ctx.close()
    print(f"Database is ready: {settings.DB_PATH}")


if __name__ == "__main__":
    main()
