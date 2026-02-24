from __future__ import annotations

from dataclasses import dataclass
from typing import List

import numpy as np
import pandas as pd


@dataclass
class OutlierResult:
    count: int
    top: list


def robust_zscore(series: pd.Series) -> pd.Series:
    clean = series.dropna()
    if clean.empty:
        return pd.Series(index=series.index, dtype=float)
    median = clean.median()
    mad = np.median(np.abs(clean - median))
    if mad == 0:
        return pd.Series(0.0, index=series.index)
    z = 0.6745 * (series - median) / mad
    return z


def detect_outliers(series: pd.Series, threshold: float, max_outliers: int) -> OutlierResult:
    z = robust_zscore(series)
    mask = z.abs() > threshold
    out = series[mask].copy()
    out = out.reindex(out.abs().sort_values(ascending=False).index)
    top = [
        {"date": idx.date().isoformat(), "value": float(val), "robust_z": float(z.loc[idx])}
        for idx, val in out.head(max_outliers).items()
    ]
    return OutlierResult(count=int(mask.sum()), top=top)


def compute_missing_blocks(df: pd.DataFrame, freq: str, max_blocks: int) -> List[dict]:
    if df.empty:
        return []
    df = df.sort_values("date")
    start = df["date"].min()
    end = df["date"].max()
    if freq == "D":
        full_index = pd.date_range(start, end, freq="D")
    else:
        full_index = pd.date_range(start, end, freq="ME")
    series = df.set_index("date")["value"].reindex(full_index)
    missing = series.isna()
    if not missing.any():
        return []
    blocks = []
    grp = (missing != missing.shift()).cumsum()
    for _, block in missing.groupby(grp):
        if not block.iloc[0]:
            continue
        block_start = block.index[0]
        block_end = block.index[-1]
        blocks.append(
            {
                "start": block_start.date().isoformat(),
                "end": block_end.date().isoformat(),
                "length": int(len(block)),
                "freq": freq,
            }
        )
    blocks.sort(key=lambda x: x["length"], reverse=True)
    return blocks[:max_blocks]
