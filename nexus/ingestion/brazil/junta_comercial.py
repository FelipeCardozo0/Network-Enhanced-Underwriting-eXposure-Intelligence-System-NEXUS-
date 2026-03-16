"""JuntaComercialIngester — Brazilian corporate registry change monitoring."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester


class JuntaComercialIngester(BaseIngester):
    source_name = "junta_comercial"
    jurisdiction = "BR"
    update_frequency = "weekly"

    def __init__(self, kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        """entity_id: CNPJ. Falls back to Receita Federal for corporate data."""
        client = await self._get_client()
        resp = await client.get(
            f"https://publica.cnpj.ws/cnpj/{entity_id}",
            headers={"Accept": "application/json"},
        )
        if resp.status_code == 404:
            return {"_not_found": True, "cnpj": entity_id}
        resp.raise_for_status()
        return {"cnpj": entity_id, "data": resp.json()}

    def normalize(self, raw: dict) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        if raw.get("_not_found"):
            return {
                "cnpj": raw["cnpj"], "changes": [],
                "source": self.source_name, "jurisdiction": self.jurisdiction,
                "ingested_at": now,
            }
        data = raw.get("data", {})
        return {
            "cnpj": raw["cnpj"],
            "razao_social": data.get("razao_social", ""),
            "situacao": data.get("descricao_situacao_cadastral", ""),
            "data_situacao": data.get("data_situacao_cadastral"),
            "socios_count": len(data.get("qsa", [])),
            "socios": data.get("qsa", []),
            "changes": [],
            "source": self.source_name,
            "jurisdiction": self.jurisdiction,
            "ingested_at": now,
        }

    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        for cnpj in entity_ids:
            raw = await self.fetch(cnpj, **kwargs)
            yield self.normalize(raw)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
