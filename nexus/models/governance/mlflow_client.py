"""MLflow experiment and run management for NEXUS model governance."""

from __future__ import annotations

import logging
from typing import Optional

try:
    import mlflow
    from mlflow.tracking import MlflowClient
    _MLFLOW_AVAILABLE = True
except ImportError:
    _MLFLOW_AVAILABLE = False

log = logging.getLogger(__name__)


class NexusMLflowClient:
    """
    Wrapper around MLflow for NEXUS model lifecycle management.

    Provides:
    - Experiment creation and management
    - Model registration and versioning
    - Champion/challenger promotion logic
    """

    def __init__(self, tracking_uri: str = "http://localhost:5000"):
        if not _MLFLOW_AVAILABLE:
            raise ImportError("mlflow is required: pip install mlflow")
        mlflow.set_tracking_uri(tracking_uri)
        self._client = MlflowClient(tracking_uri=tracking_uri)
        self._tracking_uri = tracking_uri

    def get_or_create_experiment(self, experiment_name: str) -> str:
        """Returns experiment ID, creating the experiment if it doesn't exist."""
        exp = mlflow.get_experiment_by_name(experiment_name)
        if exp is None:
            exp_id = mlflow.create_experiment(experiment_name)
            log.info(f"Created MLflow experiment '{experiment_name}' (id={exp_id})")
            return exp_id
        return exp.experiment_id

    def get_experiment_id(self, experiment_name: str) -> str:
        return self.get_or_create_experiment(experiment_name)

    def register_model(
        self,
        run_id: str,
        model_artifact_path: str,
        registry_name: str,
        description: str = "",
    ) -> str:
        """
        Register a trained model to the MLflow Model Registry.
        Returns the model version string.
        """
        model_uri = f"runs:/{run_id}/{model_artifact_path}"
        mv = mlflow.register_model(model_uri=model_uri, name=registry_name)
        if description:
            self._client.update_model_version(
                name=registry_name,
                version=mv.version,
                description=description,
            )
        log.info(f"Registered model '{registry_name}' version {mv.version}")
        return str(mv.version)

    def promote_to_production(
        self, registry_name: str, version: str, archive_existing: bool = True
    ) -> None:
        """
        Promote a model version to 'Production' stage.
        Optionally archives any existing Production version.
        """
        if archive_existing:
            prod_versions = self._client.get_latest_versions(
                registry_name, stages=["Production"]
            )
            for pv in prod_versions:
                if pv.version != version:
                    self._client.transition_model_version_stage(
                        name=registry_name,
                        version=pv.version,
                        stage="Archived",
                    )
                    log.info(f"Archived {registry_name} v{pv.version}")

        self._client.transition_model_version_stage(
            name=registry_name, version=version, stage="Production"
        )
        log.info(f"Promoted {registry_name} v{version} to Production")

    def get_production_model_uri(self, registry_name: str) -> str:
        """Returns the MLflow model URI for the current Production model."""
        return f"models:/{registry_name}/Production"

    def load_production_model(self, registry_name: str):
        """Load the current Production model."""
        uri = self.get_production_model_uri(registry_name)
        return mlflow.pyfunc.load_model(uri)

    def log_validation_results(
        self,
        run_id: str,
        validation_results: dict,
        tag: str = "validated",
    ) -> None:
        """Log model validation results as MLflow metrics and tags."""
        with mlflow.start_run(run_id=run_id):
            for key, value in validation_results.items():
                if isinstance(value, (int, float)):
                    mlflow.log_metric(f"validation_{key}", float(value))
            mlflow.set_tag("validation_status", tag)

    def get_experiment_runs(
        self, experiment_name: str, order_by: str = "metrics.cv_auc_mean DESC"
    ) -> list[dict]:
        """Return all runs for an experiment, ordered by metric."""
        exp = mlflow.get_experiment_by_name(experiment_name)
        if exp is None:
            return []
        runs = self._client.search_runs(
            experiment_ids=[exp.experiment_id],
            order_by=[order_by],
        )
        return [
            {
                "run_id": r.info.run_id,
                "status": r.info.status,
                "metrics": r.data.metrics,
                "params": r.data.params,
                "tags": r.data.tags,
            }
            for r in runs
        ]
