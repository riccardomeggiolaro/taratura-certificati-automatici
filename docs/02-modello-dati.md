# 2. Modello dati PostgreSQL

## 2.1 Convenzioni

- Chiavi primarie **UUID** (`gen_random_uuid()`), adatte a import/migrazioni e a più istanze.
- Colonne comuni (mixin `Entity`): `created_at`, `updated_at`, `created_by`, `updated_by`, `version` (lock ottimistico), `deleted_at` (soft delete: **nessuna cancellazione fisica** dei dati di business).
- Stati come `VARCHAR` + `CHECK` (più semplici da evolvere rispetto agli ENUM PostgreSQL).
- Valori metrologici `NUMERIC(18,9)`: nessun errore di arrotondamento binario in archivio.
- Estendibilità: `custom_fields JSONB` + `custom_field_definitions`; parametri di calcolo in `JSONB` validato.
- Full-text: colonne `tsvector` generate (`GENERATED ALWAYS … STORED`) con indice GIN.
- Schema `audit` separato, scritto solo da trigger.

Lo schema è gestito da **Alembic** (`backend/alembic/versions`); lo script SQL equivalente è in [`db/schema.sql`](../db/schema.sql).

## 2.2 Diagramma ER

```mermaid
erDiagram
  users }o--o{ roles : user_roles
  roles }o--o{ permissions : role_permissions
  ldap_group_mappings }o--|| roles : mappa
  customers ||--o{ customer_sites : ha
  customers ||--o{ customer_contacts : ha
  customer_sites ||--o{ customer_contacts : "riferimento"
  customers ||--o{ instruments : possiede
  customer_sites ||--o{ instruments : ubicato
  reference_masses ||--o{ reference_mass_certificates : "storico certificati"
  users ||--o| technicians : "è"
  technicians ||--o{ technician_qualifications : ha
  technicians ||--o{ technician_authorizations : ha
  customers ||--o{ interventions : riceve
  technicians ||--o{ interventions : assegnato
  interventions ||--o{ intervention_checklist_items : contiene
  checklist_templates ||..o{ intervention_checklist_items : "genera"
  interventions ||--o{ calibrations : include
  instruments ||--o{ calibrations : "tarato in"
  technicians ||--o{ calibrations : esegue
  calculation_profiles ||--o{ calibrations : "parametri"
  calibrations ||--o{ calibration_tests : prove
  calibration_tests ||--o{ calibration_readings : letture
  calibration_readings ||--o{ calibration_reading_masses : "masse usate"
  reference_masses ||--o{ calibration_reading_masses : usata
  reference_mass_certificates ||--o{ calibration_reading_masses : "certificato valido"
  calibrations ||--o{ calibration_reports : "certificati (revisioni)"
  report_templates ||--o{ calibration_reports : "modello (revisione)"
  calibration_reports ||--o| calibration_reports : sostituisce
  attachments ||--o| calibration_reports : PDF
  attachments ||--o| reference_mass_certificates : PDF

  customers {
    uuid id PK
    varchar code UK
    varchar business_name
    tsvector search_vector
  }
  instruments {
    uuid id PK
    uuid customer_id FK
    varchar serial_number
    numeric max_capacity
    numeric division_d
    varchar accuracy_class
    date next_calibration_date
  }
  reference_masses {
    uuid id PK
    varchar code UK
    numeric nominal_value
    varchar accuracy_class
  }
  reference_mass_certificates {
    uuid id PK
    uuid mass_id FK
    date expiry_date
    numeric conventional_mass_correction
    numeric expanded_uncertainty
    bool is_current
  }
  calibrations {
    uuid id PK
    varchar number UK
    varchar status
    jsonb profile_snapshot
    jsonb results
    bool overall_passed
  }
  calibration_reports {
    uuid id PK
    varchar number
    int revision
    varchar status
    varchar sha256
    bool signed
  }
  audit_log {
    bigint id PK
    timestamptz occurred_at
    text username
    text table_name
    text record_id
    text field_name
    text old_value
    text new_value
  }
```

Tabelle di supporto non legate da FK: `attachments` (polimorfica: `entity_type` + `entity_id`), `document_sequences`, `app_settings`, `custom_field_definitions`, `notification_log`, `import_jobs`, `audit.audit_log`.

## 2.3 Vincoli di integrità rilevanti

