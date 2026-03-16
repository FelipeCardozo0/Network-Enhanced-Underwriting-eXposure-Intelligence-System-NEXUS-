"""
NEXUSGraphClient — async Neo4j driver wrapper with connection pooling.

LGPD compliance: raw CPF values are NEVER stored in the graph.
All individuals are stored with hashed identifiers only.
"""

from __future__ import annotations

import hashlib
from contextlib import asynccontextmanager
from typing import Optional

from neo4j import AsyncGraphDatabase

_CPF_SALT = "nexus-cpf-salt-2024"  # In production: load from secrets manager


def _hash_cpf(cpf: str) -> str:
    """One-way SHA-256 hash of CPF for LGPD compliance."""
    return hashlib.sha256(f"{_CPF_SALT}:{cpf}".encode()).hexdigest()


class NEXUSGraphClient:
    """Async Neo4j driver wrapper with connection pooling and query helpers."""

    def __init__(self, uri: str, user: str, password: str):
        self._driver = AsyncGraphDatabase.driver(
            uri, auth=(user, password), max_connection_pool_size=50
        )

    async def close(self):
        await self._driver.close()

    @asynccontextmanager
    async def session(self):
        async with self._driver.session() as sess:
            yield sess

    async def upsert_company(self, nei: str, properties: dict) -> None:
        async with self.session() as sess:
            await sess.run(
                "MERGE (c:COMPANY {nei: $nei}) SET c += $props",
                nei=nei, props=properties,
            )

    async def upsert_individual(self, cpf_raw: str, properties: dict) -> None:
        """NEVER stores raw CPF — LGPD compliance."""
        cpf_hash = _hash_cpf(cpf_raw)
        safe_props = {k: v for k, v in properties.items()
                      if k not in ("cpf", "cpf_cnpj", "ssn")}
        safe_props["cpf_hash"] = cpf_hash
        async with self.session() as sess:
            await sess.run(
                "MERGE (i:INDIVIDUAL {cpf_hash: $cpf_hash}) SET i += $props",
                cpf_hash=cpf_hash, props=safe_props,
            )

    async def upsert_controls(
        self,
        controller_id: str,
        controller_type: str,
        controlled_nei: str,
        ownership_pct: Optional[float],
        since_date: Optional[str],
        role: str = "",
        is_ubo: bool = False,
    ) -> None:
        merge_key = "nei" if controller_type == "COMPANY" else "cpf_hash"
        async with self.session() as sess:
            await sess.run(
                f"""
                MATCH (ctrl:{controller_type} {{{merge_key}: $controller_id}})
                MATCH (comp:COMPANY {{nei: $controlled_nei}})
                MERGE (ctrl)-[r:CONTROLS]->(comp)
                SET r.ownership_pct = $ownership_pct,
                    r.since_date = $since_date,
                    r.role = $role,
                    r.is_ubo = $is_ubo
                """,
                controller_id=controller_id, controlled_nei=controlled_nei,
                ownership_pct=ownership_pct, since_date=since_date,
                role=role, is_ubo=is_ubo,
            )

    async def upsert_litigates(
        self,
        entity_nei: str,
        process_number: str,
        role: str,
        litigation_props: dict,
    ) -> None:
        async with self.session() as sess:
            await sess.run(
                """
                MERGE (l:LITIGATION {process_number: $process_number})
                SET l += $lit_props
                WITH l
                MATCH (c:COMPANY {nei: $nei})
                MERGE (c)-[r:LITIGATES]->(l)
                SET r.role = $role, r.case_value = $case_value
                """,
                process_number=process_number, lit_props=litigation_props,
                nei=entity_nei, role=role,
                case_value=litigation_props.get("estimated_value"),
            )

    async def upsert_fidc_fund(self, cnpj_fundo: str, properties: dict) -> None:
        async with self.session() as sess:
            await sess.run(
                "MERGE (f:FIDC_FUND {cnpj_fundo: $cnpj_fundo}) SET f += $props",
                cnpj_fundo=cnpj_fundo, props=properties,
            )

    async def upsert_originates(
        self,
        company_nei: str,
        cnpj_fundo: str,
        first_date: Optional[str] = None,
        total_brl: Optional[float] = None,
    ) -> None:
        async with self.session() as sess:
            await sess.run(
                """
                MATCH (c:COMPANY {nei: $nei})
                MATCH (f:FIDC_FUND {cnpj_fundo: $cnpj_fundo})
                MERGE (c)-[r:ORIGINATES]->(f)
                SET r.first_origination_date = $first_date,
                    r.total_originated_brl = $total_brl
                """,
                nei=company_nei, cnpj_fundo=cnpj_fundo,
                first_date=first_date, total_brl=total_brl,
            )

    async def traverse_risk(self, nei: str, max_hops: int = 3) -> list[dict]:
        """Traverse graph up to max_hops from the given NEI, returning negative signals."""
        async with self.session() as sess:
            result = await sess.run(
                """
                MATCH path = (start:COMPANY {nei: $nei})-[*1..$max_hops]-(connected)
                WHERE connected:LITIGATION OR connected:COMPANY OR connected:INDIVIDUAL
                WITH connected, length(path) AS hop_distance, labels(connected) AS node_labels
                RETURN DISTINCT
                    connected.nei AS nei,
                    connected.process_number AS process_number,
                    connected.cpf_hash AS cpf_hash,
                    node_labels,
                    hop_distance,
                    connected.status AS status,
                    connected.is_labor AS is_labor,
                    connected.is_tax AS is_tax,
                    connected.estimated_value AS estimated_value,
                    connected.name AS name
                ORDER BY hop_distance ASC
                """,
                nei=nei, max_hops=max_hops,
            )
            records = []
            async for record in result:
                records.append(dict(record))
            return records

    async def get_company_subgraph(self, nei: str) -> dict:
        async with self.session() as sess:
            result = await sess.run(
                """
                MATCH (c:COMPANY {nei: $nei})
                OPTIONAL MATCH (c)-[r]->(related)
                RETURN c, collect({rel: type(r), target: related}) AS relationships
                """,
                nei=nei,
            )
            record = await result.single()
            if not record:
                return {}
            return {
                "company": dict(record["c"]),
                "relationships": record["relationships"],
            }
