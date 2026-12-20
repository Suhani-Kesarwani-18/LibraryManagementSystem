"""Run the data-quality rules from the command line.

    python scripts/run_quality_check.py              print the result
    python scripts/run_quality_check.py --snapshot   also save a snapshot (baseline / trend point)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from analytics.quality_metrics import format_pass_rate  # noqa: E402
from services.container import AppContext  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", action="store_true", help="save the result as a snapshot")
    args = parser.parse_args()
    ctx = AppContext()
    report = ctx.quality.run_checks()
    print(f"Records checked : {report.total_checked}  {report.checked_by_entity}")
    print(f"Records passed  : {report.records_passed}")
    print(f"Records w/ issue: {report.records_with_issues}")
    print(f"Pass rate       : {format_pass_rate(report.pass_rate)}")
    for issue in report.issues:
        print(f"  - [{issue.rule_code}] {issue.entity_type} {issue.entity_ref}: {issue.message}")
    prevented = ctx.quality.prevented_summary()
    print(f"Prevented attempts: {prevented['by_type']}")
    if args.snapshot:
        print("Snapshot saved:", ctx.quality.save_snapshot(report))
    ctx.close()


if __name__ == "__main__":
    main()
