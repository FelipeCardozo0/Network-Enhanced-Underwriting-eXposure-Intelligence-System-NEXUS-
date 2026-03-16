"""
EntityLinker — probabilistic record linkage using Splink.

Resolves company records across disparate sources into canonical
NEXUS Entity IDs (NEIs).
"""

from __future__ import annotations

import uuid
from typing import Optional

import pandas as pd

from nexus.entity_resolution.utils import (
    clean_entity_name,
    compute_double_metaphone,
    normalize_postal_code,
)

try:
    import splink.duckdb.comparison_library as cl
    import splink.duckdb.comparison_template_library as ctl
    from splink.duckdb.linker import DuckDBLinker
    _SPLINK_AVAILABLE = True
except ImportError:
    _SPLINK_AVAILABLE = False

SPLINK_SETTINGS = {
    "link_type": "link_and_dedupe",
    "blocking_rules_to_generate_predictions": [
        "l.source_id = r.source_id",
        "substr(l.source_id, 1, 8) = substr(r.source_id, 1, 8)",
        "jaro_winkler_similarity(l.legal_name_cleaned, r.legal_name_cleaned) > 0.7",
    ],
    "retain_matching_columns": True,
    "retain_intermediate_calculation_columns": False,
    "max_iterations": 10,
    "em_convergence": 0.0001,
}


class EntityLinker:
    """
    Resolves company entity records into canonical NEIs using Splink.
    Supports deduplication (single source) and linkage (cross-source).
    """

    def __init__(self, db_conn_str: str = ":memory:"):
        if not _SPLINK_AVAILABLE:
            raise ImportError("splink is required: pip install splink")
        self.conn_str = db_conn_str
        self._linker: Optional[DuckDBLinker] = None

    def preprocess(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["legal_name_cleaned"] = df.get("legal_name", pd.Series([""] * len(df))).fillna("").apply(clean_entity_name)
        df["legal_name_dm"] = df["legal_name_cleaned"].apply(compute_double_metaphone)

        if "postal_code" in df.columns and "jurisdiction" in df.columns:
            df["postal_code"] = df.apply(
                lambda r: normalize_postal_code(
                    str(r.get("postal_code", "") or ""),
                    str(r.get("jurisdiction", "BR")),
                ),
                axis=1,
            )

        if "trade_name" in df.columns:
            df["trade_name_cleaned"] = df["trade_name"].fillna("").apply(clean_entity_name)

        df["source_id"] = df.get("source_id", pd.Series([""] * len(df))).fillna("").astype(str)
        return df

    def _build_settings(self) -> dict:
        settings = SPLINK_SETTINGS.copy()
        settings["comparisons"] = [
            ctl.name_comparison(
                "legal_name_cleaned",
                phonetic_col_name="legal_name_dm",
                term_frequency_adjustments=True,
            ),
            cl.exact_match("source_id", term_frequency_adjustments=True),
            cl.jaro_winkler_at_thresholds("trade_name_cleaned", [0.9, 0.7]),
        ]
        return settings

    def train(self, df_train: pd.DataFrame) -> None:
        df_pp = self.preprocess(df_train)
        self._linker = DuckDBLinker(df_pp, self._build_settings())
        self._linker.estimate_probability_two_random_records_match(
            ["l.source_id = r.source_id"], recall=0.7
        )
        self._linker.estimate_u_using_random_sampling(max_pairs=1_000_000)
        self._linker.estimate_parameters_using_expectation_maximisation(
            "l.source_id = r.source_id", estimate_without_term_freq_blocking=True
        )
        self._linker.estimate_parameters_using_expectation_maximisation(
            "jaro_winkler_similarity(l.legal_name_cleaned, r.legal_name_cleaned) > 0.7",
            estimate_without_term_freq_blocking=True,
        )

    def predict(
        self,
        df_left: pd.DataFrame,
        df_right: Optional[pd.DataFrame] = None,
        threshold: float = 0.8,
    ) -> pd.DataFrame:
        if self._linker is None:
            raise RuntimeError("Model not trained. Call train() first.")

        df_left_pp = self.preprocess(df_left)
        if df_right is not None:
            df_right_pp = self.preprocess(df_right)
            self._linker = DuckDBLinker(
                [df_left_pp, df_right_pp],
                {**self._build_settings(), "link_type": "link_only"},
            )
        else:
            self._linker = DuckDBLinker(
                df_left_pp,
                {**self._build_settings(), "link_type": "dedupe_only"},
            )

        predictions = self._linker.predict(threshold_match_probability=threshold)
        return predictions.as_pandas_dataframe()

    def assign_canonical_ids(self, match_pairs: pd.DataFrame) -> pd.DataFrame:
        """Union-find to assign canonical NEIs to matched record pairs."""
        if match_pairs.empty:
            return pd.DataFrame(columns=["record_id", "nei"])

        parent: dict[str, str] = {}

        def find(x: str) -> str:
            if x not in parent:
                parent[x] = x
            if parent[x] != x:
                parent[x] = find(parent[x])
            return parent[x]

        def union(x: str, y: str) -> None:
            px, py = find(x), find(y)
            if px != py:
                parent[py] = px

        id_cols = [c for c in match_pairs.columns if c.startswith("record_id")]
        if len(id_cols) < 2:
            return pd.DataFrame(columns=["record_id", "nei"])

        left_col, right_col = id_cols[0], id_cols[1]
        for _, row in match_pairs.iterrows():
            union(str(row[left_col]), str(row[right_col]))

        root_to_nei: dict[str, str] = {}
        records = []
        all_ids = set(match_pairs[left_col].astype(str)) | set(match_pairs[right_col].astype(str))
        for record_id in all_ids:
            root = find(record_id)
            if root not in root_to_nei:
                root_to_nei[root] = str(uuid.uuid4())
            records.append({"record_id": record_id, "nei": root_to_nei[root]})

        return pd.DataFrame(records)
