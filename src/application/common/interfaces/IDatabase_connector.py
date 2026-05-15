from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, List

class IGenericExecutor(ABC):
    """
    The interface simply asks: "What query do you want to run?"
    It doesn't care if it's SQL or Mongo underneath.
    """
    @abstractmethod
    async def execute_read(self, query_name: str, params: Dict[str, Any]) -> Optional[Dict]:
        ...

    @abstractmethod
    async def execute_write(self, query_name: str, params: Dict[str, Any]) -> Any:
        ...

    @abstractmethod
    async def execute_read_many(self, query_name: str, params: Dict[str, Any]) -> List[Dict]:
        ...