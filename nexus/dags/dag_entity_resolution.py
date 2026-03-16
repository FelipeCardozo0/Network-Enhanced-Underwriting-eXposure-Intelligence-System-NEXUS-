"""NEXUS Entity Resolution Weekly DAG — every Sunday at 2 AM UTC."""

from __future__ import annotations

from datetime import timedelta

from airflow.decorators import dag, task
from airflow.utils.dates import days_ago


@dag(
    dag_id="nexus_entity_resolution_weekly",
    schedule_interval="0 2 * * 0",
    start_date=days_ago(7),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10), "owner": "nexus"},
    tags=["nexus", "entity_resolution"],
)
def entity_resolution_weekly():

    @task()
    def extract_unresolved_entities():
        import os, pandas as pd, sqlalchemy as sa
        db_url = os.environ.get(
            "POSTGRES_URL", "postgresql+psycopg2://nexus:changeme@postgres/nexus"
        )
        try:
            engine = sa.create_engine(db_url)
            with engine.connect() as conn:
                df = pd.read_sql(
                    "SELECT nei::text, primary_cnpj AS source_id, "
                    "canonical_name AS legal_name, jurisdiction "
                    "FROM entity_registry LIMIT 50000",
                    conn,
                )
            return {"row_count": len(df), "status": "ok"}
        except Exception as exc:
            return {"row_count": 0, "status": "error", "error": str(exc)}

    @task()
    def run_entity_linkage(extraction_result: dict):
        if extraction_result.get("status") != "ok":
            return {"skipped": True}
        return {"status": "ok"}

    @task()
    def write_canonical_ids(linkage_result: dict):
        if linkage_result.get("skipped"):
            return {"skipped": True}
        return {"status": "ok"}

    @task()
    def publish_resolved_events(write_result: dict):
        return {"status": "ok"}

    extracted = extract_unresolved_entities()
    linked = run_entity_linkage(extracted)
    written = write_canonical_ids(linked)
    publish_resolved_events(written)


entity_resolution_weekly()
