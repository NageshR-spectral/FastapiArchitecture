import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from dependency_injector.wiring import inject, Provide

from src.domain.dto.notification_dto import SendNotificationDTO
from src.application.notifications.commands.send_notification_command import SendNotificationCommand
from src.application.notifications.queries.get_notification_query import GetNotificationQuery
from src.application.notifications.queries.get_all_notification_query import GetAllNotificationQuery
from src.infrastructure.container import Container

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Notifications"])


@router.post("/notifications/send")
@inject
async def send_notification(
    dto:      SendNotificationDTO,
    mediator = Depends(Provide[Container.mediator]),
):
    logger.info("Received send notification request: %s", dto.model_dump())
    cmd = SendNotificationCommand(
        recipient=dto.recipient,
        message=dto.message,
        channel=dto.channel,
        idempotency_key=dto.idempotency_key,
    )
    try:
        result = await mediator.send(cmd)
        logger.info("Notification send result: %s", result)
    except Exception:
        logger.error("Failed to send notification", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal error")
    return result


@router.get("/notifications/")
@inject
async def get_all_notification(
    limit:    int = Query(default=50, ge=1, le=500, description="Records per page"),
    offset:   int = Query(default=0,  ge=0,         description="Records to skip"),
    mediator = Depends(Provide[Container.mediator]),
):
    """
    Returns notifications in pages. Use `limit` and `offset` for pagination.
    Maximum page size is 500.
    """
    result = await mediator.send(GetAllNotificationQuery(limit=limit, offset=offset))
    if result.get("status") == "not_found":
        raise HTTPException(status_code=404, detail="Notifications not found")
    return result


@router.get("/notifications/{id}")
@inject
async def get_notification(
    id:       str,
    mediator = Depends(Provide[Container.mediator]),
):
    result = await mediator.send(GetNotificationQuery(id=id))
    if result.get("status") == "not_found":
        raise HTTPException(status_code=404, detail="Notification not found")
    return result
