from __future__ import annotations

import logging
import re
import unicodedata
from pathlib import Path
from typing import Optional, Tuple

import pandas as pd

from src.utils import coerce_numeric, parse_date_series, parse_month_label

logger = logging.getLogger(__name__)


def normalize_col(name: str) -> str:
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^a-zA-Z0-9]+", "", text).lower()
    return text


def find_col(df: pd.DataFrame, candidates: list[str]) -> str:
    for cand in candidates:
        if cand in df.columns:
            return cand
    norm_map = {normalize_col(c): c for c in df.columns}
    for cand in candidates:
        key = normalize_col(cand)
        if key in norm_map:
            return norm_map[key]
    raise KeyError(f"Column not found. Candidates={candidates} Available={list(df.columns)}")


def drop_unit_rows(df: pd.DataFrame, date_col: str) -> pd.DataFrame:
    def is_unit(x) -> bool:
        return normalize_col(x) in {"donvi"}

    mask = df[date_col].apply(is_unit)
    if mask.any():
        df = df.loc[~mask].copy()
    return df


def dedupe_keep_last(df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
    df = df.copy()
    df["_row"] = range(len(df))
    df = df.sort_values(["date", "_row"], ascending=True)
    dup_count = df.duplicated(subset=["date"]).sum()
    df = df.drop_duplicates(subset=["date"], keep="last")
    df = df.drop(columns=["_row"])
    return df, int(dup_count)


def standardize_frame(
    df: pd.DataFrame,
    date_col: str,
    value_col: str,
    series_id: str,
    freq: str,
    source_file: str,
    asof_loaded_at: str,
    date_fmt: Optional[str] = None,
    dayfirst: bool = False,
) -> Tuple[pd.DataFrame, int]:
    df = df[[date_col, value_col]].copy()
    df["date"] = parse_date_series(df[date_col], fmt=date_fmt, dayfirst=dayfirst)
    df["value"] = df[value_col].apply(coerce_numeric)
    df = df.drop(columns=[date_col, value_col])
    df, dup_count = dedupe_keep_last(df)
    df = df.sort_values("date").reset_index(drop=True)
    df["series_id"] = series_id
    df["freq"] = freq
    df["source_file"] = source_file
    df["asof_loaded_at"] = asof_loaded_at
    return df, dup_count


def read_fx_usd_vnd(path: Path, asof_loaded_at: str) -> Tuple[pd.DataFrame, int]:
    df = pd.read_csv(path, encoding="utf-8-sig")
    date_col = find_col(df, ["Ngay", "Date"])
    value_col = find_col(df, ["Lan cuoi", "Close", "Last"])
    out, dup = standardize_frame(
        df,
        date_col=date_col,
        value_col=value_col,
        series_id="FX_USD_VND",
        freq="D",
        source_file=path.name,
        asof_loaded_at=asof_loaded_at,
        date_fmt="%d/%m/%Y",
    )
    return out, dup


def read_vnindex(path: Path, asof_loaded_at: str) -> Tuple[pd.DataFrame, int]:
    df = pd.read_csv(path, encoding="utf-8-sig")
    date_col = find_col(df, ["Date"])
    value_col = find_col(df, ["Price", "Close"])
    out, dup = standardize_frame(
        df,
        date_col=date_col,
        value_col=value_col,
        series_id="VNINDEX",
        freq="D",
        source_file=path.name,
        asof_loaded_at=asof_loaded_at,
        date_fmt="%m/%d/%Y",
    )
    return out, dup


def read_vnibor(path: Path, series_id: str, asof_loaded_at: str) -> Tuple[pd.DataFrame, int]:
    df = pd.read_excel(path, sheet_name="Sheet1", header=4)
    date_col = find_col(df, ["Thoi gian", "Time", "Date"])
    value_col = find_col(df, ["Gia tri", "Value"])
    df = drop_unit_rows(df, date_col)
    out, dup = standardize_frame(
        df,
        date_col=date_col,
        value_col=value_col,
        series_id=series_id,
        freq="D",
        source_file=path.name,
        asof_loaded_at=asof_loaded_at,
        date_fmt="%d-%m-%Y",
    )
    return out, dup


def read_m2(path: Path, asof_loaded_at: str) -> Tuple[pd.DataFrame, int]:
    df = pd.read_excel(path, sheet_name="Sheet1", header=4)
    date_col = find_col(df, ["Thoi gian", "Time", "Date"])
    col_c = find_col(df, ["Tien mat trong luu thong (C)", "Cash (C)"])
    col_d = find_col(df, ["Tien gui trong he thong ngan hang (D)", "Deposits (D)"])
    df = drop_unit_rows(df, date_col)
    df = df[[date_col, col_c, col_d]].copy()
    df["date"] = df[date_col].apply(parse_month_label)
    df["value"] = df[col_c].apply(coerce_numeric) + df[col_d].apply(coerce_numeric)
    df = df.drop(columns=[date_col, col_c, col_d])
    df, dup = dedupe_keep_last(df)
    df = df.sort_values("date").reset_index(drop=True)
    df["series_id"] = "M2"
    df["freq"] = "M"
    df["source_file"] = path.name
    df["asof_loaded_at"] = asof_loaded_at
    return df, dup


def read_credit(path: Path, asof_loaded_at: str) -> Tuple[pd.DataFrame, int]:
    df = pd.read_excel(path, sheet_name="Sheet1", header=4)
    date_col = find_col(df, ["Thoi gian", "Time", "Date"])
    value_col = find_col(df, ["Tong du no tin dung nen kinh te", "Total credit"])
    df = drop_unit_rows(df, date_col)
    df = df[[date_col, value_col]].copy()
    df["date"] = df[date_col].apply(parse_month_label)
    df["value"] = df[value_col].apply(coerce_numeric)
    df = df.drop(columns=[date_col, value_col])
    df, dup = dedupe_keep_last(df)
    df = df.sort_values("date").reset_index(drop=True)
    df["series_id"] = "CREDIT"
    df["freq"] = "M"
    df["source_file"] = path.name
    df["asof_loaded_at"] = asof_loaded_at
    return df, dup
