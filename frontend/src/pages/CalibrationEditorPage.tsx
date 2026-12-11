import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import {
  Alert, Autocomplete, Box, Button, Card, CardContent, CardHeader, Chip, Dialog, DialogActions, DialogContent,
  DialogTitle, Grid2 as Grid, IconButton, Stack, Tab, Table, TableBody, TableCell, TableHead, TableRow, Tabs,
  TextField, Tooltip, Typography,
} from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import DeleteIcon from "@mui/icons-material/Delete";
import CalculateIcon from "@mui/icons-material/Calculate";
import SaveIcon from "@mui/icons-material/Save";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import dayjs from "dayjs";
import { api, errorMessage } from "@/api/client";
import { useEntity, useList } from "@/api/hooks";
import type { Calibration, Instrument, ReferenceMass, Report } from "@/api/types";
import { Can } from "@/auth/AuthContext";
import StatusChip, { VerdictChip } from "@/components/StatusChip";

interface RepRow { load: string; indications: string[] }
interface PointRow { mass_ids: string[]; indication: string; zero_indication: string }
interface TestsForm { repeatability: RepRow[]; ecc: { load: string; center: string; positions: Record<string, string> } | null; indication: PointRow[] }

const n = (v: number | null | undefined, d = 6) => (v === null || v === undefined || typeof v !== "number" ? "—" : v.toFixed(d));
const TO_KG: Record<string, number> = { mg: 1e-6, g: 1e-3, kg: 1, t: 1000 };

/** Converte un valore digitato ("1.234,5", "0,5 kg", " 12 ") in stringa numerica; vuoto → null. */
function parseNum(raw: string, label: string): string | null {
  let v = raw.trim().replace(/\s+/g, "").replace(/(mg|kg|g|t)$/i, "");
  if (v === "") return null;
  if (v.includes(",") && v.includes(".")) v = v.replace(/\./g, "").replace(",", ".");  // 1.234,5
  else v = v.replace(",", ".");
  if (!/^[-+]?\d*\.?\d+([eE][-+]?\d+)?$/.test(v)) throw new Error(`${label}: valore non valido «${raw}»`);
  return v;
}
const req = (raw: string, label: string) => {
  const v = parseNum(raw, label);
  if (v === null) throw new Error(`${label}: valore obbligatorio`);
  return v;
};

function fromCalibration(cal: Calibration): TestsForm {
  const rep = cal.tests.filter((t) => t.test_type === "repeatability")
    .map((t) => ({ load: String(Number(t.load)), indications: t.readings.map((r) => String(Number(r.indication))) }));
  const eccT = cal.tests.find((t) => t.test_type === "eccentricity");
  const ind = cal.tests.find((t) => t.test_type === "indication");
  return {
    repeatability: rep.length ? rep : [{ load: "", indications: ["", "", "", "", ""] }],
    ecc: eccT ? {
      load: String(Number(eccT.load)),
      center: String(Number(eccT.readings.find((r) => r.position === "C")?.indication ?? 0)),
      positions: Object.fromEntries(eccT.readings.filter((r) => r.position !== "C").map((r) => [r.position!, String(Number(r.indication))])),
    } : { load: "", center: "", positions: { "1": "", "2": "", "3": "", "4": "" } },
    indication: ind?.readings.map((r) => ({ mass_ids: r.mass_ids ?? [], indication: String(Number(r.indication)), zero_indication: r.zero_indication ? String(Number(r.zero_indication)) : "" }))
      ?? [{ mass_ids: [], indication: "", zero_indication: "" }],
  };
}

