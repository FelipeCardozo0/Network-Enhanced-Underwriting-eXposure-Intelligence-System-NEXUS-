"""Batch feature materialization jobs for the NEXUS feature store."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def ensure_data_dir():
    Path("data/features").mkdir(parents=True, exist_ok=True)


def materialize_financial_features(engine, feast_store=None) -> int:
    ensure_data_dir()
    try:
        with engine.connect() as conn:
            df = pd.read_sql(
                """
                SELECT
                    nei::text,
                    NOW() AS event_timestamp,
                    NULL::float AS revenue_ttm,
                    NULL::float AS ebitda_ttm,
                    NULL::float AS net_debt,
                    NULL::float AS net_debt_ebitda,
                    NULL::float AS dscr,
                    NULL::float AS current_ratio,
                    NULL::float AS interest_coverage,
                    NULL::float AS receivables_turnover,
                    NULL::float AS revenue_growth_yoy,
                    NULL::float AS ebitda_margin,
                    NULL::float AS sector_revenue_pctile,
                    NULL::float AS sector_dscr_pctile,
                    NULL::float AS capital_social,
                    0::bigint AS data_vintage_days
                FROM entity_registry
                LIMIT 10000
                """,
                conn,
            )
        df.to_parquet("data/features/financial_features.parquet", index=False)
        return len(df)
    except Exception:
        empty = pd.DataFrame(columns=["nei", "event_timestamp"])
        empty.to_parquet("data/features/financial_features.parquet", index=False)
        return 0


def materialize_litigation_features(engine, feast_store=None) -> int:
    ensure_data_dir()
    try:
        with engine.connect() as conn:
            df = pd.read_sql(
                """
                SELECT
                    er.nei::text,
                    NOW() AS event_timestamp,
                    COALESCE(ls.total_active_cases, 0)::bigint AS active_cases_total,
                    COALESCE(ls.labor_cases_active, 0)::bigint AS active_labor_cases,
                    COALESCE(ls.tax_cases_active, 0)::bigint AS active_tax_cases,
                    COALESCE(ls.commercial_cases_active, 0)::bigint AS active_commercial_cases,
                    COALESCE(ls.estimated_total_exposure_brl, 0.0) AS estimated_exposure_brl,
                    0.0 AS ler,
                    0::bigint AS new_cases_30d,
                    0.0 AS cases_trend_90d,
                    0.0 AS max_single_case_value_brl,
                    FALSE AS has_regulatory_action
                FROM entity_registry er
                LEFT JOIN (
                    SELECT cnpj, MAX(computed_at) AS max_at FROM litigation_summary GROUP BY cnpj
                ) latest ON latest.cnpj = er.primary_cnpj
                LEFT JOIN litigation_summary ls
                    ON ls.cnpj = er.primary_cnpj AND ls.computed_at = latest.max_at
                LIMIT 10000
                """,
                conn,
            )
        df.to_parquet("data/features/litigation_features.parquet", index=False)
        return len(df)
    except Exception:
        empty = pd.DataFrame(columns=["nei", "event_timestamp"])
        empty.to_parquet("data/features/litigation_features.parquet", index=False)
        return 0


def materialize_all(engine, feast_store=None) -> dict[str, int]:
    ensure_data_dir()
    return {
        "financial_features": materialize_financial_features(engine, feast_store),
        "litigation_features": materialize_litigation_features(engine, feast_store),
    }
