"""Notifications in-app (PRD FR-NOT-01 : canal principal du suivi quotidien).

Deux usages :
- `notify` est APPELÉ par les services des autres modules, dans LEUR transaction.
  Il ne fait JAMAIS de commit : la notification est enregistrée avec l'action métier,
  ou pas du tout (CLAUDE.md §2). Ce module n'appelle aucun autre module métier.
- Les fonctions `*_mine` / `mark_*` servent les endpoints du destinataire.

Aucun email n'est envoyé ici (FR-NOT-02 : seul l'email d'invitation existe au MVP).
"""

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import func, update
from sqlmodel import Session, select

from app.core.errors import NotFound
from app.core.pagination import PageParams, paginate
from app.db.models import Notification, User


def notify(
    session: Session,
    recipient_ids: Iterable[uuid.UUID | None],
    event_type: str,
    title: str,
    message: str,
    related_entity_type: str | None = None,
    related_entity_id: uuid.UUID | None = None,
    actor: User | None = None,
) -> list[Notification]:
    """Crée une notification par destinataire (sans doublon, sans `None`).

    L'auteur de l'action (`actor`) n'est jamais notifié de sa propre action.
    """
    ids = {rid for rid in recipient_ids if rid is not None}
    if actor is not None:
        ids.discard(actor.id)
    notifications = [
        Notification(
            recipient_id=rid,
            event_type=event_type,
            title=title,
            message=message,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
        )
        for rid in sorted(ids)
    ]
    session.add_all(notifications)
    return notifications


def list_mine(session: Session, user: User, params: PageParams, unread_only: bool) -> tuple[list, int]:
    stmt = select(Notification).where(Notification.recipient_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    return paginate(session, stmt, params, order_by=[Notification.created_at.desc(), Notification.id])


def unread_count(session: Session, user: User) -> int:
    return session.exec(
        select(func.count()).select_from(Notification)
        .where(Notification.recipient_id == user.id, Notification.read_at.is_(None))
    ).one()


def mark_read(session: Session, user: User, notification_id: uuid.UUID) -> Notification:
    notification = session.get(Notification, notification_id)
    # La notification d'un autre utilisateur est traitée comme inexistante (404, CLAUDE.md §2).
    if notification is None or notification.recipient_id != user.id:
        raise NotFound("Notification introuvable")
    if notification.read_at is None:  # idempotent : relire ne change pas la date
        notification.read_at = datetime.now(UTC)
        session.add(notification)
        session.commit()
        session.refresh(notification)
    return notification


def mark_all_read(session: Session, user: User) -> int:
    result = session.exec(
        update(Notification)
        .where(Notification.recipient_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    session.commit()
    return result.rowcount
