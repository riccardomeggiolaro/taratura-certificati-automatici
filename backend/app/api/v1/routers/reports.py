import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func, select

from app.api.deps import DbSession, report_service, require
from app.application.schemas import calibration as s
from app.application.schemas.common import Page
from app.application.services.reports import ReportService
from app.core.permissions import P
from app.domain.common.errors import NotFoundError
from app.infrastructure.db.models import CalibrationReport, ReportTemplate

router = APIRouter(tags=["Certificati"])
RepSvc = Annotated[ReportService, Depends(report_service)]


@router.get("/reports", response_model=Page[s.ReportRead], dependencies=[Depends(require(P.REPORTS_READ))])
def list_reports(db: DbSession, number: str | None = None, status: str | None = None,
                 calibration_id: uuid.UUID | None = None, offset: int = Query(0, ge=0),
                 limit: int = Query(50, le=500)):
    stmt = select(CalibrationReport)
    if number:
        stmt = stmt.where(CalibrationReport.number.ilike(f"%{number}%"))
    if status:
        stmt = stmt.where(CalibrationReport.status == status)
    if calibration_id:
        stmt = stmt.where(CalibrationReport.calibration_id == calibration_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(CalibrationReport.issued_at.desc()).offset(offset).limit(limit)).all()
    return Page(items=[s.ReportRead.model_validate(r) for r in rows], total=total, offset=offset, limit=limit)


@router.get("/reports/{report_id}", response_model=s.ReportRead, dependencies=[Depends(require(P.REPORTS_READ))])
def get_report(report_id: uuid.UUID, db: DbSession):
    rep = db.get(CalibrationReport, report_id)
    if rep is None:
        raise NotFoundError("Certificato non trovato")
    return rep


@router.get("/reports/{report_id}/pdf", response_class=Response, dependencies=[Depends(require(P.REPORTS_READ))],
            summary="Scarica il PDF (verifica integrità SHA-256)")
def download_pdf(report_id: uuid.UUID, svc: RepSvc):
    rep, data = svc.pdf(report_id)
    return Response(data, media_type="application/pdf", headers={
        "Content-Disposition": f'inline; filename="{rep.number}_rev{rep.revision}.pdf"',
        "X-Content-SHA256": rep.sha256})


@router.post("/reports/{report_id}/revoke", response_model=s.ReportRead,
             dependencies=[Depends(require(P.REPORTS_REVOKE))])
def revoke(report_id: uuid.UUID, body: s.RevokeReportRequest, svc: RepSvc):
    return svc.revoke(report_id, body.version, body.reason)


# ------------------------------------------------------------------ modelli
@router.get("/report-templates", response_model=list[s.TemplateRead], dependencies=[Depends(require(P.REPORTS_READ))])
def list_templates(db: DbSession):
    return db.scalars(select(ReportTemplate).order_by(ReportTemplate.code, ReportTemplate.revision.desc())).all()


@router.post("/report-templates", response_model=s.TemplateRead, status_code=201,
             summary="Crea una nuova revisione del modello", dependencies=[Depends(require(P.TEMPLATES_MANAGE))])
def save_template(body: s.TemplateIn, svc: RepSvc):
    return svc.save_template(body.code, body.name, body.content_html)


@router.get("/report-templates/default/source", dependencies=[Depends(require(P.TEMPLATES_MANAGE))])
def default_source(svc: RepSvc):
    return {"content_html": svc.active_template("DEFAULT").content_html}
