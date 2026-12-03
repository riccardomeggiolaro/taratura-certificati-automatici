import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from app.api.crud_router import build_crud_router
from app.api.deps import CurrentUser, calibration_service, crud_service, report_service, require
from app.application.schemas import calibration as s
from app.application.schemas.common import VersionedUpdate
from app.application.services.calibrations import CalibrationService
from app.application.services.reports import ReportService
from app.core.permissions import P
from app.infrastructure.db.models import CalculationProfileRecord


class _ProfileCrud:
    """Adatta CrudService per serializzare i parametri validati del profilo."""

    def __init__(self, inner) -> None:  # noqa: ANN001
        self.inner = inner

    def __getattr__(self, item):  # noqa: ANN001, ANN204
        return getattr(self.inner, item)

    def create(self, data: s.ProfileIn):
        obj = CalculationProfileRecord(code=data.code, name=data.name, is_default=data.is_default,
                                       is_active=data.is_active, parameters=data.parameters.model_dump(mode="json"))
        return self.inner._guard(lambda: self.inner.repo.add(obj))

    def update(self, id_, data: s.ProfileUpdate):  # noqa: ANN001
        payload = data.model_dump(exclude_unset=True, mode="json")
        version = payload.pop("version")
        return self.inner.repo.update(self.inner.repo.get(id_), payload, version)


def profile_service(inner=Depends(crud_service(CalculationProfileRecord))) -> _ProfileCrud:  # noqa: ANN001, B008
    inner.repo.search_column = None
    return _ProfileCrud(inner)


profiles = build_crud_router(prefix="/calculation-profiles", tag="Profili di calcolo", service=profile_service,
                             read=s.ProfileRead, create=s.ProfileIn, update=s.ProfileUpdate,
                             perm_read=P.CALIBRATIONS_READ, perm_write=P.PROFILES_MANAGE)

calibrations = build_crud_router(prefix="/calibrations", tag="Tarature", service=calibration_service,
                                 read=s.CalibrationRead, create=s.CalibrationCreate, update=s.CalibrationUpdate,
                                 perm_read=P.CALIBRATIONS_READ, perm_write=P.CALIBRATIONS_WRITE,
                                 filters=("instrument_id", "technician_id", "intervention_id", "status"))
CalSvc = Annotated[CalibrationService, Depends(calibration_service)]
RepSvc = Annotated[ReportService, Depends(report_service)]


@calibrations.put("/{cal_id}/tests", response_model=s.CalibrationRead,
                  summary="Inserisce/sostituisce i dati delle prove (ripetibilità, eccentricità, indicazione)",
                  dependencies=[Depends(require(P.CALIBRATIONS_WRITE))])
def set_tests(cal_id: uuid.UUID, body: s.CalibrationTestsPayload, svc: CalSvc):
    return svc.set_tests(cal_id, body)


@calibrations.post("/{cal_id}/calculate", response_model=s.CalibrationRead,
                   summary="Esegue il calcolo con il profilo associato",
                   dependencies=[Depends(require(P.CALIBRATIONS_WRITE))])
def calculate(cal_id: uuid.UUID, body: VersionedUpdate, svc: CalSvc):
    return svc.calculate(cal_id, body.version)


@calibrations.post("/{cal_id}/review", response_model=s.CalibrationRead,
                   dependencies=[Depends(require(P.CALIBRATIONS_REVIEW))])
def review(cal_id: uuid.UUID, body: s.WorkflowAction, svc: CalSvc):
    return svc.review(cal_id, body.version)


@calibrations.post("/{cal_id}/approve", response_model=s.CalibrationRead,
                   dependencies=[Depends(require(P.CALIBRATIONS_APPROVE))])
def approve(cal_id: uuid.UUID, body: s.WorkflowAction, svc: CalSvc):
    return svc.approve(cal_id, body.version)


@calibrations.post("/{cal_id}/reopen", response_model=s.CalibrationRead,
                   summary="Riapre una taratura (motivazione obbligatoria, tracciata nell'audit)",
                   dependencies=[Depends(require(P.CALIBRATIONS_APPROVE))])
def reopen(cal_id: uuid.UUID, body: s.ReopenAction, svc: CalSvc):
    return svc.reopen(cal_id, body.version, body.reason)


@calibrations.get("/{cal_id}/preview", response_class=HTMLResponse,
                  dependencies=[Depends(require(P.CALIBRATIONS_READ))])
def preview(cal_id: uuid.UUID, svc: RepSvc, template_code: str = "DEFAULT"):
    return svc.preview_html(cal_id, template_code)


@calibrations.post("/{cal_id}/report", response_model=s.ReportRead, status_code=201,
                   summary="Emette (o revisiona) il certificato PDF",
                   dependencies=[Depends(require(P.REPORTS_ISSUE))])
def issue_report(cal_id: uuid.UUID, body: s.IssueReportRequest, svc: RepSvc, user: CurrentUser):
    return svc.issue(cal_id, body, can_sign=P.REPORTS_SIGN in user.permission_codes)


router = APIRouter()
router.include_router(profiles)
router.include_router(calibrations)
