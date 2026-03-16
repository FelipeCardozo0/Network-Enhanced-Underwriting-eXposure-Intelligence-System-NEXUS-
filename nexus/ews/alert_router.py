"""
AlertRouter: Routes EWS alerts to Slack, email, webhook, and PagerDuty
based on severity level.
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Optional

import httpx
import structlog

from nexus.ews.trigger_engine import Alert

log = structlog.get_logger()


class AlertRouter:
    """Routes alerts to notification channels based on severity."""

    async def route(self, alert: Alert) -> None:
        tasks = []
        if alert.severity == "IMMEDIATE":
            tasks += [
                self._send_pagerduty(alert),
                self._send_slack(alert, channel="#nexus-critical"),
                self._send_email(alert, recipients=os.environ.get(
                    "CREDIT_COMMITTEE_EMAIL", "credit-committee@nexus.io"
                )),
                self._send_webhook(alert),
            ]
        elif alert.severity == "HEIGHTENED":
            tasks += [
                self._send_slack(alert, channel="#nexus-alerts"),
                self._send_email(alert, recipients=os.environ.get(
                    "MONITORING_EMAIL", "monitoring@nexus.io"
                )),
                self._send_webhook(alert),
            ]
        else:  # WATCH
            tasks += [
                self._send_slack(alert, channel="#nexus-watch"),
            ]

        results = await asyncio.gather(*tasks, return_exceptions=True)
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                log.warning("alert_routing_failed", task_index=i, error=str(result))

    async def _send_pagerduty(self, alert: Alert) -> None:
        """POST to PagerDuty Events API v2."""
        routing_key = os.environ.get("PAGERDUTY_ROUTING_KEY", "")
        if not routing_key:
            log.debug("pagerduty_routing_key_not_set")
            return

        payload = {
            "routing_key": routing_key,
            "event_action": "trigger",
            "dedup_key": f"nexus-{alert.nei}-{alert.trigger_type}",
            "payload": {
                "summary": f"NEXUS CRITICAL: {alert.trigger_type} — {alert.entity_name}",
                "severity": "critical",
                "source": "nexus-ews",
                "custom_details": {
                    "nei": alert.nei,
                    "signal_value": alert.signal_value,
                    "description": alert.description,
                    "recommended_action": alert.recommended_action,
                },
            },
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://events.pagerduty.com/v2/enqueue", json=payload
            )
            resp.raise_for_status()

    async def _send_slack(self, alert: Alert, channel: str = "#nexus-alerts") -> None:
        """POST Slack message via webhook."""
        webhook_url = os.environ.get("SLACK_WEBHOOK_URL", "")
        if not webhook_url:
            log.debug("slack_webhook_not_set")
            return

        color_map = {"IMMEDIATE": "#C0392B", "HEIGHTENED": "#F39C12", "WATCH": "#3498DB"}
        color = color_map.get(alert.severity, "#95A5A6")

        payload = {
            "channel": channel,
            "attachments": [{
                "color": color,
                "title": f"[{alert.severity}] {alert.trigger_type} — {alert.entity_name}",
                "text": alert.description,
                "fields": [
                    {"title": "Signal", "value": f"{alert.signal_value:.4f}", "short": True},
                    {"title": "Threshold", "value": f"{alert.threshold_value:.4f}", "short": True},
                    {"title": "Action", "value": alert.recommended_action, "short": False},
                ],
                "footer": f"NEXUS EWS | NEI: {alert.nei}",
                "ts": alert.triggered_at,
            }],
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(webhook_url, json=payload)
            resp.raise_for_status()

    async def _send_email(self, alert: Alert, recipients: str = "") -> None:
        """Send email via SendGrid or SMTP."""
        sendgrid_key = os.environ.get("SENDGRID_API_KEY", "")
        if not sendgrid_key or not recipients:
            log.debug("email_not_configured")
            return

        payload = {
            "personalizations": [{"to": [{"email": r.strip()} for r in recipients.split(",")]}],
            "from": {"email": os.environ.get("FROM_EMAIL", "alerts@nexus.io"), "name": "NEXUS EWS"},
            "subject": f"[{alert.severity}] NEXUS Alert: {alert.trigger_type} — {alert.entity_name}",
            "content": [{"type": "text/plain", "value": (
                f"Alert: {alert.trigger_type}\n"
                f"Severity: {alert.severity}\n"
                f"Entity: {alert.entity_name} (NEI: {alert.nei})\n\n"
                f"Description:\n{alert.description}\n\n"
                f"Recommended Action:\n{alert.recommended_action}\n\n"
                f"Triggered at: {alert.triggered_at}"
            )}],
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.sendgrid.com/v3/mail/send",
                json=payload,
                headers={"Authorization": f"Bearer {sendgrid_key}"},
            )
            resp.raise_for_status()

    async def _send_webhook(self, alert: Alert) -> None:
        """POST to client-configured webhook URL."""
        webhook_url = os.environ.get("CLIENT_WEBHOOK_URL", "")
        if not webhook_url:
            return
        payload = {
            "alert_id": f"nexus-{alert.nei}-{alert.trigger_type}",
            "nei": alert.nei,
            "entity_name": alert.entity_name,
            "trigger_type": alert.trigger_type,
            "severity": alert.severity,
            "description": alert.description,
            "signal_value": alert.signal_value,
            "threshold_value": alert.threshold_value,
            "recommended_action": alert.recommended_action,
            "triggered_at": alert.triggered_at,
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(webhook_url, json=payload)
            resp.raise_for_status()
