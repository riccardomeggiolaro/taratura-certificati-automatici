import { useState } from "react";
import { Button, IconButton, Tooltip } from "@mui/material";
import { useNavigate } from "react-router-dom";
import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import DoneAllIcon from "@mui/icons-material/DoneAll";
import NoteAddIcon from "@mui/icons-material/NoteAdd";
import VerifiedIcon from "@mui/icons-material/Verified";
import UploadFileIcon from "@mui/icons-material/UploadFile";
import { useQueryClient } from "@tanstack/react-query";
import dayjs from "dayjs";
import { api, errorMessage } from "@/api/client";
import type { Customer, CustomerSite, Instrument, Intervention, ReferenceMass, Technician } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import FormDialog, { ALL } from "@/components/FormDialog";
import ResourcePage from "@/components/ResourcePage";
import { statusColumn } from "@/components/StatusChip";

const fmtDate = (v?: string | null) => (v ? dayjs(v).format("DD/MM/YYYY") : "—");
const fmtNum = (v: string | number) => Number(v).toLocaleString("it-IT", { maximumFractionDigits: 9 });
const customerRef = { resource: "customers", label: (r: Record<string, unknown>) => `${r.code} — ${r.business_name}` };
const siteRef = { resource: "customer-sites",
  label: (r: Record<string, unknown>) => `${r.code ?? "—"} — ${r.name}${r.city ? ` (${r.city})` : ""}` };
const techRef = { resource: "technicians", label: (r: Record<string, unknown>) => `${r.first_name} ${r.last_name}` };

/** Pulsante verso l'import del file anagrafiche (Clienti, Sedi, Strumenti, Masse). */
function ImportButton() {
  const { can } = useAuth();
  const navigate = useNavigate();
  if (!can("import:run")) return null;
  return <Button variant="outlined" startIcon={<UploadFileIcon />} onClick={() => navigate("/import")}>Importa da file</Button>;
}

/** Portate/divisioni come nel file: multi-campo separati da "\\". */
const portate = (r: Instrument) => (r.ranges?.length
  ? r.ranges.map((x) => `${fmtNum(x.max_capacity)} ${x.unit}`).join("\\")
  : `${fmtNum(r.max_capacity)} ${r.unit}`);
const divisioni = (r: Instrument) => (r.ranges?.length
  ? r.ranges.map((x) => `${fmtNum(x.division_d)} ${x.unit}`).join("\\")
  : `${fmtNum(r.division_d)} ${r.unit}`);

// ------------------------------------------------------------------ clienti
export function CustomersPage() {
  return (
    <ResourcePage<Customer>
      title="Clienti" resource="customers" table="customers" permWrite="customers:write" orderBy="code"
      toolbar={<ImportButton />}
      columns={[
        { field: "code", headerName: "Codice Cliente", width: 130 },
        { field: "business_name", headerName: "Ragione Sociale Principale", flex: 1 },
        { field: "vat_number", headerName: "Partita IVA", width: 150 },
        { field: "website", headerName: "Web", width: 220 },
        { field: "sites", filterable: false, sortable: false, headerName: "Sedi", width: 80, valueGetter: (_v, r) => r.sites.length },
      ]}
      fields={[
        { name: "code", label: "Codice Cliente", required: true, createOnly: true, width: 4 },
        { name: "business_name", label: "Ragione Sociale Principale", required: true, width: 8 },
        { name: "vat_number", label: "Partita IVA", width: 4 },
        { name: "website", label: "Web", width: 8 },
        { name: "tax_code", label: "Codice fiscale", width: 4 },
        { name: "phone", label: "Telefono", width: 4 },
        { name: "email", label: "Email", type: "email", width: 4 },
        { name: "pec", label: "PEC", type: "email" },
        { name: "notes", label: "Note", type: "textarea", width: 12 },
        { name: "is_active", label: "Attivo", type: "bool" },
      ]}
    />
  );
}

