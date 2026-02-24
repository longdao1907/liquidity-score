from __future__ import annotations

import argparse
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
from src.utils import utc_now_iso


def summarize(df: pd.DataFrame, series_id: str) -> str:
    if len(df) == 0:
        return f"{series_id}: rows=0"
    return (
        f"{series_id}: rows={len(df)}, "
        f"min_date={df['date'].min().date().isoformat()}, "
        f"max_date={df['date'].max().date().isoformat()}, "
        f"missing_ratio={df['value'].isna().mean():.4f}"
    )


def run(config_path: Optional[str] = None) -> None:
    cfg = load_config(config_path)
    root = get_repo_root()
    raw_dir = resolve_path(root, cfg["paths"]["raw_dir"])

    files = cfg["files"]
    asof = utc_now_iso()

    fx_df, _ = read_fx_usd_vnd(raw_dir / files["fx_usd_vnd"], asof)
    vnindex_df, _ = read_vnindex(raw_dir / files["vnindex"], asof)
    vnibor_on_df, _ = read_vnibor(raw_dir / files["vnibor_on"], "VNIBOR_ON", asof)
    vnibor_1w_df, _ = read_vnibor(raw_dir / files["vnibor_1w"], "VNIBOR_1W", asof)
    m2_df, _ = read_m2(raw_dir / files["m2"], asof)
    credit_df, _ = read_credit(raw_dir / files["credit"], asof)

    for line in [
        summarize(fx_df, "FX_USD_VND"),
        summarize(vnindex_df, "VNINDEX"),
        summarize(vnibor_on_df, "VNIBOR_ON"),
        summarize(vnibor_1w_df, "VNIBOR_1W"),
        summarize(m2_df, "M2"),
        summarize(credit_df, "CREDIT"),
    ]:
        print(line)


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke test ingestion for all series.")
    parser.add_argument("--config", dest="config", default=None)
    args = parser.parse_args()
    run(args.config)


if __name__ == "__main__":
    main()
