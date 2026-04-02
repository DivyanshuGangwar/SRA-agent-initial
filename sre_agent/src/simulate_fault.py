"""Fault simulation script — injects realistic cascading failure events
into DynamoDB to demonstrate observability correlation.

Scenario: Bedrock model throttling causes chat-message Lambda failures,
which the user sees as UI errors. The observability dashboard should
trace the root cause from chat-message → Bedrock.

Usage:
    python -m src.simulate_fault inject    # Inject fault scenario
    python -m src.simulate_fault clear     # Clear simulated events
    python -m src.simulate_fault status    # Show current events
"""

from __future__ import annotations

import sys
import time
import uuid
from datetime import datetime, timezone, timedelta

from dotenv import load_dotenv

load_dotenv()

from .services.events_service import EventsService


def _ts(minutes_ago: int) -> str:
    """Generate an ISO timestamp for N minutes ago."""
    dt = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    return dt.isoformat()


def _event_id() -> str:
    return f"evt_{uuid.uuid4().hex[:12]}"


# ============================================================
# Fault Scenario: Bedrock Throttling → Chat Failure Cascade
# ============================================================

SCENARIO = [
    # T-20m: Root cause — Bedrock model update (upstream change)
    {
        "component": "Nova Micro",
        "event_type": "deployment",
        "sub_type": "model-update",
        "severity": "info",
        "source": "deployment",
        "title": "Nova Micro: model version updated by AWS",
        "description": "AWS applied a model update to us.amazon.nova-micro-v1:0. New version includes latency changes.",
        "minutes_ago": 20,
        "metadata": {
            "modelId": "us.amazon.nova-micro-v1:0",
            "changeType": "model-update",
            "deployedBy": "aws-managed",
        },
    },
    # T-15m: First sign — Bedrock throttle rate increasing
    {
        "component": "Nova Micro",
        "event_type": "alarm",
        "sub_type": "bedrock-throttles",
        "severity": "warning",
        "source": "cloudwatch",
        "title": "Nova Micro: bedrock-throttles alarm triggered",
        "description": "Threshold Crossed: 3 out of 3 datapoints were greater than the threshold (2.0).",
        "minutes_ago": 15,
        "metadata": {
            "alarmName": "personal-assistant-dev-chat_message-bedrock-throttles",
            "previousState": "OK",
            "currentState": "ALARM",
            "reason": "Threshold Crossed: 3 out of 3 datapoints [3.0, 5.0, 4.0] were greater than the threshold (2.0).",
        },
    },
    # T-10m: chat-message starts showing app errors
    {
        "component": "chat-message",
        "event_type": "alarm",
        "sub_type": "app-errors",
        "severity": "warning",
        "source": "cloudwatch",
        "title": "chat-message: app-errors alarm triggered",
        "description": "Application error count exceeded threshold. Errors caused by upstream Bedrock ThrottlingException.",
        "minutes_ago": 10,
        "metadata": {
            "alarmName": "personal-assistant-dev-chat_message-app-errors",
            "previousState": "OK",
            "currentState": "ALARM",
            "reason": "Threshold Crossed: 1 datapoint [8.0] was greater than or equal to the threshold (5.0).",
        },
    },
    # T-8m: Bedrock throttling gets critical
    {
        "component": "Nova Micro",
        "event_type": "alarm",
        "sub_type": "bedrock-throttles",
        "severity": "critical",
        "source": "cloudwatch",
        "title": "Nova Micro: ThrottlingException rate critical",
        "description": "Bedrock API returning ThrottlingException for 80% of requests.",
        "minutes_ago": 8,
        "metadata": {
            "alarmName": "personal-assistant-dev-chat_message-bedrock-throttles",
            "previousState": "ALARM",
            "currentState": "ALARM",
            "reason": "Threshold Crossed: all datapoints [12.0, 15.0, 18.0] were greater than the threshold (2.0). ThrottlingException rate at 80%.",
        },
    },
    # T-5m: Anomaly detection catches the error spike pattern
    {
        "component": "chat-message",
        "event_type": "anomaly",
        "sub_type": "app-errors-anomaly",
        "severity": "critical",
        "source": "cloudwatch",
        "title": "chat-message: app-errors-anomaly alarm triggered",
        "description": "ML anomaly detection band breached. Error rate 4x above expected baseline.",
        "minutes_ago": 5,
        "metadata": {
            "alarmName": "personal-assistant-dev-chat_message-app-errors-anomaly",
            "previousState": "OK",
            "currentState": "ALARM",
            "reason": "Thresholds Crossed: 2 datapoints [23.0, 31.0] were greater than the upper thresholds of the ANOMALY_DETECTION_BAND [6.2, 7.1].",
        },
    },
    # T-3m: Cascading — conversation list API also failing
    {
        "component": "api-conversations",
        "event_type": "alarm",
        "sub_type": "app-errors",
        "severity": "warning",
        "source": "cloudwatch",
        "title": "api-conversations: app-errors alarm triggered",
        "description": "Conversation listing returning errors. Likely cascade from chat-message failures.",
        "minutes_ago": 3,
        "metadata": {
            "alarmName": "personal-assistant-dev-api_conversations-app-errors",
            "previousState": "OK",
            "currentState": "ALARM",
            "reason": "Threshold Crossed: 1 datapoint [6.0] was greater than or equal to the threshold (5.0).",
        },
    },
    # T-1m: Runtime errors — chat-message timing out
    {
        "component": "chat-message",
        "event_type": "alarm",
        "sub_type": "runtime-errors",
        "severity": "critical",
        "source": "cloudwatch",
        "title": "chat-message: runtime-errors alarm triggered",
        "description": "Lambda function timing out waiting for Bedrock ConverseStream API response.",
        "minutes_ago": 1,
        "metadata": {
            "alarmName": "personal-assistant-dev-chat_message-runtime-errors",
            "previousState": "OK",
            "currentState": "ALARM",
            "reason": "Threshold Crossed: 1 datapoint [3.0] was greater than or equal to the threshold (1.0). Task timed out after 120.00 seconds.",
        },
    },
    # T-0: WebSocket API also affected (user can't connect)
    {
        "component": "WebSocket API",
        "event_type": "alarm",
        "sub_type": "5xx-errors",
        "severity": "warning",
        "source": "cloudwatch",
        "title": "WebSocket API: 5xx error rate alarm triggered",
        "description": "WebSocket API returning 5xx errors due to backend Lambda failures.",
        "minutes_ago": 0,
        "metadata": {
            "alarmName": "personal-assistant-dev-websocket-api-5xx-errors",
            "previousState": "OK",
            "currentState": "ALARM",
            "reason": "Threshold Crossed: 1 datapoint [12.0] was greater than or equal to the threshold (5.0).",
        },
    },
]


