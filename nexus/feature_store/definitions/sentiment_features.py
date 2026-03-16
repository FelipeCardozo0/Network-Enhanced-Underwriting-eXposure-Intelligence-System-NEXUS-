"""Feast FeatureView definitions for news/social sentiment features."""

from __future__ import annotations

from datetime import timedelta

from feast import FeatureView, Field, FileSource
from feast.types import Float64, Int64, String

from nexus.feature_store.definitions.entity_features import nexus_entity

sentiment_feature_view = FeatureView(
    name="sentiment_features",
    entities=[nexus_entity],
    ttl=timedelta(days=14),
    schema=[
        Field(name="gdelt_tone_90d",               dtype=Float64),
        Field(name="gdelt_article_count_30d",      dtype=Int64),
        Field(name="gdelt_sentiment_label",        dtype=String),
        Field(name="reclame_aqui_score",           dtype=Float64),
        Field(name="reclame_aqui_resolution_rate", dtype=Float64),
        Field(name="reclame_aqui_trend",           dtype=String),
        Field(name="google_rating",                dtype=Float64),
        Field(name="google_review_count",          dtype=Int64),
        Field(name="is_operationally_active",      dtype=Float64),
    ],
    source=FileSource(
        path="data/features/sentiment_features.parquet",
        timestamp_field="event_timestamp",
    ),
)
