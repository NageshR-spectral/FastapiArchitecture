from pathlib import Path

from dependency_injector import containers, providers
from diator.mediator import Mediator
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import sessionmaker

from src.config import get_settings
from src.infrastructure.data_access.common.database_connector import QueryManager
from src.infrastructure.di.di import build_request_map
from src.application.di_container import SimpleContainer
from src.infrastructure.di.factories import SqlDapperExecutor, create_async_engine
from src.infrastructure.data_access.notifications import NotificationRepository
from src.infrastructure.data_access.tasks import TaskRepository


class Container(containers.DeclarativeContainer):

    wiring_config = containers.WiringConfiguration(
        packages=["src.api.controllers"]
    )

    # -------------------------------------------------------------------------
    # 0. Settings (Singleton — single source of truth for configuration)
    # -------------------------------------------------------------------------
    settings = providers.Singleton(get_settings)

    _settings = get_settings()

    # -------------------------------------------------------------------------
    # 1. Query Manager (Singleton)
    # -------------------------------------------------------------------------
    BASE_DIR     = Path(__file__).resolve().parent
    QUERIES_PATH = BASE_DIR / _settings.query_manager_path

    query_manager = providers.Singleton(
        QueryManager,
        path=str(QUERIES_PATH),
    )

    # -------------------------------------------------------------------------
    # 2. SQLAlchemy Async Engine (Singleton)
    #
    # Pool tuning rationale:
    #   pool_size=20      Base connections held open permanently.
    #                     Rule of thumb: ~(vCPU × 5) for async IO-bound services.
    #   max_overflow=10   Burst capacity.  Total max = pool_size + max_overflow.
    #   pool_timeout=30   Raise TimeoutError after 30 s waiting for a slot —
    #                     never hang a worker indefinitely on a DB slow-down.
    #   pool_recycle=1800 Discard idle connections after 30 min to avoid hitting
    #                     server-side idle timeouts (Azure / RDS managed services
    #                     default to 10–30 min in many configurations).
    #   pool_pre_ping     Validates the connection with SELECT 1 before use;
    #                     catches stale connections after a network event.
    #   connect_args:
    #     command_timeout  asyncpg: abort any query running > 10 s.
    #                      Prevents one slow query from starving the pool.
    #     application_name Shows in pg_stat_activity for observability / DBA triage.
    # -------------------------------------------------------------------------
    engine = providers.Singleton(
        create_async_engine,
        _settings.database_url,
        echo=False,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=20,
        max_overflow=10,
        pool_timeout=30,
        connect_args={
            "command_timeout": 10,          # asyncpg: kill queries > 10 s
            "server_settings": {
                "application_name": "fastapi-app",
            },
        },
    )

    # -------------------------------------------------------------------------
    # 3. Sessionmaker (Singleton)
    # -------------------------------------------------------------------------
    session_factory = providers.Singleton(
        sessionmaker,
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    # -------------------------------------------------------------------------
    # 4. SqlExecutor (Factory — new instance per injection point)
    # -------------------------------------------------------------------------
    generic_executor = providers.Factory(
        SqlDapperExecutor,
        session=session_factory,
        provider_name=_settings.db_type.lower(),
        query_manager=query_manager,
    )

    # -------------------------------------------------------------------------
    # 5. Repositories (Factories)
    # -------------------------------------------------------------------------
    notification_repository = providers.Factory(
        NotificationRepository,
        executor=generic_executor,
    )

    task_repository = providers.Factory(
        TaskRepository,
        executor=generic_executor,
    )

    # -------------------------------------------------------------------------
    # 6. Mediator (Singleton)
    # -------------------------------------------------------------------------
    mediator = providers.Singleton(
        Mediator,
        request_map=providers.Callable(build_request_map),
        container=providers.Factory(
            SimpleContainer,
            notification_repository=notification_repository,
            task_repository=task_repository,
        ),
    )
