"""Fixture di integrazione.

I test API richiedono un PostgreSQL di prova:
    TEST_DATABASE_URL=postgresql+psycopg://metrocal:metrocal@localhost:5432/metrocal_test pytest
Il database indicato viene RICREATO da zero.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL")
# Ruolo proprietario per creare il DB ed eseguire le migrazioni (default: lo stesso di TEST_DB)
MIGRATION_DB = os.environ.get("TEST_MIGRATION_DATABASE_URL", TEST_DB)
BACKEND = Path(__file__).resolve().parents[1]

if TEST_DB:
    os.environ["DATABASE_URL"] = TEST_DB
    os.environ.setdefault("STORAGE_PATH", str(BACKEND / ".test-storage"))
    os.environ["LDAP_ENABLED"] = "false"
    os.environ.setdefault("ENVIRONMENT", "test")


def _make_p12(path: Path) -> None:
    from datetime import UTC, datetime, timedelta

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Laboratorio Test")])
    now = datetime.now(UTC)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1))
            .not_valid_after(now + timedelta(days=365))
            .add_extension(x509.KeyUsage(True, True, False, False, False, False, False, False, False), critical=True)
            .sign(key, hashes.SHA256()))
    path.write_bytes(pkcs12.serialize_key_and_certificates(
        b"test", key, cert, None, serialization.BestAvailableEncryption(b"secret")))


@pytest.fixture(scope="session")
def db_url():
    if not TEST_DB:
        pytest.skip("TEST_DATABASE_URL non impostata")
    import sqlalchemy as sa

    base, dbname = MIGRATION_DB.rsplit("/", 1)
    admin = sa.create_engine(f"{base}/postgres", isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(sa.text(f'DROP DATABASE IF EXISTS "{dbname}" WITH (FORCE)'))
        c.execute(sa.text(f'CREATE DATABASE "{dbname}"'))
    admin.dispose()
    env = {**os.environ, "DATABASE_URL": TEST_DB, "MIGRATION_DATABASE_URL": MIGRATION_DB}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env, check=True)
    return TEST_DB


@pytest.fixture(scope="session")
def client(db_url, tmp_path_factory):
    p12 = tmp_path_factory.mktemp("sign") / "lab.p12"
    _make_p12(p12)
    os.environ.update(SIGNING_ENABLED="true", SIGNING_P12_PATH=str(p12), SIGNING_P12_PASSWORD="secret")
    from app.core.config import get_settings

    get_settings.cache_clear()
    from fastapi.testclient import TestClient

    from app import cli
    from app.main import app

    cli.seed()
    cli.create_admin("admin", "AdminPassword1!")
    with TestClient(app) as c:
        yield c
