import { useMemo, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import { Alert, Box, Button, IconButton, Paper, Stack, TextField, Tooltip, Typography } from "@mui/material";
import { DataGrid, type GridColDef, type GridPaginationModel } from "@mui/x-data-grid";
import AddIcon from "@mui/icons-material/Add";
import EditIcon from "@mui/icons-material/Edit";
import HistoryIcon from "@mui/icons-material/History";
import { api, errorMessage } from "@/api/client";
import { useApiMutation, useList } from "@/api/hooks";
import type { Entity } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import AuditHistoryDialog from "./AuditHistoryDialog";
import FormDialog, { type FieldDef } from "./FormDialog";

export interface ResourceConfig<T extends Entity> {
  title: string;
  resource: string;          // path API, es. "customers"
  table: string;             // tabella DB per l'audit
  columns: GridColDef<T>[];
  fields: FieldDef[];
  permWrite: string;
  toForm?: (row: T) => Record<string, unknown>;
  rowActions?: (row: T) => ReactNode;
  toolbar?: ReactNode;
  filters?: Record<string, string>;
  /** Ordinamento lato server (campo, prefisso "-" per discendente). */
  orderBy?: string;
}

/** Pagina standard: tabella paginata lato server, ricerca full-text, creazione/modifica, storico. */
export default function ResourcePage<T extends Entity>(cfg: ResourceConfig<T>) {
  const { can } = useAuth();
  const [params, setParams] = useSearchParams();
  const [pagination, setPagination] = useState<GridPaginationModel>({ page: 0, pageSize: 25 });
  const q = params.get("q") ?? "";
  const { data, isFetching, error } = useList<T>(cfg.resource, {
    offset: pagination.page * pagination.pageSize, limit: pagination.pageSize, q: q || undefined, order_by: cfg.orderBy, ...cfg.filters,
  });
  const [dialog, setDialog] = useState<{ row?: T } | null>(null);
  const [historyId, setHistoryId] = useState<string | null>(null);

  const save = useApiMutation(cfg.resource, async (v: Record<string, unknown>) =>
    dialog?.row ? api.patch(`/${cfg.resource}/${dialog.row.id}`, v) : api.post(`/${cfg.resource}`, v));

  const columns = useMemo<GridColDef<T>[]>(() => [
    ...cfg.columns,
    {
      field: "_actions", headerName: "", width: 130, sortable: false, filterable: false,
      renderCell: ({ row }) => (
        <Stack direction="row">
          {can(cfg.permWrite) && (
            <Tooltip title="Modifica"><IconButton size="small" onClick={() => setDialog({ row })}><EditIcon fontSize="small" /></IconButton></Tooltip>
          )}
          <Tooltip title="Storico modifiche"><IconButton size="small" onClick={() => setHistoryId(row.id)}><HistoryIcon fontSize="small" /></IconButton></Tooltip>
          {cfg.rowActions?.(row)}
        </Stack>
      ),
    },
  ], [cfg, can]);

  return (
    <Box>
      <Stack direction="row" alignItems="center" spacing={2} sx={{ mb: 2 }}>
        <Typography variant="h5" sx={{ flexGrow: 1 }}>{cfg.title}</Typography>
        <TextField sx={{ width: 320 }} placeholder="Ricerca…" defaultValue={q}
          onKeyDown={(e) => { if (e.key === "Enter") setParams({ q: (e.target as HTMLInputElement).value }); }} />
        {cfg.toolbar}
        {can(cfg.permWrite) && <Button variant="contained" startIcon={<AddIcon />} onClick={() => setDialog({})}>Nuovo</Button>}
      </Stack>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(error)}</Alert>}
      <Paper>
        <DataGrid<T>
          rows={data?.items ?? []} columns={columns} rowCount={data?.total ?? 0} loading={isFetching}
          paginationMode="server" paginationModel={pagination} onPaginationModelChange={setPagination}
          pageSizeOptions={[25, 50, 100]} disableRowSelectionOnClick autoHeight density="compact"
        />
      </Paper>
      <FormDialog
        open={!!dialog} editing={!!dialog?.row}
        title={dialog?.row ? `Modifica — ${cfg.title}` : `Nuovo — ${cfg.title}`}
        fields={cfg.fields}
        initial={dialog?.row ? (cfg.toForm?.(dialog.row) ?? (dialog.row as unknown as Record<string, unknown>)) : undefined}
        onClose={() => setDialog(null)}
        onSubmit={(v) => save.mutateAsync(v)}
      />
      <AuditHistoryDialog table={cfg.table} recordId={historyId} onClose={() => setHistoryId(null)} />
    </Box>
  );
}
