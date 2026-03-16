"""Load CNJ/PACER litigation data into LITIGATES edges in Neo4j."""

from __future__ import annotations

from nexus.knowledge_graph.graph_client import NEXUSGraphClient


async def load_litigation(
    graph: NEXUSGraphClient,
    entity_nei: str,
    cases: list[dict],
) -> int:
    """Create LITIGATION nodes and LITIGATES edges for an entity."""
    count = 0
    for case in cases:
        process_number = case.get("process_number", "")
        if not process_number:
            continue

        lit_props = {
            "tribunal": case.get("tribunal", ""),
            "class_code": case.get("class_code", ""),
            "filing_date": str(case.get("filing_date", "")) if case.get("filing_date") else None,
            "estimated_value": case.get("estimated_value_brl"),
            "status": case.get("status", ""),
            "is_labor": case.get("is_labor", False),
            "is_tax": case.get("is_tax", False),
            "jurisdiction": case.get("jurisdiction", "BR"),
        }

        role = "DEFENDANT"
        for party in case.get("parties", []):
            if party.get("cpf_cnpj"):
                role = party.get("type", "DEFENDANT")
                break

        await graph.upsert_litigates(
            entity_nei=entity_nei,
            process_number=process_number,
            role=role,
            litigation_props=lit_props,
        )
        count += 1

    return count
