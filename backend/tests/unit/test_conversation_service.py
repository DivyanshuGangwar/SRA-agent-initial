from services.conversation_service import ConversationService


class TestConversationService:
    def test_create_conversation(self, dynamodb_tables):
        service = ConversationService()
        conversation = service.create_conversation("user-1", "Hello, how are you?")

        assert conversation.user_id == "user-1"
        assert conversation.conversation_id is not None
        assert conversation.title == "Hello, how are you?"
        assert conversation.message_count == 0

    def test_save_and_get_messages(self, dynamodb_tables):
        service = ConversationService()
        conversation = service.create_conversation("user-1", "Test")

        # Save messages
        service.save_message(conversation.conversation_id, "user-1", "user", "Hello")
        service.save_message(
            conversation.conversation_id, "user-1", "assistant", "Hi there!"
        )

        # Get messages
        messages, _ = service.get_messages(conversation.conversation_id)
        assert len(messages) == 2
        assert messages[0].role == "user"
        assert messages[0].content == "Hello"
        assert messages[1].role == "assistant"
        assert messages[1].content == "Hi there!"

    def test_list_conversations(self, dynamodb_tables):
        service = ConversationService()
        service.create_conversation("user-1", "First")
        service.create_conversation("user-1", "Second")

        conversations, _ = service.list_conversations("user-1")
        assert len(conversations) == 2

    def test_delete_conversation(self, dynamodb_tables):
        service = ConversationService()
        conversation = service.create_conversation("user-1", "To delete")
        service.save_message(conversation.conversation_id, "user-1", "user", "msg")

        service.delete_conversation("user-1", conversation.conversation_id)

        conversations, _ = service.list_conversations("user-1")
        assert len(conversations) == 0

    def test_get_conversation_context(self, dynamodb_tables):
        service = ConversationService()
        conversation = service.create_conversation("user-1", "Context test")
        service.save_message(conversation.conversation_id, "user-1", "user", "Q1")
        service.save_message(conversation.conversation_id, "user-1", "assistant", "A1")

        context = service.get_conversation_context(conversation.conversation_id)
        assert len(context) == 2
        assert context[0] == {"role": "user", "content": [{"text": "Q1"}]}
        assert context[1] == {"role": "assistant", "content": [{"text": "A1"}]}
