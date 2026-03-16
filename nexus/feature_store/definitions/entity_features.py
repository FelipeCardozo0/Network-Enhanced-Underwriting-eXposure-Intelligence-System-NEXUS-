"""Feast Entity and FeatureView definitions for entity-level features."""

from __future__ import annotations

from datetime import timedelta

from feast import Entity, FeatureView, Field, FileSource
from feast.types import Bool, Float64, Int64, String

nexus_entity = Entity(
    name="nexus_entity",
    join_keys=["nei"],
    description="NEXUS canonical entity identifier (NEI = NEXUS Entity ID)",
)

financial_features_source = FileSource(
    name="financial_features_source",
    path="data/features/financial_features.parquet",
    timestamp_field="event_timestamp",
)

financial_feature_view = FeatureView(
    name="financial_features",
    entities=[nexus_entity],
    ttl=timedelta(days=400),
    schema=[
        Field(name="revenue_ttm",           dtype=Float64),
        Field(name="ebitda_ttm",            dtype=Float64),
        Field(name="net_debt",              dtype=Float64),
        Field(name="net_debt_ebitda",       dtype=Float64),
        Field(name="dscr",                  dtype=Float64),
        Field(name="current_ratio",         dtype=Float64),
        Field(name="interest_coverage",     dtype=Float64),
        Field(name="receivables_turnover",  dtype=Float64),
        Field(name="revenue_growth_yoy",    dtype=Float64),
        Field(name="ebitda_margin",         dtype=Float64),
        Field(name="sector_revenue_pctile", dtype=Float64),
        Field(name="sector_dscr_pctile",    dtype=Float64),
        Field(name="capital_social",        dtype=Float64),
        Field(name="data_vintage_days",     dtype=Int64),
    ],
    source=financial_features_source,
)
