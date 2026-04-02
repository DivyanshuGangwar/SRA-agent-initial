import json
import re

from common.logging_config import setup_logging
from services.bedrock_service import SYSTEM_PROMPT, BedrockService, KnowledgeService
from services.conversation_service import ConversationService
from services.websocket_service import WebSocketService

logger = setup_logging(__name__)

bedrock_service = BedrockService()
knowledge_service = KnowledgeService()
conversation_service = ConversationService()
websocket_service = WebSocketService()


def _strip_source_citations(text: str) -> str:
    """Remove inline source citation patterns from model output."""
    if not text:
        return text
    cleaned = re.sub(r"\s*\(Source:.*?\)\s*", " ", text, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"\s*Source:\s*\[Source\s*\d+\]\([^)]+\)\s*", " ", cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def handler(event, context):
    """Handle WebSocket sendMessage route.

    This is the core orchestrator that ties together:
    1. Conversation memory (DynamoDB)
    2. Optional RAG retrieval (Bedrock Knowledge Bases)
    3. LLM streaming response (Bedrock ConverseStream)
    4. Real-time delivery to client (WebSocket)
    """
    connection_id = event["requestContext"]["connectionId"]

    try:
        body = json.loads(event.get("body", "{}"))
        data = body.get("data", {})
        message_text = data.get("message", "").strip()
        conversation_id = data.get("conversationId")
        use_kb = data.get("useKnowledgeBase", False)

        if not message_text:
            websocket_service.send_error(
                connection_id, "INVALID_INPUT", "Message cannot be empty"
            )
            return {"statusCode": 400}

        # Look up user from connection
        user_id = websocket_service.get_user_for_connection(connection_id)
        if not user_id:
            websocket_service.send_error(
                connection_id, "AUTH_ERROR", "Connection not authenticated"
            )
            return {"statusCode": 401}

        # Create or validate conversation
        if not conversation_id:
            conversation = conversation_service.create_conversation(user_id, message_text)
            conversation_id = conversation.conversation_id
            websocket_service.send_conversation_created(connection_id, conversation_id)
        else:
            # Verify the conversation belongs to this user
            try:
                conversation_service.get_conversation(user_id, conversation_id)
            except Exception:
                websocket_service.send_error(
                    connection_id, "NOT_FOUND", "Conversation not found"
                )
                return {"statusCode": 404}

        # Save user message
        conversation_service.save_message(conversation_id, user_id, "user", message_text)

        # Load conversation history
        messages = conversation_service.get_conversation_context(conversation_id)

        # Optional RAG retrieval
        system_prompt = SYSTEM_PROMPT
        sources = []
        if use_kb:
            chunks = knowledge_service.retrieve_context(message_text, num_results=5)
            if chunks:
                rag_context = knowledge_service.build_rag_context(chunks)
                system_prompt += (
                    "\n\nUse the following knowledge context to answer the user's question. "
                    "Do not include source citations in your response.\n\n"
                    f"{rag_context}"
                )
                sources = [
                    {"source": c.get("source", ""), "score": c.get("score", 0)}
                    for c in chunks
                ]

        # Stream response from Bedrock
        full_response = ""
        for chunk in bedrock_service.converse_stream(messages, system_prompt):
            full_response += chunk
            websocket_service.send_chunk(connection_id, conversation_id, chunk)

        full_response = _strip_source_citations(full_response)

        # Save assistant message
        message = conversation_service.save_message(
            conversation_id, user_id, "assistant", full_response, sources=sources or None
        )

        # Send end signal
        websocket_service.send_end(
            connection_id, conversation_id, message.message_id, sources=sources or None
        )

        return {"statusCode": 200}

    except Exception:
        logger.exception("Error processing chat message")
        websocket_service.send_error(
            connection_id, "INTERNAL_ERROR", "An error occurred processing your message"
        )
        return {"statusCode": 500}
