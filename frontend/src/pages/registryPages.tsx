import { useState } from "react";
import { IconButton, Tooltip } from "@mui/material";
import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import DoneAllIcon from "@mui/icons-material/DoneAll";
import NoteAddIcon from "@mui/icons-material/NoteAdd";
import VerifiedIcon from "@mui/icons-material/Verified";
import { useQueryClient } from "@tanstack/react-query";
import dayjs from "dayjs";
import { api, errorMessage } from "@/api/client";
import type { Customer, Instrument, Intervention, ReferenceMass, Technician } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import FormDialog from "@/components/FormDialog";
import ResourcePage from "@/components/ResourcePage";
import StatusChip from "@/components/StatusChip";

const fmtDate = (v?: string | null) => (v ? dayjs(v).format("DD/MM/YYYY") : "—");
const customerRef = { resource: "customers", label: (r: Record<string, unknown>) => `${r.code} — ${r.business_name}` };
const techRef = { resource: "technicians", label: (r: Record<string, unknown>) => `${r.first_name} ${r.last_name}` };

// ------------------------------------------------------------------ clienti
export function CustomersPage() {
  return (
    <ResourcePage<Customer>
      title="Clienti" resource="customers" table="customers" permWrite="customers:write"
      columns={[
        { field: "code", headerName: "Codice", width: 110 },
        { field: "business_name", headerName: "Ragione sociale", flex: 1 },
        { field: "vat_number", headerName: "P.IVA", width: 140 },
        { field: "sites", headerName: "Sedi", width: 90, valueGetter: (_v, r) => r.sites.length },
        { field: "email", headerName: "Email", width: 220 },
        { field: "is_active", headerName: "Attivo", type: "boolean", width: 80 },
      ]}
      fields={[
        { name: "code", label: "Codice", required: true, createOnly: true, width: 4 },
        { name: "business_name", label: "Ragione sociale", required: true, width: 8 },
        { name: "vat_number", label: "Partita IVA", width: 4 },
        { name: "tax_code", label: "Codice fiscale", width: 4 },
        { name: "phone", label: "Telefono", width: 4 },
        { name: "email", label: "Email", type: "email" },
        { name: "pec", label: "PEC", type: "email" },
        { name: "notes", label: "Note", type: "textarea", width: 12 },
        { name: "is_active", label: "Attivo", type: "bool" },
      ]}
    />
  );
}

// ------------------------------------------------------------------ strumenti
export function InstrumentsPage() {
  return (
    <ResourcePage<Instrument>
      title="Strumenti di pesatura" resource="instruments" table="instruments" permWrite="instruments:write"
      columns={[
        { field: "serial_number", headerName: "Matricola", width: 140 },
        { field: "manufacturer", headerName: "Marca", width: 130 },
        { field: "model", headerName: "Modello", width: 130 },
        { field: "customer_name", headerName: "Cliente", flex: 1 },
        { field: "max_capacity", headerName: "Portata", width: 110, valueGetter: (_v, r) => `${Number(r.max_capacity)} ${r.unit}` },
        { field: "division_d", headerName: "d", width: 90, valueGetter: (_v, r) => `${Number(r.division_d)} ${r.unit}` },
        { field: "accuracy_class", headerName: "Classe", width: 70 },
        { field: "last_calibration_date", headerName: "Ultima tar.", width: 110, valueFormatter: (v) => fmtDate(v) },
        { field: "next_calibration_date", headerName: "Prossima tar.", width: 120, valueFormatter: (v) => fmtDate(v),
          cellClassName: (p) => (p.value && dayjs(p.value as string).isBefore(dayjs()) ? "overdue" : "") },
        { field: "status", headerName: "Stato", width: 120, renderCell: (p) => <StatusChip status={p.value} /> },
      ]}
      fields={[
        { name: "customer_id", label: "Cliente", type: "ref", ref: customerRef, required: true, createOnly: true, width: 12 },
        { name: "serial_number", label: "Matricola", required: true, createOnly: true, width: 4 },
        { name: "manufacturer", label: "Marca", required: true, createOnly: true, width: 4 },
        { name: "model", label: "Modello", width: 4 },
        { name: "internal_code", label: "Codice interno", width: 4 },
        { name: "unit", label: "Unità", type: "select", width: 4, options: ["mg", "g", "kg", "t"].map((u) => ({ value: u, label: u })) },
        { name: "accuracy_class", label: "Classe", type: "select", width: 4, options: ["I", "II", "III", "IIII"].map((c) => ({ value: c, label: c })) },
        { name: "max_capacity", label: "Portata max", type: "number", required: true, width: 4 },
        { name: "min_capacity", label: "Portata min", type: "number", width: 4 },
        { name: "division_d", label: "Divisione d", type: "number", required: true, width: 4 },
        { name: "verification_e", label: "Divisione di verifica e", type: "number", width: 4 },
        { name: "calibration_interval_months", label: "Periodicità (mesi)", type: "number", width: 4 },
        { name: "next_calibration_date", label: "Prossima taratura", type: "date", width: 4 },
        { name: "location", label: "Ubicazione", width: 12 },
        { name: "status", label: "Stato", type: "select", options: [
          { value: "active", label: "Attivo" }, { value: "out_of_service", label: "Fuori servizio" }, { value: "retired", label: "Dismesso" }] },
        { name: "notes", label: "Note", type: "textarea", width: 12 },
      ]}
    />
  );
}

