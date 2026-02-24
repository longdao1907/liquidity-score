import numpy as np
import pandas as pd

from src.scoring.score_engine import (
    combine_components,
    rescale_score,
    rolling_zscore,
    winsorize_series,
    compute_score,
)


def test_rolling_zscore_window():
    series = pd.Series([1, 2, 3, 4, 5], dtype=float)
    z = rolling_zscore(series, window=5, min_periods=5)
    assert np.isclose(z.iloc[-1], (5 - 3) / np.sqrt(2))


def test_winsorize_bounds():
    series = pd.Series([1, 2, 3, 100], dtype=float)
    w = winsorize_series(series, 0.25, 0.75)
    lower = series.quantile(0.25)
    upper = series.quantile(0.75)
    assert w.min() >= lower
    assert w.max() <= upper


def test_combine_components_sum():
    z_df = pd.DataFrame({"A": [1.0, 2.0], "B": [0.5, -0.5]})
    weights = {"A": 0.6, "B": 0.4}
    signs = {"A": 1, "B": -1}
    contrib, composite = combine_components(z_df, weights, signs)
    weight_sum = pd.Series(weights)
    expected_sum = composite * weight_sum.sum()
    assert np.allclose(contrib.sum(axis=1), expected_sum)


def test_rescale_bounds():
    composite = pd.Series([-10.0, 0.0, 10.0])
    score = rescale_score(composite, base=50, factor=10)
    assert score.min() == 0
    assert score.max() == 100


def test_monthly_alignment_ffill():
    dates = pd.date_range("2019-01-01", "2020-02-10", freq="D")
    df = pd.DataFrame({"date": dates})
    df["M2"] = np.nan
    month_ends = pd.date_range("2019-01-31", "2020-02-29", freq="ME")
    month_ends = month_ends[month_ends <= df["date"].max()]
    df.loc[df["date"].isin(month_ends), "M2"] = np.arange(100, 100 + len(month_ends))

    config = {
        "score": {
            "return_type": "pct_change",
            "daily_z_window_days": 30,
            "daily_z_min_periods": 5,
            "monthly_z_window_months": 3,
            "monthly_z_min_periods": 1,
            "winsorize_lower": 0.0,
            "winsorize_upper": 1.0,
            "vnibor_level_weight": 0.5,
            "vnibor_delta_weight": 0.5,
            "weights": {"M2": 1.0},
            "signs": {"M2": 1},
            "scale": {"base": 50, "factor": 10},
        }
    }

    out = compute_score(df, config)
    out = out.set_index("date")
    jan_end = pd.Timestamp("2020-01-31")
    mid_feb = pd.Timestamp("2020-02-10")
    assert np.isclose(out.loc[mid_feb, "M2_z"], out.loc[jan_end, "M2_z"], equal_nan=True)
