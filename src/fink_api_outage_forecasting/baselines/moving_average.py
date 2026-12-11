"""Four-observation moving-average forecasting baseline."""

import pandas as pd

from ._common import _forecast_from_history


def moving_average_forecast(dataframe: pd.DataFrame) -> pd.DataFrame:
	"""Average current t and three lagged (t-5, t-10, t-15) values for each future horizon."""
	history_columns = {
		metric: [
			f"{metric}_t",
			f"{metric}_t-5",
			f"{metric}_t-10",
			f"{metric}_t-15",
		]
		for metric in ("anomaly_score", "cpu", "ram")
	}
	return _forecast_from_history(dataframe, history_columns)
