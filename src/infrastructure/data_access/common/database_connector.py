"""
Database connectors with production hardening:
  - QueryManager: validates all required queries at startup so missing XML
    entries surface immediately (not as a runtime KeyError on first request).
  - SqlDapperExecutor: automatic retry with exponential back-off on transient
    DB errors (connection reset, brief network hiccup, pool timeout).
    Max 3 attempts; raises the original exception if all retries fail.
  - MongoExecutor: unchanged functional behaviour, kept for multi-DB support.
"""

import json
import logging
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import OperationalError, DisconnectionError, TimeoutError as SATimeoutError
from motor.motor_asyncio import AsyncIOMotorDatabase
import xml.etree.ElementTree as ET
import os
import glob

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
)

from src.application.common.interfaces.IDatabase_connector import IGenericExecutor
from src.application.common.utilities.logging_config import logger as app_logger

logger = logging.getLogger(__name__)

# Exceptions that are safe to retry (transient network / pool issues)
_RETRYABLE = (OperationalError, DisconnectionError, SATimeoutError, OSError, ConnectionError)


# =============================================================================
# 1. Query Manager
# =============================================================================

class QueryManager:
    """
    Loads XML query definitions into memory at startup.
    Supports a single file or a directory of .xml files.

    Startup validation
    ------------------
    Call ``validate_required_queries(provider, [list])`` immediately after
    construction to fail fast if any expected query is missing — rather than
    discovering the gap at runtime on the first real request.
    """

    def __init__(self, path: str) -> None:
        self._queries: Dict[str, Dict[str, str]] = {}

        if not os.path.exists(path):
            raise FileNotFoundError(f"Query path not found: {path}")

        if os.path.isdir(path):
            self.load_directory(path)
        else:
            self.load_file(path)

    # ------------------------------------------------------------------
    def load_directory(self, folder_path: str) -> None:
        xml_files = glob.glob(os.path.join(folder_path, "*.xml"))
        if not xml_files:
            app_logger.warning("No XML query files found in %s", folder_path)
        for file_path in xml_files:
            self.load_file(file_path)

    # ------------------------------------------------------------------
    def load_file(self, file_path: str) -> None:
        try:
            tree = ET.parse(file_path)
            root = tree.getroot()

            for query in root.findall("query"):
                name      = query.get("name")
                provider  = query.get("provider")
                statement = query.text.strip()

                if provider not in self._queries:
                    self._queries[provider] = {}

                if name in self._queries[provider]:
                    app_logger.warning(
                        "Query '%s' in %s overwrites an existing entry for provider '%s'.",
                        name, file_path, provider,
                    )

                self._queries[provider][name] = statement

        except ET.ParseError as exc:
            raise ValueError(f"Malformed XML in {file_path}: {exc}") from exc

    # ------------------------------------------------------------------
    def validate_required_queries(self, provider: str, required: List[str]) -> None:
        """
        Startup guard — call once after construction.
        Raises RuntimeError immediately if any query is missing, so the
        application refuses to start rather than failing on the first request.
        """
        missing = [q for q in required if not self._queries.get(provider, {}).get(q)]
        if missing:
            raise RuntimeError(
                f"Startup validation failed: queries {missing} not found "
                f"for provider '{provider}'. Check your XML files."
            )
        app_logger.info(
            "Query validation passed for provider '%s': %d queries loaded.",
            provider, len(self._queries.get(provider, {})),
        )

    # ------------------------------------------------------------------
    def get_query(self, provider: str, query_name: str) -> str:
        provider_queries = self._queries.get(provider)
        if not provider_queries:
            raise ValueError(f"No queries configured for provider: '{provider}'")

        query = provider_queries.get(query_name)
        if not query:
            raise ValueError(
                f"Query '{query_name}' not found for provider '{provider}'"
            )
        return query


# =============================================================================
# 2. SQL Implementation (Postgres & SQL Server) — with retry
# =============================================================================

class SqlDapperExecutor(IGenericExecutor):
    """
    Thin async SQL executor that maps XML query names to parameterised
    SQLAlchemy text() calls.

    Each public method retries up to 3 times on transient DB errors with
    exponential back-off (0.5 s → 1 s → 2 s).  After 3 failures the
    original exception is re-raised so the caller / middleware sees it.
    """

    def __init__(
        self,
        session: AsyncSession,
        provider_name: str,
        query_manager: QueryManager = None,
    ) -> None:
        self.session  = session
        self.provider = provider_name.lower()   # 'postgres' | 'sqlserver'
        self.qm       = query_manager

    # ------------------------------------------------------------------
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        retry=retry_if_exception_type(_RETRYABLE),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    async def execute_read(
        self, query_name: str, params: Dict[str, Any]
    ) -> Optional[Dict]:
        raw_sql = self.qm.get_query(self.provider, query_name)
        async with self.session() as session:
            result = await session.execute(text(raw_sql), params)
            row    = result.mappings().first()
            return dict(row) if row else None

    # ------------------------------------------------------------------
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        retry=retry_if_exception_type(_RETRYABLE),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    async def execute_read_many(
        self, query_name: str, params: Dict[str, Any]
    ) -> List[Dict]:
        raw_sql = self.qm.get_query(self.provider, query_name)
        async with self.session() as session:
            result = await session.execute(text(raw_sql), params)
            rows   = result.mappings().all()
            return [dict(row) for row in rows]

    # ------------------------------------------------------------------
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        retry=retry_if_exception_type(_RETRYABLE),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    async def execute_write(
        self, query_name: str, params: Dict[str, Any]
    ) -> Any:
        raw_sql = self.qm.get_query(self.provider, query_name)
        async with self.session() as session:
            await session.execute(text(raw_sql), params)
            await session.commit()
            return True


# =============================================================================
# 3. MongoDB Implementation
# =============================================================================

class MongoExecutor(IGenericExecutor):
    def __init__(
        self,
        db: AsyncIOMotorDatabase,
        collection_name: str,
        query_manager: QueryManager = None,
    ) -> None:
        self.db         = db
        self.collection = self.db[collection_name]
        self.provider   = "mongo"
        self.qm         = query_manager

    def _prepare_mongo_statement(
        self, raw_json_template: str, params: Dict[str, Any]
    ) -> Dict:
        """Replace {{placeholders}} then parse to a real dict."""
        for key, value in params.items():
            placeholder = f"{{{{{key}}}}}"
            raw_json_template = raw_json_template.replace(placeholder, str(value))
        return json.loads(raw_json_template)

    async def execute_read(
        self, query_name: str, params: Dict[str, Any]
    ) -> Optional[Dict]:
        raw_json    = self.qm.get_query(self.provider, query_name)
        mongo_filter = self._prepare_mongo_statement(raw_json, params)
        return await self.collection.find_one(mongo_filter)

    async def execute_write(
        self, query_name: str, params: Dict[str, Any]
    ) -> Any:
        raw_json = self.qm.get_query(self.provider, query_name)
        document = self._prepare_mongo_statement(raw_json, params)
        await self.collection.insert_one(document)
        return True
