import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import {
  Alert, Autocomplete, Box, Button, Card, CardContent, CardHeader, Chip, Dialog, DialogActions, DialogContent,
  DialogTitle, Grid2 as Grid, IconButton, InputAdornment, Stack, Tab, Table, TableBody, TableCell, TableHead, TableRow, Tabs,
  TextField, Tooltip, Typography,
} from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import DeleteIcon from "@mui/icons-material/Delete";
import CloseIcon from "@mui/icons-material/Close";
import CalculateIcon from "@mui/icons-material/Calculate";
import SaveIcon from "@mui/icons-material/Save";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import dayjs from "dayjs";
import { api, errorMessage } from "@/api/client";
import { useEntity, useList } from "@/api/hooks";
import type { Calibration, Instrument, ReferenceMass, Report } from "@/api/types";
import { Can } from "@/auth/AuthContext";
import StatusChip, { VerdictChip } from "@/components/StatusChip";

interface RepRow { mass_ids: string[]; legacy_load: string; indications: string[] }
interface EccForm { mass_ids: string[]; legacy_load: string; positions: string[] }
interface PointRow { mass_ids: string[]; indication: string }
interface TestsForm { repeatability: RepRow[]; ecc: EccForm; indication: PointRow[] }

const newRep = (): RepRow => ({ mass_ids: [], legacy_load: "", indications: ["", "", ""] });
const newEcc = (): EccForm => ({ mass_ids: [], legacy_load: "", positions: ["", "", "", "", ""] });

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
  const num = (v: string | null | undefined) => (v === null || v === undefined ? "" : String(Number(v)));
  const rep = cal.tests.filter((t) => t.test_type === "repeatability").map((t) => {
    const mass_ids = t.readings[0]?.mass_ids ?? [];
    return { mass_ids, legacy_load: mass_ids.length ? "" : num(t.load), indications: t.readings.map((r) => num(r.indication)) };
  });
  const eccT = cal.tests.find((t) => t.test_type === "eccentricity");
  const ind = cal.tests.find((t) => t.test_type === "indication");
  let ecc = newEcc();
  if (eccT) {
    const mass_ids = eccT.readings[0]?.mass_ids ?? [];
    // eventuale lettura al centro (C) di tarature precedenti: diventa il primo punto di appoggio
    const sorted = [...eccT.readings].sort((x, y) => (x.position === "C" ? -1 : y.position === "C" ? 1 : x.sequence - y.sequence));
    ecc = { mass_ids, legacy_load: mass_ids.length ? "" : num(eccT.load), positions: sorted.map((r) => num(r.indication)) };
  }
  return {
    repeatability: rep.length ? rep : [newRep()],
    ecc,
    indication: ind?.readings.length ? ind.readings.map((r) => ({ mass_ids: r.mass_ids ?? [], indication: num(r.indication) })) : [{ mass_ids: [], indication: "" }],
  };
}

/** Selezione multipla di masse campione: il carico è la somma dei nominali. */
function MassPicker({ value, onChange, options, label, disabled, sum, unit, helperText, legacyLoad }: {
  value: ReferenceMass[]; onChange: (ids: string[]) => void; options: ReferenceMass[]; label: string; disabled: boolean;
  sum: (ms: ReferenceMass[]) => number; unit: string; helperText?: string; legacyLoad?: string;
}) {
  const total = +sum(value).toPrecision(12);
  const fullLabel = (m: ReferenceMass) =>
    `${m.code} — ${Number(m.nominal_value).toLocaleString("it-IT")} ${m.unit}, ${m.accuracy_class ?? "ND"}${m.set_code ? ` (${m.set_code})` : ""}`;
  return (
    <Autocomplete multiple sx={{ flex: 1, minWidth: 320 }} size="small" disabled={disabled} options={options}
      value={value} getOptionLabel={fullLabel} isOptionEqualToValue={(a, b) => a.id === b.id}
      disableCloseOnSelect filterSelectedOptions noOptionsText="Nessuna massa"
      onChange={(_, v) => onChange(v.map((m) => m.id))}
      renderTags={(v, getTagProps) => v.map((m, k) => {
        const { key, ...tagProps } = getTagProps({ index: k });
        return <Tooltip key={key} title={fullLabel(m)}><Chip size="small" {...tagProps} label={`${m.code} · ${Number(m.nominal_value).toLocaleString("it-IT")} ${m.unit}`} /></Tooltip>;
      })}
      renderInput={(params) => (
        <TextField {...params} placeholder={value.length ? "Aggiungi massa…" : "Cerca massa (codice, nominale, pesiera)…"}
          helperText={!value.length && legacyLoad ? `Carico registrato senza masse: ${legacyLoad} ${unit} — seleziona le masse` : helperText}
          label={`${label} (Σ nominale ${total ? `${total.toLocaleString("it-IT")} ${unit}` : "—"})`} />
      )} />
  );
}

