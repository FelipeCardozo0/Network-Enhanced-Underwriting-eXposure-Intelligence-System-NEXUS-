"""Trigger 4: QSA (socio) change or 13D/G filing detected in last 90 days."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert


class OwnershipChangeTrigger:
    trigger_type = "OWNERSHIP_CHANGE"
    severity = "HEIGHTENED"
    historical_lead_time_days = None

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        changed = data.get("graph_features", {}).get("ownership_change_90d", False)
        if changed:
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity=self.severity,
                description=(
                    "Corporate ownership change (QSA modification) detected in last 90 days. "
                    "Controlling party, ownership percentages, or management have changed."
                ),
                signal_value=1.0,
                threshold_value=1.0,
                recommended_action=(
                    "Obtain updated Receita Federal QSA data. "
                    "Verify new controlling parties against credit bureau and litigation databases. "
                    "Re-run CPRS graph traversal for new ownership chain."
                ),
            )
        return None
