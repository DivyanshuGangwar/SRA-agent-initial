from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class Message(BaseModel):
    conversation_id: str
    message_id: str
    role: str  # "user" | "assistant"
    content: str
    sources: list[dict] | None = None
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

    @staticmethod
    def _sanitize_sources(sources: list[dict]) -> list[dict]:
        """Convert float values to Decimal for DynamoDB compatibility."""
        sanitized: list[dict] = []
        for source in sources:
            clean = {}
            for key, value in source.items():
                if isinstance(value, float):
                    clean[key] = Decimal(str(value))
                else:
                    clean[key] = value
            sanitized.append(clean)
        return sanitized

    def to_dynamo(self) -> dict:
        item = {
            "conversationId": self.conversation_id,
            "sk": f"{self.created_at}#{self.message_id}",
            "messageId": self.message_id,
            "role": self.role,
            "content": self.content,
            "createdAt": self.created_at,
        }
        if self.sources:
            item["sources"] = self._sanitize_sources(self.sources)
        return item

    def to_bedrock_message(self) -> dict:
        return {
            "role": self.role,
            "content": [{"text": self.content}],
        }

    @classmethod
    def from_dynamo(cls, item: dict) -> "Message":
        return cls(
            conversation_id=item["conversationId"],
            message_id=item["messageId"],
            role=item["role"],
            content=item["content"],
            sources=item.get("sources"),
            created_at=item["createdAt"],
        )


class Conversation(BaseModel):
    user_id: str
    conversation_id: str
    title: str = "New Conversation"
    message_count: int = 0
    last_message: str = ""
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dynamo(self) -> dict:
        return {
            "userId": self.user_id,
            "conversationId": self.conversation_id,
            "title": self.title,
            "messageCount": self.message_count,
            "lastMessage": self.last_message,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
        }

    @classmethod
    def from_dynamo(cls, item: dict) -> "Conversation":
        return cls(
            user_id=item["userId"],
            conversation_id=item["conversationId"],
            title=item.get("title", "New Conversation"),
            message_count=item.get("messageCount", 0),
            last_message=item.get("lastMessage", ""),
            created_at=item["createdAt"],
            updated_at=item["updatedAt"],
        )

    def to_api(self) -> dict:
        return {
            "conversationId": self.conversation_id,
            "title": self.title,
            "messageCount": self.message_count,
            "lastMessage": self.last_message,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
        }
