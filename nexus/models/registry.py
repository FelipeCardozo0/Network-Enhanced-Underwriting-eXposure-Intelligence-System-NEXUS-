"""
Model registry: load and save production NEXUS models.

Provides a unified interface for model persistence, independent of
whether MLflow is available (falls back to local pickle storage).
"""

from __future__ import annotations

import logging
import pickle
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger(__name__)

_DEFAULT_ARTIFACT_PATH = "models/artifacts"


class ModelRegistry:
    """
    Unified model registry for NEXUS credit models.

    Precedence:
    1. MLflow Model Registry (if available and configured)
    2. Local filesystem at models/artifacts/{model_id}/
    """

    MODEL_IDS = {
        "pd_br":  "NEXUS-PD-BR",
        "pd_us":  "NEXUS-PD-US",
        "lgd_br": "NEXUS-LGD-BR",
        "lgd_us": "NEXUS-LGD-US",
        "pool":   "NEXUS-POOL",
        "sent":   "NEXUS-SENT",
    }

    def __init__(
        self,
        artifact_path: str = _DEFAULT_ARTIFACT_PATH,
        mlflow_tracking_uri: Optional[str] = None,
    ):
        self._artifact_path = Path(artifact_path)
        self._mlflow_uri = mlflow_tracking_uri
        self._cache: dict[str, Any] = {}

    def save(self, model_key: str, model: Any, version: str = "latest") -> str:
        """
        Persist model to local filesystem.
        Returns the path where the model was saved.
        """
        model_id = self.MODEL_IDS.get(model_key, model_key)
        path = self._artifact_path / model_id / version
        path.mkdir(parents=True, exist_ok=True)

        # Try model's own save method first
        if hasattr(model, "save"):
            model.save(str(path))
            log.info(f"Saved {model_id} v{version} to {path} (native save)")
        else:
            with open(path / "model.pkl", "wb") as f:
                pickle.dump(model, f)
            log.info(f"Saved {model_id} v{version} to {path} (pickle)")

        self._cache[f"{model_key}:{version}"] = model
        return str(path)

    def load(self, model_key: str, version: str = "latest") -> Any:
        """
        Load model from local filesystem or MLflow.
        """
        cache_key = f"{model_key}:{version}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        # Try MLflow first if available
        if self._mlflow_uri:
            try:
                import mlflow
                model_id = self.MODEL_IDS.get(model_key, model_key)
                uri = f"models:/{model_id}/{version}" if version != "latest" else f"models:/{model_id}/Production"
                model = mlflow.pyfunc.load_model(uri)
                self._cache[cache_key] = model
                return model
            except Exception as exc:
                log.warning(f"MLflow load failed for {model_key}: {exc}. Falling back to local.")

        # Local filesystem
        model_id = self.MODEL_IDS.get(model_key, model_key)
        path = self._artifact_path / model_id / version

        if not path.exists():
            raise FileNotFoundError(
                f"No model found for '{model_key}' v{version} at {path}"
            )

        # Try model-specific load classmethod
        pkl_path = path / "model.pkl"
        if pkl_path.exists():
            with open(pkl_path, "rb") as f:
                model = pickle.load(f)
        else:
            # Try model-specific class loader
            model = self._load_by_type(model_key, str(path))

        self._cache[cache_key] = model
        return model

    def _load_by_type(self, model_key: str, path: str) -> Any:
        if model_key == "pd_br":
            from nexus.models.pd.train_br import PDModelBR
            return PDModelBR.load(path)
        raise FileNotFoundError(f"Cannot determine loader for model_key='{model_key}'")

    def list_versions(self, model_key: str) -> list[str]:
        """List available versions for a given model key."""
        model_id = self.MODEL_IDS.get(model_key, model_key)
        base = self._artifact_path / model_id
        if not base.exists():
            return []
        return [d.name for d in base.iterdir() if d.is_dir()]
