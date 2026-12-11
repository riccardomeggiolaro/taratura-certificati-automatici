import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import { Alert, Box, Button, IconButton, Paper, Stack, TextField, Tooltip, Typography } from "@mui/material";
import { DataGrid, type GridColDef, type GridFilterModel, type GridPaginationModel, type GridSortModel } from "@mui/x-data-grid";
import AddIcon from "@mui/icons-material/Add";
import EditIcon from "@mui/icons-material/Edit";
import HistoryIcon from "@mui/icons-material/History";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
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
  /** Raggruppa le righe (tutte caricate) in gruppi espandibili. */
  groupBy?: { key: (row: T) => string; label: (key: string, rows: T[]) => ReactNode };
}

type GroupRow = { id: string; __group: string; __count: number };

/** Pagina standard: tabella paginata lato server, ricerca full-text, creazione/modifica, storico. */
export default function ResourcePage<T extends Entity>(cfg: ResourceConfig<T>) {
  const { can } = useAuth();
  const [params, setParams] = useSearchParams();
  const [pagination, setPagination] = useState<GridPaginationModel>({ page: 0, pageSize: 25 });
  const q = params.get("q") ?? "";
  // ricerca mentre si scrive (con breve ritardo), su tutto l'archivio
  const [search, setSearch] = useState(q);
  useEffect(() => { setSearch(q); }, [q]);
  useEffect(() => {
    const t = setTimeout(() => {
      if (search.trim() === q) return;
      setParams(search.trim() ? { q: search.trim() } : {}, { replace: true });
      setPagination((p) => ({ ...p, page: 0 }));
    }, 350);
    return () => clearTimeout(t);
  }, [search, q, setParams]);
  // filtri e ordinamento di colonna applicati dal server (su tutte le righe, non solo sulla pagina)
  const [filterModel, setFilterModel] = useState<GridFilterModel>({ items: [] });
  const [sortModel, setSortModel] = useState<GridSortModel>([]);
  const fi = filterModel.items.find((i) => i.operator === "isEmpty" || i.operator === "isNotEmpty"
    || (i.value !== undefined && i.value !== null && String(i.value).trim() !== ""));
  const serverParams = {
    q: q || undefined,
    order_by: sortModel[0] ? `${sortModel[0].sort === "desc" ? "-" : ""}${sortModel[0].field}` : cfg.orderBy,
    filter_field: fi?.field, filter_op: fi?.operator,
    filter_value: fi ? (Array.isArray(fi.value) ? fi.value.join(",") : fi.value === undefined || fi.value === null ? undefined : String(fi.value)) : undefined,
    ...cfg.filters,
  };
  const grouped = !!cfg.groupBy;
  const { data, isFetching, error } = useList<T>(cfg.resource, grouped
    ? { offset: 0, limit: 2000, ...serverParams }
    : { offset: pagination.page * pagination.pageSize, limit: pagination.pageSize, ...serverParams });
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const groups = useMemo(() => {
    if (!cfg.groupBy) return null;
    const m = new Map<string, T[]>();
    for (const r of data?.items ?? []) {
      const k = cfg.groupBy.key(r);
      m.set(k, [...(m.get(k) ?? []), r]);
    }
    return [...m.entries()].sort(([a], [b]) => a.localeCompare(b, "it", { numeric: true }));
  }, [cfg.groupBy, data]);
  const toggle = (k: string) => setExpanded((s) => { const n = new Set(s); if (n.has(k)) n.delete(k); else n.add(k); return n; });
  // con la ricerca attiva i gruppi trovati vengono mostrati già espansi
  const isOpen = (k: string) => expanded.has(k) !== !!(q || fi);
  const rows = useMemo<(T | GroupRow)[]>(() => {
    if (!groups) return data?.items ?? [];
    return groups.flatMap(([k, items]) => [{ id: `grp:${k}`, __group: k, __count: items.length } as GroupRow, ...(isOpen(k) ? items : [])]);
  }, [groups, data, expanded, q]);
  const [dialog, setDialog] = useState<{ row?: T } | null>(null);
  const [historyId, setHistoryId] = useState<string | null>(null);

  const save = useApiMutation(cfg.resource, async (v: Record<string, unknown>) =>
    dialog?.row ? api.patch(`/${cfg.resource}/${dialog.row.id}`, v) : api.post(`/${cfg.resource}`, v));

  const columns = useMemo<GridColDef<T>[]>(() => [
    ...(groups ? [{
      field: "_group", headerName: "", width: 44, sortable: false, filterable: false,
      colSpan: (_v: unknown, row: T | GroupRow) => ("__group" in row ? cfg.columns.length + 2 : 1),
      renderCell: ({ row }: { row: T | GroupRow }) => ("__group" in row ? (
        <Stack direction="row" alignItems="center" spacing={1} sx={{ cursor: "pointer", height: "100%" }} onClick={() => toggle(row.__group)}>
          {isOpen(row.__group) ? <ExpandMoreIcon fontSize="small" /> : <ChevronRightIcon fontSize="small" />}
          {cfg.groupBy!.label(row.__group, groups.find(([k]) => k === row.__group)?.[1] ?? [])}
        </Stack>
      ) : null),
    } as GridColDef<T>] : []),
    ...cfg.columns,
    {
      field: "_actions", headerName: "", width: 130, sortable: false, filterable: false,
      renderCell: ({ row }) => ("__group" in row ? null : (
        <Stack direction="row">
          {can(cfg.permWrite) && (
            <Tooltip title="Modifica"><IconButton size="small" onClick={() => setDialog({ row })}><EditIcon fontSize="small" /></IconButton></Tooltip>
          )}
          <Tooltip title="Storico modifiche"><IconButton size="small" onClick={() => setHistoryId(row.id)}><HistoryIcon fontSize="small" /></IconButton></Tooltip>
          {cfg.rowActions?.(row)}
        </Stack>
      )),
    },
  ], [cfg, can, groups, expanded, q]);

  return (
    <Box>
      <Stack direction="row" alignItems="center" spacing={2} sx={{ mb: 2 }}>
        <Typography variant="h5" sx={{ flexGrow: 1 }}>{cfg.title}</Typography>
        <TextField sx={{ width: 320 }} placeholder="Ricerca (anche più parole)…" value={search} size="small"
          onChange={(e) => setSearch(e.target.value)} />
        {groups && (
          <>
            <Button size="small" onClick={() => setExpanded(q || fi ? new Set() : new Set(groups.map(([k]) => k)))}>Espandi tutto</Button>
            <Button size="small" onClick={() => setExpanded(q || fi ? new Set(groups.map(([k]) => k)) : new Set())}>Comprimi tutto</Button>
          </>
        )}
        {cfg.toolbar}
        {can(cfg.permWrite) && <Button variant="contained" startIcon={<AddIcon />} onClick={() => setDialog({})}>Nuovo</Button>}
      </Stack>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(error)}</Alert>}
      <Paper>
        {grouped ? (
          <DataGrid<T>
            rows={rows as T[]} columns={columns} loading={isFetching} hideFooter
            getRowClassName={(p) => ("__group" in p.row ? "group-row" : "")}
            sx={{ "& .group-row": { bgcolor: "action.hover", fontWeight: 600 } }}
            filterMode="server" filterModel={filterModel} onFilterModelChange={setFilterModel}
            sortingMode="server" sortModel={sortModel} onSortModelChange={setSortModel}
            disableRowSelectionOnClick autoHeight density="compact"
          />
        ) : (
          <DataGrid<T>
            rows={data?.items ?? []} columns={columns} rowCount={data?.total ?? 0} loading={isFetching}
            paginationMode="server" paginationModel={pagination} onPaginationModelChange={setPagination}
            filterMode="server" filterModel={filterModel}
            onFilterModelChange={(m) => { setFilterModel(m); setPagination((p) => ({ ...p, page: 0 })); }}
            sortingMode="server" sortModel={sortModel}
            onSortModelChange={(m) => { setSortModel(m); setPagination((p) => ({ ...p, page: 0 })); }}
            pageSizeOptions={[25, 50, 100]} disableRowSelectionOnClick autoHeight density="compact"
          />
        )}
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
