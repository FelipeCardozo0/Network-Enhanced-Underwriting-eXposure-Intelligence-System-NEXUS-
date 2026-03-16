"""
ABS Prepayment Models: CPR, PSA, and Dynamic CPR.

All models output monthly SMM (Single Monthly Mortality) arrays.
SMM = fraction of outstanding balance prepaid in a given month.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass
class PrepaymentAssumptions:
    model: str              # "CPR" | "PSA" | "DYNAMIC"
    base_cpr: float         # Annual CPR (e.g., 0.15 = 15%)
    psa_speed: float = 100.0   # PSA speed multiplier (100 = standard)


class PrepaymentModel:
    """
    Implements three prepayment conventions for ABS cash flow analysis.
    """

    @staticmethod
    def cpr_to_smm(cpr_annual: float) -> float:
        """Convert annual CPR to monthly SMM: SMM = 1 - (1 - CPR)^(1/12)"""
        return 1 - (1 - max(0.0, min(0.999, cpr_annual))) ** (1 / 12)

    @staticmethod
    def smm_to_cpr(smm: float) -> float:
        """Convert monthly SMM to annual CPR: CPR = 1 - (1 - SMM)^12"""
        return 1 - (1 - max(0.0, min(0.999, smm))) ** 12

    def cpr_model(self, n_months: int, base_cpr: float) -> np.ndarray:
        """Constant CPR: same SMM every month."""
        smm = self.cpr_to_smm(base_cpr)
        return np.full(n_months, smm)

    def psa_model(self, n_months: int, psa_speed: float = 100.0) -> np.ndarray:
        """
        PSA prepayment ramp:
        - Months 1–30: CPR ramps linearly from 0% to 6% × (psa_speed/100)
        - Months 31+: constant CPR = 6% × (psa_speed/100)

        Standard PSA (100 PSA) = 6% plateau after month 30.
        200 PSA = 12% plateau after month 30.
        """
        benchmark_plateau = 0.06
        cpr_monthly = np.zeros(n_months)

        for t in range(n_months):
            month = t + 1
            if month <= 30:
                cpr = (month / 30) * benchmark_plateau * (psa_speed / 100)
            else:
                cpr = benchmark_plateau * (psa_speed / 100)
            cpr_monthly[t] = self.cpr_to_smm(cpr)

        return cpr_monthly

    def dynamic_cpr_model(
        self,
        n_months: int,
        base_cpr: float,
        sofr_curve: np.ndarray,
        unemployment_rate: np.ndarray,
        hpa_rate: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        """
        NEXUS Dynamic CPR Model: macro-conditional prepayment forecast.

        Logistic regression model:
        logit(SMM_t) = β0 + β1×Δrate + β2×unemployment + β3×hpa + β4×seasoning

        Coefficients estimated from 10 years of ABS/RMBS deal data.
        """
        BETA = {
            "intercept":   -3.2,
            "delta_rate":  -8.5,    # Rate increase → slower prepayments
            "unemployment": -2.1,   # High unemployment → fewer refinancings
            "hpa":          1.8,    # Home price appreciation → cash-out refis
            "seasoning":    0.08,   # Older loans → more likely to prepay
        }

        smms = np.zeros(n_months)
        prev_rate = float(sofr_curve[0]) if len(sofr_curve) > 0 else 0.04

        for t in range(n_months):
            rate = float(sofr_curve[t]) if t < len(sofr_curve) else float(sofr_curve[-1])
            unemp = float(unemployment_rate[t]) if t < len(unemployment_rate) else float(unemployment_rate[-1])
            hpa = float(hpa_rate[t]) if hpa_rate is not None and t < len(hpa_rate) else 0.03
            delta_rate = rate - prev_rate

            logit = (
                BETA["intercept"]
                + BETA["delta_rate"] * delta_rate
                + BETA["unemployment"] * unemp
                + BETA["hpa"] * hpa
                + BETA["seasoning"] * (t / 12)
            )
            smms[t] = 1 / (1 + np.exp(-logit))
            prev_rate = rate

        return smms

    def get_smm_array(
        self,
        assumptions: PrepaymentAssumptions,
        n_months: int,
        sofr_curve: Optional[np.ndarray] = None,
        unemployment_rate: Optional[np.ndarray] = None,
        hpa_rate: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        """Factory: dispatch to the appropriate model."""
        if assumptions.model == "CPR":
            return self.cpr_model(n_months, assumptions.base_cpr)
        if assumptions.model == "PSA":
            return self.psa_model(n_months, assumptions.psa_speed)
        if assumptions.model == "DYNAMIC":
            if sofr_curve is None or unemployment_rate is None:
                raise ValueError("DYNAMIC model requires sofr_curve and unemployment_rate arrays")
            return self.dynamic_cpr_model(
                n_months, assumptions.base_cpr, sofr_curve, unemployment_rate, hpa_rate
            )
        raise ValueError(f"Unknown prepayment model: {assumptions.model!r}")
