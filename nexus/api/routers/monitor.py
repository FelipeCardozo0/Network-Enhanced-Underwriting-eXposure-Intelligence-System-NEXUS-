"""
GET  /v1/monitor/alerts      — Portfolio alert feed
POST /v1/monitor/alerts/{id}/acknowledge
WS   /v1/monitor/alerts/stream — Real-time WebSocket alert stream
"""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect

from nexus.api.dependencies import get_db
from nexus.api.schemas.requests import AlertAcknowledgeRequest
from nexus.api.schemas.responses import AlertResponse

router = APIRouter()

# In-memory alert queue for WebSocket broadcasting
_connected_clients: list[WebSocket] = []
_recent_alerts: list[dict] = []


@router.get(
    "/monitor/alerts",
    response_model=list[AlertResponse],
    summary="Portfolio-wide EWS alerts",
)
async def get_alerts(
    severity: Optional[Literal["WATCH", "HEIGHTENED", "IMMEDIATE"]] = None,
    jurisdiction: Optional[Literal["BR", "US"]] = None,
    trigger_type: Optional[str] = None,
    since_hours: int = Query(24, description="Return alerts triggered in last N hours"),
    unacknowledged_only: bool = False,
    limit: int = Query(100, le=500),
    db=Depends(get_db),
):
    """Returns portfolio-wide EWS alerts with optional filters."""
    # Stub — real implementation queries ews_alerts table
    return []


@router.post(
    "/monitor/alerts/{alert_id}/acknowledge",
    summary="Acknowledge an alert",
)
async def acknowledge_alert(
    alert_id: str,
    request: AlertAcknowledgeRequest,
    db=Depends(get_db),
):
    """Mark an alert as acknowledged by an analyst."""
    now = datetime.now(tz=timezone.utc).isoformat()
    return {
        "alert_id": alert_id,
        "acknowledged": True,
        "acknowledged_by": request.analyst_id,
        "acknowledged_at": now,
    }


@router.websocket("/monitor/alerts/stream")
async def alert_stream(websocket: WebSocket):
    """
    WebSocket endpoint for real-time alert streaming.

    Message format:
    {
      "type": "ALERT_TRIGGERED" | "ALERT_ACKNOWLEDGED" | "HEARTBEAT",
      "data": ...,
      "timestamp": ISO8601
    }
    Heartbeat sent every 30 seconds.
    """
    await websocket.accept()
    _connected_clients.append(websocket)

    try:
        # Send any recent alerts on connect (last 15 minutes)
        for alert in _recent_alerts[-10:]:
            await websocket.send_json({
                "type": "ALERT_TRIGGERED",
                "data": alert,
                "timestamp": datetime.now(tz=timezone.utc).isoformat(),
            })

        while True:
            # Send heartbeat every 30 seconds and listen for pings
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                if data == "ping":
                    await websocket.send_json({"type": "HEARTBEAT", "data": None,
                                               "timestamp": datetime.now(tz=timezone.utc).isoformat()})
            except asyncio.TimeoutError:
                await websocket.send_json({
                    "type": "HEARTBEAT",
                    "data": None,
                    "timestamp": datetime.now(tz=timezone.utc).isoformat(),
                })
    except (WebSocketDisconnect, Exception):
        if websocket in _connected_clients:
            _connected_clients.remove(websocket)


async def broadcast_alert(alert: dict) -> None:
    """Broadcast a new alert to all connected WebSocket clients."""
    _recent_alerts.append(alert)
    if len(_recent_alerts) > 100:
        _recent_alerts.pop(0)

    message = {
        "type": "ALERT_TRIGGERED",
        "data": alert,
        "timestamp": datetime.now(tz=timezone.utc).isoformat(),
    }
    disconnected = []
    for client in list(_connected_clients):
        try:
            await client.send_json(message)
        except Exception:
            disconnected.append(client)
    for client in disconnected:
        if client in _connected_clients:
            _connected_clients.remove(client)
