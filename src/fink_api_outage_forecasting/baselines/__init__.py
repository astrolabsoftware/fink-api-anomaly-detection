"""Deterministic baselines for multivariate outage-signal forecasting."""

from .moving_average import moving_average_forecast
from .persistence import persistence_forecast

__all__ = ["moving_average_forecast", "persistence_forecast"]
