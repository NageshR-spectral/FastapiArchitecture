import logging
from typing import TypeVar 

# The types RequestT and ResponseT are not always exported by diator versions.
# We define them locally to satisfy the typing in the Middleware's handle method.
RequestT = TypeVar("RequestT")
ResponseT = TypeVar("ResponseT")

from diator.middlewares import Middleware
from dependency_injector.containers import DeclarativeContainer
from src.application.common.utilities.logging_config import logger

# Using the standard library logging for the example.
# logger = logging.getLogger(__name__)
# logger.setLevel(logging.INFO) 

class LoggingBehavior(Middleware):
    """
    A pipeline behavior that logs the start and end of Mediator requests.
    This demonstrates a cross-cutting concern (logging) applied across all requests.
    """
    async def handle(
        self,
        request: RequestT,
        # FIXED: Removed [RequestT, ResponseT] as Middleware is not a generic class
        next_middleware: Middleware,
        container: DeclarativeContainer,
    ) -> ResponseT:
        
        request_name = request.__class__.__name__
        logger.info(f"[Mediator Behavior] Start processing request: {request_name}")

        try:
            # Call the next middleware/handler in the pipeline
            response = await next_middleware.handle(request, container=container)
            logger.info(f"[Mediator Behavior] Finished processing request: {request_name}")
            return response
        except Exception as e:
            # This is where you would handle error logging specific to the pipeline
            logger.error(f"[Mediator Behavior] Error processing request {request_name}: {e}")
            raise