import { useEffect, useState } from "react";
import {
  Alert, Box, Button, Card, CardContent, CardHeader, FormControlLabel, MenuItem, Stack, Switch, Table, TableBody,
  TableCell, TableHead, TableRow, TextField, Typography,
} from "@mui/material";
import { useQuery } from "@tanstack/react-query";
import { api, errorMessage } from "@/api/client";

interface ImportResult { id: string; status: string; rows_total: number; rows_ok: number; rows_error: number; errors: { row: number; error: string }[] }

export default function ImportPage() {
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
      <Typography variant="h5" sx={{ mb: 2 }}>Import dati / migrazione SCALEMAN</Typography>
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