// ------------------------------------------------------------------ masse campione
export function MassesPage() {
  const { can } = useAuth();
  const qc = useQueryClient();
  const [certFor, setCertFor] = useState<ReferenceMass | null>(null);
  return (
    <>
      <ResourcePage<ReferenceMass>
        title="Masse campione" resource="reference-masses" table="reference_masses" permWrite="masses:write"
        columns={[
          { field: "code", headerName: "Codice", width: 120 },
          { field: "nominal_value", headerName: "Nominale", width: 120, valueGetter: (_v, r) => `${Number(r.nominal_value)} ${r.unit}` },
          { field: "accuracy_class", headerName: "Classe", width: 80 },
          { field: "set_code", headerName: "Serie", width: 110 },
          { field: "cert", headerName: "Certificato vigente", flex: 1,
            valueGetter: (_v, r) => r.certificates.find((c) => c.is_current)?.certificate_number ?? "—" },
          { field: "expiry", headerName: "Scadenza", width: 120,
            valueGetter: (_v, r) => fmtDate(r.certificates.find((c) => c.is_current)?.expiry_date) },
          { field: "history", headerName: "Storico cert.", width: 110, valueGetter: (_v, r) => r.certificates.length },
          { field: "status", headerName: "Stato", width: 120, renderCell: (p) => <StatusChip status={p.value} /> },
        ]}
        rowActions={(row) => can("masses:write") && (
          <Tooltip title="Nuovo certificato"><IconButton size="small" onClick={() => setCertFor(row)}><NoteAddIcon fontSize="small" /></IconButton></Tooltip>
        )}
        fields={[
          { name: "code", label: "Codice", required: true, createOnly: true, width: 4 },
          { name: "nominal_value", label: "Valore nominale", type: "number", required: true, createOnly: true, width: 4 },
          { name: "unit", label: "Unità", type: "select", createOnly: true, width: 4, options: ["mg", "g", "kg"].map((u) => ({ value: u, label: u })) },
          { name: "accuracy_class", label: "Classe OIML R111", type: "select", required: true, createOnly: true, width: 4,
            options: ["E1", "E2", "F1", "F2", "M1", "M12", "M2", "M23", "M3"].map((c) => ({ value: c, label: c })) },
          { name: "serial_number", label: "Matricola", width: 4 },
          { name: "set_code", label: "Serie/cassetta", width: 4 },
          { name: "material", label: "Materiale", width: 4 },
          { name: "density_kg_m3", label: "Densità (kg/m³)", type: "number", width: 4 },
          { name: "status", label: "Stato", type: "select", width: 4, options: [
            { value: "active", label: "Attiva" }, { value: "in_calibration", label: "In taratura" },
            { value: "out_of_service", label: "Fuori servizio" }, { value: "retired", label: "Dismessa" }] },
        ]}
      />
      <FormDialog
        open={!!certFor} title={`Nuovo certificato — massa ${certFor?.code ?? ""}`}
        fields={[
          { name: "certificate_number", label: "N° certificato", required: true },
          { name: "issuer", label: "Emesso da (Centro LAT)", required: true },
          { name: "accreditation_number", label: "N° accreditamento" },
          { name: "issue_date", label: "Data emissione", type: "date", required: true, width: 4 },
          { name: "expiry_date", label: "Scadenza", type: "date", required: true, width: 4 },
          { name: "coverage_factor", label: "k", type: "number", width: 4 },
          { name: "conventional_mass_correction", label: `Correzione δm_c (${certFor?.unit ?? ""})`, type: "number" },
          { name: "expanded_uncertainty", label: `Incertezza estesa U (${certFor?.unit ?? ""})`, type: "number", required: true },
        ]}
        initial={{ coverage_factor: "2", conventional_mass_correction: "0" }}
        onClose={() => setCertFor(null)}
        onSubmit={async (v) => {
          try {
            await api.post(`/reference-masses/${certFor!.id}/certificates`, v);
            await qc.invalidateQueries({ queryKey: ["reference-masses"] });
          } catch (e) { throw new Error(errorMessage(e)); }
        }}
      />
    </>
  );
}

