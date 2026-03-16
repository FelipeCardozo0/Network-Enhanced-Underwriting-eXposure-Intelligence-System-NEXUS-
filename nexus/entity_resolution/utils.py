"""CNPJ/EIN normalization and entity name cleaning utilities."""

from __future__ import annotations

import re
import unicodedata

try:
    from unidecode import unidecode
    _UNIDECODE = True
except ImportError:
    _UNIDECODE = False

try:
    from doublemetaphone import doublemetaphone
    _DM_AVAILABLE = True
except ImportError:
    _DM_AVAILABLE = False

_CNPJ_RE = re.compile(r"\D")
_PUNCT_RE = re.compile(r"[^\w\s]")
_MULTI_SPACE_RE = re.compile(r"\s+")

_BR_SUFFIXES = {
    "LTDA", "S/A", "SA", "S.A.", "S.A", "ME", "EPP", "EIRELI",
    "MEI", "SLU", "SS", "COOPERATIVA", "COOP", "ASSOCIACAO",
    "FUNDACAO", "INSTITUTO", "CIA", "COMPANHIA",
}

_US_SUFFIXES = {
    "LLC", "INC", "CORP", "CORPORATION", "LLP", "LP", "LTD",
    "LIMITED", "CO", "COMPANY", "HOLDINGS", "GROUP", "TRUST",
    "FUND", "PARTNERS", "PARTNERSHIP", "NA", "FSB",
}

_ALL_SUFFIXES = _BR_SUFFIXES | _US_SUFFIXES


def normalize_cnpj(raw: str) -> str:
    """Strip non-digits and zero-pad to 14 digits."""
    digits = _CNPJ_RE.sub("", str(raw))
    return digits.zfill(14)[:14]


def normalize_ein(raw: str) -> str:
    """Strip non-digits and zero-pad to 9 digits."""
    digits = re.sub(r"\D", "", str(raw))
    return digits.zfill(9)[:9]


def normalize_postal_code(code: str, jurisdiction: str) -> str:
    digits = re.sub(r"\D", "", str(code))
    if jurisdiction == "BR":
        return digits.zfill(8)[:8]
    return digits[:5]


def strip_accents(text: str) -> str:
    if _UNIDECODE:
        return unidecode(text)
    return "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )


def clean_entity_name(name: str) -> str:
    """
    Normalize entity name for comparison:
    uppercase, strip accents, remove legal suffixes, remove punctuation.
    """
    if not name:
        return ""

    text = strip_accents(str(name)).upper()
    text = _PUNCT_RE.sub(" ", text)

    words = text.split()
    cleaned = [w for w in words if w not in _ALL_SUFFIXES]
    text = " ".join(cleaned) if cleaned else text

    return _MULTI_SPACE_RE.sub(" ", text).strip()


def compute_double_metaphone(name: str) -> str:
    """Compute Double Metaphone phonetic encoding."""
    if not _DM_AVAILABLE:
        consonants = re.sub(r"[AEIOU\s]", "", name.upper())
        return consonants[:4]
    cleaned = clean_entity_name(name)
    dm = doublemetaphone(cleaned)
    return dm[0] if dm else ""


def cnpj_base(cnpj: str) -> str:
    """Return the 8-digit CNPJ base (same legal entity, different branches)."""
    return normalize_cnpj(cnpj)[:8]


def is_valid_cnpj(cnpj: str) -> bool:
    """Validate CNPJ check digits."""
    digits = normalize_cnpj(cnpj)
    if len(digits) != 14 or len(set(digits)) == 1:
        return False

    def _calc(d_slice: str, weights: list[int]) -> int:
        total = sum(int(d) * w for d, w in zip(d_slice, weights))
        r = total % 11
        return 0 if r < 2 else 11 - r

    w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    w2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    d1 = _calc(digits[:12], w1)
    d2 = _calc(digits[:13], w2)
    return int(digits[12]) == d1 and int(digits[13]) == d2
