"""Inspection Progress Analytics - Streamlit version of the dashboard.

Run:  streamlit run streamlit_app.py

Data comes from one of three places, chosen in the sidebar:
  - the demo CSVs in docs/data/ (the same files the GitHub Pages dashboard reads),
  - freshly generated made-up data (src/generate_demo_data.py, any seed),
  - your own four CSV files, uploaded in the browser.
"""
from __future__ import annotations

import io
import sys
from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
import generate_demo_data  # noqa: E402  (lives in src/)

FILES = ["summary", "groups", "daily", "units"]
REQUIRED = {
    "summary": ["qc", "total_pods", "pods_pass", "groups", "groups_pass", "groups_fail", "groups_in_progress", "groups_todo", "as_of"],
    "groups": ["qc", "group", "units", "units_started", "units_passed", "items_total", "items_done", "items_remaining",
               "pct_done", "pass", "fail", "rework", "blocked", "na", "deferred"],
    "daily": ["qc", "date", "items_done", "pods_pass"],
    "units": ["qc", "group", "serial", "status", "items_done", "items_total", "fail", "rework", "blocked", "deferred",
              "last_updated", "key"],
}
# Fixed colours per status / QC type, same as the web dashboard.
STATUS_COLORS = {"Pass": "#257de0", "Fail": "#f47230", "Re-work": "#00b894", "Blocked": "#f2a600",
                 "N/A": "#b5b5b0", "Deferred": "#6a4ce2"}
QC_COLORS = {"IPQC": "#257de0", "OQC": "#f47230"}
BLUE, TRACK, TEXT_2 = "#257de0", "#ececec", "#5f5f5f"

st.set_page_config(page_title="Inspection Progress Analytics", page_icon=":bar_chart:", layout="wide")


# ---------- data ----------

@st.cache_data
def load_repo_data() -> dict[str, pd.DataFrame]:
    return {f: pd.read_csv(ROOT / "docs" / "data" / f"{f}.csv") for f in FILES}


@st.cache_data
def make_demo_data(seed: int, as_of: date) -> dict[str, pd.DataFrame]:
    # Round-trip through CSV so the types match the files exactly.
    return {k: pd.read_csv(io.StringIO(v.to_csv(index=False))) for k, v in generate_demo_data.build(seed, as_of).items()}


def check(tables: dict[str, pd.DataFrame]) -> list[str]:
    problems = []
    for name, cols in REQUIRED.items():
        missing = [c for c in cols if c not in tables[name].columns]
        if missing:
            problems.append(f"`{name}.csv` is missing column(s): {', '.join(missing)}")
    return problems


