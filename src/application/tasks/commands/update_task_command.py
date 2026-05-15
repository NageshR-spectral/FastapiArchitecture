from dataclasses import dataclass
from typing import Optional
from datetime import datetime
from diator.requests import RequestHandler
from src.application.common.interfaces.ITasks import ITaskRepository
from src.domain.entities.task import TodoTask

@dataclass(frozen=True)
class UpdateTaskCommand:
    id: str
    title: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    priority: Optional[int] = None
    is_completed: Optional[bool] = None

class UpdateTaskCommandHandler(RequestHandler[UpdateTaskCommand, dict]):
    def __init__(self, task_repository: ITaskRepository):
        self._repository = task_repository

    async def handle(self, request: UpdateTaskCommand) -> dict:
        existing = await self._repository.get_by_id(request.id)
        if not existing:
            return {"status": "not_found"}
        # update domain model
        existing.update(
            title=request.title,
            description=request.description,
            due_date=request.due_date,
            priority=request.priority,
            is_completed=request.is_completed
        )
        updated = await self._repository.update(existing)
        return {
            "status": "updated",
            "task": {
                "id": updated.id,
                "title": updated.title,
                "description": updated.description,
                "due_date": updated.due_date,
                "priority": updated.priority,
                "is_completed": updated.is_completed,
                "created_at": updated.created_at,
                "updated_at": updated.updated_at
            }
        }
