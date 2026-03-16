"""
FIDC Originator Underwriting Scorecard.

5-module scoring framework for assessing a FIDC originator/cedente:
1. Financial Health (30% weight)
2. Operational Quality (20% weight)
3. Portfolio Performance (25% weight)
4. Legal & Compliance (15% weight)
5. Strategic / Connected-Party Risk (10% weight)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class OriginatorScorecardResult:
    nei: str
    total_score: float              # 0–100
    grade: str                      # A+, A, B+, B, C, D, F
    module_scores: dict[str, float]  # module_name → score (0–100)
    recommendation: str             # "APPROVE" | "APPROVE_MONITORED" | "REFER" | "DECLINE"
    key_concerns: list[str]
    key_strengths: list[str]


GRADE_THRESHOLDS = [
    (90, "A+"),
    (80, "A"),
    (70, "B+"),
    (60, "B"),
    (50, "C"),
    (40, "D"),
    (0,  "F"),
]

MODULE_WEIGHTS = {
    "financial_health":    0.30,
    "operational_quality": 0.20,
    "portfolio_performance": 0.25,
    "legal_compliance":    0.15,
    "strategic_risk":      0.10,
}


def _grade(score: float) -> str:
    for threshold, label in GRADE_THRESHOLDS:
        if score >= threshold:
            return label
    return "F"


def _recommendation(score: float) -> str:
    if score >= 70:
        return "APPROVE"
    if score >= 55:
        return "APPROVE_MONITORED"
    if score >= 40:
        return "REFER"
    return "DECLINE"


class OriginatorScorecard:
    """
    5-module originator underwriting scorecard.
    Each module produces a 0–100 score; final = weighted average.
    """

    def score_financial_health(self, financial_features: dict) -> tuple[float, list[str], list[str]]:
        """Module 1: Financial Health (30%)"""
        score = 50.0   # Neutral baseline
        concerns, strengths = [], []

        dscr = financial_features.get("dscr", 1.0) or 1.0
        if dscr >= 2.0:
            score += 20; strengths.append(f"Strong DSCR of {dscr:.1f}x")
        elif dscr >= 1.25:
            score += 10
        elif dscr < 1.0:
            score -= 20; concerns.append(f"DSCR {dscr:.2f} below 1.0x — negative cash flow coverage")

        leverage = financial_features.get("net_debt_ebitda", 3.0) or 3.0
        if leverage <= 2.0:
            score += 10; strengths.append(f"Low leverage: {leverage:.1f}x Net Debt/EBITDA")
        elif leverage >= 5.0:
            score -= 15; concerns.append(f"High leverage: {leverage:.1f}x Net Debt/EBITDA")

        current_ratio = financial_features.get("current_ratio", 1.5) or 1.5
        if current_ratio >= 1.5:
            score += 5
        elif current_ratio < 1.0:
            score -= 10; concerns.append("Current ratio below 1.0 — potential liquidity stress")

        revenue_growth = financial_features.get("revenue_growth_yoy", 0.0) or 0.0
        if revenue_growth >= 0.1:
            score += 5; strengths.append(f"Revenue growing {revenue_growth:.0%} YoY")
        elif revenue_growth < -0.1:
            score -= 10; concerns.append(f"Revenue declining {abs(revenue_growth):.0%} YoY")

        return max(0.0, min(100.0, score)), concerns, strengths

    def score_portfolio_performance(self, pool_features: dict) -> tuple[float, list[str], list[str]]:
        """Module 3: Portfolio Performance (25%)"""
        score = 50.0
        concerns, strengths = [], []

        inadimpl = pool_features.get("inadimplencia_90d", 0.03) or 0.03
        if inadimpl < 0.02:
            score += 20; strengths.append(f"Low inadimplência: {inadimpl:.1%}")
        elif inadimpl < 0.05:
            score += 5
        elif inadimpl > 0.10:
            score -= 20; concerns.append(f"High inadimplência: {inadimpl:.1%}")
        elif inadimpl > 0.07:
            score -= 10; concerns.append(f"Elevated inadimplência: {inadimpl:.1%}")

        sub_ratio = pool_features.get("subordination_ratio", 0.15) or 0.15
        if sub_ratio >= 0.25:
            score += 15; strengths.append(f"Strong subordination: {sub_ratio:.0%}")
        elif sub_ratio < 0.10:
            score -= 15; concerns.append(f"Thin subordination buffer: {sub_ratio:.0%}")

        return max(0.0, min(100.0, score)), concerns, strengths

    def score_legal_compliance(self, litigation_features: dict) -> tuple[float, list[str], list[str]]:
        """Module 4: Legal & Compliance (15%)"""
        score = 70.0   # Start with neutral-positive assumption
        concerns, strengths = [], []

        ler = litigation_features.get("ler", 0.0) or 0.0
        if ler > 0.5:
            score -= 30; concerns.append(f"Litigation exposure ratio of {ler:.0%} — exceeds equity")
        elif ler > 0.2:
            score -= 15; concerns.append(f"Material litigation exposure: LER {ler:.0%}")

        if litigation_features.get("has_regulatory_action"):
            score -= 25; concerns.append("Active regulatory enforcement action (CVM/BACEN/CADE)")

        if litigation_features.get("active_tax_cases", 0) > 5:
            score -= 10; concerns.append("Multiple active tax litigation cases")

        return max(0.0, min(100.0, score)), concerns, strengths

    def score_strategic_risk(self, graph_features: dict) -> tuple[float, list[str], list[str]]:
        """Module 5: Strategic / Connected-Party Risk (10%)"""
        cprs = graph_features.get("cprs", 50.0) or 50.0
        score = 100.0 - cprs
        concerns, strengths = [], []

        if cprs > 75:
            concerns.append(f"CRITICAL connected-party risk score: {cprs:.0f}/100")
        elif cprs > 50:
            concerns.append(f"Elevated connected-party risk: {cprs:.0f}/100")
        elif cprs < 25:
            strengths.append(f"Clean connected-party profile: {cprs:.0f}/100")

        if graph_features.get("ubo_has_default"):
            score -= 20; concerns.append("UBO/controlling shareholder has default history")
        if graph_features.get("ownership_change_90d"):
            score -= 10; concerns.append("Ownership change in last 90 days — flag for investigation")

        return max(0.0, min(100.0, score)), concerns, strengths

    def score(
        self,
        nei: str,
        financial_features: dict,
        operational_features: dict,
        pool_features: dict,
        litigation_features: dict,
        graph_features: dict,
    ) -> OriginatorScorecardResult:
        """Run all 5 modules and compute weighted total score."""
        all_concerns: list[str] = []
        all_strengths: list[str] = []
        module_scores: dict[str, float] = {}

        fin_score, fin_concerns, fin_strengths = self.score_financial_health(financial_features)
        module_scores["financial_health"] = fin_score
        all_concerns.extend(fin_concerns); all_strengths.extend(fin_strengths)

        # Module 2: Operational Quality — placeholder (requires on-site diligence data)
        ops_score = operational_features.get("operational_quality_score", 65.0) or 65.0
        module_scores["operational_quality"] = ops_score

        port_score, port_concerns, port_strengths = self.score_portfolio_performance(pool_features)
        module_scores["portfolio_performance"] = port_score
        all_concerns.extend(port_concerns); all_strengths.extend(port_strengths)

        leg_score, leg_concerns, leg_strengths = self.score_legal_compliance(litigation_features)
        module_scores["legal_compliance"] = leg_score
        all_concerns.extend(leg_concerns); all_strengths.extend(leg_strengths)

        strat_score, strat_concerns, strat_strengths = self.score_strategic_risk(graph_features)
        module_scores["strategic_risk"] = strat_score
        all_concerns.extend(strat_concerns); all_strengths.extend(strat_strengths)

        total = sum(
            module_scores[k] * MODULE_WEIGHTS[k] for k in MODULE_WEIGHTS
        )

        return OriginatorScorecardResult(
            nei=nei,
            total_score=round(total, 1),
            grade=_grade(total),
            module_scores=module_scores,
            recommendation=_recommendation(total),
            key_concerns=all_concerns[:5],  # Top 5 concerns
            key_strengths=all_strengths[:3],
        )
