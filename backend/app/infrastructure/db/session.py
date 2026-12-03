from collections.abc import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.context import get_context

from .base import Timestamps

_settings = get_settings()
engine = create_engine(_settings.database_url, pool_size=_settings.db_pool_size, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@event.listens_for(Session, "after_begin")
def _set_audit_context(session: Session, transaction, connection) -> None:  # noqa: ANN001
    """Passa l'utente applicativo ai trigger di audit PostgreSQL (valido per la sola transazione)."""
    if connection.dialect.name != "postgresql":
        return
    ctx = get_context()
    connection.execute(
        text(
            "SELECT set_config('app.user_id', :uid, true), set_config('app.username', :uname, true),"
            " set_config('app.request_id', :rid, true), set_config('app.client_ip', :ip, true)"
        ),
        {"uid": ctx.user_id or "", "uname": ctx.username or "system", "rid": ctx.request_id or "",
         "ip": ctx.client_ip or ""},
    )


@event.listens_for(Session, "before_flush")
def _stamp_users(session: Session, flush_context, instances) -> None:  # noqa: ANN001
    username = get_context().username or "system"
    for obj in session.new:
        if isinstance(obj, Timestamps):
            obj.created_by = obj.created_by or username
            obj.updated_by = username
    for obj in session.dirty:
        if isinstance(obj, Timestamps) and session.is_modified(obj, include_collections=False):
            obj.updated_by = username


def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
