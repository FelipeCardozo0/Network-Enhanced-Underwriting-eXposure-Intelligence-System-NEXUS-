"""
NexusLLMClient: OpenAI GPT-4o wrapper for Credit Memorandum generation.

Uses structured context injection to prevent hallucination.
CRITICAL: LLM output is grounded exclusively in the provided context dict.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from tenacity import retry, stop_after_attempt, wait_exponential

try:
    import openai
    _OPENAI_AVAILABLE = True
except ImportError:
    _OPENAI_AVAILABLE = False

SYSTEM_PROMPT_CONSTRAINTS = """
CRITICAL INSTRUCTIONS — MUST FOLLOW EXACTLY:

1. Use ONLY the numbers and facts in the provided context JSON.
   Do not invent, estimate, or extrapolate any figures not present in the context.

2. If data is missing for a point, explicitly write "data unavailable as of [evaluation_date]"
   rather than omitting the point or inventing a figure.

3. Write in the tone of a Goldman Sachs credit analyst memo:
   precise, direct, no hedging language, no filler phrases.

4. Never use bullet points — write in flowing professional prose paragraphs only.

5. All monetary figures must include currency (BRL or USD) and the period they cover.

6. Begin with conclusions, not preamble. The reader should know the recommendation
   within the first sentence of the executive summary.

7. Output only the section body text — no section headings.
"""


class NexusLLMClient:
    """OpenAI GPT-4o wrapper for Credit Memorandum section generation."""

    MODEL = "gpt-4o"
    MAX_TOKENS_PER_SECTION = 800
    TEMPERATURE = 0.2

    def __init__(self, api_key: str | None = None):
        self._api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        if _OPENAI_AVAILABLE and self._api_key:
            self._client = openai.AsyncOpenAI(api_key=self._api_key)
        else:
            self._client = None

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=30))
    async def generate_section(
        self,
        section_name: str,
        context: dict,
        system_prompt: str,
        language: str = "en",
    ) -> str:
        """
        Generate a single Credit Memorandum section.

        Falls back to a structured stub if OpenAI is not configured.
        """
        if self._client is None:
            return self._generate_stub(section_name, context, language)

        section_guidance = self._load_section_prompt(section_name)
        user_message = (
            f"Generate the {section_name.replace('_', ' ').title()} section "
            f"of a Credit Memorandum.\n\n"
            f"VERIFIED DATA CONTEXT (use exclusively — do not invent figures):\n"
            f"{json.dumps(context, indent=2, ensure_ascii=False, default=str)}\n\n"
            f"SECTION GUIDANCE:\n{section_guidance}\n\n"
            f"Output language: {'Brazilian Portuguese' if language == 'pt' else 'English'}.\n"
            f"Do not include a section heading — output only the body text.\n"
            f"Target: 3–5 paragraphs for standard detail level."
        )

        response = await self._client.chat.completions.create(
            model=self.MODEL,
            messages=[
                {"role": "system", "content": system_prompt + "\n\n" + SYSTEM_PROMPT_CONSTRAINTS},
                {"role": "user",   "content": user_message},
            ],
            max_tokens=self.MAX_TOKENS_PER_SECTION,
            temperature=self.TEMPERATURE,
        )
        return response.choices[0].message.content

    def _generate_stub(self, section_name: str, context: dict, language: str) -> str:
        """Deterministic stub for when OpenAI is not available (testing/dev)."""
        entity = context.get("entity_profile", {}).get("legal_name", "[ENTITY]")
        score = context.get("credit_scores", {})
        rec = context.get("recommendation", {})

        stubs = {
            "executive_summary": (
                f"We recommend {rec.get('decision', 'REFER')} of the proposed "
                f"{rec.get('asset_class', 'credit')} facility for {entity} at "
                f"{rec.get('recommended_spread_string', 'pricing TBD')}. "
                f"The 1-year probability of default is estimated at "
                f"{score.get('pd_estimate_pct', 0)*100:.1f}%, implying an Expected Loss of "
                f"{score.get('expected_loss', 0):,.0f} {score.get('currency', 'BRL')}. "
                f"[Stub: OpenAI not configured — configure OPENAI_API_KEY for full memo.]"
            ),
            "entity_profile": (
                f"{entity} is a {context.get('entity_profile', {}).get('size_class', 'company')} "
                f"operating in {context.get('entity_profile', {}).get('industry_description', 'its sector')}. "
                f"[Stub section — configure OPENAI_API_KEY for full content.]"
            ),
            "financial_analysis": (
                f"Financial data as of {context.get('financial_summary', {}).get('financial_data_as_of', 'N/A')}. "
                f"DSCR: {context.get('financial_summary', {}).get('dscr', 'N/A')}x. "
                f"[Stub section — configure OPENAI_API_KEY for full content.]"
            ),
            "risk_assessment": (
                f"CPRS score of {context.get('graph_risk_summary', {}).get('cprs', 0):.0f}/100 ({context.get('graph_risk_summary', {}).get('cprs_band', 'N/A')} band). "
                f"[Stub section — configure OPENAI_API_KEY for full content.]"
            ),
            "structural_analysis": (
                f"The proposed structure includes {rec.get('asset_class', 'N/A')} collateral "
                f"with a tenor of {rec.get('tenor_months', 'N/A')} months. "
                f"[Stub section — configure OPENAI_API_KEY for full content.]"
            ),
            "recommendation": (
                f"Based on the foregoing analysis, we recommend {rec.get('decision', 'REFER')} "
                f"at {rec.get('recommended_spread_string', 'pricing TBD')}, subject to the "
                f"covenants and monitoring requirements set out herein. "
                f"[Stub section — configure OPENAI_API_KEY for full content.]"
            ),
        }
        return stubs.get(section_name, f"[{section_name} — stub content]")

    def _load_section_prompt(self, section_name: str) -> str:
        path = Path(f"nexus/memo/templates/section_prompts/{section_name}.txt")
        if path.exists():
            return path.read_text()
        return f"Write the {section_name.replace('_', ' ')} section of the credit memorandum."
