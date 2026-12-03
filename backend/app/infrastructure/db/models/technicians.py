import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, Entity


class Technician(Entity, Base):
    __tablename__ = "technicians"
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), unique=True)
    employee_code: Mapped[str | None] = mapped_column(String(30), unique=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(50))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    qualifications: Mapped[list["TechnicianQualification"]] = relationship(lazy="selectin")
    authorizations: Mapped[list["TechnicianAuthorization"]] = relationship(lazy="selectin")

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


class TechnicianQualification(Entity, Base):
    """Competenze, qualifiche e formazione (ISO 17025 §6.2)."""

    __tablename__ = "technician_qualifications"
    technician_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("technicians.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # competence | qualification | training
    name: Mapped[str] = mapped_column(String(200))
    level: Mapped[str | None] = mapped_column(String(50))
    issuer: Mapped[str | None] = mapped_column(String(200))
    issued_on: Mapped[date | None] = mapped_column(Date)
    expires_on: Mapped[date | None] = mapped_column(Date, index=True)
    notes: Mapped[str | None] = mapped_column(Text)
    attachment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("attachments.id"))

    __table_args__ = (CheckConstraint("kind IN ('competence','qualification','training')", name="kind"),)


class TechnicianAuthorization(Entity, Base):
    """Autorizzazione a eseguire/firmare tarature in un campo definito."""

    __tablename__ = "technician_authorizations"
    technician_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("technicians.id"), index=True)
    activity: Mapped[str] = mapped_column(String(30))  # calibrate | review | approve | sign
    instrument_type: Mapped[str | None] = mapped_column(String(50))
    accuracy_classes: Mapped[str | None] = mapped_column(String(30))  # es. "II,III"
    max_capacity_limit: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(String(10))
    authorized_by: Mapped[str] = mapped_column(String(150))
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)

    __table_args__ = (CheckConstraint("activity IN ('calibrate','review','approve','sign')", name="activity"),)
