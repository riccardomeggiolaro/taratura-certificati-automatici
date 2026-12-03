import { useNavigate } from "react-router-dom";
import { IconButton, Tooltip } from "@mui/material";
import OpenInNewIcon from "@mui/icons-material/OpenInNew";
import dayjs from "dayjs";
import type { Calibration } from "@/api/types";
import ResourcePage from "@/components/ResourcePage";
import StatusChip, { VerdictChip } from "@/components/StatusChip";

export default function CalibrationsPage() {
  const navigate = useNavigate();
  return (
    <ResourcePage<Calibration>
      title="Tarature" resource="calibrations" table="calibrations" permWrite="calibrations:write"
      columns={[
        { field: "number", headerName: "Numero", width: 160 },
        { field: "calibration_date", headerName: "Data", width: 110, valueFormatter: (v) => dayjs(v as string).format("DD/MM/YYYY") },
        { field: "status", headerName: "Stato", width: 130, renderCell: (p) => <StatusChip status={p.value} /> },
        { field: "overall_passed", headerName: "Esito", width: 140, renderCell: (p) => <VerdictChip passed={p.value} /> },
        { field: "reviewed_by", headerName: "Riesame", width: 130 },
        { field: "approved_by", headerName: "Approvazione", width: 130 },
        { field: "created_by", headerName: "Creata da", flex: 1 },
      ]}
      rowActions={(row) => (
        <Tooltip title="Apri"><IconButton size="small" onClick={() => navigate(`/calibrations/${row.id}`)}><OpenInNewIcon fontSize="small" /></IconButton></Tooltip>
      )}
      fields={[
        { name: "instrument_id", label: "Strumento", type: "ref", required: true, createOnly: true, width: 12,
          ref: { resource: "instruments", label: (r) => `${r.manufacturer} ${r.model ?? ""} s/n ${r.serial_number} — ${r.customer_name}` } },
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
