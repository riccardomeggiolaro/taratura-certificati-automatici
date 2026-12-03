import { useState } from "react";
import {
  Alert, Box, Button, Card, CardHeader, Checkbox, Chip, Dialog, DialogActions, DialogContent, DialogTitle,
  FormControlLabel, MenuItem, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography,
} from "@mui/material";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import dayjs from "dayjs";
import { api, errorMessage } from "@/api/client";
import type { Role, User } from "@/api/types";

export default function UsersPage() {
  const qc = useQueryClient();
  const users = useQuery({ queryKey: ["users"], queryFn: async () => (await api.get<User[]>("/users")).data });
  const roles = useQuery({ queryKey: ["roles"], queryFn: async () => (await api.get<Role[]>("/roles")).data });
  const mappings = useQuery({ queryKey: ["ldap-mappings"], queryFn: async () => (await api.get<{ id: string; group_dn: string; role: string }[]>("/ldap-mappings")).data });
  const [edit, setEdit] = useState<User | null>(null);
  const [selRoles, setSelRoles] = useState<string[]>([]);
  const [mapping, setMapping] = useState({ group_dn: "", role_code: "" });
  const [error, setError] = useState<string | null>(null);

  const saveRoles = async () => {
    try {
      await api.patch(`/users/${edit!.id}`, { version: edit!.version, roles: selRoles });
      setEdit(null);
      await qc.invalidateQueries({ queryKey: ["users"] });
    } catch (e) { setError(errorMessage(e)); }
  };

  return (
    <Box>
      <Typography variant="h5" sx={{ mb: 2 }}>Utenti, ruoli e permessi</Typography>
      {error && <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError(null)}>{error}</Alert>}
      <Card sx={{ mb: 2 }}>
        <CardHeader title="Utenti" subheader="Gli utenti AD vengono creati al primo accesso; i ruoli seguono le mappature gruppi→ruoli" />
        <Table size="small">
          <TableHead><TableRow><TableCell>Utente</TableCell><TableCell>Nome</TableCell><TableCell>Origine</TableCell><TableCell>Ruoli</TableCell><TableCell>Ultimo accesso</TableCell><TableCell /></TableRow></TableHead>
          <TableBody>
            {users.data?.map((u) => (
              <TableRow key={u.id}>
                <TableCell>{u.username}</TableCell><TableCell>{u.display_name}</TableCell><TableCell>{u.auth_source.toUpperCase()}</TableCell>
                <TableCell>{u.roles.map((r) => <Chip key={r} size="small" label={r} sx={{ mr: 0.5 }} />)}</TableCell>
                <TableCell>{u.last_login_at ? dayjs(u.last_login_at).format("DD/MM/YYYY HH:mm") : "—"}</TableCell>
                <TableCell><Button size="small" onClick={() => { setEdit(u); setSelRoles(u.roles); }}>Ruoli</Button></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Card>

      <Stack direction={{ xs: "column", lg: "row" }} spacing={2}>
        <Card sx={{ flex: 2 }}>
          <CardHeader title="Ruoli e permessi" />
          <Table size="small">
            <TableBody>
              {roles.data?.map((r) => (
                <TableRow key={r.id}>
                  <TableCell sx={{ width: 220 }}><b>{r.name}</b><br /><Typography variant="caption">{r.code}</Typography></TableCell>
                  <TableCell>{r.permissions.map((p) => <Chip key={p} size="small" variant="outlined" label={p} sx={{ m: 0.25 }} />)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
        <Card sx={{ flex: 1 }}>
          <CardHeader title="Mappatura gruppi Active Directory" />
          <Table size="small">
            <TableBody>
              {mappings.data?.map((m) => (
                <TableRow key={m.id}>
                  <TableCell sx={{ wordBreak: "break-all" }}>{m.group_dn}</TableCell><TableCell>{m.role}</TableCell>
                  <TableCell><Button size="small" color="error" onClick={async () => { await api.delete(`/ldap-mappings/${m.id}`); await mappings.refetch(); }}>Rimuovi</Button></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <Stack spacing={1} sx={{ p: 2 }}>
            <TextField label="DN gruppo (CN=Tarature-Tecnici,OU=Gruppi,DC=…)" value={mapping.group_dn} onChange={(e) => setMapping({ ...mapping, group_dn: e.target.value })} />
            <TextField select label="Ruolo" value={mapping.role_code} onChange={(e) => setMapping({ ...mapping, role_code: e.target.value })}>
              {roles.data?.map((r) => <MenuItem key={r.code} value={r.code}>{r.name}</MenuItem>)}
            </TextField>
            <Button variant="contained" disabled={!mapping.group_dn || !mapping.role_code} onClick={async () => {
              try { await api.post("/ldap-mappings", mapping); setMapping({ group_dn: "", role_code: "" }); await mappings.refetch(); }
              catch (e) { setError(errorMessage(e)); }
            }}>Aggiungi mappatura</Button>
          </Stack>
        </Card>
      </Stack>

      <Dialog open={!!edit} onClose={() => setEdit(null)}>
        <DialogTitle>Ruoli di {edit?.display_name}</DialogTitle>
        <DialogContent>
          {roles.data?.map((r) => (
            <FormControlLabel key={r.code} sx={{ display: "block" }} label={r.name} control={
              <Checkbox checked={selRoles.includes(r.code)}
                onChange={(e) => setSelRoles(e.target.checked ? [...selRoles, r.code] : selRoles.filter((x) => x !== r.code))} />} />
          ))}
        </DialogContent>
        <DialogActions><Button onClick={() => setEdit(null)}>Annulla</Button><Button variant="contained" onClick={saveRoles}>Salva</Button></DialogActions>
      </Dialog>
    </Box>
  );
}
