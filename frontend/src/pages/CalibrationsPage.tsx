import { useNavigate } from "react-router-dom";
import { IconButton, Tooltip } from "@mui/material";
import OpenInNewIcon from "@mui/icons-material/OpenInNew";
import dayjs from "dayjs";
import type { Calibration } from "@/api/types";
import ResourcePage from "@/components/ResourcePage";
import { statusColumn, verdictColumn } from "@/components/StatusChip";

export default function CalibrationsPage() {
  const navigate = useNavigate();
  return (
    <ResourcePage<Calibration>
      title="Tarature" resource="calibrations" table="calibrations" permWrite="calibrations:write"
      columns={[
        { field: "number", headerName: "Numero", width: 160 },
        { field: "calibration_date", headerName: "Data", width: 110, valueFormatter: (v) => dayjs(v as string).format("DD/MM/YYYY") },
        statusColumn<Calibration>(["draft", "calculated", "reviewed", "approved", "cancelled"], 130),
        verdictColumn<Calibration>(),
        { field: "reviewed_by", headerName: "Riesame", width: 130 },
        { field: "approved_by", headerName: "Approvazione", width: 130 },
        { field: "created_by", headerName: "Creata da", flex: 1 },
      ]}
      rowActions={(row) => (
        <Tooltip title="Apri"><IconButton size="small" onClick={() => navigate(`/calibrations/${row.id}`)}><OpenInNewIcon fontSize="small" /></IconButton></Tooltip>
      )}
      fields={[
        { name: "instrument_id", label: "Strumento", type: "ref", required: true, createOnly: true, width: 12,
          ref: { resource: "instruments", orderBy: "customer_name", label: (r) => [
            [r.manufacturer, r.model].filter(Boolean).join(" ") || "Strumento",
            r.serial_number ? `s/n ${r.serial_number}` : null,
            r.internal_code ? `matr. ${r.internal_code}` : null,
            r.max_capacity ? `Max ${Number(r.max_capacity).toLocaleString("it-IT")} ${r.unit ?? ""}` : null,
          ].filter(Boolean).join(" · ") + ` — ${r.customer_name ?? ""}${r.site_code ? ` (${r.site_code})` : ""}` } },
        { name: "technician_id", label: "Tecnico", type: "ref", required: true, createOnly: true,
          ref: { resource: "technicians", label: (r) => `${r.first_name} ${r.last_name}` } },
        { name: "profile_id", label: "Profilo di calcolo (vuoto = predefinito)", type: "ref",
          ref: { resource: "calculation-profiles", label: (r) => `${r.code} — ${r.name}` } },
        { name: "calibration_date", label: "Data taratura", type: "date", required: true, width: 4 },
        { name: "place", label: "Luogo", type: "select", width: 4, options: [{ value: "on_site", label: "Presso cliente" }, { value: "laboratory", label: "Laboratorio" }] },
        { name: "humidity", label: "UR %", type: "number", width: 4 },
        { name: "temperature_start", label: "T inizio °C", type: "number", width: 4 },
        { name: "temperature_end", label: "T fine °C", type: "number", width: 4 },
        { name: "pressure_hpa", label: "Pressione hPa", type: "number", width: 4 },
        { name: "adjustment_performed", label: "Regolazione eseguita", type: "bool" },
        { name: "notes", label: "Note", type: "textarea", width: 12 },
      ]}
    />
  );
}
