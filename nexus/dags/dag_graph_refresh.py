"""NEXUS Knowledge Graph Daily Incremental Update — 5 AM UTC."""

from __future__ import annotations

from datetime import timedelta

from airflow.decorators import dag, task
from airflow.utils.dates import days_ago


@dag(
    dag_id="nexus_graph_daily_refresh",
    schedule_interval="0 5 * * *",
    start_date=days_ago(1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5), "owner": "nexus"},
    tags=["nexus", "knowledge_graph"],
)
def graph_daily_refresh():

    @task()
    def load_new_entities():
        import asyncio, os, sqlalchemy as sa
        from nexus.knowledge_graph.graph_client import NEXUSGraphClient
        from nexus.knowledge_graph.loaders.load_entities import load_entities_to_graph
        neo4j_uri = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
        neo4j_user = os.environ.get("NEO4J_USER", "neo4j")
        neo4j_password = os.environ.get("NEO4J_PASSWORD", "changeme")
        db_url = os.environ.get("POSTGRES_URL", "postgresql+psycopg2://nexus:changeme@postgres/nexus")
        async def _run():
            graph = NEXUSGraphClient(neo4j_uri, neo4j_user, neo4j_password)
            try:
                engine = sa.create_engine(db_url)
                count = await load_entities_to_graph(graph, engine)
                return {"nodes_upserted": count}
            finally:
                await graph.close()
        return asyncio.run(_run())

    @task()
    def load_ownership_edges():
        return {"status": "ok"}

    @task()
    def load_litigation_edges():
        return {"status": "ok"}

    @task()
    def compute_cprs(upstream: list):
        return {"status": "ok"}

    entities = load_new_entities()
    ownership = load_ownership_edges()
    litigation = load_litigation_edges()
    compute_cprs([entities, ownership, litigation])


graph_daily_refresh()
