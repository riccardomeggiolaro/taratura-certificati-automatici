import { useState } from "react";
import { Box, Button, Paper, Stack, TextField, Typography } from "@mui/material";
import { DataGrid, type GridPaginationModel } from "@mui/x-data-grid";
import dayjs from "dayjs";
import { useList } from "@/api/hooks";
import type { Report } from "@/api/types";
import StatusChip from "@/components/StatusChip";
import { openPdf } from "./CalibrationEditorPage";

export default function ReportsPage() {
  const [number, setNumber] = useState("");
  const [pg, setPg] = useState<GridPaginationModel>({ page: 0, pageSize: 25 });
  const { data, isFetching } = useList<Report>("reports", { number: number || undefined, offset: pg.page * pg.pageSize, limit: pg.pageSize });
  return (
    <Box>
      <Stack direction="row" spacing={2} sx={{ mb: 2 }} alignItems="center">
        <Typography variant="h5" sx={{ flexGrow: 1 }}>Certificati di taratura</Typography>
        <TextField sx={{ width: 280 }} placeholder="Numero certificato…" value={number} onChange={(e) => setNumber(e.target.value)} />
      </Stack>
      <Paper>
        <DataGrid<Report>
          rows={data?.items ?? []} rowCount={data?.total ?? 0} loading={isFetching} paginationMode="server"
          paginationModel={pg} onPaginationModelChange={setPg} autoHeight density="compact" disableRowSelectionOnClick
          columns={[
            { field: "number", headerName: "Numero", width: 170 },
            { field: "revision", headerName: "Rev.", width: 60 },
            { field: "status", headerName: "Stato", width: 120, renderCell: (p) => <StatusChip status={p.value} /> },
            { field: "issued_at", headerName: "Emissione", width: 150, valueFormatter: (v) => dayjs(v as string).format("DD/MM/YYYY HH:mm") },
            { field: "issued_by", headerName: "Emesso da", width: 120 },
            { field: "signed", headerName: "Firmato", type: "boolean", width: 80 },
            { field: "revision_reason", headerName: "Motivo revisione", flex: 1 },
            { field: "sha256", headerName: "SHA-256", width: 140, valueFormatter: (v) => `${String(v).slice(0, 12)}…` },
            { field: "pdf", headerName: "", width: 80, renderCell: (p) => <Button size="small" onClick={() => openPdf(p.row.id)}>PDF</Button> },
          ]}
        />
      </Paper>
    </Box>
  );
}
