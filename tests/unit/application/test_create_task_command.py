"""
Unit test for CreateTaskCommandHandler (WS-6).

Verifies:
  - The handler returns a dict shaped `{"status": "created", "task": {...}}`.
  - The handler calls the repository's `add(...)` exactly once.
  - The object passed to `add(...)` is a `TodoTask` domain entity populated
    from the incoming command's fields.
  - The handler respects `ITaskRepository` as a *port*: we use an in-memory
    fake, not a real DB — this is the point of the dependency inversion.

No DB. No FastAPI. No container. Pure application-layer wiring.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from src.application.common.interfaces.ITasks import ITaskRepository
from src.application.tasks.commands.create_task_command import (
    CreateTaskCommand,
    CreateTaskCommandHandler,
)
from src.domain.entities.task import TodoTask


# ---------------------------------------------------------------------------
# In-memory fake — satisfies ITaskRepository, records calls for assertions.
# ---------------------------------------------------------------------------
class FakeTaskRepository(ITaskRepository):
    def __init__(self) -> None:
        self.added: list[TodoTask] = []

    async def add(self, task: TodoTask) -> TodoTask:
        self.added.append(task)
        return task

    async def get_by_id(self, id: str) -> TodoTask | None:  # pragma: no cover
        return next((t for t in self.added if t.id == id), None)

    async def list_all(self) -> list[TodoTask]:  # pragma: no cover
        return list(self.added)

    async def update(self, task: TodoTask) -> TodoTask:  # pragma: no cover
        return task

    async def delete(self, id: str) -> None:  # pragma: no cover
        self.added = [t for t in self.added if t.id != id]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_handler_returns_status_created_envelope() -> None:
    repo = FakeTaskRepository()
    handler = CreateTaskCommandHandler(task_repository=repo)

    result = await handler.handle(CreateTaskCommand(title="ship it"))

    assert isinstance(result, dict)
    assert result["status"] == "created"
    assert "task" in result and isinstance(result["task"], dict)


@pytest.mark.asyncio
async def test_handler_populates_task_payload_from_command() -> None:
    repo = FakeTaskRepository()
    handler = CreateTaskCommandHandler(task_repository=repo)

    due = datetime(2030, 6, 1, 12, 0, tzinfo=timezone.utc)
    command = CreateTaskCommand(
        title="write runbook",
        description="cover the on-call rotation",
        due_date=due,
        priority=2,
    )

    result = await handler.handle(command)

    task_out = result["task"]
    assert task_out["title"] == "write runbook"
    assert task_out["description"] == "cover the on-call rotation"
    assert task_out["due_date"] == due
    assert task_out["priority"] == 2
    assert task_out["is_completed"] is False
    assert "id" in task_out and isinstance(task_out["id"], str)
    assert "created_at" in task_out and "updated_at" in task_out


@pytest.mark.asyncio
async def test_handler_calls_repository_add_exactly_once_with_domain_entity() -> None:
    repo = FakeTaskRepository()
    handler = CreateTaskCommandHandler(task_repository=repo)

    await handler.handle(CreateTaskCommand(title="call repo"))

    assert len(repo.added) == 1, "repository.add must be invoked exactly once"
    stored = repo.added[0]
    assert isinstance(stored, TodoTask), "handler must pass a domain entity, not a dict or DTO"
    assert stored.title == "call repo"


@pytest.mark.asyncio
async def test_handler_does_not_mark_task_completed_on_create() -> None:
    repo = FakeTaskRepository()
    handler = CreateTaskCommandHandler(task_repository=repo)

    await handler.handle(CreateTaskCommand(title="new task"))

    assert repo.added[0].is_completed is False
