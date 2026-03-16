"""Feast FeatureView definitions for macro-economic features."""

from __future__ import annotations

from datetime import timedelta

from feast import FeatureView, Field, FileSource
from feast.types import Float64, String

from nexus.feature_store.definitions.entity_features import nexus_entity

macro_feature_view = FeatureView(
    name="macro_features",
    entities=[nexus_entity],
    ttl=timedelta(days=3),
    schema=[
        Field(name="selic_current",             dtype=Float64),
        Field(name="cdi_current",               dtype=Float64),
        Field(name="ipca_12m",                  dtype=Float64),
        Field(name="usd_brl",                   dtype=Float64),
        Field(name="credit_default_rate_pj",    dtype=Float64),
        Field(name="unemployment_rate",         dtype=Float64),
        Field(name="industrial_production_yoy", dtype=Float64),
        Field(name="sofr_current",              dtype=Float64),
        Field(name="fed_funds_rate",            dtype=Float64),
        Field(name="hy_spread",                 dtype=Float64),
        Field(name="ig_spread",                 dtype=Float64),
        Field(name="vix",                       dtype=Float64),
        Field(name="macro_regime",              dtype=String),
    ],
    source=FileSource(
        path="data/features/macro_features.parquet",
        timestamp_field="event_timestamp",
    ),
)
