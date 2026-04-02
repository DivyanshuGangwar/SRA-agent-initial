import json
from typing import Any


def api_response(status_code: int, body: Any = None, headers: dict | None = None) -> dict:
    """Build a standardized API Gateway response."""
    response = {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,OPTIONS",
            **(headers or {}),
        },
    }
    if body is not None:
        response["body"] = json.dumps(body, default=str)
    return response


def success(body: Any = None, status_code: int = 200) -> dict:
    return api_response(status_code, body)


def created(body: Any = None) -> dict:
    return api_response(201, body)


def no_content() -> dict:
    return api_response(204)


def error(message: str, status_code: int = 500) -> dict:
    return api_response(status_code, {"error": message})
