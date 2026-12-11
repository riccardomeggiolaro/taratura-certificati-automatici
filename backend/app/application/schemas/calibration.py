import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field, model_validator

from app.domain.calibration.profile import CalculationProfile

from .common import EntityRead, Schema, VersionedUpdate


class ProfileIn(Schema):
    code: str
    name: str
    parameters: CalculationProfile
    is_default: bool = False
    is_active: bool = True


class ProfileUpdate(VersionedUpdate):
    name: str | None = None
    parameters: CalculationProfile | None = None
    is_default: bool | None = None
    is_active: bool | None = None


class ProfileRead(EntityRead):
    code: str
    name: str
    parameters: dict
    is_default: bool
    is_active: bool


class CalibrationCreate(Schema):
    instrument_id: uuid.UUID
    technician_id: uuid.UUID
    intervention_id: uuid.UUID | None = None
    profile_id: uuid.UUID | None = None  # default: profilo predefinito
    calibration_date: date
    place: Literal["on_site", "laboratory"] = "on_site"
    temperature_start: Decimal | None = None
    temperature_end: Decimal | None = None
    humidity: Decimal | None = Field(None, ge=0, le=100)
    pressure_hpa: Decimal | None = None
    adjustment_performed: bool = False
    notes: str | None = None


class CalibrationUpdate(VersionedUpdate):
    calibration_date: date | None = None
    place: Literal["on_site", "laboratory"] | None = None
    temperature_start: Decimal | None = None
    temperature_end: Decimal | None = None
    humidity: Decimal | None = Field(None, ge=0, le=100)
    pressure_hpa: Decimal | None = None
    adjustment_performed: bool | None = None
    profile_id: uuid.UUID | None = None
    notes: str | None = None


# ---------------------------------------------------------------- dati delle prove
class RepeatabilityData(Schema):
    """Carico = somma dei nominali delle masse scelte (nell'unità dello strumento); `load` solo senza masse."""
    mass_ids: list[uuid.UUID] = []
    load: Decimal | None = Field(None, gt=0)
    indications: list[Decimal] = Field(min_length=2)

    @model_validator(mode="after")
    def _load_or_masses(self):  # noqa: ANN202
        if not self.mass_ids and self.load is None:
            raise ValueError("Ripetibilità: selezionare le masse del carico")
        return self


class EccentricityData(Schema):
    """Scostamenti rispetto al nominale del carico; `center` resta solo per compatibilità."""
    mass_ids: list[uuid.UUID] = []
    load: Decimal | None = Field(None, gt=0)
    center: Decimal | None = None
    positions: dict[str, Decimal] = Field(min_length=1)

    @model_validator(mode="after")
    def _load_or_masses(self):  # noqa: ANN202
        if not self.mass_ids and self.load is None:
            raise ValueError("Eccentricità: selezionare le masse del carico")
        return self


class IndicationData(Schema):
    mass_ids: list[uuid.UUID] = Field(min_length=1)
    indication: Decimal
    zero_indication: Decimal | None = None


class CalibrationTestsPayload(VersionedUpdate):
    repeatability: list[RepeatabilityData] = []
    eccentricity: EccentricityData | None = None
    indication: list[IndicationData] = Field(min_length=1)


class ReadingRead(Schema):
    sequence: int
    position: str | None
    indication: Decimal
    zero_indication: Decimal | None
    mass_ids: list[uuid.UUID] = []


class TestRead(Schema):
    id: uuid.UUID
    test_type: str
    sequence: int
    load: Decimal | None
    readings: list[ReadingRead]


class CalibrationRead(EntityRead):
    number: str
    instrument_id: uuid.UUID
    technician_id: uuid.UUID
    intervention_id: uuid.UUID | None
    profile_id: uuid.UUID
    calibration_date: date
    place: str
    temperature_start: Decimal | None
    temperature_end: Decimal | None
    humidity: Decimal | None
    pressure_hpa: Decimal | None
    adjustment_performed: bool
    status: str
    overall_passed: bool | None
    engine_version: str | None
    calculated_at: datetime | None
    reviewed_by: str | None
    reviewed_at: datetime | None
    approved_by: str | None
    approved_at: datetime | None
    notes: str | None
    results: dict | None = None
    profile_snapshot: dict | None = None
    instrument_snapshot: dict | None = None
    tests: list[TestRead] = []


class CalibrationSummary(EntityRead):
    number: str
    instrument_id: uuid.UUID
    calibration_date: date
    status: str
    overall_passed: bool | None


class WorkflowAction(VersionedUpdate):
    comment: str | None = None


class ReopenAction(VersionedUpdate):
    reason: str = Field(min_length=5)


# ---------------------------------------------------------------- rapporti
class ReportRead(EntityRead):
    calibration_id: uuid.UUID
    number: str
    revision: int
    status: str
    template_id: uuid.UUID
    attachment_id: uuid.UUID
    sha256: str
    signed: bool
    signed_by: str | None
    signed_at: datetime | None
    issued_by: str
    issued_at: datetime
    revision_reason: str | None
    supersedes_id: uuid.UUID | None
    revoked_reason: str | None


class IssueReportRequest(Schema):
    template_code: str = "DEFAULT"
    sign: bool = True
    revision_reason: str | None = None


class RevokeReportRequest(VersionedUpdate):
    reason: str = Field(min_length=5)


class TemplateIn(Schema):
    code: str
    name: str
    content_html: str


class TemplateRead(EntityRead):
    code: str
    revision: int
    name: str
    content_html: str
    is_active: bool
