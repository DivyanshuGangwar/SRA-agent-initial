from datetime import datetime

import boto3
import ulid

from common.config import config
from common.logging_config import setup_logging
from models.document import Document

logger = setup_logging(__name__)


class DocumentService:
    ALLOWED_TYPES = {
        "application/pdf",
        "text/plain",
        "text/markdown",
        "text/csv",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }

    def __init__(self):
        self.s3 = boto3.client("s3", region_name=config.aws_region)
        dynamodb = boto3.resource("dynamodb", region_name=config.aws_region)
        self.documents_table = dynamodb.Table(config.documents_table)
        self.bucket = config.documents_bucket

    def generate_upload_url(
        self, user_id: str, filename: str, content_type: str
    ) -> dict:
        """Generate a presigned URL for direct upload to S3."""
        document_id = str(ulid.new())
        s3_key = f"documents/{user_id}/{document_id}/{filename}"

        document = Document(
            user_id=user_id,
            document_id=document_id,
            filename=filename,
            s3_key=s3_key,
            content_type=content_type,
            status="uploaded",
        )
        self.documents_table.put_item(Item=document.to_dynamo())

        presigned_url = self.s3.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self.bucket,
                "Key": s3_key,
                "ContentType": content_type,
            },
            ExpiresIn=3600,  # 1 hour
        )

        return {
            "documentId": document_id,
            "uploadUrl": presigned_url,
            "s3Key": s3_key,
        }

    def delete_document(self, user_id: str, document_id: str, s3_key: str) -> None:
        """Delete a document from S3."""
        try:
            self.s3.delete_object(Bucket=self.bucket, Key=s3_key)
            logger.info(f"Deleted document {s3_key}")
        except Exception:
            logger.exception(f"Failed to delete document {s3_key}")
        try:
            self.documents_table.delete_item(
                Key={"userId": user_id, "documentId": document_id}
            )
        except Exception:
            logger.exception(f"Failed to delete document metadata {document_id}")

    def list_documents(self, user_id: str, limit: int = 100) -> list[dict]:
        """List documents for a user from DynamoDB."""
        try:
            response = self.documents_table.query(
                KeyConditionExpression=boto3.dynamodb.conditions.Key("userId").eq(user_id),
                ScanIndexForward=False,
                Limit=limit,
            )
            return [Document.from_dynamo(item).to_api() for item in response.get("Items", [])]
        except Exception:
            logger.exception("Failed to list documents")
            return []

    def get_document(self, user_id: str, document_id: str) -> Document | None:
        try:
            response = self.documents_table.get_item(
                Key={"userId": user_id, "documentId": document_id}
            )
            item = response.get("Item")
            return Document.from_dynamo(item) if item else None
        except Exception:
            logger.exception("Failed to get document")
            return None

    def update_status(self, user_id: str, document_id: str, status: str) -> None:
        try:
            self.documents_table.update_item(
                Key={"userId": user_id, "documentId": document_id},
                UpdateExpression="SET #s = :status, updatedAt = :now",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={
                    ":status": status,
                    ":now": datetime.utcnow().isoformat(),
                },
            )
        except Exception:
            logger.exception(f"Failed to update document status {document_id}")

    @staticmethod
    def parse_document_id(s3_key: str) -> str | None:
        parts = s3_key.split("/")
        if len(parts) >= 3:
            return parts[2]
        return None

    @staticmethod
    def parse_user_id(s3_key: str) -> str | None:
        parts = s3_key.split("/")
        if len(parts) >= 2:
            return parts[1]
        return None
