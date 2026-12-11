# 3. Schema API REST

Base URL: `https://<server>/api/v1` — documentazione interattiva **Swagger UI** su `/api/v1/docs`, **ReDoc** su `/api/v1/redoc`, specifica OpenAPI 3 su `/api/v1/openapi.json`.

## 3.1 Convenzioni

| Aspetto | Regola |
|---|---|
| Autenticazione | `Authorization: Bearer <access_token>` (JWT HS256, 30 min); rinnovo con `POST /auth/refresh` (refresh token 7 gg) |
| Autorizzazione | Ogni endpoint dichiara i permessi richiesti (`risorsa:azione`); 403 se mancanti |
| Paginazione | `?offset=0&limit=50` → `{items, total, offset, limit}` |
| Ricerca | `?q=` più parole: ognuna deve comparire, anche parzialmente, in uno dei campi ricercabili (anche di cliente e sede); in alternativa corrispondenza full-text |
| Filtro di colonna | `?filter_field=customer_name&filter_op=contains&filter_value=fonderia` — operatori `contains`, `doesNotContain`, `equals`, `doesNotEqual`, `startsWith`, `endsWith`, `isEmpty`, `isNotEmpty`, `isAnyOf`, `is`, `>`, `>=`, `<`, `<=`, `after`, `before`; date anche `gg/mm/aaaa`; campo non filtrabile → 422 `invalid_filter` |
| Filtri | parametri query per campo (es. `/instruments?customer_id=…&status=active`) |
| Ordinamento | `?order_by=campo` o `-campo` (anche campi collegati, es. `customer_name`, `site_code`) |
| Concorrenza | GET dettaglio restituisce `ETag: W/"<version>"`; PATCH/DELETE e azioni di workflow richiedono `version` → **409** `stale_version` se il record è cambiato |
| Cancellazione | Sempre logica (`deleted_at`) |
| Errori | `{"code": "...", "detail": "..."}`; 422 per regole di business, 409 conflitti, 404, 401, 403 |
| Tracciamento | Header `X-Request-ID` (in ingresso o generato) presente nei log e nell'audit |
| Numeri | Valori metrologici come stringhe decimali (`"0.001"`) per evitare perdite di precisione |

## 3.2 Esempio: flusso completo di taratura

```http
POST /api/v1/auth/login
{"username": "mrossi", "password": "••••"}
→ 200 {"access_token": "…", "refresh_token": "…", "token_type": "bearer"}

POST /api/v1/calibrations
{"instrument_id": "…", "technician_id": "…", "calibration_date": "2026-12-03",
 "temperature_start": "20.1", "temperature_end": "20.6", "humidity": "45"}
→ 201 {"id": "…", "number": "TAR-2026-000001", "status": "draft", "version": 1, …}

PUT /api/v1/calibrations/{id}/tests
{"version": 1,
 "repeatability": [{"mass_ids": ["<id M10>", "<id M5>"], "indications": ["15.000", "15.001", "15.000"]}],
 "eccentricity": {"mass_ids": ["<id M10>"], "positions": {"1": "10.001", "2": "10.000", "3": "9.999", "4": "10.001", "5": "10.000"}},
 "indication": [{"mass_ids": ["<F1-5kg>"], "indication": "5.000"},
                {"mass_ids": ["<F1-10kg-A>", "<F1-10kg-B>"], "indication": "20.001"}]}

POST /api/v1/calibrations/{id}/calculate   {"version": 2}   → status "calculated", results{…}
POST /api/v1/calibrations/{id}/review      {"version": 3}   (utente ≠ esecutore)
POST /api/v1/calibrations/{id}/approve     {"version": 4}   (utente ≠ riesaminatore)
POST /api/v1/calibrations/{id}/report      {"sign": true}
→ 201 {"number": "LAT-2026-000001", "revision": 0, "signed": true, "sha256": "…"}
GET  /api/v1/reports/{report_id}/pdf       → application/pdf (verifica SHA-256)
```

Revisione di un certificato emesso: `POST /calibrations/{id}/reopen {"version", "reason"}` → correzioni → nuovo ciclo calcolo/riesame/approvazione → `POST /calibrations/{id}/report {"revision_reason": "…"}` (stesso numero, `revision` +1, il precedente diventa `superseded`).

## 3.3 Endpoint

> Tabella generata dall'OpenAPI dell'applicazione (58 percorsi). I percorsi sono relativi a `/api/v1`.