| Vincolo | Scopo |
|---|---|
| `uq_customer_sites_code` | Codice sede univoco (es. SED-00001) |
| `uq_mass_current_certificate` (indice parziale) | Un solo certificato corrente per massa |
| `uq_report_issued_per_calibration` (indice parziale) | Un solo certificato *in vigore* per taratura |
| `uq_calibration_reports_number_revision` | Numero + revisione univoci |
| `ck_*_status`, `ck_instruments_accuracy_class`, `ck_reference_masses_class` | Domini chiusi |
| `ck_instruments_metrology`, `ck_reference_mass_certificates_uncertainty/dates` | Coerenza metrologica |
| `uq_notification_once` | Una notifica per scadenza e soglia |

## 2.4 Struttura delle tabelle

> Sezione generata dai metadati SQLAlchemy (`app/infrastructure/db/models`).

### `app_settings`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `key` | VARCHAR(100) | no | PK |
| `value` | JSONB | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |

### `attachments`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `entity_type` | VARCHAR(50) | no |  |
| `entity_id` | UUID | no |  |
| `category` | VARCHAR(30) | no |  |
| `filename` | VARCHAR(255) | no |  |
| `content_type` | VARCHAR(100) | no |  |
| `size_bytes` | BIGINT | no |  |
| `sha256` | VARCHAR(64) | no |  |
| `storage_key` | VARCHAR(500) | no | UNIQUE |
| `description` | TEXT | sì |  |
| `deleted_at` | TIMESTAMPTZ | sì |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |

### `calculation_profiles`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `code` | VARCHAR(50) | no | UNIQUE |
| `name` | VARCHAR(150) | no |  |
| `parameters` | JSONB | no |  |
| `is_default` | BOOLEAN | no |  |
| `is_active` | BOOLEAN | no |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

### `calibration_reading_masses`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `reading_id` | UUID | no | PK, FK → `calibration_readings.id` |
| `mass_id` | UUID | no | PK, FK → `reference_masses.id` |
| `certificate_id` | UUID | no | FK → `reference_mass_certificates.id` |

### `calibration_readings`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `test_id` | UUID | no | FK → `calibration_tests.id` |
| `sequence` | INTEGER | no |  |
| `position` | VARCHAR(20) | sì |  |
| `indication` | NUMERIC(18, 9) | no |  |
| `zero_indication` | NUMERIC(18, 9) | sì |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

### `calibration_reports`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `calibration_id` | UUID | no | FK → `calibrations.id` |
| `number` | VARCHAR(30) | no |  |
| `revision` | INTEGER | no |  |
| `status` | VARCHAR(20) | no |  |
| `template_id` | UUID | no | FK → `report_templates.id` |
| `attachment_id` | UUID | no | FK → `attachments.id` |
| `sha256` | VARCHAR(64) | no |  |
| `signed` | BOOLEAN | no |  |
| `signed_by` | VARCHAR(100) | sì |  |
| `signed_at` | TIMESTAMPTZ | sì |  |
| `issued_by` | VARCHAR(100) | no |  |
| `issued_at` | TIMESTAMPTZ | no |  |
| `revision_reason` | TEXT | sì |  |
| `supersedes_id` | UUID | sì | FK → `calibration_reports.id` |
| `revoked_reason` | TEXT | sì |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

UNIQUE (number, revision); CHECK `status IN ('issued','superseded','revoked')`; indice UNIQUE `uq_report_issued_per_calibration` WHERE `status = 'issued'`

### `calibration_tests`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `calibration_id` | UUID | no | FK → `calibrations.id` |
| `test_type` | VARCHAR(20) | no |  |
| `sequence` | INTEGER | no |  |
| `load` | NUMERIC(18, 9) | sì |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

CHECK `test_type IN ('repeatability','eccentricity','indication')`

### `calibrations`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `number` | VARCHAR(30) | no | UNIQUE |
| `intervention_id` | UUID | sì | FK → `interventions.id` |
| `instrument_id` | UUID | no | FK → `instruments.id` |
| `technician_id` | UUID | no | FK → `technicians.id` |
| `calibration_date` | DATE | no |  |
| `place` | VARCHAR(20) | no |  |
| `temperature_start` | NUMERIC(6, 2) | sì |  |
| `temperature_end` | NUMERIC(6, 2) | sì |  |
| `humidity` | NUMERIC(5, 2) | sì |  |
| `pressure_hpa` | NUMERIC(7, 2) | sì |  |
| `adjustment_performed` | BOOLEAN | no |  |
| `profile_id` | UUID | no | FK → `calculation_profiles.id` |
| `profile_snapshot` | JSONB | sì |  |
| `instrument_snapshot` | JSONB | sì |  |
| `results` | JSONB | sì |  |
| `engine_version` | VARCHAR(20) | sì |  |
| `overall_passed` | BOOLEAN | sì |  |
| `status` | VARCHAR(20) | no |  |
| `calculated_at` | TIMESTAMPTZ | sì |  |
| `reviewed_by` | VARCHAR(100) | sì |  |
| `reviewed_at` | TIMESTAMPTZ | sì |  |
| `approved_by` | VARCHAR(100) | sì |  |
| `approved_at` | TIMESTAMPTZ | sì |  |
| `notes` | TEXT | sì |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

