import json

import boto3

from common.auth import get_user_id_from_event
from common.config import config
from common.logging_config import setup_logging
from common.response import error, success
from models.user import UserPreferences

logger = setup_logging(__name__)

dynamodb = boto3.resource("dynamodb", region_name=config.aws_region)
# Store user preferences in the conversations table with a special SK
# or in a dedicated users table. Using conversations table for simplicity.
users_table = dynamodb.Table(config.conversations_table)


def handler(event, context):
    """REST API handler for user preferences."""
    http_method = event.get("httpMethod", "")

    user_id = get_user_id_from_event(event)
    if not user_id:
        return error("Unauthorized", 401)

    try:
        if http_method == "GET":
            return _get_preferences(user_id)
        elif http_method == "PUT":
            return _update_preferences(user_id, event)
        else:
            return error("Method not allowed", 405)
    except Exception:
        logger.exception("Error in users handler")
        return error("Internal server error", 500)


def _get_preferences(user_id: str):
    response = users_table.get_item(
        Key={"userId": user_id, "conversationId": "preferences"}
    )
    item = response.get("Item")
    if item:
        prefs = UserPreferences.from_dynamo(item)
    else:
        prefs = UserPreferences(user_id=user_id)
    return success(prefs.to_api())


def _update_preferences(user_id: str, event: dict):
    body = json.loads(event.get("body", "{}"))

    # Load existing or create new
    response = users_table.get_item(
        Key={"userId": user_id, "conversationId": "preferences"}
    )
    item = response.get("Item")
    if item:
        prefs = UserPreferences.from_dynamo(item)
    else:
        prefs = UserPreferences(user_id=user_id)

    # Update fields
    for field in ["displayName", "defaultModel", "useKnowledgeBase",
                  "maxHistoryMessages", "emailNotifications"]:
        if field in body:
            # Convert camelCase to snake_case for Pydantic
            snake_field = "".join(
                f"_{c.lower()}" if c.isupper() else c for c in field
            ).lstrip("_")
            if hasattr(prefs, snake_field):
                setattr(prefs, snake_field, body[field])

    dynamo_item = prefs.to_dynamo()
    dynamo_item["conversationId"] = "preferences"  # Use conversations table
    users_table.put_item(Item=dynamo_item)

    return success(prefs.to_api())