### Autenticazione

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `POST` | `/auth/login` | Login LDAP/AD o locale; restituisce JWT | pubblico |
| `GET` | `/auth/me` | Me | autenticato |
| `POST` | `/auth/refresh` | Refresh | pubblico |

### Utenti, ruoli e permessi

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/ldap-mappings` | List Mappings | `users:manage` |
| `POST` | `/ldap-mappings` | Create Mapping | `users:manage` |
| `DELETE` | `/ldap-mappings/{mapping_id}` | Delete Mapping | `users:manage` |
| `GET` | `/permissions` | List Permissions | `users:manage` |
| `GET` | `/roles` | List Roles | `users:manage` |
| `POST` | `/roles` | Create Role | `users:manage` |
| `PUT` | `/roles/{role_id}` | Update Role | `users:manage` |
| `GET` | `/users` | List Users | `users:manage` |
| `POST` | `/users` | Create User | `users:manage` |
| `PATCH` | `/users/{user_id}` | Update User | `users:manage` |

### Clienti

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/customers` | Elenco Clienti | `customers:read` |
| `POST` | `/customers` | Create Item | `customers:write` |
| `POST` | `/customers/{customer_id}/contacts` | Add Contact | `customers:write` |
| `GET` | `/customers/{customer_id}/history` | Storico interventi e tarature del cliente | `customers:read` |
| `POST` | `/customers/{customer_id}/sites` | Add Site | `customers:write` |
| `DELETE` | `/customers/{item_id}` | Delete Item | `customers:write` |
| `GET` | `/customers/{item_id}` | Get Item | `customers:read` |
| `PATCH` | `/customers/{item_id}` | Update Item | `customers:write` |


### Sedi

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/customer-sites` | Elenco sedi (filtri `customer_id`, `site_type`; ricerca su codice, nome, località) | `customers:read` |
| `POST` | `/customer-sites` | Create Item | `customers:write` |
| `GET` | `/customer-sites/{item_id}` | Get Item | `customers:read` |
| `PATCH` | `/customer-sites/{item_id}` | Update Item | `customers:write` |
| `DELETE` | `/customer-sites/{item_id}` | Delete Item | `customers:write` |

### Strumenti

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/instruments` | Elenco Strumenti | `instruments:read` |
| `POST` | `/instruments` | Create Item | `instruments:write` |
| `GET` | `/instruments/{instrument_id}/calibrations` | Instrument Calibrations | `instruments:read` |
| `DELETE` | `/instruments/{item_id}` | Delete Item | `instruments:write` |
| `GET` | `/instruments/{item_id}` | Get Item | `instruments:read` |
| `PATCH` | `/instruments/{item_id}` | Update Item | `instruments:write` |

### Masse campione

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/reference-masses` | Elenco Masse campione | `masses:read` |
| `POST` | `/reference-masses` | Create Item | `masses:write` |
| `DELETE` | `/reference-masses/{item_id}` | Delete Item | `masses:write` |
| `GET` | `/reference-masses/{item_id}` | Get Item | `masses:read` |
| `PATCH` | `/reference-masses/{item_id}` | Update Item | `masses:write` |
| `POST` | `/reference-masses/{mass_id}/certificates` | Registra un nuovo certificato (il precedente resta nello storico) | `masses:write` |

### Tecnici

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/technicians` | Elenco Tecnici | `technicians:read` |
| `POST` | `/technicians` | Create Item | `technicians:write` |
| `DELETE` | `/technicians/{item_id}` | Delete Item | `technicians:write` |
| `GET` | `/technicians/{item_id}` | Get Item | `technicians:read` |
| `PATCH` | `/technicians/{item_id}` | Update Item | `technicians:write` |
| `GET` | `/technicians/{technician_id}/activity` | Storico attività del tecnico | `technicians:read` |
| `POST` | `/technicians/{technician_id}/authorizations` | Add Authorization | `technicians:write` |
| `POST` | `/technicians/{technician_id}/qualifications` | Add Qualification | `technicians:write` |

