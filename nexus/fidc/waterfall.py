"""
FIDC Payment Waterfall Simulator.

Implements the exact payment mechanics defined in a FIDC's Regulamento.
Supports both standard and turbo/sequential amortization modes.

STEP-BY-STEP WATERFALL (in order):
1.  Scheduled collections = pool_outstanding × (1 + yield/12)
2.  Apply defaults: defaulted = pool × default_rate
3.  Apply prepayments: prepaid = (pool - defaulted) × prepayment_rate
4.  Gross collections = scheduled - defaulted + prepaid
5.  Add recoveries from t-recovery_lag defaults × recovery_rate
6.  Deduct expenses (adm + custodia + auditoria + gestao) × pool / 12
7.  Top up reserve account to target
8.  Check performance triggers → switch to SEQUENTIAL if breached
9.  Pay senior interest: senior × (CDI_monthly + spread/12)
10. Pay principal: SEQUENTIAL (senior first) or PRO_RATA (proportional)
11. Excess spread = residual cash → retain or distribute to sub
12. Update balances
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np


@dataclass
class FIDCDeal:
    """Complete parameterization of a FIDC deal."""
    cnpj_fundo: str
    nome_fundo: str
    tipo: str               # "ABERTO" | "FECHADO"
    classe: str             # "SIMPLES" | "PADRONIZADO" | "NAO_PADRONIZADO"

    # Pool
    pool_face_value_brl: float
    pool_yield_annual: float    # Gross pool yield (e.g. 0.22 = 22%)
    pool_term_months: int
    asset_class: str            # "DUPLICATA" | "CREDITO_CONSIGNADO" | "CARTAO" | "AGRO" | "CCB"
    amortization_type: str      # "PRO_RATA" | "SEQUENTIAL" | "BULLET"

    # Quotas
    senior_quota_brl: float
    senior_target_return: str   # e.g. "CDI+2.5%" or "13.5%"
    subordination_ratio: float  # sub_quota / pool_face_value

    # Fees (annual rates)
    taxa_administracao: float
    taxa_custodia: float
    taxa_auditoria: float
    taxa_gestao: float

    # Reserves
    reserve_account_target_brl: float
    reserve_account_balance_brl: float = 0.0

    # Triggers
    inadimplencia_trigger_pct: float = 0.05   # e.g. 5%
    subordination_floor_pct: float = 0.10     # e.g. 10%

    # CDI daily rate (default ~11% annual)
    cdi_daily: float = 0.000415


@dataclass
class WaterfallResult:
    month: int
    gross_collections_brl: float
    defaulted_brl: float
    recovery_brl: float
    expense_deductions_brl: float
    reserve_top_up_brl: float
    senior_interest_paid_brl: float
    senior_principal_paid_brl: float
    sub_distribution_brl: float
    excess_spread_brl: float
    senior_quota_outstanding_brl: float
    sub_quota_outstanding_brl: float
    pool_outstanding_brl: float
    reserve_balance_brl: float
    inadimplencia_90d_pct: float
    trigger_breached: bool
    distribution_mode: str   # "PRO_RATA" | "SEQUENTIAL"


def _parse_spread(return_str: str) -> float:
    """
    Parse senior target return to annual spread over CDI.
    'CDI+2.5%' → 0.025
    '13.5%' → treat as fixed rate minus estimated CDI (11%) → 0.025
    'CDI' → 0.0
    """
    s = str(return_str).strip().upper()
    if "CDI+" in s:
        try:
            spread_str = s.split("CDI+")[1].replace("%", "").strip()
            return float(spread_str) / 100
        except (IndexError, ValueError):
            return 0.02
    elif s.startswith("CDI"):
        return 0.0
    else:
        # Fixed rate — subtract assumed CDI of 11%
        try:
            fixed = float(s.replace("%", "")) / 100
            return max(0.0, fixed - 0.11)
        except ValueError:
            return 0.02


class FIDCWaterfallSimulator:
    """
    Simulates monthly FIDC cash flows through the payment waterfall.
    """

    def __init__(self, deal: FIDCDeal):
        self.deal = deal

    def run(
        self,
        default_rate_monthly: list[float],
        prepayment_rate_monthly: list[float],
        recovery_lag_months: int = 6,
        recovery_rate: float = 0.35,
    ) -> list[WaterfallResult]:
        """
        Simulate month-by-month cash flows.

        Parameters:
            default_rate_monthly: Monthly default rate on pool (fraction of outstanding)
            prepayment_rate_monthly: Monthly prepayment rate (CPR equivalent)
            recovery_lag_months: Months before recovered cash arrives
            recovery_rate: Recovery on defaulted amounts (1 - LGD)

        Returns: List of WaterfallResult, one per month.
        """
        results = []
        pool_outstanding = self.deal.pool_face_value_brl
        senior_outstanding = self.deal.senior_quota_brl
        sub_outstanding = pool_outstanding * self.deal.subordination_ratio
        reserve_balance = self.deal.reserve_account_balance_brl
        deferred_defaults: dict[int, float] = {}
        distribution_mode = self.deal.amortization_type if self.deal.amortization_type != "BULLET" else "PRO_RATA"
        rolling_defaults: list[float] = []
        senior_spread = _parse_spread(self.deal.senior_target_return)

        for t, (dr, pr) in enumerate(zip(default_rate_monthly, prepayment_rate_monthly)):
            # Step 1-2: Scheduled collections and defaults
            scheduled = pool_outstanding * (1 + self.deal.pool_yield_annual / 12)
            defaulted = pool_outstanding * dr
            # Step 3: Prepayments on non-defaulted balance
            prepaid = (pool_outstanding - defaulted) * pr
            # Step 4: Gross collections
            gross_collections = scheduled - defaulted + prepaid
            # Step 5: Recoveries (lagged)
            deferred_defaults[t] = defaulted
            recovery = deferred_defaults.get(t - recovery_lag_months, 0.0) * recovery_rate
            gross_collections += recovery

            # Step 6: Expenses
            annual_expense_rate = (
                self.deal.taxa_administracao
                + self.deal.taxa_custodia
                + self.deal.taxa_auditoria
                + self.deal.taxa_gestao
            )
            expenses = pool_outstanding * annual_expense_rate / 12
            available = max(0.0, gross_collections - expenses)

            # Step 7: Reserve top-up
            reserve_gap = max(0.0, self.deal.reserve_account_target_brl - reserve_balance)
            reserve_top_up = min(reserve_gap, available)
            reserve_balance += reserve_top_up
            available -= reserve_top_up

            # Step 8: Trigger check
            rolling_defaults.append(defaulted)
            if len(rolling_defaults) > 3:
                rolling_defaults.pop(0)
            pool_3m_base = self.deal.pool_face_value_brl
            inadimplencia_90d = sum(rolling_defaults) / pool_3m_base if pool_3m_base > 0 else 0.0
            trigger_breached = inadimplencia_90d > self.deal.inadimplencia_trigger_pct
            if trigger_breached:
                distribution_mode = "SEQUENTIAL"

            # Step 9: Senior interest
            cdi_monthly = (1 + self.deal.cdi_daily) ** 21 - 1
            senior_interest = senior_outstanding * (cdi_monthly + senior_spread / 12)
            senior_interest = min(senior_interest, available)
            available -= senior_interest

            # Step 10: Principal payments
            sub_quota_brl = pool_outstanding * self.deal.subordination_ratio
            sub_ratio_current = sub_quota_brl / max(pool_outstanding, 1.0)

            if distribution_mode == "SEQUENTIAL" or sub_ratio_current < self.deal.subordination_floor_pct:
                senior_principal = min(available, senior_outstanding)
                available -= senior_principal
                sub_distribution = 0.0
            else:
                total_quota = senior_outstanding + sub_outstanding
                if total_quota > 0:
                    sr_frac = senior_outstanding / total_quota
                    senior_principal = available * sr_frac
                    sub_distribution = available - senior_principal
                    available = 0.0
                else:
                    senior_principal = 0.0
                    sub_distribution = 0.0

            # Step 11: Excess spread
            excess_spread = max(0.0, available)

            # Step 12: Update balances
            pool_amort = defaulted + prepaid + max(0, scheduled - pool_outstanding - defaulted - prepaid)
            pool_outstanding = max(0.0, pool_outstanding - pool_amort)
            senior_outstanding = max(0.0, senior_outstanding - senior_principal)
            # Sub absorbs losses first; excess spread accretes partially
            sub_outstanding = max(0.0, sub_outstanding - sub_distribution - max(0, defaulted - excess_spread) * 0.5 + excess_spread * 0.5)

            results.append(WaterfallResult(
                month=t + 1,
                gross_collections_brl=gross_collections,
                defaulted_brl=defaulted,
                recovery_brl=recovery,
                expense_deductions_brl=expenses,
                reserve_top_up_brl=reserve_top_up,
                senior_interest_paid_brl=senior_interest,
                senior_principal_paid_brl=senior_principal,
                sub_distribution_brl=sub_distribution,
                excess_spread_brl=excess_spread,
                senior_quota_outstanding_brl=senior_outstanding,
                sub_quota_outstanding_brl=sub_outstanding,
                pool_outstanding_brl=pool_outstanding,
                reserve_balance_brl=reserve_balance,
                inadimplencia_90d_pct=inadimplencia_90d,
                trigger_breached=trigger_breached,
                distribution_mode=distribution_mode,
            ))

        return results

    def compute_senior_irr(self, results: list[WaterfallResult]) -> float:
        """Compute realized annualized IRR for the senior cota."""
        from scipy.optimize import brentq

        cash_flows = [-self.deal.senior_quota_brl]
        for r in results:
            cash_flows.append(r.senior_interest_paid_brl + r.senior_principal_paid_brl)
        # Terminal: add any remaining outstanding balance (assumed recovered at par)
        if results:
            cash_flows[-1] += results[-1].senior_quota_outstanding_brl

        def npv(rate):
            return sum(cf / (1 + rate) ** t for t, cf in enumerate(cash_flows))

        try:
            monthly_irr = brentq(npv, -0.5, 10.0, maxiter=1000)
            return (1 + monthly_irr) ** 12 - 1
        except (ValueError, RuntimeError):
            return float("nan")
