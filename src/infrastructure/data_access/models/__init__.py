"""SQLAlchemy ORM models.

These models mirror the schema managed by the raw-SQL XML queries under
`src/infrastructure/queries/`. They exist so that Alembic can autogenerate
future migrations against the authoritative Python model definitions.

Repositories continue to use the raw-SQL `QueryManager` / `SqlDapperExecutor`
path — ORM models are for schema management only.
"""

from src.infrastructure.data_access.models.base import Base
from src.infrastructure.data_access.models.task import TaskORM
from src.infrastructure.data_access.models.notification import NotificationORM

__all__ = ["Base", "TaskORM", "NotificationORM"]
