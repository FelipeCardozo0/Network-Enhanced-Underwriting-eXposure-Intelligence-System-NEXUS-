"""
MemoPDFRenderer: Generates institutional-quality Credit Memorandum PDFs.

Uses WeasyPrint (HTML → PDF) with Goldman Sachs-inspired stylesheet:
- Navy (#0A1628) header bar with NEXUS logo and CONFIDENTIAL stamp
- 12pt Times New Roman body text
- Section headings Arial Bold 14pt dark navy
- Metric highlights in accent gold (#C9A84C)
- Alternating row shading on data tables
- Running footer: [Entity] | Credit Assessment | [Date] | Page N of M
- A4 paper size
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

try:
    from weasyprint import HTML, CSS
    _WEASYPRINT_AVAILABLE = True
except ImportError:
    _WEASYPRINT_AVAILABLE = False

S3_BUCKET = os.environ.get("AWS_S3_BUCKET", "nexus-data-lake")

SECTIONS_LABELS = {
    "executive_summary":  "Executive Summary",
    "entity_profile":     "Entity Profile",
    "financial_analysis": "Financial Analysis",
    "risk_assessment":    "Risk Assessment",
    "structural_analysis":"Structural Analysis",
    "recommendation":     "Recommendation",
}


class MemoPDFRenderer:
    """Renders Credit Memorandum to PDF and uploads to S3."""

    def __init__(self, css_path: str = "nexus/memo/templates/pdf_stylesheet.css"):
        self._css_path = css_path

    async def render(
        self,
        assessment_id: str,
        sections: dict,
        context: dict,
    ) -> str:
        """
        Assemble HTML, render to PDF, upload to S3.
        Returns S3 URL.
        """
        html = self._build_html(sections, context)

        if not _WEASYPRINT_AVAILABLE:
            # Save HTML fallback when WeasyPrint not installed
            html_path = f"/tmp/nexus_memo_{assessment_id}.html"
            Path(html_path).write_text(html)
            return f"file://{html_path}"

        css = None
        if Path(self._css_path).exists():
            css = CSS(filename=self._css_path)

        pdf_bytes = HTML(string=html).write_pdf(
            stylesheets=[css] if css else []
        )

        # Attempt S3 upload
        try:
            s3_url = await self._upload_to_s3(assessment_id, pdf_bytes)
            return s3_url
        except Exception:
            # Fallback: write to local /tmp
            local_path = f"/tmp/nexus_memo_{assessment_id}.pdf"
            Path(local_path).write_bytes(pdf_bytes)
            return f"file://{local_path}"

    def _build_html(self, sections: dict, context: dict) -> str:
        meta = context.get("assessment_metadata", {})
        entity = context.get("entity_profile", {})
        rec = context.get("recommendation", {})
        score = context.get("credit_scores", {})

        entity_name = entity.get("legal_name", "[ENTITY NAME]")
        eval_date = meta.get("evaluation_date", "")
        assessment_id = meta.get("assessment_id", "")
        decision = rec.get("decision", "")
        pd = score.get("pd_estimate_pct", 0)
        el = score.get("expected_loss", 0)

        sections_html = ""
        for section_key in SECTIONS_LABELS:
            label = SECTIONS_LABELS[section_key]
            text = sections.get(section_key, "")
            paragraphs = "\n".join(
                f"<p>{para}</p>" for para in text.split("\n") if para.strip()
            )
            sections_html += f"""
            <section>
                <h2>{label}</h2>
                {paragraphs}
            </section>
            """

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>NEXUS Credit Memorandum — {entity_name}</title>
<style>
  @page {{
    size: A4;
    margin: 2cm 2.5cm;
    @bottom-center {{
      content: "{entity_name} | Credit Assessment | {eval_date} | Page " counter(page) " of " counter(pages);
      font-size: 9pt; color: #666;
    }}
  }}
  body {{ font-family: "Times New Roman", serif; font-size: 12pt; color: #222; line-height: 1.6; }}
  .header {{ background: #0A1628; color: white; padding: 20px 30px; margin: -20px -30px 30px; }}
  .header h1 {{ font-family: Arial, sans-serif; font-size: 20pt; margin: 0; color: #C9A84C; }}
  .header .subtitle {{ font-size: 10pt; color: #aaa; margin-top: 4px; }}
  .confidential {{ float: right; color: #C0392B; font-weight: bold; font-size: 12pt; border: 2px solid #C0392B; padding: 4px 10px; }}
  .cover-metrics {{ background: #f0f4f8; padding: 15px; margin: 20px 0; border-left: 4px solid #C9A84C; }}
  .metric-row {{ display: flex; gap: 30px; margin: 8px 0; }}
  .metric {{ text-align: center; }}
  .metric-value {{ font-size: 22pt; font-weight: bold; color: #0A1628; }}
  .metric-label {{ font-size: 9pt; color: #666; }}
  h2 {{ font-family: Arial, sans-serif; font-size: 14pt; color: #0A1628; font-weight: bold;
        border-bottom: 1px solid #C9A84C; padding-bottom: 4px; margin-top: 28px; }}
  p {{ margin: 10px 0; text-align: justify; }}
  .decision-{decision.lower().replace('_', '-')} {{ color: #1A6B3A; font-weight: bold; }}
</style>
</head>
<body>
  <div class="header">
    <span class="confidential">CONFIDENTIAL</span>
    <h1>NEXUS Credit Memorandum</h1>
    <div class="subtitle">Assessment ID: {assessment_id} | {eval_date}</div>
  </div>

  <div class="cover-metrics">
    <div class="metric-row">
      <div class="metric">
        <div class="metric-value decision-{decision.lower().replace('_', '-')}">{decision}</div>
        <div class="metric-label">Recommendation</div>
      </div>
      <div class="metric">
        <div class="metric-value">{pd*100:.1f}%</div>
        <div class="metric-label">1Y PD Estimate</div>
      </div>
      <div class="metric">
        <div class="metric-value">{el:,.0f}</div>
        <div class="metric-label">Expected Loss ({score.get('currency', 'BRL')})</div>
      </div>
      <div class="metric">
        <div class="metric-value">{rec.get('recommended_spread_string', '—')}</div>
        <div class="metric-label">Recommended Spread</div>
      </div>
    </div>
  </div>

  {sections_html}

  <section style="margin-top: 40px; font-size: 9pt; color: #666; border-top: 1px solid #ddd; padding-top: 10px;">
    <p><strong>Disclaimer:</strong> This credit memorandum is generated by the NEXUS Credit
    Intelligence Platform and is intended for the exclusive use of the authorized recipient.
    The analysis is based on data available as of the evaluation date and is subject to the
    limitations of the underlying models. This document does not constitute financial advice
    and should be reviewed by qualified credit analysts before any investment decision.</p>
  </section>
</body>
</html>"""

    async def _upload_to_s3(self, assessment_id: str, pdf_bytes: bytes) -> str:
        """Upload PDF to S3. Raises on failure."""
        import boto3
        s3_key = f"memos/{assessment_id}.pdf"
        s3 = boto3.client("s3")
        s3.put_object(
            Bucket=S3_BUCKET,
            Key=s3_key,
            Body=pdf_bytes,
            ContentType="application/pdf",
            ServerSideEncryption="AES256",
        )
        return f"https://{S3_BUCKET}.s3.amazonaws.com/{s3_key}"
