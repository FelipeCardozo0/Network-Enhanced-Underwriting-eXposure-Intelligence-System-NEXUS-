"""
ABS Shadow Rating: assigns implied credit ratings to ABS tranches.

Re-exports from tranche_stress.py and provides a high-level API.
"""

from __future__ import annotations

from nexus.abs.tranche_stress import ABSDeal, ABSTrancheSE, TrancheShadowRating
from nexus.abs.prepayment import PrepaymentAssumptions, PrepaymentModel


def rate_deal(
    deal: ABSDeal,
    base_cnl: float,
    prepayment_model: str = "PSA",
    psa_speed: float = 100.0,
    n_months: int = 60,
) -> dict:
    """
    High-level API: rate a complete ABS deal.

    Parameters:
        deal: ABSDeal with all tranches
        base_cnl: Expected base-case cumulative net loss (fraction, e.g. 0.03 = 3%)
        prepayment_model: "CPR", "PSA", or "DYNAMIC"
        psa_speed: PSA speed multiplier (only used if prepayment_model="PSA")
        n_months: Simulation horizon

    Returns:
        dict with tranche_ratings list and deal_metrics
    """
    engine = ABSTrancheSE()
    assumptions = PrepaymentAssumptions(
        model=prepayment_model,
        base_cpr=0.15,
        psa_speed=psa_speed,
    )
    return engine.compute_shadow_ratings(deal, base_cnl, assumptions, n_months)
