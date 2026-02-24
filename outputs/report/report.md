# Liquidity Score Report

## Data Coverage

| Series | Rows | Date Min | Date Max |
| --- | --- | --- | --- |
| CREDIT | 180 | 2011-01-31 | 2025-12-31 |
| FX_USD_VND | 3938 | 2011-01-20 | 2026-02-19 |
| M2 | 165 | 2011-12-31 | 2025-08-31 |
| VNIBOR_1W | 3590 | 2011-01-04 | 2025-07-24 |
| VNIBOR_ON | 3591 | 2011-01-04 | 2025-07-24 |
| VNINDEX | 3760 | 2011-01-20 | 2026-02-13 |

## Data Quality Summary

| Series | Missing Ratio | Value Outliers | Return Outliers |
| --- | --- | --- | --- |
| CREDIT | 0.0000 | 0 | 0 |
| FX_USD_VND | 0.0000 | 0 | 195 |
| M2 | 0.0000 | 0 | 0 |
| VNIBOR_1W | 0.0000 | 14 | 174 |
| VNIBOR_ON | 0.0000 | 9 | 148 |
| VNINDEX | 0.0000 | 0 | 32 |

## Methodology

Return type: pct_change
Daily z-window: 1095 days
Monthly z-window: 60 months
Winsorize: 0.01 to 0.99
Weights: {'FX_USD_VND': 0.2, 'VNINDEX': 0.2, 'VNIBOR_ON': 0.15, 'VNIBOR_1W': 0.15, 'M2': 0.15, 'CREDIT': 0.15}
Signs: {'FX_USD_VND': -1, 'VNINDEX': 1, 'VNIBOR_ON': -1, 'VNIBOR_1W': -1, 'M2': 1, 'CREDIT': 1}
Scale: base=50, factor=10

## Charts

- Score time series: figures/score_timeseries.png
- Component z-scores: figures/component_zscores.png
- Contributions: figures/component_contributions.png
- Correlation matrix: figures/component_correlation.png
- Missingness summary: figures/missing_ratio.png