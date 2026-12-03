"""Rendering PDF: modello HTML Jinja2 (sandbox) → WeasyPrint."""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

from jinja2 import StrictUndefined, select_autoescape
from jinja2.sandbox import SandboxedEnvironment

DEFAULT_TEMPLATE = (Path(__file__).parent / "templates" / "default_report.html").read_text(encoding="utf-8")


def _num(value: Any, decimals: int = 6) -> str:
    if value is None or value == "":
        return "—"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if v != v or v in (float("inf"), float("-inf")):
        return "∞"
    return f"{v:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _sci(value: Any) -> str:
    return "—" if value is None else f"{float(value):.3e}"


def _date(value: Any) -> str:
    if value in (None, ""):
        return "—"
    if isinstance(value, str):
        value = date.fromisoformat(value[:10])
    if isinstance(value, datetime):
        value = value.date()
    return value.strftime("%d/%m/%Y")


def _verdict(value: bool | None) -> str:
    return "N.A." if value is None else ("CONFORME" if value else "NON CONFORME")


class PdfRenderer:
    def __init__(self) -> None:
        # Sandbox: i modelli sono modificabili dagli utenti e non devono poter eseguire codice arbitrario
        self.env = SandboxedEnvironment(autoescape=select_autoescape(default=True), undefined=StrictUndefined)
        self.env.filters.update(num=_num, sci=_sci, date=_date, verdict=_verdict)

    def render_html(self, template_html: str, context: dict[str, Any]) -> str:
        return self.env.from_string(template_html).render(**context)

    def render_pdf(self, template_html: str, context: dict[str, Any]) -> bytes:
        from weasyprint import HTML  # import lazy: librerie di sistema pesanti

        html = self.render_html(template_html, context)
        return HTML(string=html).write_pdf(pdf_variant="pdf/a-3b")

    def validate(self, template_html: str) -> None:
        """Verifica sintattica del modello prima del salvataggio."""
        self.env.parse(template_html)
