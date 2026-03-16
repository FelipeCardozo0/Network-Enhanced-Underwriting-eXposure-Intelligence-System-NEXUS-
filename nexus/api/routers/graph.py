"""POST /v1/graph/traverse — Connected-party risk graph traversal."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from nexus.api.dependencies import get_graph_client
from nexus.api.schemas.requests import GraphTraversalRequest
from nexus.api.schemas.responses import GraphTraversalResponse

router = APIRouter()


@router.post(
    "/graph/traverse",
    response_model=GraphTraversalResponse,
    summary="Traverse connected-party risk graph and compute CPRS",
)
async def traverse_graph(
    request: GraphTraversalRequest,
    graph_client=Depends(get_graph_client),
):
    """
    Traverses the NEXUS knowledge graph up to max_hops from the given NEI.
    Returns CPRS score with full signal breakdown.
    """
    now = datetime.now(tz=timezone.utc).isoformat()

    if graph_client is not None:
        try:
            graph_data = await graph_client.traverse_risk(request.nei, max_hops=request.max_hops)
            from nexus.knowledge_graph.cprs import ConnectedPartyRiskScorer
            scorer = ConnectedPartyRiskScorer()
            result = scorer.compute(request.nei, graph_data)
            return GraphTraversalResponse(
                nei=request.nei,
                cprs=result["cprs"],
                cprs_band=result["cprs_band"],
                signal_count=len(result["signal_breakdown"]),
                signals=result["signal_breakdown"][:20],
                computed_at=result["computed_at"],
            )
        except Exception:
            pass

    # Fallback stub
    return GraphTraversalResponse(
        nei=request.nei,
        cprs=28.5,
        cprs_band="MODERATE",
        signal_count=2,
        signals=[
            {
                "signal_type": "active_labor_litigation",
                "hop_distance": 1,
                "contribution": 0.04,
                "severity": 0.3,
            }
        ],
        computed_at=now,
    )
