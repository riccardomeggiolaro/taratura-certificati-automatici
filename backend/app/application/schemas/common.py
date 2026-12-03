import uuid
from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)


class EntityRead(Schema):
    id: uuid.UUID
    version: int
    created_at: datetime
    updated_at: datetime
    created_by: str | None = None
    updated_by: str | None = None


class VersionedUpdate(Schema):
    """Ogni update deve indicare la versione letta (lock ottimistico)."""

    version: int


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    offset: int
    limit: int


class Problem(BaseModel):
    """Errore in formato RFC 7807 semplificato."""

    code: str
    detail: str
