"""Comandi di amministrazione.

    python -m app.cli seed                       # permessi, ruoli, profilo cg-18, checklist
    python -m app.cli create-admin admin 'PasswordSicura!'
    python -m app.cli notify                     # invio notifiche scadenze (una tantum)
"""
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.context import RequestContext, set_context
from app.core.permissions import DEFAULT_ROLES, P
from app.core.security import hash_password
from app.domain.calibration.profile import AcceptanceCriteria, CalculationProfile
from app.infrastructure.db.models import CalculationProfileRecord, ChecklistTemplate, Permission, Role, User
from app.infrastructure.db.session import SessionLocal

PERMISSION_LABELS = {
    "read": "Lettura", "write": "Scrittura", "plan": "Pianificazione", "review": "Riesame", "approve": "Approvazione",
    "issue": "Emissione", "sign": "Firma digitale", "revoke": "Revoca", "manage": "Gestione", "run": "Esecuzione",
}


def seed() -> None:
    with SessionLocal.begin() as s:
        existing = {p.code for p in s.scalars(select(Permission))}
        for p in P:
            if p.value not in existing:
                res, act = p.value.split(":")
                s.add(Permission(code=p.value, description=f"{PERMISSION_LABELS.get(act, act)} {res}"))
        s.flush()
        for code, (name, perms) in DEFAULT_ROLES.items():
            role = s.scalar(select(Role).where(Role.code == code))
            if role is None:
                role = Role(code=code, name=name, is_system=True)
                s.add(role)
                role.permissions = list(s.scalars(select(Permission).where(Permission.code.in_([str(x) for x in perms]))))
        if not s.scalar(select(CalculationProfileRecord).where(CalculationProfileRecord.code == "CG18-DEFAULT")):
            s.add(CalculationProfileRecord(code="CG18-DEFAULT", name="EURAMET cg-18 — banda di guardia, k da W-S",
                                           parameters=CalculationProfile().model_dump(mode="json"), is_default=True))
            s.add(CalculationProfileRecord(
                code="CG18-INSERVICE", name="EURAMET cg-18 — EMT in servizio (2×), accettazione semplice",
                parameters=CalculationProfile(code="CG18-INSERVICE", acceptance=AcceptanceCriteria(
                    decision_rule="simple", mpe_multiplier=2.0)).model_dump(mode="json")))
        if not s.scalar(select(CalculationProfileRecord).where(CalculationProfileRecord.code == "SCALEMAN")):
            s.add(CalculationProfileRecord(
                code="SCALEMAN", name="Modello incertezze SCALEMAN (CIBE rev02) — k = 2",
                parameters=CalculationProfile(
                    code="SCALEMAN", method="Modello di calcolo delle incertezze SCALEMAN (rev. 02)",
                    uncertainty_model="scaleman", k_mode="fixed", k_fixed=2.0,
                    mass_uncertainty_combination="linear", repeatability_model="absolute",
                    include_zero_rounding=True, buoyancy_relative_uncertainty=0.0, drift_factor=0.0,
                ).model_dump(mode="json")))
        if not s.scalar(select(ChecklistTemplate).where(ChecklistTemplate.code == "STD-NAWI")):
            s.add(ChecklistTemplate(code="STD-NAWI", name="Checklist standard bilance", items=[
                {"label": "Verifica integrità sigilli e targhe", "required": True},
                {"label": "Strumento in bolla e acceso da almeno 30 min", "required": True},
                {"label": "Masse campione acclimatate", "required": True},
                {"label": "Registrazione condizioni ambientali", "required": True},
                {"label": "Pulizia piatto di carico", "required": False},
                {"label": "Foto targa strumento", "required": False},
            ]))
    print("Seed completato")


def create_admin(username: str, password: str) -> None:
    with SessionLocal.begin() as s:
        if s.scalar(select(User).where(User.username == username)):
            print("Utente già esistente")
            return
        admin = s.scalar(select(Role).where(Role.code == "admin"))
        s.add(User(username=username.lower(), display_name="Amministratore", auth_source="local",
                   password_hash=hash_password(password), is_active=True, roles=[admin]))
    print(f"Creato utente locale {username}")


def notify() -> None:
    from app.application.services.deadlines import NotificationService
    from app.infrastructure.email.mailer import SmtpMailer

    with SessionLocal.begin() as s:
        n = NotificationService(s, get_settings(), SmtpMailer(get_settings())).run()
    print(f"Notifiche inviate: {n}")


if __name__ == "__main__":
    set_context(RequestContext(username="cli"))
    cmd, *args = sys.argv[1:] or ["help"]
    {"seed": seed, "create-admin": create_admin, "notify": notify}.get(cmd, lambda *a: print(__doc__))(*args)
