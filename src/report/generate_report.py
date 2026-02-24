from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import get_repo_root, load_config, resolve_path
from src.utils import ensure_dir

_mpl_root = (get_repo_root() / "outputs" / "logs" / "mplconfig").resolve()
_mpl_dir = _mpl_root / f"pid_{os.getpid()}"
os.makedirs(_mpl_dir, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(_mpl_dir))

import matplotlib.pyplot as plt

def _save_plot(fig, path: Path) -> None:
    ensure_dir(path.parent)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def generate_report(config_path: Optional[str] = None) -> Path:
    cfg = load_config(config_path)
    root = get_repo_root()
    processed_dir = resolve_path(root, cfg["paths"]["processed_dir"])
    outputs_dir = resolve_path(root, cfg["paths"]["outputs_dir"])

    panel_long = pd.read_parquet(processed_dir / "panel_long.parquet")
    score_df = pd.read_parquet(outputs_dir / "score" / "liquidity_score_daily.parquet")

    dq_summary_path = outputs_dir / "dq" / "dq_summary.json"
    dq_summary = {}
    if dq_summary_path.exists():
        dq_summary = json.loads(dq_summary_path.read_text(encoding="utf-8"))

    figures_dir = outputs_dir / "report" / "figures"
    ensure_dir(figures_dir)

    # Score time series
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(pd.to_datetime(score_df["date"]), score_df["score"], color="#1f77b4")
    ax.set_title("Liquidity Score")
    ax.set_xlabel("Date")
    ax.set_ylabel("Score")
    _save_plot(fig, figures_dir / "score_timeseries.png")

    # Components z-scores
    z_cols = [c for c in score_df.columns if c.endswith("_z")]
    if z_cols:
        fig, ax = plt.subplots(figsize=(10, 4))
        for col in z_cols:
            ax.plot(pd.to_datetime(score_df["date"]), score_df[col], label=col.replace("_z", ""))
        ax.set_title("Component Z-Scores")
        ax.set_xlabel("Date")
        ax.set_ylabel("Z")
        ax.legend(loc="upper left", ncol=2, fontsize=8)
        _save_plot(fig, figures_dir / "component_zscores.png")

    # Contributions
    contrib_cols = [c for c in score_df.columns if c.endswith("_contribution")]
    if contrib_cols:
        fig, ax = plt.subplots(figsize=(10, 4))
        for col in contrib_cols:
            ax.plot(
                pd.to_datetime(score_df["date"]),
                score_df[col],
                label=col.replace("_contribution", ""),
            )
        ax.set_title("Component Contributions")
        ax.set_xlabel("Date")
        ax.set_ylabel("Contribution")
        ax.legend(loc="upper left", ncol=2, fontsize=8)
        _save_plot(fig, figures_dir / "component_contributions.png")

    # Correlation matrix
    if z_cols:
        corr = score_df[z_cols].corr()
        fig, ax = plt.subplots(figsize=(6, 5))
        im = ax.imshow(corr.values, cmap="coolwarm", vmin=-1, vmax=1)
        ax.set_xticks(range(len(z_cols)))
        ax.set_yticks(range(len(z_cols)))
        ax.set_xticklabels([c.replace("_z", "") for c in z_cols], rotation=45, ha="right")
        ax.set_yticklabels([c.replace("_z", "") for c in z_cols])
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        ax.set_title("Component Correlation")
        _save_plot(fig, figures_dir / "component_correlation.png")

    # Missingness summary
    if dq_summary.get("series"):
        series = dq_summary["series"]
        names = list(series.keys())
        ratios = [
            0 if series[name]["missing_ratio"] is None else series[name]["missing_ratio"]
            for name in names
        ]
        fig, ax = plt.subplots(figsize=(8, 3))
        ax.bar(names, ratios, color="#ff7f0e")
        ax.set_title("Missing Ratio by Series")
        ax.set_xlabel("Series")
        ax.set_ylabel("Missing Ratio")
        ax.set_ylim(0, max(ratios) * 1.1 if ratios else 1)
        _save_plot(fig, figures_dir / "missing_ratio.png")

    # Coverage table
    coverage = (
        panel_long.groupby("series_id")
        .agg(rows=("value", "count"), date_min=("date", "min"), date_max=("date", "max"))
        .reset_index()
    )

    lines = [
        "# Liquidity Score Report",
        "",
        "## Data Coverage",
        "",
        "| Series | Rows | Date Min | Date Max |",
        "| --- | --- | --- | --- |",
    ]
    for _, row in coverage.iterrows():
        lines.append(
            f"| {row['series_id']} | {int(row['rows'])} | "
            f"{row['date_min'].date().isoformat()} | {row['date_max'].date().isoformat()} |"
        )

    lines.extend(["", "## Data Quality Summary", ""])
    if dq_summary.get("series"):
        lines.append("| Series | Missing Ratio | Value Outliers | Return Outliers |")
        lines.append("| --- | --- | --- | --- |")
        for series_id, s in dq_summary["series"].items():
            missing_str = "NA" if s["missing_ratio"] is None else f"{s['missing_ratio']:.4f}"
            lines.append(
                f"| {series_id} | {missing_str} | "
                f"{s['outliers']['value']['count']} | "
                f"{0 if s['outliers']['return'] is None else s['outliers']['return']['count']} |"
            )
    else:
        lines.append("DQ summary not available. Run pipeline.dq first.")

    score_cfg = cfg["score"]
    lines.extend(
        [
            "",
            "## Methodology",
            "",
            f"Return type: {score_cfg['return_type']}",
            f"Daily z-window: {score_cfg['daily_z_window_days']} days",
            f"Monthly z-window: {score_cfg['monthly_z_window_months']} months",
            f"Winsorize: {score_cfg['winsorize_lower']} to {score_cfg['winsorize_upper']}",
            f"Weights: {score_cfg['weights']}",
            f"Signs: {score_cfg['signs']}",
            f"Scale: base={score_cfg['scale']['base']}, factor={score_cfg['scale']['factor']}",
        ]
    )

    lines.extend(
        [
            "",
            "## Charts",
            "",
            "- Score time series: figures/score_timeseries.png",
            "- Component z-scores: figures/component_zscores.png",
            "- Contributions: figures/component_contributions.png",
            "- Correlation matrix: figures/component_correlation.png",
            "- Missingness summary: figures/missing_ratio.png",
        ]
    )

    report_path = outputs_dir / "report" / "report.md"
    ensure_dir(report_path.parent)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path
