from dataclasses import dataclass, field

@dataclass
class Notification:
    id: str
    recipient: str
    message: str
    channel: str
    status: str