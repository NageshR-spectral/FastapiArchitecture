"""
Notification background scheduler with graceful shutdown support.

Key improvements over the original:
  - Accepts an asyncio.Event so the caller (worker.py) can signal shutdown.
  - Uses asyncio.wait_for(stop_event.wait(), timeout=interval) instead of
    asyncio.sleep() — this means the loop responds to SIGTERM within milliseconds
    instead of sleeping through the full 30-second interval.
  - Recipient email is loaded from the environment rather than being hard-coded.
  - Job logic is separated into _run_job() for clarity and testability.
"""

import asyncio
import logging

from src.config import get_settings
from src.application.notifications.commands.send_notification_command import SendNotificationCommand
from src.infrastructure.data_access.notifications import NotificationRepository
from src.infrastructure.data_access.common.database_connector import SqlDapperExecutor

logger = logging.getLogger(__name__)


class NotificationScheduler:

    def __init__(
        self,
        stop_event: asyncio.Event,
        interval_seconds: int = 30,
    ) -> None:
        self._stop_event       = stop_event
        self._interval         = interval_seconds
        self._executor         = SqlDapperExecutor()

    async def run_periodic(self) -> None:
        logger.info(
            "Notification scheduler started. Interval: %ds", self._interval
        )

        while not self._stop_event.is_set():
            try:
                await self._run_job()
            except Exception:
                # Log and continue — one failed job must not kill the worker
                logger.error("Error in scheduled notification job", exc_info=True)

            # Wait for the interval OR for the shutdown signal — whichever is first.
            # This lets the worker respond to SIGTERM immediately instead of
            # sleeping through the full interval.
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self._interval,
                )
            except asyncio.TimeoutError:
                pass  # Normal path — timeout expired, run the next cycle

        logger.info("Notification scheduler stopped gracefully")

    async def _run_job(self) -> None:
        """Execute one scheduled notification save."""
        recipient = get_settings().notification_recipient

        cmd = SendNotificationCommand(
            recipient=recipient,
            message="Periodic background health-check notification",
            channel="email",
            idempotency_key=None,
        )

        repository = NotificationRepository(self._executor)
        result = await repository.save_notification(
            channel=cmd.channel,
            message=cmd.message,
            recipient=cmd.recipient,
            idempotency_key=cmd.idempotency_key,
        )
        logger.info("Scheduled notification saved: %s", result)
