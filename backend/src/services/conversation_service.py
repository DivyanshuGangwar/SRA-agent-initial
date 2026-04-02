from datetime import datetime

import boto3
import ulid

from common.config import config
from common.exceptions import NotFoundError
from common.logging_config import setup_logging
from models.conversation import Conversation, Message

logger = setup_logging(__name__)


class ConversationService:
    MAX_HISTORY_MESSAGES = 20

    def __init__(self):
        dynamodb = boto3.resource("dynamodb", region_name=config.aws_region)
        self.conversations_table = dynamodb.Table(config.conversations_table)
        self.messages_table = dynamodb.Table(config.messages_table)

    def create_conversation(self, user_id: str, first_message: str) -> Conversation:
        """Create a new conversation with auto-generated title."""
        conversation_id = str(ulid.new())
        title = first_message[:50] + ("..." if len(first_message) > 50 else "")
        now = datetime.utcnow().isoformat()

        conversation = Conversation(
            user_id=user_id,
            conversation_id=conversation_id,
            title=title,
            created_at=now,
            updated_at=now,
        )
        self.conversations_table.put_item(Item=conversation.to_dynamo())
        logger.info(f"Created conversation {conversation_id} for user {user_id}")
        return conversation

    def get_conversation(self, user_id: str, conversation_id: str) -> Conversation:
        """Get a conversation by ID."""
        response = self.conversations_table.get_item(
            Key={"userId": user_id, "conversationId": conversation_id}
        )
        item = response.get("Item")
        if not item:
            raise NotFoundError("Conversation", conversation_id)
        return Conversation.from_dynamo(item)

    def list_conversations(
        self,
        user_id: str,
        limit: int = 50,
        start_key: dict | None = None,
    ) -> tuple[list[Conversation], dict | None]:
        """List conversations for a user, ordered by most recent."""
        query_params: dict = {
            "KeyConditionExpression": boto3.dynamodb.conditions.Key("userId").eq(user_id),
            "ScanIndexForward": False,
            "Limit": limit,
        }
        if start_key:
            query_params["ExclusiveStartKey"] = start_key

        response = self.conversations_table.query(**query_params)
        conversations = [Conversation.from_dynamo(item) for item in response.get("Items", [])]
        return conversations, response.get("LastEvaluatedKey")

    def delete_conversation(self, user_id: str, conversation_id: str) -> None:
        """Delete a conversation and all its messages."""
        # Delete messages first
        messages_response = self.messages_table.query(
            KeyConditionExpression=boto3.dynamodb.conditions.Key("conversationId").eq(
                conversation_id
            ),
        )
        with self.messages_table.batch_writer() as batch:
            for item in messages_response.get("Items", []):
                batch.delete_item(Key={"conversationId": item["conversationId"], "sk": item["sk"]})

        # Delete conversation
        self.conversations_table.delete_item(
            Key={"userId": user_id, "conversationId": conversation_id}
        )
        logger.info(f"Deleted conversation {conversation_id}")

    def save_message(
        self,
        conversation_id: str,
        user_id: str,
        role: str,
        content: str,
        sources: list[dict] | None = None,
    ) -> Message:
        """Save a message and update the conversation metadata."""
        message_id = str(ulid.new())
        now = datetime.utcnow().isoformat()

        message = Message(
            conversation_id=conversation_id,
            message_id=message_id,
            role=role,
            content=content,
            sources=sources,
            created_at=now,
        )
        self.messages_table.put_item(Item=message.to_dynamo())

        # Update conversation metadata
        preview = content[:100] + ("..." if len(content) > 100 else "")
        self.conversations_table.update_item(
            Key={"userId": user_id, "conversationId": conversation_id},
            UpdateExpression=(
                "SET updatedAt = :now, lastMessage = :preview, "
                "messageCount = if_not_exists(messageCount, :zero) + :one"
            ),
            ExpressionAttributeValues={
                ":now": now,
                ":preview": preview,
                ":zero": 0,
                ":one": 1,
            },
        )
        return message

    def get_messages(
        self,
        conversation_id: str,
        limit: int | None = None,
        start_key: dict | None = None,
    ) -> tuple[list[Message], dict | None]:
        """Get messages for a conversation, ordered chronologically."""
        query_params = {
            "KeyConditionExpression": boto3.dynamodb.conditions.Key("conversationId").eq(
                conversation_id
            ),
            "ScanIndexForward": True,
        }
        if limit:
            # Get latest N messages by querying in reverse then re-reversing
            query_params["ScanIndexForward"] = False
            query_params["Limit"] = limit
        if start_key:
            query_params["ExclusiveStartKey"] = start_key

        response = self.messages_table.query(**query_params)
        messages = [Message.from_dynamo(item) for item in response.get("Items", [])]

        if limit:
            messages.reverse()
        return messages, response.get("LastEvaluatedKey")

    def get_conversation_context(
        self, conversation_id: str, max_messages: int | None = None
    ) -> list[dict]:
        """Load recent messages formatted for Bedrock Converse API."""
        limit = max_messages or self.MAX_HISTORY_MESSAGES
        messages, _ = self.get_messages(conversation_id, limit=limit)
        return [msg.to_bedrock_message() for msg in messages]