CHECK `place IN ('on_site','laboratory')`; CHECK `status IN ('draft', 'calculated', 'reviewed', 'approved', 'cancelled')`

### `checklist_templates`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `code` | VARCHAR(50) | no | UNIQUE |
| `name` | VARCHAR(150) | no |  |
| `items` | JSONB | no |  |
| `is_active` | BOOLEAN | no |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

### `custom_field_definitions`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `entity_type` | VARCHAR(50) | no |  |
| `key` | VARCHAR(50) | no |  |
| `label` | VARCHAR(150) | no |  |
| `field_type` | VARCHAR(20) | no |  |
| `options` | JSONB | no |  |
| `required` | BOOLEAN | no |  |
| `position` | INTEGER | no |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

### `customer_contacts`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `customer_id` | UUID | no | FK → `customers.id` |
| `site_id` | UUID | sì | FK → `customer_sites.id` |
| `full_name` | VARCHAR(150) | no |  |
| `job_title` | VARCHAR(100) | sì |  |
| `email` | VARCHAR(255) | sì |  |
| `phone` | VARCHAR(50) | sì |  |
| `receives_notifications` | BOOLEAN | no |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

### `customer_sites`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `customer_id` | UUID | no | FK → `customers.id` |
| `code` | VARCHAR(30) | sì | UNIQUE |
| `site_type` | VARCHAR(1) | sì |  |
| `name` | VARCHAR(255) | no |  |
| `address` | VARCHAR(255) | sì |  |
| `city` | VARCHAR(100) | sì |  |
| `province` | VARCHAR(20) | sì |  |
| `zip_code` | VARCHAR(10) | sì |  |
| `country` | VARCHAR(2) | no |  |
| `vat_number` | VARCHAR(50) | sì |  |
| `phone` | VARCHAR(100) | sì |  |
| `fax` | VARCHAR(50) | sì |  |
| `email` | VARCHAR(255) | sì |  |
| `manager` | VARCHAR(150) | sì |  |
| `notes` | TEXT | sì |  |
| `is_main` | BOOLEAN | no |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

### `customers`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `code` | VARCHAR(30) | no | UNIQUE |
| `business_name` | VARCHAR(255) | no |  |
| `vat_number` | VARCHAR(50) | sì |  |
| `website` | VARCHAR(255) | sì |  |
| `tax_code` | VARCHAR(20) | sì |  |
| `email` | VARCHAR(255) | sì |  |
| `pec` | VARCHAR(255) | sì |  |
| `phone` | VARCHAR(50) | sì |  |
| `notes` | TEXT | sì |  |
| `is_active` | BOOLEAN | no |  |
| `custom_fields` | JSONB | no |  |
| `search_vector` | TSVECTOR | no | calcolata (full-text) |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

indice `ix_customers_search` (GIN)

### `document_sequences`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `key` | VARCHAR(30) | no | PK |
| `year` | INTEGER | no | PK |
| `last_value` | INTEGER | no |  |
| `prefix` | VARCHAR(20) | no |  |
| `pad` | INTEGER | no |  |

### `import_jobs`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `source` | VARCHAR(20) | no |  |
| `target` | VARCHAR(50) | no |  |
| `filename` | VARCHAR(255) | no |  |
| `mapping` | JSONB | no |  |
| `dry_run` | BOOLEAN | no |  |
| `status` | VARCHAR(20) | no |  |
| `rows_total` | INTEGER | no |  |
| `rows_ok` | INTEGER | no |  |
| `rows_error` | INTEGER | no |  |
| `errors` | JSONB | no |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |

### `instruments`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `customer_id` | UUID | no | FK → `customers.id` |
| `site_id` | UUID | sì | FK → `customer_sites.id` |
| `internal_code` | VARCHAR(50) | sì |  |
| `serial_number` | VARCHAR(100) | sì |  |
| `manufacturer` | VARCHAR(100) | sì |  |
| `description` | VARCHAR(255) | sì |  |
| `model` | VARCHAR(100) | sì |  |
| `instrument_type` | VARCHAR(50) | no |  |
| `unit` | VARCHAR(10) | no |  |
| `max_capacity` | NUMERIC(18, 9) | no |  |
| `min_capacity` | NUMERIC(18, 9) | sì |  |
| `division_d` | NUMERIC(18, 9) | no |  |
| `verification_e` | NUMERIC(18, 9) | sì |  |
| `accuracy_class` | VARCHAR(4) | sì |  |
| `ranges` | JSONB | no |  |
| `location` | VARCHAR(255) | sì |  |
| `calibration_interval_months` | INTEGER | no |  |
| `last_calibration_date` | DATE | sì |  |
| `next_calibration_date` | DATE | sì |  |
| `status` | VARCHAR(20) | no |  |
| `notes` | TEXT | sì |  |
| `custom_fields` | JSONB | no |  |
| `search_vector` | TSVECTOR | no | calcolata (full-text) |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

