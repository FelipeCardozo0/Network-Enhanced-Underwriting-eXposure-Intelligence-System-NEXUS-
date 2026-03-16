"""
FIDC Subordination Adequacy Monte Carlo Engine.

Determines whether the current subordination ratio provides sufficient
credit enhancement to protect the senior cota under stress scenarios.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from nexus.fidc.waterfall import FIDCDeal, FIDCWaterfallSimulator


@dataclass
class SubordinationAnalysisResult:
    cnpj_fundo: str
    current_subordination_ratio: float
    recommended_subordination_ratio: float
    probability_of_senior_loss: float        # P(senior takes principal loss)
    expected_shortfall_brl: float            # E[loss | loss > 0]
    var_99_brl: float                        # 99th percentile loss
    n_simulations: int
    scenarios_with_senior_loss: int
    adequate: bool                           # True if current sub ≥ recommended


class SubordinationMonteCarloEngine:
    """
    Monte Carlo simulation of FIDC subordination adequacy.

    Simulates N paths of pool defaults using a beta distribution calibrated
    to historical FIDC inadimplência data, then runs the waterfall for each path.
    """

    def __init__(self, deal: FIDCDeal, n_simulations: int = 10_000, seed: int = 42):
        self.deal = deal
        self.n_simulations = n_simulations
        self.rng = np.random.default_rng(seed)

    def run(
        self,
        base_default_rate_annual: float,
        default_rate_vol: float = 0.03,
        prepayment_rate_annual: float = 0.05,
        recovery_rate: float = 0.35,
        n_months: int = 36,
    ) -> SubordinationAnalysisResult:
        """
        Run Monte Carlo simulation of subordination adequacy.

        Parameters:
            base_default_rate_annual: Expected annual default rate
            default_rate_vol: Volatility of monthly default rate (std dev)
            prepayment_rate_annual: Annual prepayment rate
            recovery_rate: Recovery rate on defaults (1 - LGD)
            n_months: Simulation horizon in months
        """
        sim = FIDCWaterfallSimulator(self.deal)
        prepay_monthly = [prepayment_rate_annual / 12] * n_months

        senior_losses = []
        for _ in range(self.n_simulations):
            # Sample a default rate path: monthly rates from lognormal
            # Calibrated so E[annualized] ≈ base_default_rate_annual
            monthly_base = base_default_rate_annual / 12
            # Use beta distribution to keep rates in [0, 1]
            alpha = max(1e-3, monthly_base * (1 - monthly_base) / max(default_rate_vol ** 2, 1e-8) - 1) * monthly_base
            beta_param = max(1e-3, alpha * (1 - monthly_base) / max(monthly_base, 1e-8))
            dr_path = self.rng.beta(alpha, beta_param, size=n_months).tolist()

            results = sim.run(dr_path, prepay_monthly, recovery_rate=recovery_rate)
            final_senior_outstanding = results[-1].senior_quota_outstanding_brl
            initial_senior = self.deal.senior_quota_brl
            senior_loss = max(0.0, initial_senior - final_senior_outstanding -
                              sum(r.senior_principal_paid_brl for r in results))
            senior_losses.append(senior_loss)

        senior_losses = np.array(senior_losses)
        prob_loss = float((senior_losses > 0).mean())
        expected_shortfall = float(senior_losses[senior_losses > 0].mean()) if (senior_losses > 0).any() else 0.0
        var_99 = float(np.percentile(senior_losses, 99))

        # Recommend subordination ratio = stress scenario where senior is protected at 99% CI
        # Approximation: add a buffer equal to 99th percentile loss / pool face value
        recommended_sub = (
            self.deal.subordination_ratio
            + var_99 / self.deal.pool_face_value_brl
        )

        return SubordinationAnalysisResult(
            cnpj_fundo=self.deal.cnpj_fundo,
            current_subordination_ratio=self.deal.subordination_ratio,
            recommended_subordination_ratio=min(recommended_sub, 0.50),  # Cap at 50%
            probability_of_senior_loss=prob_loss,
            expected_shortfall_brl=expected_shortfall,
            var_99_brl=var_99,
            n_simulations=self.n_simulations,
            scenarios_with_senior_loss=int((senior_losses > 0).sum()),
            adequate=self.deal.subordination_ratio >= recommended_sub,
        )
