"""Load supply chain relationships into SUPPLIES edges in Neo4j."""

from __future__ import annotations

from nexus.knowledge_graph.graph_client import NEXUSGraphClient


async def load_supply_relationships(
    graph: NEXUSGraphClient,
    supplier_nei: str,
    customers: list[dict],
) -> int:
    """Create SUPPLIES edges from a supplier to its customers."""
    count = 0
    async with graph.session() as sess:
        for customer in customers:
            customer_nei = customer.get("customer_nei")
            if not customer_nei:
                continue
            await sess.run(
                """
                MATCH (supplier:COMPANY {nei: $supplier_nei})
                MATCH (customer:COMPANY {nei: $customer_nei})
                MERGE (supplier)-[r:SUPPLIES]->(customer)
                SET r.estimated_annual_volume_brl = $volume,
                    r.relationship_since = $since
                """,
                supplier_nei=supplier_nei,
                customer_nei=customer_nei,
                volume=customer.get("annual_volume_brl"),
                since=customer.get("since_date"),
            )
            count += 1
    return count
