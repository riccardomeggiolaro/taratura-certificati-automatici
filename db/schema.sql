-- MetroCal: script completo di creazione database (generato da: alembic upgrade head --sql)
-- Uso consigliato: le migrazioni Alembic (eseguite in automatico all'avvio del container api).
-- Questo file serve per revisione DBA o installazioni senza Python:
--   psql -U metrocal_owner -d metrocal -f db/schema.sql

BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE TABLE app_settings (
    key VARCHAR(100) NOT NULL, 
    value JSONB NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_app_settings PRIMARY KEY (key)
);

CREATE TABLE attachments (
    entity_type VARCHAR(50) NOT NULL, 
    entity_id UUID NOT NULL, 
    category VARCHAR(30) NOT NULL, 
    filename VARCHAR(255) NOT NULL, 
    content_type VARCHAR(100) NOT NULL, 
    size_bytes BIGINT NOT NULL, 
    sha256 VARCHAR(64) NOT NULL, 
    storage_key VARCHAR(500) NOT NULL, 
    description TEXT, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    CONSTRAINT pk_attachments PRIMARY KEY (id), 
    CONSTRAINT uq_attachments_storage_key UNIQUE (storage_key)
);

CREATE INDEX ix_attachments_entity ON attachments (entity_type, entity_id);

CREATE TABLE calculation_profiles (
    code VARCHAR(50) NOT NULL, 
    name VARCHAR(150) NOT NULL, 
    parameters JSONB NOT NULL, 
    is_default BOOLEAN NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_calculation_profiles PRIMARY KEY (id), 
    CONSTRAINT uq_calculation_profiles_code UNIQUE (code)
);

CREATE TABLE checklist_templates (
    code VARCHAR(50) NOT NULL, 
    name VARCHAR(150) NOT NULL, 
    items JSONB NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_checklist_templates PRIMARY KEY (id), 
    CONSTRAINT uq_checklist_templates_code UNIQUE (code)
);

CREATE TABLE custom_field_definitions (
    entity_type VARCHAR(50) NOT NULL, 
    key VARCHAR(50) NOT NULL, 
    label VARCHAR(150) NOT NULL, 
    field_type VARCHAR(20) NOT NULL, 
    options JSONB NOT NULL, 
    required BOOLEAN NOT NULL, 
    position INTEGER NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_custom_field_definitions PRIMARY KEY (id)
);

CREATE TABLE customers (
    code VARCHAR(30) NOT NULL, 
    business_name VARCHAR(255) NOT NULL, 
    vat_number VARCHAR(20), 
    tax_code VARCHAR(20), 
    email VARCHAR(255), 
    pec VARCHAR(255), 
    phone VARCHAR(50), 
    notes TEXT, 
    is_active BOOLEAN NOT NULL, 
    custom_fields JSONB DEFAULT '{}' NOT NULL, 
    search_vector TSVECTOR GENERATED ALWAYS AS (to_tsvector('italian', coalesce(code,'') || ' ' || coalesce(business_name,'') || ' ' || coalesce(vat_number,'') || ' ' || coalesce(notes,''))) STORED NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_customers PRIMARY KEY (id), 
    CONSTRAINT uq_customers_code UNIQUE (code)
);

CREATE INDEX ix_customers_search ON customers USING gin (search_vector);

CREATE INDEX ix_customers_vat_number ON customers (vat_number);

CREATE TABLE document_sequences (
    key VARCHAR(30) NOT NULL, 
    year INTEGER NOT NULL, 
    last_value INTEGER NOT NULL, 
    prefix VARCHAR(20) NOT NULL, 
    pad INTEGER NOT NULL, 
    CONSTRAINT pk_document_sequences PRIMARY KEY (key, year)
);

CREATE TABLE import_jobs (
    source VARCHAR(20) NOT NULL, 
    target VARCHAR(50) NOT NULL, 
    filename VARCHAR(255) NOT NULL, 
    mapping JSONB NOT NULL, 
    dry_run BOOLEAN NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    rows_total INTEGER NOT NULL, 
    rows_ok INTEGER NOT NULL, 
    rows_error INTEGER NOT NULL, 
    errors JSONB NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    CONSTRAINT pk_import_jobs PRIMARY KEY (id)
);

CREATE TABLE notification_log (
    entity_type VARCHAR(50) NOT NULL, 
    entity_id UUID NOT NULL, 
    due_date DATE NOT NULL, 
    threshold_days INTEGER NOT NULL, 
    recipients TEXT NOT NULL, 
    sent_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    success BOOLEAN NOT NULL, 
    error TEXT, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    CONSTRAINT pk_notification_log PRIMARY KEY (id)
);

CREATE UNIQUE INDEX uq_notification_once ON notification_log (entity_type, entity_id, due_date, threshold_days);

CREATE TABLE permissions (
    code VARCHAR(64) NOT NULL, 
    description VARCHAR(255), 
    CONSTRAINT pk_permissions PRIMARY KEY (code)
);

CREATE TABLE reference_masses (
    code VARCHAR(50) NOT NULL, 
    serial_number VARCHAR(100), 
    set_code VARCHAR(50), 
    nominal_value NUMERIC(18, 9) NOT NULL, 
    unit VARCHAR(10) NOT NULL, 
    accuracy_class VARCHAR(4) NOT NULL, 
    material VARCHAR(50), 
    density_kg_m3 NUMERIC(10, 2), 
    status VARCHAR(20) NOT NULL, 
    notes TEXT, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_reference_masses PRIMARY KEY (id), 
    CONSTRAINT ck_reference_masses_class CHECK (accuracy_class IN ('E1','E2','F1','F2','M1','M12','M2','M23','M3')), 
    CONSTRAINT ck_reference_masses_status CHECK (status IN ('active','in_calibration','out_of_service','retired')), 
    CONSTRAINT uq_reference_masses_code UNIQUE (code)
);

CREATE INDEX ix_reference_masses_set_code ON reference_masses (set_code);

CREATE TABLE report_templates (
    code VARCHAR(50) NOT NULL, 
    revision INTEGER NOT NULL, 
    name VARCHAR(150) NOT NULL, 
    content_html TEXT NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_report_templates PRIMARY KEY (id), 
    CONSTRAINT uq_report_templates_code_revision UNIQUE (code, revision)
);

CREATE TABLE roles (
    code VARCHAR(50) NOT NULL, 
    name VARCHAR(100) NOT NULL, 
    description TEXT, 
    is_system BOOLEAN NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    CONSTRAINT pk_roles PRIMARY KEY (id), 
    CONSTRAINT uq_roles_code UNIQUE (code)
);

CREATE TABLE users (
    username VARCHAR(100) NOT NULL, 
    display_name VARCHAR(200) NOT NULL, 
    email VARCHAR(255), 
    auth_source VARCHAR(10) NOT NULL, 
    password_hash VARCHAR(255), 
    is_active BOOLEAN NOT NULL, 
    last_login_at TIMESTAMP WITH TIME ZONE, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_users PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_users_username ON users (username);

CREATE TABLE customer_sites (
    customer_id UUID NOT NULL, 
    name VARCHAR(150) NOT NULL, 
    address VARCHAR(255), 
    city VARCHAR(100), 
    province VARCHAR(5), 
    zip_code VARCHAR(10), 
    country VARCHAR(2) NOT NULL, 
    is_main BOOLEAN NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_customer_sites PRIMARY KEY (id), 
    CONSTRAINT fk_customer_sites_customer_id_customers FOREIGN KEY(customer_id) REFERENCES customers (id)
);

CREATE INDEX ix_customer_sites_customer_id ON customer_sites (customer_id);

CREATE TABLE ldap_group_mappings (
    group_dn VARCHAR(500) NOT NULL, 
    role_id UUID NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    CONSTRAINT pk_ldap_group_mappings PRIMARY KEY (id), 
    CONSTRAINT fk_ldap_group_mappings_role_id_roles FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE, 
    CONSTRAINT uq_ldap_group_mappings_group_dn UNIQUE (group_dn)
);

CREATE TABLE reference_mass_certificates (
    mass_id UUID NOT NULL, 
    certificate_number VARCHAR(100) NOT NULL, 
    issuer VARCHAR(200) NOT NULL, 
    accreditation_number VARCHAR(50), 
    issue_date DATE NOT NULL, 
    expiry_date DATE NOT NULL, 
    conventional_mass_correction NUMERIC(18, 9) NOT NULL, 
    expanded_uncertainty NUMERIC(18, 9) NOT NULL, 
    coverage_factor NUMERIC(6, 3) NOT NULL, 
    is_current BOOLEAN NOT NULL, 
    attachment_id UUID, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_reference_mass_certificates PRIMARY KEY (id), 
    CONSTRAINT ck_reference_mass_certificates_uncertainty CHECK (expanded_uncertainty >= 0 AND coverage_factor > 0), 
    CONSTRAINT ck_reference_mass_certificates_dates CHECK (expiry_date > issue_date), 
    CONSTRAINT fk_reference_mass_certificates_attachment_id_attachments FOREIGN KEY(attachment_id) REFERENCES attachments (id), 
    CONSTRAINT fk_reference_mass_certificates_mass_id_reference_masses FOREIGN KEY(mass_id) REFERENCES reference_masses (id)
);

CREATE INDEX ix_reference_mass_certificates_expiry_date ON reference_mass_certificates (expiry_date);

CREATE INDEX ix_reference_mass_certificates_mass_id ON reference_mass_certificates (mass_id);

CREATE UNIQUE INDEX uq_mass_current_certificate ON reference_mass_certificates (mass_id) WHERE is_current AND deleted_at IS NULL;

CREATE TABLE role_permissions (
    role_id UUID NOT NULL, 
    permission_code VARCHAR(64) NOT NULL, 
    CONSTRAINT pk_role_permissions PRIMARY KEY (role_id, permission_code), 
    CONSTRAINT fk_role_permissions_permission_code_permissions FOREIGN KEY(permission_code) REFERENCES permissions (code) ON DELETE CASCADE, 
    CONSTRAINT fk_role_permissions_role_id_roles FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE
);

CREATE TABLE technicians (
    user_id UUID, 
    employee_code VARCHAR(30), 
    first_name VARCHAR(100) NOT NULL, 
    last_name VARCHAR(100) NOT NULL, 
    email VARCHAR(255), 
    phone VARCHAR(50), 
    is_active BOOLEAN NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_technicians PRIMARY KEY (id), 
    CONSTRAINT fk_technicians_user_id_users FOREIGN KEY(user_id) REFERENCES users (id), 
    CONSTRAINT uq_technicians_employee_code UNIQUE (employee_code), 
    CONSTRAINT uq_technicians_user_id UNIQUE (user_id)
);

CREATE TABLE user_roles (
    user_id UUID NOT NULL, 
    role_id UUID NOT NULL, 
    CONSTRAINT pk_user_roles PRIMARY KEY (user_id, role_id), 
    CONSTRAINT fk_user_roles_role_id_roles FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE, 
    CONSTRAINT fk_user_roles_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE customer_contacts (
    customer_id UUID NOT NULL, 
    site_id UUID, 
    full_name VARCHAR(150) NOT NULL, 
    job_title VARCHAR(100), 
    email VARCHAR(255), 
    phone VARCHAR(50), 
    receives_notifications BOOLEAN NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_customer_contacts PRIMARY KEY (id), 
    CONSTRAINT fk_customer_contacts_customer_id_customers FOREIGN KEY(customer_id) REFERENCES customers (id), 
    CONSTRAINT fk_customer_contacts_site_id_customer_sites FOREIGN KEY(site_id) REFERENCES customer_sites (id)
);

CREATE INDEX ix_customer_contacts_customer_id ON customer_contacts (customer_id);

CREATE TABLE instruments (
    customer_id UUID NOT NULL, 
    site_id UUID, 
    internal_code VARCHAR(50), 
    serial_number VARCHAR(100) NOT NULL, 
    manufacturer VARCHAR(100) NOT NULL, 
    model VARCHAR(100), 
    instrument_type VARCHAR(50) NOT NULL, 
    unit VARCHAR(10) NOT NULL, 
    max_capacity NUMERIC(18, 9) NOT NULL, 
    min_capacity NUMERIC(18, 9), 
    division_d NUMERIC(18, 9) NOT NULL, 
    verification_e NUMERIC(18, 9), 
    accuracy_class VARCHAR(4), 
    ranges JSONB DEFAULT '[]' NOT NULL, 
    location VARCHAR(255), 
    calibration_interval_months INTEGER NOT NULL, 
    last_calibration_date DATE, 
    next_calibration_date DATE, 
    status VARCHAR(20) NOT NULL, 
    notes TEXT, 
    custom_fields JSONB DEFAULT '{}' NOT NULL, 
    search_vector TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', coalesce(serial_number,'') || ' ' || coalesce(manufacturer,'') || ' ' || coalesce(model,'') || ' ' || coalesce(internal_code,'') || ' ' || coalesce(location,''))) STORED NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_instruments PRIMARY KEY (id), 
    CONSTRAINT ck_instruments_accuracy_class CHECK (accuracy_class IN ('I','II','III','IIII') OR accuracy_class IS NULL), 
    CONSTRAINT ck_instruments_status CHECK (status IN ('active','out_of_service','retired')), 
    CONSTRAINT ck_instruments_metrology CHECK (max_capacity > 0 AND division_d > 0), 
    CONSTRAINT fk_instruments_customer_id_customers FOREIGN KEY(customer_id) REFERENCES customers (id), 
    CONSTRAINT fk_instruments_site_id_customer_sites FOREIGN KEY(site_id) REFERENCES customer_sites (id), 
    CONSTRAINT uq_instruments_manufacturer_serial UNIQUE (manufacturer, serial_number)
);

CREATE INDEX ix_instruments_customer_id ON instruments (customer_id);

CREATE INDEX ix_instruments_next_calibration_date ON instruments (next_calibration_date);

CREATE INDEX ix_instruments_search ON instruments USING gin (search_vector);

CREATE TABLE interventions (
    number VARCHAR(30) NOT NULL, 
    customer_id UUID NOT NULL, 
    site_id UUID, 
    technician_id UUID, 
    planned_date DATE NOT NULL, 
    planned_duration_hours INTEGER, 
    status VARCHAR(20) NOT NULL, 
    description TEXT, 
    activity_report TEXT, 
    started_at TIMESTAMP WITH TIME ZONE, 
    completed_at TIMESTAMP WITH TIME ZONE, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_interventions PRIMARY KEY (id), 
    CONSTRAINT ck_interventions_status CHECK (status IN ('planned','in_progress','completed','cancelled')), 
    CONSTRAINT fk_interventions_customer_id_customers FOREIGN KEY(customer_id) REFERENCES customers (id), 
    CONSTRAINT fk_interventions_site_id_customer_sites FOREIGN KEY(site_id) REFERENCES customer_sites (id), 
    CONSTRAINT fk_interventions_technician_id_technicians FOREIGN KEY(technician_id) REFERENCES technicians (id), 
    CONSTRAINT uq_interventions_number UNIQUE (number)
);

CREATE INDEX ix_interventions_customer_id ON interventions (customer_id);

CREATE INDEX ix_interventions_planned_date ON interventions (planned_date);

CREATE INDEX ix_interventions_status ON interventions (status);

CREATE INDEX ix_interventions_technician_id ON interventions (technician_id);

CREATE TABLE technician_authorizations (
    technician_id UUID NOT NULL, 
    activity VARCHAR(30) NOT NULL, 
    instrument_type VARCHAR(50), 
    accuracy_classes VARCHAR(30), 
    max_capacity_limit NUMERIC(18, 6), 
    unit VARCHAR(10), 
    authorized_by VARCHAR(150) NOT NULL, 
    valid_from DATE NOT NULL, 
    valid_to DATE, 
    revoked BOOLEAN NOT NULL, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_technician_authorizations PRIMARY KEY (id), 
    CONSTRAINT ck_technician_authorizations_activity CHECK (activity IN ('calibrate','review','approve','sign')), 
    CONSTRAINT fk_technician_authorizations_technician_id_technicians FOREIGN KEY(technician_id) REFERENCES technicians (id)
);

CREATE INDEX ix_technician_authorizations_technician_id ON technician_authorizations (technician_id);

CREATE TABLE technician_qualifications (
    technician_id UUID NOT NULL, 
    kind VARCHAR(20) NOT NULL, 
    name VARCHAR(200) NOT NULL, 
    level VARCHAR(50), 
    issuer VARCHAR(200), 
    issued_on DATE, 
    expires_on DATE, 
    notes TEXT, 
    attachment_id UUID, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_technician_qualifications PRIMARY KEY (id), 
    CONSTRAINT ck_technician_qualifications_kind CHECK (kind IN ('competence','qualification','training')), 
    CONSTRAINT fk_technician_qualifications_attachment_id_attachments FOREIGN KEY(attachment_id) REFERENCES attachments (id), 
    CONSTRAINT fk_technician_qualifications_technician_id_technicians FOREIGN KEY(technician_id) REFERENCES technicians (id)
);

CREATE INDEX ix_technician_qualifications_expires_on ON technician_qualifications (expires_on);

CREATE INDEX ix_technician_qualifications_technician_id ON technician_qualifications (technician_id);

CREATE TABLE calibrations (
    number VARCHAR(30) NOT NULL, 
    intervention_id UUID, 
    instrument_id UUID NOT NULL, 
    technician_id UUID NOT NULL, 
    calibration_date DATE NOT NULL, 
    place VARCHAR(20) NOT NULL, 
    temperature_start NUMERIC(6, 2), 
    temperature_end NUMERIC(6, 2), 
    humidity NUMERIC(5, 2), 
    pressure_hpa NUMERIC(7, 2), 
    adjustment_performed BOOLEAN NOT NULL, 
    profile_id UUID NOT NULL, 
    profile_snapshot JSONB, 
    instrument_snapshot JSONB, 
    results JSONB, 
    engine_version VARCHAR(20), 
    overall_passed BOOLEAN, 
    status VARCHAR(20) NOT NULL, 
    calculated_at TIMESTAMP WITH TIME ZONE, 
    reviewed_by VARCHAR(100), 
    reviewed_at TIMESTAMP WITH TIME ZONE, 
    approved_by VARCHAR(100), 
    approved_at TIMESTAMP WITH TIME ZONE, 
    notes TEXT, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_calibrations PRIMARY KEY (id), 
    CONSTRAINT ck_calibrations_place CHECK (place IN ('on_site','laboratory')), 
    CONSTRAINT ck_calibrations_status CHECK (status IN ('draft', 'calculated', 'reviewed', 'approved', 'cancelled')), 
    CONSTRAINT fk_calibrations_instrument_id_instruments FOREIGN KEY(instrument_id) REFERENCES instruments (id), 
    CONSTRAINT fk_calibrations_intervention_id_interventions FOREIGN KEY(intervention_id) REFERENCES interventions (id), 
    CONSTRAINT fk_calibrations_profile_id_calculation_profiles FOREIGN KEY(profile_id) REFERENCES calculation_profiles (id), 
    CONSTRAINT fk_calibrations_technician_id_technicians FOREIGN KEY(technician_id) REFERENCES technicians (id), 
    CONSTRAINT uq_calibrations_number UNIQUE (number)
);

CREATE INDEX ix_calibrations_calibration_date ON calibrations (calibration_date);

CREATE INDEX ix_calibrations_instrument_id ON calibrations (instrument_id);

CREATE INDEX ix_calibrations_intervention_id ON calibrations (intervention_id);

CREATE INDEX ix_calibrations_status ON calibrations (status);

CREATE INDEX ix_calibrations_technician_id ON calibrations (technician_id);

CREATE TABLE intervention_checklist_items (
    intervention_id UUID NOT NULL, 
    position INTEGER NOT NULL, 
    label VARCHAR(255) NOT NULL, 
    required BOOLEAN NOT NULL, 
    checked BOOLEAN NOT NULL, 
    note TEXT, 
    checked_by VARCHAR(100), 
    checked_at TIMESTAMP WITH TIME ZONE, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_intervention_checklist_items PRIMARY KEY (id), 
    CONSTRAINT fk_intervention_checklist_items_intervention_id_interventions FOREIGN KEY(intervention_id) REFERENCES interventions (id)
);

CREATE INDEX ix_intervention_checklist_items_intervention_id ON intervention_checklist_items (intervention_id);

CREATE TABLE calibration_reports (
    calibration_id UUID NOT NULL, 
    number VARCHAR(30) NOT NULL, 
    revision INTEGER NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    template_id UUID NOT NULL, 
    attachment_id UUID NOT NULL, 
    sha256 VARCHAR(64) NOT NULL, 
    signed BOOLEAN NOT NULL, 
    signed_by VARCHAR(100), 
    signed_at TIMESTAMP WITH TIME ZONE, 
    issued_by VARCHAR(100) NOT NULL, 
    issued_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    revision_reason TEXT, 
    supersedes_id UUID, 
    revoked_reason TEXT, 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_calibration_reports PRIMARY KEY (id), 
    CONSTRAINT ck_calibration_reports_status CHECK (status IN ('issued','superseded','revoked')), 
    CONSTRAINT fk_calibration_reports_attachment_id_attachments FOREIGN KEY(attachment_id) REFERENCES attachments (id), 
    CONSTRAINT fk_calibration_reports_calibration_id_calibrations FOREIGN KEY(calibration_id) REFERENCES calibrations (id), 
    CONSTRAINT fk_calibration_reports_supersedes_id_calibration_reports FOREIGN KEY(supersedes_id) REFERENCES calibration_reports (id), 
    CONSTRAINT fk_calibration_reports_template_id_report_templates FOREIGN KEY(template_id) REFERENCES report_templates (id), 
    CONSTRAINT uq_calibration_reports_number_revision UNIQUE (number, revision)
);

CREATE INDEX ix_calibration_reports_calibration_id ON calibration_reports (calibration_id);

CREATE INDEX ix_calibration_reports_number ON calibration_reports (number);

CREATE UNIQUE INDEX uq_report_issued_per_calibration ON calibration_reports (calibration_id) WHERE status = 'issued';

CREATE TABLE calibration_tests (
    calibration_id UUID NOT NULL, 
    test_type VARCHAR(20) NOT NULL, 
    sequence INTEGER NOT NULL, 
    load NUMERIC(18, 9), 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_calibration_tests PRIMARY KEY (id), 
    CONSTRAINT ck_calibration_tests_type CHECK (test_type IN ('repeatability','eccentricity','indication')), 
    CONSTRAINT fk_calibration_tests_calibration_id_calibrations FOREIGN KEY(calibration_id) REFERENCES calibrations (id)
);

CREATE INDEX ix_calibration_tests_calibration_id ON calibration_tests (calibration_id);

CREATE TABLE calibration_readings (
    test_id UUID NOT NULL, 
    sequence INTEGER NOT NULL, 
    position VARCHAR(20), 
    indication NUMERIC(18, 9) NOT NULL, 
    zero_indication NUMERIC(18, 9), 
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    created_by VARCHAR(100), 
    updated_by VARCHAR(100), 
    version INTEGER DEFAULT '1' NOT NULL, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    CONSTRAINT pk_calibration_readings PRIMARY KEY (id), 
    CONSTRAINT fk_calibration_readings_test_id_calibration_tests FOREIGN KEY(test_id) REFERENCES calibration_tests (id)
);

CREATE INDEX ix_calibration_readings_test_id ON calibration_readings (test_id);

CREATE TABLE calibration_reading_masses (
    reading_id UUID NOT NULL, 
    mass_id UUID NOT NULL, 
    certificate_id UUID NOT NULL, 
    CONSTRAINT pk_calibration_reading_masses PRIMARY KEY (reading_id, mass_id), 
    CONSTRAINT fk_calibration_reading_masses_certificate_id_reference__a7ca FOREIGN KEY(certificate_id) REFERENCES reference_mass_certificates (id), 
    CONSTRAINT fk_calibration_reading_masses_mass_id_reference_masses FOREIGN KEY(mass_id) REFERENCES reference_masses (id), 
    CONSTRAINT fk_calibration_reading_masses_reading_id_calibration_readings FOREIGN KEY(reading_id) REFERENCES calibration_readings (id) ON DELETE CASCADE
);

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
END $$;;

DROP TRIGGER IF EXISTS trg_audit ON public.users;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.users FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.roles;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.roles FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.permissions;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.permissions FOR EACH ROW EXECUTE FUNCTION audit.log_change('code');;

DROP TRIGGER IF EXISTS trg_audit ON public.role_permissions;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.role_permissions FOR EACH ROW EXECUTE FUNCTION audit.log_change('role_id,permission_code');;

DROP TRIGGER IF EXISTS trg_audit ON public.user_roles;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.user_roles FOR EACH ROW EXECUTE FUNCTION audit.log_change('user_id,role_id');;

DROP TRIGGER IF EXISTS trg_audit ON public.ldap_group_mappings;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.ldap_group_mappings FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.customers;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.customers FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.customer_sites;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.customer_sites FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.customer_contacts;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.customer_contacts FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.instruments;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.instruments FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.reference_masses;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.reference_masses FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.reference_mass_certificates;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.reference_mass_certificates FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.technicians;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.technicians FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.technician_qualifications;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.technician_qualifications FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.technician_authorizations;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.technician_authorizations FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.checklist_templates;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.checklist_templates FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.interventions;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.interventions FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.intervention_checklist_items;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.intervention_checklist_items FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.calculation_profiles;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.calculation_profiles FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.calibrations;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.calibrations FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.calibration_tests;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.calibration_tests FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.calibration_readings;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.calibration_readings FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.calibration_reading_masses;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.calibration_reading_masses FOR EACH ROW EXECUTE FUNCTION audit.log_change('reading_id,mass_id');;

DROP TRIGGER IF EXISTS trg_audit ON public.report_templates;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.report_templates FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.calibration_reports;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.calibration_reports FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.attachments;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.attachments FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.app_settings;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.app_settings FOR EACH ROW EXECUTE FUNCTION audit.log_change('key');;

DROP TRIGGER IF EXISTS trg_audit ON public.custom_field_definitions;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.custom_field_definitions FOR EACH ROW EXECUTE FUNCTION audit.log_change('id');;

DROP TRIGGER IF EXISTS trg_audit ON public.document_sequences;
CREATE TRIGGER trg_audit AFTER INSERT OR UPDATE OR DELETE ON public.document_sequences FOR EACH ROW EXECUTE FUNCTION audit.log_change('key,year');;

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

-- Running upgrade 0001 -> 0002

DO $$
    BEGIN
      IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'metrocal_app') THEN
        GRANT USAGE ON SCHEMA public, audit TO metrocal_app;
        GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO metrocal_app;
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO metrocal_app;
        REVOKE ALL ON alembic_version FROM metrocal_app;
        GRANT SELECT ON alembic_version TO metrocal_app;
        GRANT SELECT ON audit.audit_log TO metrocal_app;
        REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON audit.audit_log FROM PUBLIC, metrocal_app;
        ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO metrocal_app;
        ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO metrocal_app;
      END IF;
    END $$;;

UPDATE alembic_version SET version_num='0002' WHERE alembic_version.version_num = '0001';

-- Running upgrade 0002 -> 0003

ALTER TABLE customers ADD COLUMN website VARCHAR(255);

DROP INDEX ix_customers_search;

ALTER TABLE customers DROP COLUMN search_vector;

ALTER TABLE customers ALTER COLUMN vat_number TYPE VARCHAR(50);

ALTER TABLE customers ADD COLUMN search_vector TSVECTOR GENERATED ALWAYS AS (to_tsvector('italian', coalesce(code,'') || ' ' || coalesce(business_name,'') || ' ' || coalesce(vat_number,'') || ' ' || coalesce(notes,''))) STORED;

CREATE INDEX ix_customers_search ON customers USING gin (search_vector);

ALTER TABLE customer_sites ADD COLUMN code VARCHAR(30);

ALTER TABLE customer_sites ADD COLUMN site_type VARCHAR(1);

ALTER TABLE customer_sites ADD COLUMN vat_number VARCHAR(50);

ALTER TABLE customer_sites ADD COLUMN phone VARCHAR(100);

ALTER TABLE customer_sites ADD COLUMN fax VARCHAR(50);

ALTER TABLE customer_sites ADD COLUMN email VARCHAR(255);

ALTER TABLE customer_sites ADD COLUMN manager VARCHAR(150);

ALTER TABLE customer_sites ADD COLUMN notes TEXT;

ALTER TABLE customer_sites ALTER COLUMN name TYPE VARCHAR(255);

ALTER TABLE customer_sites ALTER COLUMN province TYPE VARCHAR(20);

ALTER TABLE customer_sites ADD CONSTRAINT uq_customer_sites_code UNIQUE (code);

ALTER TABLE customer_sites ADD CONSTRAINT ck_customer_sites_site_type CHECK (site_type IN ('L','S') OR site_type IS NULL);

ALTER TABLE instruments ADD COLUMN description VARCHAR(255);

ALTER TABLE instruments ALTER COLUMN serial_number DROP NOT NULL;

ALTER TABLE instruments ALTER COLUMN manufacturer DROP NOT NULL;

ALTER TABLE instruments DROP CONSTRAINT uq_instruments_manufacturer_serial;

CREATE INDEX ix_instruments_serial_number ON instruments (serial_number);

DROP INDEX ix_instruments_search;

ALTER TABLE instruments DROP COLUMN search_vector;

ALTER TABLE instruments ADD COLUMN search_vector TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', coalesce(serial_number,'') || ' ' || coalesce(manufacturer,'') || ' ' || coalesce(model,'') || ' ' || coalesce(internal_code,'') || ' ' || coalesce(location,'') || ' ' || coalesce(description,''))) STORED;

CREATE INDEX ix_instruments_search ON instruments USING gin (search_vector);

ALTER TABLE reference_masses ALTER COLUMN accuracy_class DROP NOT NULL;

ALTER TABLE reference_masses DROP CONSTRAINT ck_reference_masses_class;

ALTER TABLE reference_masses ADD CONSTRAINT ck_reference_masses_class CHECK (accuracy_class IN ('E1','E2','F1','F2','M1','M12','M2','M23','M3') OR accuracy_class IS NULL);

ALTER TABLE reference_mass_certificates ADD COLUMN certificate_type VARCHAR(50);

UPDATE alembic_version SET version_num='0003' WHERE alembic_version.version_num = '0002';

-- Running upgrade 0003 -> 0004

DROP INDEX IF EXISTS ix_customers_search;

ALTER TABLE customers DROP COLUMN IF EXISTS search_vector;

DROP INDEX IF EXISTS ix_instruments_search;

ALTER TABLE instruments DROP COLUMN IF EXISTS search_vector;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customers' AND column_name = 'website') THEN
        ALTER TABLE customers ADD COLUMN website VARCHAR(255);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'customers' AND column_name = 'website'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 255) THEN
        ALTER TABLE customers ALTER COLUMN website TYPE VARCHAR(255);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customers' AND column_name = 'vat_number') THEN
        ALTER TABLE customers ADD COLUMN vat_number VARCHAR(50);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'customers' AND column_name = 'vat_number'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 50) THEN
        ALTER TABLE customers ALTER COLUMN vat_number TYPE VARCHAR(50);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'code') THEN
        ALTER TABLE customer_sites ADD COLUMN code VARCHAR(30);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'code'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 30) THEN
        ALTER TABLE customer_sites ALTER COLUMN code TYPE VARCHAR(30);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'site_type') THEN
        ALTER TABLE customer_sites ADD COLUMN site_type VARCHAR(1);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'site_type'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 1) THEN
        ALTER TABLE customer_sites ALTER COLUMN site_type TYPE VARCHAR(1);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'name') THEN
        ALTER TABLE customer_sites ADD COLUMN name VARCHAR(255);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'name'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 255) THEN
        ALTER TABLE customer_sites ALTER COLUMN name TYPE VARCHAR(255);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'province') THEN
        ALTER TABLE customer_sites ADD COLUMN province VARCHAR(20);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'province'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 20) THEN
        ALTER TABLE customer_sites ALTER COLUMN province TYPE VARCHAR(20);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'vat_number') THEN
        ALTER TABLE customer_sites ADD COLUMN vat_number VARCHAR(50);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'vat_number'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 50) THEN
        ALTER TABLE customer_sites ALTER COLUMN vat_number TYPE VARCHAR(50);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'phone') THEN
        ALTER TABLE customer_sites ADD COLUMN phone VARCHAR(100);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'phone'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 100) THEN
        ALTER TABLE customer_sites ALTER COLUMN phone TYPE VARCHAR(100);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'fax') THEN
        ALTER TABLE customer_sites ADD COLUMN fax VARCHAR(50);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'fax'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 50) THEN
        ALTER TABLE customer_sites ALTER COLUMN fax TYPE VARCHAR(50);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'email') THEN
        ALTER TABLE customer_sites ADD COLUMN email VARCHAR(255);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'email'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 255) THEN
        ALTER TABLE customer_sites ALTER COLUMN email TYPE VARCHAR(255);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'manager') THEN
        ALTER TABLE customer_sites ADD COLUMN manager VARCHAR(150);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'manager'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 150) THEN
        ALTER TABLE customer_sites ALTER COLUMN manager TYPE VARCHAR(150);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'customer_sites' AND column_name = 'notes') THEN
        ALTER TABLE customer_sites ADD COLUMN notes TEXT;
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'instruments' AND column_name = 'description') THEN
        ALTER TABLE instruments ADD COLUMN description VARCHAR(255);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'instruments' AND column_name = 'description'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 255) THEN
        ALTER TABLE instruments ALTER COLUMN description TYPE VARCHAR(255);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'reference_mass_certificates' AND column_name = 'certificate_type') THEN
        ALTER TABLE reference_mass_certificates ADD COLUMN certificate_type VARCHAR(50);
      ELSIF EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'reference_mass_certificates' AND column_name = 'certificate_type'
                      AND character_maximum_length IS NOT NULL AND character_maximum_length < 50) THEN
        ALTER TABLE reference_mass_certificates ALTER COLUMN certificate_type TYPE VARCHAR(50);
      END IF;
    END $$;;

