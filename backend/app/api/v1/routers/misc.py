"""Allegati, audit trail, dashboard, scadenzari, import, ricerca globale."""
import mimetypes
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select

from app.api.deps import DbSession, SettingsDep, file_storage, require
from app.application.schemas.common import Page
from app.application.schemas.identity import AuditEntry
from app.application.services.dashboard import DashboardService
from app.application.services.deadlines import DeadlineService
from app.application.services.imports import SCALEMAN_PRESETS, TARGETS, ImportService
from app.application.services.registry_import import COLUMNS, RegistryWorkbookImporter, RowError
from app.core.permissions import P
from app.domain.common.errors import BusinessRuleError, NotFoundError
from app.infrastructure.db.models import Attachment, AuditLog, Customer, ImportJob, Instrument
from app.infrastructure.repositories import search_fields as sf
from app.infrastructure.repositories.base import SqlRepository
from app.infrastructure.storage.files import LocalFileStorage

router = APIRouter()
Storage = Annotated[LocalFileStorage, Depends(file_storage)]

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf", "text/csv",
                 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                 "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
ENTITY_READ_PERM = {"customer": P.CUSTOMERS_READ, "instrument": P.INSTRUMENTS_READ, "reference_mass": P.MASSES_READ,
                    "technician": P.TECHNICIANS_READ, "intervention": P.INTERVENTIONS_READ,
                    "calibration": P.CALIBRATIONS_READ, "calibration_report": P.REPORTS_READ}


# ------------------------------------------------------------------ allegati
@router.post("/attachments", status_code=201, tags=["Allegati"],
             dependencies=[Depends(require(P.INTERVENTIONS_WRITE))])
async def upload(db: DbSession, storage: Storage, settings: SettingsDep, file: UploadFile = File(...),
                 entity_type: str = Form(...), entity_id: uuid.UUID = Form(...),
                 category: str = Form("document"), description: str | None = Form(None)):
    if entity_type not in ENTITY_READ_PERM or entity_type == "calibration_report":
        raise BusinessRuleError("Tipo entità non valido")
    ctype = file.content_type or mimetypes.guess_type(file.filename or "")[0] or "application/octet-stream"
    if ctype not in ALLOWED_TYPES:
        raise BusinessRuleError(f"Tipo file non ammesso: {ctype}")
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise BusinessRuleError("File troppo grande")
    key, sha = storage.save(data, file.filename or "file")
    att = Attachment(entity_type=entity_type, entity_id=entity_id, category=category, filename=file.filename or "file",
                     content_type=ctype, size_bytes=len(data), sha256=sha, storage_key=key, description=description)
    db.add(att)
    db.flush()
    return {"id": str(att.id), "sha256": sha, "filename": att.filename}


@router.get("/attachments", tags=["Allegati"])
def list_attachments(db: DbSession, entity_type: str, entity_id: uuid.UUID,
                     _=Depends(require(P.INTERVENTIONS_READ))):  # noqa: B008
    rows = db.scalars(select(Attachment).where(Attachment.entity_type == entity_type, Attachment.entity_id == entity_id,
                                               Attachment.deleted_at.is_(None)).order_by(Attachment.created_at)).all()
    return [{"id": str(a.id), "filename": a.filename, "category": a.category, "content_type": a.content_type,
             "size_bytes": a.size_bytes, "sha256": a.sha256, "created_at": a.created_at, "created_by": a.created_by}
            for a in rows]


@router.get("/attachments/{att_id}/content", tags=["Allegati"], response_class=Response,
            dependencies=[Depends(require(P.INTERVENTIONS_READ))])
def download(att_id: uuid.UUID, db: DbSession, storage: Storage):
    att = db.get(Attachment, att_id)
    if att is None or att.deleted_at:
        raise NotFoundError("Allegato non trovato")
    return Response(storage.read(att.storage_key), media_type=att.content_type,
                    headers={"Content-Disposition": f'inline; filename="{att.filename}"'})


# ------------------------------------------------------------------ audit trail
@router.get("/audit", response_model=Page[AuditEntry], tags=["Audit trail"],
            dependencies=[Depends(require(P.AUDIT_READ))])
def audit(db: DbSession, table_name: str | None = None, record_id: str | None = None, username: str | None = None,
          date_from: datetime | None = None, date_to: datetime | None = None,
          offset: int = Query(0, ge=0), limit: int = Query(100, le=1000)):
    stmt = select(AuditLog)
    if table_name:
        stmt = stmt.where(AuditLog.table_name == table_name)
    if record_id:
        stmt = stmt.where(AuditLog.record_id == record_id)
    if username:
        stmt = stmt.where(AuditLog.username == username)
    if date_from:
        stmt = stmt.where(AuditLog.occurred_at >= date_from)
    if date_to:
        stmt = stmt.where(AuditLog.occurred_at <= date_to)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(AuditLog.id.desc()).offset(offset).limit(limit)).all()
    return Page(items=[AuditEntry.model_validate(r) for r in rows], total=total, offset=offset, limit=limit)


