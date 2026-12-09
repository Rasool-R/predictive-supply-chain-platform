"""Statistical time-series forecasting baselines."""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing


class BaseBaselineForecaster:
    """Interface for univariate multi-horizon statistical baselines."""

    name: str = "BaseBaseline"

    def forecast_series(self, history: np.ndarray, horizon: int) -> np.ndarray:
        raise NotImplementedError

    def predict_panel(
        self,
        train_df: pd.DataFrame,
        future_df: pd.DataFrame,
    ) -> pd.DataFrame:
        """Generate multi-horizon predictions for every series in future_df."""
        preds: list[pd.DataFrame] = []
        for sid, fut_grp in future_df.groupby("series_id", sort=False):
            fut_sorted = fut_grp.sort_values("date").copy()
            hist = (
                train_df.loc[train_df["series_id"] == sid]
                .sort_values("date")["demand"]
                .to_numpy(dtype=float)
            )
            horizon = len(fut_sorted)
            y_hat = self.forecast_series(hist, horizon)
            fut_sorted["y_pred"] = np.clip(y_hat, 0.0, None)
            fut_sorted["model_name"] = self.name
            preds.append(fut_sorted[["series_id", "date", "horizon_step", "y_pred", "model_name"]])

        return pd.concat(preds, ignore_index=True)


class NaiveForecaster(BaseBaselineForecaster):
    """Last-observation carry-forward baseline."""

    name = "Naive"

    def forecast_series(self, history: np.ndarray, horizon: int) -> np.ndarray:
        last_val = float(history[-1]) if len(history) > 0 else 0.0
        return np.full(horizon, last_val, dtype=float)


class SeasonalNaiveForecaster(BaseBaselineForecaster):
    """Weekly seasonal naive baseline repeating the last observed season_length cycle."""

    def __init__(self, season_length: int = 7) -> None:
        self.season_length = season_length
        self.name = f"SeasonalNaive_{season_length}d"

    def forecast_series(self, history: np.ndarray, horizon: int) -> np.ndarray:
        if len(history) == 0:
            return np.zeros(horizon, dtype=float)
        if len(history) < self.season_length:
            return np.full(horizon, float(np.mean(history)), dtype=float)

        last_season = history[-self.season_length :]
        reps = int(np.ceil(horizon / self.season_length))
        return np.tile(last_season, reps)[:horizon].astype(float)


class MovingAverageForecaster(BaseBaselineForecaster):
    """Trailing window mean baseline."""

    def __init__(self, window: int = 14) -> None:
        self.window = window
        self.name = f"MovingAverage_{window}d"

    def forecast_series(self, history: np.ndarray, horizon: int) -> np.ndarray:
        if len(history) == 0:
            return np.zeros(horizon, dtype=float)
        tail = history[-self.window :]
        return np.full(horizon, float(np.mean(tail)), dtype=float)


class ExponentialSmoothingForecaster(BaseBaselineForecaster):
    """Holt-Winters additive seasonal exponential smoothing with safe fallback."""

    def __init__(self, seasonal_periods: int = 7) -> None:
        self.seasonal_periods = seasonal_periods
        self.name = f"ExponentialSmoothing_{seasonal_periods}d"

    def forecast_series(self, history: np.ndarray, horizon: int) -> np.ndarray:
        if len(history) == 0:
            return np.zeros(horizon, dtype=float)
        if len(history) < 2 * self.seasonal_periods or np.allclose(history, history[0]):
            return np.full(horizon, float(np.mean(history[-self.seasonal_periods :])), dtype=float)

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = ExponentialSmoothing(
                    history,
                    trend=None,
                    seasonal="add",
                    seasonal_periods=self.seasonal_periods,
                    initialization_method="estimated",
                )
                fitted = model.fit(optimized=True)
                forecast = np.asarray(fitted.forecast(horizon), dtype=float)
                if np.any(~np.isfinite(forecast)):
                    raise ValueError("Non-finite forecast values produced.")
                return forecast
        except Exception:
            tail = history[-self.seasonal_periods :]
            reps = int(np.ceil(horizon / self.seasonal_periods))
            return np.tile(tail, reps)[:horizon].astype(float)
