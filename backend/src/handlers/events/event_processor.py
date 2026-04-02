"""Event processor Lambda — receives CloudWatch alarm state changes via EventBridge
and writes structured events to the DynamoDB events table."""

import json
import os
import time
import uuid
from datetime import datetime, timezone

import boto3

# Component name mapping: Terraform key → Neo4j node name
COMPONENT_MAP = {
    "authorizer": "authorizer",
    "chat_connect": "chat-connect",
    "chat_disconnect": "chat-disconnect",
    "chat_message": "chat-message",
    "api_conversations": "api-conversations",
    "api_tasks": "api-tasks",
    "api_documents": "api-documents",
    "api_users": "api-users",
    "task_executor": "task-executor",
    "kb_sync": "kb-sync",
}

# Alarm subtype patterns
ALARM_SUBTYPES = {
    "app-errors-anomaly": ("anomaly", "app-errors-anomaly"),
    "app-errors": ("alarm", "app-errors"),
    "runtime-errors": ("alarm", "runtime-errors"),
    "bedrock-throttles": ("alarm", "bedrock-throttles"),
    "dynamodb-errors": ("alarm", "dynamodb-errors"),
    "warnings": ("alarm", "warnings"),
    "cold-starts": ("alarm", "cold-starts"),
}

EVENTS_TABLE = os.environ.get("EVENTS_TABLE", "")
TTL_DAYS = 90

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(EVENTS_TABLE) if EVENTS_TABLE else None


def handler(event, context):
    """Process CloudWatch alarm state change events from EventBridge."""
    print(json.dumps({"level": "INFO", "message": "Event received", "event": event}))

    try:
        detail = event.get("detail", {})
        alarm_name = detail.get("alarmName", "")
        state = detail.get("state", {})
        previous_state = detail.get("previousState", {})

        # Parse alarm name to extract component and alarm type
        component, event_type, sub_type = _parse_alarm_name(alarm_name)

        if not component:
            print(json.dumps({
                "level": "WARNING",
                "message": f"Could not parse component from alarm: {alarm_name}",
            }))
            return {"statusCode": 200, "body": "Skipped — unknown alarm"}

        # Determine severity
        current_state = state.get("value", "UNKNOWN")
        severity = _determine_severity(current_state, event_type, sub_type)

        # Build event record
        now = datetime.now(timezone.utc)
        event_id = f"evt_{uuid.uuid4().hex[:12]}"
        timestamp_key = f"{now.isoformat()}#{event_id}"

        event_record = {
            "component": component,
            "timestamp": timestamp_key,
            "eventId": event_id,
            "eventType": event_type,
            "subType": sub_type,
            "severity": severity,
            "source": "cloudwatch",
            "title": _build_title(component, sub_type, current_state),
            "description": state.get("reason", ""),
            "metadata": {
                "alarmName": alarm_name,
                "previousState": previous_state.get("value", "UNKNOWN"),
                "currentState": current_state,
                "reason": state.get("reason", ""),
                "timestamp": state.get("timestamp", ""),
            },
            "expiresAt": int(time.time()) + (TTL_DAYS * 86400),
        }

        # Write to DynamoDB
        if table:
            table.put_item(Item=event_record)
            print(json.dumps({
                "level": "INFO",
                "message": "Event recorded",
                "component": component,
                "eventType": event_type,
                "severity": severity,
                "alarmState": current_state,
            }))
        else:
            print(json.dumps({
                "level": "ERROR",
                "message": "EVENTS_TABLE not configured",
            }))

        return {"statusCode": 200, "body": json.dumps(event_record, default=str)}

    except Exception as e:
        print(json.dumps({
            "level": "ERROR",
            "message": f"Failed to process event: {str(e)}",
            "error_type": type(e).__name__,
        }))
        raise


def _parse_alarm_name(alarm_name: str):
    """Parse alarm name to extract component and type.

    Alarm name format: {prefix}-{function_key}-{alarm_type}
    Example: personal-assistant-dev-chat_message-app-errors
    """
    # Try each component key (longest first to avoid partial matches)
    for tf_key, neo4j_name in sorted(COMPONENT_MAP.items(), key=lambda x: -len(x[0])):
        if tf_key in alarm_name:
            # Extract the alarm subtype (everything after the component key)
            suffix = alarm_name.split(tf_key)[-1].lstrip("-")

            for pattern, (event_type, sub_type) in ALARM_SUBTYPES.items():
                if pattern in suffix or suffix == pattern:
                    return neo4j_name, event_type, sub_type

            # Default if no subtype pattern matched
            return neo4j_name, "alarm", suffix or "unknown"

    return None, None, None


def _determine_severity(state: str, event_type: str, sub_type: str) -> str:
    """Determine event severity based on alarm state and type."""
    if state == "OK":
        return "info"
    if state == "INSUFFICIENT_DATA":
        return "warning"
    # ALARM state
    if sub_type in ("runtime-errors",):
        return "critical"
    if sub_type in ("app-errors", "app-errors-anomaly", "bedrock-throttles"):
        return "critical" if event_type == "alarm" else "warning"
    return "warning"


def _build_title(component: str, sub_type: str, state: str) -> str:
    """Build a human-readable event title."""
    if state == "OK":
        return f"{component}: {sub_type} resolved"
    return f"{component}: {sub_type} alarm triggered"
