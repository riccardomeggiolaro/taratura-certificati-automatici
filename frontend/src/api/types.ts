export type UUID = string;

export interface Page<T> { items: T[]; total: number; offset: number; limit: number }

export interface Entity {
  id: UUID;
  version: number;
  created_at: string;
  updated_at: string;
  created_by?: string | null;
  updated_by?: string | null;
}

export interface User {
  id: UUID; username: string; display_name: string; email: string | null; auth_source: "ldap" | "local";
  is_active: boolean; last_login_at: string | null; version: number; roles: string[]; permissions: string[];
}

export interface Role { id: UUID; code: string; name: string; description?: string | null; is_system: boolean; permissions: string[] }

export interface CustomerSite extends Entity {
  customer_id: UUID; customer_code?: string | null; customer_name?: string | null; code?: string | null;
  site_type?: "L" | "S" | null; name: string; address?: string | null; zip_code?: string | null; city?: string | null;
  province?: string | null; vat_number?: string | null; phone?: string | null; fax?: string | null;
  email?: string | null; manager?: string | null; notes?: string | null; is_main: boolean;
}

export interface Customer extends Entity {
  code: string; business_name: string; vat_number?: string | null; website?: string | null; email?: string | null;
  phone?: string | null; is_active: boolean; sites: CustomerSite[];
  contacts: ({ id: UUID; full_name: string; email?: string | null })[];
}

export interface InstrumentRange { max_capacity: string; division_d: string; unit: string }

export interface Instrument extends Entity {
  customer_id: UUID; customer_name?: string; site_id?: UUID | null; site_code?: string | null; site_name?: string | null;
  serial_number?: string | null; manufacturer?: string | null; model?: string | null; description?: string | null;
  internal_code?: string | null; unit: string; max_capacity: string; division_d: string; verification_e?: string | null;
  ranges: InstrumentRange[]; accuracy_class?: string | null; location?: string | null; notes?: string | null;
  status: string; calibration_interval_months: number;
  last_calibration_date?: string | null; next_calibration_date?: string | null;
}

export interface MassCertificate extends Entity {
  certificate_number: string; certificate_type?: string | null; issuer: string; issue_date: string; expiry_date: string;
  conventional_mass_correction: string; expanded_uncertainty: string; coverage_factor: string; is_current: boolean;
}

export interface ReferenceMass extends Entity {
  code: string; nominal_value: string; unit: string; accuracy_class?: string | null; set_code?: string | null;
  serial_number?: string | null; notes?: string | null; status: string; certificates: MassCertificate[];
}

export interface Technician extends Entity {
  first_name: string; last_name: string; employee_code?: string | null; email?: string | null; is_active: boolean;
  qualifications: { id: UUID; kind: string; name: string; expires_on?: string | null }[];
  authorizations: { id: UUID; activity: string; accuracy_classes?: string | null; max_capacity_limit?: string | null; valid_from: string; valid_to?: string | null; revoked: boolean }[];
}

export interface Intervention extends Entity {
  number: string; customer_id: UUID; customer_name?: string; technician_id?: UUID | null; technician_name?: string | null;
  planned_date: string; status: string; description?: string | null;
  checklist: { id: UUID; version: number; label: string; required: boolean; checked: boolean; note?: string | null }[];
}

export interface PointResult {
  reference_value: number; indication: number; error: number; u_combined: number; k: number;
  expanded_uncertainty: number; mpe: number | null; passed: boolean | null; nu_eff: number | string;
}

export interface CalibrationResults {
  points: PointResult[];
  repeatability: { load: number; n: number; mean: number; std_dev: number; range: number; mpe: number | null; passed: boolean | null;
    indications?: number[]; standard_uncertainty?: number; mpe_divisions?: number | null }[];
  eccentricity: { load: number; deviations: Record<string, number>; max_abs_deviation: number; mpe: number | null; passed: boolean | null } | null;
  linearity_max_deviation: number | null;
  uncertainty_function: { alpha: number; beta: number } | null;
  overall_passed: boolean | null;
  warnings: string[];
  masses_used: { code: string; nominal: string; unit: string; certificate: string; expiry_date: string }[];
}

export interface Reading { sequence: number; position: string | null; indication: string; zero_indication: string | null }

export interface Calibration extends Entity {
  number: string; instrument_id: UUID; technician_id: UUID; intervention_id?: UUID | null; profile_id: UUID;
  calibration_date: string; place: string; temperature_start?: string | null; temperature_end?: string | null;
  humidity?: string | null; status: "draft" | "calculated" | "reviewed" | "approved" | "cancelled";
  overall_passed: boolean | null; results: CalibrationResults | null; reviewed_by?: string | null; approved_by?: string | null;
  notes?: string | null;
  tests: { id: UUID; test_type: "repeatability" | "eccentricity" | "indication"; load: string | null; readings: (Reading & { mass_ids?: UUID[] })[] }[];
}

export interface Report extends Entity {
  calibration_id: UUID; number: string; revision: number; status: "issued" | "superseded" | "revoked";
  signed: boolean; signed_by?: string | null; issued_by: string; issued_at: string; sha256: string;
  revision_reason?: string | null; revoked_reason?: string | null;
}

export interface AuditEntry {
  id: number; occurred_at: string; username: string | null; client_ip: string | null; table_name: string;
  record_id: string; action: "INSERT" | "UPDATE" | "DELETE"; field_name: string | null; old_value: string | null; new_value: string | null;
}

export interface Deadline {
  kind: string; entity_id: UUID; due_date: string; days_left: number; title: string; customer_name?: string | null;
}
