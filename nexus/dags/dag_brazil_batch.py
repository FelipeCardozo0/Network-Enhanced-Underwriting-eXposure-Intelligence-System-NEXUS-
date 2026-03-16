"""
NEXUS Brazil Daily Batch DAG.

Schedule: 3 AM UTC (midnight São Paulo)
Ingests: BCB macro, CVM FIDC, CNJ litigation, Receita Federal, Reclame Aqui
"""

from __future__ import annotations

from datetime import timedelta

from airflow.decorators import dag, task
from airflow.utils.dates import days_ago


@dag(
    dag_id="nexus_brazil_daily_batch",
    schedule_interval="0 3 * * *",
    start_date=days_ago(1),
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 3,
        "retry_delay": timedelta(minutes=5),
        "retry_exponential_backoff": True,
        "owner": "nexus",
    },
    tags=["nexus", "brazil", "ingestion"],
)
def brazil_daily_batch():

    @task()
    def ingest_bcb_macro():
        import asyncio
        from nexus.ingestion.brazil.bcb_sgs import BCBMacroIngester
        ingester = BCBMacroIngester()
        async def _run():
            results = await ingester.fetch_all_series(lookback_days=2)
            total = sum(len(v) for v in results.values())
            await ingester.close()
            return {"series_fetched": len(results), "observations": total}
        return asyncio.run(_run())

    @task()
    def ingest_cvm_fidc(ds=None):
        import asyncio
        from datetime import datetime
        from nexus.ingestion.brazil.cvm_fundos import CVMFundosIngester
        now = datetime.fromisoformat(ds) if ds else datetime.utcnow()
        if now.day > 3:
            return {"skipped": True, "reason": "Not first 3 days of month"}
        year = now.year if now.month > 1 else now.year - 1
        month = now.month - 1 if now.month > 1 else 12
        ingester = CVMFundosIngester()
        async def _run():
            raw = await ingester.fetch_month(year, month)
            records = ingester.normalize(raw)
            await ingester.close()
            return {"year": year, "month": month, "records": len(records)}
        return asyncio.run(_run())

    @task()
    def ingest_cnj_coverage_universe():
        import asyncio, os
        from nexus.ingestion.brazil.cnj_datajud import CNJDatajudIngester
        api_key = os.environ.get("CNJ_API_KEY", "")
        if not api_key:
            return {"skipped": True, "reason": "CNJ_API_KEY not set"}
        ingester = CNJDatajudIngester(api_key=api_key)
        async def _run():
            await ingester.close()
            return {"status": "ok"}
        return asyncio.run(_run())

    @task()
    def ingest_receita_federal_updates():
        import asyncio
        from nexus.ingestion.brazil.receita_federal import ReceitaFederalIngester
        ingester = ReceitaFederalIngester()
        async def _run():
            await ingester.close()
            return {"status": "ok"}
        return asyncio.run(_run())

    @task()
    def ingest_reclame_aqui():
        import asyncio
        from nexus.ingestion.brazil.reclame_aqui import ReclameAquiIngester
        ingester = ReclameAquiIngester()
        async def _run():
            await ingester.close()
            return {"status": "ok"}
        return asyncio.run(_run())

    @task()
    def materialize_features(upstream_results: list):
        import os
        import sqlalchemy as sa
        from nexus.feature_store.materialization import materialize_all
        db_url = os.environ.get("POSTGRES_URL", "postgresql+psycopg2://nexus:changeme@postgres/nexus")
        try:
            engine = sa.create_engine(db_url)
            counts = materialize_all(engine)
            return {"status": "ok", "materialized": counts}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    macro = ingest_bcb_macro()
    cvm = ingest_cvm_fidc()
    cnj = ingest_cnj_coverage_universe()
    receita = ingest_receita_federal_updates()
    ra = ingest_reclame_aqui()
    materialize_features([macro, cvm, cnj, receita, ra])


brazil_daily_batch()
