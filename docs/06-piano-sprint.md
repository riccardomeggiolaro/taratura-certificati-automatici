# 6. Piano di sviluppo in sprint

Sprint di **2 settimane**; team indicativo: 2 sviluppatori backend, 1 frontend, 0,5 QA, referente metrologico del laboratorio (Product Owner) disponibile per validazioni. Stato al rilascio di questo repository: ✅ fatto nell'MVP · 🟡 parziale · ⬜ da fare.

| Sprint | Obiettivo | Contenuti | Stato |
|---|---|---|---|
| **0** | Fondamenta | Repo, Docker Compose, CI (lint+test), Clean Architecture, Alembic, log JSON, healthcheck | ✅ (CI da configurare ⬜) |
| **1** | Identità e audit | Login LDAP/AD + JWT + refresh, utenti/ruoli/permessi, mappatura gruppi AD, audit trail con trigger, ruolo DB a privilegi minimi | ✅ (test con AD reale ⬜) |
| **2** | Anagrafiche | Clienti/sedi/contatti, strumenti, ricerca full-text, lock ottimistico, campi personalizzati (API) | ✅ (UI gestione sedi/contatti e campi personalizzati 🟡) |
| **3** | Masse e tecnici | Masse campione, storico certificati, competenze/qualifiche, autorizzazioni con validità | ✅ (upload PDF certificato da UI 🟡) |
| **4** | Motore di calcolo | cg-18: ripetibilità, eccentricità, errori, incertezza, W-S, EMT R76, regole decisionali, profili configurabili, test numerici | ✅ (validazione su casi reali SCALEMAN ⬜, strumenti multi-campo ⬜) |
| **5** | Tarature e workflow | Inserimento prove, calcolo, riesame/approvazione con segregazione, riapertura motivata, tracciabilità certificati masse | ✅ |
| **6** | Certificati | Modelli HTML versionati, PDF/A, numerazione, PAdES, revisioni e revoca, verifica SHA-256 | ✅ (editor modelli in UI ⬜, marca temporale TSA ⬜, firma remota qualificata ⬜) |
| **7** | Interventi e scadenzari | Pianificazione, checklist, allegati foto, scadenze, notifiche email, dashboard KPI | ✅ (calendario/Gantt tecnici ⬜, upload foto da tablet 🟡) |
| **8** | Migrazione SCALEMAN | Import Excel/CSV con mapping, dry run; analisi export reale SCALEMAN, import storico tarature e certificati PDF | 🟡 (adattatore generico pronto; mapping da validare su export reale) |
| **9** | Collaudo | Validazione del software secondo ISO 17025 §7.11 (confronto calcoli vs SCALEMAN e fogli di riferimento), test di carico, penetration test, UAT | ⬜ |
| **10** | Avvio | Formazione, migrazione definitiva, esercizio in parallelo con SCALEMAN, go-live, procedure di backup/restore provate | ⬜ |

## Definition of Done
- Test automatici verdi (unit + integrazione su PostgreSQL), lint pulito.
- Migrazione Alembic con `upgrade` e `downgrade` provati.
- Endpoint documentati in OpenAPI con permessi dichiarati.
- Ogni nuova tabella di business ha trigger di audit (`AUDITED_TABLES`).
- Per modifiche al motore di calcolo: caso numerico di riferimento validato dal referente metrologico e incremento di `ENGINE_VERSION`.

## Rischi principali

| Rischio | Mitigazione |
|---|---|
| Formato export SCALEMAN non noto | Importer generico con mapping; sprint dedicato con export reale; dry run |
| Differenze di calcolo vs procedure del laboratorio | Profili configurabili; validazione documentata prima del go-live |
| Firma digitale qualificata | Interfaccia `PdfSigner` sostituibile (PKCS#12, HSM, firma remota) |
| Accettazione utenti | Esercizio in parallelo, UI con flusso guidato |
