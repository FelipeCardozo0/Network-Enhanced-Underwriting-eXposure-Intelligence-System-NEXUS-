"""Trigger 12: Reserve account drawn below 50% of target."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert

RESERVE_FLOOR_PCT = 0.50  # Alert when below 50% of target


class ReserveAccountDrawTrigger:
    trigger_type = "RESERVE_ACCOUNT_DRAW"
    severity = "HEIGHTENED"
    historical_lead_time_days = 21

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        for pool in data.get("fidc_pools", []):
            reserve_balance = pool.get("reserve_balance_brl", 0.0)
            reserve_target = pool.get("reserve_account_target_brl", 0.0)
            if reserve_target <= 0:
                continue
            fill_pct = reserve_balance / reserve_target
            if fill_pct < RESERVE_FLOOR_PCT:
                return Alert(
                    nei=nei,
                    entity_name=data.get("entity_name", nei),
                    trigger_type=self.trigger_type,
                    severity="IMMEDIATE" if fill_pct < 0.20 else "HEIGHTENED",
                    description=(
                        f"Pool {pool.get('cnpj_fundo', 'N/A')}: reserve account at "
                        f"{reserve_balance:,.0f} BRL — {fill_pct:.0%} of target "
                        f"{reserve_target:,.0f} BRL. Below {RESERVE_FLOOR_PCT:.0%} floor."
                    ),
                    signal_value=fill_pct,
                    threshold_value=RESERVE_FLOOR_PCT,
                    recommended_action=(
                        "Require originator to top up reserve within 15 business days. "
                        "Halt sub distributions until reserve is restored. "
                        "Review cash flow waterfall for source of draw."
                    ),
                    historical_lead_time_days=self.historical_lead_time_days,
                )
        return None