// ------------------------------------------------------------------ sedi
export function SitesPage() {
  return (
    <ResourcePage<CustomerSite>
      title="Sedi" resource="customer-sites" table="customer_sites" permWrite="customers:write" orderBy="code"
      toolbar={<ImportButton />}
      columns={[
        { field: "code", headerName: "Codice Sede", width: 110 },
        { field: "customer_code", headerName: "Codice Cliente", width: 115 },
        { field: "site_type", headerName: "Tipo", width: 60 },
        { field: "name", headerName: "Nome Registrato", flex: 1, minWidth: 200 },
        { field: "address", headerName: "Indirizzo", width: 200 },
        { field: "zip_code", headerName: "CAP", width: 70 },
        { field: "city", headerName: "Località", width: 140 },
        { field: "province", headerName: "Prov.", width: 60 },
        { field: "vat_number", headerName: "Partita IVA", width: 120 },
        { field: "phone", headerName: "Telefono", width: 130 },
        { field: "fax", headerName: "FAX", width: 120 },
        { field: "email", headerName: "E-Mail", width: 200 },
        { field: "manager", headerName: "Responsabile", width: 170 },
        { field: "notes", headerName: "Note cliente", width: 220 },
      ]}
      fields={[
        { name: "customer_id", label: "Cliente", type: "ref", ref: customerRef, required: true, createOnly: true, width: 8 },
        { name: "code", label: "Codice Sede", createOnly: true, width: 4 },
        { name: "site_type", label: "Tipo Sede", type: "select", width: 4, options: [
          { value: "L", label: "L — principale/legale" }, { value: "S", label: "S — secondaria" }] },
        { name: "name", label: "Nome Registrato", required: true, width: 8 },
        { name: "address", label: "Indirizzo", width: 6 },
        { name: "zip_code", label: "CAP", width: 3 },
        { name: "province", label: "Provincia", width: 3 },
        { name: "city", label: "Località", width: 6 },
        { name: "vat_number", label: "Partita IVA", width: 6 },
        { name: "phone", label: "Telefono", width: 4 },
        { name: "fax", label: "FAX", width: 4 },
        { name: "email", label: "E-Mail", width: 4 },
        { name: "manager", label: "Responsabile", width: 12 },
        { name: "notes", label: "Note cliente", type: "textarea", width: 12 },
      ]}
    />
  );
}

// ------------------------------------------------------------------ strumenti
export function InstrumentsPage() {
  return (
    <ResourcePage<Instrument>
      title="Strumenti di pesatura" resource="instruments" table="instruments" permWrite="instruments:write"
      toolbar={<ImportButton />}
      columns={[
        { field: "site_code", headerName: "Codice Sede", width: 110 },
        { field: "customer_name", headerName: "Cliente", width: 200 },
        { field: "accuracy_class", headerName: "Classe", width: 70 },
        { field: "model", headerName: "Modello", width: 130 },
        { field: "serial_number", headerName: "Serial Number", width: 130 },
        { field: "portate", headerName: "Portate", width: 170, valueGetter: (_v, r) => portate(r) },
        { field: "divisioni", headerName: "Divisione", width: 150, valueGetter: (_v, r) => divisioni(r) },
        { field: "description", headerName: "Tipo", flex: 1, minWidth: 180 },
        { field: "internal_code", headerName: "Matr. Utilizzatore", width: 130 },
        { field: "manufacturer", headerName: "Costruttore", width: 140 },
        { field: "location", headerName: "Ubicazione", width: 130 },
        { field: "notes", headerName: "Note strumento", width: 220 },
        statusColumn<Instrument>(["active", "out_of_service", "retired"]),
      ]}
      fields={[
        { name: "site_id", label: "Sede", type: "ref", ref: siteRef, required: true, width: 12 },
        { name: "accuracy_class", label: "Classe", type: "select", width: 4, options: ["I", "II", "III", "IIII"].map((c) => ({ value: c, label: c })) },
        { name: "model", label: "Modello", width: 4 },
        { name: "serial_number", label: "Serial Number", width: 4 },
        { name: "description", label: "Tipo", width: 8 },
        { name: "internal_code", label: "Matricola Utilizzatore", width: 4 },
        { name: "manufacturer", label: "Costruttore", width: 6 },
        { name: "location", label: "Ubicazione", width: 6 },
        { name: "unit", label: "Unità", type: "select", width: 3, options: ["mg", "g", "kg", "t"].map((u) => ({ value: u, label: u })) },
        { name: "max_capacity", label: "Portata max", type: "number", required: true, width: 3 },
        { name: "division_d", label: "Divisione", type: "number", required: true, width: 3 },
        { name: "min_capacity", label: "Pesata min", type: "number", width: 3 },
        { name: "status", label: "Stato", type: "select", options: [
          { value: "active", label: "Attivo" }, { value: "out_of_service", label: "Fuori servizio" }, { value: "retired", label: "Dismesso" }] },
        { name: "notes", label: "Note strumento", type: "textarea", width: 12 },
      ]}
    />
  );
}

