"""Repository generico SQLAlchemy (Repository Pattern).

Le classi applicative dipendono dal protocollo ``Repository``; l'implementazione
concreta è iniettata dalle dipendenze FastAPI (vedi ``app.api.deps``).
"""
from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Generic, Protocol, TypeVar

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.domain.common.errors import ConflictError, NotFoundError

T = TypeVar("T")


class Repository(Protocol[T]):
    def get(self, id_: uuid.UUID) -> T: ...
    def list(self, *, offset: int, limit: int, filters: dict[str, Any] | None, q: str | None,
             order_by: str | None) -> tuple[Sequence[T], int]: ...
    def add(self, obj: T) -> T: ...
    def update(self, obj: T, data: dict[str, Any], expected_version: int | None) -> T: ...
    def soft_delete(self, obj: T, expected_version: int | None) -> None: ...


class SqlRepository(Generic[T]):
    model: type[T]
    search_column: str | None = "search_vector"
    search_config: str = "italian"
    # ricerca semplice (ILIKE) per tabelle senza indice full-text
    ilike_columns: tuple[str, ...] = ()

    def __init__(self, session: Session, model: type[T] | None = None) -> None:
        self.session = session
        if model is not None:
            self.model = model

    # ------------------------------------------------------------------ query
    def _base(self) -> Select:
        stmt = select(self.model)
        if hasattr(self.model, "deleted_at"):
            stmt = stmt.where(self.model.deleted_at.is_(None))
        return stmt

    def get(self, id_: uuid.UUID) -> T:
        obj = self.session.scalar(self._base().where(self.model.id == id_))
        if obj is None:
            raise NotFoundError(f"{self.model.__name__} {id_} non trovato")
        return obj

    def list(self, *, offset: int = 0, limit: int = 50, filters: dict[str, Any] | None = None,
             q: str | None = None, order_by: str | None = None) -> tuple[Sequence[T], int]:
        stmt = self._base()
        for key, value in (filters or {}).items():
            if value is None or not hasattr(self.model, key):
                continue
            stmt = stmt.where(getattr(self.model, key) == value)
        if q:
            conds = []
            if self.search_column and hasattr(self.model, self.search_column):
                tsq = func.websearch_to_tsquery(self.search_config, q)
                conds.append(getattr(self.model, self.search_column).op("@@")(tsq))
            pattern = f"%{q.strip()}%"
            conds += [getattr(self.model, c).ilike(pattern) for c in self.ilike_columns]
            if conds:
                stmt = stmt.where(or_(*conds))
        total = self.session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        if order_by:
            desc = order_by.startswith("-")
            col = getattr(self.model, order_by.lstrip("-"), None)
            if col is not None:
                stmt = stmt.order_by(col.desc() if desc else col.asc())
        elif hasattr(self.model, "created_at"):
            stmt = stmt.order_by(self.model.created_at.desc())
        rows = self.session.scalars(stmt.offset(offset).limit(limit)).unique().all()
        return rows, total

    # ------------------------------------------------------------------ write
    def add(self, obj: T) -> T:
        self.session.add(obj)
        self._flush()
        return obj

    def update(self, obj: T, data: dict[str, Any], expected_version: int | None = None) -> T:
        self._check_version(obj, expected_version)
        for key, value in data.items():
            setattr(obj, key, value)
        self._flush()
        return obj

    def soft_delete(self, obj: T, expected_version: int | None = None) -> None:
        self._check_version(obj, expected_version)
        obj.deleted_at = datetime.now(UTC)
        self._flush()

    # ------------------------------------------------------------------ concorrenza
    @staticmethod
    def _check_version(obj: Any, expected_version: int | None) -> None:
        if expected_version is not None and getattr(obj, "version", None) != expected_version:
            raise ConflictError(
                f"Il record è stato modificato da un altro utente (versione attuale {obj.version}, "
                f"attesa {expected_version}). Ricaricare i dati.",
                code="stale_version",
            )

    def _flush(self) -> None:
        try:
            self.session.flush()
        except StaleDataError as exc:
            raise ConflictError("Modifica concorrente rilevata", code="stale_version") from exc
