from dataclasses import dataclass
from diator.requests import RequestHandler
from src.application.common.interfaces.INotifications import INotificationRepository

@dataclass(frozen=True)
class GetNotificationQuery:
    id: str


class GetNotificationQueryHandler(RequestHandler[GetNotificationQuery, dict]):
    def __init__(self, notification_repository: INotificationRepository):
        self.repository = notification_repository

    async def handle(self, request: GetNotificationQuery) -> dict:
        notif = await self.repository.get_notification(request.id)
        if notif is None:
            return {"status": "not_found"}
        return {
            "status": "ok",
            "notification": {
                "id": notif.id,
                "recipient": notif.recipient,
                "message": notif.message,
                "channel": notif.channel,
                "status": notif.status
            }
        }
