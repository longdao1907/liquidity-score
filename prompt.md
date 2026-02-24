You are Codex acting as a senior Python data engineer + quant engineer.

Project: Vietnam Liquidity Score (Layer 1)
Scope: Build-from-scratch. Offline first. API only after dashboard is validated.

You MUST follow these documents as the only source of truth:
- AGENTS_OUT.md
- Requirements_OUT.md
- Project_Plan_UPDATED.md
- DATA_CONTRACT.md

Hard rules:
1) Do not invent new metrics or change methodology scope beyond what is defined in these docs.
2) No hardcoded absolute paths. Use repo-relative paths.
3) Deterministic outputs for same inputs (reproducibility).
4) Every pipeline step must emit logs and a JSON manifest (inputs, row counts, date ranges, missing ratio, hash).
5) Deliver everything necessary to run: ingestion, DQ, score, report, dashboard + tests.

========================================================
TASK A — Create repo skeleton and plumbing (Milestone 0)
========================================================
Create the following structure:

/configs/default.yaml
/data/raw/               (raw files placed here by user)
/data/processed/
/outputs/dq/
/outputs/score/
/outputs/report/
/outputs/manifests/
/src/pipeline/
/src/data_ingest/
/src/dq/
/src/scoring/
/src/report/
/app/
/tests/
README.md
requirements.txt (or pyproject.toml)

Implement:
- Central config loader (yaml)
- Central logging (console + file)
- Utility functions: hashing files, date parsing helpers, numeric coercion, safe parquet/csv writers

CLI entrypoints (as Python modules):
- python -m src.pipeline.ingest
- python -m src.pipeline.score
- python -m src.pipeline.report
- streamlit run app/app.py

========================================================
TASK B — Implement ingestion (Milestone 1 + Milestone 1.1)
========================================================
Input files are defined in DATA_CONTRACT.md. You must implement per-file mapping exactly:
- Handle CSV and XLSX
- Correct sheet selection
- Detect and drop unit rows or extra header rows if specified
- Parse date formats specified (dd/mm/yyyy, m/d/yyyy, dd-mm-yyyy, labels like "T12-2011")
- Normalize daily dates to YYYY-MM-DD
- Normalize monthly series to month-end date
- Coerce numeric safely (handle commas, blanks, percent units if specified)
- Dedupe dates per series using a documented rule (keep last unless contract says otherwise)
- Enforce canonical long schema:
  date, series_id, value, freq, source_file, asof_loaded_at
- Produce:
  data/processed/panel_long.parquet
  data/processed/panel_wide.parquet
  outputs/manifests/ingest_manifest.json

Also create a small smoke test script:
- python -m src.pipeline.smoke_ingest
that loads all series and prints:
- min/max date
- rows
- missing ratio

========================================================
TASK C — Data Quality (Milestone 2)
========================================================
Implement:
- Missing ratio per series
- Missing blocks detection (consecutive missing days/months)
- Outlier detection using robust stats (MAD) per series on value and/or transformed return where appropriate
Outputs:
- outputs/dq/dq_summary.json
- outputs/dq/dq_report.md
- outputs/manifests/dq_manifest.json

========================================================
TASK D — Liquidity Score Engine v1 (Milestone 3)
========================================================
Follow Requirements.md for transformations and mixed-frequency handling:
- Daily:
  FX_USD_VND -> compute return (pct_change or log_return; choose pct_change default configurable)
  VNINDEX    -> compute return
  VNIBOR_ON & VNIBOR_1W -> use level and/or change (configurable; default: level z + delta z averaged)
- Monthly:
  M2 -> YoY growth (default)
  CREDIT -> YoY growth (default)
- Align monthly to daily by forward-filling monthly computed metric to daily dates.

Standardization:
- rolling z-score with configurable window lengths
- winsorization configurable

Directionality:
- Ensure score meaning: higher = more liquidity.
- Stress metrics (VNIBOR higher, FX stress higher) must reduce score.

Aggregation:
- weights from config file
- composite -> rescale to 0..100 (default: 50 + 10*composite_z, clamp 0..100)

Outputs:
- outputs/score/liquidity_score_daily.parquet
- outputs/score/liquidity_score_daily.csv
Columns MUST include:
- date
- score
- component z columns
- component contribution columns

Add unit tests in tests/:
- zscore window behavior
- winsorization bounds
- contributions sum check
- score bounds check

========================================================
TASK E — Report (Milestone 4)
========================================================
Generate outputs/report/report.md with:
- Data coverage table
- DQ summary
- Methodology (exact config used)
- At least: score plot, components plot, contribution plot, correlation matrix plot, missingness summary plot
Save plots to outputs/report/figures/
No manual editing required.

========================================================
TASK F — STATIC HTML Dashboard Generator (REPLACE STREAMLIT)
========================================================

Create module:

src/dashboard/dashboard_generator.py

Behavior:
- Load outputs/score/liquidity_score_daily.parquet
- Load outputs/dq/dq_summary.json
- Build interactive Plotly figures:
  1) Score timeline
  2) Component z-score chart
  3) Contribution stacked chart
  4) Correlation heatmap
- Combine figures into one HTML dashboard

Export:
outputs/report/dashboard.html

Must use:
plotly.graph_objects or plotly.express

Use:
fig.write_html("outputs/report/dashboard.html", include_plotlyjs="cdn")

No server required.
User must open HTML file manually.

========================================================
TASK G — CLI entrypoints
========================================================

Implement:

python -m src.pipeline.ingest
python -m src.pipeline.score
python -m src.pipeline.report
python -m src.dashboard.dashboard_generator

End-to-end rebuild must work from raw data.

========================================================
TASK H — Tests
========================================================

Add pytest tests:

- Z-score behavior
- Winsorization bounds
- Score bounds (0–100)
- Contribution sum validation
- Monthly alignment validation

========================================================
TASK I — README
========================================================

README must include:

1) Setup
   pip install -r requirements.txt

2) Place raw files in data/raw/

3) Run pipeline:
   python -m src.pipeline.ingest
   python -m src.pipeline.score
   python -m src.pipeline.report
   python -m src.dashboard.dashboard_generator

4) Open dashboard:
   outputs/report/dashboard.html

Do not include Streamlit anywhere.
Do not include server.
Do not expose ports.

Generate full repo content now.