"""Build forecasting features and targets from multivariate metric series."""

import pandas as pd

METRIC_COLUMNS = ["anomaly_score", "cpu_rate", "ram_rate"]
LAG_MINUTES = [5, 10, 15]
HORIZON_MINUTES = [5, 10, 15]

# X 
FEATURE_COLUMNS = [
    "timestamp_t",
    "hour_t",
    "day_of_week_t",
    "anomaly_score_t",
    "cpu_t",
    "ram_t",
    *[
        column
        for lag in LAG_MINUTES
        for column in (
            f"anomaly_score_t-{lag}",
            f"cpu_t-{lag}",
            f"ram_t-{lag}",
        )
    ],
]

# y 
TARGET_COLUMNS = [
    column
    for horizon in HORIZON_MINUTES
    for column in (
        f"anomaly_score_t+{horizon}",
        f"cpu_t+{horizon}",
        f"ram_t+{horizon}",
    )
]


def _prepare_metrics(dataframe: pd.DataFrame) -> pd.DataFrame:
    required_columns = {"timestamp", *METRIC_COLUMNS}
    missing_columns = required_columns.difference(dataframe.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"DataFrame is missing required columns: {missing}")

    result = dataframe[["timestamp", *METRIC_COLUMNS]].copy()
    timestamps = pd.to_datetime(result["timestamp"], utc=True, errors="raise")
    if timestamps.isna().any():
        raise ValueError("DataFrame contains missing timestamps")
    result["timestamp"] = timestamps

    if result["timestamp"].duplicated().any():
        raise ValueError("DataFrame contains duplicate timestamps")

    for column in METRIC_COLUMNS:
        result[column] = pd.to_numeric(result[column], errors="raise")

    return result.sort_values("timestamp").reset_index(drop=True)


def _build_feature_rows(dataframe: pd.DataFrame) -> pd.DataFrame:
    timestamps = dataframe["timestamp"]
    result = dataframe.rename(
        columns={
            "timestamp": "timestamp_t",
            "anomaly_score": "anomaly_score_t",
            "cpu_rate": "cpu_t",
            "ram_rate": "ram_t",
        }
    ).copy()
    result["hour_t"] = timestamps.dt.hour
    result["day_of_week_t"] = timestamps.dt.dayofweek

    for lag in LAG_MINUTES:
        lagged = dataframe.rename(
            columns={
                "timestamp": "timestamp_t",
                "anomaly_score": f"anomaly_score_t-{lag}",
                "cpu_rate": f"cpu_t-{lag}",
                "ram_rate": f"ram_t-{lag}",
            }
        ).copy()

        lagged["timestamp_t"] += pd.Timedelta(minutes=lag)

        result = result.merge(
            lagged,
            on="timestamp_t",
            how="inner",
            validate="one_to_one",
            sort=False,
        )

    return result[FEATURE_COLUMNS]


def build_forecasting_dataset(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Build one forecasting table using exact UTC timestamp offsets.

    Rows without all required lag, current, and future metric values are
    excluded. Missing timestamps are never filled or approximated.
    """
    metrics = _prepare_metrics(dataframe)
    result = _build_feature_rows(metrics)

    for horizon in HORIZON_MINUTES:
        future = metrics.rename(
            columns={
                "timestamp": "timestamp_t",
                "anomaly_score": f"anomaly_score_t+{horizon}",
                "cpu_rate": f"cpu_t+{horizon}",
                "ram_rate": f"ram_t+{horizon}",
            }
        ).copy()
        future["timestamp_t"] -= pd.Timedelta(minutes=horizon)
        result = result.merge(
            future,
            on="timestamp_t",
            how="inner",
            validate="one_to_one",
            sort=False,
        )

    result = result.dropna(subset=[*FEATURE_COLUMNS, *TARGET_COLUMNS])
    
    return result[[*FEATURE_COLUMNS, *TARGET_COLUMNS]].sort_values(
        "timestamp_t"
    ).reset_index(drop=True)


def build_inference_dataset(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Build inference features from available current and historical values."""
    metrics = _prepare_metrics(dataframe)
    result = _build_feature_rows(metrics)
    result = result.dropna(subset=FEATURE_COLUMNS)
    return result[FEATURE_COLUMNS].sort_values("timestamp_t").reset_index(drop=True)
