import base64
import json
from typing import Any


def encode_pagination_token(last_evaluated_key: dict | None) -> str | None:
    if not last_evaluated_key:
        return None
    payload = json.dumps(last_evaluated_key).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("utf-8")


def decode_pagination_token(token: str | None) -> dict | None:
    if not token:
        return None
    try:
        payload = base64.urlsafe_b64decode(token.encode("utf-8"))
        data = json.loads(payload)
        return data if isinstance(data, dict) else None
    except Exception:
        return None
