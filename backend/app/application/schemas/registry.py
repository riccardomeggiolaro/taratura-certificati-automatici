"""DTO anagrafiche: clienti, strumenti, masse campione, tecnici, interventi."""
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import EmailStr, Field, model_validator

from .common import EntityRead, Schema, VersionedUpdate

# ------------------------------------------------------------------ clienti
SiteType = Literal["L", "S"]


class CustomerSiteIn(Schema):
    code: str | None = Field(None, max_length=30)
    site_type: SiteType | None = None
    name: str = Field(max_length=255)
    address: str | None = None
    city: str | None = None
    province: str | None = Field(None, max_length=20)
    zip_code: str | None = None
    country: str = "IT"
    vat_number: str | None = Field(None, max_length=50)
    phone: str | None = Field(None, max_length=100)
    fax: str | None = Field(None, max_length=50)
    email: str | None = Field(None, max_length=255)
    manager: str | None = Field(None, max_length=150)
    notes: str | None = None
    is_main: bool = False


class CustomerSiteCreate(CustomerSiteIn):
    customer_id: uuid.UUID


class CustomerSiteUpdate(VersionedUpdate):
    site_type: SiteType | None = None
    name: str | None = Field(None, max_length=255)
    address: str | None = None
    city: str | None = None
    province: str | None = Field(None, max_length=20)
    zip_code: str | None = None
    vat_number: str | None = Field(None, max_length=50)
    phone: str | None = Field(None, max_length=100)
    fax: str | None = Field(None, max_length=50)
    email: str | None = Field(None, max_length=255)
    manager: str | None = Field(None, max_length=150)
    notes: str | None = None
    is_main: bool | None = None


class CustomerSiteRead(CustomerSiteIn, EntityRead):
    customer_id: uuid.UUID
    customer_code: str | None = None
    customer_name: str | None = None


class CustomerContactIn(Schema):
    full_name: str
    site_id: uuid.UUID | None = None
    job_title: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    receives_notifications: bool = True


class CustomerContactRead(CustomerContactIn, EntityRead):
    customer_id: uuid.UUID
    email: str | None = None


class CustomerBase(Schema):
    code: str = Field(max_length=30)
    business_name: str = Field(max_length=255)
    vat_number: str | None = Field(None, max_length=50)
    website: str | None = Field(None, max_length=255)
    tax_code: str | None = None
    email: EmailStr | None = None
    pec: EmailStr | None = None
    phone: str | None = None
    notes: str | None = None
    is_active: bool = True
    custom_fields: dict = {}


class CustomerCreate(CustomerBase):
    sites: list[CustomerSiteIn] = []
    contacts: list[CustomerContactIn] = []


class CustomerUpdate(VersionedUpdate):
    business_name: str | None = None
    vat_number: str | None = Field(None, max_length=50)
    website: str | None = Field(None, max_length=255)
    tax_code: str | None = None
    email: EmailStr | None = None
    pec: EmailStr | None = None
    phone: str | None = None
    notes: str | None = None
    is_active: bool | None = None
    custom_fields: dict | None = None


class CustomerRead(CustomerBase, EntityRead):
    email: str | None = None
    pec: str | None = None
    sites: list[CustomerSiteRead] = []
    contacts: list[CustomerContactRead] = []


# ------------------------------------------------------------------ strumenti
AccuracyClass = Literal["I", "II", "III", "IIII"]


class InstrumentBase(Schema):
    customer_id: uuid.UUID | None = None  # ricavato dalla sede se omesso
    site_id: uuid.UUID | None = None
    internal_code: str | None = None  # matricola utilizzatore
    serial_number: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    description: str | None = Field(None, max_length=255)  # "Tipo"
    instrument_type: str = "NAWI"
    unit: str = "kg"
    max_capacity: Decimal = Field(gt=0)
    min_capacity: Decimal | None = None
    division_d: Decimal = Field(gt=0)
    verification_e: Decimal | None = None
    accuracy_class: AccuracyClass | None = None
    ranges: list[dict] = []
    location: str | None = None
    calibration_interval_months: int = Field(12, ge=1, le=120)
    last_calibration_date: date | None = None
    next_calibration_date: date | None = None
    status: Literal["active", "out_of_service", "retired"] = "active"
    notes: str | None = None
    custom_fields: dict = {}


class InstrumentCreate(InstrumentBase):
    pass


class InstrumentUpdate(VersionedUpdate):
    site_id: uuid.UUID | None = None
    internal_code: str | None = None
    serial_number: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    description: str | None = Field(None, max_length=255)
    unit: str | None = None
    max_capacity: Decimal | None = Field(None, gt=0)
    min_capacity: Decimal | None = None
    division_d: Decimal | None = Field(None, gt=0)
    verification_e: Decimal | None = None
    accuracy_class: AccuracyClass | None = None
    ranges: list[dict] | None = None
    location: str | None = None
    calibration_interval_months: int | None = Field(None, ge=1, le=120)
    next_calibration_date: date | None = None
    status: Literal["active", "out_of_service", "retired"] | None = None
    notes: str | None = None
    custom_fields: dict | None = None


