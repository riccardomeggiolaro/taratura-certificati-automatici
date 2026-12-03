# 4. Architettura software

## 4.1 Vista d'insieme

```mermaid
flowchart LR
  B[Browser<br/>React + MUI] -->|HTTPS| N[web: nginx<br/>SPA + reverse proxy]
  N -->|/api| A[api: FastAPI<br/>gunicorn + uvicorn]
  A --> P[(db: PostgreSQL 16<br/>schema public + audit)]
  A --> F[(volume storage<br/>allegati e PDF)]
  A -->|LDAPS| AD[Active Directory]
  S[scheduler<br/>APScheduler] --> P
  S -->|SMTP| M[Server email]
  K[backup<br/>pg_dump + tar] --> P
  K --> F
```

| Container | Ruolo |
|---|---|
| `web` | nginx: serve la SPA compilata, proxy `/api`, header di sicurezza |
| `api` | FastAPI; all'avvio applica le migrazioni Alembic e il seed idempotente |
| `scheduler` | job giornaliero notifiche scadenze (separato per non duplicarlo sui worker API) |
| `db` | PostgreSQL 16; ruolo proprietario per le migrazioni, ruolo applicativo a privilegi minimi |
| `backup` | dump giornaliero + archivio allegati, checksum, retention |

## 4.2 Backend — Clean Architecture + DDD

Le dipendenze puntano verso l'interno: il **dominio** non conosce FastAPI né SQLAlchemy.

```
backend/
├── app/
│   ├── domain/                      # Regole di business pure (nessun I/O)
│   │   ├── calibration/
│   │   │   ├── engine.py            # motore cg-18 (ripetibilità, eccentricità, errori, incertezza, linearità)
│   │   │   ├── profile.py           # CalculationProfile: parametri configurabili (Pydantic)
│   │   │   ├── model.py             # value object input/output
│   │   │   ├── mpe.py               # EMT OIML R76
│   │   │   └── coverage.py          # k da Welch-Satterthwaite / GUM G.2
│   │   └── common/errors.py         # eccezioni di dominio → codici HTTP
│   ├── application/                 # Casi d'uso
│   │   ├── schemas/                 # DTO Pydantic (contratto API)
│   │   └── services/                # CustomerService, CalibrationService, ReportService, ImportService…
│   ├── infrastructure/              # Adattatori
│   │   ├── db/                      # base ORM, sessione (contesto audit), modelli, DDL audit
│   │   ├── repositories/            # Repository Pattern (SqlRepository generico, sequenze)
│   │   ├── auth/ldap.py             # Active Directory (ldap3)
│   │   ├── pdf/                     # renderer Jinja sandbox + WeasyPrint, firma PAdES (pyHanko)
│   │   ├── storage/files.py         # archivio file content-addressed
│   │   ├── email/mailer.py          # SMTP
│   │   └── importers/readers.py     # Excel/CSV
│   ├── api/                         # Presentazione (REST)
│   │   ├── deps.py                  # Dependency Injection: sessione, utente, permessi, servizi
│   │   ├── crud_router.py           # factory router CRUD (paginazione, ricerca, ETag, 409)
│   │   └── v1/routers/              # auth, users, registry, calibrations, reports, misc
│   ├── core/                        # config, sicurezza JWT, catalogo permessi, contesto richiesta, log JSON
│   ├── worker/scheduler.py          # job notifiche
│   ├── cli.py                       # seed, create-admin, notify
│   └── main.py                      # composition root FastAPI
├── alembic/versions/                # 0001 schema + audit, 0002 privilegi ruolo applicativo
├── scripts/demo_data.py             # dati dimostrativi via API
└── tests/                           # unit (motore) + integrazione E2E su PostgreSQL reale
```

**Dependency Injection.** `app/api/deps.py` è la composition root per richiesta: `get_session` → repository → servizio. I servizi ricevono le dipendenze dal costruttore (es. `ReportService(session, settings, storage, renderer, signer)`), quindi nei test si sostituiscono con implementazioni fittizie (`Protocol` per `FileStorage`, `PdfSigner`, `Mailer`, `Repository`).

