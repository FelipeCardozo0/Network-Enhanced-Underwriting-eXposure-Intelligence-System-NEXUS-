"""
PricingEngine: Orchestrates PD, LGD, EAD → EL → RAR → Pricing Recommendation.

High-level entry point for the NEXUS credit decision pipeline.
"""

from __future__ import annotations

from typing import Optional

from nexus.expected_loss.calculator import CreditAssessmentResult, ExpectedLossCalculator
from nexus.expected_loss.risk_adjusted_return import RiskAdjustedReturnEngine


class PricingEngine:
    """
    Full credit pricing pipeline:
    1. Accept PD, LGD, EAD as inputs
    2. Compute Expected Loss (EL)
    3. Compute Risk-Adjusted Return at multiple spread levels
    4. Recommend pricing and decision
    """

    def __init__(
        self,
        cost_of_equity: float = 0.15,
        target_rar_premium_bps: float = 100.0,
    ):
        self._el_calc = ExpectedLossCalculator()
        self._rar = RiskAdjustedReturnEngine()
        self.cost_of_equity = cost_of_equity
        self.target_rar_premium_bps = target_rar_premium_bps

    def price(
        self,
        nei: str,
        pd: float,
        lgd: float,
        ead: float,
        jurisdiction: str = "BR",
        asset_class: str = "BR_SENIOR_FIDC",
        irb_asset_class: str = "corporate",
    ) -> dict:
        """
        Full pricing recommendation for a single credit exposure.

        Returns:
        {
            "credit_assessment": CreditAssessmentResult,
            "pricing": {minimum_spread_bps, recommended_spread_bps, decision, ...},
            "rar_at_various_spreads": list[dict],  — sensitivity analysis
        }
        """
        el = self._el_calc.calculate(
            nei=nei, pd=pd, lgd=lgd, ead=ead,
            jurisdiction=jurisdiction, asset_class=asset_class,
        )

        pricing = self._rar.recommend_pricing(
            el, asset_class, self.cost_of_equity, self.target_rar_premium_bps
        )

        # RAR sensitivity across spread range
        rar_sensitivity = []
        for spread_bps in range(0, 1001, 50):
            yield_rate = 0.11 + spread_bps / 10000 if jurisdiction == "BR" else 0.05 + spread_bps / 10000
            rar = self._rar.compute_rar(yield_rate, el, self.cost_of_equity, asset_class, irb_asset_class)
            rar_sensitivity.append({
                "spread_bps": spread_bps,
                "yield_rate": round(yield_rate, 4),
                "rar_pct": round(rar["rar_pct"], 6),
                "meets_hurdle": rar["meets_hurdle"],
            })

        return {
            "credit_assessment": el.__dict__,
            "pricing": pricing,
            "rar_at_various_spreads": rar_sensitivity,
        }
