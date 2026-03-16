"""Load QSA (socios) data from Receita Federal into CONTROLS edges in Neo4j."""

from __future__ import annotations

import hashlib

from nexus.knowledge_graph.graph_client import NEXUSGraphClient

_CPF_SALT = "nexus-cpf-salt-2024"


async def load_ownership_from_qsa(
    graph: NEXUSGraphClient,
    entity_nei: str,
    qsa: list[dict],
) -> int:
    """Create CONTROLS edges from QSA entries. Returns number of edges created."""
    count = 0
    for socio in qsa:
        cpf_cnpj = socio.get("cpf_cnpj_socio", "")
        nome = socio.get("nome_socio", "")
        qualificacao = socio.get("qualificacao", "")
        data_entrada = socio.get("data_entrada")

        if not cpf_cnpj:
            continue

        digits = "".join(c for c in cpf_cnpj if c.isdigit())

        if len(digits) == 11:
            # Individual — hash CPF for LGPD compliance
            await graph.upsert_individual(
                cpf_raw=digits,
                properties={"jurisdiction": "BR"},
            )
            cpf_hash = hashlib.sha256(f"{_CPF_SALT}:{digits}".encode()).hexdigest()
            await graph.upsert_controls(
                controller_id=cpf_hash,
                controller_type="INDIVIDUAL",
                controlled_nei=entity_nei,
                ownership_pct=None,
                since_date=data_entrada,
                role=qualificacao,
            )
            count += 1

    return count
