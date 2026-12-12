"""Generate made-up inspection data for the demo dashboard.

Everything here is synthetic: a fictional modular-building factory with two QC stages,
IPQC (in-process) and OQC (outgoing). The output has the same shape as the real data the
analysis was built on, so every script and the dashboard run unchanged.

Usage:
    python src/generate_demo_data.py            # default seed 42, as of today
    python src/generate_demo_data.py --seed 7 --as-of 2026-12-12

Output: data/demo/{summary,groups,daily,units}.csv and a copy in docs/data/ for the site.
"""
from __future__ import annotations

import argparse
import random
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

# (group, units, checklist items per unit) per QC type. Names are generic on purpose.
GROUPS = {
    "IPQC": [
        ("Floor Panel", 240, 42), ("Wall Panel", 180, 55), ("Ceiling Panel", 120, 38),
        ("Roof Cassette", 60, 64), ("Kitchen", 36, 96), ("Bathroom", 36, 118),
        ("Storage", 48, 30), ("Electrical", 40, 72), ("Plumbing", 40, 66),
        ("HVAC", 24, 80), ("Doors & Windows", 90, 22), ("Stairs", 8, 0),
    ],
    "OQC": [
        ("Wall Panel", 180, 28), ("Ceiling Panel", 120, 20), ("Kitchen", 36, 48),
        ("Bathroom", 36, 52), ("Storage", 48, 18), ("Electrical", 40, 36),
        ("Plumbing", 40, 30), ("HVAC", 24, 34), ("Doors & Windows", 90, 12), ("Finishes", 60, 44),
    ],
}

# How far each QC stage has got: share of units started, per group (randomised around this).
STARTED_SHARE = {"IPQC": 0.45, "OQC": 0.22}
# Share of started units with no issues, and how an issue splits by kind.
CLEAN_UNITS = 0.7
ISSUES = [("fail", 0.4), ("rework", 0.3), ("blocked", 0.1), ("deferred", 0.2)]
# A group counts as Fail when at least this share of its units failed.
GROUP_FAIL_SHARE = 0.05


def pick_issue(rng: random.Random) -> str:
    r, acc = rng.random(), 0.0
    for k, p in ISSUES:
        acc += p
        if r < acc:
            return k
    return "fail"


