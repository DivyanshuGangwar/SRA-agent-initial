import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    aws_region: str = os.environ.get("AWS_REGION", "us-east-1")

    # DynamoDB tables
    conversations_table: str = os.environ.get("CONVERSATIONS_TABLE", "conversations")
    messages_table: str = os.environ.get("MESSAGES_TABLE", "messages")
    tasks_table: str = os.environ.get("TASKS_TABLE", "tasks")
    connections_table: str = os.environ.get("CONNECTIONS_TABLE", "connections")
    documents_table: str = os.environ.get("DOCUMENTS_TABLE", "documents")

    # S3
    documents_bucket: str = os.environ.get("DOCUMENTS_BUCKET", "")

    # Bedrock
    bedrock_model_id: str = os.environ.get("BEDROCK_MODEL_ID", "us.amazon.nova-micro-v1:0")
    bedrock_rag_model_id: str = os.environ.get(
        "BEDROCK_RAG_MODEL_ID", "us.amazon.nova-lite-v1:0"
    )
    knowledge_base_id: str = os.environ.get("KNOWLEDGE_BASE_ID", "")

    # WebSocket
    websocket_endpoint: str = os.environ.get("WEBSOCKET_ENDPOINT", "")

    # SES
    ses_sender_email: str = os.environ.get("SES_SENDER_EMAIL", "")

    # EventBridge
    task_executor_lambda_arn: str = os.environ.get("TASK_EXECUTOR_LAMBDA_ARN", "")
    scheduler_role_arn: str = os.environ.get("SCHEDULER_ROLE_ARN", "")
    scheduler_group_name: str = os.environ.get("SCHEDULER_GROUP_NAME", "personal-assistant-tasks")

    # Cognito
    cognito_user_pool_id: str = os.environ.get("COGNITO_USER_POOL_ID", "")
    cognito_app_client_id: str = os.environ.get("COGNITO_APP_CLIENT_ID", "")


config = Config()
