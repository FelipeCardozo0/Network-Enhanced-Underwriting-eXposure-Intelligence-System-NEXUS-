"""
ABS Sequential and Pro-Rata Waterfall Simulator.

Handles both sequential (senior first) and pro-rata (proportional) payment structures.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from nexus.abs.tranche_stress import ABSDeal, ABSTranche


@dataclass
class ABSWaterfallResult:
    month: int
    pool_balance_usd: float
    total_collections_usd: float
    net_loss_usd: float
    excess_spread_usd: float
    reserve_balance_usd: float
    tranche_payments: dict[str, dict]   # tranche_name → {interest, principal, outstanding}
    trigger_breached: bool


class ABSWaterfallSimulator:
    """
    ABS cash flow waterfall simulator.
    Supports sequential (priority-based) and pro-rata payment structures.
    """

    def __init__(self, deal: ABSDeal, payment_structure: str = "sequential"):
        self.deal = deal
        self.payment_structure = payment_structure  # "sequential" | "pro_rata"

    def run(
        self,
        monthly_losses_pct: np.ndarray,
        monthly_smm: np.ndarray,
        n_months: int = 60,
        overcollat_release_pct: float = 0.0,
    ) -> list[ABSWaterfallResult]:
        """
        Simulate n_months of ABS cash flows.

        monthly_losses_pct: array of monthly net losses as % of pool balance
        monthly_smm: array of monthly SMMs (prepayment rates)
        """
        results = []
        pool_balance = self.deal.total_pool_balance_usd
        reserve = self.deal.reserve_account_usd
        tranches = sorted(self.deal.tranches, key=lambda t: t.priority)
        balances = {t.name: t.initial_balance_usd for t in tranches}
        trigger_on = False

        for t in range(n_months):
            loss_pct = float(monthly_losses_pct[t]) if t < len(monthly_losses_pct) else 0.0
            smm = float(monthly_smm[t]) if t < len(monthly_smm) else 0.0

            # Cash flows
            net_loss = pool_balance * loss_pct
            prepay = (pool_balance - net_loss) * smm
            yield_cash = pool_balance * self.deal.pool_gross_yield / 12
            scheduled_principal = pool_balance * (1 / max(60 - t, 1))  # Simple linear amort
            total_collections = yield_cash + prepay + scheduled_principal - net_loss

            # Servicing
            servicing = pool_balance * self.deal.servicing_fee / 12
            available = max(0.0, total_collections - servicing)

            # Excess spread to reserve / coverage account
            wac = sum(b * tr.coupon_rate for tr, b in zip(tranches, balances.values())) / max(sum(balances.values()), 1)
            excess_spread = max(0.0, pool_balance * (self.deal.pool_gross_yield - wac - self.deal.servicing_fee) / 12)
            reserve = min(reserve + excess_spread * 0.5, self.deal.reserve_account_usd * 2)

            # Check trigger
            if net_loss / max(pool_balance, 1) > 0.05:
                trigger_on = True

            # Pay interest and principal
            tranche_payments = {}
            for tranche in tranches:
                bal = balances[tranche.name]
                if bal <= 0:
                    tranche_payments[tranche.name] = {"interest": 0, "principal": 0, "outstanding": 0}
                    continue
                interest_due = bal * tranche.coupon_rate / 12
                if available >= interest_due:
                    available -= interest_due
                    interest_paid = interest_due
                else:
                    interest_paid = available
                    available = 0.0

                if self.payment_structure == "sequential" or trigger_on:
                    principal_paid = min(available, bal)
                    available -= principal_paid
                else:  # pro_rata
                    total_bal = sum(balances.values())
                    principal_paid = available * (bal / max(total_bal, 1)) if total_bal > 0 else 0.0

                balances[tranche.name] = max(0.0, bal - principal_paid)
                tranche_payments[tranche.name] = {
                    "interest": interest_paid,
                    "principal": principal_paid,
                    "outstanding": balances[tranche.name],
                }

            # Update pool
            pool_balance = max(0.0, pool_balance - scheduled_principal - prepay - net_loss)

            results.append(ABSWaterfallResult(
                month=t + 1,
                pool_balance_usd=pool_balance,
                total_collections_usd=total_collections,
                net_loss_usd=net_loss,
                excess_spread_usd=excess_spread,
                reserve_balance_usd=reserve,
                tranche_payments=tranche_payments,
                trigger_breached=trigger_on,
            ))

        return results
