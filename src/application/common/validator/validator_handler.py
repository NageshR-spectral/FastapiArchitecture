# from fastapi.exceptions import RequestValidationError
# from fastapi import Request
# from fastapi.responses import JSONResponse
# from src.application.common.utilities.logging_config import logger

# async def validation_exception_handler(request: Request, exc: RequestValidationError):
#     correlation_id = getattr(request.state, "correlation_id", "unknown")

#     logger.warning(
#         f"[{correlation_id}] Validation error at {request.url.path}: {exc.errors()}"
#     )

#     return JSONResponse(
#         status_code=422,
#         content={
#             "error": "validation_error",
#             "details": exc.errors(),
#             "correlation_id": correlation_id
#         }
#     )


from fastapi.exceptions import RequestValidationError
from fastapi import Request
from fastapi.responses import JSONResponse
from src.application.common.utilities.logging_config import logger

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    correlation_id = getattr(request.state, "correlation_id", "unknown")

    logger.warning(
        f"[{correlation_id}] Validation error at {request.url.path}: {exc.errors()}"
    )

    # CHANGE HERE: Switch 422 to 400
    return JSONResponse(
        status_code=400, 
        content={
            "error": "bad_request", # Updated error code string
            "message": "Invalid request parameters",
            "details": exc.errors(),
            "correlation_id": correlation_id
        }
    )

