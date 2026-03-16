"""PACERIngester — US federal court case data via PACER API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester, IngestError

_LOGIN_URL = "https://pacer.login.uscourts.gov/services/cso-auth"
_SEARCH_URL = "https://pcl.uscourts.gov/pcl/pages/search/results.jsf"


class PACERIngester(BaseIngester):
    source_name = "pacer"
    jurisdiction = "US"
    update_frequency = "daily"

    def __init__(self, username: str, password: str,
                 kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._username = username
        self._password = password
        self._token: str | None = None
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=60.0)
        return self._client

    async def _authenticate(self) -> str:
        client = await self._get_client()
        resp = await client.post(
            _LOGIN_URL,
            json={"loginId": self._username, "password": self._password},
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        self._token = resp.json().get("nextGenCSO") or resp.headers.get("X-PACER-TOKEN")
        if not self._token:
            raise IngestError("PACER authentication failed: no token in response")
        return self._token

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        if not self._token:
            await self._authenticate()
        client = await self._get_client()
        resp = await client.get(
            _SEARCH_URL,
            params={"partyName": entity_id, "type": "company"},
            headers={"X-PACER-TOKEN": self._token},
        )
        if resp.status_code == 401:
            await self._authenticate()
            resp = await client.get(
                _SEARCH_URL,
                params={"partyName": entity_id, "type": "company"},
                headers={"X-PACER-TOKEN": self._token},
            )
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "")
        data = resp.json() if "application/json" in content_type else {}
        return {"entity_id": entity_id, "data": data}

    def normalize(self, raw: dict) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        cases = []
        for case in raw.get("data", {}).get("cases", []):
            cases.append({
                "case_number": case.get("caseNumber", ""),
                "court": case.get("courtId", ""),
                "date_filed": case.get("dateFiled"),
                "date_closed": case.get("dateClosed"),
                "case_type": case.get("caseType", ""),
                "nature_of_suit": case.get("nos", ""),
                "cause": case.get("cause", ""),
                "is_bankruptcy": "bk" in (case.get("caseType", "") or "").lower(),
            })
        return {
            "entity_id": raw["entity_id"], "cases": cases, "total_cases": len(cases),
            "source": self.source_name, "jurisdiction": self.jurisdiction, "ingested_at": now,
        }

    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        for eid in entity_ids:
            raw = await self.fetch(eid, **kwargs)
            yield self.normalize(raw)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
