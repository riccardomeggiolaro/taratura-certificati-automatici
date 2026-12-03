import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, Entity
from .calibrations import Calibration


class ReportTemplate(Entity, Base):
    """Modello di rapporto (HTML Jinja2 + CSS). Ogni modifica crea una nuova ``revision``."""

    __tablename__ = "report_templates"
    code: Mapped[str] = mapped_column(String(50))
    revision: Mapped[int] = mapped_column(Integer, default=1)
    name: Mapped[str] = mapped_column(String(150))
    content_html: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    __table_args__ = (UniqueConstraint("code", "revision", name="uq_report_templates_code_revision"),)


class CalibrationReport(Entity, Base):
    """Rapporto emesso. Immutabile dopo l'emissione: le correzioni generano una nuova revisione."""

    __tablename__ = "calibration_reports"
    calibration_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("calibrations.id"), index=True)
    number: Mapped[str] = mapped_column(String(30), index=True)
    revision: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="issued")
    template_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("report_templates.id"))
    attachment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("attachments.id"))
    sha256: Mapped[str] = mapped_column(String(64))
    signed: Mapped[bool] = mapped_column(Boolean, default=False)
    signed_by: Mapped[str | None] = mapped_column(String(100))
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    issued_by: Mapped[str] = mapped_column(String(100))
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revision_reason: Mapped[str | None] = mapped_column(Text)
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("calibration_reports.id"))
    revoked_reason: Mapped[str | None] = mapped_column(Text)
    calibration: Mapped[Calibration] = relationship(lazy="joined")

    __table_args__ = (
        UniqueConstraint("number", "revision", name="uq_calibration_reports_number_revision"),
        CheckConstraint("status IN ('issued','superseded','revoked')", name="status"),
        Index("uq_report_issued_per_calibration", "calibration_id", unique=True,
              postgresql_where=text("status = 'issued'")),
    )
