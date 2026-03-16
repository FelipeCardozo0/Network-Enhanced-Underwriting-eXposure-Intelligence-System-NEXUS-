"""Custom string and numeric comparison functions for entity resolution."""

from __future__ import annotations

from difflib import SequenceMatcher


def jaro_winkler_similarity(s1: str, s2: str) -> float:
    """Compute Jaro-Winkler similarity between two strings."""
    if not s1 or not s2:
        return 0.0
    if s1 == s2:
        return 1.0

    s1, s2 = s1.lower(), s2.lower()
    len_s1, len_s2 = len(s1), len(s2)
    match_dist = max(len_s1, len_s2) // 2 - 1

    s1_matches = [False] * len_s1
    s2_matches = [False] * len_s2
    matches = transpositions = 0

    for i in range(len_s1):
        start = max(0, i - match_dist)
        end = min(i + match_dist + 1, len_s2)
        for j in range(start, end):
            if s2_matches[j] or s1[i] != s2[j]:
                continue
            s1_matches[i] = s2_matches[j] = True
            matches += 1
            break

    if not matches:
        return 0.0

    k = 0
    for i in range(len_s1):
        if not s1_matches[i]:
            continue
        while not s2_matches[k]:
            k += 1
        if s1[i] != s2[k]:
            transpositions += 1
        k += 1

    jaro = (
        matches / len_s1
        + matches / len_s2
        + (matches - transpositions / 2) / matches
    ) / 3

    prefix = 0
    for i in range(min(4, min(len_s1, len_s2))):
        if s1[i] == s2[i]:
            prefix += 1
        else:
            break

    return jaro + prefix * 0.1 * (1 - jaro)


def token_sort_ratio(s1: str, s2: str) -> float:
    """Token-sorted similarity — good for name re-orderings."""
    if not s1 or not s2:
        return 0.0
    tokens1 = " ".join(sorted(s1.lower().split()))
    tokens2 = " ".join(sorted(s2.lower().split()))
    return SequenceMatcher(None, tokens1, tokens2).ratio()


def numeric_similarity(
    v1: float | None, v2: float | None, tolerance_pct: float = 0.1
) -> float:
    if v1 is None or v2 is None:
        return 0.5
    if v1 == 0 and v2 == 0:
        return 1.0
    if v1 == 0 or v2 == 0:
        return 0.0
    ratio = abs(v1 - v2) / max(abs(v1), abs(v2))
    if ratio <= tolerance_pct:
        return 1.0
    if ratio <= tolerance_pct * 3:
        return 0.5
    return 0.0
