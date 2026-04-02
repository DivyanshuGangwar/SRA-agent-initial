import json
import logging
import os
import sys
import traceback


class JSONFormatter(logging.Formatter):
    """Outputs log records as single-line JSON for CloudWatch metric filters.

    CloudWatch metric filter patterns:
        App errors:   { $.level = "ERROR" }
        Warnings:     { $.level = "WARNING" }
    """

    def format(self, record):
        log_entry = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Add function context if available from Lambda
        if hasattr(record, "function_name"):
            log_entry["function_name"] = record.function_name

        # Add extra fields passed via logger.info("msg", extra={...})
        for key in ("request_id", "user_id", "conversation_id", "connection_id",
                     "task_id", "document_id", "action", "duration_ms", "status_code"):
            val = getattr(record, key, None)
            if val is not None:
                log_entry[key] = val

        # Add exception info
        if record.exc_info and record.exc_info[0] is not None:
            log_entry["error_type"] = record.exc_info[0].__name__
            log_entry["error_message"] = str(record.exc_info[1])
            log_entry["traceback"] = traceback.format_exception(*record.exc_info)

        return json.dumps(log_entry, default=str)


def setup_logging(name: str = None) -> logging.Logger:
    """Configure structured JSON logging for Lambda functions.

    Output format:
        {"timestamp":"...","level":"INFO","logger":"...","message":"..."}
    """
    log_level = os.environ.get("LOG_LEVEL", "INFO").upper()
    logger = logging.getLogger(name or "personal_assistant")
    logger.setLevel(log_level)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(log_level)
        handler.setFormatter(JSONFormatter())
        logger.addHandler(handler)

    return logger
