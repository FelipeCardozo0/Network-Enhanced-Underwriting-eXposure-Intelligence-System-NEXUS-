"""Feast FeatureView definitions for knowledge graph features (CPRS, centrality)."""

from __future__ import annotations

from datetime import timedelta

from feast import FeatureView, Field, FileSource
from feast.types import Float64, Int64, String

from nexus.feature_store.definitions.entity_features import nexus_entity

graph_feature_view = FeatureView(
    name="graph_features",
    entities=[nexus_entity],
    ttl=timedelta(days=7),
    schema=[
        Field(name="cprs",                      dtype=Float64),
        Field(name="cprs_band",                 dtype=String),
        Field(name="direct_signal_count",       dtype=Int64),
        Field(name="total_signal_count",        dtype=Int64),
        Field(name="max_hop_distance",          dtype=Int64),
        Field(name="degree_centrality",         dtype=Float64),
        Field(name="betweenness_centrality",    dtype=Float64),
        Field(name="connected_defaults_count",  dtype=Int64),
        Field(name="controlling_parties_count", dtype=Int64),
        Field(name="ownership_concentration",   dtype=Float64),
    ],
    source=FileSource(
        path="data/features/graph_features.parquet",
        timestamp_field="event_timestamp",
    ),
)