# ------------------------------------------------------------------ dashboard / scadenze
@router.get("/dashboard", tags=["Dashboard"], dependencies=[Depends(require(P.CALIBRATIONS_READ))])
def dashboard(db: DbSession):
    return DashboardService(db).summary()


@router.get("/deadlines", tags=["Scadenzari"], dependencies=[Depends(require(P.INSTRUMENTS_READ))])
def deadlines(db: DbSession, days: int = Query(60, ge=1, le=730), kind: list[str] | None = Query(None)):
    return [d.dict() for d in DeadlineService(db).upcoming(days=days, kinds=set(kind) if kind else None)]


# ------------------------------------------------------------------ import
@router.get("/imports/presets", tags=["Import"], dependencies=[Depends(require(P.IMPORT_RUN))])
def import_presets():
    return {"targets": list(TARGETS), "scaleman": SCALEMAN_PRESETS}


@router.post("/imports", tags=["Import"], status_code=201, dependencies=[Depends(require(P.IMPORT_RUN))],
             summary="Import Excel/CSV/SCALEMAN. dry_run=true valida senza scrivere")
async def run_import(db: DbSession, file: UploadFile = File(...), target: str = Form(...),
                     source: str = Form("excel"), mapping: str | None = Form(None, description="JSON {campo: colonna}"),
                     dry_run: bool = Form(True)):
    import json

    data = await file.read()
    job = ImportService(db).run(data=data, filename=file.filename or "import", source=source, target=target,
                                mapping=json.loads(mapping) if mapping else None, dry_run=dry_run)
    return {"id": str(job.id), "status": job.status, "rows_total": job.rows_total, "rows_ok": job.rows_ok,
            "rows_error": job.rows_error, "errors": job.errors}


@router.post("/imports/anagrafiche", tags=["Import"], status_code=201, dependencies=[Depends(require(P.IMPORT_RUN))],
             summary="Import file anagrafiche (fogli Clienti, Sedi, Strumenti, Masse). dry_run=true valida senza scrivere")
async def run_registry_import(db: DbSession, file: UploadFile = File(...), dry_run: bool = Form(True)):
    name = file.filename or "anagrafiche.xlsx"
    if not name.lower().endswith((".xlsx", ".xlsm")):
        raise BusinessRuleError("Caricare un file Excel (.xlsx)")
    try:
        job, outcome = RegistryWorkbookImporter(db).run(data=await file.read(), filename=name, dry_run=dry_run)
    except RowError as exc:
        raise BusinessRuleError(str(exc)) from exc
    return {"id": str(job.id), "status": job.status, "dry_run": dry_run, "rows_total": job.rows_total,
            "rows_ok": job.rows_ok, "rows_error": job.rows_error,
            "sheets": {k: v.as_dict() for k, v in outcome.sheets.items()}, "errors": job.errors}


@router.get("/imports/anagrafiche/template", tags=["Import"], dependencies=[Depends(require(P.IMPORT_RUN))],
            summary="Modello Excel vuoto del file anagrafiche")
def registry_import_template():
    import io

    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    wb.remove(wb.active)
    for sheet, cols in COLUMNS.items():
        ws = wb.create_sheet(sheet)
        ws.append(list(cols))
        for i, c in enumerate(cols, start=1):
            ws.cell(1, i).font = Font(bold=True)
            ws.column_dimensions[ws.cell(1, i).column_letter].width = max(12, len(c) + 4)
        ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="modello_anagrafiche.xlsx"'})


@router.get("/imports", tags=["Import"], dependencies=[Depends(require(P.IMPORT_RUN))])
def list_imports(db: DbSession):
    return [{"id": str(j.id), "target": j.target, "source": j.source, "filename": j.filename, "status": j.status,
             "dry_run": j.dry_run, "rows_total": j.rows_total, "rows_ok": j.rows_ok, "rows_error": j.rows_error,
             "created_at": j.created_at, "created_by": j.created_by}
            for j in db.scalars(select(ImportJob).order_by(ImportJob.created_at.desc()).limit(100))]


# ------------------------------------------------------------------ ricerca globale
@router.get("/search", tags=["Ricerca"], dependencies=[Depends(require(P.CUSTOMERS_READ, P.INSTRUMENTS_READ))])
def search(db: DbSession, q: str = Query(..., min_length=2), limit: int = Query(10, le=50)):
    """Stessa ricerca delle anagrafiche: ogni parola, anche parziale, in uno qualsiasi dei campi."""
    crepo = SqlRepository(db, Customer)
    crepo.search_fields = sf.customer_fields()
    irepo = SqlRepository(db, Instrument)
    irepo.search_config, irepo.search_fields = "simple", sf.instrument_fields()
    customers, _ = crepo.list(limit=limit, q=q, order_by="code")
    instruments, _ = irepo.list(limit=limit, q=q, order_by="customer_name")
    return {
        "customers": [{"id": str(c.id), "label": f"{c.code} — {c.business_name}"} for c in customers],
        "instruments": [{"id": str(i.id), "label": " ".join(filter(None, (
            i.manufacturer, i.model, f"s/n {i.serial_number}" if i.serial_number else None,
            f"— {i.customer_name}" if i.customer_name else None)))} for i in instruments],
    }