// ------------------------------------------------------------------ tecnici
export function TechniciansPage() {
  const { can } = useAuth();
  const qc = useQueryClient();
  const [authFor, setAuthFor] = useState<Technician | null>(null);
  return (
    <>
      <ResourcePage<Technician>
        title="Tecnici" resource="technicians" table="technicians" permWrite="technicians:write"
        columns={[
          { field: "employee_code", headerName: "Matricola", width: 110 },
          { field: "last_name", headerName: "Cognome", width: 160 },
          { field: "first_name", headerName: "Nome", width: 160 },
          { field: "email", headerName: "Email", flex: 1 },
          { field: "auths", headerName: "Autorizzazioni attive", width: 220,
            valueGetter: (_v, r) => r.authorizations.filter((a) => !a.revoked && (!a.valid_to || dayjs(a.valid_to).isAfter(dayjs())))
              .map((a) => `${a.activity}${a.accuracy_classes ? ` (${a.accuracy_classes})` : ""}`).join(", ") || "—" },
          { field: "quals", headerName: "Qualifiche", width: 100, valueGetter: (_v, r) => r.qualifications.length },
          { field: "is_active", headerName: "Attivo", type: "boolean", width: 80 },
        ]}
        rowActions={(row) => can("technicians:write") && (
          <Tooltip title="Aggiungi autorizzazione"><IconButton size="small" onClick={() => setAuthFor(row)}><VerifiedIcon fontSize="small" /></IconButton></Tooltip>
        )}
        fields={[
          { name: "first_name", label: "Nome", required: true, createOnly: true },
          { name: "last_name", label: "Cognome", required: true, createOnly: true },
          { name: "employee_code", label: "Matricola dipendente", createOnly: true, width: 4 },
          { name: "email", label: "Email", type: "email", width: 4 },
          { name: "phone", label: "Telefono", width: 4 },
          { name: "is_active", label: "Attivo", type: "bool" },
        ]}
      />
      <FormDialog
        open={!!authFor} title={`Autorizzazione — ${authFor ? `${authFor.first_name} ${authFor.last_name}` : ""}`}
        fields={[
          { name: "activity", label: "Attività", type: "select", required: true, options: [
            { value: "calibrate", label: "Esecuzione tarature" }, { value: "review", label: "Riesame" },
            { value: "approve", label: "Approvazione" }, { value: "sign", label: "Firma certificati" }] },
          { name: "accuracy_classes", label: "Classi (es. II,III)" },
          { name: "max_capacity_limit", label: "Portata massima autorizzata", type: "number", width: 4 },
          { name: "unit", label: "Unità", width: 4 },
          { name: "authorized_by", label: "Autorizzato da", required: true, width: 4 },
          { name: "valid_from", label: "Valida dal", type: "date", required: true },
          { name: "valid_to", label: "Valida fino al", type: "date" },
        ]}
        initial={{ valid_from: dayjs().format("YYYY-MM-DD") }}
        onClose={() => setAuthFor(null)}
        onSubmit={async (v) => {
          await api.post(`/technicians/${authFor!.id}/authorizations`, v);
          await qc.invalidateQueries({ queryKey: ["technicians"] });
        }}
      />
    </>
  );
}

// ------------------------------------------------------------------ interventi
export function InterventionsPage() {
  const { can } = useAuth();
  const qc = useQueryClient();
  const act = async (row: Intervention, action: string) => {
    try {
      await api.post(`/interventions/${row.id}/${action}`, { version: row.version });
      await qc.invalidateQueries({ queryKey: ["interventions"] });
    } catch (e) { alert(errorMessage(e)); }
  };
  return (
    <ResourcePage<Intervention>
      title="Interventi" resource="interventions" table="interventions" permWrite="interventions:plan"
      columns={[
        { field: "number", headerName: "Numero", width: 150 },
        { field: "planned_date", headerName: "Data", width: 110, valueFormatter: (v) => fmtDate(v) },
        { field: "customer_name", headerName: "Cliente", flex: 1 },
        { field: "technician_name", headerName: "Tecnico", width: 170 },
        { field: "checklist", headerName: "Checklist", width: 100,
          valueGetter: (_v, r) => `${r.checklist.filter((c) => c.checked).length}/${r.checklist.length}` },
        { field: "status", headerName: "Stato", width: 120, renderCell: (p) => <StatusChip status={p.value} /> },
      ]}
      rowActions={(row) => can("interventions:write") && (
        <>
          {row.status === "planned" && <Tooltip title="Avvia"><IconButton size="small" onClick={() => act(row, "start")}><PlayArrowIcon fontSize="small" /></IconButton></Tooltip>}
          {row.status === "in_progress" && <Tooltip title="Completa"><IconButton size="small" onClick={() => act(row, "complete")}><DoneAllIcon fontSize="small" /></IconButton></Tooltip>}
        </>
      )}
      fields={[
        { name: "customer_id", label: "Cliente", type: "ref", ref: customerRef, required: true, createOnly: true, width: 12 },
        { name: "technician_id", label: "Tecnico assegnato", type: "ref", ref: techRef },
        { name: "planned_date", label: "Data pianificata", type: "date", required: true, width: 4 },
        { name: "planned_duration_hours", label: "Durata (ore)", type: "number", width: 4 },
        { name: "checklist_template_id", label: "Checklist", type: "ref", createOnly: true,
          ref: { resource: "checklist-templates", label: (r) => `${r.code} — ${r.name}` } },
        { name: "description", label: "Descrizione attività", type: "textarea", width: 12 },
      ]}
    />
  );
}
