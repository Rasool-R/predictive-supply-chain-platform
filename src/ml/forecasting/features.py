"""Leakage-free causal time-series and known-future calendar feature engineering."""

from __future__ import annotations

import numpy as np
import pandas as pd

LAG_DAYS: tuple[int, ...] = (1, 2, 3, 7, 14, 21, 28)
ROLLING_WINDOWS: tuple[int, ...] = (7, 14, 28)

FEATURE_COLUMNS: list[str] = [
    "series_code",
    "day_of_week",
    "dow_sin",
    "dow_cos",
    "day_of_month",
    "week_of_year",
    "woy_sin",
    "woy_cos",
    "month",
    "month_sin",
    "month_cos",
    "is_weekend",
    "is_holiday",
    "is_black_friday_window",
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_7",
    "lag_14",
    "lag_21",
    "lag_28",
    "roll_mean_7",
    "roll_std_7",
    "roll_max_7",
    "roll_mean_14",
    "roll_std_14",
    "roll_max_14",
    "roll_mean_28",
    "roll_std_28",
    "roll_max_28",
    "same_weekday_mean_4w",
]


def add_calendar_covariates(df: pd.DataFrame) -> pd.DataFrame:
    """Derive deterministic known-future calendar covariates from date column."""
    out = df.copy()
    dt = pd.to_datetime(out["date"])

    dow = dt.dt.isocalendar().day.astype(int)
    woy = dt.dt.isocalendar().week.astype(int)
    month = dt.dt.month.astype(int)
    dom = dt.dt.day.astype(int)

    out["day_of_week"] = dow
    out["dow_sin"] = np.sin(2.0 * np.pi * dow / 7.0)
    out["dow_cos"] = np.cos(2.0 * np.pi * dow / 7.0)

    out["day_of_month"] = dom
    out["week_of_year"] = woy
    out["woy_sin"] = np.sin(2.0 * np.pi * woy / 52.0)
    out["woy_cos"] = np.cos(2.0 * np.pi * woy / 52.0)

    out["month"] = month
    out["month_sin"] = np.sin(2.0 * np.pi * month / 12.0)
    out["month_cos"] = np.cos(2.0 * np.pi * month / 12.0)

    if "is_weekend" in out.columns:
        out["is_weekend"] = out["is_weekend"].astype(int)
    else:
        out["is_weekend"] = (dow >= 6).astype(int)

    if "is_holiday" in out.columns:
        out["is_holiday"] = out["is_holiday"].astype(int)
    else:
        out["is_holiday"] = 0

    # Retail Black Friday promotional window (Nov 20 - Nov 30)
    out["is_black_friday_window"] = ((month == 11) & (dom >= 20) & (dom <= 30)).astype(int)
    return out


def build_causal_features(
    panel_df: pd.DataFrame,
    series_to_code: dict[str, int] | None = None,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Build strictly causal lag/rolling features per series without future leakage."""
    df = panel_df.sort_values(["series_id", "date"]).copy()
    df = add_calendar_covariates(df)

    if series_to_code is None:
        unique_series = sorted(df["series_id"].unique())
        series_to_code = {sid: idx for idx, sid in enumerate(unique_series)}

    df["series_code"] = df["series_id"].map(series_to_code).fillna(-1).astype(int)

    grouped = df.groupby("series_id", group_keys=False)["demand"]

    for lag in LAG_DAYS:
        df[f"lag_{lag}"] = grouped.shift(lag)

    shifted = grouped.shift(1)
    for win in ROLLING_WINDOWS:
        rolling = shifted.groupby(df["series_id"]).rolling(window=win, min_periods=win)
        df[f"roll_mean_{win}"] = rolling.mean().reset_index(level=0, drop=True)
        df[f"roll_std_{win}"] = rolling.std(ddof=0).reset_index(level=0, drop=True)
        df[f"roll_max_{win}"] = rolling.max().reset_index(level=0, drop=True)

    df["same_weekday_mean_4w"] = (
        df["lag_7"] + df["lag_14"] + df["lag_21"] + df["lag_28"]
    ) / 4.0

    return df, series_to_code
