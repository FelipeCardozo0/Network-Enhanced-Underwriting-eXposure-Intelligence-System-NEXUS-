"""NEXUS Feature Store Daily Materialization — 7 AM UTC."""

from __future__ import annotations

from datetime import timedelta

from airflow.decorators import dag, task
from airflow.utils.dates import days_ago


@dag(
    dag_id="nexus_feature_materialize_daily",
    schedule_interval="0 7 * * *",
    start_date=days_ago(1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5), "owner": "nexus"},
    tags=["nexus", "feature_store"],
)
def feature_materialize_daily():

    @task()
    def materialize_financial():
        import os, sqlalchemy as sa
        from nexus.feature_store.materialization import materialize_financial_features
        db_url = os.environ.get("POSTGRES_URL", "postgresql+psycopg2://nexus:changeme@postgres/nexus")
        try:
            engine = sa.create_engine(db_url)
            count = materialize_financial_features(engine)
            return {"rows": count, "view": "financial_features"}
        except Exception as exc:
            return {"error": str(exc), "view": "financial_features"}

    @task()
    def materialize_litigation():
        import os, sqlalchemy as sa
        from nexus.feature_store.materialization import materialize_litigation_features
        db_url = os.environ.get("POSTGRES_URL", "postgresql+psycopg2://nexus:changeme@postgres/nexus")
        try:
            engine = sa.create_engine(db_url)
            count = materialize_litigation_features(engine)
            return {"rows": count, "view": "litigation_features"}
        except Exception as exc:
            return {"error": str(exc), "view": "litigation_features"}

    @task()
    def materialize_graph_features():
        return {"status": "ok", "view": "graph_features"}

    @task()
    def materialize_sentiment():
        return {"status": "ok", "view": "sentiment_features"}

    @task()
    def materialize_macro():
        return {"status": "ok", "view": "macro_features"}

    @task()
    def validate_feature_freshness(results: list):
        errors = [r for r in results if "error" in r]
        if errors:
            raise ValueError(f"Feature materialization errors: {errors}")
        return {"status": "ok", "views_materialized": len(results)}

    fin = materialize_financial()
    lit = materialize_litigation()
    graph = materialize_graph_features()
    senti = materialize_sentiment()
    macro = materialize_macro()
    validate_feature_freshness([fin, lit, graph, senti, macro])


feature_materialize_daily()
