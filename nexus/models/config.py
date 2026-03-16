"""ModelConfig dataclasses for all NEXUS credit models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PDModelConfig:
    """Configuration for PD models (BR and US)."""
    model_id: str
    jurisdiction: str           # "BR" | "US"
    version: str = "1.0.0"
    n_estimators: int = 2000
    early_stopping_rounds: int = 100
    cv_folds: int = 5
    hyperparameter_trials: int = 50
    calibration_method: str = "isotonic"    # "isotonic" | "platt"
    min_auc_threshold: float = 0.72
    min_gini_threshold: float = 0.44
    min_ks_threshold: float = 0.25
    max_brier_score: float = 0.15
    max_psi: float = 0.10
    random_state: int = 42
    mlflow_experiment: str = "nexus_pd"
    artifact_path: str = "models/artifacts"


@dataclass
class LGDModelConfig:
    """Configuration for LGD models."""
    model_id: str
    jurisdiction: str
    version: str = "1.0.0"
    model_type: str = "beta_regression"     # "beta_regression" | "logit_ols"
    max_rmse: float = 0.25
    max_mean_bias: float = 0.03
    random_state: int = 42
    mlflow_experiment: str = "nexus_lgd"
    artifact_path: str = "models/artifacts"


@dataclass
class PoolForecastConfig:
    """Configuration for NEXUS-POOL LSTM+XGBoost ensemble."""
    model_id: str = "NEXUS-POOL-v1"
    version: str = "1.0.0"
    sequence_length: int = 24       # Months of historical data as input
    forecast_horizon: int = 3       # Months ahead to forecast
    lstm_hidden_size: int = 128
    lstm_num_layers: int = 2
    lstm_dropout: float = 0.2
    lstm_epochs: int = 100
    lstm_lr: float = 1e-3
    xgb_n_estimators: int = 500
    ensemble_lstm_weight: float = 0.6
    ensemble_xgb_weight: float = 0.4
    early_warning_threshold: float = 0.07   # Flag if forecast > 7%
    early_warning_target_pct: float = 0.10  # True event: inadimplência > 10%
    random_state: int = 42
    mlflow_experiment: str = "nexus_pool"
    artifact_path: str = "models/artifacts"


@dataclass
class SentimentModelConfig:
    """Configuration for NEXUS-SENT FinBERT fine-tuning."""
    model_id: str = "NEXUS-SENT-v1"
    version: str = "1.0.0"
    base_model_en: str = "ProsusAI/finbert"
    base_model_pt: str = "neuralmind/bert-large-portuguese-cased"
    max_seq_length: int = 256
    num_labels: int = 3             # POSITIVE, NEGATIVE, NEUTRAL
    learning_rate: float = 2e-5
    batch_size: int = 32
    num_epochs: int = 3
    warmup_ratio: float = 0.1
    weight_decay: float = 0.01
    gradient_clip: float = 1.0
    min_f1_score: float = 0.82
    output_dir: str = "models/artifacts/nexus_sent_v1"
    mlflow_experiment: str = "nexus_sentiment"


@dataclass
class GovernanceConfig:
    """MLflow and model governance configuration."""
    mlflow_tracking_uri: str = "http://localhost:5000"
    mlflow_artifact_root: str = "s3://nexus-mlflow-artifacts"
    model_registry_name_pd_br: str = "NEXUS-PD-BR"
    model_registry_name_pd_us: str = "NEXUS-PD-US"
    model_registry_name_lgd_br: str = "NEXUS-LGD-BR"
    model_registry_name_lgd_us: str = "NEXUS-LGD-US"
    model_registry_name_pool: str = "NEXUS-POOL"
    model_registry_name_sent: str = "NEXUS-SENT"
    champion_traffic_pct: float = 0.90      # 90% traffic to champion
    challenger_traffic_pct: float = 0.10    # 10% to challenger
    auto_promote_if_auc_delta: float = 0.02 # Auto-promote challenger if AUC > champion + 2%
    retraining_trigger_psi: float = 0.10    # Trigger retraining if PSI exceeds this
