"""Temporal feature assembly for outage forecasting."""

import pandas as pd


def build_temporal_features(anomaly_df: pd.DataFrame, metrics_df: pd.DataFrame ) -> pd.DataFrame:
    """Join anomaly scores and system metrics on shared 5-minute UTC windows.

    Timestamps are converted to UTC and floored to 5-minute boundaries before
    joining. Prometheus timestamps mark the end of their 5-minute average, so
    metric timestamps are shifted back one window to match the Nginx window
    beginning at that timestamp. The result contains only shared windows.
    CPU and RAM percentages are converted to proportions in the range 0–1.
    """
    required_columns = {
        "anomaly": {"timestamp", "anomaly_score"},
        "metrics": {"timestamp", "cpu_rate", "ram_rate"},
    }
    for source_name, dataframe in (("anomaly", anomaly_df),("metrics", metrics_df)):
        missing_columns = required_columns[source_name].difference(dataframe.columns)
        if missing_columns:
            missing = ", ".join(sorted(missing_columns))
            raise ValueError(
                f"{source_name.capitalize()} DataFrame is missing required "
                f"columns: {missing}"
            )

    anomaly = anomaly_df[["timestamp", "anomaly_score"]].copy()
    metrics = metrics_df[["timestamp", "cpu_rate", "ram_rate"]].copy()

    for source_name, dataframe in (("anomaly", anomaly), ("metrics", metrics)):
        timestamps = pd.to_datetime(dataframe["timestamp"], utc=True, errors="raise")
        if timestamps.isna().any():
            raise ValueError(f"{source_name.capitalize()} DataFrame contains missing timestamps")
        dataframe["timestamp"] = timestamps.dt.floor("5min")
        if source_name == "metrics":
            dataframe["timestamp"] -= pd.Timedelta(minutes=5)
        if dataframe["timestamp"].duplicated().any():
            raise ValueError(
                f"{source_name.capitalize()} DataFrame contains multiple rows "
                "in the same 5-minute window"
            )

    result = anomaly.merge(
        metrics,
        on="timestamp",
        how="inner",
        validate="one_to_one",
        sort=True,
    )
    result[["cpu_rate", "ram_rate"]] = result[["cpu_rate", "ram_rate"]] / 100

    return result
