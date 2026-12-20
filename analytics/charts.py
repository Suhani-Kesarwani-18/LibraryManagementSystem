"""Matplotlib chart builders. They return Figure objects and never touch the database.

Figure (not pyplot) is used so charts work inside the Qt window and in headless tests.
Every chart shows a friendly 'No data yet' message when it has nothing to draw.
"""
from __future__ import annotations

from matplotlib.figure import Figure

from analytics.quality_metrics import RULES

# Modern tailored palette: Teal primary, Deep Navy, Sky, Amber, Rose, Emerald, Slate
PALETTE = ["#0d9488", "#1e293b", "#0284c7", "#d97706", "#dc2626", "#7c3aed", "#059669", "#64748b"]


def _new_figure(title: str, size: tuple[float, float] = (5.2, 3.3)):
    fig = Figure(figsize=size, layout="constrained", facecolor="#ffffff")
    ax = fig.add_subplot(111)
    ax.set_facecolor("#ffffff")
    ax.set_title(title, fontsize=10.5, fontweight="bold", color="#0f172a", pad=10)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#cbd5e1")
    ax.spines["bottom"].set_color("#cbd5e1")
    ax.tick_params(colors="#475569")
    return fig, ax


def _empty(ax, message: str = "No data yet") -> None:
    ax.text(0.5, 0.5, message, ha="center", va="center", fontsize=10, color="#94a3b8", transform=ax.transAxes)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)


def category_bar(counts: dict[str, int]) -> Figure:
    fig, ax = _new_figure("Books by Category")
    if not counts:
        _empty(ax, "No books yet")
        return fig
    labels = list(counts)
    bars = ax.barh(labels, [counts[k] for k in labels], color="#0d9488", height=0.65)
    ax.invert_yaxis()
    ax.bar_label(bars, padding=3, fontsize=8, color="#0f172a", fontweight="bold")
    ax.set_xlabel("Titles", color="#64748b", fontsize=8.5)
    ax.tick_params(axis="y", labelsize=8, color="#64748b")
    ax.grid(axis="x", linestyle="--", alpha=0.3, color="#cbd5e1")
    return fig


def availability_pie(available: int, issued: int, other: int = 0) -> Figure:
    fig, ax = _new_figure("Copy Availability", (4.2, 3.3))
    values = [("Available", available, "#059669"), ("Issued", issued, "#d97706"), ("Lost/Withdrawn", other, "#94a3b8")]
    values = [v for v in values if v[1] > 0]
    if not values:
        _empty(ax, "No copies yet")
        return fig
    wedges, texts = ax.pie(
        [v[1] for v in values],
        labels=[f"{v[0]} ({v[1]})" for v in values],
        colors=[v[2] for v in values],
        startangle=90,
        wedgeprops={"width": 0.45, "edgecolor": "#ffffff", "linewidth": 2},
        textprops={"fontsize": 8, "color": "#1e293b"}
    )
    for spine in ax.spines.values():
        spine.set_visible(False)
    return fig


def _short_rule(code: str) -> str:
    return code.replace("_", " ").title() if code in RULES else code.replace("_", " ").title()


def issues_by_type_bar(issues_by_type: dict[str, int]) -> Figure:
    fig, ax = _new_figure("Existing Quality Issues by Rule")
    if not issues_by_type:
        _empty(ax, "No existing issues found")
        return fig
    labels = [_short_rule(k) for k in issues_by_type]
    bars = ax.barh(labels, list(issues_by_type.values()), color="#dc2626", height=0.65)
    ax.invert_yaxis()
    ax.bar_label(bars, padding=3, fontsize=8, color="#0f172a", fontweight="bold")
    ax.tick_params(axis="y", labelsize=7.5, color="#64748b")
    ax.grid(axis="x", linestyle="--", alpha=0.3, color="#cbd5e1")
    return fig


def prevented_bar(by_type: dict[str, int]) -> Figure:
    fig, ax = _new_figure("Attempts Prevented (by Type)")
    if not by_type:
        _empty(ax, "No prevented attempts recorded yet")
        return fig
    labels = [k.replace("_", " ").title() for k in by_type]
    colors = ["#0d9488", "#d97706", "#0284c7", "#7c3aed"][:len(labels)]
    bars = ax.bar(labels, list(by_type.values()), color=colors, width=0.55)
    ax.bar_label(bars, padding=3, fontsize=8, color="#0f172a", fontweight="bold")
    ax.tick_params(axis="x", labelsize=7.5, rotation=15, color="#64748b")
    ax.set_ylabel("Count", color="#64748b", fontsize=8.5)
    ax.grid(axis="y", linestyle="--", alpha=0.3, color="#cbd5e1")
    return fig