CHECK `accuracy_class IN ('I','II','III','IIII') OR accuracy_class IS NULL`; CHECK `status IN ('active','out_of_service','retired')`; CHECK `max_capacity > 0 AND division_d > 0`; indice `ix_instruments_serial_number`; indice `ix_instruments_search` (GIN).
Matricola e costruttore facoltativi e non univoci (nel parco reale esistono duplicati). `internal_code` = matricola utilizzatore, `description` = «Tipo», `ranges` = campi multipli `[{max_capacity, division_d, unit}]`.

### `intervention_checklist_items`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `intervention_id` | UUID | no | FK → `interventions.id` |
| `position` | INTEGER | no |  |
| `label` | VARCHAR(255) | no |  |
| `required` | BOOLEAN | no |  |
| `checked` | BOOLEAN | no |  |
| `note` | TEXT | sì |  |
| `checked_by` | VARCHAR(100) | sì |  |
| `checked_at` | TIMESTAMPTZ | sì |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

### `interventions`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `number` | VARCHAR(30) | no | UNIQUE |
| `customer_id` | UUID | no | FK → `customers.id` |
| `site_id` | UUID | sì | FK → `customer_sites.id` |
| `technician_id` | UUID | sì | FK → `technicians.id` |
| `planned_date` | DATE | no |  |
| `planned_duration_hours` | INTEGER | sì |  |
| `status` | VARCHAR(20) | no |  |
| `description` | TEXT | sì |  |
| `activity_report` | TEXT | sì |  |
| `started_at` | TIMESTAMPTZ | sì |  |
| `completed_at` | TIMESTAMPTZ | sì |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

CHECK `status IN ('planned','in_progress','completed','cancelled')`

### `ldap_group_mappings`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `group_dn` | VARCHAR(500) | no | UNIQUE |
| `role_id` | UUID | no | FK → `roles.id` |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |

### `notification_log`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `entity_type` | VARCHAR(50) | no |  |
| `entity_id` | UUID | no |  |
| `due_date` | DATE | no |  |
| `threshold_days` | INTEGER | no |  |
| `recipients` | TEXT | no |  |
| `sent_at` | TIMESTAMPTZ | no |  |
| `success` | BOOLEAN | no |  |
| `error` | TEXT | sì |  |
| `id` | UUID | no | PK |

indice UNIQUE `uq_notification_once`

### `permissions`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `code` | VARCHAR(64) | no | PK |
| `description` | VARCHAR(255) | sì |  |

### `reference_mass_certificates`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `mass_id` | UUID | no | FK → `reference_masses.id` |
| `certificate_number` | VARCHAR(100) | no |  |
| `certificate_type` | VARCHAR(50) | sì |  |
| `issuer` | VARCHAR(200) | no |  |
| `accreditation_number` | VARCHAR(50) | sì |  |
| `issue_date` | DATE | no |  |
| `expiry_date` | DATE | no |  |
| `conventional_mass_correction` | NUMERIC(18, 9) | no |  |
| `expanded_uncertainty` | NUMERIC(18, 9) | no |  |
| `coverage_factor` | NUMERIC(6, 3) | no |  |
| `is_current` | BOOLEAN | no |  |
| `attachment_id` | UUID | sì | FK → `attachments.id` |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

CHECK `expiry_date > issue_date`; CHECK `expanded_uncertainty >= 0 AND coverage_factor > 0`; indice UNIQUE `uq_mass_current_certificate` WHERE `is_current AND deleted_at IS NULL`

### `reference_masses`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `code` | VARCHAR(50) | no | UNIQUE |
| `serial_number` | VARCHAR(100) | sì |  |
| `set_code` | VARCHAR(50) | sì |  |
| `nominal_value` | NUMERIC(18, 9) | no |  |
| `unit` | VARCHAR(10) | no |  |
| `accuracy_class` | VARCHAR(4) | sì |  |
| `material` | VARCHAR(50) | sì |  |
| `density_kg_m3` | NUMERIC(10, 2) | sì |  |
| `status` | VARCHAR(20) | no |  |
| `notes` | TEXT | sì |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

