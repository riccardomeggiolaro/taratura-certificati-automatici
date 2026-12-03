
import uuid
from typing import Any, Generic, TypeVar

from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError

from app.domain.common.errors import ConflictError
from app.infrastructure.repositories.base import SqlRepository

T = TypeVar("T")


class CrudService(Generic[T]):
    """Casi d'uso standard su un aggregato. Le sottoclassi aggiungono regole di dominio."""

    def __init__(self, repo: SqlRepository[T]) -> None:
        self.repo = repo

    def get(self, id_: uuid.UUID) -> T:
        return self.repo.get(id_)

    def list(self, **kwargs: Any):
        return self.repo.list(**kwargs)

    def create(self, data: BaseModel) -> T:
        obj = self.repo.model(**data.model_dump())
        return self._guard(lambda: self.repo.add(obj))

    def update(self, id_: uuid.UUID, data: BaseModel) -> T:
        obj = self.repo.get(id_)
        payload = data.model_dump(exclude_unset=True)
        version = payload.pop("version", None)
        return self._guard(lambda: self.repo.update(obj, payload, version))

    def delete(self, id_: uuid.UUID, version: int | None) -> None:
        self.repo.soft_delete(self.repo.get(id_), version)

    def _guard(self, fn):  # noqa: ANN001
        try:
            with self.repo.session.begin_nested():
                return fn()
        except IntegrityError as exc:
            detail = str(exc.orig).splitlines()[0] if exc.orig else str(exc)
            raise ConflictError(f"Vincolo di integrità violato: {detail}", code="integrity_error") from exc
