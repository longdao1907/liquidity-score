# Liquidity Score â€“ Requirements (Requirements.md)

## 1. Scope
### In scope (Step 1)
- Offline ingestion from provided files (CSV/XLSX)
- Standardization + Data Quality checks
- Liquidity Score computation (Layer 1)
- Report generation + Local dashboard

### Out of scope (Step 2 / later)
- Real-time API ingestion, scheduling, alerts
- Multi-country comparison
- Macro model forecasting

---

## 2. Input Data
You will be given files covering 2011 â†’ present:
1) FX USD/VND (daily)
2) VNIndex (daily)
3) VNIBOR ON / 1W (daily)
4) M2 (monthly)
5) Credit (monthly total outstanding)

Assumptions:
- Each series has a clear date column and numeric value column
- Monthly series are end-of-month or month label; normalize to month-end date

---

## 3. Functional Requirements
### FR1 â€” Data Ingestion
- Must load CSV and XLSX
- Must normalize to canonical schema:
  - `date` (YYYY-MM-DD)
  - `series_id`
  - `value` (float)
  - `freq` (D or M)
- Must output:
  - long format parquet: `data/processed/panel_long.parquet`
  - wide format parquet: `data/processed/panel_wide.parquet`

### FR2 â€” Data Quality (DQ)
- DQ checks per series:
  - date range coverage
  - missing ratio and missing blocks (consecutive missing)
  - duplicates on date
  - outliers using robust statistics (MAD)
- Must generate:
  - `outputs/dq/dq_report.md`
  - `outputs/dq/dq_summary.json`

### FR3 â€” Transformations
- Daily series:
  - returns: `pct_change` or `log_return`
  - allow configurable lookback for rolling stats
- Monthly series:
  - compute YoY growth (default)
  - optionally MoM annualized
- Mixed-frequency alignment:
  - default: forward-fill monthly metrics to daily dates
  - score computed daily

### FR4 â€” Score Engine
- Compute component standardized signals:
  - z-scores with rolling window (default 3 years for daily; 5 years for monthly) configurable
  - winsorization thresholds configurable
- Directionality:
  - define sign so higher score = more liquidity
- Aggregation:
  - weighted sum of components â†’ rescale to 0â€“100
  - weights configurable via config file
- Must output:
  - `outputs/score/liquidity_score_daily.parquet`
  - `outputs/score/liquidity_score_daily.csv`
  - include columns: `date`, `score`, each `component_z`, each `component_contribution`

### FR5 â€” Report
- Generate a single report with:
  - Data overview & coverage
  - Methodology (transform + z-score + weights + scaling)
  - Score time-series chart
  - Component charts (at least 5)
  - DQ summary
  - Limitations and next steps
- Output:
  - `outputs/report/report.md`
  - optional: HTML/PDF (nice-to-have)

### FR6 — Dashboard (Static HTML)

The system must generate static HTML dashboards using Plotly.

Three levels must be supported:

DAY 0:
- Basic validation charts
- Score timeline
- Component z-scores
- Contribution breakdown

DAY 1:
- Adds correlation heatmap
- Adds percentile bands
- Adds DQ summary
- Adds range slider

DAY 2:
- Adds scenario comparison (weight presets)
- Adds rolling window comparison
- Adds regime visualization overlays

Requirements:
- No web server.
- No Streamlit.
- No Dash.
- Must run:
  python -m src.dashboard.dashboard_generator
- Must output:
  outputs/report/dashboard_day0.html
  outputs/report/dashboard_day1.html
  outputs/report/dashboard_day2.html
---

## 4. Non-Functional Requirements
### NFR1 â€” Reproducibility
- Single command rebuilds from raw files
- Deterministic outputs for same inputs

### NFR2 â€” Maintainability
- Clear folder structure
- Config-driven parameters
- Unit tests for core transforms and score calculation

### NFR3 â€” Performance
- Should run end-to-end on a laptop in reasonable time for ~15 years daily data

### NFR4 â€” Explainability
- Every score point decomposable into contributions
- Report must explain meaning in plain language

---

## 5. Acceptance Criteria (Step 1)
- Liquidity Score generated daily from 2011 to last available date
- Report produced and includes methodology + charts + DQ section
- Dashboard runs locally and can visualize score + components
- Outputs stored in `outputs/` with consistent naming
