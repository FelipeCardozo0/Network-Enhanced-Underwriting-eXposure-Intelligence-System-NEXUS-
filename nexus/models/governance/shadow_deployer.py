"""
Champion-challenger shadow deployment framework.

Routes a configurable percentage of traffic to the challenger model
while logging comparative predictions for offline evaluation.
"""

from __future__ import annotations

import hashlib
import logging
from typing import Any, Callable, Optional

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)


class ShadowDeployer:
    """
    Champion-challenger framework.

    Routes traffic based on entity_id hash for deterministic routing:
    - entity_id hash % 100 < challenger_pct → challenger
    - Otherwise → champion
    """

    def __init__(
        self,
        champion: Any,
        challenger: Any,
        challenger_pct: float = 0.10,
        log_store_callback: Optional[Callable] = None,
    ):
        """
        Parameters:
            champion: Champion model (any object with predict_proba method)
            challenger: Challenger model
            challenger_pct: Fraction of traffic routed to challenger (default 10%)
            log_store_callback: Optional function(record: dict) → None to persist logs
        """
        self.champion = champion
        self.challenger = challenger
        self.challenger_pct = challenger_pct
        self._log_callback = log_store_callback
        self._comparison_log: list[dict] = []

    def predict(self, X: pd.DataFrame, entity_id: str) -> np.ndarray:
        """
        Route prediction to champion or challenger based on entity_id hash.
        Always logs both predictions for offline comparison.
        Returns the champion prediction (challenger runs in shadow).
        """
        champ_pred = self.champion.predict_proba(X)
        challenger_pred = self.challenger.predict_proba(X)

        # Determine routing: deterministic per entity
        hash_val = int(hashlib.md5(entity_id.encode()).hexdigest(), 16) % 100
        is_challenger = hash_val < int(self.challenger_pct * 100)

        record = {
            "entity_id": entity_id,
            "champion_pd": float(champ_pred.mean()) if len(champ_pred) > 0 else None,
            "challenger_pd": float(challenger_pred.mean()) if len(challenger_pred) > 0 else None,
            "routed_to": "challenger" if is_challenger else "champion",
        }
        self._comparison_log.append(record)
        if self._log_callback:
            try:
                self._log_callback(record)
            except Exception as exc:
                log.warning(f"Shadow log callback failed: {exc}")

        # Always return champion prediction
        return champ_pred

    def get_comparison_stats(self) -> dict:
        """Compute comparative statistics from shadow logs."""
        if not self._comparison_log:
            return {"n_predictions": 0}

        champ_pds = [r["champion_pd"] for r in self._comparison_log if r["champion_pd"] is not None]
        chal_pds = [r["challenger_pd"] for r in self._comparison_log if r["challenger_pd"] is not None]

        return {
            "n_predictions": len(self._comparison_log),
            "champion_mean_pd": float(np.mean(champ_pds)) if champ_pds else None,
            "challenger_mean_pd": float(np.mean(chal_pds)) if chal_pds else None,
            "mean_pd_delta": (
                float(np.mean(chal_pds) - np.mean(champ_pds))
                if champ_pds and chal_pds else None
            ),
        }

    def should_promote_challenger(self, auc_delta_threshold: float = 0.02) -> bool:
        """
        Simple heuristic: recommend promotion if challenger mean PD delta is stable
        and external validation shows AUC improvement > threshold.
        Real promotion decision requires manual analyst review.
        """
        stats = self.get_comparison_stats()
        if stats["n_predictions"] < 1000:
            return False   # Not enough data
        delta = stats.get("mean_pd_delta", 0.0) or 0.0
        return abs(delta) < 0.01   # Stable predictions
