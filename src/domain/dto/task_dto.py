from dataclasses import dataclass
from typing import Optional
from datetime import datetime

@dataclass(frozen=False)
class TodoTaskCreateDTO:
    title: str
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    priority: Optional[int] = None

@dataclass(frozen=False)
class TodoTaskUpdateDTO:
    id: str
    title: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    priority: Optional[int] = None
    is_completed: Optional[bool] = None

@dataclass(frozen=False)
class TodoTaskReadDTO:
    id: str
    title: str
    description: Optional[str]
    due_date: Optional[datetime]
    priority: Optional[int]
    is_completed: bool
    created_at: datetime
    updated_at: datetime
