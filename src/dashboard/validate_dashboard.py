from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from src.config import get_repo_root, load_config, resolve_path
from src.utils import ensure_dir, setup_logging, sha256_file, utc_now_iso, write_json

logger = logging.getLogger(__name__)


def _load_score(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing score file: {path}")
    return pd.read_parquet(path)


def _load_dq(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _month_end_dates(dates: pd.Series) -> set:
    return set(pd.to_datetime(dates) + pd.offsets.MonthEnd(0))


def _check_monthly_alignment(score_df: pd.DataFrame, col: str) -> dict:
    series = score_df.set_index("date")[col].dropna()
    if series.empty:
        return {"violations": 0, "checked": 0, "ok": True}
    dates = series.index
    month_end = _month_end_dates(dates)
    diffs = series.diff().fillna(0)
    non_month_end = [d for d in dates if d not in month_end]
    checked = 0
    violations = 0
    for d in non_month_end:
        checked += 1
        if diffs.loc[d] != 0:
            violations += 1
    return {"violations": violations, "checked": checked, "ok": violations == 0}


def _check_contributions(score_df: pd.DataFrame, weights: dict) -> dict:
    contrib_cols = [c for c in score_df.columns if c.endswith("_contribution")]
    z_cols = [c for c in score_df.columns if c.endswith("_z")]
    if not contrib_cols or "composite_z" not in score_df.columns:
        return {"ok": False, "max_abs_diff": None}

    weight_series = pd.Series(weights)
    weight_sum = pd.Series(0.0, index=score_df.index)
    for col in z_cols:
        base = col.replace("_z", "")
        if base in weight_series.index:
            weight_sum += weight_series[base] * (~score_df[col].isna()).astype(float)

    composite_recon = score_df[contrib_cols].sum(axis=1) / weight_sum.replace(0, np.nan)
    diff = (composite_recon - score_df["composite_z"]).abs()
    max_abs_diff = float(diff.max()) if diff.notna().any() else None
    ok = max_abs_diff is not None and max_abs_diff < 1e-6
    return {"ok": ok, "max_abs_diff": max_abs_diff}


def _make_episode_table(score_df: pd.DataFrame, low_thr: float, high_thr: float, min_len: int) -> pd.DataFrame:
    score_df = score_df.copy()
    score_df["date"] = pd.to_datetime(score_df["date"])
    score_df = score_df.sort_values("date")

    def extract(mask: pd.Series, label: str) -> list[dict]:
        episodes = []
        start = None
        for date, flag in mask.items():
            if flag and start is None:
                start = date
            if not flag and start is not None:
                end = date - pd.Timedelta(days=1)
                segment = score_df[(score_df["date"] >= start) & (score_df["date"] <= end)]
                length = len(segment)
                if length >= min_len:
                    episodes.append(
                        {
                            "type": label,
                            "start": start.date().isoformat(),
                            "end": end.date().isoformat(),
                            "length": length,
                            "mean_score": float(segment["score"].mean()),
                        }
                    )
                start = None
        if start is not None:
            end = score_df["date"].iloc[-1]
            segment = score_df[(score_df["date"] >= start) & (score_df["date"] <= end)]
            length = len(segment)
            if length >= min_len:
                episodes.append(
                    {
                        "type": label,
                        "start": start.date().isoformat(),
                        "end": end.date().isoformat(),
                        "length": length,
                        "mean_score": float(segment["score"].mean()),
                    }
                )
        return episodes

    low_mask = score_df.set_index("date")["score"] <= low_thr
    high_mask = score_df.set_index("date")["score"] >= high_thr

    episodes = extract(low_mask, "LOW") + extract(high_mask, "HIGH")
    if not episodes:
        return pd.DataFrame(columns=["type", "start", "end", "length", "mean_score"])
    out = pd.DataFrame(episodes)
    return out.sort_values(["type", "length"], ascending=[True, False]).reset_index(drop=True)


def run(config_path: Optional[str] = None) -> Path:
    cfg = load_config(config_path)
    root = get_repo_root()
    outputs_dir = resolve_path(root, cfg["paths"]["outputs_dir"])
    logs_dir = resolve_path(root, cfg["paths"]["logs_dir"])

    ensure_dir(outputs_dir)
    setup_logging(logs_dir / "dashboard_validate.log")

    score_path = outputs_dir / "score" / "liquidity_score_daily.parquet"
    dq_path = outputs_dir / "dq" / "dq_summary.json"

    score_df = _load_score(score_path)
    dq_summary = _load_dq(dq_path)

    dash_cfg = cfg.get("dashboard", {})
    low_pct = float(dash_cfg.get("regime_low_pct", 0.05))
    high_pct = float(dash_cfg.get("regime_high_pct", 0.95))
    min_len = int(dash_cfg.get("episode_min_len", 5))
    warmup_days = int(dash_cfg.get("warmup_days", 60))

    score_df["date"] = pd.to_datetime(score_df["date"])
    score_min = float(score_df["score"].min()) if len(score_df) else None
    score_max = float(score_df["score"].max()) if len(score_df) else None
    bounds_ok = score_min is not None and score_max is not None and score_min >= 0 and score_max <= 100

    warmup_cut = score_df["date"].min() + pd.Timedelta(days=warmup_days)
    post_warm = score_df[score_df["date"] >= warmup_cut]
    missing_ratio = float(post_warm["score"].isna().mean()) if len(post_warm) else None
    missing_ok = missing_ratio is not None and missing_ratio == 0

    contrib_check = _check_contributions(score_df, cfg.get("score", {}).get("weights", {}))

    monthly_checks = {}
    for col in ["M2_z", "CREDIT_z"]:
        if col in score_df.columns:
            monthly_checks[col] = _check_monthly_alignment(score_df, col)

    score_values = score_df["score"].dropna()
    low_thr = float(score_values.quantile(low_pct)) if not score_values.empty else None
    high_thr = float(score_values.quantile(high_pct)) if not score_values.empty else None

    episodes = None
    if low_thr is not None and high_thr is not None:
        episodes = _make_episode_table(score_df, low_thr, high_thr, min_len)

    lines = [
        "# Dashboard Validation",
        "",
        "## Score Bounds",
        f"Min score: {score_min}",
        f"Max score: {score_max}",
        f"Pass: {bounds_ok}",
        "",
        "## Missingness (post-warmup)",
        f"Warmup days: {warmup_days}",
        f"Missing ratio: {missing_ratio}",
        f"Pass: {missing_ok}",
        "",
        "## Contribution Consistency",
        f"Max abs diff: {contrib_check['max_abs_diff']}",
        f"Pass: {contrib_check['ok']}",
        "",
        "## Monthly Alignment",
    ]

    if monthly_checks:
        for col, res in monthly_checks.items():
            lines.append(
                f"{col}: violations={res['violations']} checked={res['checked']} pass={res['ok']}"
            )
    else:
        lines.append("No monthly components present.")

    lines.extend(["", "## Regime Episodes", ""])
    lines.append(f"Low percentile: {low_pct} -> {low_thr}")
    lines.append(f"High percentile: {high_pct} -> {high_thr}")
    lines.append(f"Episode min length: {min_len}")

    if episodes is not None and not episodes.empty:
        lines.append("")
        lines.append("| Type | Start | End | Length | Mean Score |")
        lines.append("| --- | --- | --- | --- | --- |")
        for _, row in episodes.iterrows():
            lines.append(
                f"| {row['type']} | {row['start']} | {row['end']} | {row['length']} | {row['mean_score']:.2f} |"
            )
    else:
        lines.append("No episodes detected.")

    if dq_summary.get("series"):
        lines.extend(["", "## DQ Summary", ""])
        lines.append("| Series | Missing Ratio | Value Outliers | Return Outliers |")
        lines.append("| --- | --- | --- | --- |")
        for series_id, s in dq_summary["series"].items():
            missing_str = "NA" if s["missing_ratio"] is None else f"{s['missing_ratio']:.4f}"
            ret_outliers = 0 if s["outliers"]["return"] is None else s["outliers"]["return"]["count"]
            lines.append(
                f"| {series_id} | {missing_str} | {s['outliers']['value']['count']} | {ret_outliers} |"
            )

    output_path = outputs_dir / "report" / "dashboard_validation.md"
    ensure_dir(output_path.parent)
    output_path.write_text("\n".join(lines), encoding="utf-8")

    manifest = {
        "run_at": utc_now_iso(),
        "inputs": {
            "score": str(score_path),
            "score_sha256": sha256_file(score_path),
            "dq": str(dq_path),
            "dq_sha256": sha256_file(dq_path) if dq_path.exists() else None,
        },
        "output": {"report": str(output_path)},
        "checks": {
            "score_bounds": bounds_ok,
            "missing_post_warmup": missing_ok,
            "contrib_consistency": contrib_check,
            "monthly_alignment": monthly_checks,
        },
    }
    write_json(outputs_dir / "manifests" / "dashboard_validation.json", manifest)

    logger.info("Dashboard validation complete")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate dashboard outputs.")
    parser.add_argument("--config", dest="config", default=None)
    args = parser.parse_args()
    run(args.config)


if __name__ == "__main__":
    main()
