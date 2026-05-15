from dataclasses import dataclass, field
from typing import List
from diator.requests import RequestHandler
from src.application.common.interfaces.ITasks import ITaskRepository
from src.domain.entities.task import TodoTask


@dataclass(frozen=True)
class ListTasksQuery:
    """
    Query to retrieve a paginated list of tasks.

    limit  — maximum records to return per page  (default 50, max 500)
    offset — number of records to skip (cursor-style pagination)
    """
    limit:  int = 50
    offset: int = 0


class ListTasksQueryHandler(RequestHandler[ListTasksQuery, dict]):
    def __init__(self, task_repository: ITaskRepository) -> None:
        self._repository = task_repository

    async def handle(self, request: ListTasksQuery) -> dict:
        tasks = await self._repository.list_all(
            limit=request.limit,
            offset=request.offset,
        )
        result_tasks = [
            {
                "id":           t.id,
                "title":        t.title,
                "description":  t.description,
                "due_date":     t.due_date,
                "priority":     t.priority,
                "is_completed": t.is_completed,
                "created_at":   t.created_at,
                "updated_at":   t.updated_at,
            }
            for t in tasks
        ]
        return {
            "status": "ok",
            "tasks":  result_tasks,
            "limit":  request.limit,
            "offset": request.offset,
        }