**Transazioni.** Una transazione per richiesta (`get_session`: commit a fine richiesta, rollback su eccezione). I servizi fanno `flush` per far emergere subito vincoli e conflitti di versione.

**Contesto per l'audit.** Un middleware crea il `RequestContext` (IP, request id); la dipendenza `token_claims` (async) aggiunge l'utente; all'inizio di ogni transazione l'evento `after_begin` esegue `set_config('app.username', …, true)` così i trigger PostgreSQL sanno chi sta modificando.

**Configurabilità dei calcoli.** `CalibrationEngine(profile)` riceve un `CalculationProfile` letto dalla tabella `calculation_profiles` (JSONB validato). Per un metodo diverso si crea un nuovo profilo via API; per una formula nuova si aggiunge un'opzione al profilo con relativo test, senza toccare lo schema DB.

## 4.3 Frontend — React + TypeScript + Material UI

```
frontend/src/
├── main.tsx                 # tema MUI (locale it-IT), React Query, Router, AuthProvider
├── App.tsx                  # routing (pubblico: /login; protetto: layout applicativo)
├── api/
│   ├── client.ts            # axios: Bearer token, refresh automatico su 401, messaggi d'errore
│   ├── hooks.ts             # useList / useEntity / useApiMutation (TanStack Query, cache invalidata)
│   └── types.ts             # tipi TypeScript dei DTO
├── auth/AuthContext.tsx     # sessione utente, can(...permessi), componente <Can>
├── layout/AppLayout.tsx     # AppBar con ricerca globale, menu filtrato per permessi
├── components/
│   ├── ResourcePage.tsx     # pagina anagrafica generica: DataGrid server-side, ricerca, form, storico
│   ├── FormDialog.tsx       # form guidato da metadati (testo, numeri, date, select, riferimenti)
│   ├── AuditHistoryDialog.tsx  # storico modifiche campo per campo di un record
│   └── StatusChip.tsx
└── pages/
    ├── registryPages.tsx    # Clienti, Strumenti, Masse (+certificati), Tecnici (+autorizzazioni), Interventi
    ├── CalibrationsPage.tsx / CalibrationEditorPage.tsx  # prove, calcolo, workflow, certificati
    ├── DashboardPage, DeadlinesPage, ReportsPage, AuditPage, ImportPage, UsersPage, LoginPage
```

Principi:
- **Stato server** in TanStack Query (cache, invalidazione dopo mutazioni); nessuno store globale.
- **Configurazione al posto del codice** per le anagrafiche (`ResourcePage` + `FieldDef[]`): aggiungere un campo significa aggiungere una riga di metadati.
- **Permessi** controllati sia nel menu sia sui pulsanti (`<Can perm="…">`); il backend resta l'unica autorità.
- **Concorrenza**: ogni modifica invia `version`; su 409 l'utente vede un messaggio e ricarica.
- Token in `sessionStorage` (chiusura browser = logout); refresh trasparente.

## 4.4 Decisioni architetturali

| Decisione | Motivazione | Alternative scartate |
|---|---|---|
| Audit con trigger DB | Nessuna modifica sfugge (anche psql/script); atomico con la transazione | Event listener ORM (non copre SQL diretto) |
| Lock ottimistico | Più utenti sulla stessa scheda senza blocchi lunghi | Lock pessimistici (bloccano utenti sul campo) |
| Snapshot JSON nel calcolo | Riproducibilità anche se profilo/strumento cambiano | Ricalcolo on-demand |
| HTML+WeasyPrint per i PDF | Modelli modificabili con competenze web; PDF/A | ReportLab (layout in codice) |
| Stati come VARCHAR+CHECK | Evoluzione senza `ALTER TYPE` | ENUM PostgreSQL |
| UUID | Merge/import da sistemi esterni senza collisioni | Sequenze intere |
| Scheduler separato | Nessuna duplicazione dei job con più worker | Job nel processo API |
