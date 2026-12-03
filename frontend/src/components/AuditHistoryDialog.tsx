import { Dialog, DialogContent, DialogTitle, Table, TableBody, TableCell, TableHead, TableRow, Typography } from "@mui/material";
import { useQuery } from "@tanstack/react-query";
import dayjs from "dayjs";
import { api } from "@/api/client";
import type { AuditEntry, Page } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";

interface Props { table: string; recordId: string | null; onClose: () => void }

/** Storico modifiche campo per campo di un record (dall'audit trail). */
export default function AuditHistoryDialog({ table, recordId, onClose }: Props) {
  const { can } = useAuth();
  const { data } = useQuery({
    queryKey: ["audit", table, recordId],
    queryFn: async () => (await api.get<Page<AuditEntry>>("/audit", { params: { table_name: table, record_id: recordId, limit: 500 } })).data,
    enabled: !!recordId && can("audit:read"),
  });
  return (
    <Dialog open={!!recordId} onClose={onClose} maxWidth="lg" fullWidth>
      <DialogTitle>Storico modifiche</DialogTitle>
      <DialogContent>
        {!can("audit:read") ? <Typography>Permesso audit:read richiesto.</Typography> : (
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Data/ora</TableCell><TableCell>Utente</TableCell><TableCell>Azione</TableCell>
                <TableCell>Campo</TableCell><TableCell>Valore precedente</TableCell><TableCell>Nuovo valore</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {data?.items.map((e) => (
                <TableRow key={e.id}>
                  <TableCell sx={{ whiteSpace: "nowrap" }}>{dayjs(e.occurred_at).format("DD/MM/YYYY HH:mm:ss")}</TableCell>
                  <TableCell>{e.username}</TableCell>
                  <TableCell>{e.action}</TableCell>
                  <TableCell>{e.field_name ?? "—"}</TableCell>
                  <TableCell sx={{ maxWidth: 280, wordBreak: "break-all", color: "error.main" }}>{e.action === "INSERT" ? "" : e.old_value}</TableCell>
                  <TableCell sx={{ maxWidth: 280, wordBreak: "break-all", color: "success.main" }}>{e.action === "INSERT" ? "record creato" : e.new_value}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </DialogContent>
    </Dialog>
  );
}
