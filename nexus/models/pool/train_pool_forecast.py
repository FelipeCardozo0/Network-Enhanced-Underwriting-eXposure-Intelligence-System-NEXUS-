"""
NEXUS-POOL: LSTM + XGBoost ensemble for FIDC pool inadimplência forecasting.

Training data:
- CVM FUNDOS.NET informe mensal (all publicly available FIDCs, 2010–present)
- ~150 active funds × ~120 months = ~18,000 pool-month observations
- BCB macro series (SELIC, CDI, unemployment, sector default rates)

Ensemble weights (chosen by validation set performance):
- Final = 0.6 × LSTM + 0.4 × XGBoost
"""

from __future__ import annotations

import logging
from typing import Optional

import numpy as np
import pandas as pd

try:
    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader, TensorDataset
    _TORCH_AVAILABLE = True
except ImportError:
    _TORCH_AVAILABLE = False

try:
    import xgboost as xgb
    _XGB_AVAILABLE = True
except ImportError:
    _XGB_AVAILABLE = False

try:
    import mlflow
    _MLFLOW_AVAILABLE = True
except ImportError:
    _MLFLOW_AVAILABLE = False

from nexus.models.pool.features import POOL_FEATURES, N_FEATURES, SEQUENCE_LENGTH, FORECAST_HORIZON
from nexus.models.pool.evaluate import evaluate_pool_model

log = logging.getLogger(__name__)


