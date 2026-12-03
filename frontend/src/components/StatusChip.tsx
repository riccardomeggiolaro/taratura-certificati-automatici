import { Chip } from "@mui/material";

const MAP: Record<string, { label: string; color: "default" | "info" | "warning" | "success" | "error" | "primary" }> = {
  draft: { label: "Bozza", color: "default" },
  calculated: { label: "Calcolata", color: "info" },
  reviewed: { label: "Riesaminata", color: "warning" },
  approved: { label: "Approvata", color: "success" },
  cancelled: { label: "Annullata", color: "error" },
  planned: { label: "Pianificato", color: "info" },
  in_progress: { label: "In corso", color: "warning" },
  completed: { label: "Completato", color: "success" },
  issued: { label: "In vigore", color: "success" },
  superseded: { label: "Sostituito", color: "default" },
  revoked: { label: "Revocato", color: "error" },
  active: { label: "Attivo", color: "success" },
  out_of_service: { label: "Fuori servizio", color: "warning" },
  retired: { label: "Dismesso", color: "default" },
};

export default function StatusChip({ status }: { status: string }) {
  const m = MAP[status] ?? { label: status, color: "default" as const };
  return <Chip size="small" label={m.label} color={m.color} variant={m.color === "default" ? "outlined" : "filled"} />;
}

export function VerdictChip({ passed }: { passed: boolean | null | undefined }) {
  if (passed === null || passed === undefined) return <Chip size="small" label="N.A." variant="outlined" />;
  return <Chip size="small" label={passed ? "Conforme" : "Non conforme"} color={passed ? "success" : "error"} />;
}
