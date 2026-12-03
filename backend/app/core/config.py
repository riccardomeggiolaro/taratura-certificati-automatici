from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_SECRET = "change-me"  # noqa: S105


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="", extra="ignore")

    app_name: str = "MetroCal - Gestione Tarature"
    environment: str = "production"
    debug: bool = False
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = ["http://localhost:5173"]

    database_url: str = "postgresql+psycopg://metrocal:metrocal@db:5432/metrocal"
    db_pool_size: int = 10

    # JWT
    jwt_secret: str = _INSECURE_SECRET  # bloccato in produzione da validate_for_production()
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 7

    # LDAP / Active Directory
    ldap_enabled: bool = False
    ldap_server: str = "ldaps://dc.example.local:636"
    ldap_domain: str = "EXAMPLE"  # usato per bind NTLM-style DOMAIN\\user o UPN
    ldap_upn_suffix: str = "example.local"
    ldap_base_dn: str = "DC=example,DC=local"
    ldap_bind_user: str | None = None  # account di servizio per ricerche
    ldap_bind_password: str | None = None
    ldap_user_filter: str = "(&(objectClass=user)(sAMAccountName={username}))"
    ldap_ca_cert_file: str | None = None
    # Autenticazione locale (bootstrap/emergenza)
    local_auth_enabled: bool = True

    # Storage e documenti
    storage_path: Path = Path("/data/storage")
    max_upload_mb: int = 50
    lab_name: str = "Laboratorio di Taratura"
    lab_accreditation: str = "LAT N° XXX"
    lab_address: str = ""

    # Firma digitale PAdES
    signing_enabled: bool = False
    signing_p12_path: Path | None = None
    signing_p12_password: str | None = None

    # Email
    smtp_host: str = "localhost"
    smtp_port: int = 25
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_starttls: bool = False
    mail_from: str = "metrocal@example.local"
    notification_days_ahead: list[int] = [60, 30, 7]
    notification_cron_hour: int = 6

    def validate_for_production(self) -> None:
        if self.environment == "production" and (self.jwt_secret == _INSECURE_SECRET or len(self.jwt_secret) < 32):
            raise RuntimeError("JWT_SECRET non configurato: impostare un segreto casuale di almeno 32 caratteri")


@lru_cache
def get_settings() -> Settings:
    return Settings()
