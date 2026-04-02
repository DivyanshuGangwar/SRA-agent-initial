from common.auth import get_user_id_from_event
from common.logging_config import setup_logging
from services.websocket_service import WebSocketService

logger = setup_logging(__name__)

websocket_service = WebSocketService()


def handler(event, context):
    """Handle WebSocket $connect route.

    The Lambda authorizer has already validated the JWT by the time we get here.
    We just need to store the connection ID mapped to the user ID.
    """
    connection_id = event["requestContext"]["connectionId"]
    user_id = get_user_id_from_event(event)

    if not user_id:
        logger.warning(f"No user ID found for connection {connection_id}")
        return {"statusCode": 401}

    websocket_service.register_connection(connection_id, user_id)
    return {"statusCode": 200}
