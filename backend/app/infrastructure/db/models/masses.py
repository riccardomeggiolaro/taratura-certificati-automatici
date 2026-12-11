import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, Numeric, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, Entity

NUM = Numeric(18, 9)


class ReferenceMass(Entity, Base):
    """Massa campione (OIML R111). Valori in ``unit``."""

    __tablename__ = "reference_masses"
    code: Mapped[str] = mapped_column(String(50), unique=True)
    serial_number: Mapped[str | None] = mapped_column(String(100))
    set_code: Mapped[str | None] = mapped_column(String(50), index=True)  # scatola/serie
    nominal_value: Mapped[Decimal] = mapped_column(NUM)
    unit: Mapped[str] = mapped_column(String(10), default="kg")
    accuracy_class: Mapped[str | None] = mapped_column(String(4))  # E1 E2 F1 F2 M1 M12 M2 M23 M3 (NULL = n.d.)
    material: Mapped[str | None] = mapped_column(String(50))
    density_kg_m3: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(20), default="active")
    notes: Mapped[str | None] = mapped_column(Text)
    certificates: Mapped[list["ReferenceMassCertificate"]] = relationship(
        back_populates="mass", lazy="selectin", order_by="ReferenceMassCertificate.issue_date.desc()"
    )

    __table_args__ = (
        CheckConstraint("accuracy_class IN ('E1','E2','F1','F2','M1','M12','M2','M23','M3') OR accuracy_class IS NULL",
                        name="class"),
        CheckConstraint("status IN ('active','in_calibration','out_of_service','retired')", name="status"),
    )


class ReferenceMassCertificate(Entity, Base):
    """Storico certificati: uno solo ``is_current`` per massa."""

    __tablename__ = "reference_mass_certificates"
    mass_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("reference_masses.id"), index=True)
    certificate_number: Mapped[str] = mapped_column(String(100))
    certificate_type: Mapped[str | None] = mapped_column(String(50))  # Certificato LAT | Rapporto interno
    issuer: Mapped[str] = mapped_column(String(200))
    accreditation_number: Mapped[str | None] = mapped_column(String(50))
    issue_date: Mapped[date] = mapped_column(Date)
    expiry_date: Mapped[date] = mapped_column(Date, index=True)
    conventional_mass_correction: Mapped[Decimal] = mapped_column(NUM, default=0)
    expanded_uncertainty: Mapped[Decimal] = mapped_column(NUM)
    coverage_factor: Mapped[Decimal] = mapped_column(Numeric(6, 3), default=2)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)
    attachment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("attachments.id"))
    mass: Mapped[ReferenceMass] = relationship(back_populates="certificates")

    __table_args__ = (
        Index("uq_mass_current_certificate", "mass_id", unique=True,
              postgresql_where=text("is_current AND deleted_at IS NULL")),
        CheckConstraint("expiry_date > issue_date", name="dates"),
        CheckConstraint("expanded_uncertainty >= 0 AND coverage_factor > 0", name="uncertainty"),
    )
