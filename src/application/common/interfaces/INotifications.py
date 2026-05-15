from abc import ABC, abstractmethod
from typing import Optional
from src.domain.entities.notification import Notification

class INotificationRepository(ABC):
    @abstractmethod
    async def get_all_notifications(self) -> Notification | None:
        ...


    @abstractmethod
    async def get_notification(self, id: str) -> Optional[Notification]:
        ...

    @abstractmethod
    async def save_notification(self,
                                recipient: str,
                                message: str,
                                channel: str,
                                idempotency_key: str | None = None) -> Notification:
        ...
