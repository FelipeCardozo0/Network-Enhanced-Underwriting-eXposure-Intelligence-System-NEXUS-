"""
ConnectedPartyRiskScore (CPRS) computation.

Formula:
CPRS = 100 × (1 - exp(-λ × Σ_i [weight_i × decay(hop_i) × severity_i]))

λ = 0.15
decay(hop) = 0.5^(hop-1)
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional

from nexus.knowledge_graph.traversal import RiskSignal, classify_signals

_LAMBDA = 0.15

SIGNAL_WEIGHTS: dict[str, dict] = {
    "active_labor_litigation":            {"weight": 1.0, "severity_fn": "log_value_brl"},
    "active_tax_litigation":              {"weight": 1.5, "severity_fn": "log_value_brl"},
    "active_commercial_litigation":       {"weight": 0.8, "severity_fn": "log_value_brl"},
    "regulatory_enforcement_action":      {"weight": 3.0, "severity_fn": "binary"},
    "bankruptcy_filing":                  {"weight": 5.0, "severity_fn": "binary"},
    "credit_bureau_derogatory":           {"weight": 2.0, "severity_fn": "binary"},
    "controlling_shareholder_default":    {"weight": 4.0, "severity_fn": "binary"},
    "reclame_aqui_score_below_4":         {"weight": 0.5, "severity_fn": "binary"},
    "news_sentiment_negative_90d":        {"weight": 0.8, "severity_fn": "magnitude"},
    "recent_ownership_change":            {"weight": 1.2, "severity_fn": "binary"},
    "multiple_related_entity_defaults":   {"weight": 3.5, "severity_fn": "count"},
    "connected_entity_inactive":          {"weight": 0.3, "severity_fn": "binary"},
}

_BANDS = [(75.0, "CRITICAL"), (50.0, "HIGH"), (25.0, "MODERATE"), (0.0, "LOW")]


def _severity(signal: RiskSignal, fn_name: str) -> float:
    if fn_name == "binary":
        return 1.0
    if fn_name == "log_value_brl":
        if signal.value and signal.value > 0:
            return math.log10(max(signal.value, 1000)) / 8.0
        return 0.3
    if fn_name == "magnitude":
        return min(abs(signal.value or 0) / 10.0, 1.0)
    if fn_name == "count":
        return min((signal.value or 1) / 5.0, 1.0)
    return 1.0


def _decay(hop: int) -> float:
    return 0.5 ** (hop - 1)


def _band(score: float) -> str:
    for threshold, label in _BANDS:
        if score >= threshold:
            return label
    return "LOW"


class ConnectedPartyRiskScorer:
    """
    Computes CPRS (0–100) for a given entity using connected-party graph signals.
    """

    def compute(self, nei: str, graph_data: list[dict]) -> dict:
        signals = classify_signals(graph_data)
        breakdown = []
        total_weighted = 0.0

        for signal in signals:
            cfg = SIGNAL_WEIGHTS.get(signal.signal_type, {"weight": 0.5, "severity_fn": "binary"})
            sev = _severity(signal, cfg["severity_fn"])
            w = cfg["weight"]
            d = _decay(signal.hop_distance)
            contribution = w * d * sev
            total_weighted += contribution
            breakdown.append({
                "signal_type": signal.signal_type,
                "node_id": signal.node_id,
                "node_type": signal.node_type,
                "hop_distance": signal.hop_distance,
                "weight": w,
                "decay": d,
                "severity": sev,
                "contribution": contribution,
            })

        raw_score = 100.0 * (1 - math.exp(-_LAMBDA * total_weighted))
        cprs = round(min(raw_score, 100.0), 2)
        max_hop = max((s.hop_distance for s in signals), default=0)

        return {
            "nei": nei,
            "cprs": cprs,
            "cprs_band": _band(cprs),
            "signal_breakdown": sorted(breakdown, key=lambda x: x["contribution"], reverse=True),
            "direct_signals": [b for b in breakdown if b["hop_distance"] == 1],
            "max_hop_distance": max_hop,
            "computed_at": datetime.now(tz=timezone.utc).isoformat(),
        }
