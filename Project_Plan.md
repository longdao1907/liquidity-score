# Liquidity Score â€“ Project Plan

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

[ ] Create repo structure
[ ] Add configs/default.yaml
[ ] Add requirements.txt / pyproject.toml
[ ] Add logging setup
[ ] Create pipeline entrypoints:
    - ingest
    - score
    - report
    - app
[ ] Add README with run instructions
[ ] Confirm project runs without data errors

Gate to proceed:
[ ] Repo reproducible from fresh clone

------------------------------------------------------------
MILESTONE 1 â€” Data Ingestion
------------------------------------------------------------

Implementation Checklist:

[ ] Implement CSV parser
[ ] Implement XLSX parser
[ ] Standardize date format (YYYY-MM-DD)
[ ] Coerce numeric values safely
[ ] Detect duplicates
[ ] Define duplicate resolution rule
[ ] Normalize to canonical schema
[ ] Generate panel_long.parquet
[ ] Generate panel_wide.parquet
[ ] Save ingest_manifest.json

Validation Checklist:

[ ] Each series has expected date range
[ ] No unresolved duplicates
[ ] No unexpected NaN spikes
[ ] Date alignment verified

Gate to proceed:
[ ] Clean canonical dataset available


------------------------------------------------------------
MILESTONE 1.1 â€” Data Contract Definition (Required to avoid ingestion bugs)
------------------------------------------------------------

Implementation Checklist:

[ ] Create DATA_CONTRACT.md describing each raw file (columns, sheet names, date formats, units)
[ ] Define series_id mapping per file:
    - FX_USD_VND, VNINDEX, VNIBOR_ON, VNIBOR_1W, M2, CREDIT
[ ] Define value selection rule per dataset (e.g., FX uses "Láº§n cuá»‘i", VNIndex uses "Price")
[ ] Define parsing rules:
    - CSV encoding handling (UTF-8-SIG)
    - thousands separators, percent strings
    - Excel unit rows (e.g., "ÄÆ¡n vá»‹")
[ ] Define monthly normalization rule:
    - month label â†’ month-end date
[ ] Define coverage filter rule:
    - default start date = 2011-01-01 (config-driven)
[ ] Define missing/duplicate policy (log + deterministic)
[ ] Add a small "ingestion smoke test" that loads all inputs and prints:
    - columns detected
    - parsed date min/max
    - rows kept

Gate to proceed:
[ ] DATA_CONTRACT.md approved AND smoke test passes on the real files

------------------------------------------------------------
MILESTONE 2 â€” Data Quality Layer
------------------------------------------------------------

Implementation Checklist:

[ ] Missingness analysis (percentage)
[ ] Detect missing blocks (consecutive days/months)
[ ] MAD-based outlier detection
[ ] Generate dq_summary.json
[ ] Generate dq_report.md
[ ] Log total anomalies per series

Validation Checklist:

[ ] DQ report readable & reproducible
[ ] Outliers clearly documented
[ ] Missing data understood (not hidden)

Gate to proceed:
[ ] No unexplained data integrity issues

------------------------------------------------------------
MILESTONE 3 â€” Liquidity Score Engine (v1)
------------------------------------------------------------

Implementation Checklist:

Transformations
[ ] FX return calculation
[ ] VNIndex return calculation
[ ] VNIBOR level/change calculation
[ ] M2 YoY growth
[ ] Credit YoY growth

Standardization
[ ] Rolling window z-score implemented
[ ] Winsorization implemented
[ ] Direction signs applied correctly

Aggregation
[ ] Weight config file working
[ ] Composite score computed
[ ] Rescaling to 0â€“100 implemented
[ ] Component contribution stored

Outputs
[ ] liquidity_score_daily.parquet
[ ] liquidity_score_daily.csv

Validation Checklist:

[ ] Score always within 0â€“100
[ ] Contributions sum correctly
[ ] Warm-up period documented
[ ] No unintended NaN propagation

Gate to proceed:
[ ] Stable interpretable score exists

------------------------------------------------------------
MILESTONE 4 â€” Research Report
------------------------------------------------------------

Implementation Checklist:

Charts
[ ] Score time series
[ ] Component z-scores
[ ] Contribution breakdown
[ ] Correlation matrix
[ ] Missingness summary

Documentation
[ ] Methodology explained
[ ] Signal definitions documented
[ ] Interpretation guide included
[ ] Limitations clearly stated

Validation Checklist:

[ ] Report reproducible
[ ] Charts consistent with raw data
[ ] No manual edits required

Gate to proceed:
[ ] Report approved as analytically meaningful

------------------------------------------------------------
MILESTONE 5 â€” Dashboard (CRITICAL VALIDATION)
------------------------------------------------------------

Implementation Checklist:

Core Views
[ ] Score timeline
[ ] Component toggle
[ ] Weight preset selector
[ ] Rolling window selector
[ ] DQ diagnostics view
[ ] Export CSV option

Technical
[ ] Parquet load optimized
[ ] No hardcoded paths
[ ] Runs with single command

Validation Checklist (Strategic Gate):

[ ] Score clearly shows regime shifts
[ ] Component breakdown explains movements
[ ] Usable for real decision insight
[ ] Historical stress periods identifiable
[ ] Method stable (no immediate redesign needed)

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
