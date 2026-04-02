from common.logging_config import setup_logging
from services.websocket_service import WebSocketService

logger = setup_logging(__name__)

websocket_service = WebSocketService()


def handler(event, context):
    """Handle WebSocket $disconnect route.

    Clean up the connection record from DynamoDB.
    """
    connection_id = event["requestContext"]["connectionId"]
    websocket_service.remove_connection(connection_id)
    return {"statusCode": 200}
