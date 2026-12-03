"""Contesto della richiesta (utente, IP, request id) propagato fino al DB per l'audit trail."""
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class RequestContext:
    user_id: str | None = None
    username: str | None = None
    client_ip: str | None = None
    request_id: str | None = None


_ctx: ContextVar[RequestContext] = ContextVar("request_context", default=RequestContext())


def get_context() -> RequestContext:
    return _ctx.get()


def set_context(ctx: RequestContext) -> None:
    _ctx.set(ctx)
