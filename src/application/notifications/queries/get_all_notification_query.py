from dataclasses import dataclass
from diator.requests import RequestHandler
from src.application.common.interfaces.INotifications import INotificationRepository


@dataclass(frozen=True)
class GetAllNotificationQuery:
    """
    Query to retrieve a paginated list of notifications.

    limit  — maximum records to return per page  (default 50, max 500)
    offset — number of records to skip (cursor-style pagination)
    """
    limit:  int = 50
    offset: int = 0


class GetAllNotificationQueryHandler(RequestHandler[GetAllNotificationQuery, dict]):
    def __init__(self, notification_repository: INotificationRepository) -> None:
        self.repository = notification_repository

    async def handle(self, request: GetAllNotificationQuery) -> dict:
        notifications = await self.repository.get_all_notifications(
            limit=request.limit,
            offset=request.offset,
        )
        return {
            "status":        "ok",
            "notifications": notifications,
            "limit":         request.limit,
            "offset":        request.offset,
        }
