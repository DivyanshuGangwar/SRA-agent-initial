import json
import os
from datetime import datetime

import boto3
import ulid

from common.config import config
from common.exceptions import NotFoundError
from common.logging_config import setup_logging
from models.task import Task, TaskAction

logger = setup_logging(__name__)


class TaskService:
    def __init__(self):
        dynamodb = boto3.resource("dynamodb", region_name=config.aws_region)
        self.table = dynamodb.Table(config.tasks_table)
        self.scheduler = boto3.client("scheduler", region_name=config.aws_region)

    def create_task(self, user_id: str, task_data: dict) -> Task:
        task_id = str(ulid.new())
        now = datetime.utcnow().isoformat()

        actions = [TaskAction(**a) for a in task_data.get("actions", [])]

        task = Task(
            user_id=user_id,
            task_id=task_id,
            title=task_data["title"],
            description=task_data.get("description", ""),
            status="pending",
            due_date=task_data.get("dueDate"),
            recurrence=task_data.get("recurrence"),
            actions=actions,
            created_at=now,
            updated_at=now,
        )
        self.table.put_item(Item=task.to_dynamo())

        if task.due_date or task.recurrence:
            self._create_schedule(task)

        logger.info(f"Created task {task_id} for user {user_id}")
        return task

    def get_task(self, user_id: str, task_id: str) -> Task:
        response = self.table.get_item(Key={"userId": user_id, "taskId": task_id})
        item = response.get("Item")
        if not item:
            raise NotFoundError("Task", task_id)
        return Task.from_dynamo(item)

    def list_tasks(self, user_id: str, status: str | None = None) -> list[Task]:
        key_condition = boto3.dynamodb.conditions.Key("userId").eq(user_id)
        query_params = {"KeyConditionExpression": key_condition}

        if status:
            query_params["FilterExpression"] = boto3.dynamodb.conditions.Attr("status").eq(
                status
            )

        response = self.table.query(**query_params)
        return [Task.from_dynamo(item) for item in response.get("Items", [])]

    def update_task(self, user_id: str, task_id: str, updates: dict) -> Task:
        task = self.get_task(user_id, task_id)

        normalized_updates = self._normalize_updates(updates)
        for key, value in normalized_updates.items():
            if key == "actions" and isinstance(value, list):
                task.actions = [TaskAction(**a) for a in value]
            elif hasattr(task, key):
                setattr(task, key, value)
        task.updated_at = datetime.utcnow().isoformat()

        self.table.put_item(Item=task.to_dynamo())

        # Update schedule if timing changed
        if "due_date" in normalized_updates or "recurrence" in normalized_updates:
            self._delete_schedule(task_id)
            if task.due_date or task.recurrence:
                self._create_schedule(task)

        return task

    @staticmethod
    def _normalize_updates(updates: dict) -> dict:
        mapping = {
            "dueDate": "due_date",
            "lastRunAt": "last_run_at",
            "lastRunStatus": "last_run_status",
            "lastRunMessage": "last_run_message",
        }
        normalized = {}
        for key, value in updates.items():
            normalized[mapping.get(key, key)] = value
        return normalized

    def delete_task(self, user_id: str, task_id: str) -> None:
        self._delete_schedule(task_id)
        self.table.delete_item(Key={"userId": user_id, "taskId": task_id})
        logger.info(f"Deleted task {task_id}")

    def _create_schedule(self, task: Task) -> None:
        if not config.task_executor_lambda_arn:
            logger.warning("Task executor Lambda ARN not configured, skipping schedule")
            return

        if task.recurrence:
            schedule_expression = f"cron({task.recurrence})"
        elif task.due_date:
            schedule_expression = f"at({task.due_date})"
        else:
            return

        try:
            self.scheduler.create_schedule(
                Name=f"task-{task.task_id}",
                GroupName=config.scheduler_group_name,
                ScheduleExpression=schedule_expression,
                ScheduleExpressionTimezone="UTC",
                FlexibleTimeWindow={"Mode": "OFF"},
                Target={
                    "Arn": config.task_executor_lambda_arn,
                    "RoleArn": config.scheduler_role_arn,
                    "Input": json.dumps({
                        "taskId": task.task_id,
                        "userId": task.user_id,
                    }),
                },
                State="ENABLED",
            )
            logger.info(f"Created schedule for task {task.task_id}")
        except Exception:
            logger.exception(f"Failed to create schedule for task {task.task_id}")

    def _delete_schedule(self, task_id: str) -> None:
        try:
            self.scheduler.delete_schedule(
                Name=f"task-{task_id}",
                GroupName=config.scheduler_group_name,
            )
        except self.scheduler.exceptions.ResourceNotFoundException:
            pass
        except Exception:
            logger.exception(f"Failed to delete schedule for task {task_id}")
