import { useEffect, useState } from "react";
import {
  Alert, Box, Button, Card, CardContent, CardHeader, Chip, FormControlLabel, MenuItem, Stack, Switch, Tab, Table,
  TableBody, TableCell, TableHead, TableRow, Tabs, TextField, Typography,
} from "@mui/material";
import DownloadIcon from "@mui/icons-material/Download";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorMessage } from "@/api/client";

interface ImportResult { id: string; status: string; rows_total: number; rows_ok: number; rows_error: number; errors: { row: number; error: string }[] }

interface SheetStats { total: number; created: number; updated: number; errors: number }
interface RegistryResult {
  id: string; status: string; dry_run: boolean; rows_total: number; rows_ok: number; rows_error: number;
  sheets: Record<string, SheetStats>;
  errors: { sheet: string; row: number | null; level: "error" | "warning"; error: string }[];
}

export default function ImportPage() {
  const [tab, setTab] = useState(0);
  return (
    <Box>
      <Typography variant="h5" sx={{ mb: 1 }}>Import dati</Typography>
      <Tabs value={tab} onChange={(_e, v) => setTab(v)} sx={{ mb: 2 }}>
        <Tab label="File anagrafiche (Clienti, Sedi, Strumenti, Masse)" />
        <Tab label="Singola tabella / migrazione SCALEMAN" />
      </Tabs>
      {tab === 0 ? <RegistryImport /> : <SingleTableImport />}
    </Box>
  );
}

