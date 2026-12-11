"""Persistence (last observation carried forward) forecasting baseline."""

import pandas as pd

from ._common import _forecast_from_history


def persistence_forecast(dataframe: pd.DataFrame) -> pd.DataFrame:
	"""Use each current metric value at time t as prediction for all three future horizons."""
	history_columns = {
		metric: [f"{metric}_t"]
		for metric in ("anomaly_score", "cpu", "ram")
	}
	return _forecast_from_history(dataframe, history_columns)
