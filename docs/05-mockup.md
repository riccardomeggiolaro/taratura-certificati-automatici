# 5. Mockup delle schermate

Le immagini sono **schermate reali** dell'MVP in esecuzione con i dati dimostrativi (`backend/scripts/demo_data.py`), utente con ruolo *Responsabile Qualità*.

## Accesso
![Login](mockups/01-login.png)
Login con credenziali Active Directory (o utente locale di emergenza).

## Dashboard
![Dashboard](mockups/02-dashboard.png)
KPI (tarature aperte, da riesaminare/approvare, strumenti scaduti, certificati emessi, tasso di non conformità), scadenze a 30 giorni, interventi pianificati, andamento mensile. Le schede in giallo segnalano lavoro in attesa.

## Anagrafiche
| Strumenti | Masse campione |
|---|---|
| ![Strumenti](mockups/03-strumenti.png) | ![Masse](mockups/04-masse-campione.png) |
| **Tecnici** | **Interventi** |
| ![Tecnici](mockups/05-tecnici.png) | ![Interventi](mockups/06-interventi.png) |

Elementi comuni: ricerca full-text, paginazione server-side, pulsante *Nuovo*, per ogni riga *Modifica* e *Storico modifiche* (audit del record). Azioni specifiche: nuovo certificato massa, nuova autorizzazione tecnico, avvio/chiusura intervento.

## Tarature
![Elenco tarature](mockups/07-tarature.png)

### Editor — inserimento prove
![Prove](mockups/08-taratura-prove.png)
Ripetibilità (n letture), eccentricità (centro + posizioni), punti di indicazione con selezione multipla delle masse campione (solo masse con certificato valido alla data). Barra di workflow: *Salva prove → Calcola → Riesamina → Approva → Emetti certificato*; i pulsanti si attivano secondo stato e permessi.

### Editor — risultati
![Risultati](mockups/09-taratura-risultati.png)
Errore, u(E), ν_eff, k, U(E), EMT ed esito per punto; ripetibilità, eccentricità, non linearità, funzione di incertezza U(W); catena di riferibilità con i certificati delle masse.

## Certificati, scadenzario, audit
| Certificati | Scadenzario |
|---|---|
| ![Certificati](mockups/10-certificati.png) | ![Scadenzario](mockups/11-scadenzario.png) |

![Audit trail](mockups/12-audit-trail.png)

## Import e amministrazione
| Import / SCALEMAN | Utenti e ruoli |
|---|---|
| ![Import](mockups/13-import.png) | ![Utenti](mockups/14-utenti-ruoli.png) |

## Certificato PDF
Esempio di prima pagina del certificato generato (modello `DEFAULT`): intestazione laboratorio, cliente e strumento, condizioni di esecuzione e metodo, riferibilità masse, ripetibilità, eccentricità, errori e incertezze con esito, dichiarazione di conformità con regola decisionale, riesame/approvazione, paginazione "Pagina x di y".

![Certificato](mockups/15-certificato-pdf.png)