/** Campo lettura con pulsante di rimozione (letture di ripetibilità, punti di appoggio). */
function ReadingField({ label, value, disabled, onChange, onRemove }: {
  label: string; value: string; disabled: boolean; onChange: (v: string) => void; onRemove?: () => void;
}) {
  return (
    <TextField label={label} size="small" sx={{ width: 120 }} disabled={disabled} value={value} onChange={(e) => onChange(e.target.value)}
      slotProps={{ input: { endAdornment: onRemove && (
        <InputAdornment position="end"><Tooltip title={`Rimuovi ${label}`}><IconButton size="small" edge="end" tabIndex={-1} onClick={onRemove}><CloseIcon sx={{ fontSize: 14 }} /></IconButton></Tooltip></InputAdornment>
      ) } }} />
  );
}

export default function CalibrationEditorPage() {
  const { id } = useParams();
  const qc = useQueryClient();
  const { data: cal, refetch } = useEntity<Calibration>("calibrations", id);
  const { data: inst } = useEntity<Instrument>("instruments", cal?.instrument_id);
  const { data: masses } = useList<ReferenceMass>("reference-masses", { limit: 2000, status: "active", order_by: "code" });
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
  const pick = (ids: string[]) => ids.map((id) => masses?.items.find((m) => m.id === id)).filter((m): m is ReferenceMass => !!m);
  const sum = (ms: ReferenceMass[]) => ms.reduce((t, m) => t + inUnit(m), 0);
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
    const loadOf = (mass_ids: string[], legacy: string, what: string) =>
      (mass_ids.length ? { mass_ids } : legacy ? { load: req(legacy, `${what} — carico`) } : null);
    const repeatability = form.repeatability.flatMap((r, i) => {
      const what = `Ripetibilità, prova ${i + 1}`;
      const indications = r.indications.map((x, j) => parseNum(x, `${what} — lettura ${j + 1}`)).filter((x): x is string => x !== null);
      const load = loadOf(r.mass_ids, r.legacy_load, what);
      if (!load && !indications.length) return [];  // riga vuota: ignorata
      if (!load) throw new Error(`${what}: selezionare le masse del carico`);
      if (indications.length < 2) throw new Error(`${what}: servono almeno 2 letture`);
      return [{ ...load, indications }];
    });
    let eccentricity = null;
    const positions = Object.fromEntries(form.ecc.positions
      .map((v, k) => [String(k + 1), parseNum(v, `Eccentricità — appoggio ${k + 1}`)] as const).filter(([, v]) => v !== null));
    const eccLoad = loadOf(form.ecc.mass_ids, form.ecc.legacy_load, "Eccentricità");
    if (eccLoad || Object.keys(positions).length) {
      if (!eccLoad) throw new Error("Eccentricità: selezionare le masse del carico");
      if (!Object.keys(positions).length) throw new Error("Eccentricità: inserire almeno un punto di appoggio");
      eccentricity = { ...eccLoad, positions };
    }
    const indication = form.indication.filter((p) => p.indication.trim() || p.mass_ids.length).map((p, i) => {
      if (!p.mass_ids.length) throw new Error(`Punto ${i + 1}: selezionare le masse campione`);
      return { mass_ids: p.mass_ids, indication: req(p.indication, `Punto ${i + 1} — indicazione`), zero_indication: null };
    });
    return api.put(`/calibrations/${cal.id}/tests`, { version: cal.version, repeatability, eccentricity, indication });
  }, "Dati delle prove salvati");

  const action = (path: string, body: object, ok: string) => run(() => api.post(`/calibrations/${cal.id}/${path}`, { version: cal.version, ...body }), ok);
  const setRep = (i: number, r: RepRow) => setForm({ ...form, repeatability: form.repeatability.map((x, j) => (j === i ? r : x)) });
  const setPt = (i: number, p: PointRow) => setForm({ ...form, indication: form.indication.map((x, j) => (j === i ? p : x)) });
  const setEcc = (e: EccForm) => setForm({ ...form, ecc: e });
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
            <Card sx={{ height: "100%" }}>
              <CardHeader title="Ripetibilità" subheader={`Letture ripetute con lo stesso carico (${unit})`}
                action={editable && <Tooltip title="Aggiungi una prova di ripetibilità"><Button size="small" startIcon={<AddIcon />}
                  onClick={() => setForm({ ...form, repeatability: [...form.repeatability, newRep()] })}>Prova</Button></Tooltip>} />
              <CardContent>
                {form.repeatability.map((r, i) => (
                  <Box key={i} sx={{ mb: 2, pb: 1.5, borderBottom: i < form.repeatability.length - 1 ? 1 : 0, borderColor: "divider" }}>
                    <Stack direction="row" spacing={1} alignItems="flex-start">
                      <MassPicker label={`Prova ${i + 1} — carico`} value={pick(r.mass_ids)} options={massOptions} disabled={!editable}
                        sum={sum} unit={unit} legacyLoad={r.legacy_load} onChange={(ids) => setRep(i, { ...r, mass_ids: ids })} />
                      {editable && <Tooltip title="Elimina prova"><IconButton size="small" sx={{ mt: 0.5 }}
                        onClick={() => setForm({ ...form, repeatability: form.repeatability.filter((_, j) => j !== i) })}><DeleteIcon fontSize="small" /></IconButton></Tooltip>}
                    </Stack>
                    <Stack direction="row" spacing={1} sx={{ mt: 1.5, flexWrap: "wrap", rowGap: 1 }} alignItems="center">
                      {r.indications.map((v, j) => (
                        <ReadingField key={j} label={`L${j + 1}`} value={v} disabled={!editable}
                          onChange={(x) => setRep(i, { ...r, indications: r.indications.map((y, k) => (k === j ? x : y)) })}
                          onRemove={editable && r.indications.length > 2 ? () => setRep(i, { ...r, indications: r.indications.filter((_, k) => k !== j) }) : undefined} />
                      ))}
                      {editable && <Tooltip title="Aggiungi lettura"><IconButton size="small" onClick={() => setRep(i, { ...r, indications: [...r.indications, ""] })}><AddIcon fontSize="small" /></IconButton></Tooltip>}
                    </Stack>
                  </Box>
                ))}
                {!form.repeatability.length && <Typography color="text.secondary">Nessuna prova di ripetibilità.</Typography>}
              </CardContent>
            </Card>
          </Grid>
          <Grid size={{ xs: 12, lg: 6 }}>
            <Card sx={{ height: "100%" }}>
              <CardHeader title="Eccentricità" subheader={`Indicazione in ogni punto di appoggio (${unit}); scostamenti rispetto al valore nominale`} />
              <CardContent>
                <MassPicker label="Carico" value={pick(form.ecc.mass_ids)} options={massOptions} disabled={!editable}
                  sum={sum} unit={unit} legacyLoad={form.ecc.legacy_load} onChange={(ids) => setEcc({ ...form.ecc, mass_ids: ids })} />
                <Stack direction="row" spacing={1} sx={{ mt: 1.5, flexWrap: "wrap", rowGap: 1 }} alignItems="center">
                  {form.ecc.positions.map((v, k) => (
                    <ReadingField key={k} label={`Appoggio ${k + 1}`} value={v} disabled={!editable}
                      onChange={(x) => setEcc({ ...form.ecc, positions: form.ecc.positions.map((y, j) => (j === k ? x : y)) })}
                      onRemove={editable && form.ecc.positions.length > 1 ? () => setEcc({ ...form.ecc, positions: form.ecc.positions.filter((_, j) => j !== k) }) : undefined} />
                  ))}
                  {editable && <Tooltip title="Aggiungi punto di appoggio"><IconButton size="small" onClick={() => setEcc({ ...form.ecc, positions: [...form.ecc.positions, ""] })}><AddIcon fontSize="small" /></IconButton></Tooltip>}
                </Stack>
              </CardContent>
            </Card>
          </Grid>
          <Grid size={12}>
            <Card>
              <CardHeader title="Errori di indicazione / linearità" subheader="Masse campione applicate e indicazione letta"
                action={editable && <Tooltip title="Aggiungi un punto di prova"><Button size="small" startIcon={<AddIcon />} onClick={() => setForm({ ...form, indication: [...form.indication, { mass_ids: [], indication: "" }] })}>Punto</Button></Tooltip>} />
              <CardContent>
                {form.indication.map((p, i) => {
                  const selected = pick(p.mass_ids);
                  const nominal = +sum(selected).toPrecision(12);
                  return (
                    <Stack key={i} direction="row" spacing={1} sx={{ mb: 1.5 }} alignItems="flex-start">
                      <MassPicker label={`Punto ${i + 1} — masse`} value={selected} options={massOptions} disabled={!editable}
                        sum={sum} unit={unit} helperText={i === 0 ? "Più masse nello stesso punto: selezionale tutte in questo campo" : undefined}
                        onChange={(ids) => setPt(i, { ...p, mass_ids: ids })} />
                      <TextField label={`Valore nominale (${unit})`} size="small" sx={{ width: 170, flexShrink: 0 }} disabled
                        value={nominal ? nominal.toLocaleString("it-IT") : ""} />
                      <TextField label={`Indicazione (${unit})`} size="small" sx={{ width: 150, flexShrink: 0 }} disabled={!editable} value={p.indication}
                        onChange={(e) => setPt(i, { ...p, indication: e.target.value })} />
                      {editable && <IconButton size="small" sx={{ mt: 0.5 }} onClick={() => setForm({ ...form, indication: form.indication.filter((_, j) => j !== i) })}><DeleteIcon fontSize="small" /></IconButton>}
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
              <CardContent sx={{ overflowX: "auto" }}>{res.repeatability.map((r0, i) => {
                // risultati calcolati prima dell'aggiornamento: le prove si prendono dai dati registrati
                const repT = cal.tests.filter((t) => t.test_type === "repeatability")[i];
                const r = { ...r0, indications: r0.indications?.length ? r0.indications : (repT?.readings.map((x) => Number(x.indication)) ?? []) };
                return (
                <Table key={i} size="small" sx={{ mb: 1 }}>
                  <TableHead><TableRow>
                    <TableCell>Carico ({unit})</TableCell>
                    {(r.indications ?? []).map((_, j) => <TableCell key={j} align="right">Prova {j + 1}</TableCell>)}
                    <TableCell align="right">Prova max − Prova min</TableCell><TableCell align="right">EMP (e)</TableCell>
                    <TableCell align="right">Incertezza tipo (u)</TableCell><TableCell align="center">Esito</TableCell>
                  </TableRow></TableHead>
                  <TableBody><TableRow>
                    <TableCell>{r.load.toLocaleString("it-IT")}</TableCell>
                    {(r.indications ?? []).map((v, j) => <TableCell key={j} align="right">{v.toLocaleString("it-IT")}</TableCell>)}
                    <TableCell align="right">{r.range.toLocaleString("it-IT")}</TableCell>
                    <TableCell align="right">{r.mpe_divisions == null ? "—" : r.mpe_divisions.toLocaleString("it-IT", { maximumFractionDigits: 1 })}</TableCell>
                    <TableCell align="right">{n(r.standard_uncertainty ?? r.std_dev)}</TableCell>
                    <TableCell align="center"><VerdictChip passed={r.passed} /></TableCell>
                  </TableRow></TableBody>
                </Table>);
              })}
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
