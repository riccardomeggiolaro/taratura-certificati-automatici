"""Anagrafiche: clienti, strumenti, masse campione, tecnici, interventi, checklist."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select

from app.api.crud_router import build_crud_router
from app.api.deps import (
    DbSession,
    crud_service,
    customer_service,
    instrument_service,
    intervention_service,
    mass_service,
    require,
    site_service,
    technician_service,
)
from app.application.schemas import registry as s
from app.application.schemas.calibration import CalibrationSummary
from app.application.schemas.common import VersionedUpdate
from app.application.services.registry import (
    CustomerService,
    InterventionService,
    ReferenceMassService,
    TechnicianService,
)
from app.core.permissions import P
from app.infrastructure.db.models import Calibration, ChecklistTemplate, Instrument, Intervention

router = APIRouter()

# ------------------------------------------------------------------ clienti
customers = build_crud_router(prefix="/customers", tag="Clienti", service=customer_service, read=s.CustomerRead,
                              create=s.CustomerCreate, update=s.CustomerUpdate, perm_read=P.CUSTOMERS_READ,
                              perm_write=P.CUSTOMERS_WRITE, filters=("is_active",))
CustomerSvc = Annotated[CustomerService, Depends(customer_service)]


@customers.post("/{customer_id}/sites", response_model=s.CustomerSiteRead, status_code=201,
                dependencies=[Depends(require(P.CUSTOMERS_WRITE))])
def add_site(customer_id: uuid.UUID, body: s.CustomerSiteIn, svc: CustomerSvc):
    return svc.add_site(customer_id, body)


@customers.post("/{customer_id}/contacts", response_model=s.CustomerContactRead, status_code=201,
                dependencies=[Depends(require(P.CUSTOMERS_WRITE))])
def add_contact(customer_id: uuid.UUID, body: s.CustomerContactIn, svc: CustomerSvc):
    return svc.add_contact(customer_id, body)


@customers.get("/{customer_id}/history", summary="Storico interventi e tarature del cliente",
               dependencies=[Depends(require(P.CUSTOMERS_READ))])
def customer_history(customer_id: uuid.UUID, db: DbSession):
    interventions = db.scalars(select(Intervention).where(Intervention.customer_id == customer_id,
                                                          Intervention.deleted_at.is_(None))
                               .order_by(Intervention.planned_date.desc())).all()
    cals = db.scalars(select(Calibration).join(Instrument).where(Instrument.customer_id == customer_id,
                                                                 Calibration.deleted_at.is_(None))
                      .order_by(Calibration.calibration_date.desc())).all()
    return {"interventions": [s.InterventionRead.model_validate(i) for i in interventions],
            "calibrations": [CalibrationSummary.model_validate(c) for c in cals]}


# ------------------------------------------------------------------ sedi
sites = build_crud_router(prefix="/customer-sites", tag="Sedi", service=site_service, read=s.CustomerSiteRead,
                          create=s.CustomerSiteCreate, update=s.CustomerSiteUpdate, perm_read=P.CUSTOMERS_READ,
                          perm_write=P.CUSTOMERS_WRITE, filters=("customer_id", "site_type"), summary_name="sedi")


# ------------------------------------------------------------------ strumenti
instruments = build_crud_router(prefix="/instruments", tag="Strumenti", service=instrument_service,
                                read=s.InstrumentRead, create=s.InstrumentCreate, update=s.InstrumentUpdate,
                                perm_read=P.INSTRUMENTS_READ, perm_write=P.INSTRUMENTS_WRITE,
                                filters=("customer_id", "site_id", "status", "accuracy_class"))


@instruments.get("/{instrument_id}/calibrations", response_model=list[CalibrationSummary],
                 dependencies=[Depends(require(P.INSTRUMENTS_READ))])
def instrument_calibrations(instrument_id: uuid.UUID, db: DbSession):
    return db.scalars(select(Calibration).where(Calibration.instrument_id == instrument_id,
                                                Calibration.deleted_at.is_(None))
                      .order_by(Calibration.calibration_date.desc())).all()


# ------------------------------------------------------------------ masse campione
masses = build_crud_router(prefix="/reference-masses", tag="Masse campione", service=mass_service,
                           read=s.ReferenceMassRead, create=s.ReferenceMassCreate, update=s.ReferenceMassUpdate,
                           perm_read=P.MASSES_READ, perm_write=P.MASSES_WRITE,
                           filters=("set_code", "accuracy_class", "status"))
MassSvc = Annotated[ReferenceMassService, Depends(mass_service)]


@masses.post("/{mass_id}/certificates", response_model=s.MassCertificateRead, status_code=201,
             summary="Registra un nuovo certificato (il precedente resta nello storico)",
             dependencies=[Depends(require(P.MASSES_WRITE))])
def add_certificate(mass_id: uuid.UUID, body: s.MassCertificateIn, svc: MassSvc):
    return svc.add_certificate(mass_id, body)


# ------------------------------------------------------------------ tecnici
technicians = build_crud_router(prefix="/technicians", tag="Tecnici", service=technician_service,
                                read=s.TechnicianRead, create=s.TechnicianCreate, update=s.TechnicianUpdate,
                                perm_read=P.TECHNICIANS_READ, perm_write=P.TECHNICIANS_WRITE,
                                filters=("is_active",))
TechSvc = Annotated[TechnicianService, Depends(technician_service)]


@technicians.post("/{technician_id}/qualifications", response_model=s.QualificationRead, status_code=201,
                  dependencies=[Depends(require(P.TECHNICIANS_WRITE))])
def add_qualification(technician_id: uuid.UUID, body: s.QualificationIn, svc: TechSvc):
    return svc.add_qualification(technician_id, body)


@technicians.post("/{technician_id}/authorizations", response_model=s.AuthorizationRead, status_code=201,
                  dependencies=[Depends(require(P.TECHNICIANS_WRITE))])
def add_authorization(technician_id: uuid.UUID, body: s.AuthorizationIn, svc: TechSvc):
    return svc.add_authorization(technician_id, body)


@technicians.get("/{technician_id}/activity", response_model=list[CalibrationSummary],
                 summary="Storico attività del tecnico", dependencies=[Depends(require(P.TECHNICIANS_READ))])
def technician_activity(technician_id: uuid.UUID, db: DbSession):
    return db.scalars(select(Calibration).where(Calibration.technician_id == technician_id)
                      .order_by(Calibration.calibration_date.desc()).limit(500)).all()


# ------------------------------------------------------------------ interventi
interventions = build_crud_router(prefix="/interventions", tag="Interventi", service=intervention_service,
                                  read=s.InterventionRead, create=s.InterventionCreate, update=s.InterventionUpdate,
                                  perm_read=P.INTERVENTIONS_READ, perm_write=P.INTERVENTIONS_PLAN,
                                  filters=("customer_id", "technician_id", "status"))
IntSvc = Annotated[InterventionService, Depends(intervention_service)]


@interventions.post("/{intervention_id}/{action}", response_model=s.InterventionRead,
                    summary="Cambio stato: start | complete | cancel",
                    dependencies=[Depends(require(P.INTERVENTIONS_WRITE))])
def intervention_action(intervention_id: uuid.UUID, action: str, body: VersionedUpdate, svc: IntSvc):
    target = {"start": "in_progress", "complete": "completed", "cancel": "cancelled"}.get(action)
    if target is None:
        from app.domain.common.errors import NotFoundError

        raise NotFoundError(f"Azione sconosciuta: {action}")
    return svc.transition(intervention_id, target, body.version)


@interventions.patch("/{intervention_id}/checklist/{item_id}", response_model=s.ChecklistItemRead,
                     dependencies=[Depends(require(P.INTERVENTIONS_WRITE))])
def check_item(intervention_id: uuid.UUID, item_id: uuid.UUID, body: s.ChecklistItemUpdate, svc: IntSvc):
    return svc.check_item(intervention_id, item_id, body.checked, body.note, body.version)


checklists = build_crud_router(prefix="/checklist-templates", tag="Interventi", service=crud_service(ChecklistTemplate),
                               read=s.ChecklistTemplateRead, create=s.ChecklistTemplateIn,
                               update=type("ChecklistTemplateUpdate", (s.ChecklistTemplateIn, VersionedUpdate), {}),
                               perm_read=P.INTERVENTIONS_READ, perm_write=P.INTERVENTIONS_PLAN,
                               summary_name="modelli checklist")

for r in (customers, sites, instruments, masses, technicians, interventions, checklists):
    router.include_router(r)

_ = status  # noqa: F841
