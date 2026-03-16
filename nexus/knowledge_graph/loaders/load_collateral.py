"""Load collateral (Cartório/lien) data into SECURES edges in Neo4j."""

from __future__ import annotations

import uuid

from nexus.knowledge_graph.graph_client import NEXUSGraphClient


async def load_collateral(
    graph: NEXUSGraphClient,
    entity_nei: str,
    collateral_items: list[dict],
) -> int:
    """Create COLLATERAL nodes and SECURES edges for an entity."""
    count = 0
    async with graph.session() as sess:
        for item in collateral_items:
            col_id = item.get("id") or str(uuid.uuid4())
            col_type = item.get("type", "")

            await sess.run(
                """
                MERGE (col:COLLATERAL {id: $id})
                SET col.type = $type,
                    col.description = $description,
                    col.estimated_value = $value,
                    col.encumbrance_count = $enc_count,
                    col.jurisdiction = $jurisdiction
                """,
                id=col_id, type=col_type,
                description=item.get("description", ""),
                value=item.get("estimated_value"),
                enc_count=item.get("encumbrance_count", 0),
                jurisdiction=item.get("jurisdiction", "BR"),
            )
            await sess.run(
                """
                MATCH (c:COMPANY {nei: $nei})
                MATCH (col:COLLATERAL {id: $col_id})
                MERGE (c)-[r:SECURES]->(col)
                SET r.collateral_type = $col_type,
                    r.lien_priority = $lien_priority,
                    r.lien_amount = $lien_amount
                """,
                nei=entity_nei, col_id=col_id, col_type=col_type,
                lien_priority=item.get("lien_priority"),
                lien_amount=item.get("lien_amount"),
            )
            count += 1
    return count
