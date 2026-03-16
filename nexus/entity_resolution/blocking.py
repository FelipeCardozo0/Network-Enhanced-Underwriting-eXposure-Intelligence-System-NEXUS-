"""Blocking rules for Splink entity resolution candidate pair generation."""

from __future__ import annotations

# Splink blocking rules as SQL fragments.
# 'l' = left table, 'r' = right table.

BLOCKING_RULES = [
    # Rule 1: Deterministic — exact CNPJ/EIN match
    "l.source_id = r.source_id",
    # Rule 2: Same CNPJ base (same legal entity, different branches)
    "substr(l.source_id, 1, 8) = substr(r.source_id, 1, 8)",
    # Rule 3: High name similarity
    "jaro_winkler_similarity(l.legal_name_cleaned, r.legal_name_cleaned) > 0.7",
    # Rule 4: Same phonetic encoding AND same jurisdiction
    "l.legal_name_dm = r.legal_name_dm AND l.jurisdiction = r.jurisdiction",
    # Rule 5: Same postal code and partial name match
    "l.postal_code = r.postal_code AND "
    "jaro_winkler_similarity(l.legal_name_cleaned, r.legal_name_cleaned) > 0.5",
]

DETERMINISTIC_RULES = [
    "l.source_id = r.source_id",
]
