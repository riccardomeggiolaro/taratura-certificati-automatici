from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.db.models import DocumentSequence

DEFAULT_PREFIXES = {"calibration": "TAR", "report": "LAT", "intervention": "INT"}


class SequenceRepository:
    """Numerazione automatica senza buchi né duplicati anche con più utenti contemporanei.

    Il contatore è bloccato con ``SELECT ... FOR UPDATE`` fino al commit della transazione:
    se la transazione fallisce il numero non viene consumato.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def next_number(self, key: str, year: int | None = None) -> str:
        year = year or date.today().year
        self.session.execute(
            insert(DocumentSequence)
            .values(key=key, year=year, last_value=0, prefix=DEFAULT_PREFIXES.get(key, key[:3].upper()), pad=6)
            .on_conflict_do_nothing(index_elements=["key", "year"])
        )
        seq = self.session.scalar(
            select(DocumentSequence)
            .where(DocumentSequence.key == key, DocumentSequence.year == year)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        seq.last_value += 1
        self.session.flush()
        return f"{seq.prefix}-{year}-{seq.last_value:0{seq.pad}d}"
