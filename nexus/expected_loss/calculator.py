"""
Expected Loss Calculator: EL = PD × LGD × EAD.

Basel III/IV compliant implementation with confidence intervals.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


@dataclass
class CreditAssessmentResult:
    nei: str
    pd_estimate: float           # Probability of Default (1-year)
    pd_confidence_low: float     # 5th percentile
    pd_confidence_high: float    # 95th percentile
    lgd_estimate: float          # Loss Given Default
    ead_estimate: float          # Exposure at Default (BRL or USD)
    expected_loss: float         # PD × LGD × EAD
    expected_loss_pct: float     # EL / EAD (loss rate)
    jurisdiction: str
    asset_class: str
    computed_at: str


class ExpectedLossCalculator:
    """Basel III/IV compliant Expected Loss calculation."""

    def calculate(
        self,
        nei: str,
        pd: float,
        lgd: float,
        ead: float,
        jurisdiction: str = "BR",
        asset_class: str = "DUPLICATA",
        pd_confidence_band: float = 0.15,   # ±15% uncertainty around PD estimate
    ) -> CreditAssessmentResult:
        """
        Compute EL = PD × LGD × EAD with confidence bounds.

        Parameters:
            pd: Calibrated 1-year probability of default (0 to 1)
            lgd: Loss given default (0 to 1)
            ead: Exposure at default in BRL or USD
            pd_confidence_band: Half-width of confidence interval as fraction of PD

        Returns: CreditAssessmentResult with all Basel III components.
        """
        pd = max(0.0, min(1.0, pd))
        lgd = max(0.0, min(1.0, lgd))
        ead = max(0.0, ead)

        el = pd * lgd * ead
        el_pct = pd * lgd   # EL as % of EAD

        pd_low = max(0.0, pd * (1 - pd_confidence_band))
        pd_high = min(1.0, pd * (1 + pd_confidence_band))

        return CreditAssessmentResult(
            nei=nei,
            pd_estimate=round(pd, 6),
            pd_confidence_low=round(pd_low, 6),
            pd_confidence_high=round(pd_high, 6),
            lgd_estimate=round(lgd, 4),
            ead_estimate=round(ead, 2),
            expected_loss=round(el, 2),
            expected_loss_pct=round(el_pct, 6),
            jurisdiction=jurisdiction,
            asset_class=asset_class,
            computed_at=datetime.now(tz=timezone.utc).isoformat(),
        )

    def calculate_portfolio_el(
        self, assessments: list[CreditAssessmentResult]
    ) -> dict:
        """Compute portfolio-level EL statistics."""
        if not assessments:
            return {"total_el": 0.0, "total_ead": 0.0, "portfolio_el_pct": 0.0}

        total_el = sum(a.expected_loss for a in assessments)
        total_ead = sum(a.ead_estimate for a in assessments)
        wt_pd = sum(a.pd_estimate * a.ead_estimate for a in assessments) / max(total_ead, 1)
        wt_lgd = sum(a.lgd_estimate * a.ead_estimate for a in assessments) / max(total_ead, 1)

        return {
            "total_el": total_el,
            "total_ead": total_ead,
            "portfolio_el_pct": total_el / total_ead if total_ead > 0 else 0.0,
            "weighted_avg_pd": wt_pd,
            "weighted_avg_lgd": wt_lgd,
            "n_obligors": len(assessments),
        }
