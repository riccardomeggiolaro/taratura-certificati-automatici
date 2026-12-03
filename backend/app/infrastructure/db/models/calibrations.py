import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, Entity
from .instruments import Instrument
from .interventions import Intervention
from .technicians import Technician

NUM = Numeric(18, 9)


class CalculationProfileRecord(Entity, Base):
    """Profili di calcolo configurabili (parametri validati da ``CalculationProfile``)."""

    __tablename__ = "calculation_profiles"
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    parameters: Mapped[dict] = mapped_column(JSONB)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


CAL_STATUSES = ("draft", "calculated", "reviewed", "approved", "cancelled")


class Calibration(Entity, Base):
    __tablename__ = "calibrations"
    number: Mapped[str] = mapped_column(String(30), unique=True)
    intervention_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("interventions.id"), index=True)
    instrument_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("instruments.id"), index=True)
    technician_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("technicians.id"), index=True)
    calibration_date: Mapped[date] = mapped_column(Date, index=True)
    place: Mapped[str] = mapped_column(String(20), default="on_site")  # on_site | laboratory
    temperature_start: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    temperature_end: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    humidity: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    pressure_hpa: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    adjustment_performed: Mapped[bool] = mapped_column(Boolean, default=False)
    profile_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("calculation_profiles.id"))
    # Snapshot immutabile dei parametri e dei dati strumento usati per il calcolo
    profile_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    instrument_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    results: Mapped[dict | None] = mapped_column(JSONB)
    engine_version: Mapped[str | None] = mapped_column(String(20))
    overall_passed: Mapped[bool | None] = mapped_column(Boolean)
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    calculated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[str | None] = mapped_column(String(100))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(String(100))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)

    instrument: Mapped[Instrument] = relationship(lazy="joined")
    technician: Mapped[Technician] = relationship(lazy="joined")
    intervention: Mapped[Intervention | None] = relationship(lazy="select")
    tests: Mapped[list["CalibrationTest"]] = relationship(
        lazy="selectin", order_by="CalibrationTest.sequence", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint(f"status IN {CAL_STATUSES}", name="status"),
        CheckConstraint("place IN ('on_site','laboratory')", name="place"),
    )


class CalibrationTest(Entity, Base):
    __tablename__ = "calibration_tests"
    calibration_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("calibrations.id"), index=True)
    test_type: Mapped[str] = mapped_column(String(20))  # repeatability | eccentricity | indication
    sequence: Mapped[int] = mapped_column(Integer, default=0)
    load: Mapped[Decimal | None] = mapped_column(NUM)  # carico di prova (rip./ecc.)
    readings: Mapped[list["CalibrationReading"]] = relationship(
        lazy="selectin", order_by="CalibrationReading.sequence", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("test_type IN ('repeatability','eccentricity','indication')", name="type"),
    )


class CalibrationReading(Entity, Base):
    __tablename__ = "calibration_readings"
    test_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("calibration_tests.id"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    position: Mapped[str | None] = mapped_column(String(20))  # eccentricità: C,1,2,3,4
    indication: Mapped[Decimal] = mapped_column(NUM)
    zero_indication: Mapped[Decimal | None] = mapped_column(NUM)
    masses: Mapped[list["CalibrationReadingMass"]] = relationship(lazy="selectin", cascade="all, delete-orphan")

    @property
    def mass_ids(self) -> list[uuid.UUID]:
        return [m.mass_id for m in self.masses]


class CalibrationReadingMass(Base):
    """Masse usate per un punto, con il certificato valido alla data (tracciabilità metrologica)."""

    __tablename__ = "calibration_reading_masses"
    reading_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("calibration_readings.id", ondelete="CASCADE"), primary_key=True)
    mass_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("reference_masses.id"), primary_key=True)
    certificate_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("reference_mass_certificates.id"))
