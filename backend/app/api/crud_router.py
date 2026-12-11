"""Factory per router CRUD standard (lista paginata + ricerca, dettaglio con ETag, create, update, delete)."""

import uuid
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel

from app.application.schemas.common import Page
from app.infrastructure.repositories.base import ColumnFilter

from .deps import require


def build_crud_router(
    *, prefix: str, tag: str, service: Callable[..., Any], read: type[BaseModel], create: type[BaseModel],
    update: type[BaseModel], perm_read: str, perm_write: str, filters: tuple[str, ...] = (),
    summary_name: str = "",
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=[tag])
    Svc = Annotated[Any, Depends(service)]  # noqa: N806

    def _filters_dep(**kwargs: Any) -> dict[str, Any]:
        return kwargs

    # firma dinamica per i filtri, così compaiono nella documentazione Swagger
    import inspect

    _filters_dep.__signature__ = inspect.Signature([
        inspect.Parameter(f, inspect.Parameter.KEYWORD_ONLY, default=Query(None), annotation=str | None)
        for f in filters
    ])

    @router.get("", response_model=Page[read], summary=f"Elenco {summary_name or tag}",
                dependencies=[Depends(require(perm_read))])
    def list_items(svc: Svc, flt: Annotated[dict, Depends(_filters_dep)],
                   q: str | None = Query(None, description="Ricerca full-text"),
                   offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=2000),
                   order_by: str | None = Query(None, description="campo, prefisso '-' per ordine discendente"),
                   filter_field: str | None = Query(None, description="filtro di colonna: campo"),
                   filter_op: str = Query("contains", description="contains, equals, startsWith, endsWith, isEmpty, >, <, …"),
                   filter_value: str | None = Query(None, description="filtro di colonna: valore")):
        cf = ColumnFilter(filter_field, filter_op, filter_value) if filter_field else None
        items, total = svc.list(offset=offset, limit=limit, filters=flt, q=q, order_by=order_by, column_filter=cf)
        return Page(items=[read.model_validate(i) for i in items], total=total, offset=offset, limit=limit)

    @router.get("/{item_id}", response_model=read, dependencies=[Depends(require(perm_read))])
    def get_item(item_id: uuid.UUID, svc: Svc, response: Response):
        obj = svc.get(item_id)
        response.headers["ETag"] = f'W/"{obj.version}"'
        return obj

    @router.post("", response_model=read, status_code=status.HTTP_201_CREATED,
                 dependencies=[Depends(require(perm_write))])
    def create_item(payload: create, svc: Svc):  # type: ignore[valid-type]
        return svc.create(payload)

    @router.patch("/{item_id}", response_model=read, dependencies=[Depends(require(perm_write))],
                  responses={409: {"description": "Versione obsoleta (modifica concorrente)"}})
    def update_item(item_id: uuid.UUID, payload: update, svc: Svc):  # type: ignore[valid-type]
        return svc.update(item_id, payload)

    @router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT,
                   dependencies=[Depends(require(perm_write))])
    def delete_item(item_id: uuid.UUID, svc: Svc, version: int = Query(...)):
        svc.delete(item_id, version)

    return router
