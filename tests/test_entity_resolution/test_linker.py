"""
Tests for EntityLinker and entity resolution utilities.

- Exact CNPJ match → same NEI
- Name variant match → high similarity
- Different companies → no match
- Canonical IDs assigned after resolution
"""

from __future__ import annotations

import uuid

import pandas as pd
import pytest

from nexus.entity_resolution.utils import clean_entity_name, normalize_cnpj
from nexus.entity_resolution.comparators import jaro_winkler_similarity


# ── Utility tests ─────────────────────────────────────────────────────────────

class TestUtils:

    def test_clean_entity_name_removes_ltda(self):
        result = clean_entity_name("ACME COMERCIO LTDA")
        assert "LTDA" not in result

    def test_clean_entity_name_removes_sa(self):
        result = clean_entity_name("BANCO BRASIL SA")
        assert "SA" not in result.split()

    def test_clean_entity_name_strips_accents(self):
        result = clean_entity_name("COMÉRCIO AÇAÍ LTDA")
        assert "Ê" not in result
        assert "Ç" not in result

    def test_clean_entity_name_uppercase(self):
        result = clean_entity_name("acme comercio ltda")
        assert result == result.upper()

    def test_normalize_cnpj_14_digits(self):
        result = normalize_cnpj("12.345.678/0001-99")
        assert len(result) == 14
        assert result.isdigit()


# ── EntityLinker tests ────────────────────────────────────────────────────────

class TestEntityLinker:

    def test_exact_cnpj_match_resolves_same_nei(self):
        try:
            from nexus.entity_resolution.linker import EntityLinker
        except ImportError:
            pytest.skip("splink not installed")

        linker = EntityLinker()
        match_pairs = pd.DataFrame({
            "record_id_l": ["r1"],
            "record_id_r": ["r2"],
            "match_probability": [1.0],
        })
        canonical = linker.assign_canonical_ids(match_pairs)
        assert len(canonical) == 2
        neis = canonical["nei"].unique()
        assert len(neis) == 1, f"Expected 1 unique NEI, got {len(neis)}"

    def test_name_variant_high_probability(self):
        name1 = clean_entity_name("ACME COMERCIO LTDA")
        name2 = clean_entity_name("ACME COMERCIAL LTDA ME")
        sim = jaro_winkler_similarity(name1, name2)
        assert sim > 0.8, f"Expected similarity > 0.8, got {sim:.3f}"

    def test_different_companies_no_match(self):
        name1 = clean_entity_name("BANCO DO BRASIL SA")
        name2 = clean_entity_name("BANCO BRADESCO SA")
        sim = jaro_winkler_similarity(name1, name2)
        # Different banks — must be clearly distinguishable
        assert sim < 0.95, f"Unexpectedly high similarity {sim:.3f}"

    def test_canonical_id_assigned_after_resolution(self):
        try:
            from nexus.entity_resolution.linker import EntityLinker
        except ImportError:
            pytest.skip("splink not installed")

        linker = EntityLinker()
        match_pairs = pd.DataFrame({
            "record_id_l": ["r1", "r3"],
            "record_id_r": ["r2", "r4"],
            "match_probability": [0.95, 0.92],
        })
        result = linker.assign_canonical_ids(match_pairs)
        assert "nei" in result.columns
        assert "record_id" in result.columns
        assert len(result) == 4

        nei_r1 = result.loc[result["record_id"] == "r1", "nei"].values[0]
        nei_r2 = result.loc[result["record_id"] == "r2", "nei"].values[0]
        assert nei_r1 == nei_r2

        for nei in result["nei"]:
            uuid.UUID(nei)  # raises if not valid UUID


class TestPreprocess:

    def test_preprocess_adds_cleaned_name(self):
        try:
            from nexus.entity_resolution.linker import EntityLinker
        except ImportError:
            pytest.skip("splink not installed")

        linker = EntityLinker()
        df = pd.DataFrame([{"source_id": "12345678000199",
                            "legal_name": "ACME COMERCIO LTDA", "jurisdiction": "BR"}])
        result = linker.preprocess(df)
        assert "legal_name_cleaned" in result.columns
        assert "legal_name_dm" in result.columns

    def test_preprocess_handles_null_names(self):
        try:
            from nexus.entity_resolution.linker import EntityLinker
        except ImportError:
            pytest.skip("splink not installed")

        linker = EntityLinker()
        df = pd.DataFrame([{"source_id": "12345678000199",
                            "legal_name": None, "jurisdiction": "BR"}])
        result = linker.preprocess(df)
        assert result["legal_name_cleaned"].iloc[0] == ""