### Interventi

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/checklist-templates` | Elenco modelli checklist | `interventions:read` |
| `POST` | `/checklist-templates` | Create Item | `interventions:plan` |
| `DELETE` | `/checklist-templates/{item_id}` | Delete Item | `interventions:plan` |
| `GET` | `/checklist-templates/{item_id}` | Get Item | `interventions:read` |
| `PATCH` | `/checklist-templates/{item_id}` | Update Item | `interventions:plan` |
| `GET` | `/interventions` | Elenco Interventi | `interventions:read` |
| `POST` | `/interventions` | Create Item | `interventions:plan` |
| `PATCH` | `/interventions/{intervention_id}/checklist/{item_id}` | Check Item | `interventions:write` |
| `POST` | `/interventions/{intervention_id}/{action}` | Cambio stato: start | complete | cancel | `interventions:write` |
| `DELETE` | `/interventions/{item_id}` | Delete Item | `interventions:plan` |
| `GET` | `/interventions/{item_id}` | Get Item | `interventions:read` |
| `PATCH` | `/interventions/{item_id}` | Update Item | `interventions:plan` |

### Profili di calcolo

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/calculation-profiles` | Elenco Profili di calcolo | `calibrations:read` |
| `POST` | `/calculation-profiles` | Create Item | `profiles:manage` |
| `DELETE` | `/calculation-profiles/{item_id}` | Delete Item | `profiles:manage` |
| `GET` | `/calculation-profiles/{item_id}` | Get Item | `calibrations:read` |
| `PATCH` | `/calculation-profiles/{item_id}` | Update Item | `profiles:manage` |

### Tarature

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/calibrations` | Elenco Tarature | `calibrations:read` |
| `POST` | `/calibrations` | Create Item | `calibrations:write` |
| `POST` | `/calibrations/{cal_id}/approve` | Approve | `calibrations:approve` |
| `POST` | `/calibrations/{cal_id}/calculate` | Esegue il calcolo con il profilo associato | `calibrations:write` |
| `GET` | `/calibrations/{cal_id}/preview` | Preview | `calibrations:read` |
| `POST` | `/calibrations/{cal_id}/reopen` | Riapre una taratura (motivazione obbligatoria, tracciata nell'audit) | `calibrations:approve` |
| `POST` | `/calibrations/{cal_id}/report` | Emette (o revisiona) il certificato PDF | `reports:issue` |
| `POST` | `/calibrations/{cal_id}/review` | Review | `calibrations:review` |
| `PUT` | `/calibrations/{cal_id}/tests` | Inserisce/sostituisce i dati delle prove (ripetibilità, eccentricità, indicazione) | `calibrations:write` |
| `DELETE` | `/calibrations/{item_id}` | Delete Item | `calibrations:write` |
| `GET` | `/calibrations/{item_id}` | Get Item | `calibrations:read` |
| `PATCH` | `/calibrations/{item_id}` | Update Item | `calibrations:write` |

### Certificati

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/report-templates` | List Templates | `reports:read` |
| `POST` | `/report-templates` | Crea una nuova revisione del modello | `templates:manage` |
| `GET` | `/report-templates/default/source` | Default Source | `templates:manage` |
| `GET` | `/reports` | List Reports | `reports:read` |
| `GET` | `/reports/{report_id}` | Get Report | `reports:read` |
| `GET` | `/reports/{report_id}/pdf` | Scarica il PDF (verifica integrità SHA-256) | `reports:read` |
| `POST` | `/reports/{report_id}/revoke` | Revoke | `reports:revoke` |

### Allegati

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/attachments` | List Attachments | `interventions:read` |
| `POST` | `/attachments` | Upload | `interventions:write` |
| `GET` | `/attachments/{att_id}/content` | Download | `interventions:read` |

### Audit trail

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/audit` | Audit | `audit:read` |

### Dashboard

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/dashboard` | Dashboard | `calibrations:read` |

### Scadenzari

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/deadlines` | Deadlines | `instruments:read` |

### Import

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/imports` | List Imports | `import:run` |
| `POST` | `/imports` | Import Excel/CSV/SCALEMAN. dry_run=true valida senza scrivere | `import:run` |
| `GET` | `/imports/presets` | Import Presets | `import:run` |
| `POST` | `/imports/anagrafiche` | Import file anagrafiche (fogli Clienti, Sedi, Strumenti, Masse). dry_run=true valida senza scrivere | `import:run` |
| `GET` | `/imports/anagrafiche/template` | Modello Excel vuoto del file anagrafiche | `import:run` |

### Ricerca

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/search` | Search | `customers:read`, `instruments:read` |

### Sistema

| Metodo | Percorso | Descrizione | Permesso |
|---|---|---|---|
| `GET` | `/health` | Health | pubblico |

