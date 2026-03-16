"""
NEXUS-PD-US: XGBoost-based 1-year Probability of Default model for US ABS obligors.

Training data:
- Label: binary (1 = 90+ DPD within 12 months or formal bankruptcy, 0 = no default)
- Sources: SEC EDGAR XBRL financials, PACER federal court filings, FRED macro
- Minimum: 30,000 labeled observations
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score
from scipy.stats import ks_2samp

try:
    import xgboost as xgb
    _XGB_AVAILABLE = True
except ImportError:
    _XGB_AVAILABLE = False

try:
    import mlflow
    import mlflow.xgboost
    _MLFLOW_AVAILABLE = True
except ImportError:
    _MLFLOW_AVAILABLE = False

from nexus.models.pd.features import US_PD_FEATURES, US_FEATURE_NAMES
from nexus.models.pd.calibration import IsotonicCalibrator
from nexus.models.pd.evaluate import evaluate_pd_model

log = logging.getLogger(__name__)


class PDModelUS:
    """
    NEXUS-PD-US: XGBoost gradient boosting PD model for US entities.
    """

    XGB_BASE_PARAMS = {
        "objective":          "binary:logistic",
        "eval_metric":        ["logloss", "auc"],
        "n_estimators":       1000,
        "max_depth":          6,
        "learning_rate":      0.05,
        "subsample":          0.8,
        "colsample_bytree":   0.8,
        "min_child_weight":   10,
        "gamma":              0.1,
        "reg_alpha":          0.1,
        "reg_lambda":         1.0,
        "early_stopping_rounds": 100,
        "use_label_encoder":  False,
        "verbosity":          0,
        "random_state":       42,
        "n_jobs":             -1,
    }

    def __init__(self, mlflow_experiment: str = "nexus_pd_us"):
        if not _XGB_AVAILABLE:
            raise ImportError("xgboost is required: pip install xgboost")
        self.mlflow_experiment = mlflow_experiment
        self.model: Optional[xgb.XGBClassifier] = None
        self.calibrator: Optional[IsotonicCalibrator] = None
        self.feature_names: list[str] = US_FEATURE_NAMES
        self.cv_metrics: dict = {}
        self.best_params: dict = {}

    def prepare_dataset(
        self, entity_df: pd.DataFrame
    ) -> tuple[pd.DataFrame, pd.Series]:
        required_label = "defaulted_12m"
        if required_label not in entity_df.columns:
            raise ValueError(f"entity_df must contain '{required_label}' column")

        y = entity_df[required_label].astype(int)
        X = entity_df.drop(columns=[required_label, "nei", "event_timestamp"], errors="ignore")

        # Ensure all features present
        for spec in US_PD_FEATURES:
            if spec.name not in X.columns:
                if spec.imputation_strategy == "zero":
                    X[spec.name] = 0
                elif spec.imputation_strategy.startswith("constant:"):
                    X[spec.name] = float(spec.imputation_strategy.split(":")[1])
                else:
                    X[spec.name] = np.nan

        # One-hot encode naics_2digit
        if "naics_2digit" in X.columns:
            dummies = pd.get_dummies(X["naics_2digit"].fillna(-1).astype(int),
                                     prefix="naics", drop_first=False)
            X = pd.concat([X.drop(columns=["naics_2digit"]), dummies], axis=1)

        X = X.fillna(0)
        return X, y

    def train(self, entity_df: pd.DataFrame, run_name: str = "pd_us_training") -> str:
        X, y = self.prepare_dataset(entity_df)
        n_neg, n_pos = (y == 0).sum(), (y == 1).sum()
        scale_pos_weight = n_neg / max(n_pos, 1)
        log.info(f"Training PD-US: {len(y)} samples, {n_pos} defaults ({n_pos/len(y):.2%})")

        params = dict(self.XGB_BASE_PARAMS)
        params["scale_pos_weight"] = scale_pos_weight

        self.best_params = self._hyperparameter_search(X, y, params)
        params.update(self.best_params)

        self.cv_metrics = self._cross_validate(X, y, params)
        log.info(f"CV metrics: {self.cv_metrics}")

        self.model = xgb.XGBClassifier(**params)
        self.model.fit(X, y, eval_set=[(X, y)], verbose=False)

        self.calibrator = IsotonicCalibrator()
        raw_scores = self.model.predict_proba(X)[:, 1]
        self.calibrator.fit(raw_scores, y.values)

        run_id = ""
        if _MLFLOW_AVAILABLE:
            try:
                with mlflow.start_run(run_name=run_name) as run:
                    mlflow.log_params({k: v for k, v in params.items()
                                       if not callable(v)})
                    for k, v in self.cv_metrics.items():
                        mlflow.log_metric(f"cv_{k}", float(v))
                    mlflow.xgboost.log_model(self.model, "xgb_model")
                    run_id = run.info.run_id
            except Exception as exc:
                log.warning(f"MLflow logging failed: {exc}")

        return run_id

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        if self.model is None:
            raise RuntimeError("Model not trained. Call train() first.")
        raw = self.model.predict_proba(X)[:, 1]
        if self.calibrator is not None:
            return self.calibrator.predict(raw)
        return raw

    def evaluate(self, X_test: pd.DataFrame, y_test: pd.Series) -> dict:
        return evaluate_pd_model(y_test.values, self.predict_proba(X_test))

    def _hyperparameter_search(
        self, X: pd.DataFrame, y: pd.Series, base_params: dict, n_trials: int = 30
    ) -> dict:
        try:
            import optuna
            optuna.logging.set_verbosity(optuna.logging.WARNING)
        except ImportError:
            return {}

        def objective(trial):
            params = dict(base_params)
            params.update({
                "max_depth":        trial.suggest_int("max_depth", 3, 8),
                "learning_rate":    trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
                "subsample":        trial.suggest_float("subsample", 0.6, 1.0),
                "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
                "min_child_weight": trial.suggest_int("min_child_weight", 5, 50),
                "gamma":            trial.suggest_float("gamma", 0.0, 1.0),
                "reg_alpha":        trial.suggest_float("reg_alpha", 0.0, 1.0),
            })
            skf = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
            aucs = []
            for tr, va in skf.split(X, y):
                m = xgb.XGBClassifier(**params)
                m.fit(X.iloc[tr], y.iloc[tr],
                      eval_set=[(X.iloc[va], y.iloc[va])], verbose=False)
                aucs.append(roc_auc_score(y.iloc[va],
                                          m.predict_proba(X.iloc[va])[:, 1]))
            return np.mean(aucs)

        study = optuna.create_study(direction="maximize")
        study.optimize(objective, n_trials=n_trials, n_jobs=1)
        return study.best_params

    def _cross_validate(self, X: pd.DataFrame, y: pd.Series, params: dict) -> dict:
        skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        aucs, ginis, ks_stats = [], [], []
        for tr, va in skf.split(X, y):
            m = xgb.XGBClassifier(**params)
            m.fit(X.iloc[tr], y.iloc[tr],
                  eval_set=[(X.iloc[va], y.iloc[va])], verbose=False)
            proba = m.predict_proba(X.iloc[va])[:, 1]
            auc = roc_auc_score(y.iloc[va], proba)
            gini = 2 * auc - 1
            pos = proba[y.iloc[va] == 1]
            neg = proba[y.iloc[va] == 0]
            ks = ks_2samp(pos, neg).statistic if len(pos) > 0 and len(neg) > 0 else 0.0
            aucs.append(auc); ginis.append(gini); ks_stats.append(ks)
        return {
            "auc_mean": float(np.mean(aucs)), "auc_std": float(np.std(aucs)),
            "gini_mean": float(np.mean(ginis)), "ks_mean": float(np.mean(ks_stats)),
        }
