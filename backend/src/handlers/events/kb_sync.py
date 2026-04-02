import json

import boto3

from common.config import config
from common.logging_config import setup_logging
from services.document_service import DocumentService

logger = setup_logging(__name__)
document_service = DocumentService()


def handler(event, context):
    """Trigger Bedrock Knowledge Base ingestion when documents are uploaded to S3.

    Triggered by SQS queue that receives S3 event notifications.
    """
    if not config.knowledge_base_id:
        logger.warning("Knowledge base ID not configured, skipping sync")
        return {"statusCode": 200}

    bedrock_agent = boto3.client("bedrock-agent", region_name=config.aws_region)

    # Get the data source ID (first data source of the KB)
    try:
        ds_response = bedrock_agent.list_data_sources(
            knowledgeBaseId=config.knowledge_base_id,
            maxResults=1,
        )
        data_sources = ds_response.get("dataSourceSummaries", [])
        if not data_sources:
            logger.error("No data sources found for knowledge base")
            return {"statusCode": 500}

        data_source_id = data_sources[0]["dataSourceId"]
    except Exception:
        logger.exception("Failed to list data sources")
        return {"statusCode": 500}

    # Process SQS messages (each contains an S3 event)
    affected_docs: list[tuple[str, str]] = []
    for record in event.get("Records", []):
        try:
            body = json.loads(record.get("body", "{}"))
            s3_records = body.get("Records", [])
            for s3_record in s3_records:
                s3_key = s3_record.get("s3", {}).get("object", {}).get("key", "")
                logger.info(f"Document uploaded: {s3_key}, triggering KB sync")
                user_id = document_service.parse_user_id(s3_key)
                document_id = document_service.parse_document_id(s3_key)
                if user_id and document_id:
                    document_service.update_status(user_id, document_id, "indexing")
                    affected_docs.append((user_id, document_id))
        except Exception:
            logger.exception("Failed to parse SQS record")

    # Start ingestion job
    try:
        response = bedrock_agent.start_ingestion_job(
            knowledgeBaseId=config.knowledge_base_id,
            dataSourceId=data_source_id,
        )
        job_id = response["ingestionJob"]["ingestionJobId"]
        logger.info(f"Started KB ingestion job: {job_id}")
        return {"statusCode": 200, "ingestionJobId": job_id}
    except Exception:
        logger.exception("Failed to start ingestion job")
        for user_id, document_id in affected_docs:
            document_service.update_status(user_id, document_id, "failed")
        return {"statusCode": 500}
