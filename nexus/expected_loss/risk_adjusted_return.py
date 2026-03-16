"""
Risk-Adjusted Return (RAR) computation for NEXUS credit decisions.

RAR = (Yield × EAD) - EL - Cost_of_Capital

Cost_of_Capital = EAD × capital_requirement_pct × cost_of_equity

Capital requirement (Basel IRB simplified):
K ≈ LGD × N(G(PD)/sqrt(1-R) + sqrt(R/(1-R)) × G(0.999)) - PD × LGD
Where R = asset correlation, N = CDF of standard normal, G = inverse CDF.
"""

from __future__ import annotations

import math
from typing import Literal

from nexus.expected_loss.calculator import CreditAssessmentResult


HURDLE_RATES = {
    "BR_SENIOR_FIDC":  0.020,  # 200 bps over CDI
    "BR_SUB_FIDC":     0.060,  # 600 bps over CDI
    "US_AAA_ABS":      0.005,  # 50 bps over SOFR
    "US_AA_ABS":       0.010,
    "US_A_ABS":        0.015,
    "US_BBB_ABS":      0.030,  # 300 bps over SOFR
    "US_BB_ABS":       0.060,
}

# Asset correlation parameters (Basel IRB)
ASSET_CORRELATIONS = {
    "corporate": 0.12,   # Basel corporate formula
    "retail":    0.03,   # Retail: lower correlation
    "sme":       0.10,   # SME
    "mortgage":  0.15,   # Real estate
}


def _normal_cdf(x: float) -> float:
    """Standard normal CDF using math.erfc."""
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _normal_inv(p: float, tol: float = 1e-10) -> float:
    """Inverse normal CDF (quantile function) via Newton's method."""
    p = max(1e-12, min(1 - 1e-12, p))
    # Initial guess using Beasley-Springer-Moro approximation
    c = [2.515517, 0.802853, 0.010328]
    d = [1.432788, 0.189269, 0.001308]
    if p < 0.5:
        t = math.sqrt(-2 * math.log(p))
        num = c[0] + c[1] * t + c[2] * t ** 2
        den = 1 + d[0] * t + d[1] * t ** 2 + d[2] * t ** 3
        x = -(t - num / den)
    else:
        t = math.sqrt(-2 * math.log(1 - p))
        num = c[0] + c[1] * t + c[2] * t ** 2
        den = 1 + d[0] * t + d[1] * t ** 2 + d[2] * t ** 3
        x = t - num / den

    # Newton refinement
    for _ in range(10):
        fx = _normal_cdf(x) - p
        fpx = math.exp(-0.5 * x ** 2) / math.sqrt(2 * math.pi)
        if abs(fpx) < tol:
            break
        x -= fx / fpx
    return x


def compute_irb_capital_requirement(
    pd: float,
    lgd: float,
    maturity_years: float = 1.0,
    asset_class: str = "corporate",
) -> float:
    """
    Compute Basel IRB Advanced capital requirement (K).

    Uses the supervisory formula:
    R = asset correlation
    K = LGD × N(G(PD)/sqrt(1-R) + sqrt(R/(1-R)) × G(0.999)) - PD × LGD (approx)
    Adjusted for maturity.
    """
    pd = max(1e-6, min(1.0, pd))
    lgd = max(0.0, min(1.0, lgd))
    R = ASSET_CORRELATIONS.get(asset_class, 0.12)

    g_pd = _normal_inv(pd)
    g_999 = _normal_inv(0.999)

    n_arg = g_pd / math.sqrt(1 - R) + math.sqrt(R / (1 - R)) * g_999
    capital_uncond = lgd * _normal_cdf(n_arg) - pd * lgd

    # Maturity adjustment (simplified)
    b = (0.11852 - 0.05478 * math.log(max(pd, 1e-6))) ** 2
    maturity_adj = (1 + (maturity_years - 2.5) * b) / (1 - 1.5 * b)

    return max(0.0, capital_uncond * maturity_adj)


