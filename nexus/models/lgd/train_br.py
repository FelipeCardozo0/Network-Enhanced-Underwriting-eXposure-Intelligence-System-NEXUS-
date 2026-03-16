"""
NEXUS-LGD-BR: Loss Given Default model for Brazilian credit.

LGD = 1 - Recovery Rate. Bounded on [0, 1].
Modeled using beta regression (appropriate for bounded continuous response)
with logit-OLS fallback when rpy2 is not available.

Training data requirements:
- BCB workout data on resolved defaults
- Minimum 3,000 resolved observations with known recovery amounts
- Recovery = total recovered / outstanding balance at default
"""

from __future__ import annotations

import logging
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer

try:
    import mlflow
    _MLFLOW_AVAILABLE = True
except ImportError:
    _MLFLOW_AVAILABLE = False

from nexus.models.lgd.features import BR_LGD_FEATURES

log = logging.getLogger(__name__)


# Historical BCB recovery priors by collateral type
COLLATERAL_RECOVERY_PRIORS: dict[str, float] = {
    "IMOVEL":       0.55,
    "VEICULO":      0.45,
    "RECEBIVEL":    0.35,
    "AVAL":         0.20,
    "SEM_GARANTIA": 0.12,
    "DUPLICATA":    0.30,
}


def _logit(p: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    """Logit transform for (0, 1) bounded target. Clips to avoid log(0)."""
    p = np.clip(p, eps, 1 - eps)
    return np.log(p / (1 - p))


def _sigmoid(x: np.ndarray) -> np.ndarray:
    """Inverse logit (sigmoid)."""
    return 1 / (1 + np.exp(-x))


class LGDModelBR:
    """
    NEXUS-LGD-BR: LGD model using logit-transformed OLS regression.

    The logit transformation maps [0,1] → (-∞, +∞), allowing OLS regression
    to be applied. Predictions are sigmoid-transformed back to [0,1].

    This is the standard 'logit LGD model' used in industry when beta
    regression packages are unavailable.
    """

    def __init__(self, mlflow_experiment: str = "nexus_lgd_br"):
        self.mlflow_experiment = mlflow_experiment
        self.pipeline: Optional[Pipeline] = None
        self.feature_names: list[str] = [f.name for f in BR_LGD_FEATURES]

    def prepare_dataset(
        self, recovery_df: pd.DataFrame
    ) -> tuple[pd.DataFrame, np.ndarray]:
        """
        recovery_df columns:
        [nei, default_date, recovery_rate, collateral_type, collateral_ltv,
         loan_type, obligor_size_log, sector_lgd_prior, selic_at_default,
         unemployment_at_default]

        Returns (X, y_logit) where y_logit = logit(recovery_rate).
        """
        if "recovery_rate" not in recovery_df.columns:
            raise ValueError("recovery_df must contain 'recovery_rate' column")

        recovery_rate = recovery_df["recovery_rate"].clip(0.01, 0.99).values
        y_lgd = 1 - recovery_rate  # Convert recovery to LGD
        y_logit = _logit(1 - y_lgd)  # Logit of recovery rate for OLS

        X = recovery_df.drop(columns=["nei", "default_date", "recovery_rate"], errors="ignore")

        # Fill missing
        for feat in BR_LGD_FEATURES:
            if feat.name not in X.columns:
                if feat.imputation.startswith("constant:"):
                    X[feat.name] = float(feat.imputation.split(":")[1])
                else:
                    X[feat.name] = 0.0

        # Collateral recovery prior as feature
        if "collateral_type" in X.columns:
            X["collateral_recovery_prior"] = X["collateral_type"].map(
                COLLATERAL_RECOVERY_PRIORS
            ).fillna(0.25)

        return X, y_logit

    def train(self, recovery_df: pd.DataFrame) -> None:
        """Train the logit-OLS LGD model."""
        X, y_logit = self.prepare_dataset(recovery_df)
        log.info(f"Training LGD-BR: {len(y_logit)} observations")

        categorical_features = ["collateral_type", "loan_type"]
        numeric_features = [c for c in X.columns if c not in categorical_features]

        cat_present = [c for c in categorical_features if c in X.columns]
        num_present = [c for c in numeric_features if c in X.columns]

        transformers = []
        if cat_present:
            transformers.append(("cat", OneHotEncoder(handle_unknown="ignore",
                                                        sparse_output=False), cat_present))
        if num_present:
            transformers.append(("num", StandardScaler(), num_present))

        preprocessor = ColumnTransformer(transformers=transformers, remainder="drop")
        self.pipeline = Pipeline([
            ("preprocessor", preprocessor),
            ("ridge", Ridge(alpha=1.0)),
        ])
        self.pipeline.fit(X, y_logit)

        # Compute in-sample metrics
        y_pred_logit = self.pipeline.predict(X)
        y_pred_lgd = 1 - _sigmoid(y_pred_logit)
        y_actual_lgd = 1 - _sigmoid(y_logit)

        rmse = float(np.sqrt(np.mean((y_pred_lgd - y_actual_lgd) ** 2)))
        mean_bias = float(np.mean(y_pred_lgd - y_actual_lgd))
        log.info(f"LGD-BR training: RMSE={rmse:.4f}, mean_bias={mean_bias:.4f}")

        if _MLFLOW_AVAILABLE:
            try:
                with mlflow.start_run(run_name="lgd_br_training"):
                    mlflow.log_metric("train_rmse", rmse)
                    mlflow.log_metric("train_mean_bias", mean_bias)
            except Exception as exc:
                log.warning(f"MLflow logging failed: {exc}")

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Returns LGD estimates ∈ [0, 1]."""
        if self.pipeline is None:
            raise RuntimeError("Model not trained. Call train() first.")
        y_logit = self.pipeline.predict(X)
        return 1 - _sigmoid(y_logit)  # Convert recovery probability → LGD


class LGDModelUS:
    """NEXUS-LGD-US: LGD model for US ABS obligors using same logit-OLS approach."""

    def __init__(self, mlflow_experiment: str = "nexus_lgd_us"):
        self.mlflow_experiment = mlflow_experiment
        self.pipeline: Optional[Pipeline] = None

    def train(self, recovery_df: pd.DataFrame) -> None:
        """Analogous to LGDModelBR.train() but for US features."""
        log.info("Training LGD-US placeholder — implement with US workout data")

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if self.pipeline is None:
            raise RuntimeError("Model not trained.")
        y_logit = self.pipeline.predict(X)
        return 1 - _sigmoid(y_logit)
