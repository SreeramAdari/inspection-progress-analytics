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
streamlit_app.py      the dashboard as a Streamlit app (reads docs/data/)
.streamlit/           Streamlit theme
src/
  generate_demo_data.py   makes the demo data (fixed seed, reproducible)
  indicators.py           the metric formulas, for use with pandas
  progress_by_group.py    static chart + Excel workbook in reports/
reports/              outputs of the scripts
images/               screenshots used in this README
```

`progress_by_group.py` also draws a static version of the progress view:

![Checklist items done by group, IPQC and OQC](reports/progress_by_group.png)

## Use it yourself

### Option 1: your own copy on GitHub, no install

1. Click **Fork** (top right of this page) to copy the repository to your GitHub account.
2. In your fork, open **Settings → Pages**. Set *Source* to **Deploy from a branch**, branch `main`, folder `/docs`, and click **Save**.
3. About a minute later your dashboard is live at `https://<your-user>.github.io/inspection-progress-analytics/`.
4. To change the data, open a file in `docs/data/` (for example `groups.csv`), click the pencil icon, edit it and click **Commit changes**. The site updates itself about a minute later.

### Option 2: run it on your computer

You need [Git](https://git-scm.com/downloads) and [Python 3.10 or later](https://www.python.org/downloads/).

```bash
git clone https://github.com/SreeramAdari/inspection-progress-analytics.git
cd inspection-progress-analytics

python -m venv .venv
.\.venv\Scripts\Activate.ps1     # Windows PowerShell
source .venv/bin/activate        # macOS / Linux
pip install -r requirements.txt

python -m http.server 8000 --directory docs
```

Open http://localhost:8000; Ctrl+C stops the server. The page must be served this way: opening `index.html` as a file does not load the data.

### Option 3: the Streamlit app

`streamlit_app.py` is the same dashboard as a [Streamlit](https://streamlit.io) app, with extras: a sidebar to **upload your own four CSVs** or **generate new demo data** from any seed, filters and search on the units table, and CSV / Excel downloads.

```bash
streamlit run streamlit_app.py      # opens http://localhost:8501
```

To put it online for free: sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub, click **Create app**, pick this repository (or your fork), branch `main`, file `streamlit_app.py`, and **Deploy**. It redeploys by itself on every push. Uploaded files stay in the visitor's browser session and are not saved.

### Change the data

**New made-up data.** Each seed gives a different fictional factory:

```bash
python src/generate_demo_data.py --seed 7 --as-of 2026-12-31
```

This rewrites `data/demo/` (for the scripts) and `docs/data/` (for the page); refresh the page to see it. To change group names, unit counts or checklist sizes, edit `GROUPS` at the top of `src/generate_demo_data.py`. To change how far each QC stage has got, edit `STARTED_SHARE`.

**Your own data.** Replace the four files in `docs/data/` with your own, keeping the file names and column names (see [Data dictionary](#data-dictionary)):

- `summary.csv`: one row per QC type. The `qc` values (`IPQC`, `OQC`) are the choices in the QC type menu.
- `groups.csv`: totals per QC type and group. They should add up to the rows in `units.csv`, or the views will disagree.
- `daily.csv`: one row per QC type and day, with running totals.
- `units.csv`: one row per unit; `key` must be unique.

When saving from Excel, choose **CSV UTF-8**. Copy the same files to `data/demo/` if you also use the Python scripts.

**Static chart and Excel workbook** in `reports/`:

```bash
python src/progress_by_group.py
```

**Publish your change** to your fork, and its Pages site updates:

```bash
git add -A
git commit -m "Update data"
git push
```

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

## Tech

Python (pandas, matplotlib, openpyxl) · d3 v7 · plain HTML/CSS, no build step.
