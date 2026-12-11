"""Repository generico SQLAlchemy (Repository Pattern).

Le classi applicative dipendono dal protocollo ``Repository``; l'implementazione
concreta è iniettata dalle dipendenze FastAPI (vedi ``app.api.deps``).
"""
from __future__ import annotations

import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Generic, Protocol, TypeVar

from sqlalchemy import Select, String, and_, cast, func, literal, not_, or_, select
from sqlalchemy.orm import ColumnProperty, Session
from sqlalchemy.orm.exc import StaleDataError

from app.domain.common.errors import BusinessRuleError, ConflictError, NotFoundError


@dataclass(frozen=True)
class ColumnFilter:
    """Filtro di colonna (come quelli della tabella): campo, operatore, valore."""
    field: str
    op: str = "contains"
    value: str | None = None


@dataclass(frozen=True)
class Related:
    """Campo di una tabella collegata (es. ragione sociale del cliente di uno strumento).

    In ricerca diventa ``fk IN (SELECT pk FROM tabella WHERE campo ILIKE …)``, molto più veloce di una
    sottoquery per riga; per filtri e ordinamenti si usa la sottoquery correlata ``expr``.
    """
    fk: Any
    target: Any
    pk: Any

    @property
    def expr(self) -> Any:
        return select(self.target).where(self.pk == self.fk).limit(1).scalar_subquery()

    def ilike(self, pattern: str) -> Any:
        return self.fk.in_(select(self.pk).where(cast(self.target, String).ilike(pattern, escape="\\")))


_DMY = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def _like_escape(v: str) -> str:
    return v.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _norm_value(v: str) -> str:
    v = v.strip()
    m = _DMY.match(v)  # date scritte all'italiana (gg/mm/aaaa) → ISO
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else v

T = TypeVar("T")


class Repository(Protocol[T]):
    def get(self, id_: uuid.UUID) -> T: ...
    def list(self, *, offset: int, limit: int, filters: dict[str, Any] | None, q: str | None,
             order_by: str | None, column_filter: ColumnFilter | None = None) -> tuple[Sequence[T], int]: ...
    def add(self, obj: T) -> T: ...
    def update(self, obj: T, data: dict[str, Any], expected_version: int | None) -> T: ...
    def soft_delete(self, obj: T, expected_version: int | None) -> None: ...


class SqlRepository(Generic[T]):
    model: type[T]
    search_column: str | None = "search_vector"
    search_config: str = "italian"
    # ricerca semplice (ILIKE) per tabelle senza indice full-text
    ilike_columns: tuple[str, ...] = ()
    # campi ricercabili/filtrabili/ordinabili per nome, anche di tabelle collegate (sottoquery correlate)
    search_fields: dict[str, Any] = {}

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

    def _field(self, name: str) -> Any:
        if name in self.search_fields:
            f = self.search_fields[name]
            return f.expr if isinstance(f, Related) else f
        attr = getattr(self.model, name, None)
        prop = getattr(attr, "property", None)
        return attr if isinstance(prop, ColumnProperty) else None

    def _matchers(self) -> list[Any]:
        """Funzioni pattern → condizione, una per campo ricercabile."""
        out: list[Any] = []
        names = list(self.search_fields) or list(self.ilike_columns)
        seen: set[str] = set()
        for n in names:
            f = self.search_fields.get(n) if self.search_fields else getattr(self.model, n, None)
            if f is None:
                continue
            if isinstance(f, Related):
                out.append(f.ilike)
                continue
            key = str(f)
            if key in seen:  # stessa espressione sotto due nomi (es. portate/divisioni)
                continue
            seen.add(key)
            out.append(lambda p, e=cast(f, String): e.ilike(p, escape="\\"))
        return out

    def _search(self, q: str) -> Any:
        """Ogni parola deve comparire (anche parzialmente) in almeno uno dei campi ricercabili."""
        matchers = self._matchers()
        conds = []
        if matchers:
            words = [w for w in q.split() if w]
            conds.append(and_(*[or_(*[mt(f"%{_like_escape(w)}%") for mt in matchers]) for w in words]))
        if self.search_column and hasattr(self.model, self.search_column):
            conds.append(getattr(self.model, self.search_column).op("@@")(func.websearch_to_tsquery(self.search_config, q)))
        return or_(*conds) if conds else None

    def _column_filter(self, f: ColumnFilter) -> Any:
        expr = self._field(f.field)
        if expr is None:
            raise BusinessRuleError(f"Il campo «{f.field}» non si può filtrare", code="invalid_filter")
        text = cast(expr, String)
        op = f.op
        if op == "isEmpty":
            return or_(expr.is_(None), text == "")
        if op == "isNotEmpty":
            return and_(expr.is_not(None), text != "")
        if f.value is None or str(f.value).strip() == "":
            return None  # filtro non ancora compilato
        v = _norm_value(str(f.value))
        like = _like_escape(v)
        if op == "contains":
            return text.ilike(f"%{like}%", escape="\\")
        if op == "doesNotContain":
            return or_(expr.is_(None), not_(text.ilike(f"%{like}%", escape="\\")))
        if op == "startsWith":
            return text.ilike(f"{like}%", escape="\\")
        if op == "endsWith":
            return text.ilike(f"%{like}", escape="\\")
        if op in ("equals", "is", "="):
            return func.lower(text) == v.lower()
        if op in ("doesNotEqual", "not", "!="):
            return or_(expr.is_(None), func.lower(text) != v.lower())
        if op == "isAnyOf":
            vals = [x.strip().lower() for x in v.split(",") if x.strip()]
            return func.lower(text).in_(vals)
        cmp = {">": "__gt__", "after": "__gt__", ">=": "__ge__", "onOrAfter": "__ge__",
               "<": "__lt__", "before": "__lt__", "<=": "__le__", "onOrBefore": "__le__"}.get(op)
        if cmp:
            return getattr(expr, cmp)(cast(literal(v), expr.type))
        raise BusinessRuleError(f"Operatore di filtro non supportato: {op}", code="invalid_filter")

    def list(self, *, offset: int = 0, limit: int = 50, filters: dict[str, Any] | None = None,
             q: str | None = None, order_by: str | None = None,
             column_filter: ColumnFilter | None = None) -> tuple[Sequence[T], int]:
        stmt = self._base()
        for key, value in (filters or {}).items():
            if value is None or not hasattr(self.model, key):
                continue
            stmt = stmt.where(getattr(self.model, key) == value)
        if q and q.strip():
            cond = self._search(q.strip())
            if cond is not None:
                stmt = stmt.where(cond)
        if column_filter is not None:
            cond = self._column_filter(column_filter)
            if cond is not None:
                stmt = stmt.where(cond)
        total = self.session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        col = None
        if order_by:
            desc = order_by.startswith("-")
            col = self._field(order_by.lstrip("-"))
            if col is not None:
                stmt = stmt.order_by(col.desc().nulls_last() if desc else col.asc().nulls_last())
        if col is None and hasattr(self.model, "created_at"):
            stmt = stmt.order_by(self.model.created_at.desc())
        stmt = stmt.order_by(self.model.id)  # ordinamento stabile tra le pagine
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
