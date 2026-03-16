"""Feast FeatureView definitions for FIDC pool performance features."""

from __future__ import annotations

from datetime import timedelta

from feast import FeatureView, Field, FileSource
from feast.types import Float64, Int64

from nexus.feature_store.definitions.entity_features import nexus_entity

fidc_pool_feature_view = FeatureView(
    name="fidc_pool_features",
    entities=[nexus_entity],
    ttl=timedelta(days=45),
    schema=[
        Field(name="pl_total",               dtype=Float64),
        Field(name="subordination_ratio",    dtype=Float64),
        Field(name="inadimplencia_90d",      dtype=Float64),
        Field(name="inadimplencia_360d",     dtype=Float64),
        Field(name="retorno_senior_12m",     dtype=Float64),
        Field(name="excesso_de_spread",      dtype=Float64),
        Field(name="subordination_trend_3m", dtype=Float64),
        Field(name="inadimplencia_trend_3m", dtype=Float64),
        Field(name="pl_growth_mom",          dtype=Float64),
        Field(name="taxa_adm",               dtype=Float64),
        Field(name="cotistas_senior",        dtype=Int64),
        Field(name="concentration_top5",     dtype=Float64),
    ],
    source=FileSource(
        path="data/features/fidc_pool_features.parquet",
        timestamp_field="event_timestamp",
    ),
)
