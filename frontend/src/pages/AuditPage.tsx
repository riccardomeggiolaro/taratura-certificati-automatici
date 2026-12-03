import { useState } from "react";
import { Box, Paper, Stack, TextField, Typography } from "@mui/material";
import { DataGrid, type GridPaginationModel } from "@mui/x-data-grid";
import dayjs from "dayjs";
import { useList } from "@/api/hooks";
import type { AuditEntry } from "@/api/types";

export default function AuditPage() {
  const [f, setF] = useState({ table_name: "", username: "", record_id: "" });
  const [pg, setPg] = useState<GridPaginationModel>({ page: 0, pageSize: 50 });
  const params = Object.fromEntries(Object.entries(f).filter(([, v]) => v));
  const { data, isFetching } = useList<AuditEntry>("audit", { ...params, offset: pg.page * pg.pageSize, limit: pg.pageSize });
  return (
    <Box>
      <Stack direction="row" spacing={2} sx={{ mb: 2 }} alignItems="center">
        <Typography variant="h5" sx={{ flexGrow: 1 }}>Audit trail</Typography>
        {(["table_name", "username", "record_id"] as const).map((k) => (
          <TextField key={k} sx={{ width: 200 }} label={{ table_name: "Tabella", username: "Utente", record_id: "ID record" }[k]}
            value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} />
        ))}
      </Stack>
      <Paper>
        <DataGrid<AuditEntry>
          rows={data?.items ?? []} rowCount={data?.total ?? 0} loading={isFetching} paginationMode="server"
          paginationModel={pg} onPaginationModelChange={setPg} pageSizeOptions={[50, 100, 500]} autoHeight density="compact"
          columns={[
            { field: "occurred_at", headerName: "Data/ora", width: 170, valueFormatter: (v) => dayjs(v as string).format("DD/MM/YYYY HH:mm:ss") },
            { field: "username", headerName: "Utente", width: 120 },
            { field: "client_ip", headerName: "IP", width: 120 },
            { field: "action", headerName: "Azione", width: 90 },
            { field: "table_name", headerName: "Tabella", width: 170 },
            { field: "record_id", headerName: "Record", width: 130 },
            { field: "field_name", headerName: "Campo", width: 160 },
            { field: "old_value", headerName: "Valore precedente", flex: 1 },
            { field: "new_value", headerName: "Nuovo valore", flex: 1 },
          ]}
        />
      </Paper>
      <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
        Registro append-only scritto da trigger PostgreSQL: include anche modifiche eseguite fuori dall'applicazione.
      </Typography>
    </Box>
  );
}
