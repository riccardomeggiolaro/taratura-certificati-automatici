"""Servizi anagrafiche: clienti, masse campione, tecnici, interventi."""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import select, update

from app.application.schemas.registry import (
    AuthorizationIn,
    CustomerContactIn,
    CustomerCreate,
    CustomerSiteCreate,
    CustomerSiteIn,
    InstrumentCreate,
    InterventionCreate,
    MassCertificateIn,
    QualificationIn,
    ReferenceMassCreate,
)
from app.core.context import get_context
from app.domain.common.errors import BusinessRuleError, NotFoundError
from app.infrastructure.db.models import (
    ChecklistTemplate,
    Customer,
    CustomerContact,
    CustomerSite,
    Instrument,
    Intervention,
    InterventionChecklistItem,
    ReferenceMass,
    ReferenceMassCertificate,
    Technician,
    TechnicianAuthorization,
    TechnicianQualification,
)
from app.infrastructure.repositories.sequences import SequenceRepository

from .crud import CrudService

_TO_KG = {"mg": Decimal("0.000001"), "g": Decimal("0.001"), "kg": Decimal(1), "t": Decimal(1000)}


class CustomerService(CrudService[Customer]):
    def create(self, data: CustomerCreate) -> Customer:
        payload = data.model_dump(exclude={"sites", "contacts"})
        customer = Customer(**payload)
        customer.sites = [CustomerSite(**s.model_dump()) for s in data.sites]
        customer.contacts = [CustomerContact(**c.model_dump()) for c in data.contacts]
        return self._guard(lambda: self.repo.add(customer))

    def add_site(self, customer_id: uuid.UUID, data: CustomerSiteIn) -> CustomerSite:
        customer = self.repo.get(customer_id)
        site = CustomerSite(customer_id=customer.id, **data.model_dump())
        self.repo.session.add(site)
        self.repo.session.flush()
        return site

    def add_contact(self, customer_id: uuid.UUID, data: CustomerContactIn) -> CustomerContact:
        customer = self.repo.get(customer_id)
        contact = CustomerContact(customer_id=customer.id, **data.model_dump())
        self.repo.session.add(contact)
        self.repo.session.flush()
        return contact


class CustomerSiteService(CrudService[CustomerSite]):
    def create(self, data: CustomerSiteCreate) -> CustomerSite:
        payload = data.model_dump()
        if payload.get("site_type") == "L":
            payload["is_main"] = True
        return self._guard(lambda: self.repo.add(CustomerSite(**payload)))


class InstrumentService(CrudService[Instrument]):
    """Lo strumento appartiene a una sede: il cliente viene ricavato dalla sede."""

    def _resolve_customer(self, payload: dict) -> None:
        site_id = payload.get("site_id")
        if site_id:
            site = self.repo.session.get(CustomerSite, site_id)
            if site is None or site.deleted_at is not None:
                raise NotFoundError("Sede non trovata")
            if payload.get("customer_id") and payload["customer_id"] != site.customer_id:
                raise BusinessRuleError("La sede indicata non appartiene al cliente")
            payload["customer_id"] = site.customer_id
        if not payload.get("customer_id"):
            raise BusinessRuleError("Indicare la sede (o il cliente) dello strumento")

    @staticmethod
    def _single_division(payload: dict) -> None:
        # divisione unica: e coincide con d (il motore usa d quando e è assente)
        if "division_d" in payload or "verification_e" in payload:
            payload["verification_e"] = None

    def create(self, data: InstrumentCreate) -> Instrument:
        payload = data.model_dump()
        self._single_division(payload)
        self._resolve_customer(payload)
        return self._guard(lambda: self.repo.add(Instrument(**payload)))

    def update(self, id_: uuid.UUID, data):  # noqa: ANN001
        obj = self.repo.get(id_)
        payload = data.model_dump(exclude_unset=True)
        version = payload.pop("version", None)
        self._single_division(payload)
        if payload.get("site_id"):
            payload["customer_id"] = None
            self._resolve_customer(payload)
        return self._guard(lambda: self.repo.update(obj, payload, version))


class ReferenceMassService(CrudService[ReferenceMass]):
    def create(self, data: ReferenceMassCreate) -> ReferenceMass:
        mass = ReferenceMass(**data.model_dump(exclude={"certificate"}))
        self._guard(lambda: self.repo.add(mass))
        if data.certificate:
            self.add_certificate(mass.id, data.certificate)
        return mass

    def add_certificate(self, mass_id: uuid.UUID, data: MassCertificateIn) -> ReferenceMassCertificate:
        """Il nuovo certificato diventa corrente; i precedenti restano nello storico."""
        mass = self.repo.get(mass_id)
        s = self.repo.session
        s.execute(
            update(ReferenceMassCertificate)
            .where(ReferenceMassCertificate.mass_id == mass.id, ReferenceMassCertificate.is_current.is_(True))
            .values(is_current=False, version=ReferenceMassCertificate.version + 1)
        )
        cert = ReferenceMassCertificate(mass_id=mass.id, is_current=True, **data.model_dump())
        s.add(cert)
        s.flush()
        s.expire(mass, ["certificates"])
        return cert

    def certificate_valid_on(self, mass_id: uuid.UUID, on: date) -> ReferenceMassCertificate:
        """Certificato in vigore alla data (tracciabilità: non necessariamente l'attuale)."""
        cert = self.repo.session.scalar(
            select(ReferenceMassCertificate)
            .where(ReferenceMassCertificate.mass_id == mass_id,
                   ReferenceMassCertificate.deleted_at.is_(None),
                   ReferenceMassCertificate.issue_date <= on,
                   ReferenceMassCertificate.expiry_date >= on)
            .order_by(ReferenceMassCertificate.issue_date.desc())
            .limit(1)
        )
        if cert is None:
            mass = self.repo.session.get(ReferenceMass, mass_id)
            code = mass.code if mass else mass_id
            raise BusinessRuleError(f"La massa {code} non ha un certificato valido al {on:%d/%m/%Y}",
                                    code="mass_certificate_invalid")
        return cert