class PoolForecastEnsemble:
    """
    Ensemble of LSTM (sequence model) + XGBoost (tabular model) for
    FIDC pool inadimplência forecasting.
    """

    LSTM_WEIGHT = 0.6
    XGB_WEIGHT = 0.4

    def __init__(
        self,
        lstm_weight: float = 0.6,
        xgb_weight: float = 0.4,
        mlflow_experiment: str = "nexus_pool",
    ):
        self.lstm_weight = lstm_weight
        self.xgb_weight = xgb_weight
        self.mlflow_experiment = mlflow_experiment
        self.lstm_model = None
        self.xgb_model = None
        self._feature_means: Optional[np.ndarray] = None
        self._feature_stds: Optional[np.ndarray] = None

    def prepare_sequences(
        self,
        pool_df: pd.DataFrame,
        seq_length: int = SEQUENCE_LENGTH,
        horizon: int = FORECAST_HORIZON,
    ) -> tuple[np.ndarray, np.ndarray]:
        """
        pool_df: rows are monthly pool snapshots sorted by (cnpj_fundo, competencia).
        Columns: POOL_FEATURES + ['cnpj_fundo', 'competencia']

        Returns:
            X_seq: (n_samples, seq_length, n_features) — for LSTM
            y: (n_samples, horizon) — inadimplência for next 3 months
        """
        X_list, y_list = [], []

        feature_cols = [c for c in POOL_FEATURES if c in pool_df.columns]

        for cnpj, group in pool_df.sort_values("competencia").groupby("cnpj_fundo"):
            arr = group[feature_cols].fillna(0).values.astype(np.float32)
            inadimpl = group["inadimplencia_90d"].fillna(0).values.astype(np.float32)

            for i in range(len(arr) - seq_length - horizon + 1):
                X_list.append(arr[i: i + seq_length])
                y_list.append(inadimpl[i + seq_length: i + seq_length + horizon])

        if not X_list:
            return np.zeros((0, seq_length, len(feature_cols))), np.zeros((0, horizon))

        X_seq = np.array(X_list)
        y = np.array(y_list)

        # Normalize
        self._feature_means = X_seq.mean(axis=(0, 1))
        self._feature_stds = X_seq.std(axis=(0, 1)) + 1e-8
        X_seq = (X_seq - self._feature_means) / self._feature_stds

        return X_seq, y

    def _prepare_tabular(self, X_seq: np.ndarray) -> np.ndarray:
        """Flatten last N timesteps for XGBoost (take last 6 months as features)."""
        return X_seq[:, -6:, :].reshape(len(X_seq), -1)

    def train(
        self,
        pool_df: pd.DataFrame,
        val_pool_df: Optional[pd.DataFrame] = None,
        lstm_epochs: int = 100,
        lstm_lr: float = 1e-3,
        batch_size: int = 64,
    ) -> dict:
        """
        Full training pipeline. Returns training metrics.
        """
        X_seq, y = self.prepare_sequences(pool_df)
        if len(X_seq) == 0:
            log.warning("No training sequences found. Check pool_df structure.")
            return {"error": "no_sequences"}

        log.info(f"Pool Forecast training: {len(X_seq)} sequences")

        # Split 80/20
        split = int(0.8 * len(X_seq))
        X_tr, X_va = X_seq[:split], X_seq[split:]
        y_tr, y_va = y[:split], y[split:]

        metrics = {}

        # ── LSTM training ──────────────────────────────────────────────────────
        if _TORCH_AVAILABLE:
            from nexus.models.pool.lstm_model import PoolInadimplenciaLSTM
            n_features = X_seq.shape[2]
            lstm = PoolInadimplenciaLSTM(
                input_size=n_features,
                hidden_size=128,
                num_layers=2,
                dropout=0.2,
                output_horizon=FORECAST_HORIZON,
            )
            optimizer = torch.optim.Adam(lstm.parameters(), lr=lstm_lr)
            criterion = nn.MSELoss()

            X_tr_t = torch.FloatTensor(X_tr)
            y_tr_t = torch.FloatTensor(y_tr)
            X_va_t = torch.FloatTensor(X_va)
            y_va_t = torch.FloatTensor(y_va)

            dataset = TensorDataset(X_tr_t, y_tr_t)
            loader = DataLoader(dataset, batch_size=batch_size, shuffle=True)

            best_val_loss = float("inf")
            patience = 10
            patience_counter = 0

            for epoch in range(lstm_epochs):
                lstm.train()
                for xb, yb in loader:
                    optimizer.zero_grad()
                    pred = lstm(xb)
                    loss = criterion(pred, yb)
                    loss.backward()
                    nn.utils.clip_grad_norm_(lstm.parameters(), 1.0)
                    optimizer.step()

                lstm.eval()
                with torch.no_grad():
                    val_pred = lstm(X_va_t)
                    val_loss = criterion(val_pred, y_va_t).item()

                if val_loss < best_val_loss:
                    best_val_loss = val_loss
                    patience_counter = 0
                    best_lstm_state = {k: v.clone() for k, v in lstm.state_dict().items()}
                else:
                    patience_counter += 1
                    if patience_counter >= patience:
                        log.info(f"LSTM early stopping at epoch {epoch}")
                        break

            lstm.load_state_dict(best_lstm_state)
            self.lstm_model = lstm
            metrics["lstm_best_val_mse"] = best_val_loss
        else:
            log.warning("PyTorch not available; LSTM model not trained")

        # ── XGBoost training ───────────────────────────────────────────────────
        if _XGB_AVAILABLE:
            X_tab_tr = self._prepare_tabular(X_tr)
            X_tab_va = self._prepare_tabular(X_va)
            y_tr_first = y_tr[:, 0]   # Train on t+1 prediction for simplicity
            y_va_first = y_va[:, 0]

            self.xgb_model = xgb.XGBRegressor(
                n_estimators=500,
                max_depth=5,
                learning_rate=0.05,
                subsample=0.8,
                colsample_bytree=0.8,
                early_stopping_rounds=50,
                verbosity=0,
                random_state=42,
            )
            self.xgb_model.fit(
                X_tab_tr, y_tr_first,
                eval_set=[(X_tab_va, y_va_first)],
                verbose=False,
            )
            metrics["xgb_val_rmse"] = float(np.sqrt(
                np.mean((self.xgb_model.predict(X_tab_va) - y_va_first) ** 2)
            ))
        else:
            log.warning("XGBoost not available; XGBoost model not trained")

        # Evaluate ensemble on validation set
        if self.lstm_model is not None and self.xgb_model is not None:
            ensemble_pred = self._ensemble_predict(X_va, X_va)
            val_metrics = evaluate_pool_model(y_va, ensemble_pred)
            metrics.update(val_metrics)

        if _MLFLOW_AVAILABLE:
            try:
                with mlflow.start_run(run_name="pool_forecast_training"):
                    for k, v in metrics.items():
                        if isinstance(v, (int, float)):
                            mlflow.log_metric(k, float(v))
            except Exception as exc:
                log.warning(f"MLflow logging failed: {exc}")

        return metrics

    def predict(self, pool_df: pd.DataFrame) -> np.ndarray:
        """
        Generate 3-month ahead inadimplência forecasts.
        Returns array of shape (n_pools, 3).
        """
        X_seq, _ = self.prepare_sequences(pool_df)
        if len(X_seq) == 0:
            return np.array([])
        return self._ensemble_predict(X_seq, X_seq)

    def _ensemble_predict(
        self, X_seq_lstm: np.ndarray, X_seq_xgb: np.ndarray
    ) -> np.ndarray:
        preds = np.zeros((len(X_seq_lstm), FORECAST_HORIZON))

        if self.lstm_model is not None and _TORCH_AVAILABLE:
            t = torch.FloatTensor(X_seq_lstm)
            lstm_pred = self.lstm_model.predict_numpy(t).numpy()
            preds += self.lstm_weight * lstm_pred

        if self.xgb_model is not None and _XGB_AVAILABLE:
            X_tab = self._prepare_tabular(X_seq_xgb)
            xgb_pred_t1 = self.xgb_model.predict(X_tab).reshape(-1, 1)
            # Repeat t+1 prediction for all horizons (simplified; production would use multi-output XGB)
            xgb_pred_full = np.repeat(xgb_pred_t1, FORECAST_HORIZON, axis=1)
            preds += self.xgb_weight * xgb_pred_full

        return preds
