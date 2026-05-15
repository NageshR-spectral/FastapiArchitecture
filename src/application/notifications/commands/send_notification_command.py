import asyncio
from dataclasses import dataclass
from diator.requests import RequestHandler
from src.application.common.interfaces.INotifications import INotificationRepository


@dataclass(frozen=True)
class SendNotificationCommand:
    recipient: str
    message: str
    channel: str
    idempotency_key: str | None = None


class SendNotificationCommandHandler(RequestHandler[SendNotificationCommand, dict]):
    def __init__(self,notification_repository: INotificationRepository):
        self.repository = notification_repository

    async def handle(self, request: SendNotificationCommand) -> dict:
        notif = await self.repository.save_notification(
            recipient=request.recipient,
            message=request.message,
            channel=request.channel,
            idempotency_key=request.idempotency_key
        )
        await asyncio.sleep(0)  # simulate sending notification
        return {"status": "sent", "id": notif.id}