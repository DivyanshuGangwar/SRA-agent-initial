"""Events service — reads/writes structured events from DynamoDB events table.

Provides timeline views, component event history, and event recording for
deployments, config changes, and manual annotations.
"""

from __future__ import annotations

import os
import time
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

import boto3
from boto3.dynamodb.conditions import Key, Attr


class EventsService:
    """DynamoDB-backed event store for the SRE observability pipeline."""

    def __init__(
        self,
        table_name: Optional[str] = None,
        region: Optional[str] = None,
    ):
        self.table_name = table_name or os.environ.get(
            "EVENTS_TABLE", "personal-assistant-dev-events"
        )
        self.region = region or os.environ.get("AWS_REGION", "us-east-1")
        self._dynamodb = boto3.resource("dynamodb", region_name=self.region)
        self._table = self._dynamodb.Table(self.table_name)

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_timeline(
        self,
        hours: int = 24,
        severity: Optional[str] = None,
        event_type: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict]:
        """Get events across all components for a time window.

        Uses GSI to efficiently query by severity or eventType.
        Falls back to scan for unfiltered timeline (fine for small datasets).
        """
        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()

        if severity:
            # Use severity-index GSI
            response = self._table.query(
                IndexName="severity-index",
                KeyConditionExpression=(
                    Key("severity").eq(severity) & Key("timestamp").gte(since)
                ),
                Limit=limit,
                ScanIndexForward=False,  # newest first
            )
        elif event_type:
            # Use type-index GSI
            response = self._table.query(
                IndexName="type-index",
                KeyConditionExpression=(
                    Key("eventType").eq(event_type) & Key("timestamp").gte(since)
                ),
                Limit=limit,
                ScanIndexForward=False,
            )
        else:
            # Scan with timestamp filter (acceptable for small/medium datasets)
            response = self._table.scan(
                FilterExpression=Attr("timestamp").gte(since),
                Limit=limit,
            )

        events = response.get("Items", [])
        # Sort by timestamp descending (scan results aren't ordered)
        events.sort(key=lambda e: e.get("timestamp", ""), reverse=True)
        return events

    def get_component_events(
        self,
        component: str,
        hours: int = 72,
        limit: int = 50,
    ) -> list[dict]:
        """Get events for a specific component (uses partition key)."""
        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()

        response = self._table.query(
            KeyConditionExpression=(
                Key("component").eq(component) & Key("timestamp").gte(since)
            ),
            Limit=limit,
            ScanIndexForward=False,
        )
        return response.get("Items", [])

    def get_active_alarms(self) -> list[dict]:
        """Get currently active (non-resolved) alarm events.

        Finds the latest event per component where state is ALARM.
        Uses two separate queries (alarm + anomaly) because DynamoDB
        KeyConditionExpression does not support OR on partition keys.
        """
        all_items: list[dict] = []

        # Query alarm events
        resp_alarm = self._table.query(
            IndexName="type-index",
            KeyConditionExpression=Key("eventType").eq("alarm"),
            Limit=200,
            ScanIndexForward=False,
        )
        all_items.extend(resp_alarm.get("Items", []))

        # Query anomaly events
        resp_anomaly = self._table.query(
            IndexName="type-index",
            KeyConditionExpression=Key("eventType").eq("anomaly"),
            Limit=200,
            ScanIndexForward=False,
        )
        all_items.extend(resp_anomaly.get("Items", []))

        # For each component+subType, keep only the latest event
        latest_per_component: dict[str, dict] = {}
        for event in sorted(
            all_items, key=lambda e: e.get("timestamp", ""), reverse=True
        ):
            comp = event.get("component", "")
            sub = event.get("subType", "")
            key = f"{comp}:{sub}"

            if key not in latest_per_component:
                latest_per_component[key] = event

        # Filter to only those currently in alarm state
        active = [
            e for e in latest_per_component.values()
            if e.get("metadata", {}).get("currentState") == "ALARM"
        ]
        return active

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def record_event(
        self,
        component: str,
        event_type: str,
        title: str,
        severity: str = "info",
        sub_type: str = "",
        description: str = "",
        source: str = "manual",
        metadata: Optional[dict] = None,
        ttl_days: int = 90,
    ) -> dict:
        """Record a new event (deployment, config change, manual annotation)."""
        now = datetime.now(timezone.utc)
        event_id = f"evt_{uuid.uuid4().hex[:12]}"
        timestamp_key = f"{now.isoformat()}#{event_id}"

        event_record = {
            "component": component,
            "timestamp": timestamp_key,
            "eventId": event_id,
            "eventType": event_type,
            "subType": sub_type or event_type,
            "severity": severity,
            "source": source,
            "title": title,
            "description": description,
            "metadata": metadata or {},
            "expiresAt": int(time.time()) + (ttl_days * 86400),
        }

        self._table.put_item(Item=event_record)
        return event_record

    def record_deployment(
        self,
        component: str,
        version: str = "",
        description: str = "",
        deployed_by: str = "terraform",
    ) -> dict:
        """Convenience method for recording deployments."""
        return self.record_event(
            component=component,
            event_type="deployment",
            title=f"{component}: deployed {version}" if version else f"{component}: deployed",
            severity="info",
            sub_type="deployment",
            description=description,
            source="deployment",
            metadata={
                "version": version,
                "deployedBy": deployed_by,
                "deployedAt": datetime.now(timezone.utc).isoformat(),
            },
        )

    def record_config_change(
        self,
        component: str,
        change_description: str,
        changed_by: str = "terraform",
    ) -> dict:
        """Convenience method for recording configuration changes."""
        return self.record_event(
            component=component,
            event_type="change",
            title=f"{component}: config change",
            severity="info",
            sub_type="config-change",
            description=change_description,
            source="config",
            metadata={
                "changedBy": changed_by,
                "changedAt": datetime.now(timezone.utc).isoformat(),
            },
        )
