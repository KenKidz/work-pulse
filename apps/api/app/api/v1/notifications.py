from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter

from app.dependencies import IdentityDep, NotificationInboxServiceDep
from app.domains.notifications.schemas import (
    NotificationListPage,
    NotificationUnreadCount,
)
from app.shared.pagination import PageParamsDep

router = APIRouter()


def _now() -> datetime:
    return datetime.now(UTC)


@router.get(
    "/notifications",
    response_model=NotificationListPage,
    operation_id="listNotifications",
)
async def list_notifications(
    identity: IdentityDep,
    service: NotificationInboxServiceDep,
    page: PageParamsDep,
) -> NotificationListPage:
    return await service.list(identity, page)


@router.get(
    "/notifications/unread-count",
    response_model=NotificationUnreadCount,
    operation_id="getNotificationUnreadCount",
)
async def get_notification_unread_count(
    identity: IdentityDep,
    service: NotificationInboxServiceDep,
) -> NotificationUnreadCount:
    return NotificationUnreadCount(unread_count=await service.unread_count(identity))


@router.post(
    "/notifications/read-all",
    status_code=204,
    operation_id="markAllNotificationsRead",
)
async def mark_all_notifications_read(
    identity: IdentityDep,
    service: NotificationInboxServiceDep,
) -> None:
    await service.mark_all_read(identity, _now())


@router.post(
    "/notifications/{id}/read",
    status_code=204,
    operation_id="markNotificationRead",
)
async def mark_notification_read(
    id: UUID,
    identity: IdentityDep,
    service: NotificationInboxServiceDep,
) -> None:
    await service.mark_read(identity, id, _now())
