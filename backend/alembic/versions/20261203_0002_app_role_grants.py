"""Privilegi minimi per il ruolo applicativo.

L'applicazione si connette con un ruolo (default ``metrocal_app``) che:
  * può fare solo DML sulle tabelle di business (nessun DDL: non può disattivare i trigger);
  * può solo LEGGERE ``audit.audit_log`` (scrive esclusivamente la funzione SECURITY DEFINER).
Le migrazioni girano con il ruolo proprietario (MIGRATION_DATABASE_URL).

Revision ID: 0002
Revises: 0001
"""
import os

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

APP_ROLE = os.environ.get("DB_APP_ROLE", "metrocal_app")


def upgrade() -> None:
    op.execute(f"""
    DO $$
    BEGIN
      IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{APP_ROLE}') THEN
        GRANT USAGE ON SCHEMA public, audit TO {APP_ROLE};
        GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {APP_ROLE};
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {APP_ROLE};
        REVOKE ALL ON alembic_version FROM {APP_ROLE};
        GRANT SELECT ON alembic_version TO {APP_ROLE};
        GRANT SELECT ON audit.audit_log TO {APP_ROLE};
        REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON audit.audit_log FROM PUBLIC, {APP_ROLE};
        ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {APP_ROLE};
        ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO {APP_ROLE};
      END IF;
    END $$;
    """)


def downgrade() -> None:
    op.execute(f"""
    DO $$
    BEGIN
      IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{APP_ROLE}') THEN
        ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM {APP_ROLE};
        ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM {APP_ROLE};
        REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {APP_ROLE};
        REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {APP_ROLE};
        REVOKE ALL ON audit.audit_log FROM {APP_ROLE};
        REVOKE USAGE ON SCHEMA public, audit FROM {APP_ROLE};
      END IF;
    END $$;
    """)
