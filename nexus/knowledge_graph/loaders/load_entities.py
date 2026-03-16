"""Load canonical entity records from entity_registry into Neo4j COMPANY nodes."""

from __future__ import annotations

import sqlalchemy as sa

from nexus.knowledge_graph.graph_client import NEXUSGraphClient


async def load_entities_to_graph(
    graph: NEXUSGraphClient,
    engine: sa.Engine,
    batch_size: int = 500,
) -> int:
    """Read all entities from Postgres and upsert as COMPANY nodes in Neo4j."""
    count = 0
    with engine.connect() as conn:
        result = conn.execute(
            sa.text("SELECT * FROM entity_registry WHERE is_individual = FALSE")
        )
        rows = result.fetchall()
        keys = list(result.keys())

    for row in rows:
        entity = dict(zip(keys, row))
        nei = str(entity["nei"])
        props = {
            "canonical_name": entity.get("canonical_name", ""),
            "jurisdiction": entity.get("jurisdiction", ""),
            "industry_code": entity.get("industry_code", ""),
            "registration_status": entity.get("registration_status", ""),
            "primary_cnpj": entity.get("primary_cnpj"),
            "primary_ein": entity.get("primary_ein"),
        }
        props = {k: v for k, v in props.items() if v is not None}
        await graph.upsert_company(nei=nei, properties=props)
        count += 1

    return count