def prepare(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    t = {k: v.copy() for k, v in tables.items()}
    for k in t:
        t[k]["qc"] = t[k]["qc"].astype(str)
    u = t["units"]
    u["last_updated"] = pd.to_datetime(u["last_updated"], errors="coerce", utc=True)
    u["status"] = u["status"].fillna("todo").astype(str)
    t["daily"]["date"] = pd.to_datetime(t["daily"]["date"])
    return t


def to_excel(tables: dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf) as xl:
        for name, df in tables.items():
            out = df.copy()
            for c in out.select_dtypes(include=["datetimetz"]).columns:
                out[c] = out[c].dt.tz_localize(None)
            out.to_excel(xl, sheet_name=name, index=False)
    return buf.getvalue()


# ---------- chart helpers ----------

def h_height(n: int) -> int:
    return max(80, 28 * n + 30)


def meter_chart(df: pd.DataFrame, label: str, value: str, text: str, max_value: float | None = None) -> alt.Chart:
    """Horizontal bars on a grey track, with a text label at the end."""
    order = list(df[label])
    top = max_value if max_value is not None else float(df[value].max() or 1)
    base = alt.Chart(df.assign(_max=top)).encode(y=alt.Y(f"{label}:N", sort=order, title=None, axis=alt.Axis(labelLimit=220)))
    scale = alt.Scale(domain=[0, top * 1.25])  # room for the label after the longest bar
    track = base.mark_bar(color=TRACK, cornerRadiusEnd=4, height=12).encode(x=alt.X("_max:Q", axis=None, scale=scale))
    bar = base.mark_bar(color=BLUE, cornerRadiusEnd=4, height=12).encode(
        x=alt.X(f"{value}:Q", axis=None, scale=scale),
        tooltip=[alt.Tooltip(f"{label}:N"), alt.Tooltip(f"{text}:N", title="value")],
    )
    labels = base.mark_text(align="left", dx=6, color="#191919", fontSize=12).encode(
        x=alt.X(f"{value}:Q", scale=scale), text=f"{text}:N")
    return (track + bar + labels).properties(height=h_height(len(df))).configure_view(stroke=None).configure_axis(
        labelFontSize=12, labelColor="#191919", domain=False, ticks=False)


def line_chart(df: pd.DataFrame, field: str, title: str) -> alt.Chart:
    base = alt.Chart(df).encode(x=alt.X("date:T", title=None, axis=alt.Axis(format="%d %b", grid=False)))
    line = base.mark_line(color=BLUE, strokeWidth=2).encode(
        y=alt.Y(f"{field}:Q", title=None), tooltip=[alt.Tooltip("date:T", format="%d %b %Y"), alt.Tooltip(f"{field}:Q", title=title, format=",")])
    last = base.transform_window(rank="rank()", sort=[alt.SortField("date", order="descending")]).transform_filter("datum.rank == 1")
    dot = last.mark_point(color=BLUE, filled=True, size=70).encode(y=f"{field}:Q")
    return (line + dot).properties(height=240).configure_view(stroke=None)


# ---------- sidebar ----------

st.sidebar.title("Data")
source = st.sidebar.radio("Source", ["Demo data in the repo", "Generate new demo data", "Upload your own CSVs"],
                          help="Everything in the repo is made up. Uploaded files stay in your browser session.")
if source == "Generate new demo data":
    seed = st.sidebar.number_input("Seed (each one is a different factory)", min_value=0, max_value=999_999, value=7, step=1)
    as_of = st.sidebar.date_input("As of", value=date.today())
    raw = make_demo_data(int(seed), as_of)
elif source == "Upload your own CSVs":
    st.sidebar.caption("Upload all four files. Column names must match the demo files (see the README's data dictionary).")
    ups = {f: st.sidebar.file_uploader(f"{f}.csv", type="csv", key=f"up_{f}") for f in FILES}
    if not all(ups.values()):
        st.info("Upload **summary.csv**, **groups.csv**, **daily.csv** and **units.csv** in the sidebar to see your data. "
                "Tip: download the demo files below and use them as a template.")
        demo = load_repo_data()
        cols = st.columns(4)
        for c, f in zip(cols, FILES):
            c.download_button(f"Template: {f}.csv", demo[f].to_csv(index=False), f"{f}.csv", "text/csv", width="stretch")
        st.stop()
    raw = {f: pd.read_csv(ups[f]) for f in FILES}
else:
    raw = load_repo_data()

problems = check(raw)
if problems:
    st.error("These files can't be used yet:\n\n" + "\n".join(f"- {p}" for p in problems))
    st.stop()
data = prepare(raw)

qc_options = list(dict.fromkeys(data["summary"]["qc"]))
qc = st.sidebar.radio("QC type", qc_options, horizontal=True)

summary = data["summary"].set_index("qc").loc[qc]
groups = data["groups"][data["groups"]["qc"] == qc].copy()
units = data["units"][data["units"]["qc"] == qc].copy()
daily = data["daily"][data["daily"]["qc"] == qc].sort_values("date")

st.sidebar.divider()
st.sidebar.download_button("Download all data (Excel)", to_excel(data), "inspection_progress.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")

# ---------- header ----------

items_total, items_done = int(groups["items_total"].sum()), int(groups["items_done"].sum())
pct_done = items_done / items_total * 100 if items_total else 0.0
with_items = groups[groups["items_total"] > 0]
started_groups = with_items[with_items["items_done"] > 0].sort_values("pct_done", ascending=False)

st.title("Inspection Progress Analytics")
sentence = f"{qc}: **{pct_done:.1f}%** of checklist items are done, in {len(started_groups)} of {len(with_items)} groups with checklists."
if len(started_groups):
    top = started_groups.iloc[0]
    sentence += f" {top['group']} is furthest along at **{top['pct_done']:.1f}%**."
if len(with_items):
    big = with_items.sort_values("items_total", ascending=False).iloc[0]
    if big["items_done"] == 0:
        sentence += f" The largest group, {big['group']} ({int(big['items_total']):,} items), has not started."
st.markdown(sentence)
as_of_txt = pd.to_datetime(summary["as_of"], utc=True, errors="coerce")
st.caption(("Made-up demo data" if source != "Upload your own CSVs" else "Your uploaded data")
           + (f", as of {as_of_txt:%d %b %Y, %H:%M} UTC." if pd.notna(as_of_txt) else "."))

# ---------- headline numbers ----------

units_started = int(groups["units_started"].sum())
c = st.columns(4, border=True)
c[0].metric("Units", f"{int(summary['total_pods']):,}", help="Units in the unit register")
c[1].metric("Units started", f"{units_started:,}", help="At least one checklist item done")
c[2].metric("Units passed", f"{int(summary['pods_pass']):,}", help="Overall verdict Pass")
c[3].metric("Checklist items done", f"{pct_done:.1f}%", help=f"{items_done:,} of {items_total:,} items")

with st.container(border=True):
    st.subheader("Group Status")
    st.caption("Each group counted once. Fail = at least 5% of its units failed; In progress = a unit has started; Todo = nothing begun.")
    g = st.columns(5)
    g[0].metric("Groups", int(summary["groups"]))
    g[1].metric(":green[Pass]", int(summary["groups_pass"]))
    g[2].metric(":red[Fail]", int(summary["groups_fail"]))
    g[3].metric(":orange[In progress]", int(summary["groups_in_progress"]))
    g[4].metric(":gray[Todo]", int(summary["groups_todo"]))

# ---------- stages and quality ----------

left, right = st.columns(2, border=True)
with left:
    st.subheader("Units by inspection stage")
    st.caption("How far units have got, as a share of the unit register. A unit can pass with deferred items.")
    n_all = len(units)
    stages = pd.DataFrame({
        "stage": ["In unit register", "Inspection opened", "Started", "Every item checked", "Passed"],
        "units": [n_all, int(units["last_updated"].notna().sum()), int((units["items_done"] > 0).sum()),
                  int(((units["items_total"] > 0) & (units["items_done"] >= units["items_total"])).sum()),
                  int((units["status"] == "pass").sum())],
    })
    stages["text"] = [f"{v:,}" if i == 0 else f"{v:,} · {v / n_all * 100:.1f}%" if n_all else "0" for i, v in enumerate(stages["units"])]
    st.altair_chart(meter_chart(stages, "stage", "units", "text", max_value=n_all or 1), width="stretch")

with right:
    st.subheader("Quality of checked items")
    s = {k: int(groups[k].sum()) for k in ["pass", "fail", "rework", "blocked", "na", "deferred"]}
    checked = s["pass"] + s["fail"] + s["rework"] + s["blocked"]
    issues = s["fail"] + s["rework"] + s["blocked"] + s["deferred"]
    st.metric("First-pass rate", f"{s['pass'] / checked * 100:.1f}%" if checked else "—",
              help="Items marked Pass out of items checked (Pass, Fail, Re-work, Blocked; N/A left out).")
    st.caption(f"Across {checked:,} checked items · {issues:,} issues (Fail, Re-work, Blocked, Deferred).")
    q = pd.DataFrame({"status": list(STATUS_COLORS),
                      "items": [s["pass"], s["fail"], s["rework"], s["blocked"], s["na"], s["deferred"]]})
    q["order"] = range(len(q))
    st.altair_chart(
        alt.Chart(q).mark_bar(height=18, stroke="white", strokeWidth=2).encode(
            x=alt.X("items:Q", stack="normalize", axis=None),
            color=alt.Color("status:N", scale=alt.Scale(domain=list(STATUS_COLORS), range=list(STATUS_COLORS.values())),
                            legend=alt.Legend(orient="bottom", title=None, direction="horizontal")),
            order="order:Q",
            tooltip=["status:N", alt.Tooltip("items:Q", format=",")],
        ).properties(height=90).configure_view(stroke=None).configure_legend(labelFontSize=12, symbolType="square"),
        width="stretch")
    st.caption(" · ".join(f"{k} **{v:,}**" for k, v in zip(q["status"], q["items"])))

# ---------- progress and remaining work ----------

with st.container(border=True):
    st.subheader("Checklist progress by group")
    st.caption("Share of checklist items done in each group, most advanced first.")
    prog = groups.sort_values(["pct_done", "items_total"], ascending=[False, False], na_position="last").copy()
    prog["pct"] = prog["pct_done"].fillna(0)
    prog["label"] = prog["group"] + "  (" + prog["units_started"].astype(int).astype(str) + "/" + prog["units"].astype(int).astype(str) + " units)"
    prog["text"] = [f"{d:,} / {t:,} · {p:.1f}%" if t else "no checklist items"
                    for d, t, p in zip(prog["items_done"].astype(int), prog["items_total"].astype(int), prog["pct"])]
    st.altair_chart(meter_chart(prog, "label", "pct", "text", max_value=100), width="stretch")

with st.container(border=True):
    st.subheader("Where the remaining work is")
    st.caption("Checklist items still to check in each group, largest first.")
    rem = groups[groups["items_total"] > 0].sort_values("items_remaining", ascending=False).copy()
    rem["text"] = rem["items_remaining"].astype(int).map("{:,} items".format)
    st.altair_chart(meter_chart(rem, "group", "items_remaining", "text"), width="stretch")

# ---------- trends ----------

t1, t2, t3 = st.columns(3, border=True)
with t1:
    st.subheader("Items done")
    st.caption("Running total of checklist items done, by day.")
    st.altair_chart(line_chart(daily, "items_done", "Items done"), width="stretch")
with t2:
    st.subheader("Units passed")
    st.caption("Units whose overall verdict is Pass, by day.")
    st.altair_chart(line_chart(daily, "pods_pass", "Units passed"), width="stretch")
with t3:
    st.subheader("Checked per day")
    st.caption("Change from the day before. Below zero means an answer was cleared.")
    per_day = daily.assign(checked=daily["items_done"].diff()).dropna(subset=["checked"])
    st.altair_chart(
        alt.Chart(per_day).mark_bar(color=BLUE, cornerRadiusEnd=3).encode(
            x=alt.X("date:T", title=None, axis=alt.Axis(format="%d %b", grid=False)),
            y=alt.Y("checked:Q", title=None),
            tooltip=[alt.Tooltip("date:T", format="%d %b %Y"), alt.Tooltip("checked:Q", title="Items checked", format=",")],
        ).properties(height=240).configure_view(stroke=None),
        width="stretch")

# ---------- issues ----------

with st.container(border=True):
    st.subheader("Issues found by group")
    st.caption("Checklist items marked Fail, Re-work, Blocked or Deferred. Groups with none are left out.")
    iss = groups[["group", "fail", "rework", "blocked", "deferred"]].rename(
        columns={"fail": "Fail", "rework": "Re-work", "blocked": "Blocked", "deferred": "Deferred"})
    iss["total"] = iss[["Fail", "Re-work", "Blocked", "Deferred"]].sum(axis=1)
    iss = iss[iss["total"] > 0].sort_values("total", ascending=False)
    if iss.empty:
        st.info(f"No issues recorded for {qc}.")
    else:
        kinds = ["Fail", "Re-work", "Blocked", "Deferred"]
        long = iss.melt(id_vars=["group", "total"], value_vars=kinds, var_name="kind", value_name="items")
        long["k"] = long["kind"].map({k: i for i, k in enumerate(kinds)})
        order = list(iss["group"])
        bars = alt.Chart(long).mark_bar(height=18, stroke="white", strokeWidth=2).encode(
            y=alt.Y("group:N", sort=order, title=None, axis=alt.Axis(labelOverlap=False, labelFontSize=12, labelLimit=240, ticks=False, domain=False)),
            x=alt.X("items:Q", title="Items", axis=alt.Axis(tickCount=6)),
            color=alt.Color("kind:N", scale=alt.Scale(domain=kinds, range=[STATUS_COLORS[k] for k in kinds]),
                            legend=alt.Legend(orient="top", title=None)),
            order="k:Q",
            tooltip=["group:N", "kind:N", alt.Tooltip("items:Q", format=",")],
        )
        totals = alt.Chart(iss).mark_text(align="left", dx=6, fontSize=12).encode(
            y=alt.Y("group:N", sort=order), x="total:Q", text=alt.Text("total:Q", format=","))
        st.altair_chart((bars + totals).properties(height=34 * len(iss) + 40).configure_view(stroke=None), width="stretch")

# ---------- IPQC vs OQC, started units ----------

c1, c2 = st.columns(2, border=True)
with c1:
    st.subheader("IPQC vs OQC by group")
    st.caption("Share of checklist items done, for groups with checklists in both QC types. Not affected by the QC type switch.")
    gg = data["groups"]
    if {"IPQC", "OQC"} <= set(gg["qc"]):
        ip = gg[(gg["qc"] == "IPQC") & (gg["items_total"] > 0)].set_index("group")["pct_done"]
        oq = gg[(gg["qc"] == "OQC") & (gg["items_total"] > 0)].set_index("group")["pct_done"]
        both = pd.DataFrame({"IPQC": ip, "OQC": oq}).dropna()
        both = both.assign(hi=both.max(axis=1), lo=both.min(axis=1)).sort_values("hi", ascending=False).reset_index(names="group")
        order = list(both["group"])
        rule = alt.Chart(both).mark_rule(color="#c8c8c8", strokeWidth=2).encode(
            y=alt.Y("group:N", sort=order, title=None, axis=alt.Axis(labelOverlap=False, labelFontSize=12, labelLimit=240, ticks=False, domain=False)), x=alt.X("lo:Q", title="% of items done", scale=alt.Scale(domain=[0, 100])), x2="hi:Q")
        pts = alt.Chart(both.melt(id_vars="group", value_vars=["IPQC", "OQC"], var_name="QC", value_name="pct")).mark_circle(
            size=110, opacity=1, stroke="white", strokeWidth=2).encode(
            y=alt.Y("group:N", sort=order), x="pct:Q",
            color=alt.Color("QC:N", scale=alt.Scale(domain=list(QC_COLORS), range=list(QC_COLORS.values())), legend=alt.Legend(orient="top", title=None)),
            tooltip=["group:N", "QC:N", alt.Tooltip("pct:Q", title="% done", format=".1f")])
        st.altair_chart((rule + pts).properties(height=34 * len(both) + 60).configure_view(stroke=None), width="stretch")
    else:
        st.info("Needs both IPQC and OQC rows in groups.csv.")

with c2:
    st.subheader("How far started units are")
    st.caption("Each dot is a unit with at least one item done, at its share of items done. Filled = passed.")
    su = units[units["items_done"] > 0].copy()
    if su.empty:
        st.info(f"No {qc} unit has started yet.")
    else:
        su["pct"] = su["items_done"] / su["items_total"].where(su["items_total"] > 0) * 100
        su["Verdict"] = su["status"].map(lambda v: "Passed" if v == "pass" else "Not passed yet")
        counts = su["group"].value_counts()
        su["label"] = su["group"].map(lambda g: f"{g} ({counts[g]})")
        order = [f"{g} ({n})" for g, n in counts.items()]
        st.altair_chart(
            alt.Chart(su).mark_point(size=45, strokeWidth=1.5).encode(
                y=alt.Y("label:N", sort=order, title=None, axis=alt.Axis(labelOverlap=False, labelFontSize=12, labelLimit=240, ticks=False, domain=False)),
                yOffset=alt.YOffset("jitter:Q", scale=alt.Scale(domain=[-1, 1])),
                x=alt.X("pct:Q", title="% of items done", scale=alt.Scale(domain=[0, 100])),
                color=alt.value(BLUE),
                fill=alt.Fill("Verdict:N", scale=alt.Scale(domain=["Passed", "Not passed yet"], range=[BLUE, "white"]),
                              legend=alt.Legend(orient="top", title=None)),
                tooltip=["serial:N", "group:N", "status:N", alt.Tooltip("pct:Q", title="% done", format=".1f")],
            ).transform_calculate(jitter="random() * 1.6 - 0.8").properties(height=40 * len(order) + 60).configure_view(stroke=None),
            width="stretch")

# ---------- units table ----------

with st.container(border=True):
    st.subheader("Units started")
    f1, f2, f3 = st.columns([2, 2, 1])
    pick_groups = f1.multiselect("Groups", sorted(units["group"].unique()), placeholder="All groups")
    pick_status = f2.multiselect("Overall verdict", sorted(units["status"].unique()), placeholder="All verdicts")
    search = f3.text_input("Unit contains", placeholder="e.g. U0012")
    tab = units[units["items_done"] > 0]
    if pick_groups:
        tab = tab[tab["group"].isin(pick_groups)]
    if pick_status:
        tab = tab[tab["status"].isin(pick_status)]
    if search:
        tab = tab[tab["serial"].astype(str).str.contains(search, case=False, regex=False)]
    tab = tab.sort_values("items_done", ascending=False)
    show = tab[["group", "serial", "status", "items_done", "items_total", "fail", "rework", "blocked", "deferred", "last_updated"]].assign(
        pct=lambda d: d["items_done"] / d["items_total"].where(d["items_total"] > 0) * 100,
        last_updated=lambda d: d["last_updated"].dt.tz_localize(None))
    st.caption(f"{len(show):,} units with at least one checklist item done.")
    st.dataframe(
        show, hide_index=True, width="stretch", height=420,
        column_order=["group", "serial", "status", "pct", "items_done", "items_total", "fail", "rework", "blocked", "deferred", "last_updated"],
        column_config={
            "group": "Group", "serial": "Unit", "status": "Overall verdict",
            "pct": st.column_config.ProgressColumn("Done", format="%.0f%%", min_value=0, max_value=100),
            "items_done": st.column_config.NumberColumn("Items done", format="%d"),
            "items_total": st.column_config.NumberColumn("Items total", format="%d"),
            "fail": "Fail", "rework": "Re-work", "blocked": "Blocked", "deferred": "Deferred",
            "last_updated": st.column_config.DatetimeColumn("Last updated", format="D MMM YYYY"),
        })
    st.download_button("Download these units (CSV)", show.to_csv(index=False), f"units_{qc.lower()}.csv", "text/csv")

with st.expander("How the numbers are worked out"):
    st.markdown(
        "- **Done** items = Pass + Fail + Blocked + Re-work + N/A. Deferred is not done. Remaining = total − done.\n"
        "- **First-pass rate** = Pass ÷ (Pass + Fail + Re-work + Blocked). N/A and Deferred are left out.\n"
        "- **Unit verdict**: Pass when every item is checked with no Fail, Re-work or Blocked; Fail when fully checked with a Fail; otherwise Todo.\n"
        "- **Group status**: Pass if every unit passed, Fail if at least 5% of units failed, In progress if any unit started, else Todo.\n"
        "- Items count checklist items and sub-items together.\n"
        "- All data in the repository is made up by `src/generate_demo_data.py`, for demonstration only.")
