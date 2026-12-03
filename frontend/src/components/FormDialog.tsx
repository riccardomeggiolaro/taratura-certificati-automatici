import { useEffect, useState } from "react";
import {
  Alert, Button, Checkbox, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, Grid2 as Grid,
  MenuItem, TextField,
} from "@mui/material";
import { errorMessage } from "@/api/client";
import { useList } from "@/api/hooks";

export interface FieldDef {
  name: string;
  label: string;
  type?: "text" | "number" | "date" | "select" | "bool" | "textarea" | "email" | "ref";
  /** Per type="ref": risorsa API e funzione etichetta. */
  ref?: { resource: string; label: (row: Record<string, unknown>) => string };
  options?: { value: string; label: string }[];
  required?: boolean;
  /** Campo modificabile solo in creazione (es. codici, matricola). */
  createOnly?: boolean;
  width?: 3 | 4 | 6 | 8 | 12;
}

interface Props {
  open: boolean;
  title: string;
  fields: FieldDef[];
  initial?: Record<string, unknown>;
  editing?: boolean;
  onClose: () => void;
  onSubmit: (values: Record<string, unknown>) => Promise<unknown>;
}

/** Form generico guidato da metadati: evita codice ripetitivo per ogni anagrafica. */
export default function FormDialog({ open, title, fields, initial, editing, onClose, onSubmit }: Props) {
  const [values, setValues] = useState<Record<string, unknown>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (open) { setValues(initial ?? {}); setError(null); }
  }, [open, initial]);

  const set = (k: string, v: unknown) => setValues((s) => ({ ...s, [k]: v }));

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      const payload: Record<string, unknown> = {};
      for (const f of fields) {
        if (editing && f.createOnly) continue;
        const v = values[f.name];
        payload[f.name] = v === "" ? null : v;
        if (f.type === "bool") payload[f.name] = !!v;
        // in modifica un campo obbligatorio vuoto non viene inviato (evita di azzerarlo)
        if (editing && f.required && payload[f.name] == null) delete payload[f.name];
      }
      if (editing) payload.version = values.version;
      await onSubmit(payload);
      onClose();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>{title}</DialogTitle>
      <DialogContent dividers>
        {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
        <Grid container spacing={2}>
          {fields.map((f) => {
            const disabled = editing && f.createOnly;
            const v = values[f.name];
            return (
              <Grid key={f.name} size={{ xs: 12, md: f.width ?? 6 }}>
                {f.type === "ref" && f.ref ? (
                  <RefField field={f} value={(v as string) ?? ""} disabled={!!disabled} onChange={(x) => set(f.name, x)} />
                ) : f.type === "bool" ? (
                  <FormControlLabel label={f.label} control={<Checkbox checked={!!v} onChange={(e) => set(f.name, e.target.checked)} />} />
                ) : (
                  <TextField
                    label={f.label} required={f.required} disabled={disabled}
                    type={f.type === "number" ? "text" : f.type === "date" ? "date" : f.type === "email" ? "email" : "text"}
                    inputMode={f.type === "number" ? "decimal" : undefined}
                    select={f.type === "select"} multiline={f.type === "textarea"} minRows={f.type === "textarea" ? 3 : undefined}
                    value={(v as string | undefined) ?? ""}
                    onChange={(e) => set(f.name, f.type === "number" ? e.target.value.replace(",", ".") : e.target.value)}
                    slotProps={{ inputLabel: f.type === "date" ? { shrink: true } : undefined }}
                  >
                    {f.options?.map((o) => <MenuItem key={o.value} value={o.value}>{o.label}</MenuItem>)}
                  </TextField>
                )}
              </Grid>
            );
          })}
        </Grid>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Annulla</Button>
        <Button variant="contained" onClick={submit} disabled={busy}>Salva</Button>
      </DialogActions>
    </Dialog>
  );
}

function RefField({ field, value, disabled, onChange }: {
  field: FieldDef; value: string; disabled: boolean; onChange: (v: string) => void;
}) {
  const { data } = useList<Record<string, unknown>>(field.ref!.resource, { limit: 500 });
  return (
    <TextField select label={field.label} required={field.required} disabled={disabled} value={value}
      onChange={(e) => onChange(e.target.value)}>
      <MenuItem value="">—</MenuItem>
      {data?.items.map((r) => <MenuItem key={r.id as string} value={r.id as string}>{field.ref!.label(r)}</MenuItem>)}
    </TextField>
  );
}