ALTER TABLE instruments ALTER COLUMN serial_number DROP NOT NULL;

ALTER TABLE instruments ALTER COLUMN manufacturer DROP NOT NULL;

ALTER TABLE instruments DROP CONSTRAINT IF EXISTS uq_instruments_manufacturer_serial;

CREATE INDEX IF NOT EXISTS ix_instruments_serial_number ON instruments (serial_number);

DO $$
    BEGIN
      IF NOT EXISTS (
        SELECT 1 FROM pg_index i
        JOIN pg_class t ON t.oid = i.indrelid AND t.relname = 'customer_sites'
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(i.indkey) AND a.attname = 'code'
        WHERE i.indisunique AND i.indnatts = 1) THEN
        ALTER TABLE customer_sites ADD CONSTRAINT uq_customer_sites_code UNIQUE (code);
      END IF;
    END $$;;

DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_customer_sites_site_type') THEN
        ALTER TABLE customer_sites ADD CONSTRAINT ck_customer_sites_site_type CHECK (site_type IN ('L','S') OR site_type IS NULL);
      END IF;
    END $$;;

ALTER TABLE reference_masses ALTER COLUMN accuracy_class DROP NOT NULL;

ALTER TABLE reference_masses DROP CONSTRAINT IF EXISTS ck_reference_masses_class;

