"""Tests that every chart builds (with data and with an empty dataset)."""
import io
from datetime import datetime

from matplotlib.figure import Figure

from analytics import charts


def _renders(fig) -> bool:
    assert isinstance(fig, Figure)
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png")
    return buffer.tell() > 1000


def test_charts_with_data():
    assert _renders(charts.category_bar({"Computer Science": 5, "Science": 2}))
    assert _renders(charts.availability_pie(7, 3, 1))
    assert _renders(charts.issues_by_type_bar({"BOOK_ISBN_INVALID": 2}))
    assert _renders(charts.prevented_bar({"DUPLICATE_PREVENTED": 4, "VALIDATION_FAILURE": 9}))
    history = [{"taken_at": datetime(2026, 9, d), "pass_rate": 80 + d, "is_demo": d % 2 == 0} for d in range(1, 6)]
    assert _renders(charts.quality_trend_line(history))


def test_charts_with_no_data_show_message_instead_of_failing():
    assert _renders(charts.category_bar({}))
    assert _renders(charts.availability_pie(0, 0))
    assert _renders(charts.issues_by_type_bar({}))
    assert _renders(charts.prevented_bar({}))
    assert _renders(charts.quality_trend_line([]))
    assert _renders(charts.quality_trend_line([{"taken_at": datetime(2026, 9, 1), "pass_rate": None, "is_demo": False}]))
