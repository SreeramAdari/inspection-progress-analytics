"""Progress by group: a static chart and an Excel workbook from the demo data.

Usage:
    python src/progress_by_group.py

Output (reports/):
    progress_by_group.png    checklist items done per group, IPQC and OQC side by side
    progress_by_group.xlsx   one sheet per QC type
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "demo"
REPORTS = ROOT / "reports"

BLUE, TRACK, TEXT, TEXT_2 = "#257de0", "#efefef", "#191919", "#666666"


def meter_panel(ax, t: pd.DataFrame, title: str) -> None:
    n = len(t)
    ax.set_xlim(0, 100)
    ax.set_ylim(n - 0.5, -0.9)
    ax.axis("off")
    ax.text(-62, -0.85, title, fontsize=12, fontweight="bold", color=TEXT, va="center")
    tot, done = t["items_total"].sum(), t["items_done"].sum()
    if tot:
        ax.text(100, -0.85, f"{done:,} of {tot:,} items done ({done / tot * 100:.1f}%)", fontsize=9, color=TEXT_2, ha="right", va="center")
    for i, r in enumerate(t.itertuples()):
        ax.text(-62, i, r.group, fontsize=9, color=TEXT, va="center")
        ax.text(-24, i, f"{r.units_started}/{r.units} units", fontsize=8, color=TEXT_2, va="center")
        ax.barh(i, 100, height=0.42, color=TRACK)
        if r.items_total == 0:
            ax.text(1, i, "no checklist items", fontsize=8, color=TEXT_2, va="center")
            continue
        pct = r.items_done / r.items_total * 100
        if pct > 0:
            ax.barh(i, max(pct, 0.6), height=0.42, color=BLUE)
        ax.text(pct + 1.5, i, f"{r.items_done:,} / {r.items_total:,}   {pct:.1f}%", fontsize=8, color=TEXT, va="center")


def main() -> None:
    REPORTS.mkdir(exist_ok=True)
    groups = pd.read_csv(DATA / "groups.csv")
    tables = {}
    for qc, t in groups.groupby("qc", sort=False):
        tables[qc] = t.sort_values(["pct_done", "items_total"], ascending=[False, False], na_position="last").reset_index(drop=True)
        print(f"\n{qc}")
        print(tables[qc][["group", "units", "units_started", "units_passed", "items_done", "items_total", "pct_done"]].to_string(index=False))

    with pd.ExcelWriter(REPORTS / "progress_by_group.xlsx") as xl:
        for qc, t in tables.items():
            t.to_excel(xl, sheet_name=qc, index=False)

    rows = max(len(t) for t in tables.values())
    fig, axes = plt.subplots(1, len(tables), figsize=(16, 0.42 * rows + 1.6))
    for ax, (qc, t) in zip(axes, tables.items()):
        meter_panel(ax, t, f"{qc} - checklist items done, by group")
    fig.text(0.01, 0.01, "Made-up demo data. Done = Pass + Fail + Blocked + Re-work + N/A (Deferred not done). "
             "'units' = units started / units in the group.", fontsize=8, color=TEXT_2)
    fig.subplots_adjust(left=0.2, right=0.98, wspace=0.85, top=0.95, bottom=0.07)
    fig.savefig(REPORTS / "progress_by_group.png", dpi=150, facecolor="white")
    print(f"\nSaved {REPORTS / 'progress_by_group.png'} and {REPORTS / 'progress_by_group.xlsx'}")


if __name__ == "__main__":
    main()
