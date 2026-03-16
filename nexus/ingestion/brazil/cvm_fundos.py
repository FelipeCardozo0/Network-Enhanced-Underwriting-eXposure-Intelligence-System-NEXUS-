"""CVMFundosIngester — CVM FUNDOS.NET FIDC data."""

from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx
import pandas as pd

from nexus.ingestion.base import BaseIngester, IngestError

_INF_DIARIO_URL = "https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_{yyyymm}.csv"
_CDA_URL = "https://dados.cvm.gov.br/dados/FIDC/DOC/CDA/DADOS/cda_fi_{yyyymm}.csv"


class CVMFundosIngester(BaseIngester):
    source_name = "cvm_fundos"
    jurisdiction = "BR"
    update_frequency = "monthly"

    def __init__(self, kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=120.0)
        return self._client

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        """entity_id: 'YYYY-MM' competence month."""
        year, month = entity_id.split("-")
        return await self.fetch_month(int(year), int(month))

    async def fetch_month(self, year: int, month: int) -> dict:
        yyyymm = f"{year}{month:02d}"
        client = await self._get_client()

        try:
            inf_resp = await client.get(_INF_DIARIO_URL.format(yyyymm=yyyymm))
            inf_resp.raise_for_status()
            inf_df = pd.read_csv(
                io.StringIO(inf_resp.text), sep=";", encoding="latin-1", dtype=str
            )
        except Exception as exc:
            raise IngestError(f"CVM INF_DIARIO fetch failed for {yyyymm}: {exc}") from exc

        try:
            cda_resp = await client.get(_CDA_URL.format(yyyymm=yyyymm))
            cda_resp.raise_for_status()
            cda_df = pd.read_csv(
                io.StringIO(cda_resp.text), sep=";", encoding="latin-1", dtype=str
            )
        except Exception as exc:
            self.log.warning("cda_fetch_failed", yyyymm=yyyymm, error=str(exc))
            cda_df = pd.DataFrame()

        return {"year": year, "month": month, "inf_df": inf_df, "cda_df": cda_df}

    def normalize(self, raw: dict) -> list[dict]:
        now = datetime.now(tz=timezone.utc).isoformat()
        year, month = raw["year"], raw["month"]
        inf_df: pd.DataFrame = raw["inf_df"]
        competencia = f"{year}-{month:02d}-01"
        records = []

        if inf_df.empty:
            return records

        cnpj_col = next((c for c in inf_df.columns if "CNPJ" in c.upper()), None)
        if cnpj_col is None:
            return records

        def _safe_float(val):
            try:
                return float(str(val).replace(",", "."))
            except (TypeError, ValueError):
                return None

        for cnpj, group in inf_df.groupby(cnpj_col):
            row = group.iloc[-1]
            pl_total = _safe_float(row.get("VL_PATRIM_LIQ") or row.get("VL_PL_FIM"))
            pl_sub = _safe_float(row.get("VL_QUOTA_MB"))
            subordination_ratio = (pl_sub / pl_total) if (pl_total and pl_sub and pl_total > 0) else None

            records.append({
                "cnpj_fundo": str(cnpj).replace(".", "").replace("/", "").replace("-", "").zfill(14),
                "competencia": competencia,
                "pl_total": pl_total,
                "pl_cotas_senior": _safe_float(row.get("VL_QUOTA_SR")),
                "pl_cotas_subordinadas": pl_sub,
                "subordination_ratio": subordination_ratio,
                "carteira_valor": _safe_float(row.get("VL_TOTAL") or row.get("VL_CARTEIRA_FIM")),
                "inadimplencia_90d": _safe_float(row.get("TX_INADIMPLENCIA_90D")),
                "inadimplencia_360d": _safe_float(row.get("TX_INADIMPLENCIA_360D")),
                "numero_cotistas_senior": None,
                "numero_cotistas_sub": None,
                "cota_senior_valor": _safe_float(row.get("VL_QUOTA")),
                "cota_subordinada_valor": None,
                "taxa_adm": _safe_float(row.get("TX_ADM")),
                "retorno_senior_30d": _safe_float(row.get("RENTAB_PERIODO")),
                "retorno_senior_12m": None,
                "excesso_de_spread": None,
                "source": self.source_name,
                "jurisdiction": self.jurisdiction,
                "ingested_at": now,
            })
        return records

    async def fetch_bulk(
        self, entity_ids: list[str], **kwargs
    ) -> AsyncGenerator[dict, None]:
        for entity_id in entity_ids:
            raw = await self.fetch(entity_id, **kwargs)
            for record in self.normalize(raw):
                yield record

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
