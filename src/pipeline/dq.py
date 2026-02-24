from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import get_repo_root, load_config, resolve_path
from src.dq.dq_checks import compute_missing_blocks, detect_outliers
from src.utils import ensure_dir, setup_logging, sha256_file, utc_now_iso, write_json

logger = logging.getLogger(__name__)


def run(config_path: Optional[str] = None) -> None:
    cfg = load_config(config_path)
    root = get_repo_root()
    processed_dir = resolve_path(root, cfg["paths"]["processed_dir"])
    outputs_dir = resolve_path(root, cfg["paths"]["outputs_dir"])
    logs_dir = resolve_path(root, cfg["paths"]["logs_dir"])

    ensure_dir(outputs_dir)
    setup_logging(logs_dir / "dq.log")

    panel_long_path = processed_dir / "panel_long.parquet"
    if not panel_long_path.exists():
        raise FileNotFoundError(f"Missing processed file: {panel_long_path}")

    df = pd.read_parquet(panel_long_path)

    max_blocks = int(cfg["dq"]["max_missing_blocks"])
    max_outliers = int(cfg["dq"]["max_outliers"])
    threshold = float(cfg["dq"]["mad_z_thresh"])

    summary = {"run_at": utc_now_iso(), "series": {}}

    for series_id, sdf in df.groupby("series_id"):
        sdf = sdf.sort_values("date")
        freq = sdf["freq"].iloc[0]
        missing_ratio = float(sdf["value"].isna().mean()) if len(sdf) else None
        blocks = compute_missing_blocks(sdf, freq=freq, max_blocks=max_blocks)
        value_outliers = detect_outliers(sdf.set_index("date")["value"], threshold, max_outliers)

        return_outliers = None
        if freq == "D":
            returns = sdf.set_index("date")["value"].pct_change()
            return_outliers = detect_outliers(returns, threshold, max_outliers)

        summary["series"][series_id] = {
            "freq": freq,
            "rows": int(len(sdf)),
            "date_min": sdf["date"].min().date().isoformat() if len(sdf) else None,
            "date_max": sdf["date"].max().date().isoformat() if len(sdf) else None,
            "missing_ratio": missing_ratio,
            "missing_blocks": blocks,
            "outliers": {
                "value": {"count": value_outliers.count, "top": value_outliers.top},
                "return": None
                if return_outliers is None
                else {"count": return_outliers.count, "top": return_outliers.top},
            },
        }

    write_json(outputs_dir / "dq" / "dq_summary.json", summary)

    lines = [
        "# Data Quality Report",
        "",
        "## Summary",
        "",
        "| Series | Freq | Rows | Missing Ratio | Value Outliers | Return Outliers |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for series_id, s in summary["series"].items():
        missing_str = "NA" if s["missing_ratio"] is None else f"{s['missing_ratio']:.4f}"
        lines.append(
            f"| {series_id} | {s['freq']} | {s['rows']} | {missing_str} | "
            f"{s['outliers']['value']['count']} | "
            f"{0 if s['outliers']['return'] is None else s['outliers']['return']['count']} |"
        )

    lines.extend(["", "## Missing Blocks", ""])
    for series_id, s in summary["series"].items():
        lines.append(f"### {series_id}")
        if not s["missing_blocks"]:
            lines.append("No missing blocks detected.")
            lines.append("")
            continue
        lines.append("| Start | End | Length | Freq |")
        lines.append("| --- | --- | --- | --- |")
        for block in s["missing_blocks"]:
            lines.append(
                f"| {block['start']} | {block['end']} | {block['length']} | {block['freq']} |"
            )
        lines.append("")

    report_path = outputs_dir / "dq" / "dq_report.md"
    ensure_dir(report_path.parent)
    report_path.write_text("\n".join(lines), encoding="utf-8")

    manifest = {
        "run_at": summary["run_at"],
        "input": {"panel_long": str(panel_long_path), "sha256": sha256_file(panel_long_path)},
        "series_count": len(summary["series"]),
        "rows": int(len(df)),
        "date_min": df["date"].min().date().isoformat() if len(df) else None,
        "date_max": df["date"].max().date().isoformat() if len(df) else None,
        "missing_ratio": float(df["value"].isna().mean()) if len(df) else None,
    }
    write_json(outputs_dir / "manifests" / "dq_manifest.json", manifest)

    logger.info("DQ complete")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run data quality checks.")
    parser.add_argument("--config", dest="config", default=None)
    args = parser.parse_args()
    run(args.config)


if __name__ == "__main__":
    main()
