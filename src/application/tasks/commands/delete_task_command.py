from dataclasses import dataclass
from diator.requests import RequestHandler
from src.application.common.interfaces.ITasks import ITaskRepository

@dataclass(frozen=True)
class DeleteTaskCommand:
    id: str

class DeleteTaskCommandHandler(RequestHandler[DeleteTaskCommand, dict]):
    def __init__(self, task_repository: ITaskRepository):
        self._repository = task_repository

    async def handle(self, request: DeleteTaskCommand) -> dict:
        existing = await self._repository.get_by_id(request.id)
        if not existing:
            return {"status": "not_found"}
        await self._repository.delete(request.id)
        return {"status": "deleted"}
