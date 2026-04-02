import json
import time

import boto3

from common.config import config
from common.logging_config import setup_logging

logger = setup_logging(__name__)


class WebSocketService:
    """Manages WebSocket connections and pushes messages to clients."""

    def __init__(self, endpoint_url: str | None = None):
        self.endpoint_url = endpoint_url or config.websocket_endpoint
        self._apigw_client = None
        dynamodb = boto3.resource("dynamodb", region_name=config.aws_region)
        self.connections_table = dynamodb.Table(config.connections_table)

    @property
    def apigw(self):
        """Lazy-initialize the API Gateway Management API client."""
        if self._apigw_client is None:
            self._apigw_client = boto3.client(
                "apigatewaymanagementapi",
                endpoint_url=self.endpoint_url,
            )
        return self._apigw_client

    def register_connection(self, connection_id: str, user_id: str) -> None:
        """Store a new WebSocket connection."""
        self.connections_table.put_item(
            Item={
                "connectionId": connection_id,
                "userId": user_id,
                "connectedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "ttl": int(time.time()) + 7200,  # 2 hour TTL
            }
        )
        logger.info(f"Registered connection {connection_id} for user {user_id}")

    def remove_connection(self, connection_id: str) -> None:
        """Remove a WebSocket connection."""
        self.connections_table.delete_item(Key={"connectionId": connection_id})
        logger.info(f"Removed connection {connection_id}")

    def get_user_for_connection(self, connection_id: str) -> str | None:
        """Look up the user ID for a WebSocket connection."""
        response = self.connections_table.get_item(Key={"connectionId": connection_id})
        item = response.get("Item")
        return item.get("userId") if item else None

    def send_to_connection(self, connection_id: str, data: dict) -> bool:
        """Send a JSON message to a WebSocket connection."""
        try:
            self.apigw.post_to_connection(
                ConnectionId=connection_id,
                Data=json.dumps(data, default=str).encode("utf-8"),
            )
            return True
        except self.apigw.exceptions.GoneException:
            logger.info(f"Connection {connection_id} is gone, removing")
            self.remove_connection(connection_id)
            return False
        except Exception:
            logger.exception(f"Failed to send to connection {connection_id}")
            return False

    def send_chunk(self, connection_id: str, conversation_id: str, text: str) -> bool:
        """Send a streaming text chunk."""
        return self.send_to_connection(connection_id, {
            "type": "chunk",
            "conversationId": conversation_id,
            "data": {"text": text},
        })

    def send_end(
        self,
        connection_id: str,
        conversation_id: str,
        message_id: str,
        sources: list[dict] | None = None,
    ) -> bool:
        """Send end-of-stream signal."""
        return self.send_to_connection(connection_id, {
            "type": "end",
            "conversationId": conversation_id,
            "data": {
                "messageId": message_id,
                "sources": sources or [],
            },
        })

    def send_error(self, connection_id: str, code: str, message: str) -> bool:
        """Send an error message."""
        return self.send_to_connection(connection_id, {
            "type": "error",
            "data": {"code": code, "message": message},
        })

    def send_conversation_created(self, connection_id: str, conversation_id: str) -> bool:
        """Notify client that a new conversation was created."""
        return self.send_to_connection(connection_id, {
            "type": "conversationCreated",
            "conversationId": conversation_id,
        })
