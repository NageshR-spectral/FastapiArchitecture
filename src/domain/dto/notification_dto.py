from pydantic import BaseModel
from typing import Optional

class SendNotificationDTO(BaseModel):
    recipient: str
    message: str
    channel: str
    idempotency_key: str