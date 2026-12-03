import { useState } from "react";
import { Box, Chip, MenuItem, Paper, Stack, TextField, Typography } from "@mui/material";
import { DataGrid } from "@mui/x-data-grid";
import { useQuery } from "@tanstack/react-query";
import dayjs from "dayjs";
import { api } from "@/api/client";
import type { Deadline } from "@/api/types";
import { DEADLINE_KIND } from "./DashboardPage";

export default function DeadlinesPage() {
  const [days, setDays] = useState(90);
  const [kind, setKind] = useState("");
  const { data, isFetching } = useQuery({
    queryKey: ["deadlines", days, kind],
    queryFn: async () => (await api.get<Deadline[]>("/deadlines", { params: { days, kind: kind || undefined } })).data,
  });
  return (
    <Box>
      <Stack direction="row" spacing={2} sx={{ mb: 2 }} alignItems="center">
        <Typography variant="h5" sx={{ flexGrow: 1 }}>Scadenzario</Typography>
        <TextField select label="Tipo" sx={{ width: 240 }} value={kind} onChange={(e) => setKind(e.target.value)}>
          <MenuItem value="">Tutti</MenuItem>
          {Object.entries(DEADLINE_KIND).map(([k, v]) => <MenuItem key={k} value={k}>{v}</MenuItem>)}
        </TextField>
        <TextField select label="Orizzonte" sx={{ width: 160 }} value={days} onChange={(e) => setDays(Number(e.target.value))}>
          {[30, 60, 90, 180, 365].map((d) => <MenuItem key={d} value={d}>{d} giorni</MenuItem>)}
        </TextField>
      </Stack>
      <Paper>
        <DataGrid<Deadline>
          rows={data ?? []} getRowId={(r) => `${r.kind}-${r.entity_id}`} loading={isFetching} autoHeight density="compact"
          columns={[
            { field: "due_date", headerName: "Scadenza", width: 190, renderCell: (p) => (
              <Chip size="small" color={p.row.days_left < 0 ? "error" : p.row.days_left <= 30 ? "warning" : "default"}
                label={`${dayjs(p.value as string).format("DD/MM/YYYY")} (${p.row.days_left} gg)`} />) },
            { field: "kind", headerName: "Tipo", width: 200, valueFormatter: (v) => DEADLINE_KIND[v as string] ?? v },
            { field: "title", headerName: "Oggetto", flex: 1 },
            { field: "customer_name", headerName: "Cliente", width: 260 },
          ]}
        />
      </Paper>
      <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
        Le notifiche email vengono inviate automaticamente alle soglie configurate (default 60/30/7 giorni).
      </Typography>
    </Box>
  );
}
