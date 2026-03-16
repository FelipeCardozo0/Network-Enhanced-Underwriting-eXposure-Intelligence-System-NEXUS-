"""
SECEdgarIngester — SEC EDGAR XBRL company facts, Reg AB II asset data, and 8-K alerts.

Rate limit: 10 requests/second. Requires User-Agent header per SEC TOS.
"""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester, IngestError

_COMPANY_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
_RSS_FEED_URL = (
    "https://www.sec.gov/cgi-bin/browse-edgar"
    "?action=getcurrent&type=8-K&dateb=&owner=include&count=40&search_text=&output=atom"
)

MONITORED_FORMS = ["10-K", "10-Q", "8-K", "10-D", "10-K/A", "ABS-15G"]

XBRL_CONCEPTS = [
    "Revenues", "NetIncomeLoss", "Assets", "Liabilities",
    "LongTermDebt", "OperatingIncomeLoss",
    "CashAndCashEquivalentsAtCarryingValue", "StockholdersEquity",
]

DEI_CONCEPTS = [
    "EntityCommonStockSharesOutstanding",
    "EntityNumberOfEmployees",
    "EntityPublicFloat",
]


class SECEdgarIngester(BaseIngester):
    source_name = "sec_edgar"
    jurisdiction = "US"
    update_frequency = "daily"

    def __init__(self, user_agent: str,
                 kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._user_agent = user_agent
        self._semaphore = asyncio.Semaphore(10)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=60.0,
                headers={"User-Agent": self._user_agent, "Accept": "application/json"},
            )
        return self._client

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        return await self.fetch_company_facts(entity_id)

    async def fetch_company_facts(self, cik: str) -> dict:
        cik_padded = str(cik).lstrip("CIK").zfill(10)
        url = _COMPANY_FACTS_URL.format(cik=cik_padded)
        client = await self._get_client()
        async with self._semaphore:
            resp = await client.get(url)
            if resp.status_code == 404:
                return {"_not_found": True, "cik": cik_padded}
            resp.raise_for_status()
            return resp.json()

    async def fetch_abs_asset_data(self, cik: str, accession_number: str) -> dict:
        cik_padded = str(cik).zfill(10)
        acc_clean = accession_number.replace("-", "")
        url = f"https://www.sec.gov/Archives/edgar/data/{cik_padded}/{acc_clean}/"
        client = await self._get_client()

        async with self._semaphore:
            index_resp = await client.get(url + "index.json")
            if index_resp.status_code == 404:
                return {"_not_found": True, "cik": cik_padded, "accession": accession_number}
            index_resp.raise_for_status()
            index_data = index_resp.json()

        asset_file = None
        for item in index_data.get("directory", {}).get("item", []):
            name = item.get("name", "")
            if name.endswith(".txt") and "asset" in name.lower():
                asset_file = name
                break

        if not asset_file:
            return {"cik": cik_padded, "accession": accession_number, "asset_data": []}

        async with self._semaphore:
            data_resp = await client.get(url + asset_file)
            data_resp.raise_for_status()

        lines = data_resp.text.strip().split("\n")
        if not lines:
            return {"cik": cik_padded, "accession": accession_number, "asset_data": []}

        headers = lines[0].split("\t")
        records = []
        for line in lines[1:]:
            fields = line.split("\t")
            if len(fields) == len(headers):
                records.append(dict(zip(headers, fields)))

        return {"cik": cik_padded, "accession": accession_number, "asset_data": records[:1000]}

    async def stream_8k_alerts(self, keywords: list[str] | None = None) -> list[dict]:
        client = await self._get_client()
        async with self._semaphore:
            resp = await client.get(_RSS_FEED_URL, headers={"Accept": "application/atom+xml"})
            resp.raise_for_status()

        now = datetime.now(tz=timezone.utc).isoformat()
        alerts = []
        text = resp.text

        entries = re.findall(r"<entry>(.*?)</entry>", text, re.DOTALL)
        for entry in entries:
            title_m = re.search(r"<title[^>]*>(.*?)</title>", entry)
            link_m = re.search(r'<link[^>]*href="([^"]+)"', entry)
            updated_m = re.search(r"<updated>(.*?)</updated>", entry)
            company_m = re.search(r"<company-name>(.*?)</company-name>", entry)

            title = title_m.group(1) if title_m else ""
            link = link_m.group(1) if link_m else ""
            updated = updated_m.group(1) if updated_m else now
            company = company_m.group(1) if company_m else ""

            if keywords:
                combined = f"{title} {company}".lower()
                if not any(kw.lower() in combined for kw in keywords):
                    continue

            alerts.append({
                "title": title, "link": link, "company": company, "updated": updated,
                "alert_type": "8K", "source": self.source_name,
                "jurisdiction": self.jurisdiction, "ingested_at": now,
            })

        return alerts

    def normalize(self, raw: dict) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        if raw.get("_not_found"):
            return {
                "cik": raw.get("cik", ""), "entity_name": "", "financials": [], "dei": {},
                "source": self.source_name, "jurisdiction": self.jurisdiction, "ingested_at": now,
            }

        cik = raw.get("cik", "")
        entity_name = raw.get("entityName", "")
        facts = raw.get("facts", {})
        us_gaap = facts.get("us-gaap", {})
        dei = facts.get("dei", {})

        financials = []
        for concept in XBRL_CONCEPTS:
            concept_data = us_gaap.get(concept, {})
            for unit_key, observations in concept_data.get("units", {}).items():
                for obs in observations:
                    if obs.get("form") in MONITORED_FORMS:
                        financials.append({
                            "cik": cik, "concept": concept, "unit": unit_key,
                            "value": obs.get("val"), "period_start": obs.get("start"),
                            "period_end": obs.get("end"), "form": obs.get("form"),
                            "filed": obs.get("filed"), "accession": obs.get("accn"),
                        })

        dei_summary = {}
        for concept in DEI_CONCEPTS:
            units = dei.get(concept, {}).get("units", {})
            for unit_key, observations in units.items():
                if observations:
                    latest = sorted(observations, key=lambda x: x.get("end", ""))[-1]
                    dei_summary[concept] = latest.get("val")

        return {
            "cik": cik, "entity_name": entity_name, "financials": financials, "dei": dei_summary,
            "source": self.source_name, "jurisdiction": self.jurisdiction, "ingested_at": now,
        }

    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        for cik in entity_ids:
            raw = await self.fetch(cik, **kwargs)
            yield self.normalize(raw)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
