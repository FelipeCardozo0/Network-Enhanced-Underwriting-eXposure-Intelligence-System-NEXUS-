"""Trigger 13: Feature distribution drift (PSI > 0.15) for this entity's features."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert

PSI_THRESHOLD = 0.15


class PSIModelDriftTrigger:
    trigger_type = "PSI_MODEL_DRIFT"
    severity = "WATCH"
    historical_lead_time_days = None

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        feature_psi = data.get("model_monitoring", {}).get("feature_psi", {})
        drifted = {k: v for k, v in feature_psi.items() if v > PSI_THRESHOLD}
        if drifted:
            max_feat = max(drifted, key=drifted.get)
            max_psi = drifted[max_feat]
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity=self.severity,
                description=(
                    f"{len(drifted)} feature(s) show significant distribution drift (PSI > {PSI_THRESHOLD}). "
                    f"Most drifted feature: '{max_feat}' (PSI={max_psi:.3f}). "
                    "Model predictions for this entity may be less reliable."
                ),
                signal_value=max_psi,
                threshold_value=PSI_THRESHOLD,
                recommended_action=(
                    "Flag this entity for manual credit review. "
                    "Trigger model revalidation if drift is widespread across portfolio. "
                    "Consider re-scoring with updated feature values."
                ),
            )
        return None