/** Import del file Excel con i fogli Clienti, Sedi, Strumenti, Masse (crea o aggiorna per codice). */
function RegistryImport() {
  const qc = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [dryRun, setDryRun] = useState(true);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<RegistryResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [onlyErrors, setOnlyErrors] = useState(true);

  const run = async () => {
    setError(null); setResult(null); setBusy(true);
    const fd = new FormData();
    fd.append("file", file!);
    fd.append("dry_run", String(dryRun));
    try {
      setResult((await api.post<RegistryResult>("/imports/anagrafiche", fd, { timeout: 600_000 })).data);
      if (!dryRun) {
        for (const k of ["customers", "customer-sites", "instruments", "reference-masses"]) {
          await qc.invalidateQueries({ queryKey: [k] });
        }
      }
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };

  const downloadTemplate = async () => {
    const r = await api.get("/imports/anagrafiche/template", { responseType: "blob" });
    const url = URL.createObjectURL(r.data as Blob);
    const a = document.createElement("a");
    a.href = url; a.download = "modello_anagrafiche.xlsx"; a.click();
    URL.revokeObjectURL(url);
  };

  const messages = result?.errors.filter((e) => !onlyErrors || e.level === "error") ?? [];
  return (
    <>
      <Card>
        <CardHeader title="File anagrafiche"
          subheader="Excel con i fogli Clienti, Sedi, Strumenti, Masse. I record già presenti vengono aggiornati per codice (strumenti: sede + matricola + matricola utilizzatore + modello + costruttore), gli altri creati." />
        <CardContent>
          <Stack direction={{ xs: "column", md: "row" }} spacing={2} alignItems={{ md: "center" }}>
            <Button variant="outlined" component="label">
              {file ? file.name : "Seleziona file .xlsx…"}
              <input hidden type="file" accept=".xlsx,.xlsm" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setResult(null); }} />
            </Button>
            <FormControlLabel control={<Switch checked={dryRun} onChange={(e) => setDryRun(e.target.checked)} />}
              label="Simulazione (valida senza scrivere)" />
            <Button variant="contained" disabled={!file || busy} onClick={run}>
              {busy ? "Elaborazione…" : dryRun ? "Valida" : "Importa"}
            </Button>
            <Box sx={{ flexGrow: 1 }} />
            <Button startIcon={<DownloadIcon />} onClick={() => void downloadTemplate()}>Scarica modello vuoto</Button>
          </Stack>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
            Portate e divisioni multi-campo separate da «\» (es. 1500 kg\3000 kg). Masse: la scadenza del certificato è
            calcolata dalla data di taratura (+24 mesi per i certificati LAT, +12 mesi per gli altri); classe «ND» = non definita.
          </Typography>
        </CardContent>
      </Card>
      {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
      {result && (
        <Card sx={{ mt: 2 }}>
          <CardHeader
            title={result.dry_run ? "Esito simulazione (nessun dato salvato)" : "Import completato"}
            subheader={`${result.rows_ok}/${result.rows_total} righe valide, ${result.rows_error} errori`} />
          <CardContent>
            {result.dry_run && result.rows_error === 0 && (
              <Alert severity="success" sx={{ mb: 2 }}>Nessun errore: disattiva «Simulazione» e premi «Importa» per salvare.</Alert>
            )}
            <Table size="small">
              <TableHead><TableRow>
                <TableCell>Foglio</TableCell><TableCell align="right">Righe</TableCell>
                <TableCell align="right">{result.dry_run ? "Da creare" : "Creati"}</TableCell>
                <TableCell align="right">{result.dry_run ? "Da aggiornare" : "Aggiornati"}</TableCell>
                <TableCell align="right">Errori</TableCell>
              </TableRow></TableHead>
              <TableBody>
                {Object.entries(result.sheets).map(([name, st]) => (
                  <TableRow key={name}>
                    <TableCell>{name}</TableCell><TableCell align="right">{st.total}</TableCell>
                    <TableCell align="right">{st.created}</TableCell><TableCell align="right">{st.updated}</TableCell>
                    <TableCell align="right">{st.errors ? <Chip size="small" color="error" label={st.errors} /> : 0}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
          {result.errors.length > 0 && (
            <CardContent>
              <FormControlLabel control={<Switch checked={!onlyErrors} onChange={(e) => setOnlyErrors(!e.target.checked)} />}
                label={`Mostra anche gli avvisi (${result.errors.filter((e) => e.level === "warning").length})`} />
              <Table size="small">
                <TableHead><TableRow><TableCell>Foglio</TableCell><TableCell>Riga</TableCell><TableCell>Livello</TableCell><TableCell>Messaggio</TableCell></TableRow></TableHead>
                <TableBody>{messages.slice(0, 500).map((e, i) => (
                  <TableRow key={i}>
                    <TableCell>{e.sheet}</TableCell><TableCell>{e.row ?? "—"}</TableCell>
                    <TableCell><Chip size="small" color={e.level === "error" ? "error" : "warning"} label={e.level === "error" ? "errore" : "avviso"} /></TableCell>
                    <TableCell>{e.error}</TableCell>
                  </TableRow>
                ))}</TableBody>
              </Table>
            </CardContent>
          )}
        </Card>
      )}
    </>
  );
}

function SingleTableImport() {
  const { data: presets } = useQuery({ queryKey: ["imports", "presets"], queryFn: async () => (await api.get("/imports/presets")).data });
  const [target, setTarget] = useState("customers");
  const [source, setSource] = useState("excel");
  const [mapping, setMapping] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [dryRun, setDryRun] = useState(true);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (presets) setMapping(JSON.stringify(presets.scaleman[target], null, 2));
  }, [presets, target]);

  const run = async () => {
    setError(null); setResult(null);
    const fd = new FormData();
    fd.append("file", file!);
    fd.append("target", target);
    fd.append("source", source);
    fd.append("mapping", mapping);
    fd.append("dry_run", String(dryRun));
    try { setResult((await api.post<ImportResult>("/imports", fd)).data); } catch (e) { setError(errorMessage(e)); }
  };

  return (
    <Box>
      <Stack direction={{ xs: "column", md: "row" }} spacing={2}>
        <Card sx={{ flex: 1 }}>
          <CardHeader title="1. Sorgente" />
          <CardContent>
            <Stack spacing={2}>
              <TextField select label="Destinazione" value={target} onChange={(e) => setTarget(e.target.value)}>
                <MenuItem value="customers">Clienti</MenuItem>
                <MenuItem value="instruments">Strumenti</MenuItem>
                <MenuItem value="reference_masses">Masse campione</MenuItem>
              </TextField>
              <TextField select label="Formato" value={source} onChange={(e) => setSource(e.target.value)}>
                <MenuItem value="excel">Excel (.xlsx)</MenuItem>
                <MenuItem value="csv">CSV</MenuItem>
                <MenuItem value="scaleman">Export SCALEMAN (Excel/CSV)</MenuItem>
              </TextField>
              <Button variant="outlined" component="label">
                {file ? file.name : "Seleziona file…"}
                <input hidden type="file" accept=".xlsx,.csv,.txt" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              </Button>
              <FormControlLabel control={<Switch checked={dryRun} onChange={(e) => setDryRun(e.target.checked)} />}
                label="Simulazione (valida senza scrivere)" />
              <Button variant="contained" disabled={!file} onClick={run}>{dryRun ? "Valida" : "Importa"}</Button>
            </Stack>
          </CardContent>
        </Card>
        <Card sx={{ flex: 1 }}>
          <CardHeader title="2. Mappatura colonne" subheader='{"campo_destinazione": "Intestazione colonna file"}' />
          <CardContent>
            <TextField multiline minRows={14} value={mapping} onChange={(e) => setMapping(e.target.value)} sx={{ fontFamily: "monospace" }} />
          </CardContent>
        </Card>
      </Stack>
      {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
      {result && (
        <Card sx={{ mt: 2 }}>
          <CardHeader title={`3. Esito: ${result.status}`} subheader={`${result.rows_ok}/${result.rows_total} righe valide, ${result.rows_error} errori`} />
          {result.errors.length > 0 && (
            <Table size="small">
              <TableHead><TableRow><TableCell>Riga</TableCell><TableCell>Errore</TableCell></TableRow></TableHead>
              <TableBody>{result.errors.slice(0, 200).map((e, i) => <TableRow key={i}><TableCell>{e.row}</TableCell><TableCell>{e.error}</TableCell></TableRow>)}</TableBody>
            </Table>
          )}
        </Card>
      )}
    </Box>
  );
}
