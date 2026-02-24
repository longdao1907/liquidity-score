from __future__ import annotations

import logging
from typing import Dict, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def winsorize_series(series: pd.Series, lower_q: float, upper_q: float) -> pd.Series:
    clean = series.dropna()
    if clean.empty:
        return series
    lower = clean.quantile(lower_q)
    upper = clean.quantile(upper_q)
    return series.clip(lower=lower, upper=upper)


def rolling_zscore(series: pd.Series, window: int, min_periods: int) -> pd.Series:
    mean = series.rolling(window=window, min_periods=min_periods).mean()
    std = series.rolling(window=window, min_periods=min_periods).std(ddof=0)
    return (series - mean) / std


def compute_returns(series: pd.Series, return_type: str) -> pd.Series:
    if return_type == "log_return":
        return np.log(series / series.shift(1))
    return series.pct_change()


def compute_monthly_yoy(series: pd.Series) -> pd.Series:
    return series.pct_change(12)


def combine_components(
    z_df: pd.DataFrame, weights: Dict[str, float], signs: Dict[str, int]
) -> Tuple[pd.DataFrame, pd.Series]:
    w = pd.Series(weights)
    s = pd.Series(signs)
    w = w.reindex(z_df.columns)
    s = s.reindex(z_df.columns).fillna(1)
    contrib = z_df.mul(w, axis=1).mul(s, axis=1)
    weight_sum = (~z_df.isna()).mul(w, axis=1).sum(axis=1)
    composite = contrib.sum(axis=1) / weight_sum.replace(0, np.nan)
    return contrib, composite


def rescale_score(composite_z: pd.Series, base: float, factor: float) -> pd.Series:
    score = base + factor * composite_z
    return score.clip(lower=0, upper=100)


def compute_score(panel_wide: pd.DataFrame, config: dict) -> pd.DataFrame:
    df = panel_wide.copy()
    if "date" not in df.columns:
        raise ValueError("panel_wide must include a date column")
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").set_index("date")

    score_cfg = config["score"]
    return_type = score_cfg["return_type"]
    daily_window = int(score_cfg["daily_z_window_days"])
    daily_min = int(score_cfg["daily_z_min_periods"])
    monthly_window = int(score_cfg["monthly_z_window_months"])
    monthly_min = int(score_cfg["monthly_z_min_periods"])
    lower_q = float(score_cfg["winsorize_lower"])
    upper_q = float(score_cfg["winsorize_upper"])

    daily_cols = ["FX_USD_VND", "VNINDEX", "VNIBOR_ON", "VNIBOR_1W"]
    available_daily = [c for c in daily_cols if c in df.columns]
    if available_daily:
        daily_index = df[available_daily].dropna(how="all").index
    else:
        daily_index = df.index

    z_components = {}

    if "FX_USD_VND" in df.columns:
        fx_ret = compute_returns(df["FX_USD_VND"], return_type)
        fx_ret = winsorize_series(fx_ret, lower_q, upper_q)
        z_components["FX_USD_VND"] = rolling_zscore(fx_ret, daily_window, daily_min)

    if "VNINDEX" in df.columns:
        vn_ret = compute_returns(df["VNINDEX"], return_type)
        vn_ret = winsorize_series(vn_ret, lower_q, upper_q)
        z_components["VNINDEX"] = rolling_zscore(vn_ret, daily_window, daily_min)

    for vnibor_col in ["VNIBOR_ON", "VNIBOR_1W"]:
        if vnibor_col in df.columns:
            level = winsorize_series(df[vnibor_col], lower_q, upper_q)
            delta = winsorize_series(df[vnibor_col].diff(), lower_q, upper_q)
            z_level = rolling_zscore(level, daily_window, daily_min)
            z_delta = rolling_zscore(delta, daily_window, daily_min)
            w_level = float(score_cfg["vnibor_level_weight"])
            w_delta = float(score_cfg["vnibor_delta_weight"])
            z_components[vnibor_col] = w_level * z_level + w_delta * z_delta

    for monthly_col in ["M2", "CREDIT"]:
        if monthly_col in df.columns:
            monthly = df[monthly_col].dropna()
            monthly_yoy = compute_monthly_yoy(monthly)
            monthly_yoy = winsorize_series(monthly_yoy, lower_q, upper_q)
            z_monthly = rolling_zscore(monthly_yoy, monthly_window, monthly_min)
            aligned = z_monthly.reindex(daily_index.union(z_monthly.index)).sort_index().ffill()
            z_monthly = aligned.reindex(daily_index)
            z_components[monthly_col] = z_monthly

    z_df = pd.DataFrame(z_components).reindex(daily_index)

    contrib_df, composite_z = combine_components(
        z_df, score_cfg["weights"], score_cfg["signs"]
    )
    score = rescale_score(
        composite_z, score_cfg["scale"]["base"], score_cfg["scale"]["factor"]
    )

    out = pd.DataFrame({"date": daily_index, "score": score, "composite_z": composite_z})
    for col in z_df.columns:
        out[f"{col}_z"] = z_df[col]
        out[f"{col}_contribution"] = contrib_df[col]

    return out.reset_index(drop=True)