class RiskAdjustedReturnEngine:
    """Computes RAR and makes credit decisions based on hurdle rates."""

    def compute_rar(
        self,
        yield_rate: float,
        el: CreditAssessmentResult,
        cost_of_equity: float = 0.15,
        asset_class: str = "BR_SENIOR_FIDC",
        irb_asset_class: str = "corporate",
    ) -> dict:
        """
        Compute Risk-Adjusted Return.

        yield_rate: Annual coupon/yield on the credit instrument (decimal)
        cost_of_equity: Institution's cost of equity capital (default 15%)

        Returns detailed RAR breakdown.
        """
        ead = el.ead_estimate
        annual_income = yield_rate * ead
        annual_el = el.expected_loss

        # Capital requirement
        K = compute_irb_capital_requirement(
            el.pd_estimate, el.lgd_estimate, asset_class=irb_asset_class
        )
        capital_required = ead * K
        cost_of_capital = capital_required * cost_of_equity

        rar = annual_income - annual_el - cost_of_capital
        rar_pct = rar / ead if ead > 0 else 0.0

        hurdle = HURDLE_RATES.get(asset_class, 0.02)
        meets_hurdle = rar_pct >= hurdle

        return {
            "annual_income": round(annual_income, 2),
            "expected_loss": round(annual_el, 2),
            "capital_required": round(capital_required, 2),
            "cost_of_capital": round(cost_of_capital, 2),
            "rar_absolute": round(rar, 2),
            "rar_pct": round(rar_pct, 6),
            "hurdle_rate": hurdle,
            "meets_hurdle": meets_hurdle,
            "irb_capital_requirement_pct": round(K, 6),
        }

    def recommend_pricing(
        self,
        el: CreditAssessmentResult,
        asset_class: str = "BR_SENIOR_FIDC",
        cost_of_equity: float = 0.15,
        target_rar_premium_bps: float = 100.0,
    ) -> dict:
        """
        Given EL, return the minimum spread over benchmark needed to achieve the hurdle,
        plus a recommended spread with a premium for risk appetite.

        Returns pricing recommendation with decision.
        """
        hurdle = HURDLE_RATES.get(asset_class, 0.02)
        ead = el.ead_estimate

        K = compute_irb_capital_requirement(el.pd_estimate, el.lgd_estimate)
        coc_pct = K * cost_of_equity
        el_pct = el.expected_loss_pct

        # Minimum yield to break even at hurdle: yield = el_pct + coc_pct + hurdle
        min_yield = el_pct + coc_pct + hurdle
        recommended_yield = min_yield + target_rar_premium_bps / 10000

        # Assume benchmark rates
        if el.jurisdiction == "BR":
            benchmark_rate = 0.11   # ~CDI
            benchmark_name = "CDI"
        else:
            benchmark_rate = 0.05   # ~SOFR
            benchmark_name = "SOFR"

        min_spread_bps = max(0, (min_yield - benchmark_rate) * 10000)
        rec_spread_bps = max(0, (recommended_yield - benchmark_rate) * 10000)

        # Decision logic
        if el.pd_estimate > 0.30:
            decision = "DECLINE"
        elif el.pd_estimate > 0.15:
            decision = "REFER"
        elif rec_spread_bps > 800:
            decision = "APPROVE_WITH_CONDITIONS"
        else:
            decision = "APPROVE"

        rar_at_recommended = self.compute_rar(
            recommended_yield, el, cost_of_equity, asset_class
        )

        return {
            "minimum_spread_bps": round(min_spread_bps, 1),
            "recommended_spread_bps": round(rec_spread_bps, 1),
            "recommended_spread_string": f"{benchmark_name} + {rec_spread_bps/100:.2f}%",
            "decision": decision,
            "rar_at_recommended_spread": rar_at_recommended["rar_pct"],
            "el_pct": round(el_pct * 10000, 1),
            "capital_charge_pct": round(coc_pct * 10000, 1),
            "jurisdiction": el.jurisdiction,
        }
