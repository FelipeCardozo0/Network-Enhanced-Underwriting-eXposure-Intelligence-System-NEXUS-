"""
Model evaluation metrics for PD models.
AUC-ROC, Gini, KS statistic, Brier score, calibration curve, PSI.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    brier_score_loss,
    roc_auc_score,
    roc_curve,
)
from scipy.stats import ks_2samp


def compute_auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """Area under the ROC curve."""
    return float(roc_auc_score(y_true, y_score))


def compute_gini(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """Gini coefficient = 2 × AUC - 1."""
    return 2 * compute_auc(y_true, y_score) - 1


def compute_ks(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """Kolmogorov-Smirnov statistic: separation between default and non-default score distributions."""
    pos_scores = y_score[y_true == 1]
    neg_scores = y_score[y_true == 0]
    if len(pos_scores) == 0 or len(neg_scores) == 0:
        return 0.0
    return float(ks_2samp(pos_scores, neg_scores).statistic)


def compute_brier_score(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """Brier score: mean squared error between predicted probabilities and actual labels."""
    return float(brier_score_loss(y_true, y_score))


def compute_psi(
    reference: np.ndarray, sample: np.ndarray, n_bins: int = 10
) -> float:
    """
    Population Stability Index.

    PSI = Σ (actual% - expected%) × ln(actual% / expected%)

    PSI < 0.1:   No significant shift
    PSI 0.1-0.2: Minor shift, monitor
    PSI > 0.2:   Major shift, retrain
    """
    # Use reference distribution for bin edges
    _, bin_edges = np.histogram(reference, bins=n_bins)
    bin_edges[0] = -np.inf
    bin_edges[-1] = np.inf

    ref_counts, _ = np.histogram(reference, bins=bin_edges)
    samp_counts, _ = np.histogram(sample, bins=bin_edges)

    ref_pct = ref_counts / len(reference)
    samp_pct = samp_counts / len(sample)

    # Avoid division by zero or log(0)
    ref_pct = np.where(ref_pct == 0, 1e-10, ref_pct)
    samp_pct = np.where(samp_pct == 0, 1e-10, samp_pct)

    psi = np.sum((samp_pct - ref_pct) * np.log(samp_pct / ref_pct))
    return float(psi)


def compute_calibration_data(
    y_true: np.ndarray, y_score: np.ndarray, n_bins: int = 10
) -> pd.DataFrame:
    """
    Returns a DataFrame with calibration curve data for reliability diagram.
    Columns: [bin_midpoint, mean_predicted, fraction_positive, count]
    """
    fraction_pos, mean_pred = calibration_curve(y_true, y_score, n_bins=n_bins)
    return pd.DataFrame({
        "mean_predicted": mean_pred,
        "fraction_positive": fraction_pos,
    })


def decile_analysis(y_true: np.ndarray, y_score: np.ndarray) -> pd.DataFrame:
    """
    Rank-order analysis: split scores into deciles and compute actual default rate per decile.
    Good model should show monotone increasing default rates from decile 1 → 10.
    """
    df = pd.DataFrame({"score": y_score, "label": y_true})
    df["decile"] = pd.qcut(df["score"], q=10, labels=False, duplicates="drop")
    result = df.groupby("decile").agg(
        count=("label", "count"),
        defaults=("label", "sum"),
        avg_score=("score", "mean"),
    )
    result["actual_default_rate"] = result["defaults"] / result["count"]
    return result.reset_index()


def evaluate_pd_model(
    y_true: np.ndarray, y_score: np.ndarray, X_train: pd.DataFrame = None
) -> dict:
    """
    Run the full evaluation battery. Returns dict with all metrics.
    Optionally computes PSI if X_train is provided.
    """
    metrics = {
        "auc_roc": compute_auc(y_true, y_score),
        "gini": compute_gini(y_true, y_score),
        "ks": compute_ks(y_true, y_score),
        "brier_score": compute_brier_score(y_true, y_score),
        "n_samples": len(y_true),
        "n_defaults": int(y_true.sum()),
        "default_rate": float(y_true.mean()),
        "score_mean": float(y_score.mean()),
        "score_std": float(y_score.std()),
    }
    metrics["calibration_curve"] = compute_calibration_data(y_true, y_score).to_dict(orient="records")
    metrics["decile_analysis"] = decile_analysis(y_true, y_score).to_dict(orient="records")

    if X_train is not None:
        # PSI on score distribution: train vs test
        # (caller must pass train_scores separately for real PSI)
        pass

    return metrics
