import json

from common.auth import get_user_id_from_event
from common.exceptions import AppError, ValidationError
from common.logging_config import setup_logging
from common.response import error, no_content, success
from services.document_service import DocumentService

logger = setup_logging(__name__)

document_service = DocumentService()


def handler(event, context):
    """REST API handler for document operations."""
    http_method = event.get("httpMethod", "")
    path = event.get("path", "")

    user_id = get_user_id_from_event(event)
    if not user_id:
        return error("Unauthorized", 401)

    try:
        if http_method == "POST" and "presigned-url" in path:
            return _get_upload_url(user_id, event)
        elif http_method == "GET":
            return _list_documents(user_id)
        elif http_method == "DELETE":
            return _delete_document(user_id, event)
        else:
            return error("Method not allowed", 405)
    except AppError as e:
        return error(e.message, e.status_code)
    except Exception:
        logger.exception("Error in documents handler")
        return error("Internal server error", 500)


def _get_upload_url(user_id: str, event: dict):
    body = json.loads(event.get("body", "{}"))
    filename = body.get("filename")
    content_type = body.get("contentType", "application/octet-stream")

    if not filename:
        raise ValidationError("Filename is required")
    if content_type not in document_service.ALLOWED_TYPES:
        raise ValidationError("Unsupported content type")

    result = document_service.generate_upload_url(user_id, filename, content_type)
    return success(result)


def _list_documents(user_id: str):
    documents = document_service.list_documents(user_id)
    return success(documents)


def _delete_document(user_id: str, event: dict):
    body = json.loads(event.get("body", "{}"))
    s3_key = body.get("s3Key", "")
    document_id = body.get("documentId")

    if not document_id:
        if not s3_key:
            raise ValidationError("documentId or s3Key is required")
        document_id = document_service.parse_document_id(s3_key)
        if not document_id:
            raise ValidationError("Invalid s3Key format")

    if not s3_key:
        doc = document_service.get_document(user_id, document_id)
        if doc:
            s3_key = doc.s3_key

    if not s3_key:
        raise ValidationError("s3Key not found for document")

    document_service.delete_document(user_id, document_id, s3_key)
    return no_content()
