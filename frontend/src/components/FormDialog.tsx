import { useEffect, useMemo, useState } from "react";
import {
  Alert, Autocomplete, Button, Checkbox, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, Grid2 as Grid,
  MenuItem, TextField,
} from "@mui/material";
import { errorMessage } from "@/api/client";
import { useEntity, useList } from "@/api/hooks";

export interface FieldDef {
  name: string;
  label: string;
  type?: "text" | "number" | "date" | "select" | "multiselect" | "bool" | "textarea" | "email" | "ref";
  /** Mostra una casella «Tutte»: se spuntata il valore è ALL e il campo è disabilitato. */
  allLabel?: string;
  /** Per type="ref": risorsa API e funzione etichetta. */
  ref?: { resource: string; label: (row: Record<string, unknown>) => string; orderBy?: string };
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

export const ALL = "ALL";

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
            const all = !!f.allLabel && values[f.name] === ALL;
            const disabled = (editing && f.createOnly) || all;
            const v = all ? undefined : values[f.name];
            return (
              <Grid key={f.name} size={{ xs: 12, md: f.width ?? 6 }}>
                {f.allLabel && (
                  <FormControlLabel sx={{ mb: 0.5 }} label={f.allLabel}
                    control={<Checkbox size="small" checked={all} onChange={(e) => set(f.name, e.target.checked ? ALL : f.type === "multiselect" ? [] : "")} />} />
                )}
                {f.type === "multiselect" ? (
                  <Autocomplete multiple disableCloseOnSelect disabled={!!disabled} options={f.options ?? []}
                    value={(f.options ?? []).filter((o) => Array.isArray(v) && v.includes(o.value))}
                    getOptionLabel={(o) => o.label} isOptionEqualToValue={(a, b) => a.value === b.value}
                    onChange={(_, sel) => set(f.name, sel.map((o) => o.value))}
                    renderInput={(params) => <TextField {...params} label={f.label} required={f.required && !all} />} />
                ) : f.type === "ref" && f.ref ? (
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
  // ricerca lato server: le anagrafiche possono contenere migliaia di voci
  const [input, setInput] = useState("");
  const [q, setQ] = useState("");
  useEffect(() => { const t = setTimeout(() => setQ(input), 300); return () => clearTimeout(t); }, [input]);
  const { data, isFetching } = useList<Record<string, unknown>>(field.ref!.resource, { limit: 100, q: q || undefined, order_by: field.ref!.orderBy });
  const { data: selected } = useEntity<Record<string, unknown>>(field.ref!.resource, value || undefined);
  const options = useMemo(() => {
    const items = data?.items ?? [];
    return selected && !items.some((r) => r.id === selected.id) ? [selected, ...items] : items;
  }, [data, selected]);
  return (
    <Autocomplete<Record<string, unknown>>
      options={options} disabled={disabled} filterOptions={(x) => x}
      value={options.find((r) => r.id === value) ?? null}
      getOptionLabel={(r) => field.ref!.label(r)}
      isOptionEqualToValue={(a, b) => a.id === b.id}
      onChange={(_e, r) => onChange((r?.id as string) ?? "")}
      onInputChange={(_e, v, reason) => { if (reason === "input" || reason === "clear") setInput(reason === "clear" ? "" : v); }}
      loading={isFetching} loadingText="Ricerca…"
      noOptionsText={q ? "Nessun risultato: prova con meno parole o una parte del codice" : "Nessun risultato"}
      renderInput={(params) => (
        <TextField {...params} label={field.label} required={field.required} placeholder="Cerca (più parole: es. cliente modello matricola)…"
          helperText={data && data.total > data.items.length
            ? `Mostrati ${data.items.length} di ${data.total.toLocaleString("it-IT")}: scrivi per restringere la ricerca` : undefined} />
      )}
    />
  );
}
