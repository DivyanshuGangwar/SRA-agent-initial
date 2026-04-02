from datetime import datetime

from pydantic import BaseModel, Field


class TaskAction(BaseModel):
    type: str  # "email" | "reminder" | "webhook"
    config: dict = Field(default_factory=dict)  # type-specific config


class Task(BaseModel):
    user_id: str
    task_id: str
    title: str
    description: str = ""
    status: str = "pending"  # "pending" | "in_progress" | "completed" | "failed"
    due_date: str | None = None  # ISO8601
    recurrence: str | None = None  # cron expression
    actions: list[TaskAction] = Field(default_factory=list)
    last_run_at: str | None = None
    last_run_status: str | None = None  # "success" | "failed"
    last_run_message: str | None = None
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dynamo(self) -> dict:
        item = {
            "userId": self.user_id,
            "taskId": self.task_id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "actions": [a.model_dump() for a in self.actions],
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
        }
        if self.due_date:
            item["dueDate"] = self.due_date
        if self.recurrence:
            item["recurrence"] = self.recurrence
        if self.last_run_at:
            item["lastRunAt"] = self.last_run_at
        if self.last_run_status:
            item["lastRunStatus"] = self.last_run_status
        if self.last_run_message:
            item["lastRunMessage"] = self.last_run_message
        return item

    @classmethod
    def from_dynamo(cls, item: dict) -> "Task":
        actions = [TaskAction(**a) for a in item.get("actions", [])]
        return cls(
            user_id=item["userId"],
            task_id=item["taskId"],
            title=item["title"],
            description=item.get("description", ""),
            status=item.get("status", "pending"),
            due_date=item.get("dueDate"),
            recurrence=item.get("recurrence"),
            actions=actions,
            last_run_at=item.get("lastRunAt"),
            last_run_status=item.get("lastRunStatus"),
            last_run_message=item.get("lastRunMessage"),
            created_at=item["createdAt"],
            updated_at=item["updatedAt"],
        )

    def to_api(self) -> dict:
        result = {
            "taskId": self.task_id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "actions": [a.model_dump() for a in self.actions],
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
        }
        if self.due_date:
            result["dueDate"] = self.due_date
        if self.recurrence:
            result["recurrence"] = self.recurrence
        if self.last_run_at:
            result["lastRunAt"] = self.last_run_at
        if self.last_run_status:
            result["lastRunStatus"] = self.last_run_status
        if self.last_run_message:
            result["lastRunMessage"] = self.last_run_message
        return result
