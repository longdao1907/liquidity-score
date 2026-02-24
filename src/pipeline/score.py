from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import get_repo_root, load_config, resolve_path
from src.scoring.score_engine import compute_score
from src.utils import (
    ensure_dir,
    safe_write_csv,
    safe_write_parquet,
    setup_logging,
    sha256_file,
    utc_now_iso,
    write_json,
)

logger = logging.getLogger(__name__)


def run(config_path: Optional[str] = None) -> None:
    cfg = load_config(config_path)
    root = get_repo_root()
    processed_dir = resolve_path(root, cfg["paths"]["processed_dir"])
    outputs_dir = resolve_path(root, cfg["paths"]["outputs_dir"])
    logs_dir = resolve_path(root, cfg["paths"]["logs_dir"])

    ensure_dir(outputs_dir)
    setup_logging(logs_dir / "score.log")

    panel_wide_path = processed_dir / "panel_wide.parquet"
    if not panel_wide_path.exists():
        raise FileNotFoundError(f"Missing processed file: {panel_wide_path}")

    panel_wide = pd.read_parquet(panel_wide_path)

    score_df = compute_score(panel_wide, cfg)

    score_dir = outputs_dir / "score"
    ensure_dir(score_dir)
    safe_write_parquet(score_df, score_dir / "liquidity_score_daily.parquet")
    safe_write_csv(score_df, score_dir / "liquidity_score_daily.csv")

    manifest = {
        "run_at": utc_now_iso(),
        "input": {"panel_wide": str(panel_wide_path), "sha256": sha256_file(panel_wide_path)},
        "rows": int(len(score_df)),
        "date_min": score_df["date"].min().date().isoformat() if len(score_df) else None,
        "date_max": score_df["date"].max().date().isoformat() if len(score_df) else None,
        "missing_ratio": float(score_df["score"].isna().mean()) if len(score_df) else None,
    }
    write_json(outputs_dir / "manifests" / "score_manifest.json", manifest)

    logger.info("Score complete")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute liquidity score.")
    parser.add_argument("--config", dest="config", default=None)
    args = parser.parse_args()
    run(args.config)


if __name__ == "__main__":
    main()
