# 9. Audit trail

## 9.1 Requisiti coperti

| Richiesto | Dove |
|---|---|
| Utente | `username`, `user_id` (da `set_config('app.*')` impostato dall'applicazione; altrimenti l'utente DB) |
| Data e ora | `occurred_at` (`clock_timestamp()`, con fuso) |
| Campo modificato | `field_name` (una riga per ogni campo cambiato) |
| Valore precedente / nuovo | `old_value` / `new_value` |
| Nessuna modifica persa | Trigger su **tutte** le tabelle di business; scrittura nella stessa transazione della modifica; registro append-only |
| In più | `client_ip`, `request_id` (correlazione con i log), `txid` (raggruppa un'operazione), INSERT/DELETE con riga completa in JSON |

## 9.2 Funzionamento

```mermaid
sequenceDiagram
  participant API as API (richiesta di mario)
  participant S as Sessione SQLAlchemy
  participant PG as PostgreSQL
  API->>S: inizio transazione
  S->>PG: set_config('app.username','mario', true) …
  API->>S: UPDATE instruments SET location='Magazzino'
  S->>PG: UPDATE …
  PG->>PG: trigger trg_audit → audit.log_change()
  PG->>PG: INSERT audit.audit_log (mario, instruments, id, location, old, new)
  API->>S: commit (modifica + audit insieme, oppure nessuno dei due)
```

- DDL in `app/infrastructure/db/audit_sql.py`, applicato dalla migrazione `0001`; l'elenco delle tabelle tracciate è `AUDITED_TABLES`.
- La funzione è `SECURITY DEFINER`: il ruolo applicativo **non** ha privilegi di scrittura su `audit.audit_log` (migrazione `0002`), né può disattivare i trigger (non è proprietario delle tabelle).
- `UPDATE`/`DELETE`/`TRUNCATE` sul registro sono bloccati da un trigger anche per il proprietario: per alterarlo servirebbe un superuser che rimuova esplicitamente il trigger (azione visibile nei log PostgreSQL).
- Colonne escluse dal dettaglio campo per campo perché derivate: `updated_at`, `updated_by`, `version`, `search_vector`.

## 9.3 Consultazione

- `GET /audit?table_name=&record_id=&username=&date_from=&date_to=` (permesso `audit:read`).
- UI: pagina *Audit trail* e pulsante *Storico modifiche* su ogni riga delle anagrafiche e tarature.

## 9.4 Conservazione

Il registro è incluso nei backup giornalieri. Per volumi elevati si può partizionare `audit.audit_log` per anno (`PARTITION BY RANGE (occurred_at)`) senza modifiche applicative, ed esportare le partizioni chiuse su supporto WORM.

## 9.5 Storicizzazione complementare

- Soft delete (`deleted_at`) per tutte le entità di business.
- `version` per ogni riga.
- Storico certificati masse (`is_current`), revisioni dei modelli di certificato e dei certificati emessi.
- Snapshot nel record di taratura di profilo, dati strumento, masse e certificati usati, versione del motore.
