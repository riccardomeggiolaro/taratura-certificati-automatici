"""DDL dell'audit trail.

Strategia: trigger PostgreSQL ``AFTER INSERT/UPDATE/DELETE`` su ogni tabella di business.
  * cattura anche modifiche fatte fuori dall'applicazione (psql, script, import);
  * una riga per ogni campo modificato (valore precedente / nuovo valore);
  * utente, IP e request id arrivano da ``set_config('app.*', ..., true)`` impostati dalla sessione ORM;
  * la tabella è append-only: UPDATE/DELETE/TRUNCATE sono bloccati da trigger e da REVOKE.
"""

AUDITED_TABLES: dict[str, str] = {
    # tabella -> colonne chiave primaria (separate da virgola)
    "users": "id", "roles": "id", "permissions": "code", "role_permissions": "role_id,permission_code",
    "user_roles": "user_id,role_id", "ldap_group_mappings": "id",
    "customers": "id", "customer_sites": "id", "customer_contacts": "id",
    "instruments": "id", "reference_masses": "id", "reference_mass_certificates": "id",
    "technicians": "id", "technician_qualifications": "id", "technician_authorizations": "id",
    "checklist_templates": "id", "interventions": "id", "intervention_checklist_items": "id",
    "calculation_profiles": "id", "calibrations": "id", "calibration_tests": "id",
    "calibration_readings": "id", "calibration_reading_masses": "reading_id,mass_id",
    "report_templates": "id", "calibration_reports": "id", "attachments": "id",
    "app_settings": "key", "custom_field_definitions": "id", "document_sequences": "key,year",
}

CREATE_AUDIT_SCHEMA = r"""
CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE IF NOT EXISTS audit.audit_log (
    id           bigserial PRIMARY KEY,
    occurred_at  timestamptz NOT NULL DEFAULT clock_timestamp(),
    txid         bigint      NOT NULL DEFAULT txid_current(),
    user_id      text,
    username     text,
    client_ip    text,
    request_id   text,
    table_name   text NOT NULL,
    record_id    text NOT NULL,
    action       text NOT NULL CHECK (action IN ('INSERT','UPDATE','DELETE')),
    field_name   text,
    old_value    text,
    new_value    text
);
CREATE INDEX IF NOT EXISTS ix_audit_record   ON audit.audit_log (table_name, record_id);
CREATE INDEX IF NOT EXISTS ix_audit_occurred ON audit.audit_log (occurred_at);
CREATE INDEX IF NOT EXISTS ix_audit_user     ON audit.audit_log (username);

CREATE OR REPLACE FUNCTION audit.prevent_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION USING MESSAGE = 'audit.audit_log è append-only: operazione ' || TG_OP || ' non consentita';
END $$;

DROP TRIGGER IF EXISTS trg_audit_log_immutable ON audit.audit_log;
CREATE TRIGGER trg_audit_log_immutable
    BEFORE UPDATE OR DELETE OR TRUNCATE ON audit.audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION audit.prevent_change();

CREATE OR REPLACE FUNCTION audit.log_change() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE
    v_old   jsonb := CASE WHEN TG_OP IN ('UPDATE','DELETE') THEN to_jsonb(OLD) END;
    v_new   jsonb := CASE WHEN TG_OP IN ('INSERT','UPDATE') THEN to_jsonb(NEW) END;
    v_row   jsonb := coalesce(v_new, v_old);
    v_pk    text[] := string_to_array(coalesce(TG_ARGV[0], 'id'), ',');
    v_id    text;
    v_key   text;
    v_uid   text := nullif(current_setting('app.user_id', true), '');
    v_user  text := coalesce(nullif(current_setting('app.username', true), ''), session_user::text);
    v_ip    text := nullif(current_setting('app.client_ip', true), '');
    v_req   text := nullif(current_setting('app.request_id', true), '');
    v_skip  text[] := ARRAY['updated_at','updated_by','version','search_vector'];
BEGIN
    SELECT string_agg(v_row ->> k, '|') INTO v_id FROM unnest(v_pk) AS k;

    IF TG_OP = 'INSERT' THEN
        INSERT INTO audit.audit_log (user_id, username, client_ip, request_id, table_name, record_id, action, new_value)
        VALUES (v_uid, v_user, v_ip, v_req, TG_TABLE_NAME, v_id, 'INSERT', (v_new - 'search_vector')::text);
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO audit.audit_log (user_id, username, client_ip, request_id, table_name, record_id, action, old_value)
        VALUES (v_uid, v_user, v_ip, v_req, TG_TABLE_NAME, v_id, 'DELETE', (v_old - 'search_vector')::text);
        RETURN OLD;
    END IF;

    FOR v_key IN SELECT jsonb_object_keys(v_new) LOOP
        CONTINUE WHEN v_key = ANY (v_skip);
        IF (v_old -> v_key) IS DISTINCT FROM (v_new -> v_key) THEN
            INSERT INTO audit.audit_log (user_id, username, client_ip, request_id, table_name, record_id,
                                         action, field_name, old_value, new_value)
            VALUES (v_uid, v_user, v_ip, v_req, TG_TABLE_NAME, v_id, 'UPDATE', v_key,
                    v_old ->> v_key, v_new ->> v_key);
        END IF;
    END LOOP;
    RETURN NEW;
END $$;
"""


def attach_trigger_sql(table: str, pk: str) -> str:
    return (
        f"DROP TRIGGER IF EXISTS trg_audit ON public.{table};\n"
        f"CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.{table} "
        f"FOR EACH ROW EXECUTE FUNCTION audit.log_change('{pk}');"
    )


DROP_AUDIT_SCHEMA = "DROP SCHEMA IF EXISTS audit CASCADE;"
