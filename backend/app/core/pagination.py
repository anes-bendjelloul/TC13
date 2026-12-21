"""Pagination simple page/size pour les collections."""

from typing import Annotated, Generic, TypeVar

from fastapi import Depends, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, select

T = TypeVar("T")


class PageParams(BaseModel):
    page: int
    size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.size


def page_params(
    page: Annotated[int, Query(ge=1, description="Numéro de page (à partir de 1)")] = 1,
    size: Annotated[int, Query(ge=1, le=100, description="Éléments par page (max 100)")] = 20,
) -> PageParams:
    return PageParams(page=page, size=size)


PageDep = Annotated[PageParams, Depends(page_params)]


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    size: int


def page_response(items: list, total: int, params: PageParams) -> dict:
    """Corps de réponse paginé ; FastAPI le valide ensuite contre Page[Schéma]."""
    return {"items": items, "total": total, "page": params.page, "size": params.size}


def paginate(session: Session, stmt, params: PageParams, order_by=None) -> tuple[list, int]:
    """Exécute `stmt` (un select d'une entité) avec un total et une page."""
    total = session.exec(select(func.count()).select_from(stmt.order_by(None).subquery())).one()
    if order_by is not None:
        stmt = stmt.order_by(*order_by) if isinstance(order_by, (list, tuple)) else stmt.order_by(order_by)
    items = session.exec(stmt.offset(params.offset).limit(params.size)).all()
    return list(items), total
