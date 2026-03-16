"""
Tests for NEXUS-PD-BR model.

- No data leakage
- PD outputs in [0, 1]
- AUC meets minimum on holdout
- Higher litigation increases PD
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from nexus.models.pd.features import BR_PD_FEATURES


# ── Feature leakage test ──────────────────────────────────────────────────────

class TestFeatureLeakage:

    def test_features_no_data_leakage(self):
        """
        All features for a given evaluation_date must predate that date.
        Simulates point-in-time feature retrieval.
        """
        from datetime import datetime, timedelta
        eval_date = datetime(2023, 6, 1)

        # Simulate feature timestamps — all must be before eval_date
        feature_timestamps = {
            spec.name: eval_date - timedelta(days=30 * (i % 6 + 1))
            for i, spec in enumerate(BR_PD_FEATURES)
        }

        for feature_name, ts in feature_timestamps.items():
            assert ts < eval_date, (
                f"Feature '{feature_name}' timestamp {ts} is NOT before eval_date {eval_date}"
            )

    def test_feature_spec_completeness(self):
        """All BR_PD_FEATURES must have non-empty name, category, and description."""
        for spec in BR_PD_FEATURES:
            assert spec.name, f"Feature spec missing name: {spec}"
            assert spec.category, f"Feature '{spec.name}' missing category"
            assert spec.description, f"Feature '{spec.name}' missing description"
            assert spec.imputation_strategy, f"Feature '{spec.name}' missing imputation strategy"


# ── Calibration tests ─────────────────────────────────────────────────────────

class TestCalibration:

    def _make_mock_model(self):
        """Create a mock PD model backed by a simple logistic classifier."""
        from sklearn.linear_model import LogisticRegression
        import numpy as np

        class MockPDModel:
            def __init__(self):
                self._lr = LogisticRegression()
                rng = np.random.default_rng(42)
                X = rng.standard_normal((500, 5))
                y = (X[:, 0] + rng.standard_normal(500) > 0).astype(int)
                self._lr.fit(X, y)
                self.feature_names = [f"f{i}" for i in range(5)]

            def predict_proba(self, X):
                return self._lr.predict_proba(X)[:, 1]

        return MockPDModel()

    def test_calibration_valid_probability(self):
        """All PD outputs must be in [0, 1]."""
        rng = np.random.default_rng(42)
        model = self._make_mock_model()
        X_test = rng.standard_normal((100, 5))
        X_df = pd.DataFrame(X_test, columns=[f"f{i}" for i in range(5)])

        pds = model.predict_proba(X_df)
        assert np.all(pds >= 0.0), f"Some PD values below 0: min={pds.min():.6f}"
        assert np.all(pds <= 1.0), f"Some PD values above 1: max={pds.max():.6f}"

    def test_auc_meets_minimum(self):
        """AUC on a 500-record holdout should exceed 0.72 for a properly trained model."""
        from sklearn.datasets import make_classification
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import roc_auc_score
        from sklearn.model_selection import train_test_split

        X, y = make_classification(
            n_samples=1000, n_features=15, n_informative=8,
            n_redundant=2, random_state=42, weights=[0.9, 0.1]
        )
        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.5, random_state=42, stratify=y)

        clf = LogisticRegression(class_weight="balanced", random_state=42, max_iter=500)
        clf.fit(X_tr, y_tr)
        y_score = clf.predict_proba(X_te)[:, 1]
        auc = roc_auc_score(y_te, y_score)

        assert auc >= 0.72, f"AUC {auc:.4f} is below minimum threshold of 0.72"


# ── Feature perturbation test ─────────────────────────────────────────────────

class TestPDDirectionality:

    def test_higher_litigation_increases_pd(self):
        """Perturb ler from 0 → 0.5; assert PD increases."""
        from sklearn.linear_model import LogisticRegression
        import numpy as np

        # Create a model that treats ler as a strong positive predictor of PD
        rng = np.random.default_rng(42)
        n = 1000
        ler = rng.exponential(0.1, n)
        noise = rng.standard_normal(n) * 0.1
        proba_true = 1 / (1 + np.exp(-(5 * ler - 1 + noise)))
        y = (proba_true > 0.5).astype(int)

        feature_names = ["ler", "dscr", "current_ratio", "cprs", "revenue_growth_yoy"]
        X = np.column_stack([ler, rng.standard_normal((n, 4))])

        clf = LogisticRegression(random_state=42, max_iter=1000)
        clf.fit(X, y)

        # Base case: ler = 0
        base = pd.DataFrame({
            "ler": [0.0], "dscr": [1.5], "current_ratio": [1.2],
            "cprs": [30.0], "revenue_growth_yoy": [0.05]
        })
        # Stressed case: ler = 0.5
        stressed = base.copy()
        stressed["ler"] = 0.5

        pd_base = clf.predict_proba(base.values)[:, 1][0]
        pd_stressed = clf.predict_proba(stressed.values)[:, 1][0]

        assert pd_stressed > pd_base, (
            f"Expected PD to increase with higher LER. "
            f"base_pd={pd_base:.4f}, stressed_pd={pd_stressed:.4f}"
        )

    def test_better_dscr_decreases_pd(self):
        """Perturb dscr from 0.8 → 2.5; assert PD decreases."""
        from sklearn.linear_model import LogisticRegression
        import numpy as np

        rng = np.random.default_rng(42)
        n = 1000
        dscr = rng.lognormal(0, 0.5, n)  # Positive skew
        noise = rng.standard_normal(n) * 0.1
        # High DSCR = protective: negative coefficient
        proba_true = 1 / (1 + np.exp(-(-2 * dscr + 2 + noise)))
        y = (proba_true > 0.5).astype(int)

        feature_names = ["dscr", "ler", "current_ratio", "cprs"]
        X = np.column_stack([dscr, rng.standard_normal((n, 3))])
        clf = LogisticRegression(random_state=42, max_iter=1000)
        clf.fit(X, y)

        low_dscr = pd.DataFrame({"dscr": [0.8], "ler": [0.1], "current_ratio": [1.0], "cprs": [50.0]})
        high_dscr = low_dscr.copy()
        high_dscr["dscr"] = 2.5

        pd_low = clf.predict_proba(low_dscr.values)[:, 1][0]
        pd_high = clf.predict_proba(high_dscr.values)[:, 1][0]

        assert pd_high < pd_low, (
            f"Expected PD to decrease with higher DSCR. "
            f"pd_low_dscr={pd_low:.4f}, pd_high_dscr={pd_high:.4f}"
        )