ALTER TABLE reference_masses ADD CONSTRAINT ck_reference_masses_class CHECK (accuracy_class IN ('E1','E2','F1','F2','M1','M12','M2','M23','M3') OR accuracy_class IS NULL);

DO $$
        DECLARE c record;
        BEGIN
          FOR c IN SELECT column_name FROM information_schema.columns
                   WHERE table_schema = 'public' AND table_name = 'customers' AND is_nullable = 'NO'
                     AND column_default IS NULL AND is_generated = 'NEVER' AND column_name NOT IN ('business_name', 'code', 'created_at', 'created_by', 'custom_fields', 'deleted_at', 'email', 'id', 'is_active', 'notes', 'pec', 'phone', 'search_vector', 'tax_code', 'updated_at', 'updated_by', 'vat_number', 'version', 'website')
          LOOP
            EXECUTE format('ALTER TABLE customers ALTER COLUMN %%I DROP NOT NULL', c.column_name);
          END LOOP;
        END $$;;

DO $$
        DECLARE c record;
        BEGIN
          FOR c IN SELECT column_name FROM information_schema.columns
                   WHERE table_schema = 'public' AND table_name = 'customer_sites' AND is_nullable = 'NO'
                     AND column_default IS NULL AND is_generated = 'NEVER' AND column_name NOT IN ('address', 'city', 'code', 'country', 'created_at', 'created_by', 'customer_id', 'deleted_at', 'email', 'fax', 'id', 'is_main', 'manager', 'name', 'notes', 'phone', 'province', 'site_type', 'updated_at', 'updated_by', 'vat_number', 'version', 'zip_code')
          LOOP
            EXECUTE format('ALTER TABLE customer_sites ALTER COLUMN %%I DROP NOT NULL', c.column_name);
          END LOOP;
        END $$;;

