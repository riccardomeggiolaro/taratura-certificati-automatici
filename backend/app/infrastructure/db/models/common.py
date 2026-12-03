import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base, Entity, Timestamps, UUIDPk


class Attachment(UUIDPk, Timestamps, Base):
    """Allegato generico (foto, documenti, PDF rapporti). Contenuto su filesystem, hash nel DB."""

    __tablename__ = "attachments"
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    category: Mapped[str] = mapped_column(String(30), default="document")  # photo | document | report | certificate
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(500), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_attachments_entity", "entity_type", "entity_id"),)


class DocumentSequence(Base):
    """Numerazione progressiva per anno (es. CT-2026-000123). Incremento con SELECT ... FOR UPDATE."""

    __tablename__ = "document_sequences"
    key: Mapped[str] = mapped_column(String(30), primary_key=True)
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_value: Mapped[int] = mapped_column(Integer, default=0)
    prefix: Mapped[str] = mapped_column(String(20))
    pad: Mapped[int] = mapped_column(Integer, default=6)


class AppSetting(Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class CustomFieldDefinition(Entity, Base):
    """Campi personalizzati per entità (salvati in ``custom_fields`` JSONB): nessuna modifica di schema."""

    __tablename__ = "custom_field_definitions"
    entity_type: Mapped[str] = mapped_column(String(50))
    key: Mapped[str] = mapped_column(String(50))
    label: Mapped[str] = mapped_column(String(150))
    field_type: Mapped[str] = mapped_column(String(20))  # text | number | date | bool | select
    options: Mapped[list] = mapped_column(JSONB, default=list)
    required: Mapped[bool] = mapped_column(Boolean, default=False)
    position: Mapped[int] = mapped_column(Integer, default=0)


class NotificationLog(UUIDPk, Base):
    """Registro notifiche inviate: impedisce invii duplicati per la stessa scadenza/soglia."""

    __tablename__ = "notification_log"
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    due_date: Mapped[date] = mapped_column(Date)
    threshold_days: Mapped[int] = mapped_column(Integer)
    recipients: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    error: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        Index("uq_notification_once", "entity_type", "entity_id", "due_date", "threshold_days", unique=True),
    )


class ImportJob(UUIDPk, Timestamps, Base):
    __tablename__ = "import_jobs"
    source: Mapped[str] = mapped_column(String(20))  # excel | csv | scaleman
    target: Mapped[str] = mapped_column(String(50))  # customers | instruments | reference_masses ...
    filename: Mapped[str] = mapped_column(String(255))
    mapping: Mapped[dict] = mapped_column(JSONB, default=dict)
    dry_run: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    rows_total: Mapped[int] = mapped_column(Integer, default=0)
    rows_ok: Mapped[int] = mapped_column(Integer, default=0)
    rows_error: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[list] = mapped_column(JSONB, default=list)


class AuditLog(Base):
    """Vista ORM in sola lettura su ``audit.audit_log`` (scritto solo dai trigger)."""

    __tablename__ = "audit_log"
    __table_args__ = {"schema": "audit", "info": {"skip_autogenerate": True}}
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    user_id: Mapped[str | None] = mapped_column(String(64))
    username: Mapped[str | None] = mapped_column(String(100))
    client_ip: Mapped[str | None] = mapped_column(String(64))
    request_id: Mapped[str | None] = mapped_column(String(64))
    table_name: Mapped[str] = mapped_column(String(100))
    record_id: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(10))
    field_name: Mapped[str | None] = mapped_column(String(100))
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    txid: Mapped[int] = mapped_column(BigInteger)