// ------------------------------------------------------------------ masse campione
const TO_G: Record<string, number> = { mg: 0.001, g: 1, kg: 1000 };
const current = (r: ReferenceMass) => r.certificates.find((c) => c.is_current);
const fmtMass = (grams: number) => (Math.abs(grams) < 1 ? `${fmtNum(+(grams * 1000).toPrecision(6))} mg` : `${fmtNum(+grams.toPrecision(6))} g`);

export function MassesPage() {
  const { can } = useAuth();
  const qc = useQueryClient();
  const [certFor, setCertFor] = useState<ReferenceMass | null>(null);
  return (
    <>
      <ResourcePage<ReferenceMass>
        title="Masse campione" resource="reference-masses" table="reference_masses" permWrite="masses:write"
        orderBy="code" toolbar={<ImportButton />}
        groupBy={{
          key: (r) => r.set_code?.trim() || "",
          label: (k, rows) => {
            const kg = rows.reduce((s, r) => s + Number(r.nominal_value) * (TO_G[r.unit] ?? 1) / 1000, 0);
            const exp = rows.map((r) => current(r)?.expiry_date).filter(Boolean).sort()[0];
            return (
              <span>
                <b>{k ? `Pesiera ${k}` : "Senza pesiera"}</b>
                {` — ${rows.length} ${rows.length === 1 ? "massa" : "masse"}, Σ nominale ${fmtNum(+kg.toPrecision(9))} kg`}
                {exp ? ` — prima scadenza ${fmtDate(exp)}` : ""}
              </span>
            );
          },
        }}
        columns={[
          { field: "code", headerName: "Codice Massa", width: 110 },
          { field: "set_code", headerName: "Pesiera", width: 120 },
          { field: "serial_number", headerName: "Matricola", width: 110 },
          { field: "nominal_value", headerName: "Peso nominale", width: 115, valueGetter: (_v, r) => `${fmtNum(r.nominal_value)} ${r.unit}` },
          { field: "actual", filterable: false, sortable: false, headerName: "Peso effettivo (g)", width: 140, valueGetter: (_v, r) => {
            const c = current(r);
            return c ? fmtNum((Number(r.nominal_value) + Number(c.conventional_mass_correction)) * (TO_G[r.unit] ?? 1)) : "—";
          } },
          { field: "cert", headerName: "Certificato/rapporto", width: 170, valueGetter: (_v, r) => current(r)?.certificate_number ?? "—" },
          { field: "issue", headerName: "Data taratura", width: 110, valueGetter: (_v, r) => fmtDate(current(r)?.issue_date) },
          { field: "accuracy_class", headerName: "Classe OIML", width: 100, valueGetter: (v) => v ?? "ND" },
          { field: "ctype", headerName: "Tipo", width: 140, valueGetter: (_v, r) => current(r)?.certificate_type ?? "—" },
          { field: "issuer", headerName: "Emittente", width: 170, valueGetter: (_v, r) => current(r)?.issuer ?? "—" },
          { field: "unc", filterable: false, sortable: false, headerName: "Incertezza", width: 100, valueGetter: (_v, r) => {
            const c = current(r);
            return c ? fmtMass(Number(c.expanded_uncertainty) * (TO_G[r.unit] ?? 1)) : "—";
          } },
          { field: "expiry", headerName: "Scadenza", width: 110, valueGetter: (_v, r) => fmtDate(current(r)?.expiry_date) },
          { field: "notes", headerName: "Note / dati mancanti", width: 220 },
          statusColumn<ReferenceMass>(["active", "in_calibration", "out_of_service", "retired"], 110),
        ]}
        rowActions={(row) => can("masses:write") && (
          <Tooltip title="Nuovo certificato"><IconButton size="small" onClick={() => setCertFor(row)}><NoteAddIcon fontSize="small" /></IconButton></Tooltip>
        )}
        fields={[
          { name: "code", label: "Codice Massa", required: true, createOnly: true, width: 4 },
          { name: "nominal_value", label: "Peso nominale", type: "number", required: true, createOnly: true, width: 4 },
          { name: "unit", label: "Unità", type: "select", createOnly: true, width: 4, options: ["mg", "g", "kg"].map((u) => ({ value: u, label: u })) },
          { name: "accuracy_class", label: "Classe OIML R111", type: "select", width: 4,
            options: ["E1", "E2", "F1", "F2", "M1", "M12", "M2", "M23", "M3"].map((c) => ({ value: c, label: c })) },
          { name: "serial_number", label: "Matricola", width: 4 },
          { name: "set_code", label: "Pesiera", width: 4 },
          { name: "material", label: "Materiale", width: 4 },
          { name: "density_kg_m3", label: "Densità (kg/m³)", type: "number", width: 4 },
          { name: "status", label: "Stato", type: "select", width: 4, options: [
            { value: "active", label: "Attiva" }, { value: "in_calibration", label: "In taratura" },
            { value: "out_of_service", label: "Fuori servizio" }, { value: "retired", label: "Dismessa" }] },
          { name: "notes", label: "Note / dati mancanti", type: "textarea", width: 12 },
        ]}
      />
      <FormDialog
        open={!!certFor} title={`Nuovo certificato — massa ${certFor?.code ?? ""}`}
        fields={[
          { name: "certificate_number", label: "N° certificato/rapporto", required: true },
          { name: "certificate_type", label: "Tipo", type: "select", options: [
            { value: "Certificato LAT", label: "Certificato LAT" }, { value: "Rapporto interno", label: "Rapporto interno" }] },
          { name: "issuer", label: "Emittente", required: true },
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
const ACTIVITIES = [
  { value: "calibrate", label: "Esecuzione tarature" }, { value: "review", label: "Riesame" },
  { value: "approve", label: "Approvazione" }, { value: "sign", label: "Firma certificati" },
];
const activityLabel = (a: string) => ACTIVITIES.find((x) => x.value === a)?.label ?? a;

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
          { field: "auths", filterable: false, sortable: false, headerName: "Autorizzazioni attive", flex: 1, minWidth: 320,
            valueGetter: (_v, r) => r.authorizations.filter((a) => !a.revoked && (!a.valid_to || dayjs(a.valid_to).isAfter(dayjs())))
              .map((a) => `${activityLabel(a.activity)}${a.accuracy_classes ? ` (${a.accuracy_classes})` : ""}${a.max_capacity_limit ? ` ≤ ${fmtNum(a.max_capacity_limit)} kg` : ""}`).join(", ") || "—" },
          { field: "quals", filterable: false, sortable: false, headerName: "Qualifiche", width: 100, valueGetter: (_v, r) => r.qualifications.length },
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
          { name: "activity", label: "Attività", type: "multiselect", allLabel: "Tutte le attività", required: true, width: 12, options: ACTIVITIES },
          { name: "accuracy_classes", label: "Classi", type: "multiselect", allLabel: "Tutte le classi", width: 6,
            options: ["I", "II", "III", "IIII"].map((c) => ({ value: c, label: c })) },
          { name: "max_capacity_limit", label: "Portata massima autorizzata (kg)", type: "number", allLabel: "Tutte le portate", width: 6 },
          { name: "authorized_by", label: "Autorizzato da", required: true, width: 12 },
          { name: "valid_from", label: "Valida dal", type: "date", required: true },
          { name: "valid_to", label: "Valida fino al", type: "date" },
        ]}
        initial={{ valid_from: dayjs().format("YYYY-MM-DD"), activity: ALL, accuracy_classes: ALL, max_capacity_limit: ALL }}
        onClose={() => setAuthFor(null)}
        onSubmit={async (v) => {
          const activities = v.activity === ALL ? ACTIVITIES.map((a) => a.value) : ((v.activity as string[] | null) ?? []);
          if (!activities.length) throw new Error("Selezionare almeno un'attività (o «Tutte le attività»)");
          const classes = v.accuracy_classes === ALL ? [] : ((v.accuracy_classes as string[] | null) ?? []);
          const limit = v.max_capacity_limit === ALL ? null : v.max_capacity_limit;
          if (v.max_capacity_limit !== ALL && (limit === null || limit === undefined || limit === ""))
            throw new Error("Indicare la portata massima o spuntare «Tutte le portate»");
          for (const activity of activities) {
            await api.post(`/technicians/${authFor!.id}/authorizations`, {
              activity, accuracy_classes: classes.length ? classes.join(",") : null, max_capacity_limit: limit,
              authorized_by: v.authorized_by, valid_from: v.valid_from, valid_to: v.valid_to,
            });
          }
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
        { field: "checklist", filterable: false, sortable: false, headerName: "Checklist", width: 100,
          valueGetter: (_v, r) => `${r.checklist.filter((c) => c.checked).length}/${r.checklist.length}` },
        statusColumn<Intervention>(["planned", "in_progress", "completed", "cancelled"]),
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
