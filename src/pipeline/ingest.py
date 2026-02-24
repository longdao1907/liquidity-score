from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import get_repo_root, load_config, resolve_path
from src.data_ingest.ingest import (
    read_credit,
    read_fx_usd_vnd,
    read_m2,
    read_vnibor,
    read_vnindex,
)
from src.utils import ensure_dir, safe_write_parquet, sha256_file, setup_logging, utc_now_iso, write_json

logger = logging.getLogger(__name__)


def run(config_path: Optional[str] = None) -> None:
    cfg = load_config(config_path)
    root = get_repo_root()
    raw_dir = resolve_path(root, cfg["paths"]["raw_dir"])
    processed_dir = resolve_path(root, cfg["paths"]["processed_dir"])
    outputs_dir = resolve_path(root, cfg["paths"]["outputs_dir"])
    logs_dir = resolve_path(root, cfg["paths"]["logs_dir"])

    ensure_dir(processed_dir)
    ensure_dir(outputs_dir)

    setup_logging(logs_dir / "ingest.log")
    logger.info("Starting ingestion")

    asof_loaded_at = utc_now_iso()

    files = cfg["files"]
    series_frames = []
    stats = {}

    fx_path = raw_dir / files["fx_usd_vnd"]
    vnindex_path = raw_dir / files["vnindex"]
    vnibor_on_path = raw_dir / files["vnibor_on"]
    vnibor_1w_path = raw_dir / files["vnibor_1w"]
    m2_path = raw_dir / files["m2"]
    credit_path = raw_dir / files["credit"]

    for path in [fx_path, vnindex_path, vnibor_on_path, vnibor_1w_path, m2_path, credit_path]:
        if not path.exists():
            raise FileNotFoundError(f"Missing raw file: {path}")

    fx_df, fx_dup = read_fx_usd_vnd(fx_path, asof_loaded_at)
    vnindex_df, vnindex_dup = read_vnindex(vnindex_path, asof_loaded_at)
    vnibor_on_df, vnibor_on_dup = read_vnibor(vnibor_on_path, "VNIBOR_ON", asof_loaded_at)
    vnibor_1w_df, vnibor_1w_dup = read_vnibor(vnibor_1w_path, "VNIBOR_1W", asof_loaded_at)
    m2_df, m2_dup = read_m2(m2_path, asof_loaded_at)
    credit_df, credit_dup = read_credit(credit_path, asof_loaded_at)

    series_frames.extend([fx_df, vnindex_df, vnibor_on_df, vnibor_1w_df, m2_df, credit_df])

    start_date = pd.to_datetime(cfg["analysis"]["start_date"])
    filtered_frames = []
    for df in series_frames:
        df = df.dropna(subset=["date"])
        df = df[df["date"] >= start_date]
        filtered_frames.append(df)

    fx_df, vnindex_df, vnibor_on_df, vnibor_1w_df, m2_df, credit_df = filtered_frames
    for df in filtered_frames:
        if len(df) == 0:
            continue
        series_id = df["series_id"].iloc[0]
        safe_write_parquet(df, processed_dir / f"series_{series_id}.parquet")

    panel_long = pd.concat(filtered_frames, ignore_index=True)
    panel_long = panel_long.sort_values(["series_id", "date"]).reset_index(drop=True)

    panel_wide = panel_long.pivot_table(index="date", columns="series_id", values="value", aggfunc="last")
    panel_wide = panel_wide.sort_index().reset_index()

    safe_write_parquet(panel_long, processed_dir / "panel_long.parquet")
    safe_write_parquet(panel_wide, processed_dir / "panel_wide.parquet")

    def series_stats(df: pd.DataFrame, dup: int) -> dict:
        return {
            "rows": int(len(df)),
            "date_min": df["date"].min().date().isoformat() if len(df) else None,
            "date_max": df["date"].max().date().isoformat() if len(df) else None,
            "missing_ratio": float(df["value"].isna().mean()) if len(df) else None,
            "duplicates_resolved": int(dup),
        }

    stats["FX_USD_VND"] = series_stats(fx_df, fx_dup)
    stats["VNINDEX"] = series_stats(vnindex_df, vnindex_dup)
    stats["VNIBOR_ON"] = series_stats(vnibor_on_df, vnibor_on_dup)
    stats["VNIBOR_1W"] = series_stats(vnibor_1w_df, vnibor_1w_dup)
    stats["M2"] = series_stats(m2_df, m2_dup)
    stats["CREDIT"] = series_stats(credit_df, credit_dup)

    manifest = {
        "run_at": asof_loaded_at,
        "inputs": {
            "FX_USD_VND": {"file": fx_path.name, "sha256": sha256_file(fx_path)},
            "VNINDEX": {"file": vnindex_path.name, "sha256": sha256_file(vnindex_path)},
            "VNIBOR_ON": {"file": vnibor_on_path.name, "sha256": sha256_file(vnibor_on_path)},
            "VNIBOR_1W": {"file": vnibor_1w_path.name, "sha256": sha256_file(vnibor_1w_path)},
            "M2": {"file": m2_path.name, "sha256": sha256_file(m2_path)},
            "CREDIT": {"file": credit_path.name, "sha256": sha256_file(credit_path)},
        },
        "series_stats": stats,
        "panel_long_rows": int(len(panel_long)),
        "panel_wide_rows": int(len(panel_wide)),
        "panel_long_date_min": panel_long["date"].min().date().isoformat() if len(panel_long) else None,
        "panel_long_date_max": panel_long["date"].max().date().isoformat() if len(panel_long) else None,
        "panel_long_missing_ratio": float(panel_long["value"].isna().mean()) if len(panel_long) else None,
    }
    write_json(outputs_dir / "manifests" / "ingest_manifest.json", manifest)

    logger.info("Ingestion complete")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest raw files into processed panel.")
    parser.add_argument("--config", dest="config", default=None)
    args = parser.parse_args()
    run(args.config)


if __name__ == "__main__":
    main()
