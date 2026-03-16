"""
ABS Deal Parser: Extract deal terms from SEC indenture documents (LLM-assisted).

Uses Claude API to extract structured deal parameters from unstructured indenture text.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Optional

log = logging.getLogger(__name__)


EXTRACTION_PROMPT = """
You are a structured finance analyst. Extract the following deal parameters from this ABS indenture excerpt.

Return ONLY valid JSON with these fields (use null for missing values):
{
  "deal_name": string,
  "issuer": string,
  "asset_class": string,
  "total_pool_balance_usd": number,
  "pool_gross_yield": number (as decimal, e.g. 0.18 for 18%),
  "tranches": [{"name": string, "balance_usd": number, "coupon_rate": number, "priority": integer}],
  "reserve_account_usd": number,
  "overcollateralization_pct": number (as decimal),
  "excess_spread_annual": number (as decimal),
  "servicing_fee": number (as decimal),
  "closing_date": string (YYYY-MM-DD)
}

Document excerpt:
{document}
"""


class ABSDealParser:
    """
    LLM-assisted extraction of ABS deal parameters from SEC indenture text.
    """

    def __init__(self, anthropic_api_key: Optional[str] = None, model: str = "claude-opus-4-6"):
        self._api_key = anthropic_api_key
        self._model = model

    def parse_indenture(self, document_text: str) -> Optional[dict]:
        """
        Extract deal terms from indenture text.

        Tries LLM extraction first; falls back to regex-based extraction
        if LLM is unavailable.
        """
        if self._api_key:
            return self._llm_extract(document_text)
        return self._regex_extract(document_text)

    def _llm_extract(self, document_text: str) -> Optional[dict]:
        """Use Claude API to extract deal parameters."""
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=self._api_key)
            prompt = EXTRACTION_PROMPT.replace("{document}", document_text[:4000])
            message = client.messages.create(
                model=self._model,
                max_tokens=2048,
                messages=[{"role": "user", "content": prompt}],
            )
            content = message.content[0].text
            # Extract JSON from response
            json_match = re.search(r"\{.*\}", content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except Exception as exc:
            log.warning(f"LLM extraction failed: {exc}. Falling back to regex.")
        return self._regex_extract(document_text)

    def _regex_extract(self, document_text: str) -> Optional[dict]:
        """Fallback regex-based extraction of key deal terms."""
        result: dict = {}

        # Pool balance
        pool_match = re.search(
            r"(?:original|initial|aggregate).*?(?:pool|collateral).*?\$?([\d,]+(?:\.\d+)?)\s*(?:million|billion)?",
            document_text, re.IGNORECASE
        )
        if pool_match:
            val = float(pool_match.group(1).replace(",", ""))
            if "billion" in pool_match.group().lower():
                val *= 1e9
            elif "million" in pool_match.group().lower():
                val *= 1e6
            result["total_pool_balance_usd"] = val

        # Coupon/interest rate
        rate_match = re.search(r"(\d+\.?\d*)\s*%\s*per\s*annum", document_text, re.IGNORECASE)
        if rate_match:
            result["pool_gross_yield"] = float(rate_match.group(1)) / 100

        log.info(f"Regex extraction found {len(result)} fields")
        return result if result else None
