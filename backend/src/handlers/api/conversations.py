from common.auth import get_user_id_from_event
from common.pagination import decode_pagination_token, encode_pagination_token
from common.exceptions import AppError
from common.logging_config import setup_logging
from common.response import error, no_content, success
from services.conversation_service import ConversationService

logger = setup_logging(__name__)

conversation_service = ConversationService()


def handler(event, context):
    """REST API handler for conversation operations."""
    http_method = event.get("httpMethod", "")
    path_params = event.get("pathParameters") or {}
    conversation_id = path_params.get("id")

    user_id = get_user_id_from_event(event)
    if not user_id:
        return error("Unauthorized", 401)

    try:
        if http_method == "GET" and not conversation_id:
            return _list_conversations(user_id, event)
        elif http_method == "GET" and conversation_id:
            return _get_conversation(user_id, conversation_id, event)
        elif http_method == "DELETE" and conversation_id:
            return _delete_conversation(user_id, conversation_id)
        else:
            return error("Method not allowed", 405)
    except AppError as e:
        return error(e.message, e.status_code)
    except Exception:
        logger.exception("Error in conversations handler")
        return error("Internal server error", 500)


def _list_conversations(user_id: str, event: dict):
    query_params = event.get("queryStringParameters") or {}
    limit_raw = query_params.get("limit")
    next_token = query_params.get("nextToken")
    limit = None
    if limit_raw:
        try:
            limit = int(limit_raw)
        except ValueError:
            return error("Invalid limit", 400)

    start_key = decode_pagination_token(next_token)
    if limit or next_token:
        conversations, last_key = conversation_service.list_conversations(
            user_id, limit=limit or 50, start_key=start_key
        )
        return success({
            "items": [c.to_api() for c in conversations],
            "nextToken": encode_pagination_token(last_key),
        })

    conversations, _ = conversation_service.list_conversations(user_id)
    return success([c.to_api() for c in conversations])


def _get_conversation(user_id: str, conversation_id: str, event: dict):
    conversation = conversation_service.get_conversation(user_id, conversation_id)
    query_params = event.get("queryStringParameters") or {}
    limit_raw = query_params.get("messageLimit") or query_params.get("limit")
    next_token = query_params.get("messageNextToken") or query_params.get("nextToken")
    limit = None
    if limit_raw:
        try:
            limit = int(limit_raw)
        except ValueError:
            return error("Invalid message limit", 400)

    start_key = decode_pagination_token(next_token)
    messages, last_key = conversation_service.get_messages(
        conversation_id, limit=limit, start_key=start_key
    )
    payload = {
        "conversation": conversation.to_api(),
        "messages": [
            {
                "messageId": m.message_id,
                "role": m.role,
                "content": m.content,
                "sources": m.sources,
                "createdAt": m.created_at,
            }
            for m in messages
        ],
    }
    if limit or next_token:
        payload["nextToken"] = encode_pagination_token(last_key)
    return success(payload)


def _delete_conversation(user_id: str, conversation_id: str):
    conversation_service.delete_conversation(user_id, conversation_id)
    return no_content()