class InstrumentRead(InstrumentBase, EntityRead):
    customer_id: uuid.UUID
    customer_name: str | None = None
    site_code: str | None = None
    site_name: str | None = None



# ------------------------------------------------------------------ masse campione
MassClass = Literal["E1", "E2", "F1", "F2", "M1", "M12", "M2", "M23", "M3"]


class MassCertificateIn(Schema):
    certificate_number: str
    certificate_type: str | None = None  # Certificato LAT | Rapporto interno
    issuer: str
    accreditation_number: str | None = None
    issue_date: date
    expiry_date: date
    conventional_mass_correction: Decimal = Decimal(0)
    expanded_uncertainty: Decimal = Field(ge=0)
    coverage_factor: Decimal = Field(Decimal(2), gt=0)
    attachment_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _dates(self):
        if self.expiry_date <= self.issue_date:
            raise ValueError("La scadenza deve essere successiva all'emissione")
        return self


class MassCertificateRead(MassCertificateIn, EntityRead):
    mass_id: uuid.UUID
    is_current: bool


class ReferenceMassBase(Schema):
    code: str
    serial_number: str | None = None
    set_code: str | None = None
    nominal_value: Decimal = Field(gt=0)
    unit: str = "kg"
    accuracy_class: MassClass | None = None
    material: str | None = None
    density_kg_m3: Decimal | None = None
    status: Literal["active", "in_calibration", "out_of_service", "retired"] = "active"
    notes: str | None = None


class ReferenceMassCreate(ReferenceMassBase):
    certificate: MassCertificateIn | None = None


class ReferenceMassUpdate(VersionedUpdate):
    serial_number: str | None = None
    accuracy_class: MassClass | None = None
    set_code: str | None = None
    material: str | None = None
    density_kg_m3: Decimal | None = None
    status: Literal["active", "in_calibration", "out_of_service", "retired"] | None = None
    notes: str | None = None


class ReferenceMassRead(ReferenceMassBase, EntityRead):
    certificates: list[MassCertificateRead] = []


# ------------------------------------------------------------------ tecnici
class QualificationIn(Schema):
    kind: Literal["competence", "qualification", "training"]
    name: str
    level: str | None = None
    issuer: str | None = None
    issued_on: date | None = None
    expires_on: date | None = None
    notes: str | None = None
    attachment_id: uuid.UUID | None = None


class QualificationRead(QualificationIn, EntityRead):
    technician_id: uuid.UUID


class AuthorizationIn(Schema):
    activity: Literal["calibrate", "review", "approve", "sign"]
    instrument_type: str | None = None
    accuracy_classes: str | None = None
    max_capacity_limit: Decimal | None = None
    unit: str | None = None
    authorized_by: str
    valid_from: date
    valid_to: date | None = None


class AuthorizationRead(AuthorizationIn, EntityRead):
    technician_id: uuid.UUID
    revoked: bool


class TechnicianBase(Schema):
    user_id: uuid.UUID | None = None
    employee_code: str | None = None
    first_name: str
    last_name: str
    email: EmailStr | None = None
    phone: str | None = None
    is_active: bool = True


class TechnicianCreate(TechnicianBase):
    pass


class TechnicianUpdate(VersionedUpdate):
    user_id: uuid.UUID | None = None
    email: EmailStr | None = None
    phone: str | None = None
    is_active: bool | None = None


class TechnicianRead(TechnicianBase, EntityRead):
    email: str | None = None
    qualifications: list[QualificationRead] = []
    authorizations: list[AuthorizationRead] = []


# ------------------------------------------------------------------ interventi
class InterventionCreate(Schema):
    customer_id: uuid.UUID
    site_id: uuid.UUID | None = None
    technician_id: uuid.UUID | None = None
    planned_date: date
    planned_duration_hours: int | None = None
    description: str | None = None
    checklist_template_id: uuid.UUID | None = None


class InterventionUpdate(VersionedUpdate):
    technician_id: uuid.UUID | None = None
    planned_date: date | None = None
    planned_duration_hours: int | None = None
    description: str | None = None
    activity_report: str | None = None


class ChecklistItemRead(EntityRead):
    position: int
    label: str
    required: bool
    checked: bool
    note: str | None = None
    checked_by: str | None = None
    checked_at: datetime | None = None


class ChecklistItemUpdate(VersionedUpdate):
    checked: bool
    note: str | None = None


class InterventionRead(EntityRead):
    number: str
    customer_id: uuid.UUID
    site_id: uuid.UUID | None
    technician_id: uuid.UUID | None
    planned_date: date
    planned_duration_hours: int | None
    status: str
    description: str | None
    activity_report: str | None
    started_at: datetime | None
    completed_at: datetime | None
    checklist: list[ChecklistItemRead] = []
    customer_name: str | None = None
    technician_name: str | None = None



class ChecklistTemplateIn(Schema):
    code: str
    name: str
    items: list[dict]
    is_active: bool = True


class ChecklistTemplateRead(ChecklistTemplateIn, EntityRead):
    pass
