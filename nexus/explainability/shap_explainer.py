"""
NexusSHAPExplainer: Unified SHAP explainability for all NEXUS credit models.

Produces three outputs per prediction:
1. Feature importance ranking with SHAP values
2. Directional narrative (feature X increased/decreased PD by Y bps)
3. Adverse action notice (top 5 negative factors in plain language)
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Literal, Optional

try:
    import shap
    _SHAP_AVAILABLE = True
except ImportError:
    _SHAP_AVAILABLE = False


class NexusSHAPExplainer:
    """Unified SHAP explainer for all NEXUS credit models."""

    def __init__(
        self,
        model,
        model_type: Literal["lgbm", "xgboost", "linear", "nn"],
        background_data: Optional[pd.DataFrame] = None,
    ):
        if not _SHAP_AVAILABLE:
            raise ImportError("shap is required: pip install shap")

        self.model_type = model_type
        self._model = model

        if model_type in ("lgbm", "xgboost"):
            self.explainer = shap.TreeExplainer(model)
        elif model_type == "linear":
            if background_data is not None:
                masker = shap.maskers.Independent(background_data, max_samples=100)
                self.explainer = shap.LinearExplainer(model, masker=masker)
            else:
                self.explainer = shap.LinearExplainer(model, feature_perturbation="interventional")
        elif model_type == "nn":
            if background_data is None:
                raise ValueError("background_data is required for neural network explainers")
            self.explainer = shap.DeepExplainer(model, background_data.values)
        else:
            raise ValueError(f"Unknown model_type: {model_type!r}")

    def explain_single(
        self, X_row: pd.Series, feature_names: list[str]
    ) -> dict:
        """
        Explain a single prediction.

        Returns:
        {
            "base_value": float,
            "predicted_value": float,
            "shap_values": dict[str, float],
            "top_positive_features": list[dict],  # features increasing PD
            "top_negative_features": list[dict],  # features decreasing PD
            "waterfall_data": list[dict],           # top 15 contributions
        }
        """
        X_2d = X_row.values.reshape(1, -1)
        sv = self.explainer.shap_values(X_2d)

        # Handle tree explainers that return list (one per class)
        if isinstance(sv, list):
            sv = sv[1]   # Positive class
        sv = sv.flatten()

        # Expected value (base value)
        expected = self.explainer.expected_value
        if isinstance(expected, list):
            expected = expected[1]
        base_value = float(expected)

        feature_contributions = {
            fn: float(s) for fn, s in zip(feature_names, sv)
        }
        sorted_contributions = sorted(
            feature_contributions.items(), key=lambda x: abs(x[1]), reverse=True
        )

        predicted_value = float(base_value + sum(sv))

        return {
            "base_value": base_value,
            "predicted_value": predicted_value,
            "shap_values": feature_contributions,
            "top_positive_features": [
                {
                    "feature": k,
                    "shap": float(v),
                    "feature_value": float(X_row.get(k, 0.0)) if hasattr(X_row, "get") else 0.0,
                }
                for k, v in sorted_contributions if v > 0
            ],
            "top_negative_features": [
                {
                    "feature": k,
                    "shap": float(v),
                    "feature_value": float(X_row.get(k, 0.0)) if hasattr(X_row, "get") else 0.0,
                }
                for k, v in sorted_contributions if v < 0
            ],
            "waterfall_data": [
                {
                    "feature": k,
                    "shap": float(v),
                    "feature_value": float(X_row.get(k, 0.0)) if hasattr(X_row, "get") else 0.0,
                }
                for k, v in sorted_contributions[:15]
            ],
        }

    def explain_batch(
        self,
        X: pd.DataFrame,
        feature_names: list[str],
    ) -> list[dict]:
        """Explain multiple predictions. Returns list of explanation dicts."""
        sv = self.explainer.shap_values(X)
        if isinstance(sv, list):
            sv = sv[1]

        expected = self.explainer.expected_value
        if isinstance(expected, list):
            expected = expected[1]

        results = []
        for i in range(len(X)):
            row_sv = sv[i]
            feature_contributions = dict(zip(feature_names, row_sv.tolist()))
            sorted_contribs = sorted(
                feature_contributions.items(), key=lambda x: abs(x[1]), reverse=True
            )
            results.append({
                "base_value": float(expected),
                "predicted_value": float(expected + row_sv.sum()),
                "shap_values": feature_contributions,
                "top_positive_features": [
                    {"feature": k, "shap": float(v), "feature_value": float(X.iloc[i].get(k, 0))}
                    for k, v in sorted_contribs if v > 0
                ][:10],
                "top_negative_features": [
                    {"feature": k, "shap": float(v), "feature_value": float(X.iloc[i].get(k, 0))}
                    for k, v in sorted_contribs if v < 0
                ][:10],
                "waterfall_data": [
                    {"feature": k, "shap": float(v), "feature_value": float(X.iloc[i].get(k, 0))}
                    for k, v in sorted_contribs[:15]
                ],
            })
        return results

    def compute_global_importance(
        self, X: pd.DataFrame, feature_names: list[str]
    ) -> pd.DataFrame:
        """Compute global feature importance as mean |SHAP| across dataset."""
        sv = self.explainer.shap_values(X)
        if isinstance(sv, list):
            sv = sv[1]
        mean_abs = np.abs(sv).mean(axis=0)
        return (
            pd.DataFrame({"feature": feature_names, "mean_abs_shap": mean_abs})
            .sort_values("mean_abs_shap", ascending=False)
            .reset_index(drop=True)
        )
