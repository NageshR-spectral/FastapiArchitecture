from abc import ABC, abstractmethod
from typing import List, Optional
from src.domain.entities.task import TodoTask

class ITaskRepository(ABC):
    @abstractmethod
    async def add(self, task: TodoTask) -> TodoTask:
        pass

    @abstractmethod
    async def get_by_id(self, id: str) -> Optional[TodoTask]:
        pass

    @abstractmethod
    async def list_all(self) -> List[TodoTask]:
        pass

    @abstractmethod
    async def update(self, task: TodoTask) -> TodoTask:
        pass

    @abstractmethod
    async def delete(self, id: str) -> None:
        pass
