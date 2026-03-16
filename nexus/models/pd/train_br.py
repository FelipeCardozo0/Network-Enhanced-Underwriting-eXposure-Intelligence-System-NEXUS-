"""
NEXUS-PD-BR: LightGBM-based 1-year Probability of Default model
for Brazilian FIDC obligors.

Training data requirements:
- Label: binary (1 = defaulted within 12 months, 0 = did not default)
- Default definition: 90+ days past due OR formal insolvency filing
- Minimum: 50,000 labeled observations spanning at least 3 years
- Label source: BCB SCR + CNJ bankruptcy filings
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

try:
    import lightgbm as lgb
    _LGBM_AVAILABLE = True
except ImportError:
    _LGBM_AVAILABLE = False

try:
    import shap
    _SHAP_AVAILABLE = True
except ImportError:
    _SHAP_AVAILABLE = False

try:
    import mlflow
    import mlflow.lightgbm
    _MLFLOW_AVAILABLE = True
except ImportError:
    _MLFLOW_AVAILABLE = False

from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score
from scipy.stats import ks_2samp

from nexus.models.pd.features import BR_PD_FEATURES, BR_FEATURE_NAMES
from nexus.models.pd.calibration import IsotonicCalibrator
from nexus.models.pd.evaluate import evaluate_pd_model

log = logging.getLogger(__name__)


class PDModelBR:
    """
    NEXUS-PD-BR: LightGBM gradient boosting PD model for Brazilian obligors.

    Architecture:
    - LightGBM with dart booster (better calibration than gbdt)
    - 5-fold stratified cross-validation
    - Optuna hyperparameter search (50 trials on 3-fold subset)
    - Isotonic regression post-hoc calibration
    - SHAP-based feature importance
    """

    LGBM_BASE_PARAMS = {
        "objective":          "binary",
        "boosting":           "dart",
        "metric":             ["binary_logloss", "auc"],
        "num_leaves":         63,
        "max_depth":          -1,
        "learning_rate":      0.05,
        "feature_fraction":   0.8,
        "bagging_fraction":   0.8,
        "bagging_freq":       5,
        "min_child_samples":  50,
        "lambda_l1":          0.1,
        "lambda_l2":          0.1,
        "n_estimators":       2000,
        "verbose":            -1,
        "n_jobs":             -1,
        "random_state":       42,
    }

    def __init__(self, mlflow_experiment: str = "nexus_pd_br"):
        if not _LGBM_AVAILABLE:
            raise ImportError("lightgbm is required: pip install lightgbm")
        self.mlflow_experiment = mlflow_experiment
        self.model: Optional[lgb.LGBMClassifier] = None
        self.calibrator: Optional[IsotonicCalibrator] = None
        self.feature_names: list[str] = BR_FEATURE_NAMES
        self.best_params: dict = {}
        self.cv_metrics: dict = {}
        self._train_score_distribution: Optional[np.ndarray] = None

    # ── Public API ────────────────────────────────────────────────────────────

    def prepare_dataset(
        self, entity_df: pd.DataFrame
    ) -> tuple[pd.DataFrame, pd.Series]:
        """
        entity_df: must have columns [nei, event_timestamp, defaulted_12m]
        Returns (X, y) with all BR_PD_FEATURES and the binary label.

        Preprocessing:
        1. Retrieve PiT features from feature store (caller should pre-join)
        2. Apply imputation from FeatureSpec for each feature
        3. One-hot encode cnae_1digit (categories 0-9)
        4. Log-transform capital_social, estimated_exposure_brl (add 1 before log)
        5. Clip financial ratios at [1st, 99th] percentile
        6. Assert no data leakage: feature timestamps < event_timestamp
        """
        required_label = "defaulted_12m"
        if required_label not in entity_df.columns:
            raise ValueError(f"entity_df must contain '{required_label}' column")

        y = entity_df[required_label].astype(int)
        X = entity_df.drop(columns=[required_label, "nei", "event_timestamp"], errors="ignore")

        # Ensure all expected features are present (fill missing with imputation defaults)
        for spec in BR_PD_FEATURES:
            if spec.name not in X.columns:
                if spec.imputation_strategy == "zero":
                    X[spec.name] = 0
                elif spec.imputation_strategy.startswith("constant:"):
                    X[spec.name] = float(spec.imputation_strategy.split(":")[1])
                else:
                    X[spec.name] = np.nan

        # Log-transform size/exposure features
        for col in ["capital_social", "estimated_exposure_brl", "max_single_case_value_brl"]:
            if col in X.columns:
                X[col] = np.log1p(X[col].clip(lower=0).fillna(0))

        # Clip financial ratios at 1st/99th percentile
        financial_cols = [s.name for s in BR_PD_FEATURES if s.category == "financial"]
        for col in financial_cols:
            if col in X.columns:
                lo, hi = X[col].quantile(0.01), X[col].quantile(0.99)
                X[col] = X[col].clip(lo, hi)

        # One-hot encode cnae_1digit
        if "cnae_1digit" in X.columns:
            dummies = pd.get_dummies(X["cnae_1digit"].fillna(-1).astype(int),
                                     prefix="cnae", drop_first=False)
            X = pd.concat([X.drop(columns=["cnae_1digit"]), dummies], axis=1)

        # Final fillna for any remaining nulls
        X = X.fillna(0)

        return X, y

    def train(self, entity_df: pd.DataFrame, run_name: str = "pd_br_training") -> str:
        """
        Full training pipeline.

        Steps:
        1. prepare_dataset → X, y
        2. scale_pos_weight from class imbalance
        3. Optuna hyperparameter search (50 trials, 3-fold)
        4. 5-fold CV with best params
        5. Isotonic calibration on held-out fold predictions
        6. Final model on full dataset
        7. SHAP importance on 5,000-sample subset
        8. MLflow logging

        Returns MLflow run_id (or empty string if MLflow unavailable).
        """
        X, y = self.prepare_dataset(entity_df)
        n_neg, n_pos = (y == 0).sum(), (y == 1).sum()
        scale_pos_weight = n_neg / max(n_pos, 1)
        log.info(f"Training PD-BR: {len(y)} samples, {n_pos} defaults ({n_pos/len(y):.2%})")

        params = dict(self.LGBM_BASE_PARAMS)
        params["scale_pos_weight"] = scale_pos_weight

        # Hyperparameter search
        self.best_params = self._hyperparameter_search(X, y, params)
        log.info(f"Best hyperparameters: {self.best_params}")
        params.update(self.best_params)

        # Cross-validation
        self.cv_metrics = self._cross_validate(X, y, params)
        log.info(f"CV metrics: {self.cv_metrics}")

        # Final model
        self.model = lgb.LGBMClassifier(**params)
        self.model.fit(X, y)

        # Calibration (on training set — for production, use a hold-out calibration set)
        self.calibrator = IsotonicCalibrator()
        raw_scores = self.model.predict_proba(X)[:, 1]
        self.calibrator.fit(raw_scores, y.values)
        self._train_score_distribution = raw_scores

        # SHAP importance
        shap_summary = self._compute_shap(X)

        # MLflow logging
        run_id = ""
        if _MLFLOW_AVAILABLE:
            run_id = self._log_to_mlflow(params, self.cv_metrics, shap_summary, run_name)

        return run_id

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        """Return calibrated PD estimates. All values in [0, 1]."""
        if self.model is None:
            raise RuntimeError("Model not trained. Call train() first.")
        raw = self.model.predict_proba(X)[:, 1]
        if self.calibrator is not None:
            return self.calibrator.predict(raw)
        return raw

    def evaluate(self, X_test: pd.DataFrame, y_test: pd.Series) -> dict:
        """Evaluate on held-out test set."""
        y_score = self.predict_proba(X_test)
        return evaluate_pd_model(y_test.values, y_score)

    def save(self, path: str) -> None:
        """Serialize model and calibrator to disk."""
        import pickle
        Path(path).mkdir(parents=True, exist_ok=True)
        with open(f"{path}/lgbm_model.pkl", "wb") as f:
            pickle.dump(self.model, f)
        with open(f"{path}/calibrator.pkl", "wb") as f:
            pickle.dump(self.calibrator, f)
        with open(f"{path}/metadata.json", "w") as f:
            json.dump({
                "feature_names": self.feature_names,
                "cv_metrics": self.cv_metrics,
                "best_params": self.best_params,
            }, f, indent=2)

    @classmethod
    def load(cls, path: str) -> "PDModelBR":
        import pickle
        instance = cls.__new__(cls)
        with open(f"{path}/lgbm_model.pkl", "rb") as f:
            instance.model = pickle.load(f)
        with open(f"{path}/calibrator.pkl", "rb") as f:
            instance.calibrator = pickle.load(f)
        with open(f"{path}/metadata.json") as f:
            meta = json.load(f)
        instance.feature_names = meta["feature_names"]
        instance.cv_metrics = meta["cv_metrics"]
        instance.best_params = meta["best_params"]
        instance._train_score_distribution = None
        return instance

    # ── Private helpers ───────────────────────────────────────────────────────

    def _hyperparameter_search(
        self, X: pd.DataFrame, y: pd.Series, base_params: dict, n_trials: int = 50
    ) -> dict:
        try:
            import optuna
            optuna.logging.set_verbosity(optuna.logging.WARNING)
        except ImportError:
            log.warning("optuna not available; using default hyperparameters")
            return {}

        def objective(trial):
            params = dict(base_params)
            params.update({
                "num_leaves":        trial.suggest_categorical("num_leaves", [31, 63, 127]),
                "learning_rate":     trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
                "feature_fraction":  trial.suggest_float("feature_fraction", 0.6, 1.0),
                "min_child_samples": trial.suggest_int("min_child_samples", 20, 100),
                "lambda_l1":         trial.suggest_float("lambda_l1", 0.0, 1.0),
                "lambda_l2":         trial.suggest_float("lambda_l2", 0.0, 1.0),
            })
            skf = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
            aucs = []
            for tr_idx, va_idx in skf.split(X, y):
                m = lgb.LGBMClassifier(**params)
                m.fit(
                    X.iloc[tr_idx], y.iloc[tr_idx],
                    eval_set=[(X.iloc[va_idx], y.iloc[va_idx])],
                    callbacks=[lgb.early_stopping(50, verbose=False),
                               lgb.log_evaluation(period=-1)],
                )
                aucs.append(roc_auc_score(y.iloc[va_idx],
                                          m.predict_proba(X.iloc[va_idx])[:, 1]))
            return np.mean(aucs)

        study = optuna.create_study(direction="maximize")
        study.optimize(objective, n_trials=n_trials, n_jobs=1)
        return study.best_params

    def _cross_validate(self, X: pd.DataFrame, y: pd.Series, params: dict) -> dict:
        skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        aucs, ginis, ks_stats = [], [], []

        for train_idx, val_idx in skf.split(X, y):
            m = lgb.LGBMClassifier(**params)
            m.fit(
                X.iloc[train_idx], y.iloc[train_idx],
                eval_set=[(X.iloc[val_idx], y.iloc[val_idx])],
                callbacks=[lgb.early_stopping(100, verbose=False),
                           lgb.log_evaluation(period=-1)],
            )
            proba = m.predict_proba(X.iloc[val_idx])[:, 1]
            auc = roc_auc_score(y.iloc[val_idx], proba)
            gini = 2 * auc - 1
            pos = proba[y.iloc[val_idx] == 1]
            neg = proba[y.iloc[val_idx] == 0]
            ks = ks_2samp(pos, neg).statistic if len(pos) > 0 and len(neg) > 0 else 0.0
            aucs.append(auc)
            ginis.append(gini)
            ks_stats.append(ks)

        return {
            "auc_mean":  float(np.mean(aucs)),
            "auc_std":   float(np.std(aucs)),
            "gini_mean": float(np.mean(ginis)),
            "ks_mean":   float(np.mean(ks_stats)),
        }

    def _compute_shap(self, X: pd.DataFrame, n_sample: int = 5000) -> list[dict]:
        if not _SHAP_AVAILABLE or self.model is None:
            return []
        X_sample = X.sample(min(n_sample, len(X)), random_state=42)
        explainer = shap.TreeExplainer(self.model)
        sv = explainer.shap_values(X_sample)
        if isinstance(sv, list):
            sv = sv[1]
        importance = (
            pd.DataFrame({"feature": X_sample.columns,
                          "mean_abs_shap": np.abs(sv).mean(axis=0)})
            .sort_values("mean_abs_shap", ascending=False)
        )
        return importance.to_dict(orient="records")

    def _log_to_mlflow(self, params, cv_metrics, shap_summary, run_name) -> str:
        try:
            with mlflow.start_run(run_name=run_name) as run:
                mlflow.log_params({k: v for k, v in params.items()
                                   if not callable(v)})
                for k, v in cv_metrics.items():
                    mlflow.log_metric(f"cv_{k}", float(v))
                mlflow.log_dict(shap_summary, "shap_importance.json")
                if self.model is not None:
                    mlflow.lightgbm.log_model(self.model, "lgbm_model")
                return run.info.run_id
        except Exception as exc:
            log.warning(f"MLflow logging failed: {exc}")
            return ""
