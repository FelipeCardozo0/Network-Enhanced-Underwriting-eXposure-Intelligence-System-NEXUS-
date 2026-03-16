"""
FIDC Performance Trigger and Covenant Checker.

Checks whether a FIDC fund has breached any covenants defined in its Regulamento.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class CovenantCheckResult:
    cnpj_fundo: str
    as_of_date: str
    breached_covenants: list[dict]     # {name, threshold, current_value, severity}
    all_covenants_ok: bool
    recommended_action: str            # "NONE" | "MONITOR" | "NOTIFY_ADMIN" | "EARLY_AMORTIZATION"
    distribution_allowed: bool         # Can sub cotistas receive distributions?


def check_covenants(
    cnpj_fundo: str,
    as_of_date: str,
    pool_snapshot: dict,
    deal_params: dict,
) -> CovenantCheckResult:
    """
    Check FIDC covenants against current pool performance.

    pool_snapshot: latest fidc_pool_snapshot record
    deal_params: dict with trigger thresholds from regulamento
    """
    breaches = []
    distribution_allowed = True

    inadimpl_90d = pool_snapshot.get("inadimplencia_90d", 0.0) or 0.0
    inadimpl_trigger = deal_params.get("inadimplencia_trigger_pct", 0.05)
    if inadimpl_90d > inadimpl_trigger:
        breaches.append({
            "name": "Inadimplência 90d",
            "threshold": inadimpl_trigger,
            "current_value": inadimpl_90d,
            "severity": "HIGH" if inadimpl_90d > inadimpl_trigger * 2 else "MEDIUM",
        })
        distribution_allowed = False

    sub_ratio = pool_snapshot.get("subordination_ratio", 1.0) or 1.0
    sub_floor = deal_params.get("subordination_floor_pct", 0.10)
    if sub_ratio < sub_floor:
        breaches.append({
            "name": "Subordination Floor",
            "threshold": sub_floor,
            "current_value": sub_ratio,
            "severity": "HIGH",
        })
        distribution_allowed = False

    excess_spread = pool_snapshot.get("excesso_de_spread")
    if excess_spread is not None and excess_spread < 0:
        breaches.append({
            "name": "Negative Excess Spread",
            "threshold": 0.0,
            "current_value": excess_spread,
            "severity": "MEDIUM",
        })

    # Recommend action
    n_high = sum(1 for b in breaches if b["severity"] == "HIGH")
    if n_high >= 2:
        action = "EARLY_AMORTIZATION"
    elif n_high == 1 or len(breaches) >= 2:
        action = "NOTIFY_ADMIN"
    elif len(breaches) == 1:
        action = "MONITOR"
    else:
        action = "NONE"

    return CovenantCheckResult(
        cnpj_fundo=cnpj_fundo,
        as_of_date=as_of_date,
        breached_covenants=breaches,
        all_covenants_ok=len(breaches) == 0,
        recommended_action=action,
        distribution_allowed=distribution_allowed,
    )
