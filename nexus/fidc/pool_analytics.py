"""
FIDC Pool Analytics: inadimplência forecasting, HHI concentration, and pool statistics.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd


@dataclass
class PoolAnalyticsResult:
    cnpj_fundo: str
    inadimplencia_90d_current: float
    inadimplencia_90d_forecast_3m: float    # 3-month ahead forecast
    inadimplencia_trend: str                # "IMPROVING" | "STABLE" | "DETERIORATING"
    hhi_debtor: float                       # Herfindahl-Hirschman Index by debtor
    hhi_sector: float                       # HHI by sector
    top5_debtor_concentration_pct: float    # % of pool from top 5 debtors
    estimated_remaining_term_months: float
    excess_spread_30d: Optional[float]


class PoolAnalytics:
    """Compute FIDC pool performance metrics and concentration indicators."""

    def compute_hhi(self, exposures: list[float]) -> float:
        """
        Herfindahl-Hirschman Index.
        HHI = Σ (share_i)²
        HHI = 1.0 for monopoly (1 debtor), HHI = 1/n for equal distribution.
        Returns HHI ∈ (0, 1].
        """
        if not exposures or sum(exposures) == 0:
            return 0.0
        total = sum(exposures)
        shares = [e / total for e in exposures]
        return float(sum(s ** 2 for s in shares))

    def concentration_top5(self, exposures: list[float]) -> float:
        """Returns the fraction of total pool held by the top 5 obligors."""
        if not exposures:
            return 0.0
        total = sum(exposures)
        if total == 0:
            return 0.0
        top5 = sorted(exposures, reverse=True)[:5]
        return sum(top5) / total

    def inadimplencia_trend(
        self, history: list[float], window: int = 3
    ) -> str:
        """
        Classify inadimplência trend based on recent slope.
        history: monthly inadimplência rates, most recent last.
        """
        if len(history) < window + 1:
            return "STABLE"
        recent = history[-window:]
        x = np.arange(len(recent))
        slope = float(np.polyfit(x, recent, 1)[0])
        if slope > 0.005:
            return "DETERIORATING"
        if slope < -0.005:
            return "IMPROVING"
        return "STABLE"

    def analyze(
        self,
        cnpj_fundo: str,
        pool_snapshot: dict,
        debtor_exposures: list[float],
        sector_exposures: list[float],
        inadimplencia_history: list[float],
    ) -> PoolAnalyticsResult:
        """
        Run full pool analytics.

        pool_snapshot: latest FIDCPoolSnapshot record
        debtor_exposures: list of exposure amounts by debtor
        sector_exposures: list of exposure amounts by sector CNAE
        inadimplencia_history: list of monthly inadimplencia_90d values
        """
        current_inadimpl = pool_snapshot.get("inadimplencia_90d", 0.0) or 0.0
        hhi_debtor = self.compute_hhi(debtor_exposures)
        hhi_sector = self.compute_hhi(sector_exposures)
        top5 = self.concentration_top5(debtor_exposures)
        trend = self.inadimplencia_trend(inadimplencia_history)

        # Simple linear forecast for 3 months ahead
        if len(inadimplencia_history) >= 3:
            x = np.arange(len(inadimplencia_history))
            slope, intercept = np.polyfit(x, inadimplencia_history, 1)
            forecast_3m = float(intercept + slope * (len(inadimplencia_history) + 3))
            forecast_3m = max(0.0, min(1.0, forecast_3m))
        else:
            forecast_3m = current_inadimpl

        return PoolAnalyticsResult(
            cnpj_fundo=cnpj_fundo,
            inadimplencia_90d_current=current_inadimpl,
            inadimplencia_90d_forecast_3m=forecast_3m,
            inadimplencia_trend=trend,
            hhi_debtor=hhi_debtor,
            hhi_sector=hhi_sector,
            top5_debtor_concentration_pct=top5,
            estimated_remaining_term_months=pool_snapshot.get("pool_term_remaining_months", 24.0) or 24.0,
            excess_spread_30d=pool_snapshot.get("excesso_de_spread"),
        )
