from dataclasses import dataclass
from typing import Optional
from diator.requests import RequestHandler
from src.application.common.interfaces.ITasks import ITaskRepository
from src.domain.entities.task import TodoTask

@dataclass(frozen=True)
class GetTaskQuery:
    id: str

class GetTaskQueryHandler(RequestHandler[GetTaskQuery, dict]):
    def __init__(self, task_repository: ITaskRepository):
        self._repository = task_repository

    async def handle(self, request: GetTaskQuery) -> dict:
        found = await self._repository.get_by_id(request.id)
        if found is None:
            return {"status": "not_found"}
        return {
            "status": "ok",
            "task": {
                "id": found.id,
                "title": found.title,
                "description": found.description,
                "due_date": found.due_date,
                "priority": found.priority,
                "is_completed": found.is_completed,
                "created_at": found.created_at,
                "updated_at": found.updated_at
            }
        }
