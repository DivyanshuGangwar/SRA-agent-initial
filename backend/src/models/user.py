from pydantic import BaseModel, Field


class UserPreferences(BaseModel):
    user_id: str
    display_name: str = ""
    default_model: str = "us.amazon.nova-micro-v1:0"
    use_knowledge_base: bool = True
    max_history_messages: int = 20
    email_notifications: bool = True

    def to_dynamo(self) -> dict:
        return {
            "userId": self.user_id,
            "sk": "preferences",
            "displayName": self.display_name,
            "defaultModel": self.default_model,
            "useKnowledgeBase": self.use_knowledge_base,
            "maxHistoryMessages": self.max_history_messages,
            "emailNotifications": self.email_notifications,
        }

    @classmethod
    def from_dynamo(cls, item: dict) -> "UserPreferences":
        return cls(
            user_id=item["userId"],
            display_name=item.get("displayName", ""),
            default_model=item.get("defaultModel", "us.amazon.nova-micro-v1:0"),
            use_knowledge_base=item.get("useKnowledgeBase", False),
            max_history_messages=item.get("maxHistoryMessages", 20),
            email_notifications=item.get("emailNotifications", True),
        )

    def to_api(self) -> dict:
        return {
            "displayName": self.display_name,
            "defaultModel": self.default_model,
            "useKnowledgeBase": self.use_knowledge_base,
            "maxHistoryMessages": self.max_history_messages,
            "emailNotifications": self.email_notifications,
        }
