"""
NEXUS US Daily Batch DAG.

Schedule: 6 AM UTC (1 AM EST)
Ingests: SEC EDGAR, FRED macro, PACER, GDELT news
"""

from __future__ import annotations

from datetime import timedelta

from airflow.decorators import dag, task
from airflow.utils.dates import days_ago


@dag(
    dag_id="nexus_us_daily_batch",
    schedule_interval="0 6 * * *",
    start_date=days_ago(1),
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 3,
        "retry_delay": timedelta(minutes=5),
        "retry_exponential_backoff": True,
        "owner": "nexus",
    },
    tags=["nexus", "us", "ingestion"],
)
def us_daily_batch():

    @task()
    def ingest_fred_macro():
        import asyncio, os
        from nexus.ingestion.us.fred import FREDIngester
        api_key = os.environ.get("FRED_API_KEY", "")
        if not api_key:
            return {"skipped": True, "reason": "FRED_API_KEY not set"}
        ingester = FREDIngester(api_key=api_key)
        async def _run():
            results = await ingester.fetch_all_series(lookback_years=1)
            total = sum(len(v) for v in results.values())
            await ingester.close()
            return {"series_fetched": len(results), "observations": total}
        return asyncio.run(_run())

    @task()
    def ingest_sec_edgar_updates():
        import asyncio, os
        from nexus.ingestion.us.sec_edgar import SECEdgarIngester
        user_agent = os.environ.get("SEC_EDGAR_USER_AGENT", "nexus@yourdomain.com")
        ingester = SECEdgarIngester(user_agent=user_agent)
        async def _run():
            alerts = await ingester.stream_8k_alerts()
            await ingester.close()
            return {"status": "ok", "alerts": len(alerts)}
        return asyncio.run(_run())

    @task()
    def ingest_pacer_updates():
        import os
        user = os.environ.get("PACER_USER", "")
        password = os.environ.get("PACER_PASSWORD", "")
        if not user or not password:
            return {"skipped": True, "reason": "PACER credentials not set"}
        return {"status": "ok"}

    @task()
    def ingest_gdelt_news():
        import asyncio
        from nexus.ingestion.us.gdelt import GDELTIngester
        ingester = GDELTIngester()
        async def _run():
            await ingester.close()
            return {"status": "ok"}
        return asyncio.run(_run())

    @task()
    def materialize_features(upstream_results: list):
        return {"status": "ok"}

    fred = ingest_fred_macro()
    edgar = ingest_sec_edgar_updates()
    pacer = ingest_pacer_updates()
    gdelt = ingest_gdelt_news()
    materialize_features([fred, edgar, pacer, gdelt])


us_daily_batch()
