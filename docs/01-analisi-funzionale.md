# 1. Analisi funzionale

## 1.1 Contesto e obiettivi

MetroCal sostituisce SCALEMAN nella gestione delle tarature di strumenti per pesare a funzionamento non automatico (NAWI), in un laboratorio che opera secondo **ISO/IEC 17025:2017**. È un'applicazione web multiutente installata su server Linux aziendale.

| Obiettivo | Come viene soddisfatto |
|---|---|
| Sostituire SCALEMAN | Copertura di anagrafiche, pianificazione, tarature, certificati e scadenzari; import Excel/CSV con mapping SCALEMAN |
| Flessibilità e usabilità | UI web Material UI, ricerca globale full-text, profili di calcolo e modelli di certificato configurabili da interfaccia/API |
| Tracciabilità metrologica | Ogni punto di prova registra le masse usate **e il certificato in vigore alla data**; il certificato riporta catena di riferibilità |
| Storico delle attività | Soft delete, versioni, storico certificati masse, revisioni dei certificati, audit trail per campo |
| Rigore dei dati di taratura | Workflow con segregazione dei compiti, dati immutabili dopo approvazione, snapshot di profilo e strumento usati nel calcolo |
| Personalizzazioni senza modifiche strutturali | Campi personalizzati JSONB, profili di calcolo JSON validati, modelli certificato HTML versionati, ruoli/permessi da DB |

## 1.2 Attori e ruoli

| Ruolo | Responsabilità tipiche |
|---|---|
| **Amministratore** | Utenti, ruoli, mappature gruppi AD, impostazioni |
| **Responsabile Qualità** | Approvazione, revoca certificati, modelli, audit, import |
| **Responsabile Tecnico** | Riesame e approvazione tarature, profili di calcolo, masse campione, autorizzazioni tecnici |
| **Pianificatore / Back office** | Clienti, strumenti, pianificazione interventi, import |
| **Tecnico taratore** | Esecuzione interventi, checklist, inserimento prove e calcolo |
| **Sola lettura** | Consultazione (es. commerciale, direzione) |

Dettaglio permessi: [07-sicurezza-ruoli-permessi.md](07-sicurezza-ruoli-permessi.md).

## 1.3 Moduli e requisiti funzionali

### M1 — Clienti
- RF-1.1 Anagrafica cliente: codice univoco, ragione sociale, P.IVA, CF, email, PEC, telefono, note, stato attivo, campi personalizzati.
- RF-1.2 Sedi multiple per cliente (indirizzo completo, sede principale).
- RF-1.3 Contatti per cliente/sede con flag "riceve notifiche scadenze".
- RF-1.4 Storico interventi e tarature del cliente (`GET /customers/{id}/history`).
- RF-1.5 Ricerca full-text (dizionario italiano) su codice, ragione sociale, P.IVA, note.

### M2 — Strumenti
- RF-2.1 Dati identificativi: matricola, marca, modello, codice interno, tipo, ubicazione, cliente/sede. Unicità marca+matricola.
- RF-2.2 Dati metrologici: unità, portata max, pesata min, divisione (unica: *e* = *d*), classe OIML (I–IIII), campi multipli (JSON `ranges`).
- RF-2.3 Nessuna periodicità né scadenza di taratura degli strumenti (lo scadenzario riguarda masse e tecnici).
- RF-2.4 Prove: i carichi di ripetibilità ed eccentricità sono dati dalle masse campione selezionate (somma dei nominali); numero di letture e di punti di appoggio libero; scostamenti di eccentricità rispetto al valore nominale del carico; nei punti di linearità lo zero si assume nullo e si mostra il valore nominale.
- RF-2.5 Allegati (foto targa, manuali, documenti).
- RF-2.6 Storico tarature dello strumento.

### M3 — Masse campione
- RF-3.1 Codice, matricola, serie/cassetta, valore nominale, unità, classe OIML R111 (E1…M3), materiale, densità, stato.
- RF-3.2 Certificati di taratura: numero, centro emittente, accreditamento, date, correzione di massa convenzionale δm_c, incertezza estesa U, k, PDF allegato.
- RF-3.3 Storico certificati: un solo certificato *corrente* (vincolo DB); i precedenti restano consultabili.
- RF-3.4 Una massa senza certificato valido alla data della taratura **non può essere usata** (blocco applicativo).

### M4 — Tecnici
- RF-4.1 Anagrafica, collegamento all'utente applicativo.
- RF-4.2 Competenze, qualifiche e formazione con scadenza (ISO 17025 §6.2).
- RF-4.3 Autorizzazioni per attività (eseguire, riesaminare, approvare, firmare), con limiti per classe, tipo strumento e portata, validità temporale, revoca.
- RF-4.4 Un tecnico non autorizzato alla data per lo strumento non può essere assegnato alla taratura.
- RF-4.5 Storico attività.