def build(seed: int, as_of: date) -> dict[str, pd.DataFrame]:
    rng = random.Random(seed)
    start = as_of - timedelta(days=29)
    summary, groups, units, events = [], [], [], []

    for qc, glist in GROUPS.items():
        for gi, (gname, n_units, n_items) in enumerate(glist):
            share = 0.0 if n_items == 0 else max(0.0, min(0.95, rng.gauss(STARTED_SHARE[qc], 0.18) * (1.4 if gi < 3 else 1.0)))
            if rng.random() < 0.2:
                share = 0.0  # some groups have not started at all
            for ui in range(n_units):
                serial = f"{qc[0]}{gi + 1:02d}-U{ui + 1:04d}"
                c = dict.fromkeys(["pass", "fail", "rework", "blocked", "na", "deferred"], 0)
                opened = rng.random() < share * 1.15
                started = opened and rng.random() < 0.9
                done_target = 0
                if started:
                    # Most started units are either nearly done or partly done.
                    done_target = n_items if rng.random() < 0.55 else rng.randint(1, max(1, n_items - 1))
                    # About 70% of units are clean; the rest carry 1-3 issues.
                    issues = 0 if rng.random() < CLEAN_UNITS else rng.randint(1, 3)
                    for _ in range(min(issues, done_target)):
                        c[pick_issue(rng)] += 1
                    na = sum(rng.random() < 0.02 for _ in range(done_target - sum(c.values())))
                    c["na"] += na
                    c["pass"] += done_target - sum(c.values())
                done = c["pass"] + c["fail"] + c["rework"] + c["blocked"] + c["na"]
                fully = n_items > 0 and done + c["deferred"] >= n_items
                status = "todo"
                if fully and c["fail"] + c["rework"] + c["blocked"] == 0:
                    status = "pass"
                elif fully and c["fail"] > 0:
                    status = "fail"
                last = None
                if opened:
                    day = start + timedelta(days=rng.randint(0, 29))
                    last = datetime(day.year, day.month, day.day, rng.randint(6, 17), rng.randint(0, 59), tzinfo=timezone.utc)
                    # Spread this unit's checks over the days up to its last update.
                    first = max(start, day - timedelta(days=rng.randint(0, 6)))
                    span = (day - first).days + 1
                    for k in range(done):
                        events.append((qc, first + timedelta(days=min(span - 1, k * span // max(1, done))), 1, 0))
                    if status == "pass":
                        events.append((qc, day, 0, 1))
                units.append({
                    "qc": qc, "group": gname, "unit": gname, "serial": serial, "status": status,
                    "items_done": done, "items_total": n_items, "fail": c["fail"], "rework": c["rework"],
                    "blocked": c["blocked"], "deferred": c["deferred"],
                    "last_updated": last.strftime("%Y-%m-%dT%H:%M:%SZ") if last else "",
                    "key": f"{qc}:{serial}", "_c": c, "_started": done > 0,
                })

    u = pd.DataFrame(units)
    for (qc, gname), g in u.groupby(["qc", "group"], sort=False):
        c = pd.DataFrame(list(g["_c"])).sum()
        total = int(g["items_total"].sum())
        done = int(g["items_done"].sum())
        groups.append({
            "qc": qc, "group": gname, "units": len(g), "units_started": int(g["_started"].sum()),
            "units_passed": int((g["status"] == "pass").sum()), "items_total": total, "items_done": done,
            "items_remaining": total - done, "pct_done": round(done / total * 100, 1) if total else None,
            "pass": int(c["pass"]), "fail": int(c["fail"]), "rework": int(c["rework"]), "blocked": int(c["blocked"]),
            "na": int(c["na"]), "deferred": int(c["deferred"]), "todo": total - done - int(c["deferred"]),
        })
    gdf = pd.DataFrame(groups)

    for qc in GROUPS:
        g = u[u["qc"] == qc]
        gstat = []
        for gname, gu in g.groupby("group", sort=False):
            if gu["items_total"].sum() == 0:
                continue
            if (gu["status"] == "pass").all():
                gstat.append("pass")
            elif (gu["status"] == "fail").mean() >= GROUP_FAIL_SHARE:
                gstat.append("fail")
            elif gu["_started"].any():
                gstat.append("in_progress")
            else:
                gstat.append("todo")
        summary.append({
            "qc": qc, "total_pods": len(g), "pods_pass": int((g["status"] == "pass").sum()),
            "pods_fail": int((g["status"] == "fail").sum()), "pods_todo": int((g["status"] == "todo").sum()),
            "pods_without_inspection": int((g["last_updated"] == "").sum()), "groups": len(gstat),
            "groups_pass": gstat.count("pass"), "groups_fail": gstat.count("fail"),
            "groups_in_progress": gstat.count("in_progress"), "groups_todo": gstat.count("todo"), "groups_unknown": 0,
            "as_of": datetime(as_of.year, as_of.month, as_of.day, 6, 0, tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })

    ev = pd.DataFrame(events, columns=["qc", "date", "checked", "passed"])
    daily = []
    for qc in GROUPS:
        e = ev[ev["qc"] == qc]
        n_groups = int((gdf[(gdf["qc"] == qc)]["items_total"] > 0).sum())
        total = int(gdf[gdf["qc"] == qc]["items_total"].sum())
        for i in range(30):
            d = start + timedelta(days=i)
            upto = e[e["date"] <= d]
            daily.append({
                "qc": qc, "date": d.isoformat(), "items_done": int(upto["checked"].sum()), "items_total": total,
                "items_fail": 0, "groups_covered": n_groups, "groups_expected": n_groups,
                "pods_pass": int(upto["passed"].sum()), "pods_total": int((u["qc"] == qc).sum()),
            })

    return {
        "summary": pd.DataFrame(summary),
        "groups": gdf,
        "daily": pd.DataFrame(daily),
        "units": u.drop(columns=["_c", "_started"]),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    args = ap.parse_args()
    tables = build(args.seed, args.as_of)
    for folder in [ROOT / "data" / "demo", ROOT / "docs" / "data"]:
        folder.mkdir(parents=True, exist_ok=True)
        for name, df in tables.items():
            df.to_csv(folder / f"{name}.csv", index=False)
    for name, df in tables.items():
        print(f"{name}.csv  {len(df)} rows")


if __name__ == "__main__":
    main()
