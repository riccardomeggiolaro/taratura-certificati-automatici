"""Catalogo permessi e ruoli predefiniti.

I permessi sono stringhe ``risorsa:azione``. I ruoli sono configurabili da DB;
quelli qui sotto vengono creati al primo avvio (seed) e possono essere modificati.
"""
from enum import StrEnum


class P(StrEnum):
    CUSTOMERS_READ = "customers:read"
    CUSTOMERS_WRITE = "customers:write"
    INSTRUMENTS_READ = "instruments:read"
    INSTRUMENTS_WRITE = "instruments:write"
    MASSES_READ = "masses:read"
    MASSES_WRITE = "masses:write"
    TECHNICIANS_READ = "technicians:read"
    TECHNICIANS_WRITE = "technicians:write"
    INTERVENTIONS_READ = "interventions:read"
    INTERVENTIONS_WRITE = "interventions:write"
    INTERVENTIONS_PLAN = "interventions:plan"
    CALIBRATIONS_READ = "calibrations:read"
    CALIBRATIONS_WRITE = "calibrations:write"
    CALIBRATIONS_REVIEW = "calibrations:review"
    CALIBRATIONS_APPROVE = "calibrations:approve"
    REPORTS_READ = "reports:read"
    REPORTS_ISSUE = "reports:issue"
    REPORTS_SIGN = "reports:sign"
    REPORTS_REVOKE = "reports:revoke"
    TEMPLATES_MANAGE = "templates:manage"
    PROFILES_MANAGE = "profiles:manage"
    AUDIT_READ = "audit:read"
    IMPORT_RUN = "import:run"
    USERS_MANAGE = "users:manage"
    SETTINGS_MANAGE = "settings:manage"


_READ_ALL = [p for p in P if p.endswith(":read") and p != P.AUDIT_READ]

DEFAULT_ROLES: dict[str, tuple[str, list[str]]] = {
    "admin": ("Amministratore di sistema", [p.value for p in P]),
    "quality_manager": (
        "Responsabile Qualità (ISO 17025)",
        [p.value for p in P if p not in (P.USERS_MANAGE, P.SETTINGS_MANAGE)],
    ),
    "technical_manager": (
        "Responsabile Tecnico",
        _READ_ALL + [
            P.CALIBRATIONS_WRITE, P.CALIBRATIONS_REVIEW, P.CALIBRATIONS_APPROVE, P.REPORTS_ISSUE,
            P.REPORTS_SIGN, P.MASSES_WRITE, P.TECHNICIANS_WRITE, P.INTERVENTIONS_PLAN,
            P.INTERVENTIONS_WRITE, P.INSTRUMENTS_WRITE, P.PROFILES_MANAGE, P.AUDIT_READ,
        ],
    ),
    "planner": (
        "Pianificatore / Back office",
        _READ_ALL + [P.CUSTOMERS_WRITE, P.INSTRUMENTS_WRITE, P.INTERVENTIONS_PLAN,
                     P.INTERVENTIONS_WRITE, P.IMPORT_RUN],
    ),
    "technician": (
        "Tecnico taratore",
        _READ_ALL + [P.INTERVENTIONS_WRITE, P.CALIBRATIONS_WRITE, P.INSTRUMENTS_WRITE],
    ),
    "viewer": ("Sola lettura", _READ_ALL),
}