### M5 — Interventi
- RF-5.1 Pianificazione (numero automatico INT-AAAA-NNNNNN), cliente/sede, data, durata, descrizione.
- RF-5.2 Assegnazione tecnico; stati `planned → in_progress → completed` (o `cancelled`).
- RF-5.3 Checklist da modello; le voci obbligatorie devono essere spuntate prima della chiusura (utente e ora registrati).
- RF-5.4 Allegati fotografici; rapporto attività.

### M6 — Tarature
- RF-6.1 Creazione legata a strumento, tecnico, intervento (opz.), profilo di calcolo; condizioni ambientali (T inizio/fine, UR, pressione), luogo, regolazione eseguita.
- RF-6.2 Prove: **ripetibilità** (n letture a carico), **eccentricità** (centro + posizioni), **errori di indicazione/linearità** (punti con combinazioni di masse campione, indicazione a zero opzionale).
- RF-6.3 Calcoli secondo EURAMET cg-18 (vedi §1.5), **tutti configurabili** tramite profili di calcolo.
- RF-6.4 Criteri di accettazione configurabili: EMT OIML R76 (verifica prima/in servizio) o personalizzati; regola decisionale semplice o con banda di guardia (ILAC-G8).
- RF-6.5 Workflow: `draft → calculated → reviewed → approved`; riapertura solo con motivazione.
- RF-6.6 Segregazione: il riesame non può essere fatto dall'esecutore; l'approvazione non può essere fatta da chi ha riesaminato.

### M7 — Certificati (rapporti di taratura)
- RF-7.1 Emissione solo per tarature approvate; numerazione automatica annuale senza buchi (LAT-AAAA-NNNNNN).
- RF-7.2 Modelli HTML/CSS personalizzabili e versionati (ogni salvataggio = nuova revisione; i certificati emessi restano legati alla revisione usata).
- RF-7.3 PDF/A-3b generato da WeasyPrint; firma digitale **PAdES** con certificato PKCS#12.
- RF-7.4 Revisione: stesso numero, revisione +1, motivo obbligatorio; il precedente passa a `superseded`.
- RF-7.5 Revoca con motivazione. Integrità: SHA-256 salvato e verificato a ogni download.

