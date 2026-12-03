import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Computed,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, Entity
from .customers import Customer, CustomerSite

NUM = Numeric(18, 9)


class Instrument(Entity, Base):
    __tablename__ = "instruments"
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id"), index=True)
    site_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("customer_sites.id"))
    internal_code: Mapped[str | None] = mapped_column(String(50))
    serial_number: Mapped[str] = mapped_column(String(100))
    manufacturer: Mapped[str] = mapped_column(String(100))
    model: Mapped[str | None] = mapped_column(String(100))
    instrument_type: Mapped[str] = mapped_column(String(50), default="NAWI")  # bilancia, bascula, ...
    unit: Mapped[str] = mapped_column(String(10), default="kg")
    max_capacity: Mapped[Decimal] = mapped_column(NUM)
    min_capacity: Mapped[Decimal | None] = mapped_column(NUM)
    division_d: Mapped[Decimal] = mapped_column(NUM)
    verification_e: Mapped[Decimal | None] = mapped_column(NUM)
    accuracy_class: Mapped[str | None] = mapped_column(String(4))
    ranges: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")  # multi-campo/multi-divisione
    location: Mapped[str | None] = mapped_column(String(255))
    calibration_interval_months: Mapped[int] = mapped_column(Integer, default=12)
    last_calibration_date: Mapped[date | None] = mapped_column(Date)
    next_calibration_date: Mapped[date | None] = mapped_column(Date, index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    notes: Mapped[str | None] = mapped_column(Text)
    custom_fields: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "to_tsvector('simple', coalesce(serial_number,'') || ' ' || coalesce(manufacturer,'') || ' ' ||"
            " coalesce(model,'') || ' ' || coalesce(internal_code,'') || ' ' || coalesce(location,''))",
            persisted=True,
        ),
    )
    customer: Mapped[Customer] = relationship(lazy="joined")
    site: Mapped[CustomerSite | None] = relationship(lazy="joined")

    @property
    def customer_name(self) -> str | None:
        return self.customer.business_name if self.customer else None

    __table_args__ = (
        UniqueConstraint("manufacturer", "serial_number", name="uq_instruments_manufacturer_serial"),
        CheckConstraint("accuracy_class IN ('I','II','III','IIII') OR accuracy_class IS NULL", name="accuracy_class"),
        CheckConstraint("status IN ('active','out_of_service','retired')", name="status"),
        CheckConstraint("max_capacity > 0 AND division_d > 0", name="metrology"),
        Index("ix_instruments_search", "search_vector", postgresql_using="gin"),
    )
