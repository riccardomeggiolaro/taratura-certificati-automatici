# 7. Autenticazione, ruoli e permessi

## 7.1 Autenticazione

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant AD as Active Directory
  B->>A: POST /auth/login (utente, password)
  alt utente locale (auth_source=local)
    A->>A: verifica bcrypt
  else LDAP abilitato
    A->>AD: bind LDAPS come utente@dominio
    AD-->>A: ok + displayName, mail, memberOf
    A->>A: crea/aggiorna utente, ruoli = gruppi AD mappati
  end
  A-->>B: access token (30 min) + refresh token (7 gg)
  B->>A: richieste con Authorization: Bearer
  B->>A: POST /auth/refresh alla scadenza (automatico nel frontend)
```

- **LDAP/AD** (`app/infrastructure/auth/ldap.py`): bind diretto con le credenziali dell'utente (nessuna password memorizzata), LDAPS con verifica del certificato CA, filtro con escape anti-injection, password vuota rifiutata (evita bind anonimo).
- **Mappatura gruppi → ruoli** (`ldap_group_mappings`): sincronizzata a ogni login. Se non esistono mappature, i ruoli si assegnano manualmente.
- **Utenti locali**: per bootstrap/emergenza (`python -m app.cli create-admin`), disattivabili con `LOCAL_AUTH_ENABLED=false`.
- **JWT** HS256 con `JWT_SECRET` ≥ 32 caratteri: in produzione l'avvio è bloccato se il segreto non è configurato. Utente disattivato → token rifiutato alla richiesta successiva (l'utente viene riletto a ogni chiamata).

## 7.2 Modello RBAC

`users ⇄ roles ⇄ permissions`. I permessi sono stringhe `risorsa:azione` (catalogo in `app/core/permissions.py`); i ruoli sono dati, modificabili da `/roles` senza rilasci.

| Permesso | admin | quality_manager | technical_manager | planner | technician | viewer |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| `*:read` (anagrafiche, tarature, certificati) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| `customers:write` | ✔ | ✔ | | ✔ | | |
| `instruments:write` | ✔ | ✔ | ✔ | ✔ | ✔ | |
| `masses:write` | ✔ | ✔ | ✔ | | | |
| `technicians:write` | ✔ | ✔ | ✔ | | | |
| `interventions:plan` | ✔ | ✔ | ✔ | ✔ | | |
| `interventions:write` | ✔ | ✔ | ✔ | ✔ | ✔ | |
| `calibrations:write` | ✔ | ✔ | ✔ | | ✔ | |
| `calibrations:review` | ✔ | ✔ | ✔ | | | |
| `calibrations:approve` | ✔ | ✔ | ✔ | | | |
| `reports:issue` / `reports:sign` | ✔ | ✔ | ✔ | | | |
| `reports:revoke` | ✔ | ✔ | | | | |
| `templates:manage` | ✔ | ✔ | | | | |
| `profiles:manage` | ✔ | ✔ | ✔ | | | |
| `audit:read` | ✔ | ✔ | ✔ | | | |
| `import:run` | ✔ | ✔ | | ✔ | | |
| `users:manage`, `settings:manage` | ✔ | | | | | |

Applicazione nel codice:

```python
@calibrations.post("/{cal_id}/approve", dependencies=[Depends(require(P.CALIBRATIONS_APPROVE))])
def approve(cal_id: uuid.UUID, body: s.WorkflowAction, svc: CalSvc): ...
```

## 7.3 Regole oltre ai permessi (livello dominio)

Il permesso dice *chi può* compiere un'azione; il dominio verifica *se può farlo su quel record*:
- tecnico con **autorizzazione valida alla data** per classe/tipo/portata dello strumento;
- **riesame ≠ esecutore**, **approvazione ≠ riesame** (ISO 17025 §7.8.1 / §6.2.6);
- emissione solo da stato `approved`; modifica solo in `draft`/`calculated`; riapertura con motivazione;
- un amministratore non può disattivare sé stesso; il ruolo `admin` mantiene sempre `users:manage`.

## 7.4 Difesa in profondità

| Livello | Misura |
|---|---|
| Rete | Solo il container `web` espone porte; DB in rete interna |
| Database | L'app usa `metrocal_app` (solo DML, nessun DDL, audit in sola lettura); migrazioni con ruolo proprietario |
| Modelli PDF | Jinja2 `SandboxedEnvironment` + autoescape |
| Allegati | Whitelist MIME, limite dimensione, percorsi content-addressed (nessun path traversal), hash SHA-256 |
| HTTP | Header di sicurezza nginx, CORS ristretto, `X-Request-ID` |
| Container | Utente non root, immagini slim |
