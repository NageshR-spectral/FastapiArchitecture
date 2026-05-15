from fastapi import APIRouter, Depends, HTTPException, Query, status
from dependency_injector.wiring import Provide, inject

from src.domain.dto.task_dto import TodoTaskCreateDTO, TodoTaskUpdateDTO, TodoTaskReadDTO
from src.application.tasks.commands.create_task_command import CreateTaskCommand
from src.application.tasks.commands.update_task_command import UpdateTaskCommand
from src.application.tasks.commands.delete_task_command import DeleteTaskCommand
from src.application.tasks.queries.get_task_query import GetTaskQuery
from src.application.tasks.queries.list_tasks_query import ListTasksQuery
from src.infrastructure.container import Container

router = APIRouter(
    prefix="/tasks",
    tags=["TodoTasks"],
)


@router.post("", response_model=TodoTaskReadDTO, status_code=status.HTTP_201_CREATED)
@inject
async def create_task(
    dto:      TodoTaskCreateDTO,
    mediator = Depends(Provide[Container.mediator]),
):
    cmd    = CreateTaskCommand(
        title=dto.title,
        description=dto.description,
        due_date=dto.due_date,
        priority=dto.priority,
    )
    result = await mediator.send(cmd)
    if result.get("status") != "created":
        raise HTTPException(status_code=500, detail="Task creation failed")
    return TodoTaskReadDTO(**result["task"])


@router.get("/{id}", response_model=TodoTaskReadDTO)
@inject
async def get_task(
    id:       str,
    mediator = Depends(Provide[Container.mediator]),
):
    result = await mediator.send(GetTaskQuery(id=id))
    if result.get("status") == "not_found":
        raise HTTPException(status_code=404, detail="Task not found")
    return TodoTaskReadDTO(**result["task"])


@router.get("", response_model=list[TodoTaskReadDTO])
@inject
async def list_tasks(
    limit:    int = Query(default=50, ge=1, le=500, description="Records per page"),
    offset:   int = Query(default=0,  ge=0,         description="Records to skip"),
    mediator = Depends(Provide[Container.mediator]),
):
    """
    Returns tasks in pages. Use `limit` and `offset` for pagination.
    Maximum page size is 500.
    """
    result = await mediator.send(ListTasksQuery(limit=limit, offset=offset))
    return [TodoTaskReadDTO(**task) for task in result.get("tasks", [])]


@router.put("/{id}", response_model=TodoTaskReadDTO)
@inject
async def update_task(
    id:       str,
    dto:      TodoTaskUpdateDTO,
    mediator = Depends(Provide[Container.mediator]),
):
    cmd    = UpdateTaskCommand(
        id=id,
        title=dto.title,
        description=dto.description,
        due_date=dto.due_date,
        priority=dto.priority,
        is_completed=dto.is_completed,
    )
    result = await mediator.send(cmd)
    if result.get("status") != "updated":
        raise HTTPException(status_code=404, detail="Task not found or update failed")
    return TodoTaskReadDTO(**result["task"])


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
@inject
async def delete_task(
    id:       str,
    mediator = Depends(Provide[Container.mediator]),
):
    result = await mediator.send(DeleteTaskCommand(id=id))
    if result.get("status") != "deleted":
        raise HTTPException(status_code=404, detail="Task not found or delete failed")
