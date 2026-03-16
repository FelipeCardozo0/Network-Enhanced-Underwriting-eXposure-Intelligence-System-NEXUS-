"""N-hop risk signal classification from Neo4j traversal records."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class RiskSignal:
    node_id: str
    node_type: str
    signal_type: str
    hop_distance: int
    value: Optional[float] = None
    description: str = ""


def classify_signals(graph_records: list[dict]) -> list[RiskSignal]:
    """Convert raw Neo4j traversal records into typed RiskSignal objects."""
    signals = []
    for rec in graph_records:
        hop = rec.get("hop_distance", 1)
        node_labels = rec.get("node_labels", [])

        if "LITIGATION" in node_labels:
            if rec.get("is_labor"):
                signals.append(RiskSignal(
                    node_id=rec.get("process_number", ""),
                    node_type="LITIGATION",
                    signal_type="active_labor_litigation",
                    hop_distance=hop,
                    value=rec.get("estimated_value"),
                ))
            if rec.get("is_tax"):
                signals.append(RiskSignal(
                    node_id=rec.get("process_number", ""),
                    node_type="LITIGATION",
                    signal_type="active_tax_litigation",
                    hop_distance=hop,
                    value=rec.get("estimated_value"),
                ))
            if not rec.get("is_labor") and not rec.get("is_tax"):
                signals.append(RiskSignal(
                    node_id=rec.get("process_number", ""),
                    node_type="LITIGATION",
                    signal_type="active_commercial_litigation",
                    hop_distance=hop,
                    value=rec.get("estimated_value"),
                ))

        elif "COMPANY" in node_labels:
            status = (rec.get("status") or "").upper()
            if status in ("INAPTA", "BAIXADA", "INACTIVE"):
                signals.append(RiskSignal(
                    node_id=rec.get("nei", ""),
                    node_type="COMPANY",
                    signal_type="connected_entity_inactive",
                    hop_distance=hop,
                ))
            if status == "FALENCIA":
                signals.append(RiskSignal(
                    node_id=rec.get("nei", ""),
                    node_type="COMPANY",
                    signal_type="bankruptcy_filing",
                    hop_distance=hop,
                ))

    return signals
