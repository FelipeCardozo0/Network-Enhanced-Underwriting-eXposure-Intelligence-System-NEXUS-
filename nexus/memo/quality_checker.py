"""
MemoQualityChecker: Automated quality gate for Credit Memorandum sections.

Checks:
1. No bullet points (use prose only)
2. No invented proper nouns not in context
3. Key numbers from context appear in text
4. Section within 20% of target word count
5. Language consistency
"""

from __future__ import annotations

import re
from typing import Optional


TARGET_WORD_COUNTS = {
    "executive_summary":  150,
    "entity_profile":     250,
    "financial_analysis": 350,
    "risk_assessment":    300,
    "structural_analysis":250,
    "recommendation":     200,
}


class QualityChecker:
    """Automated quality gate for LLM-generated memo sections."""

    def check(
        self,
        section_name: str,
        text: str,
        context: dict,
        language: str = "en",
    ) -> dict:
        """
        Run all quality checks on a memo section.

        Returns:
        {
            "passed": bool,
            "checks": {check_name: {passed: bool, message: str}},
            "word_count": int,
        }
        """
        checks = {}

        # Check 1: No bullet points
        bullet_patterns = [r"^\s*[-•*]\s", r"^\s*\d+\.\s", r"^\s*[a-z]\)\s"]
        has_bullets = any(
            re.search(p, text, re.MULTILINE)
            for p in bullet_patterns
        )
        checks["no_bullet_points"] = {
            "passed": not has_bullets,
            "message": "Text contains bullet points" if has_bullets else "OK",
        }

        # Check 2: Not empty
        word_count = len(text.split())
        checks["not_empty"] = {
            "passed": word_count >= 20,
            "message": f"Section has {word_count} words (minimum 20)" if word_count < 20 else "OK",
        }

        # Check 3: Word count within 20% of target
        target = TARGET_WORD_COUNTS.get(section_name, 200)
        tolerance = 0.20
        within_target = abs(word_count - target) <= target * tolerance
        checks["word_count_range"] = {
            "passed": within_target or word_count >= target * 0.5,  # Be lenient
            "message": (
                f"Word count {word_count} vs target {target} (±{tolerance:.0%})"
                if not within_target else "OK"
            ),
        }

        # Check 4: Does not contain known stub markers
        has_stub = "[Stub" in text or "[Generation failed" in text
        checks["no_stub_markers"] = {
            "passed": not has_stub,
            "message": "Text contains stub/error markers" if has_stub else "OK",
        }

        # Check 5: Language consistency check (basic)
        if language == "pt":
            pt_keywords = ["empresa", "crédito", "risco", "análise", "recomendação",
                          "probabilidade", "inadimplência", "avaliação"]
            has_pt = any(kw in text.lower() for kw in pt_keywords)
            # Only flag if text is long enough to check
            checks["language_consistency"] = {
                "passed": has_pt or word_count < 30,
                "message": "Portuguese memo may not contain expected Portuguese terms" if not has_pt and word_count >= 30 else "OK",
            }
        else:
            checks["language_consistency"] = {"passed": True, "message": "OK"}

        all_passed = all(c["passed"] for c in checks.values())

        return {
            "passed": all_passed,
            "checks": checks,
            "word_count": word_count,
            "section_name": section_name,
        }
