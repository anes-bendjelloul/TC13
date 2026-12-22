"""Endpoints du destinataire (docs/API-CONTRACT.md §5.10). Chacun ne voit que SES notifications."""

import uuid

from fastapi import APIRouter

from app.core.deps import CurrentUser, SessionDep
from app.core.errors import error_responses as E
from app.core.pagination import Page, PageDep, page_response
from app.modules.notifications import service
from app.modules.notifications.schemas import NotificationRead, ReadAllResult, UnreadCount

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("/me", response_model=Page[NotificationRead], summary="Mes notifications (plus récentes d'abord)",
            responses=E(401, 403, 422))
def list_my_notifications(session: SessionDep, user: CurrentUser, params: PageDep, unread_only: bool = False):
    items, total = service.list_mine(session, user, params, unread_only)
    return page_response(items, total, params)


@router.get("/me/unread-count", response_model=UnreadCount, summary="Nombre de notifications non lues",
            responses=E(401, 403))
def my_unread_count(session: SessionDep, user: CurrentUser):
    return UnreadCount(count=service.unread_count(session, user))


@router.post("/me/read-all", response_model=ReadAllResult, summary="Tout marquer comme lu",
             responses=E(401, 403))
def mark_all_my_notifications_read(session: SessionDep, user: CurrentUser):
    return ReadAllResult(updated=service.mark_all_read(session, user))


@router.patch("/{notification_id}/read", response_model=NotificationRead, summary="Marquer une notification comme lue",
              responses=E(401, 403, 404, 422))
def mark_notification_read(notification_id: uuid.UUID, session: SessionDep, user: CurrentUser):
    return service.mark_read(session, user, notification_id)
