from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
import uuid

@dataclass(frozen=False)
class TodoTask:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    title: str = ""
    description: Optional[str] = None
    due_date: Optional[datetime] | None = None
    priority: Optional[int] = None
    is_completed: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def mark_completed(self):
        self.is_completed = True
        self.updated_at = datetime.now(timezone.utc)

    def update(self,
               title: Optional[str] = None,
               description: Optional[str] = None,
               due_date: Optional[datetime] = None,
               priority: Optional[int] = None,
               is_completed: Optional[bool] = None):
        if title is not None:
            self.title = title
        if description is not None:
            self.description = description
        if due_date is not None:
            self.due_date = due_date
        if priority is not None:
            self.priority = priority
        if is_completed is not None:
            self.is_completed = is_completed
        self.updated_at = datetime.now(timezone.utc)
