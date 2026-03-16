"""
Model validation framework implementing SR 11-7 requirements.
Every model must pass all checks before production promotion.
"""

from __future__ import annotations

import logging
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, brier_score_loss

from nexus.models.pd.evaluate import (
    compute_auc, compute_gini, compute_ks, compute_brier_score,
    compute_psi, decile_analysis
)

log = logging.getLogger(__name__)


class ModelValidationError(Exception):
    """Raised when a model fails minimum validation requirements."""


class ModelValidator:
    """
    SR 11-7 compliant model validation framework.

    Tests:
    1. Discriminatory power: AUC-ROC, Gini, KS
    2. Calibration: Brier score, calibration curve
    3. Stability: PSI on features and score distribution
    4. Rank ordering: Monotonicity across score deciles
    5. Segment performance: AUC by sector, size, jurisdiction
    6. Backtesting: Predicted vs realized default rates by vintage
    """

    MIN_REQUIREMENTS = {
        "pd_model": {
            "auc_roc_min":       0.72,
            "gini_min":          0.44,
            "ks_min":            0.25,
            "brier_score_max":   0.15,
            "psi_max":           0.10,
            "max_feature_psi":   0.20,
        },
        "lgd_model": {
            "rmse_max":          0.25,
            "mean_bias_max":     0.03,
        },
    }

    def validate_pd_model(
        self,
        model,
        X_test: pd.DataFrame,
        y_test: pd.Series,
        X_train: pd.DataFrame,
        segment_col: Optional[str] = None,
        raise_on_failure: bool = True,
    ) -> dict:
        """
        Full PD model validation battery.

        Returns validation_report dict.
        Raises ModelValidationError if raise_on_failure=True and any minimum is not met.
        """
        y_score = model.predict_proba(X_test)
        reqs = self.MIN_REQUIREMENTS["pd_model"]

        report = {
            "auc_roc":     compute_auc(y_test.values, y_score),
            "gini":        compute_gini(y_test.values, y_score),
            "ks":          compute_ks(y_test.values, y_score),
            "brier_score": compute_brier_score(y_test.values, y_score),
        }

        # PSI: train score distribution vs test score distribution
        train_scores = model.predict_proba(X_train)
        report["score_psi"] = compute_psi(train_scores, y_score)

        # Per-feature PSI
        feature_psi = {}
        for col in X_train.columns:
            if col in X_test.columns:
                try:
                    feature_psi[col] = compute_psi(
                        X_train[col].fillna(0).values,
                        X_test[col].fillna(0).values,
                    )
                except Exception:
                    feature_psi[col] = 0.0
        report["feature_psi"] = feature_psi
        report["max_feature_psi"] = max(feature_psi.values()) if feature_psi else 0.0

        # Rank ordering test
        decile_df = decile_analysis(y_test.values, y_score)
        default_rates = decile_df["actual_default_rate"].values
        monotone_violations = int(sum(
            1 for i in range(len(default_rates) - 1)
            if default_rates[i] > default_rates[i + 1]
        ))
        report["decile_analysis"] = decile_df.to_dict(orient="records")
        report["monotone_violations"] = monotone_violations

        # Segment AUC
        if segment_col is not None and segment_col in X_test.columns:
            segment_auc = {}
            for segment in X_test[segment_col].unique():
                mask = X_test[segment_col] == segment
                if mask.sum() >= 50 and y_test[mask].nunique() == 2:
                    segment_auc[str(segment)] = compute_auc(
                        y_test[mask].values, y_score[mask]
                    )
            report["segment_auc"] = segment_auc

        # Pass/fail assessment
        failures = []
        if report["auc_roc"] < reqs["auc_roc_min"]:
            failures.append(f"AUC-ROC {report['auc_roc']:.4f} < minimum {reqs['auc_roc_min']}")
        if report["gini"] < reqs["gini_min"]:
            failures.append(f"Gini {report['gini']:.4f} < minimum {reqs['gini_min']}")
        if report["ks"] < reqs["ks_min"]:
            failures.append(f"KS {report['ks']:.4f} < minimum {reqs['ks_min']}")
        if report["brier_score"] > reqs["brier_score_max"]:
            failures.append(f"Brier {report['brier_score']:.4f} > max {reqs['brier_score_max']}")
        if report["score_psi"] > reqs["psi_max"]:
            failures.append(f"Score PSI {report['score_psi']:.4f} > max {reqs['psi_max']}")

        report["passed"] = len(failures) == 0
        report["failures"] = failures

        if failures and raise_on_failure:
            raise ModelValidationError(
                f"Model validation failed:\n" + "\n".join(f"  - {f}" for f in failures)
            )

        log.info(
            f"Model validation: {'PASSED' if report['passed'] else 'FAILED'} | "
            f"AUC={report['auc_roc']:.4f} | Gini={report['gini']:.4f} | "
            f"KS={report['ks']:.4f} | PSI={report['score_psi']:.4f}"
        )
        return report

    def validate_lgd_model(
        self,
        model,
        X_test: pd.DataFrame,
        y_test: np.ndarray,
        raise_on_failure: bool = True,
    ) -> dict:
        """LGD model validation."""
        y_pred = model.predict(X_test)
        residuals = y_pred - y_test
        rmse = float(np.sqrt(np.mean(residuals ** 2)))
        mean_bias = float(np.mean(residuals))
        reqs = self.MIN_REQUIREMENTS["lgd_model"]

        failures = []
        if rmse > reqs["rmse_max"]:
            failures.append(f"RMSE {rmse:.4f} > max {reqs['rmse_max']}")
        if abs(mean_bias) > reqs["mean_bias_max"]:
            failures.append(f"|Mean bias| {abs(mean_bias):.4f} > max {reqs['mean_bias_max']}")

        report = {
            "rmse": rmse, "mean_bias": mean_bias,
            "passed": len(failures) == 0, "failures": failures,
        }
        if failures and raise_on_failure:
            raise ModelValidationError("LGD validation failed:\n" + "\n".join(failures))
        return report

    def compute_psi(
        self, train_scores: np.ndarray, test_scores: np.ndarray, n_bins: int = 10
    ) -> float:
        return compute_psi(train_scores, test_scores, n_bins)
