# Inspection Progress Analytics

A dashboard and a few Python scripts for following **factory quality-control inspections**:
how far each inspection stage has got, where the remaining work is, and how good the work
done so far is.

> All data in this repository is **made up** by `src/generate_demo_data.py`. It describes a
> fictional modular-building factory with two QC stages: **IPQC** (in-process) and **OQC**
> (outgoing).

**Live demo:** https://sreeramadari.github.io/inspection-progress-analytics/

[![Dashboard overview: headline numbers, group status, inspection stages and quality of checked items](images/dashboard-overview.png)](https://sreeramadari.github.io/inspection-progress-analytics/)

## What the dashboard shows

Switch between IPQC and OQC at the top; every view follows.

![Issues found by group: Fail, Re-work, Blocked and Deferred items per group](images/dashboard-issues.png)

| View | Question it answers |
|------|--------------------|
| Headline numbers | How many units, how many started and passed, what share of checklist items is done? |
| Group Status | How many groups are Pass, Fail, In progress or Todo? |
| Units by inspection stage | How many units are in the register → opened → started → fully checked → passed? |
| Quality of checked items | First-pass rate, and how checked items split by Pass / Fail / Re-work / Blocked / N/A / Deferred |
| Checklist progress by group | Which groups are furthest along? |
| Where the remaining work is | Which groups hold the most items still to check? |
| Trends (30 days) | Items done, units passed and items checked per day |
| Issues by group | Where Fail, Re-work, Blocked and Deferred items are |
| IPQC vs OQC by group | Is outgoing QC keeping up with in-process QC, group by group? |
| How far started units are | One dot per started unit at its share of items done |
| Units started | Table of every unit with work done |

## Project layout

```
docs/                 the dashboard (static site, served by GitHub Pages)
  index.html          page + a small data layer (d3 v7 from a CDN)
  data/*.csv          demo data the page loads
data/demo/*.csv       the same demo data, for the Python scripts
src/
  generate_demo_data.py   makes the demo data (fixed seed, reproducible)
  indicators.py           the metric formulas, for use with pandas
  progress_by_group.py    static chart + Excel workbook in reports/
reports/              outputs of the scripts
images/               screenshots used in this README
```

`progress_by_group.py` also draws a static version of the progress view:

![Checklist items done by group, IPQC and OQC](reports/progress_by_group.png)

## Run it

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python src/generate_demo_data.py      # new demo data (use --seed N for another factory)
python src/progress_by_group.py       # reports/progress_by_group.png and .xlsx
python -m http.server 8000 --directory docs   # then open http://localhost:8000
```

The page has to be served over http (not opened as a file) because it loads CSVs.

## Data dictionary

| File | One row per | Main columns |
|------|-------------|--------------|
| `summary.csv` | QC type | units, units passed / failed, groups by status |
| `groups.csv` | QC type × group | units, units started / passed, items total / done / remaining, items by status |
| `daily.csv` | QC type × day | cumulative items done, units passed |
| `units.csv` | unit | group, serial, overall verdict, items done / total, issues, last updated |

## Metric definitions

- **Done** items = Pass + Fail + Blocked + Re-work + N/A. Deferred is not done. Remaining = total − done.
- **% done** = done ÷ total checklist items.
- **First-pass rate** = Pass ÷ (Pass + Fail + Re-work + Blocked). N/A and Deferred are left out.
- **Unit verdict**: Pass when every item is checked with no Fail, Re-work or Blocked; Fail when fully checked with a Fail; otherwise Todo.
- **Group status**: Pass if every unit passed, Fail if at least 5% of units failed, In progress if any unit started, else Todo.
- **Items checked per day** = items done on a day minus the day before.

## Publish the dashboard with GitHub Pages

1. On GitHub: **Settings → Pages**.
2. *Source*: **Deploy from a branch**; *Branch*: `main`, folder **`/docs`**; **Save**.
3. After a minute the site is at `https://<your-user>.github.io/inspection-progress-analytics/`.

## Tech

Python (pandas, matplotlib, openpyxl) · d3 v7 · plain HTML/CSS, no build step.
