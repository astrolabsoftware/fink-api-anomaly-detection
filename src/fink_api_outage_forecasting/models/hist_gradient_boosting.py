"""Multi-output HistGradientBoosting forecaster for outage signals."""

from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.multioutput import MultiOutputRegressor


class HistGradientBoostingForecaster:
    """Forecast one or more targets with independent HGB estimators.

    The wrapper accepts numeric pandas DataFrames and preserves their feature
    and target names. It can be fitted with the three targets for one horizon
    or with targets spanning multiple forecast horizons. 
    """

    MODEL_TYPE = "HistGradientBoostingRegressor"
    ARTIFACT_VERSION = 1

    def __init__(
        self,
        max_iter: int = 100,
        learning_rate: float = 0.1,
        max_leaf_nodes: int | None = 31,
        l2_regularization: float = 0.0,
        random_state: int | None = 42,
    ) -> None:
        """Configure the HGB estimator used for each target."""
        if not isinstance(max_iter, int) or max_iter < 1:
            raise ValueError("max_iter must be a positive integer")
        if not isfinite(learning_rate) or learning_rate <= 0:
            raise ValueError("learning_rate must be a finite positive number")
        if max_leaf_nodes is not None and (
            not isinstance(max_leaf_nodes, int) or max_leaf_nodes < 2
        ):
            raise ValueError("max_leaf_nodes must be None or an integer >= 2")
        if not isfinite(l2_regularization) or l2_regularization < 0:
            raise ValueError("l2_regularization must be a finite non-negative number")
        if random_state is not None and not isinstance(random_state, int):
            raise ValueError("random_state must be an integer or None")

        self.max_iter = max_iter
        self.learning_rate = learning_rate
        self.max_leaf_nodes = max_leaf_nodes
        self.l2_regularization = l2_regularization
        self.random_state = random_state

        self.model_: MultiOutputRegressor | None = None
        self.feature_names_: list[str] = []
        self.target_names_: list[str] = []
        self.metadata_: dict[str, Any] | None = None

    def _hyperparameters(self) -> dict[str, int | float | None]:
        """Return the configured estimator parameters."""
        return {
            "max_iter": self.max_iter,
            "learning_rate": self.learning_rate,
            "max_leaf_nodes": self.max_leaf_nodes,
            "l2_regularization": self.l2_regularization,
            "random_state": self.random_state,
        }

    @staticmethod
    def _validate_dataframe(data: pd.DataFrame, name: str) -> np.ndarray:
        """Validate numeric, finite DataFrame values and return a float array."""
        if not isinstance(data, pd.DataFrame):
            raise TypeError(f"{name} must be a pandas DataFrame")
        if data.empty or data.shape[1] == 0:
            raise ValueError(f"{name} must contain at least one row and one column")
        if data.columns.has_duplicates:
            raise ValueError(f"{name} contains duplicate column names")
        if any(not isinstance(column, str) or not column for column in data.columns):
            raise ValueError(f"{name} column names must be non-empty strings")

        non_numeric = [
            column for column in data.columns if not is_numeric_dtype(data[column])
        ]
        if non_numeric:
            raise TypeError(f"{name} contains non-numeric columns: {non_numeric}")
        if data.isna().any().any():
            raise ValueError(f"{name} contains missing values")

        try:
            values = data.to_numpy(dtype=np.float64)
        except (TypeError, ValueError) as error:
            raise TypeError(f"{name} values must be real numbers") from error
        if not np.isfinite(values).all():
            raise ValueError(f"{name} contains non-finite values")
        return values

    def fit(self, X: pd.DataFrame, y: pd.DataFrame) -> HistGradientBoostingForecaster:
        """Fit an independent HGB estimator for every target column.

        Args:
            X: Numeric input features, with one observation per row.
            y: Numeric target values aligned row-for-row with ``X``.

        Returns:
            This fitted forecaster.
        """
        feature_values = self._validate_dataframe(X, "X")
        target_values = self._validate_dataframe(y, "y")
        if not X.index.equals(y.index):
            raise ValueError("X and y must have identical indexes in the same order")

        estimator = HistGradientBoostingRegressor(**self._hyperparameters())
        model = MultiOutputRegressor(estimator)
        model.fit(feature_values, target_values)

        self.model_ = model
        self.feature_names_ = list(X.columns)
        self.target_names_ = list(y.columns)
        self.metadata_ = {
            "model_type": self.MODEL_TYPE,
            "hyperparameters": self._hyperparameters(),
            "target_names": self.target_names_.copy(),
            "input_feature_names": self.feature_names_.copy(),
            "training_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "training_info": {
                "n_samples": int(X.shape[0]),
                "n_features": int(X.shape[1]),
                "n_targets": int(y.shape[1]),
                "estimator_count": len(model.estimators_),
            },
        }
        return self

    def predict(self, X: pd.DataFrame) -> pd.DataFrame:
        """Predict target values and return them with their original names."""
        if self.model_ is None:
            raise RuntimeError("The forecaster must be fitted before prediction")

        feature_values = self._validate_dataframe(X, "X")
        received_features = list(X.columns)
        if received_features != self.feature_names_:
            raise ValueError(
                "X columns must match the fitted feature names and order; "
                f"expected {self.feature_names_}, received {received_features}"
            )

        predictions = self.model_.predict(feature_values)
        return pd.DataFrame(
            predictions,
            index=X.index,
            columns=self.target_names_,
        )

    def save_model(self, path: str | Path) -> None:
        """Serialize the fitted model and metadata to one joblib artifact."""
        if self.model_ is None or self.metadata_ is None:
            raise RuntimeError("The forecaster must be fitted before saving")

        destination = Path(path)
        if destination.exists() and destination.is_dir():
            raise IsADirectoryError(f"Model path must be a file: {destination}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "artifact_version": self.ARTIFACT_VERSION,
                "model": self.model_,
                "metadata": self.metadata_,
            },
            destination,
        )

    @classmethod
    def load_model(cls, path: str | Path) -> HistGradientBoostingForecaster:
        """Load a saved forecaster and restore its model and metadata."""
        source = Path(path)
        if not source.is_file():
            raise FileNotFoundError(f"No saved forecasting model found at {source}")

        artifact = joblib.load(source)
        if not isinstance(artifact, dict):
            raise ValueError("Invalid model artifact: expected a dictionary")
        if artifact.get("artifact_version") != cls.ARTIFACT_VERSION:
            raise ValueError("Unsupported or missing model artifact version")

        model = artifact.get("model")
        metadata = artifact.get("metadata")
        if not isinstance(model, MultiOutputRegressor) or not isinstance(
            model.estimator, HistGradientBoostingRegressor
        ):
            raise ValueError("Invalid model artifact: expected a multi-output HGB model")
        if not isinstance(metadata, dict) or metadata.get("model_type") != cls.MODEL_TYPE:
            raise ValueError("Invalid model artifact: missing HGB metadata")

        required_metadata = {
            "hyperparameters",
            "target_names",
            "input_feature_names",
            "training_timestamp_utc",
            "training_info",
        }
        missing_metadata = required_metadata.difference(metadata)
        if missing_metadata:
            raise ValueError(
                f"Invalid model artifact: missing metadata fields {sorted(missing_metadata)}"
            )

        instance = cls(**metadata["hyperparameters"])
        instance.model_ = model
        instance.target_names_ = list(metadata["target_names"])
        instance.feature_names_ = list(metadata["input_feature_names"])
        instance.metadata_ = metadata
        if len(model.estimators_) != len(instance.target_names_):
            raise ValueError("Invalid model artifact: target count does not match estimators")
        return instance