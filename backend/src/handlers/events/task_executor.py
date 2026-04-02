from datetime import datetime

from common.logging_config import setup_logging
from services.bedrock_service import BedrockService
from services.email_service import EmailService
from services.task_service import TaskService

logger = setup_logging(__name__)

task_service = TaskService()
email_service = EmailService()
bedrock_service = BedrockService()


def handler(event, context):
    """Execute a scheduled task triggered by EventBridge Scheduler."""
    task_id = event.get("taskId")
    user_id = event.get("userId")

    if not task_id or not user_id:
        logger.error("Missing taskId or userId in event")
        return {"statusCode": 400}

    try:
        task = task_service.get_task(user_id, task_id)
        logger.info(f"Executing task {task_id}: {task.title}")

        for action in task.actions:
            _execute_action(action.type, action.config)

        # Update task status
        update_data = {"status": "completed"}
        if task.recurrence:
            update_data["status"] = "pending"  # Keep pending for recurring tasks
        update_data["last_run_at"] = datetime.utcnow().isoformat()
        update_data["last_run_status"] = "success"
        update_data["last_run_message"] = f"Executed {len(task.actions)} action(s)"

        task_service.update_task(user_id, task_id, update_data)
        logger.info(f"Task {task_id} executed successfully")
        return {"statusCode": 200}

    except Exception:
        logger.exception(f"Failed to execute task {task_id}")
        try:
            task_service.update_task(
                user_id,
                task_id,
                {
                    "status": "failed",
                    "last_run_at": datetime.utcnow().isoformat(),
                    "last_run_status": "failed",
                    "last_run_message": "Execution failed",
                },
            )
        except Exception:
            pass
        return {"statusCode": 500}


def _execute_action(action_type: str, action_config: dict):
    """Execute a single task action."""
    if action_type == "email":
        to = action_config.get("to", "")
        subject = action_config.get("subject", "")
        body = action_config.get("body", "")

        # If a prompt is provided instead of body, generate content with LLM
        if not body and action_config.get("prompt"):
            body = bedrock_service.converse(
                messages=[{
                    "role": "user",
                    "content": [{"text": action_config["prompt"]}],
                }],
                system_prompt="You are a helpful email drafting assistant. Write clear, professional emails.",
                max_tokens=512,
            )

        if to and subject:
            email_service.send_email(to=to, subject=subject, body=body)
        else:
            logger.warning(f"Email action missing 'to' or 'subject': {action_config}")

    elif action_type == "reminder":
        # Send reminder via email for now
        to = action_config.get("to", "")
        message = action_config.get("message", "Reminder from your Personal Assistant")
        if to:
            email_service.send_email(
                to=to,
                subject="Reminder",
                body=message,
            )

    else:
        logger.warning(f"Unknown action type: {action_type}")