def inject_events():
    """Inject the fault scenario events into DynamoDB."""
    print("\n🔥 Injecting fault scenario: Bedrock Throttling → Chat Failure Cascade\n")

    svc = EventsService()
    injected = []

    for i, event_def in enumerate(SCENARIO):
        minutes_ago = event_def.pop("minutes_ago")

        event = svc.record_event(
            component=event_def["component"],
            event_type=event_def["event_type"],
            title=event_def["title"],
            severity=event_def["severity"],
            sub_type=event_def["sub_type"],
            description=event_def["description"],
            source=event_def["source"],
            metadata=event_def["metadata"],
        )

        # Fix the timestamp to be relative to now (record_event uses current time)
        # We need to update the item with the correct backdated timestamp
        ts = _ts(minutes_ago)
        event_id = event["eventId"]
        new_timestamp = f"{ts}#{event_id}"

        # Delete the auto-timestamped record and re-insert with correct time
        svc._table.delete_item(
            Key={"component": event["component"], "timestamp": event["timestamp"]}
        )

        event["timestamp"] = new_timestamp
        svc._table.put_item(Item=event)

        severity_icon = {"critical": "🔴", "warning": "🟡", "info": "🔵"}.get(
            event_def["severity"], "⚪"
        )
        print(
            f"  {severity_icon} T-{minutes_ago:02d}m  {event_def['component']:25s}  "
            f"{event_def['event_type']:12s}  {event_def['title']}"
        )
        injected.append(event)

        # Restore the popped key
        event_def["minutes_ago"] = minutes_ago

    print(f"\n✅ Injected {len(injected)} events into DynamoDB table: {svc.table_name}")
    print("\n📊 Open the observability dashboard: http://localhost:8050/observability")
    print("   1. Check Active Alarms (left panel) — should show 4-5 active alarms")
    print("   2. Check Timeline — 8 events showing the cascade")
    print('   3. Select "chat-message" in Root Cause Analysis (right panel)')
    print("   4. See probable cause: bedrock-nova-micro deployment (highest relevance)")
    print()


def clear_events():
    """Clear all simulated events from DynamoDB."""
    print("\n🧹 Clearing simulated events...\n")

    svc = EventsService()
    components = set(e["component"] for e in SCENARIO)

    deleted = 0
    for component in components:
        events = svc.get_component_events(component, hours=24, limit=100)
        for event in events:
            svc._table.delete_item(
                Key={"component": event["component"], "timestamp": event["timestamp"]}
            )
            deleted += 1
            print(f"  ❌ Deleted: {event.get('title', 'unknown')}")

    print(f"\n✅ Deleted {deleted} events\n")


def show_status():
    """Show current events in the table."""
    print("\n📋 Current events in DynamoDB events table\n")

    svc = EventsService()
    events = svc.get_timeline(hours=24, limit=50)

    if not events:
        print("  (no events found in last 24 hours)")
        print("  Run: python -m src.simulate_fault inject")
        return

    for event in events:
        severity_icon = {"critical": "🔴", "warning": "🟡", "info": "🔵"}.get(
            event.get("severity", ""), "⚪"
        )
        ts = event.get("timestamp", "").split("#")[0]
        if ts:
            try:
                dt = datetime.fromisoformat(ts)
                age = datetime.now(timezone.utc) - dt
                age_str = f"{int(age.total_seconds() / 60)}m ago"
            except Exception:
                age_str = ts[:19]
        else:
            age_str = "?"

        print(
            f"  {severity_icon} {age_str:>8s}  {event.get('component', ''):25s}  "
            f"{event.get('eventType', ''):12s}  {event.get('title', '')}"
        )

    print(f"\n  Total: {len(events)} events\n")


# ============================================================
# CLI
# ============================================================

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    command = sys.argv[1].lower()

    if command == "inject":
        inject_events()
    elif command == "clear":
        clear_events()
    elif command == "status":
        show_status()
    else:
        print(f"Unknown command: {command}")
        print("Usage: python -m src.simulate_fault [inject|clear|status]")
        sys.exit(1)


if __name__ == "__main__":
    main()
