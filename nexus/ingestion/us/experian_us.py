"""ExperianUSIngester — US Experian business credit API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester

_TOKEN_URL = "https://us-api.experian.com/oauth2/v1/token"
_BUSINESS_URL = "https://us-api.experian.com/businessinformation/businesses/v1/reports/creditreport"


class ExperianUSIngester(BaseIngester):
    source_name = "experian_us"
    jurisdiction = "US"
    update_frequency = "weekly"

    def __init__(self, client_id: str, client_secret: str,
                 kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._client_id = client_id
        self._client_secret = client_secret
        self._token: str | None = None
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def _authenticate(self) -> str:
        client = await self._get_client()
        resp = await client.post(
            _TOKEN_URL,
            data={"grant_type": "client_credentials",
                  "client_id": self._client_id, "client_secret": self._client_secret},
        )
        resp.raise_for_status()
        self._token = resp.json().get("access_token")
        return self._token

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        if not self._token:
            await self._authenticate()
        client = await self._get_client()
        resp = await client.post(
            _BUSINESS_URL, json={"taxId": entity_id},
            headers={"Authorization": f"Bearer {self._token}"},
        )
        if resp.status_code == 401:
            await self._authenticate()
            resp = await client.post(
                _BUSINESS_URL, json={"taxId": entity_id},
                headers={"Authorization": f"Bearer {self._token}"},
            )
        if resp.status_code == 404:
            return {"_not_found": True, "ein": entity_id}
        resp.raise_for_status()
        return resp.json()

    def normalize(self, raw: dict) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        if raw.get("_not_found"):
            return {
                "ein": raw["ein"], "intelliscore": None, "fscore": None,
                "has_derogatory": False, "source": self.source_name,
                "jurisdiction": self.jurisdiction, "ingested_at": now,
            }
        report = raw.get("reports", {})
        return {
            "ein": raw.get("ein", ""),
            "intelliscore": (report.get("intelliscore") or {}).get("score"),
            "fscore": (report.get("fscore") or {}).get("score"),
            "has_derogatory": bool(report.get("collections") or report.get("liens")),
            "collections_count": len(report.get("collections", [])),
            "liens_count": len(report.get("liens", [])),
            "source": self.source_name, "jurisdiction": self.jurisdiction, "ingested_at": now,
        }

    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        for ein in entity_ids:
            raw = await self.fetch(ein, **kwargs)
            yield self.normalize(raw)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