DO $$
        DECLARE c record;
        BEGIN
          FOR c IN SELECT column_name FROM information_schema.columns
                   WHERE table_schema = 'public' AND table_name = 'instruments' AND is_nullable = 'NO'
                     AND column_default IS NULL AND is_generated = 'NEVER' AND column_name NOT IN ('accuracy_class', 'calibration_interval_months', 'created_at', 'created_by', 'custom_fields', 'customer_id', 'deleted_at', 'description', 'division_d', 'id', 'instrument_type', 'internal_code', 'last_calibration_date', 'location', 'manufacturer', 'max_capacity', 'min_capacity', 'model', 'next_calibration_date', 'notes', 'ranges', 'search_vector', 'serial_number', 'site_id', 'status', 'unit', 'updated_at', 'updated_by', 'verification_e', 'version')
          LOOP
            EXECUTE format('ALTER TABLE instruments ALTER COLUMN %%I DROP NOT NULL', c.column_name);
          END LOOP;
        END $$;;

DO $$
        DECLARE c record;
        BEGIN
          FOR c IN SELECT column_name FROM information_schema.columns
                   WHERE table_schema = 'public' AND table_name = 'reference_masses' AND is_nullable = 'NO'
                     AND column_default IS NULL AND is_generated = 'NEVER' AND column_name NOT IN ('accuracy_class', 'code', 'created_at', 'created_by', 'deleted_at', 'density_kg_m3', 'id', 'material', 'nominal_value', 'notes', 'serial_number', 'set_code', 'status', 'unit', 'updated_at', 'updated_by', 'version')
          LOOP
            EXECUTE format('ALTER TABLE reference_masses ALTER COLUMN %%I DROP NOT NULL', c.column_name);
          END LOOP;
        END $$;;

