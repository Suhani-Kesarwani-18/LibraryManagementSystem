"""Generate every report as PDF and Excel into the exports/ folder.

    python scripts/generate_reports.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from reports.report_data import REPORT_TITLES  # noqa: E402
from services.container import AppContext  # noqa: E402


def main() -> None:
    ctx = AppContext()
    for key, title in REPORT_TITLES.items():
        for fmt in ("pdf", "excel"):
            path = ctx.exports.export(key, fmt)
            print(f"{title}: {path}")
    ctx.close()


if __name__ == "__main__":
    main()
