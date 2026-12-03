# 8. Generazione PDF dei certificati e firma digitale

## 8.1 Pipeline

```mermaid
flowchart LR
  C[Taratura approvata] --> N[Numero LAT-AAAA-NNNNNN<br/>SELECT … FOR UPDATE]
  N --> T[Modello attivo<br/>report_templates rev. N]
  T --> J[Jinja2 sandbox<br/>contesto da snapshot]
  J --> W[WeasyPrint<br/>PDF/A-3b]
  W --> S[pyHanko PAdES<br/>certificato .p12]
  S --> H[SHA-256 + storage]
  H --> R[calibration_reports<br/>status issued]
  R --> I[Aggiorna ultima/prossima<br/>taratura strumento]
```

Codice: `app/application/services/reports.py`, `app/infrastructure/pdf/renderer.py`, `app/infrastructure/pdf/signer.py`, modello `app/infrastructure/pdf/templates/default_report.html`.

## 8.2 Contenuti del certificato (ISO/IEC 17025 §7.8.2 e §7.8.4)

Titolo e numero univoco con revisione · nome e indirizzo del laboratorio, accreditamento · cliente e sede · identificazione univoca dello strumento · data e luogo della taratura, condizioni ambientali · metodo (profilo e versione del motore) · riferibilità (masse, certificati, centro emittente, scadenze) · risultati con unità di misura e incertezza estesa con k · dichiarazione di conformità con regola decisionale · riesame e approvazione · paginazione "Pagina x di y" e numero su ogni pagina · divieto di riproduzione parziale · eventuale sostituzione di una revisione precedente e motivo.

## 8.3 Modelli personalizzabili

- HTML + CSS (paged media: `@page`, intestazioni/piè di pagina, contatori pagine), facilmente modificabili.
- `POST /report-templates {code, name, content_html}` crea **una nuova revisione**; i certificati emessi restano legati alla revisione usata (`template_id`).
- La sintassi è validata prima del salvataggio; l'esecuzione avviene in **sandbox**.
- Variabili disponibili: `lab`, `report`, `cal`, `customer`, `site`, `inst` (snapshot strumento), `technician`, `results` (`points`, `repeatability`, `eccentricity`, `masses_used`, `uncertainty_function`, …), `profile`, `decision_rule_text`, `dec`.
- Filtri: `num(decimali)` (formato italiano), `sci`, `date`, `verdict`.
- Anteprima HTML senza emissione: `GET /calibrations/{id}/preview?template_code=…`.

## 8.4 Firma digitale PAdES

- `Pkcs12PadesSigner`: firma PAdES-B-B (SHA-256, subfilter `ETSI.CAdES.detached`) con il certificato del laboratorio o del firmatario in formato `.p12`.
- Configurazione: `SIGNING_ENABLED=true`, file in `./secrets/firma.p12` (montato in sola lettura su `/run/secrets`), `SIGNING_P12_PASSWORD`.
- **Marca temporale (PAdES-B-T)**: il costruttore accetta `timestamp_url` di una TSA (RFC 3161).
- **Firma qualificata remota/HSM**: implementare il protocollo `PdfSigner` (`sign(pdf, reason, location, signer_name) -> bytes`) e iniettarlo in `deps.report_service`; il resto non cambia.
- Il permesso `reports:sign` è verificato: chi ha solo `reports:issue` non può firmare.

## 8.5 Integrità, revisioni, revoca

- L'hash SHA-256 è salvato in `calibration_reports.sha256` e verificato **a ogni download**; il file non viene mai sovrascritto.
- Revisione: stesso numero, `revision + 1`, `supersedes_id`, motivo obbligatorio; la precedente diventa `superseded`. Un indice univoco parziale garantisce un solo certificato in vigore per taratura.
- Revoca: `POST /reports/{id}/revoke` con motivazione (`reports:revoke`).
