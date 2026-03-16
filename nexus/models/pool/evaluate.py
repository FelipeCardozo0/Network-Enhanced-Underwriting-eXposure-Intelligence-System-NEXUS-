"""Evaluation metrics for NEXUS-POOL forecast model."""

from __future__ import annotations

import numpy as np


def evaluate_pool_model(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    early_warning_threshold: float = 0.07,
    target_threshold: float = 0.10,
) -> dict:
    """
    Evaluate pool inadimplência forecast model.

    y_true: (n_samples, horizon)
    y_pred: (n_samples, horizon)

    Key metric: early_warning_recall_10pct
    = % of cases where actual inadimplência exceeded 10% in next 3 months
      that were predicted > 7% by the model.
    """
    if y_true.ndim == 1:
        y_true = y_true.reshape(-1, 1)
    if y_pred.ndim == 1:
        y_pred = y_pred.reshape(-1, 1)

    residuals = y_pred - y_true
    mae = float(np.mean(np.abs(residuals)))
    rmse = float(np.sqrt(np.mean(residuals ** 2)))

    # Early warning recall
    # A "true event" = actual max inadimplência > target_threshold in any forecast month
    true_events = (y_true.max(axis=1) > target_threshold)
    # Model fires warning = predicted max > early_warning_threshold in any forecast month
    model_warnings = (y_pred.max(axis=1) > early_warning_threshold)

    n_true_events = true_events.sum()
    if n_true_events > 0:
        early_warning_recall = float((true_events & model_warnings).sum() / n_true_events)
    else:
        early_warning_recall = float("nan")

    precision_denom = model_warnings.sum()
    early_warning_precision = (
        float((true_events & model_warnings).sum() / precision_denom)
        if precision_denom > 0 else float("nan")
    )

    return {
        "mae": mae,
        "rmse": rmse,
        "early_warning_recall_10pct": early_warning_recall,
        "early_warning_precision": early_warning_precision,
        "n_samples": len(y_true),
        "n_true_events": int(n_true_events),
        "n_model_warnings": int(model_warnings.sum()),
        "mean_actual_inadimpl": float(y_true.mean()),
        "mean_predicted_inadimpl": float(y_pred.mean()),
    }
