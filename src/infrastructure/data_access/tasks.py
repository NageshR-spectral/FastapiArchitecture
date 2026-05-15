import logging
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from src.application.common.interfaces.ITasks import ITaskRepository
from src.domain.entities.task import TodoTask

logger = logging.getLogger(__name__)


class TaskRepository(ITaskRepository):
    """Implements the ITaskRepository interface for managing tasks."""

    def __init__(self, executor) -> None:
        self.executor = executor

    # -------------------------------------------------------------------------
    async def add(self, task: TodoTask) -> TodoTask:
        """Persist a new task."""
        if task.created_at.tzinfo is None:
            task.created_at = task.created_at.replace(tzinfo=timezone.utc)
        if task.updated_at.tzinfo is None:
            task.updated_at = task.updated_at.replace(tzinfo=timezone.utc)

        params = {
            "id":           task.id,
            "title":        task.title,
            "description":  task.description,
            "due_date":     task.due_date,
            "priority":     task.priority,
            "is_completed": task.is_completed,
            "created_at":   task.created_at,
            "updated_at":   task.updated_at,
        }
        logger.debug("Saving task %s", task.id)
        await self.executor.execute_write("SaveTask", params)
        return task

    # -------------------------------------------------------------------------
    async def get_by_id(self, id: str) -> Optional[TodoTask]:
        """Retrieve a single task by its UUID."""
        result = await self.executor.execute_read("GetTaskById", {"id": id})
        return TodoTask(**result) if result else None

    # -------------------------------------------------------------------------
    async def list_all(self, limit: int = 50, offset: int = 0) -> List[TodoTask]:
        """
        Return a paginated list of tasks ordered by created_at DESC.

        Always pass explicit limit/offset — never do a full table scan.
        """
        result = await self.executor.execute_read_many(
            "GetAllTasksPaginated",
            {"limit": limit, "offset": offset},
        )
        return [TodoTask(**item) for item in result]

    # -------------------------------------------------------------------------
    async def update(self, task: TodoTask) -> TodoTask:
        """Update an existing task. Raises ValueError if not found."""
        existing = await self.executor.execute_read("GetTaskById", {"id": task.id})
        if existing is None:
            raise ValueError(f"Task with id {task.id} not found")

        task.updated_at = datetime.now(timezone.utc)
        await self.executor.execute_write("UpdateTask", {
            "id":           task.id,
            "title":        task.title,
            "description":  task.description,
            "due_date":     task.due_date,
            "priority":     task.priority,
            "is_completed": task.is_completed,
            "updated_at":   task.updated_at,
        })
        return task

    # -------------------------------------------------------------------------
    async def delete(self, id: str) -> None:
        """Delete a task by ID. Raises ValueError if not found."""
        result = await self.executor.execute_read("GetTaskById", {"id": id})
        if result is None:
            raise ValueError(f"Task with id {id} not found")
        await self.executor.execute_write("DeleteTask", {"id": id})
