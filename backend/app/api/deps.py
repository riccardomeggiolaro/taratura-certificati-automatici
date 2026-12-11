"""Dependency Injection (composition root delle dipendenze per richiesta)."""

import uuid
from collections.abc import Callable
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.application.services.calibrations import CalibrationService
from app.application.services.crud import CrudService
from app.application.services.registry import (
    CustomerService,
    CustomerSiteService,
    InstrumentService,
    InterventionService,
    ReferenceMassService,
    TechnicianService,
)
from app.application.services.reports import ReportService
from app.core.config import Settings, get_settings
from app.core.context import get_context, set_context
from app.core.security import decode_token
from app.infrastructure.db import models as m
from app.infrastructure.db.session import get_session
from app.infrastructure.pdf.renderer import PdfRenderer
from app.infrastructure.pdf.signer import Pkcs12PadesSigner
from app.infrastructure.repositories import search_fields as sf
from app.infrastructure.repositories.base import SqlRepository
from app.infrastructure.storage.files import LocalFileStorage

DbSession = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
_bearer = HTTPBearer(auto_error=False)


async def token_claims(creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> dict:
    """Async: imposta il contesto utente nel task corrente, così si propaga a dipendenze ed endpoint."""
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Autenticazione richiesta",
                            headers={"WWW-Authenticate": "Bearer"})
    try:
        claims = decode_token(creds.credentials, "access")
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token non valido o scaduto",
                            headers={"WWW-Authenticate": "Bearer"}) from exc
    set_context(replace(get_context(), user_id=claims["sub"], username=claims.get("username")))
    return claims


def current_user(claims: Annotated[dict, Depends(token_claims)], db: DbSession) -> m.User:
    user = db.get(m.User, uuid.UUID(claims["sub"]))
    if user is None or not user.is_active or user.deleted_at is not None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Utente non valido")
    return user


CurrentUser = Annotated[m.User, Depends(current_user)]


def require(*permissions: str) -> Callable[..., m.User]:
    """Dipendenza che verifica che l'utente possieda TUTTI i permessi indicati."""

    def checker(user: CurrentUser) -> m.User:
        missing = set(permissions) - user.permission_codes
        if missing:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Permessi mancanti: {', '.join(sorted(missing))}")
        return user

    return checker


# ------------------------------------------------------------------ servizi
def repo(model: type) -> Callable[[Session], SqlRepository]:
    def provider(db: DbSession) -> SqlRepository:
        r = SqlRepository(db, model)
        if model is m.Instrument:
            r.search_config = "simple"
        return r

    return provider


def crud_service(model: type) -> Callable[..., CrudService]:
    def provider(r: Annotated[SqlRepository, Depends(repo(model))]) -> CrudService:
        return CrudService(r)

    return provider


def customer_service(db: DbSession) -> CustomerService:
    r = SqlRepository(db, m.Customer)
    r.search_fields = sf.customer_fields()  # ricerca anche parziale (es. "fond") su tutti i campi
    return CustomerService(r)


def mass_service(db: DbSession) -> ReferenceMassService:
    r = SqlRepository(db, m.ReferenceMass)
    r.search_column = None
    r.search_fields = sf.mass_fields()
    return ReferenceMassService(r)


def site_service(db: DbSession) -> CustomerSiteService:
    r = SqlRepository(db, m.CustomerSite)
    r.search_column = None
    r.search_fields = sf.site_fields()
    return CustomerSiteService(r)


def instrument_service(db: DbSession) -> InstrumentService:
    r = SqlRepository(db, m.Instrument)
    r.search_config = "simple"  # coerente con il tsvector 'simple' degli strumenti
    r.search_fields = sf.instrument_fields()  # anche cliente e sede, come mostrati nell'elenco
    return InstrumentService(r)


def technician_service(db: DbSession) -> TechnicianService:
    r = SqlRepository(db, m.Technician)
    r.search_fields = sf.technician_fields()
    return TechnicianService(r)


def intervention_service(db: DbSession) -> InterventionService:
    r = SqlRepository(db, m.Intervention)
    r.search_fields = sf.intervention_fields()
    return InterventionService(r)


def calibration_service(db: DbSession, masses: Annotated[ReferenceMassService, Depends(mass_service)]) -> CalibrationService:
    r = SqlRepository(db, m.Calibration)
    r.search_fields = sf.calibration_fields()
    return CalibrationService(r, masses)


@lru_cache
def _signer(path: str | None, password: str | None) -> Pkcs12PadesSigner | None:
    return Pkcs12PadesSigner(Path(path), password) if path else None


@lru_cache
def file_storage() -> LocalFileStorage:
    return LocalFileStorage()


def report_service(db: DbSession, settings: SettingsDep) -> ReportService:
    signer = _signer(str(settings.signing_p12_path), settings.signing_p12_password) \
        if settings.signing_enabled and settings.signing_p12_path else None
    return ReportService(db, settings, file_storage(), PdfRenderer(), signer)


def client_ip(request: Request) -> str | None:
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else None)
