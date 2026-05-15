"""
Background worker entry point with graceful shutdown.

Shutdown flow:
  1. SIGTERM or SIGINT is received (e.g., docker stop / k8s pod eviction).
  2. The asyncio event loop receives the signal and sets _stop_event.
  3. NotificationScheduler.run_periodic() detects the event and exits its loop.
  4. asyncio.run() completes and the process exits with code 0.

This guarantees that any in-flight job (save_notification DB write) is
allowed to finish before the process terminates.
"""

import asyncio
import signal
import logging

from src.api.service.notification import NotificationScheduler
from src.application.common.utilities.logging_config import logger

_stop_event = asyncio.Event()


def _on_shutdown_signal(signum: int) -> None:
    logger.info("Worker received signal %d — initiating graceful shutdown...", signum)
    _stop_event.set()


async def start_worker() -> None:
    # Register OS-level signal handlers inside the running event loop.
    # loop.add_signal_handler() is the async-safe alternative to signal.signal().
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, _on_shutdown_signal, sig)

    logger.info("Background worker process started")
    scheduler = NotificationScheduler(stop_event=_stop_event)

    try:
        await scheduler.run_periodic()
    except asyncio.CancelledError:
        pass
    finally:
        logger.info("Background worker shut down cleanly")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(start_worker())
