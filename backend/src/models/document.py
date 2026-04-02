from datetime import datetime

from pydantic import BaseModel, Field


class Document(BaseModel):
    user_id: str
    document_id: str
    filename: str
    s3_key: str
    content_type: str = "application/octet-stream"
    size_bytes: int = 0
    status: str = "uploaded"  # "uploaded" | "indexing" | "indexed" | "failed"
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dynamo(self) -> dict:
        return {
            "userId": self.user_id,
            "documentId": self.document_id,
            "filename": self.filename,
            "s3Key": self.s3_key,
            "contentType": self.content_type,
            "sizeBytes": self.size_bytes,
            "status": self.status,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
        }

    @classmethod
    def from_dynamo(cls, item: dict) -> "Document":
        return cls(
            user_id=item["userId"],
            document_id=item["documentId"],
            filename=item["filename"],
            s3_key=item["s3Key"],
            content_type=item.get("contentType", "application/octet-stream"),
            size_bytes=item.get("sizeBytes", 0),
            status=item.get("status", "uploaded"),
            created_at=item["createdAt"],
            updated_at=item.get("updatedAt", item["createdAt"]),
        )

    def to_api(self) -> dict:
        return {
            "documentId": self.document_id,
            "filename": self.filename,
            "contentType": self.content_type,
            "sizeBytes": self.size_bytes,
            "status": self.status,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
            "s3Key": self.s3_key,
        }
