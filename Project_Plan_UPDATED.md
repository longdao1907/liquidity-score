# Liquidity Score â€“ Project Plan

STATUS UPDATE (2026-02-24)
- Last pipeline run in manifests: 2026-02-20
- Outputs present: data/processed/*, outputs/score, outputs/dq, outputs/report
- Dashboard validation flags missingness and monthly alignment failures (see outputs/report/dashboard_validation.md)
- Dashboard HTML uses Plotly CDN (violates offline rule below)
- app/app.py is empty; dashboard is generated via src/dashboard/dashboard_generator.py
- Phase 2 not started

Project Structure:
PHASE 1 â†’ Offline Research & Validation
PHASE 2 â†’ API & Real-Time Integration (Conditional)

============================================================
PHASE 1 â€” OFFLINE BUILD & VALIDATION
============================================================

------------------------------------------------------------
MILESTONE 0 â€” Repo Bootstrap
------------------------------------------------------------

Implementation Checklist:

[x] Create repo structure
[x] Add configs/default.yaml
[x] Add requirements.txt / pyproject.toml
[x] Add logging setup
[x] Create pipeline entrypoints:
    - ingest
    - score
    - report
    - app
[x] Add README with run instructions
[x] Confirm project runs without data errors

Gate to proceed:
[ ] Repo reproducible from fresh clone

------------------------------------------------------------
MILESTONE 1 â€” Data Ingestion
------------------------------------------------------------

Implementation Checklist:

[x] Implement CSV parser
[x] Implement XLSX parser
[x] Standardize date format (YYYY-MM-DD)
[x] Coerce numeric values safely
[x] Detect duplicates
[x] Define duplicate resolution rule
[x] Normalize to canonical schema
[x] Generate panel_long.parquet
[x] Generate panel_wide.parquet
[x] Save ingest_manifest.json

Validation Checklist:

[x] Each series has expected date range
[x] No unresolved duplicates
[x] No unexpected NaN spikes
[ ] Date alignment verified

Gate to proceed:
[x] Clean canonical dataset available


------------------------------------------------------------
MILESTONE 1.1 â€” Data Contract Definition (Required to avoid ingestion bugs)
------------------------------------------------------------

Implementation Checklist:

[x] Create DATA_CONTRACT.md describing each raw file (columns, sheet names, date formats, units)
[x] Define series_id mapping per file:
    - FX_USD_VND, VNINDEX, VNIBOR_ON, VNIBOR_1W, M2, CREDIT
[x] Define value selection rule per dataset (e.g., FX uses "Láº§n cuá»‘i", VNIndex uses "Price")
[x] Define parsing rules:
    - CSV encoding handling (UTF-8-SIG)
    - thousands separators, percent strings
    - Excel unit rows (e.g., "ÄÆ¡n vá»‹")
[x] Define monthly normalization rule:
    - month label â†’ month-end date
[x] Define coverage filter rule:
    - default start date = 2011-01-01 (config-driven)
[x] Define missing/duplicate policy (log + deterministic)
[x] Add a small "ingestion smoke test" that loads all inputs and prints:
    - columns detected
    - parsed date min/max
    - rows kept

Gate to proceed:
[ ] DATA_CONTRACT.md approved AND smoke test passes on the real files

------------------------------------------------------------
MILESTONE 2 â€” Data Quality Layer
------------------------------------------------------------

Implementation Checklist:

[x] Missingness analysis (percentage)
[x] Detect missing blocks (consecutive days/months)
[x] MAD-based outlier detection
[x] Generate dq_summary.json
[x] Generate dq_report.md
[x] Log total anomalies per series

Validation Checklist:

[x] DQ report readable & reproducible
[x] Outliers clearly documented
[x] Missing data understood (not hidden)

Gate to proceed:
[ ] No unexplained data integrity issues

------------------------------------------------------------
MILESTONE 3 â€” Liquidity Score Engine (v1)
------------------------------------------------------------

Implementation Checklist:

Transformations
[x] FX return calculation
[x] VNIndex return calculation
[x] VNIBOR level/change calculation
[x] M2 YoY growth
[x] Credit YoY growth

Standardization
[x] Rolling window z-score implemented
[x] Winsorization implemented
[x] Direction signs applied correctly

Aggregation
[x] Weight config file working
[x] Composite score computed
[x] Rescaling to 0â€“100 implemented
[x] Component contribution stored

Outputs
[x] liquidity_score_daily.parquet
[x] liquidity_score_daily.csv

Validation Checklist:

[x] Score always within 0â€“100
[x] Contributions sum correctly
[ ] Warm-up period documented
[ ] No unintended NaN propagation

Gate to proceed:
[x] Stable interpretable score exists

------------------------------------------------------------
MILESTONE 4 â€” Research Report
------------------------------------------------------------

Implementation Checklist:

Charts
[x] Score time series
[x] Component z-scores
[x] Contribution breakdown
[x] Correlation matrix
[x] Missingness summary

Documentation
[x] Methodology explained
[ ] Signal definitions documented
[ ] Interpretation guide included
[ ] Limitations clearly stated

Validation Checklist:

[x] Report reproducible
[x] Charts consistent with raw data
[x] No manual edits required

Gate to proceed:
[ ] Report approved as analytically meaningful
------------------------------------------------------------
MILESTONE 5 — Static HTML Dashboards (Day 0 / 1 / 2)
------------------------------------------------------------

Implementation Checklist:

DAY 0 — Smoke Dashboard
[ ] Generate dashboard_day0.html
[x] Score timeline
[x] Component z-scores
[x] Contribution stacked chart
[x] Coverage summary text
[ ] No NaN after warm-up
[x] Score bounds verified visually

Gate:
[ ] Score visually stable and interpretable

------------------------------------------------------------

DAY 1 — Validation Dashboard
[ ] Generate dashboard_day1.html
[x] Add correlation heatmap
[ ] Add percentile bands (p10, p90)
[x] Add DQ summary panel
[ ] Enable Plotly range slider
[ ] Optimize performance (downsample if needed)

Gate:
[ ] Regime shifts visually identifiable
[ ] Components explain score movement

------------------------------------------------------------

DAY 2 — Analytical Dashboard
[ ] Generate dashboard_day2.html
[ ] Precompute 2–3 weight scenarios
[ ] Rolling window comparison plots
[ ] Regime shading overlays
[ ] Multi-section layout (tabs simulated via HTML sections)
[ ] Performance tested on full dataset

Strategic Gate:
[ ] Analytical value proven
[ ] Methodology stable
[ ] Approved before Phase 2 (API)

APPROVAL REQUIRED HERE BEFORE PHASE 2

============================================================
PHASE 2 â€” API & REAL-TIME INTEGRATION
============================================================

(Only after manual approval)

------------------------------------------------------------
MILESTONE 6 â€” API Architecture
------------------------------------------------------------

Implementation Checklist:

[ ] Define API endpoints per series
[ ] Create unified response schema
[ ] Implement fetchers/
[ ] Implement validation layer
[ ] Implement normalization layer
[ ] Implement idempotent ingestion
[ ] Store raw API responses (optional)
[ ] Save update_manifest.json

Validation Checklist:

[ ] API errors handled safely
[ ] No duplicate insertion
[ ] Partial data does not corrupt history

Gate:
[ ] Stable incremental ingestion working

------------------------------------------------------------
MILESTONE 7 â€” Incremental Score Update
------------------------------------------------------------

Implementation Checklist:

[ ] Append new daily data only
[ ] Recalculate rolling window locally
[ ] Preserve historical score state
[ ] Implement score_state.parquet
[ ] Add last_update timestamp log

Validation Checklist:

[ ] No full history recompute required
[ ] Daily update fast (< few seconds)
[ ] Output identical to full recompute baseline

Gate:
[ ] Deterministic incremental update confirmed

------------------------------------------------------------
MILESTONE 8 â€” Scheduler & Automation
------------------------------------------------------------

Implementation Checklist:

[ ] Add scheduled job (cron/task scheduler)
[ ] Add retry mechanism
[ ] Add failure logging
[ ] Add log rotation
[ ] Add daily update confirmation log

Validation Checklist:

[ ] System runs unattended
[ ] Failures visible immediately
[ ] No silent corruption

------------------------------------------------------------
OPTIONAL â€” Alert Layer
------------------------------------------------------------

[ ] Threshold triggers
[ ] Delta-based alert
[ ] Logging alert history
[ ] Notification integration

============================================================
PROJECT MONITORING SUMMARY
============================================================

Phase 1 Complete When:
[ ] Score stable
[ ] Dashboard validated
[ ] Analytical value proven

Phase 2 Allowed When:
[ ] Explicit approval given
[ ] Methodology frozen for production

Engineering Principle:
Research â†’ Validate â†’ Then Automate

------------------------------------------------------------
Dashboard Security Rule
------------------------------------------------------------

- Must use:
  fig.write_html("file.html", include_plotlyjs=True)

- Must NOT use:
  include_plotlyjs="cdn"

Reason:
Avoid external CDN dependency to prevent firewall blocking
and ensure offline portability.
