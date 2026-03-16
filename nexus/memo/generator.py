"""
MemoGenerator: Orchestrates the full Credit Memorandum generation pipeline.

Pipeline:
1. Build structured context from assessment data
2. Generate all 6 sections concurrently via GPT-4o
3. Quality check each section
4. Render to PDF via WeasyPrint
5. Upload to S3
6. Update assessment record
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from nexus.memo.context_builder import MemoContextBuilder
from nexus.memo.llm_client import NexusLLMClient
from nexus.memo.quality_checker import QualityChecker

SECTIONS_ORDERED = [
    "executive_summary",
    "entity_profile",
    "financial_analysis",
    "risk_assessment",
    "structural_analysis",
    "recommendation",
]


class MemoGenerator:
    """Orchestrates the full Credit Memorandum generation pipeline."""

    def __init__(
        self,
        llm_client: Optional[NexusLLMClient] = None,
        context_builder: Optional[MemoContextBuilder] = None,
        quality_checker: Optional[QualityChecker] = None,
    ):
        self.llm = llm_client or NexusLLMClient()
        self.context_builder = context_builder or MemoContextBuilder()
        self.quality_checker = quality_checker or QualityChecker()

    async def generate(
        self,
        assessment_id: str,
        language: str = "en",
        detail_level: str = "standard",
        assessment_data: Optional[dict] = None,
        db=None,
        feature_store=None,
        graph_client=None,
    ) -> dict:
        """
        Full pipeline:
        1. Build structured context
        2. Generate all 6 sections concurrently
        3. Quality check + regenerate if needed
        4. Render PDF
        5. Return memo dict
        """
        start_time = time.monotonic()
        now = datetime.now(tz=timezone.utc).isoformat()

        # ── 1. Build context ──────────────────────────────────────────────────
        context = self.context_builder.build(
            assessment_id=assessment_id,
            db=db,
            feature_store=feature_store,
            graph_client=graph_client,
            assessment_data=assessment_data,
        )

        # ── 2. Load system prompt ─────────────────────────────────────────────
        system_prompt = self._load_system_prompt(language)

        # ── 3. Generate all sections concurrently ────────────────────────────
        tasks = {
            section: asyncio.create_task(
                self.llm.generate_section(section, context, system_prompt, language)
            )
            for section in SECTIONS_ORDERED
        }
        await asyncio.gather(*tasks.values(), return_exceptions=True)

        sections = {}
        for section_name, task in tasks.items():
            if task.exception():
                sections[section_name] = f"[Generation failed: {task.exception()}]"
            else:
                sections[section_name] = task.result()

        # ── 4. Quality check + regenerate ────────────────────────────────────
        quality_passed = True
        for section_name, text in sections.items():
            result = self.quality_checker.check(section_name, text, context)
            if not result["passed"]:
                quality_passed = False
                # Regenerate once
                try:
                    sections[section_name] = await self.llm.generate_section(
                        section_name, context, system_prompt, language
                    )
                except Exception as exc:
                    sections[section_name] = text  # Keep original if regeneration fails

        # ── 5. Render PDF (optional — requires WeasyPrint + S3) ──────────────
        pdf_url = None
        try:
            from nexus.memo.pdf_renderer import MemoPDFRenderer
            renderer = MemoPDFRenderer()
            pdf_url = await renderer.render(assessment_id, sections, context)
        except Exception:
            pass  # PDF rendering is optional

        generation_time = round(time.monotonic() - start_time, 1)
        word_count = sum(len(s.split()) for s in sections.values())

        return {
            "assessment_id": assessment_id,
            "sections": sections,
            "metadata": {
                "generated_at": now,
                "model": "gpt-4o",
                "language": language,
                "detail_level": detail_level,
                "word_count": word_count,
                "generation_time_seconds": generation_time,
                "quality_check_passed": quality_passed,
            },
            "pdf_url": pdf_url,
        }

    def _load_system_prompt(self, language: str) -> str:
        suffix = "pt" if language == "pt" else "en"
        path = Path(f"nexus/memo/templates/system_prompt_{suffix}.txt")
        if path.exists():
            return path.read_text()
        return (
            "You are a senior credit analyst at an institutional credit fund. "
            "Write precise, factual, Goldman Sachs-style credit memorandum sections. "
            "Base all statements exclusively on the provided data context. "
            "Never invent figures. Write in flowing prose — no bullet points."
        )
