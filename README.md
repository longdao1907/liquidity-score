# Vietnam Liquidity Score

This repo builds a reproducible offline pipeline to compute a Vietnam Liquidity Score from 2011-present.

## Setup

1. Create a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Place raw input files in `data/raw`:
- `FX_USD_VND_2011_2026.csv`
- `VN_index_daily_2011_2026.csv`
- `VNIBOR_ON_Daily_2011_2026.xlsx`
- `VNIBOR_1W_Daily_2011_2026.xlsx`
- `M2_monthly_2011_2026.xlsx`
- `Credit_monthly_2011_2025.xlsx`

## Run

```bash
python -m src.pipeline.ingest
python -m src.pipeline.dq
python -m src.pipeline.score
python -m src.pipeline.report
python -m src.dashboard.dashboard_generator
python -m src.dashboard.validate_dashboard
```

Open the dashboard:

`outputs/report/dashboard.html`

Optional smoke test:

```bash
python -m src.pipeline.smoke_ingest
```

## Outputs

- Ingestion:
  - `data/processed/panel_long.parquet`
  - `data/processed/panel_wide.parquet`
  - `outputs/manifests/ingest_manifest.json`
- Data Quality:
  - `outputs/dq/dq_summary.json`
  - `outputs/dq/dq_report.md`
  - `outputs/manifests/dq_manifest.json`
- Score:
  - `outputs/score/liquidity_score_daily.parquet`
  - `outputs/score/liquidity_score_daily.csv`
  - `outputs/manifests/score_manifest.json`
- Report:
  - `outputs/report/report.md`
  - `outputs/report/figures/*.png`
  - `outputs/report/dashboard.html`
  - `outputs/report/dashboard_validation.md`
  - `outputs/manifests/report_manifest.json`
  - `outputs/manifests/dashboard_manifest.json`
  - `outputs/manifests/dashboard_validation.json`
- Logs:
  - `outputs/logs/*.log`

## Troubleshooting

- CSV encoding errors: ensure files are UTF-8 with BOM (UTF-8-SIG).
- Excel parse errors: confirm sheet name is `Sheet1` and header rows match the data contract.
- Missing output files: run `python -m src.pipeline.ingest` first.

## Notes

- No API integration is included in this phase.
- Configuration lives in `configs/default.yaml`.
