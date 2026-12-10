"""Shared helpers for deterministic forecasting baselines."""

import pandas as pd

FORECAST_HORIZONS = (5, 10, 15)


def _forecast_from_history( dataframe: pd.DataFrame, history_columns: dict[str, list[str]]) -> pd.DataFrame:
    required_columns = [ column for columns in history_columns.values() for column in columns]
    missing_columns = [ column for column in required_columns if column not in dataframe.columns]
    if missing_columns:
        missing = ", ".join(missing_columns)
        raise ValueError(f"DataFrame is missing required columns: {missing}")

    history = dataframe[required_columns].apply(pd.to_numeric, errors="raise")
    if history.isna().any().any():
        raise ValueError("DataFrame contains missing baseline input values")

    metric_predictions: dict[str, pd.Series] = {}
    for metric, columns in history_columns.items():
        metric_predictions[metric] = history[columns].mean(axis=1)

    forecasts = {
        f"{metric}_t+{horizon}": metric_predictions[metric]
        for horizon in FORECAST_HORIZONS
        for metric in history_columns
    }

    return pd.DataFrame(forecasts, index=dataframe.index)