class TechnicianService(CrudService[Technician]):
    def add_qualification(self, technician_id: uuid.UUID, data: QualificationIn) -> TechnicianQualification:
        tech = self.repo.get(technician_id)
        q = TechnicianQualification(technician_id=tech.id, **data.model_dump())
        self.repo.session.add(q)
        self.repo.session.flush()
        self.repo.session.expire(tech, ["qualifications"])
        return q

    def add_authorization(self, technician_id: uuid.UUID, data: AuthorizationIn) -> TechnicianAuthorization:
        tech = self.repo.get(technician_id)
        # la portata massima autorizzata è sempre espressa in kg
        a = TechnicianAuthorization(technician_id=tech.id, revoked=False, **{**data.model_dump(), "unit": "kg"})
        self.repo.session.add(a)
        self.repo.session.flush()
        self.repo.session.expire(tech, ["authorizations"])
        return a

    @staticmethod
    def is_authorized(tech: Technician, activity: str, on: date, accuracy_class: str | None = None,
                      instrument_type: str | None = None, max_capacity=None) -> bool:  # noqa: ANN001
        for a in tech.authorizations:
            if a.revoked or a.deleted_at or a.activity != activity:
                continue
            if a.valid_from > on or (a.valid_to and a.valid_to < on):
                continue
            if a.instrument_type and instrument_type and a.instrument_type != instrument_type:
                continue
            if a.accuracy_classes and accuracy_class and accuracy_class not in a.accuracy_classes.split(","):
                continue
            # max_capacity in kg; limiti storici con altra unità vengono convertiti
            limit = a.max_capacity_limit
            if limit is not None and a.unit and a.unit != "kg":
                limit = limit * _TO_KG.get(a.unit, 1)
            if limit is not None and max_capacity is not None and max_capacity > limit:
                continue
            return True
        return False


_TRANSITIONS = {
    "planned": {"in_progress", "cancelled"},
    "in_progress": {"completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}


class InterventionService(CrudService[Intervention]):
    def create(self, data: InterventionCreate) -> Intervention:
        s = self.repo.session
        number = SequenceRepository(s).next_number("intervention", data.planned_date.year)
        obj = Intervention(number=number, status="planned",
                           **data.model_dump(exclude={"checklist_template_id"}))
        if data.checklist_template_id:
            tpl = s.get(ChecklistTemplate, data.checklist_template_id)
            if tpl is None:
                raise NotFoundError("Checklist template non trovato")
            obj.checklist = [
                InterventionChecklistItem(position=i, label=it["label"], required=bool(it.get("required")))
                for i, it in enumerate(tpl.items)
            ]
        return self._guard(lambda: self.repo.add(obj))

    def transition(self, id_: uuid.UUID, target: str, version: int) -> Intervention:
        obj = self.repo.get(id_)
        if target not in _TRANSITIONS.get(obj.status, set()):
            raise BusinessRuleError(f"Transizione non consentita: {obj.status} → {target}")
        changes: dict = {"status": target}
        now = datetime.now(UTC)
        if target == "in_progress":
            if obj.technician_id is None:
                raise BusinessRuleError("Assegnare un tecnico prima di avviare l'intervento")
            changes["started_at"] = now
        if target == "completed":
            missing = [c.label for c in obj.checklist if c.required and not c.checked and not c.deleted_at]
            if missing:
                raise BusinessRuleError("Checklist incompleta: " + "; ".join(missing))
            changes["completed_at"] = now
        return self.repo.update(obj, changes, version)

    def check_item(self, intervention_id: uuid.UUID, item_id: uuid.UUID, checked: bool, note: str | None,
                   version: int) -> InterventionChecklistItem:
        obj = self.repo.get(intervention_id)
        if obj.status in ("completed", "cancelled"):
            raise BusinessRuleError("Intervento chiuso: checklist non modificabile")
        item = next((c for c in obj.checklist if c.id == item_id), None)
        if item is None:
            raise NotFoundError("Voce checklist non trovata")
        self.repo._check_version(item, version)
        item.checked, item.note = checked, note
        item.checked_by = get_context().username if checked else None
        item.checked_at = datetime.now(UTC) if checked else None
        self.repo._flush()
        return item
