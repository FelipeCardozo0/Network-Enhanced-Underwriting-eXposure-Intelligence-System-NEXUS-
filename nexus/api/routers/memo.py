"""GET /v1/memo/{assessment_id} — Credit memorandum retrieval."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path

from nexus.api.dependencies import get_db
from nexus.api.schemas.responses import MemoStatusResponse

router = APIRouter()


@router.get(
    "/memo/{assessment_id}",
    response_model=MemoStatusResponse,
    summary="Retrieve Credit Memorandum status and content",
    description=(
        "Poll this endpoint after POST /v1/assess/obligor. "
        "Memo is ready within ~120 seconds. "
        "Returns PDF URL when memo_status = 'READY'."
    ),
)
async def get_memo(
    assessment_id: str = Path(..., description="Assessment UUID from assess response"),
    db=Depends(get_db),
):
    """Retrieve memo status and content for a completed assessment."""
    # Stub — real implementation queries assessments table
    return MemoStatusResponse(
        assessment_id=assessment_id,
        memo_status="NOT_REQUESTED",
        memo_url=None,
        sections=None,
        generated_at=None,
        word_count=None,
    )