def quality_trend_line(history: list[dict]) -> Figure:
    """history rows: {'taken_at': datetime, 'pass_rate': float|None, 'is_demo': bool}."""
    fig, ax = _new_figure("Data-Quality Pass Rate Over Time")
    points = [h for h in history if h.get("pass_rate") is not None]
    if not points:
        _empty(ax, "No snapshots yet - click 'Save snapshot' to start a baseline")
        return fig
    measured = [h for h in points if not h["is_demo"]]
    demo = [h for h in points if h["is_demo"]]
    if measured:
        ax.plot([h["taken_at"] for h in measured], [h["pass_rate"] for h in measured],
                marker="o", color="#0d9488", linewidth=2, label="Measured")
    if demo:
        ax.plot([h["taken_at"] for h in demo], [h["pass_rate"] for h in demo],
                marker="s", linestyle="--", color="#94a3b8", linewidth=1.5, label="DEMO sample data")
    ax.set_ylim(0, 105)
    ax.set_ylabel("Pass rate (%)", color="#64748b", fontsize=8.5)
    ax.tick_params(axis="x", labelsize=7.5, rotation=20, color="#64748b")
    ax.legend(fontsize=8, framealpha=0.9, edgecolor="#cbd5e1")
    ax.grid(alpha=0.25, linestyle="--", color="#cbd5e1")
    return fig


def monthly_trend_bar(trend: list[dict]) -> Figure:
    """trend rows: {'month': 'YYYY-MM', 'issues': int, 'returns': int}."""
    fig, ax = _new_figure("Monthly Circulation Trend (Issues vs Returns)")
    if not trend:
        _empty(ax, "No circulation transactions recorded yet")
        return fig
    months = [r["month"] for r in trend]
    issues = [r["issues"] for r in trend]
    returns = [r["returns"] for r in trend]
    x = list(range(len(months)))
    w = 0.36
    b1 = ax.bar([i - w / 2 for i in x], issues, width=w, color="#0d9488", label="Issues")
    b2 = ax.bar([i + w / 2 for i in x], returns, width=w, color="#0284c7", label="Returns")
    ax.bar_label(b1, padding=2, fontsize=7.5, color="#0f172a")
    ax.bar_label(b2, padding=2, fontsize=7.5, color="#0f172a")
    ax.set_xticks(x)
    ax.set_xticklabels(months, fontsize=8, color="#475569")
    ax.set_ylabel("Transactions", color="#64748b", fontsize=8.5)
    ax.legend(fontsize=8, framealpha=0.9, edgecolor="#cbd5e1")
    ax.grid(axis="y", alpha=0.25, linestyle="--", color="#cbd5e1")
    return fig


def daily_issues_bar(daily_series: list[dict]) -> Figure:
    """daily_series rows: {'day': 'DD MMM', 'issues': int, 'returns': int}."""
    fig, ax = _new_figure("Daily Book Issues (Last 10 Days)")
    if not daily_series or sum(r["issues"] for r in daily_series) == 0:
        _empty(ax, "No daily issue transactions in this period")
        return fig
    days = [r["day"] for r in daily_series]
    vals = [r["issues"] for r in daily_series]
    bars = ax.bar(days, vals, color="#0d9488", width=0.58)
    ax.bar_label(bars, padding=2, fontsize=7.5, color="#0f172a", fontweight="bold")
    ax.tick_params(axis="x", labelsize=7.5, rotation=25, color="#64748b")
    ax.set_ylabel("Books Issued", color="#64748b", fontsize=8.5)
    ax.grid(axis="y", linestyle="--", alpha=0.3, color="#cbd5e1")
    return fig


def daily_returns_bar(daily_series: list[dict]) -> Figure:
    """daily_series rows: {'day': 'DD MMM', 'issues': int, 'returns': int}."""
    fig, ax = _new_figure("Daily Book Returns (Last 10 Days)")
    if not daily_series or sum(r["returns"] for r in daily_series) == 0:
        _empty(ax, "No daily return transactions in this period")
        return fig
    days = [r["day"] for r in daily_series]
    vals = [r["returns"] for r in daily_series]
    bars = ax.bar(days, vals, color="#0284c7", width=0.58)
    ax.bar_label(bars, padding=2, fontsize=7.5, color="#0f172a", fontweight="bold")
    ax.tick_params(axis="x", labelsize=7.5, rotation=25, color="#64748b")
    ax.set_ylabel("Books Returned", color="#64748b", fontsize=8.5)
    ax.grid(axis="y", linestyle="--", alpha=0.3, color="#cbd5e1")
    return fig


def most_borrowed_bar(most_borrowed: list[dict]) -> Figure:
    """most_borrowed rows: {'title': str, 'count': int}."""
    fig, ax = _new_figure("Most Borrowed Books")
    if not most_borrowed:
        _empty(ax, "No borrowing records yet")
        return fig
    labels = [(r["title"][:26] + "..." if len(r["title"]) > 28 else r["title"]) for r in most_borrowed]
    counts = [r["count"] for r in most_borrowed]
    bars = ax.barh(labels, counts, color="#059669", height=0.6)
    ax.invert_yaxis()
    ax.bar_label(bars, padding=3, fontsize=8, color="#0f172a", fontweight="bold")
    ax.set_xlabel("Total Loans", color="#64748b", fontsize=8.5)
    ax.tick_params(axis="y", labelsize=8, color="#64748b")
    ax.grid(axis="x", linestyle="--", alpha=0.3, color="#cbd5e1")
    return fig
