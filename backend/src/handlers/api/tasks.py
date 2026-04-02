import json

from common.auth import get_user_id_from_event
from common.exceptions import AppError, ValidationError
from common.logging_config import setup_logging
from common.response import created, error, no_content, success
from services.task_service import TaskService

logger = setup_logging(__name__)

task_service = TaskService()


def handler(event, context):
    """REST API handler for task operations."""
    http_method = event.get("httpMethod", "")
    path_params = event.get("pathParameters") or {}
    task_id = path_params.get("id")

    user_id = get_user_id_from_event(event)
    if not user_id:
        return error("Unauthorized", 401)

    try:
        if http_method == "POST" and not task_id:
            return _create_task(user_id, event)
        elif http_method == "GET" and not task_id:
            return _list_tasks(user_id, event)
        elif http_method == "GET" and task_id:
            return _get_task(user_id, task_id)
        elif http_method == "PUT" and task_id:
            return _update_task(user_id, task_id, event)
        elif http_method == "DELETE" and task_id:
            return _delete_task(user_id, task_id)
        else:
            return error("Method not allowed", 405)
    except AppError as e:
        return error(e.message, e.status_code)
    except Exception:
        logger.exception("Error in tasks handler")
        return error("Internal server error", 500)


def _create_task(user_id: str, event: dict):
    body = json.loads(event.get("body", "{}"))
    if not body.get("title"):
        raise ValidationError("Title is required")
    task = task_service.create_task(user_id, body)
    return created(task.to_api())


def _list_tasks(user_id: str, event: dict):
    query_params = event.get("queryStringParameters") or {}
    status_filter = query_params.get("status")
    tasks = task_service.list_tasks(user_id, status=status_filter)
    return success([t.to_api() for t in tasks])


def _get_task(user_id: str, task_id: str):
    task = task_service.get_task(user_id, task_id)
    return success(task.to_api())


def _update_task(user_id: str, task_id: str, event: dict):
    body = json.loads(event.get("body", "{}"))
    task = task_service.update_task(user_id, task_id, body)
    return success(task.to_api())


def _delete_task(user_id: str, task_id: str):
    task_service.delete_task(user_id, task_id)
    return no_content()
