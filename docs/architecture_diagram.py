"""
Personal Assistant - AWS Serverless Architecture Diagram
"""

from diagrams import Diagram, Cluster, Edge
from diagrams.aws.compute import Lambda
from diagrams.aws.database import DynamodbTable
from diagrams.aws.storage import S3
from diagrams.aws.network import CloudFront, APIGateway
from diagrams.aws.security import Cognito
from diagrams.aws.integration import SQS, Eventbridge
from diagrams.aws.ml import Sagemaker
from diagrams.aws.engagement import SES
from diagrams.aws.management import Cloudwatch
from diagrams.onprem.client import User

graph_attr = {
    "fontsize": "28",
    "fontname": "Helvetica",
    "bgcolor": "white",
    "pad": "0.8",
    "nodesep": "0.8",
    "ranksep": "1.2",
}

node_attr = {
    "fontsize": "11",
    "fontname": "Helvetica",
}

edge_attr = {
    "fontsize": "9",
    "fontname": "Helvetica",
}

with Diagram(
    "Personal Assistant - AWS Serverless Architecture",
    filename="/Users/nivead/learn/aiml/Personal_Assistant/docs/architecture",
    show=False,
    direction="TB",
    graph_attr=graph_attr,
    node_attr=node_attr,
    edge_attr=edge_attr,
    outformat="png",
):
    user = User("User\n(Browser)")

    # --- Frontend Layer ---
    with Cluster("Frontend Delivery"):
        cloudfront = CloudFront("CloudFront\nCDN + SPA Routing")
        frontend_bucket = S3("S3 Frontend\nNext.js Static")

    # --- Auth ---
    cognito = Cognito("Cognito\nUser Pool\n(JWT Auth)")

    # --- API Layer ---
    with Cluster("API Layer"):
        ws_api = APIGateway("WebSocket API\n(Real-time Chat)")
        rest_api = APIGateway("REST API\n(CRUD Operations)")

    # --- Lambda Authorizer ---
    authorizer = Lambda("Authorizer\n(JWT Verify)")

    # --- Chat Lambdas ---
    with Cluster("Chat Lambdas (WebSocket)"):
        chat_connect = Lambda("chat-connect\n(Register)")
        chat_message = Lambda("chat-message\n(Orchestrator)")
        chat_disconnect = Lambda("chat-disconnect\n(Cleanup)")

    # --- API Lambdas ---
    with Cluster("API Lambdas (REST)"):
        api_conversations = Lambda("api-conversations\n(List/Get/Delete)")
        api_tasks = Lambda("api-tasks\n(CRUD + Schedule)")
        api_documents = Lambda("api-documents\n(Presigned URLs)")
        api_users = Lambda("api-users\n(Preferences)")

    # --- Event Lambdas ---
    with Cluster("Event-Driven Lambdas"):
        task_executor = Lambda("task-executor\n(Run Actions)")
        kb_sync = Lambda("kb-sync\n(Ingest Docs)")

    # --- Data Layer ---
    with Cluster("Data Layer (DynamoDB)"):
        conversations_tbl = DynamodbTable("conversations\n(PK:userId)")
        messages_tbl = DynamodbTable("messages\n(PK:convId)")
        tasks_tbl = DynamodbTable("tasks\n(PK:userId)")
        connections_tbl = DynamodbTable("connections\n(PK:connId, TTL)")
        documents_tbl = DynamodbTable("documents\n(PK:userId)")

    # --- Storage ---
    docs_bucket = S3("S3 Documents\n(User Uploads)")

    # --- AI / ML ---
    with Cluster("AWS Bedrock (AI)"):
        bedrock_chat = Sagemaker("Nova Micro\n(Chat LLM)")
        bedrock_rag = Sagemaker("Nova Lite\n(RAG LLM)")
        bedrock_kb = Sagemaker("Knowledge Base\n(Vector Search)")

    # --- Async ---
    sqs = SQS("SQS Queue\n(Doc Processing)")
    sqs_dlq = SQS("Dead Letter\nQueue")
    scheduler = Eventbridge("EventBridge\nScheduler")
    ses = SES("SES\n(Email)")
    logs = Cloudwatch("CloudWatch\nLogs")

    # === CONNECTIONS ===

    # User → Frontend
    user >> Edge(label="HTTPS") >> cloudfront
    cloudfront >> frontend_bucket

    # User → Auth
    user >> Edge(label="Login/Signup", style="dashed") >> cognito

    # User → APIs
    user >> Edge(label="wss://", color="blue") >> ws_api
    user >> Edge(label="HTTPS REST", color="green") >> rest_api

    # Auth flow
    cognito >> Edge(label="JWT Token", style="dashed") >> user
    ws_api >> Edge(label="Validate JWT") >> authorizer

    # WebSocket → Chat Lambdas
    ws_api >> Edge(label="$connect") >> chat_connect
    ws_api >> Edge(label="sendMessage", color="blue") >> chat_message
    ws_api >> Edge(label="$disconnect") >> chat_disconnect

    # REST → API Lambdas
    rest_api >> api_conversations
    rest_api >> api_tasks
    rest_api >> api_documents
    rest_api >> api_users

    # Chat Message → Data + AI (core flow)
    chat_connect >> connections_tbl
    chat_disconnect >> connections_tbl

    chat_message >> Edge(label="Save/Load", color="blue") >> conversations_tbl
    chat_message >> Edge(label="History", color="blue") >> messages_tbl
    chat_message >> Edge(label="Lookup User") >> connections_tbl
    chat_message >> Edge(label="Stream Response", color="orange") >> bedrock_chat
    chat_message >> Edge(label="RAG Retrieve", color="purple", style="dashed") >> bedrock_kb

    # API Lambdas → Data
    api_conversations >> conversations_tbl
    api_conversations >> messages_tbl
    api_tasks >> tasks_tbl
    api_documents >> docs_bucket
    api_documents >> documents_tbl
    api_users >> conversations_tbl

    # Task scheduling
    api_tasks >> Edge(label="Create Schedule") >> scheduler
    scheduler >> Edge(label="Invoke at time") >> task_executor
    task_executor >> tasks_tbl
    task_executor >> Edge(label="Generate email") >> bedrock_chat
    task_executor >> Edge(label="Send") >> ses

    # Document upload → KB sync
    docs_bucket >> Edge(label="S3 Event") >> sqs
    sqs >> Edge(label="Trigger") >> kb_sync
    sqs >> Edge(label="Failed 3x") >> sqs_dlq
    kb_sync >> Edge(label="Start Ingestion") >> bedrock_kb
    kb_sync >> documents_tbl

    # WebSocket push back to user
    chat_message >> Edge(label="Stream chunks\nvia @connections", color="orange", style="bold") >> ws_api

    # Logging
    chat_message >> Edge(style="dotted", color="gray") >> logs
    task_executor >> Edge(style="dotted", color="gray") >> logs
