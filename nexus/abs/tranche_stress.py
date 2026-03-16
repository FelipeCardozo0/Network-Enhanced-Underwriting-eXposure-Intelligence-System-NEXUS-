"""
ABS Tranche Stress Engine and Shadow Rating.

Simulates deal cash flows under multiple stress scenarios and assigns
shadow ratings (AAA through B) based on surviving stress levels.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

import numpy as np

from nexus.abs.prepayment import PrepaymentAssumptions, PrepaymentModel


@dataclass
class ABSTranche:
    name: str
    initial_balance_usd: float
    coupon_rate: float         # Annual, decimal (e.g. 0.055 = 5.5%)
    priority: int              # 1 = most senior
    credit_enhancement: float  # % of pool providing credit support to this tranche


@dataclass
class ABSDeal:
    deal_id: str
    asset_class: str            # "auto", "credit_card", "student_loan", etc.
    total_pool_balance_usd: float
    pool_gross_yield: float     # Annual gross yield on pool
    tranches: list[ABSTranche]
    reserve_account_usd: float
    overcollateralization_pct: float   # (pool_balance - notes_balance) / pool_balance
    excess_spread_annual: float        # pool yield - wac - servicing
    servicing_fee: float               # Annual


@dataclass
class TrancheScenarioResult:
    tranche_name: str
    priority: int
    initial_balance_usd: float
    total_loss_usd: float
    ultimate_recovery_pct: float
    first_dollar_loss_month: Optional[int]
    interest_shortfall: bool
    survived: bool


@dataclass
class ScenarioResult:
    scenario: str
    cnl_pct: float
    tranche_results: list[TrancheScenarioResult]
    deal_excess_spread_remaining: float
    performance_trigger_breached: bool
    trigger_breach_month: Optional[int]


@dataclass
class TrancheShadowRating:
    tranche_name: str
    shadow_rating: str           # "AAA", "AA+", "AA", "A+", "A", "BBB", "BB", "B", "NR"
    max_surviving_stress: str
    first_loss_scenario: str
    credit_enhancement_pct: float
    model_notes: str


# Loss timing: fraction of CNL occurring each month under stress
def _stress_loss_timing(n_months: int, stress: bool = False) -> np.ndarray:
    """
    Base: even distribution over months 1-36.
    Stress: 60% in first 18 months, 40% in months 19-36.
    """
    timing = np.zeros(n_months)
    active_months = min(n_months, 36)

    if stress:
        # 60% front-loaded in first 18 months
        first_half = min(18, active_months)
        second_half = active_months - first_half
        for t in range(first_half):
            timing[t] = 0.60 / first_half
        for t in range(first_half, active_months):
            timing[t] = 0.40 / max(second_half, 1)
    else:
        for t in range(active_months):
            timing[t] = 1.0 / active_months

    return timing


class ABSTrancheSE:
    """ABS Tranche Stress Engine."""

    STRESS_SCENARIOS = {
        "base":      1.0,
        "stress_2x": 2.0,
        "stress_3x": 3.0,
        "stress_5x": 5.0,
        "stress_10x": 10.0,
    }

    # Minimum stress multiplier a tranche must survive to earn each shadow rating
    RATING_STRESS_THRESHOLDS = {
        "AAA": "stress_10x",
        "AA":  "stress_5x",
        "A":   "stress_3x",
        "BBB": "stress_3x",
        "BB":  "stress_2x",
        "B":   "base",
    }

    def __init__(self):
        self._pp_model = PrepaymentModel()

    def run_scenario(
        self,
        deal: ABSDeal,
        prepayment_smm: np.ndarray,
        cnl_scenario: float,
        n_months: int = 60,
        is_stress: bool = False,
    ) -> ScenarioResult:
        """
        Simulate deal cash flows under a single CNL scenario.

        cnl_scenario: Cumulative Net Loss as fraction of original pool balance (e.g. 0.08 = 8%)
        """
        # Build monthly loss schedule
        loss_timing = _stress_loss_timing(n_months, stress=is_stress)
        monthly_losses_usd = loss_timing * cnl_scenario * deal.total_pool_balance_usd

        # Initialize balances
        pool_balance = deal.total_pool_balance_usd
        reserve = deal.reserve_account_usd
        tranches_sorted = sorted(deal.tranches, key=lambda t: t.priority)
        tranche_balances = {t.name: t.initial_balance_usd for t in tranches_sorted}
        tranche_losses = {t.name: 0.0 for t in tranches_sorted}
        tranche_interest_shortfalls = {t.name: False for t in tranches_sorted}
        first_loss_months = {t.name: None for t in tranches_sorted}

        trigger_breached = False
        trigger_breach_month = None
        excess_spread_remaining = 0.0

        for t in range(n_months):
            smm = float(prepayment_smm[t]) if t < len(prepayment_smm) else 0.0
            loss_usd = monthly_losses_usd[t]

            # Monthly pool cash flows
            monthly_yield = pool_balance * deal.pool_gross_yield / 12
            prepay_usd = max(0, pool_balance - loss_usd) * smm
            scheduled_principal = pool_balance * 0.02   # Simple 2%/mo scheduled amortization
            total_collections = monthly_yield + prepay_usd + scheduled_principal - loss_usd

            # Servicing fee deducted first
            servicing = pool_balance * deal.servicing_fee / 12
            available = max(0.0, total_collections - servicing)

            # Excess spread
            wac = sum(tr.coupon_rate * tr.initial_balance_usd for tr in deal.tranches) / max(
                sum(tr.initial_balance_usd for tr in deal.tranches), 1
            )
            excess = max(0.0, pool_balance * (deal.pool_gross_yield - wac - deal.servicing_fee) / 12)
            excess_spread_remaining += excess

            # Distribute interest and principal sequentially (senior first)
            for tranche in tranches_sorted:
                bal = tranche_balances[tranche.name]
                if bal <= 0:
                    continue
                interest_due = bal * tranche.coupon_rate / 12
                if available >= interest_due:
                    available -= interest_due
                else:
                    tranche_interest_shortfalls[tranche.name] = True
                    trigger_breached = True
                    if trigger_breach_month is None:
                        trigger_breach_month = t + 1

            # Apply losses to subordinate tranches first (reverse priority)
            remaining_loss = loss_usd
            for tranche in reversed(tranches_sorted):
                if remaining_loss <= 0:
                    break
                absorbed = min(tranche_balances[tranche.name], remaining_loss)
                tranche_balances[tranche.name] -= absorbed
                tranche_losses[tranche.name] += absorbed
                if absorbed > 0 and first_loss_months[tranche.name] is None:
                    first_loss_months[tranche.name] = t + 1
                remaining_loss -= absorbed

            # Update pool balance
            pool_balance = max(0, pool_balance - scheduled_principal - prepay_usd - loss_usd)

        # Build tranche results
        tranche_results = []
        for tranche in tranches_sorted:
            total_loss = tranche_losses[tranche.name]
            recovery_pct = 1 - total_loss / max(tranche.initial_balance_usd, 1)
            tranche_results.append(TrancheScenarioResult(
                tranche_name=tranche.name,
                priority=tranche.priority,
                initial_balance_usd=tranche.initial_balance_usd,
                total_loss_usd=total_loss,
                ultimate_recovery_pct=recovery_pct,
                first_dollar_loss_month=first_loss_months[tranche.name],
                interest_shortfall=tranche_interest_shortfalls[tranche.name],
                survived=total_loss == 0 and not tranche_interest_shortfalls[tranche.name],
            ))

        scenario_name = f"cnl_{cnl_scenario:.2%}"
        return ScenarioResult(
            scenario=scenario_name,
            cnl_pct=cnl_scenario,
            tranche_results=tranche_results,
            deal_excess_spread_remaining=excess_spread_remaining,
            performance_trigger_breached=trigger_breached,
            trigger_breach_month=trigger_breach_month,
        )

    def compute_shadow_ratings(
        self,
        deal: ABSDeal,
        base_cnl: float,
        prepayment_assumptions: PrepaymentAssumptions,
        n_months: int = 60,
    ) -> dict:
        """
        Run all stress scenarios and assign shadow ratings to each tranche.
        """
        smm = self._pp_model.get_smm_array(prepayment_assumptions, n_months)

        all_scenarios: dict[str, ScenarioResult] = {}
        for scenario_name, multiplier in self.STRESS_SCENARIOS.items():
            cnl = base_cnl * multiplier
            is_stress = scenario_name != "base"
            all_scenarios[scenario_name] = self.run_scenario(
                deal, smm, cnl, n_months, is_stress=is_stress
            )

        # Determine shadow rating per tranche
        tranche_ratings = []
        tranches_sorted = sorted(deal.tranches, key=lambda t: t.priority)

        for tranche in tranches_sorted:
            # Find the most severe stress scenario the tranche survives
            max_surviving = "base"
            first_loss_scenario = "none"

            for scenario_name, multiplier in sorted(
                self.STRESS_SCENARIOS.items(), key=lambda x: x[1], reverse=True
            ):
                scenario = all_scenarios[scenario_name]
                tranche_result = next(
                    (tr for tr in scenario.tranche_results if tr.tranche_name == tranche.name), None
                )
                if tranche_result and tranche_result.survived:
                    max_surviving = scenario_name
                    break
                elif first_loss_scenario == "none":
                    first_loss_scenario = scenario_name

            # Map max_surviving to rating
            shadow_rating = "NR"
            for rating, threshold in self.RATING_STRESS_THRESHOLDS.items():
                threshold_mult = self.STRESS_SCENARIOS.get(threshold, 0)
                surviving_mult = self.STRESS_SCENARIOS.get(max_surviving, 0)
                if surviving_mult >= threshold_mult:
                    shadow_rating = rating
                    break

            tranche_ratings.append(TrancheShadowRating(
                tranche_name=tranche.name,
                shadow_rating=shadow_rating,
                max_surviving_stress=max_surviving,
                first_loss_scenario=first_loss_scenario,
                credit_enhancement_pct=tranche.credit_enhancement,
                model_notes=f"Based on base CNL={base_cnl:.1%}, {prepayment_assumptions.model} prepayment",
            ).__dict__)

        # Compute break-even CNL for senior tranche
        senior_tranche = tranches_sorted[0] if tranches_sorted else None
        break_even_cnl = base_cnl
        if senior_tranche:
            for mult in [0.5, 1.0, 2.0, 3.0, 5.0, 8.0, 10.0, 15.0, 20.0]:
                test_cnl = base_cnl * mult
                r = self.run_scenario(deal, smm, test_cnl, n_months, is_stress=True)
                senior_result = next(
                    (tr for tr in r.tranche_results if tr.tranche_name == senior_tranche.name), None
                )
                if senior_result and not senior_result.survived:
                    break_even_cnl = base_cnl * max(0.5, mult - 0.5)
                    break

        base_scenario = all_scenarios["base"]
        return {
            "deal_id": deal.deal_id,
            "as_of_date": str(date.today()),
            "tranche_ratings": tranche_ratings,
            "deal_metrics": {
                "base_case_excess_spread_annual": deal.excess_spread_annual,
                "stress_3x_trigger_breach_month": all_scenarios.get("stress_3x", ScenarioResult(
                    "stress_3x", 0, [], 0, False, None
                )).trigger_breach_month,
                "implied_break_even_cnl": break_even_cnl,
                "base_cnl": base_cnl,
            },
        }