CHECK `status IN ('active','in_calibration','out_of_service','retired')`; CHECK `accuracy_class IN ('E1','E2','F1','F2','M1','M12','M2','M23','M3') OR accuracy_class IS NULL` (NULL = classe non definita)

### `report_templates`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `code` | VARCHAR(50) | no |  |
| `revision` | INTEGER | no |  |
| `name` | VARCHAR(150) | no |  |
| `content_html` | TEXT | no |  |
| `is_active` | BOOLEAN | no |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

UNIQUE (code, revision)

### `role_permissions`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `role_id` | UUID | no | PK, FK → `roles.id` |
| `permission_code` | VARCHAR(64) | no | PK, FK → `permissions.code` |

### `roles`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `code` | VARCHAR(50) | no | UNIQUE |
| `name` | VARCHAR(100) | no |  |
| `description` | TEXT | sì |  |
| `is_system` | BOOLEAN | no |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |

### `technician_authorizations`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `technician_id` | UUID | no | FK → `technicians.id` |
| `activity` | VARCHAR(30) | no |  |
| `instrument_type` | VARCHAR(50) | sì |  |
| `accuracy_classes` | VARCHAR(30) | sì |  |
| `max_capacity_limit` | NUMERIC(18, 6) | sì |  |
| `unit` | VARCHAR(10) | sì |  |
| `authorized_by` | VARCHAR(150) | no |  |
| `valid_from` | DATE | no |  |
| `valid_to` | DATE | sì |  |
| `revoked` | BOOLEAN | no |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

CHECK `activity IN ('calibrate','review','approve','sign')`

### `technician_qualifications`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `technician_id` | UUID | no | FK → `technicians.id` |
| `kind` | VARCHAR(20) | no |  |
| `name` | VARCHAR(200) | no |  |
| `level` | VARCHAR(50) | sì |  |
| `issuer` | VARCHAR(200) | sì |  |
| `issued_on` | DATE | sì |  |
| `expires_on` | DATE | sì |  |
| `notes` | TEXT | sì |  |
| `attachment_id` | UUID | sì | FK → `attachments.id` |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

CHECK `kind IN ('competence','qualification','training')`

### `technicians`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `user_id` | UUID | sì | FK → `users.id`, UNIQUE |
| `employee_code` | VARCHAR(30) | sì | UNIQUE |
| `first_name` | VARCHAR(100) | no |  |
| `last_name` | VARCHAR(100) | no |  |
| `email` | VARCHAR(255) | sì |  |
| `phone` | VARCHAR(50) | sì |  |
| `is_active` | BOOLEAN | no |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

### `user_roles`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `user_id` | UUID | no | PK, FK → `users.id` |
| `role_id` | UUID | no | PK, FK → `roles.id` |

### `users`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `username` | VARCHAR(100) | no | UNIQUE |
| `display_name` | VARCHAR(200) | no |  |
| `email` | VARCHAR(255) | sì |  |
| `auth_source` | VARCHAR(10) | no |  |
| `password_hash` | VARCHAR(255) | sì |  |
| `is_active` | BOOLEAN | no |  |
| `last_login_at` | TIMESTAMPTZ | sì |  |
| `id` | UUID | no | PK |
| `created_at` | TIMESTAMPTZ | no |  |
| `updated_at` | TIMESTAMPTZ | no |  |
| `created_by` | VARCHAR(100) | sì |  |
| `updated_by` | VARCHAR(100) | sì |  |
| `version` | INTEGER | no | lock ottimistico |
| `deleted_at` | TIMESTAMPTZ | sì |  |

indice UNIQUE `ix_users_username`

### `audit.audit_log`

| Colonna | Tipo | Null | Note |
|---|---|---|---|
| `id` | BIGSERIAL | no | PK |
| `occurred_at` | TIMESTAMPTZ | no | `clock_timestamp()` |
| `txid` | BIGINT | no | id transazione (raggruppa le modifiche di un'operazione) |
| `user_id`, `username` | TEXT | sì | da `set_config('app.*')`, altrimenti utente DB |
| `client_ip`, `request_id` | TEXT | sì | correlazione con i log applicativi |
| `table_name`, `record_id` | TEXT | no | record id = PK (anche composta, separata da `\|`) |
| `action` | TEXT | no | INSERT / UPDATE / DELETE |
| `field_name`, `old_value`, `new_value` | TEXT | sì | UPDATE: una riga per campo; INSERT/DELETE: riga intera in JSON |
