import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, Entity
from .customers import Customer, CustomerSite
from .technicians import Technician


class ChecklistTemplate(Entity, Base):
    __tablename__ = "checklist_templates"
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    items: Mapped[list] = mapped_column(JSONB, default=list)  # [{"label": str, "required": bool}]
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Intervention(Entity, Base):
    __tablename__ = "interventions"
    number: Mapped[str] = mapped_column(String(30), unique=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id"), index=True)
    site_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("customer_sites.id"))
    technician_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("technicians.id"), index=True)
    planned_date: Mapped[date] = mapped_column(Date, index=True)
    planned_duration_hours: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="planned", index=True)
    description: Mapped[str | None] = mapped_column(Text)
    activity_report: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    customer: Mapped[Customer] = relationship(lazy="joined")
    site: Mapped[CustomerSite | None] = relationship(lazy="joined")
    technician: Mapped[Technician | None] = relationship(lazy="joined")
    checklist: Mapped[list["InterventionChecklistItem"]] = relationship(
        lazy="selectin", order_by="InterventionChecklistItem.position"
    )

    @property
    def customer_name(self) -> str | None:
        return self.customer.business_name if self.customer else None

    @property
    def technician_name(self) -> str | None:
        return self.technician.full_name if self.technician else None

    __table_args__ = (
        CheckConstraint("status IN ('planned','in_progress','completed','cancelled')", name="status"),
    )


class InterventionChecklistItem(Entity, Base):
    __tablename__ = "intervention_checklist_items"
    intervention_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interventions.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(255))
    required: Mapped[bool] = mapped_column(Boolean, default=False)
    checked: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(Text)
    checked_by: Mapped[str | None] = mapped_column(String(100))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
