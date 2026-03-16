"""Feast FeatureView definitions for litigation features."""

from __future__ import annotations

from datetime import timedelta

from feast import FeatureView, Field, FileSource
from feast.types import Bool, Float64, Int64

from nexus.feature_store.definitions.entity_features import nexus_entity

litigation_feature_view = FeatureView(
    name="litigation_features",
    entities=[nexus_entity],
    ttl=timedelta(days=30),
    schema=[
        Field(name="active_cases_total",        dtype=Int64),
        Field(name="active_labor_cases",        dtype=Int64),
        Field(name="active_tax_cases",          dtype=Int64),
        Field(name="active_commercial_cases",   dtype=Int64),
        Field(name="estimated_exposure_brl",    dtype=Float64),
        Field(name="ler",                       dtype=Float64),
        Field(name="new_cases_30d",             dtype=Int64),
        Field(name="cases_trend_90d",           dtype=Float64),
        Field(name="max_single_case_value_brl", dtype=Float64),
        Field(name="has_regulatory_action",     dtype=Bool),
    ],
    source=FileSource(
        path="data/features/litigation_features.parquet",
        timestamp_field="event_timestamp",
    ),
)
