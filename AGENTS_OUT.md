# Liquidity Score â€“ Agent Playbook (AGENTS.md)

## 0. Project Goal (Layer 1)
Build a reproducible pipeline + report + dashboard that computes a **Vietnam Liquidity Score** from 2011-present using:
- FX USD/VND (daily)
- VNIndex (daily)
- VNIBOR ON & 1W (daily)
- M2 (monthly)
- Credit (monthly)

Outputs:
- A time-series Liquidity Score (daily index with monthly components forward-filled or mixed-frequency model)
- Sub-scores per component
- Diagnostics (missingness, outliers, revisions)
- Report (Markdown/HTML/PDF) + Dashboard (local web app)

Non-goal (Step 2 later):
- Real-time ingestion APIs, schedulers, alerts.

---

## 1. Agents & Responsibilities

### 1) Data Engineer Agent
**Mission:** Ingest files, standardize schemas, enforce quality, produce canonical datasets.
**Key tasks:**
- Define canonical schema:
  - `date` (YYYY-MM-DD)
  - `value` numeric
  - `series_id` (FX_USD_VND, VNINDEX, VNIBOR_ON, VNIBOR_1W, M2, CREDIT)
  - `freq` (D/M)
  - `source_file`, `asof_loaded_at`
- Parse CSV/XLSX
- Normalize:
  - Date parsing (timezones irrelevant; keep date only)
  - Numeric coercion, thousand separators, decimals
  - Duplicate resolution (same date -> choose last or average; log rule)
- Produce:
  - `data/processed/series_<id>.parquet`
  - `data/processed/panel.parquet` (wide & long formats)
- Data Quality checks:
  - Missing ranges
  - Outliers (robust z-score / MAD)
  - Structural breaks warnings (optional)

Deliverables:
- `src/data_ingest/` modules
- `data_quality_report.md` (auto-generated)

---

### 2) Quant / Scoring Agent
**Mission:** Define Liquidity Score methodology and implement scoring engine.
**Key tasks:**
- Decide transformations per series:
  - FX USD/VND: daily log return or % change; interpret as stress proxy
  - VNIndex: daily return (risk-on/off proxy)
  - VNIBOR: level & change (funding stress proxy)
  - M2: YoY growth or MoM annualized
  - Credit: YoY growth
- Mixed-frequency handling:
  - Option A (simple): compute monthly metrics then forward-fill to daily
  - Option B (recommended later): MIDAS / state-space; out of scope for v1
- Standardization:
  - rolling z-score (e.g., 3Y window) or expanding z-score with robust stats
  - winsorize tails (e.g., 1%/99%) to stabilize
- Directionality:
  - Higher liquidity should increase score
  - Convert â€œstressâ€ measures to negative contribution
- Weighting:
  - v1: equal weights or heuristic weights; document rationale
  - Provide sensitivity analysis (weight grid)
- Output:
  - `liquidity_score` (0â€“100 index) and `z_components`

Deliverables:
- `src/scoring/score_engine.py`
- `docs/methodology.md`
- Unit tests for transformations

---

### 3) Analytics / Report Agent
**Mission:** Produce narrative report and exploratory charts.
**Key tasks:**
- EDA:
  - coverage by series (2011 â†’ now)
  - correlation heatmap (components & score)
  - regime visualization (2011-2012, 2020, 2022, etc.) *purely data-driven*
- Generate report:
  - Summary stats
  - Methodology
  - Charts
  - Known limitations and next improvements
- Output formats:
  - `report.md` (primary)
  - optional `report.html` via markdown-to-html
  - optional `report.pdf`

Deliverables:
- `src/report/generate_report.py`
- `outputs/report/report.md`

---

### 4) Dashboard Agent
**Mission:** Generate static HTML dashboards for validation and analysis.
No server. No Streamlit. No Dash. No web framework.

Dashboard maturity levels:

DAY 0 — Smoke Dashboard (Validation Only)
- Purpose: verify ingestion + scoring correctness.
- Output: `outputs/report/dashboard_day0.html`
- Contents:
  - Score time series
  - Component z-score chart
  - Contribution stacked chart
  - Data coverage summary text

DAY 1 — Validation Dashboard
- Purpose: interpretability & regime analysis.
- Output: `outputs/report/dashboard_day1.html`
- Adds:
  - Correlation heatmap
  - Percentile bands
  - DQ summary panel
  - Built-in Plotly range slider

DAY 2 — Analytical Dashboard
- Purpose: research-grade exploration.
- Output: `outputs/report/dashboard_day2.html`
- Adds:
  - Preset weight scenarios (precomputed)
  - Rolling window comparison charts
  - Regime shading overlays
  - Multi-tab HTML layout

Technical constraints:
- Use Plotly only.
- Use `fig.write_html(..., include_plotlyjs=True)` to avoid CDN/firewall issues.
- No server.
- No open ports.
- Single command generation:
  `python -m src.dashboard.dashboard_generator`

---

### 5) QA / Reproducibility Agent
**Mission:** Ensure deterministic runs and correctness.
**Key tasks:**
- Add CI-ready test suite (pytest)
- Pin dependencies in `requirements.txt` or `pyproject.toml`
- Add `makefile` or simple scripts:
  - `make ingest`
  - `make score`
  - `make report`
  - `make app`
- Validate invariants:
  - Score range 0â€“100
  - No NaN in output within covered dates (except warm-up)
  - Component z-scores bounded after winsorization

Deliverables:
- `tests/`
- `docs/runbook.md`

---

## 2. Working Agreements (Codex-friendly)
- Always write small, composable functions (pure transforms)
- No hardcoded local absolute paths
- All outputs go to `outputs/` or `data/processed/`
- Every pipeline step emits logs + a small JSON manifest:
  - input hashes, row counts, date range, missing ratio

---

## 3. Definition of Done (Step 1)
- Single command (or script) rebuilds everything from raw input files:
  1) ingest â†’ 2) score â†’ 3) report â†’ 4) dashboard runnable
- A `Liquidity Score` daily time series exists from 2011 to latest date in dataset
- Report includes at least:
  - methodology
  - 5+ core charts
  - data quality section
  - limitations & next steps
