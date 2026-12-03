import { Link as RouterLink } from "react-router-dom";
import {
  Box, Card, CardContent, CardHeader, Chip, Grid2 as Grid, Link, Table, TableBody, TableCell, TableHead, TableRow, Typography,
} from "@mui/material";
import { useQuery } from "@tanstack/react-query";
import dayjs from "dayjs";
import { api } from "@/api/client";
import type { Deadline } from "@/api/types";
import StatusChip from "@/components/StatusChip";

interface Dashboard {
  kpi: Record<string, number>;
  deadlines: Deadline[];
  planned_interventions: { id: string; number: string; planned_date: string; customer: string; technician: string | null; status: string }[];
  monthly_calibrations: { month: string; count: number }[];
}

const KPI: { key: string; label: string; fmt?: (v: number) => string; warn?: (v: number) => boolean }[] = [
  { key: "calibrations_open", label: "Tarature aperte" },
  { key: "calibrations_to_review", label: "Da riesaminare", warn: (v) => v > 0 },
  { key: "calibrations_to_approve", label: "Da approvare", warn: (v) => v > 0 },
  { key: "instruments_overdue", label: "Strumenti scaduti", warn: (v) => v > 0 },
  { key: "certificates_issued_ytd", label: "Certificati emessi (anno)" },
  { key: "non_conformity_rate_ytd", label: "Tasso non conformità", fmt: (v) => `${(v * 100).toFixed(1)} %` },
  { key: "report_revisions_ytd", label: "Revisioni certificati (anno)" },
];

export const DEADLINE_KIND: Record<string, string> = {
  instrument_calibration: "Taratura strumento",
  mass_certificate: "Certificato massa",
  technician_qualification: "Qualifica tecnico",
  technician_authorization: "Autorizzazione tecnico",
};

export default function DashboardPage() {
  const { data } = useQuery({ queryKey: ["dashboard"], queryFn: async () => (await api.get<Dashboard>("/dashboard")).data });
  const max = Math.max(1, ...(data?.monthly_calibrations.map((m) => m.count) ?? [1]));

  return (
    <Box>
      <Typography variant="h5" sx={{ mb: 2 }}>Dashboard</Typography>
      <Grid container spacing={2}>
        {KPI.map((k) => {
          const v = data?.kpi[k.key] ?? 0;
          return (
            <Grid key={k.key} size={{ xs: 6, md: 3, lg: "grow" }}>
              <Card sx={{ borderLeft: 4, borderColor: k.warn?.(v) ? "warning.main" : "primary.main" }}>
                <CardContent>
                  <Typography variant="body2" color="text.secondary">{k.label}</Typography>
                  <Typography variant="h4">{k.fmt ? k.fmt(v) : v}</Typography>
                </CardContent>
              </Card>
            </Grid>
          );
        })}

        <Grid size={{ xs: 12, lg: 7 }}>
          <Card>
            <CardHeader title="Scadenze prossimi 30 giorni" action={<Link component={RouterLink} to="/deadlines">Scadenzario</Link>} />
            <Table size="small">
              <TableHead><TableRow><TableCell>Scadenza</TableCell><TableCell>Tipo</TableCell><TableCell>Oggetto</TableCell><TableCell>Cliente</TableCell></TableRow></TableHead>
              <TableBody>
                {data?.deadlines.slice(0, 12).map((d) => (
                  <TableRow key={`${d.kind}-${d.entity_id}`}>
                    <TableCell>
                      <Chip size="small" color={d.days_left < 0 ? "error" : d.days_left <= 7 ? "warning" : "default"}
                        label={`${dayjs(d.due_date).format("DD/MM/YYYY")} (${d.days_left} gg)`} />
                    </TableCell>
                    <TableCell>{DEADLINE_KIND[d.kind] ?? d.kind}</TableCell>
                    <TableCell>{d.title}</TableCell>
                    <TableCell>{d.customer_name ?? "—"}</TableCell>
                  </TableRow>
                ))}
                {!data?.deadlines.length && <TableRow><TableCell colSpan={4}>Nessuna scadenza.</TableCell></TableRow>}
              </TableBody>
            </Table>
          </Card>
        </Grid>

        <Grid size={{ xs: 12, lg: 5 }}>
          <Card sx={{ mb: 2 }}>
            <CardHeader title="Interventi pianificati (14 gg)" />
            <Table size="small">
              <TableBody>
                {data?.planned_interventions.map((i) => (
                  <TableRow key={i.id}>
                    <TableCell>{dayjs(i.planned_date).format("DD/MM")}</TableCell>
                    <TableCell>{i.customer}</TableCell>
                    <TableCell>{i.technician ?? <em>da assegnare</em>}</TableCell>
                    <TableCell><StatusChip status={i.status} /></TableCell>
                  </TableRow>
                ))}
                {!data?.planned_interventions.length && <TableRow><TableCell>Nessun intervento.</TableCell></TableRow>}
              </TableBody>
            </Table>
          </Card>
          <Card>
            <CardHeader title="Tarature per mese" />
            <CardContent sx={{ display: "flex", alignItems: "flex-end", gap: 1, height: 160 }}>
              {data?.monthly_calibrations.map((m) => (
                <Box key={m.month} sx={{ flex: 1, textAlign: "center" }}>
                  <Typography variant="caption">{m.count}</Typography>
                  <Box sx={{ height: (m.count / max) * 100, bgcolor: "primary.main", borderRadius: 1 }} />
                  <Typography variant="caption">{dayjs(`${m.month}-01`).format("MMM")}</Typography>
                </Box>
              ))}
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
