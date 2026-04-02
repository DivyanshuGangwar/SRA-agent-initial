from typing import Generator

import boto3

from common.config import config
from common.exceptions import BedrockError
from common.logging_config import setup_logging

logger = setup_logging(__name__)

SYSTEM_PROMPT = """You are a helpful personal assistant. You help users with tasks, answer questions, \
and provide useful information. Be concise, accurate, and friendly. If you don't know something, say so honestly."""


class BedrockService:
    NOVA_MICRO = "us.amazon.nova-micro-v1:0"
    NOVA_LITE = "us.amazon.nova-lite-v1:0"

    def __init__(self, model_id: str | None = None):
        self.client = boto3.client("bedrock-runtime", region_name=config.aws_region)
        self.model_id = model_id or config.bedrock_model_id

    def converse(
        self,
        messages: list[dict],
        system_prompt: str = SYSTEM_PROMPT,
        max_tokens: int = 1024,
        temperature: float = 0.7,
    ) -> str:
        """Non-streaming invocation for simple tasks."""
        try:
            response = self.client.converse(
                modelId=self.model_id,
                messages=messages,
                system=[{"text": system_prompt}],
                inferenceConfig={
                    "maxTokens": max_tokens,
                    "temperature": temperature,
                    "topP": 0.9,
                },
            )
            return response["output"]["message"]["content"][0]["text"]
        except Exception as e:
            logger.exception("Bedrock converse failed")
            raise BedrockError(str(e)) from e

    def converse_stream(
        self,
        messages: list[dict],
        system_prompt: str = SYSTEM_PROMPT,
        max_tokens: int = 2048,
        temperature: float = 0.7,
    ) -> Generator[str, None, None]:
        """Streaming invocation for chat. Yields text chunks."""
        try:
            response = self.client.converse_stream(
                modelId=self.model_id,
                messages=messages,
                system=[{"text": system_prompt}],
                inferenceConfig={
                    "maxTokens": max_tokens,
                    "temperature": temperature,
                    "topP": 0.9,
                },
            )
            for event in response["stream"]:
                if "contentBlockDelta" in event:
                    delta = event["contentBlockDelta"]["delta"]
                    if "text" in delta:
                        yield delta["text"]
        except Exception as e:
            logger.exception("Bedrock converse_stream failed")
            raise BedrockError(str(e)) from e


class KnowledgeService:
    """Bedrock Knowledge Bases integration for RAG."""

    def __init__(self, knowledge_base_id: str | None = None):
        self.client = boto3.client("bedrock-agent-runtime", region_name=config.aws_region)
        self.kb_id = knowledge_base_id or config.knowledge_base_id

    def retrieve_context(self, query: str, num_results: int = 5) -> list[dict]:
        """Retrieve relevant chunks from Knowledge Base for use with streaming."""
        if not self.kb_id:
            logger.warning("No knowledge base configured, skipping retrieval")
            return []

        try:
            response = self.client.retrieve(
                knowledgeBaseId=self.kb_id,
                retrievalQuery={"text": query},
                retrievalConfiguration={
                    "vectorSearchConfiguration": {"numberOfResults": num_results}
                },
            )
            results = []
            for result in response.get("retrievalResults", []):
                chunk = {
                    "text": result["content"]["text"],
                    "score": result.get("score", 0.0),
                }
                location = result.get("location", {})
                if "s3Location" in location:
                    chunk["source"] = location["s3Location"].get("uri", "")
                results.append(chunk)
            return results
        except Exception as e:
            logger.exception("Knowledge base retrieval failed")
            return []

    def build_rag_context(self, chunks: list[dict]) -> str:
        """Format retrieved chunks into context for the system prompt."""
        if not chunks:
            return ""
        context_parts = []
        for i, chunk in enumerate(chunks, 1):
            source = chunk.get("source", "unknown")
            context_parts.append(f"[Source {i}: {source}]\n{chunk['text']}")
        return "\n\n---\n\n".join(context_parts)
