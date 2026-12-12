"""Progress indicator formulas (status cards and checklist progress).

Use these on pandas DataFrames to reproduce the dashboard figures.
"""
from __future__ import annotations

import pandas as pd


def pct(count: float, total: float) -> int:
    """Rounded whole-number percentage; 0 when the total is 0."""
    return round(count * 100 / total) if total else 0


def group_status_cards(groups: pd.DataFrame, status_col: str = "status") -> pd.DataFrame:
    """Group status cards from one row per group.

    Expected statuses: pass, fail, in_progress, todo, redo, open (Blocked),
    deferred, na, unknown, or empty for no status.
    """
    counts = groups[status_col].fillna("no_status").value_counts()
    total = len(groups)
    eligible = max(0, total - counts.get("na", 0) - counts.get("unknown", 0) - counts.get("no_status", 0))

    rows = [("Groups", total, None)]
    for key, title in [("pass", "Pass"), ("fail", "Fail"), ("in_progress", "In progress"), ("todo", "Todo")]:
        rows.append((title, int(counts.get(key, 0)), pct(counts.get(key, 0), eligible)))
    # Shown only when a group reaches that status.
    for key, title in [("redo", "Re-work"), ("open", "Blocked"), ("deferred", "Deferred"), ("unknown", "Unknown")]:
        if counts.get(key, 0) > 0:
            rows.append((title, int(counts[key]), pct(counts[key], eligible)))
    return pd.DataFrame(rows, columns=["card", "value", "pct"])


def checklist_progress(items: pd.DataFrame, status_col: str = "status") -> dict:
    """Checklist Progress from one row per checklist item.

    done = Pass + Fail + Blocked + Re-work + N/A (Deferred is not done).
    """
    done_statuses = {"pass", "fail", "open", "redo", "na"}
    total = len(items)
    done = int(items[status_col].isin(done_statuses).sum())
    return {"total": total, "done": done, "remaining": max(0, total - done), "pct": pct(done, total)}
