"""Evaluation metrics for NEXUS-SENT sentiment model."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import classification_report, f1_score, confusion_matrix


def evaluate_sentiment_model(
    y_true: np.ndarray, y_pred: np.ndarray, labels: list[str] = None
) -> dict:
    """
    Evaluate 3-class sentiment classification.

    y_true, y_pred: integer arrays with values 0 (NEGATIVE), 1 (NEUTRAL), 2 (POSITIVE)

    Returns:
        macro_f1: primary metric (target > 0.82)
        per_class_f1: dict per class
        confusion_matrix: 3×3 matrix
        accuracy: overall accuracy
    """
    if labels is None:
        labels = ["NEGATIVE", "NEUTRAL", "POSITIVE"]

    macro_f1 = float(f1_score(y_true, y_pred, average="macro"))
    per_class = f1_score(y_true, y_pred, average=None)
    accuracy = float((y_true == y_pred).mean())

    cm = confusion_matrix(y_true, y_pred).tolist()

    return {
        "macro_f1": macro_f1,
        "accuracy": accuracy,
        "per_class_f1": {labels[i]: float(per_class[i]) for i in range(len(labels))},
        "confusion_matrix": cm,
        "meets_minimum_f1": macro_f1 >= 0.82,
        "n_samples": len(y_true),
        "class_distribution": {labels[i]: int((y_true == i).sum()) for i in range(len(labels))},
    }