DO $$
        DECLARE c record;
        BEGIN
          FOR c IN SELECT column_name FROM information_schema.columns
                   WHERE table_schema = 'public' AND table_name = 'reference_mass_certificates' AND is_nullable = 'NO'
                     AND column_default IS NULL AND is_generated = 'NEVER' AND column_name NOT IN ('accreditation_number', 'attachment_id', 'certificate_number', 'certificate_type', 'conventional_mass_correction', 'coverage_factor', 'created_at', 'created_by', 'deleted_at', 'expanded_uncertainty', 'expiry_date', 'id', 'is_current', 'issue_date', 'issuer', 'mass_id', 'updated_at', 'updated_by', 'version')
          LOOP
            EXECUTE format('ALTER TABLE reference_mass_certificates ALTER COLUMN %%I DROP NOT NULL', c.column_name);
          END LOOP;
        END $$;;

DROP INDEX IF EXISTS ix_customers_search;

ALTER TABLE customers DROP COLUMN IF EXISTS search_vector;

ALTER TABLE customers ADD COLUMN search_vector TSVECTOR GENERATED ALWAYS AS (to_tsvector('italian', coalesce(code,'') || ' ' || coalesce(business_name,'') || ' ' || coalesce(vat_number,'') || ' ' || coalesce(notes,''))) STORED;

CREATE INDEX ix_customers_search ON customers USING gin (search_vector);

DROP INDEX IF EXISTS ix_instruments_search;

ALTER TABLE instruments DROP COLUMN IF EXISTS search_vector;

ALTER TABLE instruments ADD COLUMN search_vector TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', coalesce(serial_number,'') || ' ' || coalesce(manufacturer,'') || ' ' || coalesce(model,'') || ' ' || coalesce(internal_code,'') || ' ' || coalesce(location,'') || ' ' || coalesce(description,''))) STORED;

CREATE INDEX ix_instruments_search ON instruments USING gin (search_vector);

UPDATE alembic_version SET version_num='0004' WHERE alembic_version.version_num = '0003';

COMMIT;

