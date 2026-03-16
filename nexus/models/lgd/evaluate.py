"""Evaluation metrics for LGD models."""

from __future__ import annotations

import numpy as np
import pandas as pd


def evaluate_lgd_model(
    y_true: np.ndarray, y_pred: np.ndarray
) -> dict:
    """
    Evaluate LGD model predictions.

    Returns:
        rmse: Root mean squared error
        mae: Mean absolute error
        mean_bias: Systematic over/under-prediction
        corr: Pearson correlation between predicted and actual LGD
        r2: Coefficient of determination
    """
    residuals = y_pred - y_true
    rmse = float(np.sqrt(np.mean(residuals ** 2)))
    mae = float(np.mean(np.abs(residuals)))
    mean_bias = float(np.mean(residuals))

    corr = float(np.corrcoef(y_true, y_pred)[0, 1]) if len(y_true) > 1 else 0.0

    ss_res = np.sum(residuals ** 2)
    ss_tot = np.sum((y_true - y_true.mean()) ** 2)
    r2 = float(1 - ss_res / ss_tot) if ss_tot > 0 else 0.0

    return {
        "rmse": rmse,
        "mae": mae,
        "mean_bias": mean_bias,
        "correlation": corr,
        "r2": r2,
        "n_samples": len(y_true),
        "actual_mean_lgd": float(y_true.mean()),
        "predicted_mean_lgd": float(y_pred.mean()),
    }
