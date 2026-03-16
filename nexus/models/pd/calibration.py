"""Isotonic and Platt calibration wrappers for PD model outputs."""

from __future__ import annotations

import numpy as np
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression


class IsotonicCalibrator:
    """
    Isotonic regression calibrator for post-hoc probability calibration.
    Maps raw model scores to calibrated probabilities via isotonic (monotone) regression.
    """

    def __init__(self):
        self._calibrator = IsotonicRegression(out_of_bounds="clip")
        self._fitted = False

    def fit(self, raw_scores: np.ndarray, labels: np.ndarray) -> "IsotonicCalibrator":
        self._calibrator.fit(raw_scores, labels)
        self._fitted = True
        return self

    def predict(self, raw_scores: np.ndarray) -> np.ndarray:
        if not self._fitted:
            raise RuntimeError("IsotonicCalibrator must be fitted before calling predict()")
        return self._calibrator.predict(raw_scores)

    def calibration_error(
        self, raw_scores: np.ndarray, labels: np.ndarray, n_bins: int = 10
    ) -> float:
        """Expected Calibration Error (ECE) — mean |predicted - actual| per bin."""
        calibrated = self.predict(raw_scores)
        fraction_pos, mean_pred = calibration_curve(labels, calibrated, n_bins=n_bins)
        return float(np.mean(np.abs(fraction_pos - mean_pred)))


class PlattCalibrator:
    """
    Platt scaling: fit a logistic regression on raw scores to calibrate probabilities.
    Generally better than isotonic when training data is limited.
    """

    def __init__(self):
        self._lr = LogisticRegression(C=1.0)
        self._fitted = False

    def fit(self, raw_scores: np.ndarray, labels: np.ndarray) -> "PlattCalibrator":
        self._lr.fit(raw_scores.reshape(-1, 1), labels)
        self._fitted = True
        return self

    def predict(self, raw_scores: np.ndarray) -> np.ndarray:
        if not self._fitted:
            raise RuntimeError("PlattCalibrator must be fitted before calling predict()")
        return self._lr.predict_proba(raw_scores.reshape(-1, 1))[:, 1]

    def calibration_error(
        self, raw_scores: np.ndarray, labels: np.ndarray, n_bins: int = 10
    ) -> float:
        calibrated = self.predict(raw_scores)
        fraction_pos, mean_pred = calibration_curve(labels, calibrated, n_bins=n_bins)
        return float(np.mean(np.abs(fraction_pos - mean_pred)))


def get_calibrator(method: str = "isotonic"):
    """Factory: return the appropriate calibrator by name."""
    if method == "isotonic":
        return IsotonicCalibrator()
    if method == "platt":
        return PlattCalibrator()
    raise ValueError(f"Unknown calibration method: {method!r}. Choose 'isotonic' or 'platt'.")