export default function CalibrationEditorPage() {
  const { id } = useParams();
  const qc = useQueryClient();
  const { data: cal, refetch } = useEntity<Calibration>("calibrations", id);
  const { data: inst } = useEntity<Instrument>("instruments", cal?.instrument_id);
  const { data: masses } = useList<ReferenceMass>("reference-masses", { limit: 500, status: "active" });
  const { data: reports } = useQuery({
    queryKey: ["reports", "list", { calibration_id: id }],
    queryFn: async () => (await api.get<{ items: Report[] }>("/reports", { params: { calibration_id: id } })).data.items,
    enabled: !!id,
  });
  const [tab, setTab] = useState(0);
  const [form, setForm] = useState<TestsForm | null>(null);
  const [msg, setMsg] = useState<{ sev: "success" | "error"; text: string } | null>(null);
  const [dialog, setDialog] = useState<null | "reopen" | "issue">(null);
  const [reason, setReason] = useState("");

  // Reinizializza il form solo quando cambia la taratura o la sua versione (non ad ogni refetch),
  // altrimenti le masse selezionate e non ancora salvate verrebbero perse.
  useEffect(() => { if (cal) setForm(fromCalibration(cal)); }, [cal?.id, cal?.version]);
  if (!cal || !form) return null;

  const editable = cal.status === "draft" || cal.status === "calculated";
  const unit = inst?.unit ?? "";
  const massLabel = (m: ReferenceMass) =>
    `${m.code} — ${Number(m.nominal_value).toLocaleString("it-IT")} ${m.unit}, ${m.accuracy_class ?? "ND"}${m.set_code ? ` (${m.set_code})` : ""}`;
  const inUnit = (m: ReferenceMass) => Number(m.nominal_value) * (TO_KG[m.unit] ?? 1) / (TO_KG[unit] ?? 1);
  // masse più grandi in cima: per gli strumenti di grande portata si trovano subito
  const massOptions = [...(masses?.items ?? [])].sort((a, b) => inUnit(b) - inUnit(a) || a.code.localeCompare(b.code));

  const run = async (fn: () => Promise<unknown>, ok: string) => {
    setMsg(null);
    try {
      await fn();
      setMsg({ sev: "success", text: ok });
      await refetch();
      await qc.invalidateQueries({ queryKey: ["reports"] });
    } catch (e) { setMsg({ sev: "error", text: errorMessage(e) }); }
  };

  const saveTests = () => run(() => {
    const repeatability = form.repeatability.filter((r) => r.load.trim()).map((r, i) => ({
      load: req(r.load, `Ripetibilità ${i + 1} — carico`),
      indications: r.indications.map((x, j) => parseNum(x, `Ripetibilità ${i + 1} — I${j + 1}`)).filter((x): x is string => x !== null),
    }));
    let eccentricity = null;
    if (form.ecc && form.ecc.load.trim()) {
      const positions = Object.fromEntries(Object.entries(form.ecc.positions)
        .map(([k, v]) => [k, parseNum(v, `Eccentricità — posizione ${k}`)] as const).filter(([, v]) => v !== null));
      if (!Object.keys(positions).length) throw new Error("Eccentricità: inserire almeno una posizione periferica");
      eccentricity = { load: req(form.ecc.load, "Eccentricità — carico"), center: req(form.ecc.center, "Eccentricità — centro (C)"), positions };
    }
    const indication = form.indication.filter((p) => p.indication.trim() || p.mass_ids.length).map((p, i) => {
      if (!p.mass_ids.length) throw new Error(`Punto ${i + 1}: selezionare le masse campione`);
      return { mass_ids: p.mass_ids, indication: req(p.indication, `Punto ${i + 1} — indicazione`),
        zero_indication: parseNum(p.zero_indication, `Punto ${i + 1} — zero`) };
    });
    return api.put(`/calibrations/${cal.id}/tests`, { version: cal.version, repeatability, eccentricity, indication });
  }, "Dati delle prove salvati");

  const action = (path: string, body: object, ok: string) => run(() => api.post(`/calibrations/${cal.id}/${path}`, { version: cal.version, ...body }), ok);
  const setRep = (i: number, r: RepRow) => setForm({ ...form, repeatability: form.repeatability.map((x, j) => (j === i ? r : x)) });
  const setPt = (i: number, p: PointRow) => setForm({ ...form, indication: form.indication.map((x, j) => (j === i ? p : x)) });
  const res = cal.results;

  return (
    <Box>
      <Stack direction="row" spacing={2} alignItems="center" sx={{ mb: 2 }}>
        <Box sx={{ flexGrow: 1 }}>
          <Typography variant="h5">Taratura {cal.number}</Typography>
          <Typography color="text.secondary">
            {inst ? `${inst.manufacturer} ${inst.model ?? ""} s/n ${inst.serial_number} — ${inst.customer_name} — Max ${Number(inst.max_capacity)} ${unit}, d = ${Number(inst.division_d)} ${unit}, cl. ${inst.accuracy_class ?? "—"}` : ""}
            {" · "}{dayjs(cal.calibration_date).format("DD/MM/YYYY")}
          </Typography>
        </Box>
        <StatusChip status={cal.status} />
        <VerdictChip passed={cal.overall_passed} />
      </Stack>

      {/* barra workflow */}
      <Stack direction="row" spacing={1} sx={{ mb: 2 }} flexWrap="wrap" useFlexGap>
        <Can perm="calibrations:write">
          <Button startIcon={<SaveIcon />} variant="outlined" disabled={!editable} onClick={saveTests}>Salva prove</Button>
          <Button startIcon={<CalculateIcon />} variant="contained" disabled={!editable || !cal.tests.length}
            onClick={() => action("calculate", {}, "Calcolo eseguito")}>Calcola</Button>
        </Can>
        <Can perm="calibrations:review">
          <Button variant="contained" color="warning" disabled={cal.status !== "calculated"} onClick={() => action("review", {}, "Riesame registrato")}>Riesamina</Button>
        </Can>
        <Can perm="calibrations:approve">
          <Button variant="contained" color="success" disabled={cal.status !== "reviewed"} onClick={() => action("approve", {}, "Taratura approvata")}>Approva</Button>
          <Button color="error" disabled={cal.status === "draft"} onClick={() => { setReason(""); setDialog("reopen"); }}>Riapri</Button>
        </Can>
        <Button disabled={!res} href={`/api/v1/calibrations/${cal.id}/preview`} target="_blank"
          onClick={(e) => { e.preventDefault(); void api.get(`/calibrations/${cal.id}/preview`, { responseType: "text" }).then((r) => { const w = window.open(); w?.document.write(r.data); }); }}>
          Anteprima certificato
        </Button>
        <Can perm="reports:issue">
          <Button variant="contained" disabled={cal.status !== "approved"} onClick={() => { setReason(""); setDialog("issue"); }}>Emetti certificato</Button>
        </Can>
      </Stack>
      {msg && <Alert severity={msg.sev} sx={{ mb: 2 }} onClose={() => setMsg(null)}>{msg.text}</Alert>}

      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2 }}>
        <Tab label="Prove" /><Tab label="Risultati" disabled={!res} /><Tab label={`Certificati (${reports?.length ?? 0})`} />
      </Tabs>

      {tab === 0 && (
        <Grid container spacing={2}>
          <Grid size={{ xs: 12, lg: 6 }}>
            <Card>
              <CardHeader title="Ripetibilità" subheader={`Indicazioni ripetute allo stesso carico (${unit})`}
                action={editable && <IconButton onClick={() => setForm({ ...form, repeatability: [...form.repeatability, { load: "", indications: ["", "", "", "", ""] }] })}><AddIcon /></IconButton>} />
              <CardContent>
                {form.repeatability.map((r, i) => (
                  <Stack key={i} direction="row" spacing={1} sx={{ mb: 1 }} alignItems="center">
                    <TextField label="Carico" sx={{ width: 110, flexShrink: 0 }} disabled={!editable} value={r.load} onChange={(e) => setRep(i, { ...r, load: e.target.value })} />
                    {r.indications.map((v, j) => (
                      <TextField key={j} label={`I${j + 1}`} disabled={!editable} value={v}
                        onChange={(e) => setRep(i, { ...r, indications: r.indications.map((x, k) => (k === j ? e.target.value : x)) })} />
                    ))}
                    {editable && <IconButton size="small" onClick={() => setRep(i, { ...r, indications: [...r.indications, ""] })}><AddIcon fontSize="small" /></IconButton>}
                  </Stack>
                ))}
              </CardContent>
            </Card>
          </Grid>
          <Grid size={{ xs: 12, lg: 6 }}>
            <Card>
              <CardHeader title="Eccentricità" subheader="Centro (C) e posizioni periferiche" />
              <CardContent>
                {form.ecc && (
                  <Stack direction="row" spacing={1}>
                    <TextField label="Carico" disabled={!editable} value={form.ecc.load} onChange={(e) => setForm({ ...form, ecc: { ...form.ecc!, load: e.target.value } })} />
                    <TextField label="C" disabled={!editable} value={form.ecc.center} onChange={(e) => setForm({ ...form, ecc: { ...form.ecc!, center: e.target.value } })} />
                    {Object.entries(form.ecc.positions).map(([p, v]) => (
                      <TextField key={p} label={`Pos. ${p}`} disabled={!editable} value={v}
                        onChange={(e) => setForm({ ...form, ecc: { ...form.ecc!, positions: { ...form.ecc!.positions, [p]: e.target.value } } })} />
                    ))}
                  </Stack>
                )}
              </CardContent>
            </Card>
          </Grid>
          <Grid size={12}>
            <Card>
              <CardHeader title="Errori di indicazione / linearità" subheader="Masse campione applicate e indicazione letta"
                action={editable && <Tooltip title="Aggiungi un punto di prova"><Button size="small" startIcon={<AddIcon />} onClick={() => setForm({ ...form, indication: [...form.indication, { mass_ids: [], indication: "", zero_indication: "" }] })}>Punto</Button></Tooltip>} />
              <CardContent>
                {form.indication.map((p, i) => {
                  const selected = masses?.items.filter((m) => p.mass_ids.includes(m.id)) ?? [];
                  const nominal = +selected.reduce((s, m) => s + inUnit(m), 0).toPrecision(12);
                  return (
                    <Stack key={i} direction="row" spacing={1} sx={{ mb: 1.5 }} alignItems="flex-start">
                      <Autocomplete multiple sx={{ flex: 1, minWidth: 320 }} size="small" disabled={!editable} options={massOptions}
                        value={selected} getOptionLabel={massLabel} isOptionEqualToValue={(a, b) => a.id === b.id}
                        disableCloseOnSelect filterSelectedOptions noOptionsText="Nessuna massa"
                        renderTags={(value, getTagProps) => value.map((m, k) => {
                          const { key, ...tagProps } = getTagProps({ index: k });
                          return <Tooltip key={key} title={massLabel(m)}><Chip size="small" {...tagProps} label={`${m.code} · ${Number(m.nominal_value).toLocaleString("it-IT")} ${m.unit}`} /></Tooltip>;
                        })}
                        onChange={(_, v) => setPt(i, { ...p, mass_ids: v.map((m) => m.id) })}
                        renderInput={(params) => <TextField {...params} placeholder={selected.length ? "Aggiungi massa…" : "Cerca massa (codice, nominale, pesiera)…"}
                          helperText={i === 0 ? "Più masse nello stesso punto: selezionale tutte in questo campo" : undefined} label={`Punto ${i + 1} — masse (Σ nominale ${nominal ? `${nominal.toLocaleString("it-IT")} ${unit}` : "—"})`} />} />
                      <TextField label="Zero" sx={{ width: 100, flexShrink: 0 }} disabled={!editable} value={p.zero_indication} onChange={(e) => setPt(i, { ...p, zero_indication: e.target.value })} />
                      <TextField label="Indicazione" sx={{ width: 140, flexShrink: 0 }} disabled={!editable} value={p.indication} onChange={(e) => setPt(i, { ...p, indication: e.target.value })} />
                      {editable && <IconButton size="small" onClick={() => setForm({ ...form, indication: form.indication.filter((_, j) => j !== i) })}><DeleteIcon fontSize="small" /></IconButton>}
                    </Stack>
                  );
                })}
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      )}

      {tab === 1 && res && (
        <Stack spacing={2}>
          {res.warnings.length > 0 && <Alert severity="warning">{res.warnings.join(" · ")}</Alert>}
          <Card>
            <CardHeader title="Errori di indicazione e incertezza estesa" />
            <Table size="small">
              <TableHead><TableRow>
                {["Riferimento", "Indicazione", "Errore E", "u(E)", "ν_eff", "k", "U(E)", "EMT", "Esito"].map((h) => <TableCell key={h} align="right">{h}</TableCell>)}
              </TableRow></TableHead>
              <TableBody>
                {res.points.map((p, i) => (
                  <TableRow key={i}>
                    <TableCell align="right">{n(p.reference_value)}</TableCell><TableCell align="right">{n(p.indication)}</TableCell>
                    <TableCell align="right">{n(p.error)}</TableCell><TableCell align="right">{n(p.u_combined)}</TableCell>
                    <TableCell align="right">{typeof p.nu_eff === "number" ? p.nu_eff.toFixed(1) : "∞"}</TableCell>
                    <TableCell align="right">{p.k.toFixed(2)}</TableCell>
                    <TableCell align="right"><b>{n(p.expanded_uncertainty)}</b></TableCell><TableCell align="right">{n(p.mpe)}</TableCell>
                    <TableCell align="right"><VerdictChip passed={p.passed} /></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Card>
          <Stack direction={{ xs: "column", md: "row" }} spacing={2}>
            <Card sx={{ flex: 1 }}><CardHeader title="Ripetibilità" />
              <CardContent>{res.repeatability.map((r, i) => (
                <Typography key={i}>Carico {r.load} {unit}: n={r.n}, s={n(r.std_dev)}, escursione={n(r.range)} — <VerdictChip passed={r.passed} /></Typography>))}
              </CardContent></Card>
            <Card sx={{ flex: 1 }}><CardHeader title="Eccentricità" />
              <CardContent>{res.eccentricity && (
                <Typography>|ΔI|max = {n(res.eccentricity.max_abs_deviation)} {unit} (EMT {n(res.eccentricity.mpe)}) — <VerdictChip passed={res.eccentricity.passed} /></Typography>)}
              </CardContent></Card>
            <Card sx={{ flex: 1 }}><CardHeader title="Linearità e funzione U(W)" />
              <CardContent>
                <Typography>Non linearità max: {n(res.linearity_max_deviation)} {unit}</Typography>
                {res.uncertainty_function && <Typography>u²(W) = {res.uncertainty_function.alpha.toExponential(3)} + {res.uncertainty_function.beta.toExponential(3)}·W²</Typography>}
              </CardContent></Card>
          </Stack>
          <Card><CardHeader title="Riferibilità — masse utilizzate" />
            <CardContent>{res.masses_used.map((m) => <Chip key={m.code} sx={{ mr: 1, mb: 1 }} label={`${m.code} ${m.nominal} ${m.unit} — cert. ${m.certificate} (scad. ${dayjs(m.expiry_date).format("DD/MM/YYYY")})`} />)}</CardContent>
          </Card>
        </Stack>
      )}

      {tab === 2 && (
        <Card>
          <Table size="small">
            <TableHead><TableRow><TableCell>Numero</TableCell><TableCell>Rev.</TableCell><TableCell>Stato</TableCell><TableCell>Emesso</TableCell><TableCell>Firma</TableCell><TableCell>Motivo revisione</TableCell><TableCell /></TableRow></TableHead>
            <TableBody>
              {reports?.map((r) => (
                <TableRow key={r.id}>
                  <TableCell>{r.number}</TableCell><TableCell>{r.revision}</TableCell><TableCell><StatusChip status={r.status} /></TableCell>
                  <TableCell>{dayjs(r.issued_at).format("DD/MM/YYYY HH:mm")} — {r.issued_by}</TableCell>
                  <TableCell>{r.signed ? `PAdES (${r.signed_by})` : "—"}</TableCell><TableCell>{r.revision_reason ?? ""}</TableCell>
                  <TableCell><Button size="small" onClick={() => openPdf(r.id)}>PDF</Button></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
      )}

      <Dialog open={!!dialog} onClose={() => setDialog(null)} maxWidth="sm" fullWidth>
        <DialogTitle>{dialog === "reopen" ? "Riapri taratura" : "Emetti certificato"}</DialogTitle>
        <DialogContent>
          {dialog === "issue" && !reports?.some((r) => r.status === "issued")
            ? <Typography>Verrà assegnato un nuovo numero di certificato e il PDF sarà firmato digitalmente.</Typography>
            : <TextField sx={{ mt: 1 }} multiline minRows={3} required value={reason} onChange={(e) => setReason(e.target.value)}
                label={dialog === "reopen" ? "Motivazione (obbligatoria, registrata nell'audit)" : "Motivo della revisione del certificato"} />}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDialog(null)}>Annulla</Button>
          <Button variant="contained" onClick={async () => {
            const d = dialog;
            setDialog(null);
            if (d === "reopen") await action("reopen", { reason }, "Taratura riaperta");
            else await run(() => api.post(`/calibrations/${cal.id}/report`, { sign: true, revision_reason: reason || null }), "Certificato emesso");
          }}>Conferma</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

export async function openPdf(reportId: string) {
  const r = await api.get(`/reports/${reportId}/pdf`, { responseType: "blob" });
  window.open(URL.createObjectURL(r.data), "_blank");
}
