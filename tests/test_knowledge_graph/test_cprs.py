"""
Tests for ConnectedPartyRiskScore (CPRS).

- Clean entity → CPRS < 5
- Direct labor litigation → CPRS increases
- Distance decay (hop=3 < hop=1)
- Bankruptcy at hop=1 → CPRS > 75
"""

from __future__ import annotations

import pytest

from nexus.knowledge_graph.cprs import ConnectedPartyRiskScorer


def _make_graph_data(
    hop: int = 1,
    is_labor: bool = True,
    is_tax: bool = False,
    value: float = 500_000.0,
    status: str = "EM_ANDAMENTO",
) -> list[dict]:
    return [{
        "nei": None,
        "process_number": "0001234-12.2023.8.26.0100",
        "cpf_hash": None,
        "node_labels": ["LITIGATION"],
        "hop_distance": hop,
        "status": status,
        "is_labor": is_labor,
        "is_tax": is_tax,
        "estimated_value": value,
        "name": None,
    }]


class TestCPRS:

    def setup_method(self):
        self.scorer = ConnectedPartyRiskScorer()

    def test_clean_entity_zero_cprs(self):
        result = self.scorer.compute("nei-001", [])
        assert result["cprs"] < 5.0
        assert result["cprs_band"] == "LOW"

    def test_clean_entity_zero_signals(self):
        result = self.scorer.compute("nei-001", [])
        assert result["signal_breakdown"] == []
        assert result["direct_signals"] == []
        assert result["max_hop_distance"] == 0

    def test_direct_labor_litigation_increases_cprs(self):
        clean = self.scorer.compute("nei-001", [])
        lit = self.scorer.compute("nei-001", _make_graph_data(hop=1, is_labor=True, value=5_000_000.0))
        assert lit["cprs"] > clean["cprs"]
        assert lit["cprs"] > 5.0

    def test_distance_decay(self):
        hop1 = self.scorer.compute("nei-001", _make_graph_data(hop=1, is_labor=True, value=1_000_000.0))
        hop3 = self.scorer.compute("nei-001", _make_graph_data(hop=3, is_labor=True, value=1_000_000.0))
        assert hop1["cprs"] > hop3["cprs"]

    def test_bankruptcy_maximum_signal(self):
        graph_data = [{
            "nei": "bankrupt-entity-nei",
            "process_number": None,
            "cpf_hash": None,
            "node_labels": ["COMPANY"],
            "hop_distance": 1,
            "status": "FALENCIA",
            "is_labor": False,
            "is_tax": False,
            "estimated_value": None,
            "name": "BANKRUPT CORP LTDA",
        }]
        result = self.scorer.compute("nei-test", graph_data)
        assert result["cprs"] > 75.0
        assert result["cprs_band"] == "CRITICAL"

    def test_cprs_band_low(self):
        result = self.scorer.compute("nei-001", [])
        assert result["cprs_band"] == "LOW"

    def test_cprs_result_structure(self):
        result = self.scorer.compute("nei-001", [])
        expected_keys = {"nei", "cprs", "cprs_band", "signal_breakdown",
                         "direct_signals", "max_hop_distance", "computed_at"}
        assert expected_keys.issubset(result.keys())

    def test_cprs_never_exceeds_100(self):
        graph_data = []
        for i in range(20):
            graph_data.append({
                "nei": f"entity-{i}",
                "process_number": None,
                "cpf_hash": None,
                "node_labels": ["COMPANY"],
                "hop_distance": 1,
                "status": "FALENCIA",
                "is_labor": False,
                "is_tax": False,
                "estimated_value": 100_000_000.0,
                "name": f"BANKRUPT {i}",
            })
        result = self.scorer.compute("nei-001", graph_data)
        assert result["cprs"] <= 100.0

    def test_tax_litigation_higher_weight_than_labor(self):
        labor = self.scorer.compute("nei-001", _make_graph_data(hop=1, is_labor=True, is_tax=False, value=1_000_000.0))
        tax = self.scorer.compute("nei-001", _make_graph_data(hop=1, is_labor=False, is_tax=True, value=1_000_000.0))
        assert tax["cprs"] > labor["cprs"]
