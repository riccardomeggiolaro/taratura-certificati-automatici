import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.deps import client_ip
from app.api.v1.routers import auth, calibrations, misc, registry, reports, users
from app.core.config import get_settings
from app.core.context import RequestContext, set_context
from app.core.logging import configure_logging
from app.domain.common.errors import DomainError
from app.infrastructure.db.session import engine

settings = get_settings()
settings.validate_for_production()
configure_logging(settings.debug)
log = logging.getLogger("metrocal")

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Gestione tarature strumenti di pesatura (EURAMET cg-18, ISO/IEC 17025). "
                "Autenticazione: Bearer JWT ottenuto da `/auth/login`.",
    openapi_url=f"{settings.api_prefix}/openapi.json",
    docs_url=f"{settings.api_prefix}/docs",
    redoc_url=f"{settings.api_prefix}/redoc",
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"], expose_headers=["ETag", "X-Request-ID"])


@app.middleware("http")
async def request_context(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex
    set_context(RequestContext(client_ip=client_ip(request), request_id=rid))
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response


@app.exception_handler(DomainError)
async def domain_error_handler(_: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "detail": exc.message})


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    log.exception("Errore non gestito")
    return JSONResponse(status_code=500, content={"code": "internal_error", "detail": "Errore interno"})


for r in (auth.router, users.router, registry.router, calibrations.router, reports.router, misc.router):
    app.include_router(r, prefix=settings.api_prefix)


@app.get("/health", tags=["Sistema"])
def health():
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    return {"status": "ok"}
