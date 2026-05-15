from dataclasses import dataclass
from typing import Optional
from datetime import datetime
from diator.requests import RequestHandler
from src.application.common.interfaces.ITasks import ITaskRepository
from src.domain.entities.task import TodoTask

@dataclass(frozen=True)
class CreateTaskCommand:
    title: str
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    priority: Optional[int] = None

class CreateTaskCommandHandler(RequestHandler[CreateTaskCommand, dict]):
    def __init__(self, task_repository: ITaskRepository):
        self._repository = task_repository

    async def handle(self, request: CreateTaskCommand) -> dict:
        # map command to domain model
        task = TodoTask(
            title=request.title,
            description=request.description,
            due_date=request.due_date,
            priority=request.priority
        )
        saved = await self._repository.add(task)
        return {
            "status": "created",
            "task": {
                "id": saved.id,
                "title": saved.title,
                "description": saved.description,
                "due_date": saved.due_date,
                "priority": saved.priority,
                "is_completed": saved.is_completed,
                "created_at": saved.created_at,
                "updated_at": saved.updated_at
            }
        }