### M8 — Audit trail
- RF-8.1 Per ogni INSERT/UPDATE/DELETE: utente, data e ora, IP, request id, tabella, record, campo, valore precedente, nuovo valore.
- RF-8.2 Registro append-only, scritto da trigger PostgreSQL (copre anche modifiche fuori dall'applicazione).
- RF-8.3 Consultazione con filtri e storico per singolo record dall'interfaccia.

### M9 — Scadenzari
- RF-9.1 Scadenze: tarature strumenti (clienti), certificati masse campione, qualifiche e autorizzazioni tecnici.
- RF-9.2 Notifiche email automatiche alle soglie configurate (default 60/30/7 giorni), una sola volta per soglia (registro `notification_log`).

### M10 — Dashboard
- RF-10.1 KPI: tarature aperte, da riesaminare, da approvare, strumenti scaduti, certificati emessi nell'anno, tasso di non conformità, revisioni certificati.
- RF-10.2 Scadenze a 30 giorni, interventi pianificati a 14 giorni, tarature per mese.

### Import dati
- RF-11.1 Import Excel (.xlsx) e CSV (rilevamento separatore) per clienti, strumenti, masse.
- RF-11.2 Mapping colonne configurabile, preset SCALEMAN; formato numeri/date italiano.
- RF-11.3 Modalità *simulazione* (validazione senza scrittura) con report errori per riga.
- RF-11.4 Import del **file anagrafiche** (un unico .xlsx con fogli Clienti, Sedi, Strumenti, Masse, nell'ordine): crea o aggiorna i record (clienti, sedi e masse per codice; strumenti per sede + matricola + matricola utilizzatore + modello + costruttore), con riepilogo per foglio ed errori/avvisi per riga. Portate e divisioni multi-campo separate da `\`; scadenza certificato masse = data taratura + 24 mesi (LAT) o + 12 mesi (altri); P.IVA numeriche completate con gli zeri iniziali persi da Excel. Modello vuoto scaricabile.

## 1.4 Requisiti non funzionali

| Requisito | Soluzione |
|---|---|
| Multiutente | API stateless (JWT), gunicorn multi-worker, PostgreSQL |
| Concorrenza dati | Lock ottimistico (`version` + HTTP 409), `SELECT … FOR UPDATE` per numerazioni ed emissione |
| Log completo | Log JSON strutturati con request id e utente; header `X-Request-ID` |
| Backup automatici | Container `backup`: `pg_dump` giornaliero + archivio allegati, checksum, retention |
| API documentate | OpenAPI 3 / Swagger UI su `/api/v1/docs`, ReDoc su `/api/v1/redoc` |
| Gestione allegati | Storage su volume, hash SHA-256, whitelist tipi MIME, limite dimensione |
| Ricerca full-text | Colonne `tsvector` generate + indici GIN, `websearch_to_tsquery` |
| Storicizzazione | Soft delete, versioni, revisioni modelli e certificati, storico certificati masse, audit |
| Sicurezza | LDAPS, privilegi minimi DB, Jinja sandbox, RBAC per endpoint |

## 1.5 Metodo di calcolo (default EURAMET cg-18 v4.0)

| Grandezza | Formula |
|---|---|
| Valore di riferimento | m_ref = Σ (m_N + δm_c) |
| Errore di indicazione | E = I − I₀ − m_ref |
| Ripetibilità | s = scarto tipo delle n indicazioni (si usa la prova con s massimo) |
| Eccentricità | u_rel(δI_ecc) = \|ΔI_ecc\|max / (2 · L_ecc · √3) |
| Incertezza indicazione | u²(I) = (d₀/2√3)² + (d_I/2√3)² + s² + (u_rel,ecc · I)² |
| Incertezza riferimento | u²(m_ref) = u²(δm_c) + u²(δm_B) + u²(δm_D); u(δm_c) = Σ U/k (lineare) o RSS |
| Incertezza errore | u²(E) = u²(I) + u²(m_ref) |
| Gradi di libertà | ν_eff = u⁴(E) / (s⁴/(n−1)) (Welch-Satterthwaite) |
| Fattore di copertura | k = t₉₅,₄₅(ν_eff) (GUM tab. G.2) oppure fisso |
| Incertezza estesa | U = k · u(E) |
| Funzione sull'intero campo | u²(W) ≈ α + β·W² (minimi quadrati, cg-18 §7.4.3) |
| Linearità | massimo scostamento degli errori dalla retta ai minimi quadrati |
| EMT OIML R76 | 0,5e / 1e / 1,5e per fascia di carico e classe; ×2 in servizio |
| Conformità | semplice \|E\| ≤ EMT · banda di guardia \|E\| + U ≤ EMT |

Parametri del profilo (`CalculationProfile`): modalità k, inclusione arrotondamento allo zero, modello ripetibilità (assoluto/relativo), combinazione incertezze masse, uso correzioni, incertezza relativa spinta aerostatica, fattore deriva, funzione d'incertezza, criteri di accettazione, cifre decimali. Ogni taratura salva **snapshot del profilo, dati strumento e versione del motore**: il risultato resta riproducibile anche se il profilo cambia.

### Modello alternativo «SCALEMAN» (profilo `SCALEMAN`)

Riproduce il documento *Modello di calcolo delle incertezze utilizzato dal sw. SCALEMAN* (rev. 02):

u_C = √[ (u₁ + … + uₙ)² + u_r² + d₀²/12 + d_I²/12 + I²·ΔEcc_max²/(12·L²) + mpe²/3 + mpe²·L²/(48·m_N²) ],  U_C = 2·u_C

- uᵢ incertezze tipo delle masse (U del certificato / k), sommate linearmente; u_r scarto tipo massimo delle prove di ripetibilità;
- d₀ divisione a carico nullo, d_I divisione al carico (campi multipli); L nominale del carico, I indicazione, m_N valore effettivo del carico;
- mpe somma degli EMT OIML R111 delle masse usate (tabella in `oiml_r111.py`; nominale non standard → nominale superiore, classe non prevista → classe meno accurata, massa senza classe → |δm| + U, sempre con avviso);
- k = 2 fisso. Il profilo si sceglie alla creazione della taratura.

Dalla versione 1.1.0 del motore, anche nel modello cg-18 si usano d₀ (campo più piccolo) a zero e d_I del campo che contiene il carico.

## 1.6 Flusso principale

```mermaid
flowchart LR
  P[Pianificazione intervento] --> A[Assegnazione tecnico]
  A --> C[Checklist + foto]
  C --> T[Nuova taratura]
  T --> D[Inserimento prove]
  D --> K[Calcolo cg-18]
  K -->|ricalcolo| D
  K --> R[Riesame<br/>≠ esecutore]
  R --> AP[Approvazione<br/>≠ riesaminatore]
  AP --> E[Emissione certificato<br/>numero + PDF/A + PAdES]
  E --> S[Aggiorna scadenze strumento]
  E -.riapertura motivata.-> D
  E -.correzione.-> RV[Revisione n+1<br/>sostituisce la precedente]
```
