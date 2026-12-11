"""Flusso completo: anagrafiche → taratura → calcolo → riesame → approvazione → certificato firmato → audit."""
from datetime import date, timedelta

import pytest


def login(client, username, password):
    r = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_full_calibration_workflow(client):
    admin = login(client, "admin", "AdminPassword1!")
    assert client.get("/api/v1/customers").status_code == 401

    # utenti con ruoli diversi (segregazione dei compiti)
    for u, role in (("revisore", "technical_manager"), ("rq", "quality_manager"), ("lettore", "viewer")):
        r = client.post("/api/v1/users", headers=admin, json={
            "username": u, "display_name": u.title(), "auth_source": "local",
            "password": "Password-12345", "roles": [role]})
        assert r.status_code == 201, r.text
    reviewer = login(client, "revisore", "Password-12345")
    qm = login(client, "rq", "Password-12345")
    viewer = login(client, "lettore", "Password-12345")

    # cliente con sede e contatto
    r = client.post("/api/v1/customers", headers=admin, json={
        "code": "C0001", "business_name": "Molino Rossi S.p.A.", "vat_number": "01234567890",
        "sites": [{"name": "Stabilimento Nord", "city": "Verona", "is_main": True}],
        "contacts": [{"full_name": "Mario Rossi", "email": "qualita@molinorossi.example"}]})
    assert r.status_code == 201, r.text
    customer = r.json()
    assert client.post("/api/v1/customers", headers=viewer, json={"code": "X", "business_name": "X"}).status_code == 403

    # ricerca full-text
    r = client.get("/api/v1/customers", headers=viewer, params={"q": "molino"})
    assert r.json()["total"] == 1

    # strumento
    r = client.post("/api/v1/instruments", headers=admin, json={
        "customer_id": customer["id"], "site_id": customer["sites"][0]["id"], "serial_number": "SN-998877",
        "manufacturer": "Mettler", "model": "ICS689", "max_capacity": "30", "division_d": "0.001",
        "verification_e": "0.001", "accuracy_class": "III", "unit": "kg", "location": "Reparto confezionamento"})
    assert r.status_code == 201, r.text
    instrument = r.json()

    # concorrenza: update con versione obsoleta → 409
    ok = client.patch(f"/api/v1/instruments/{instrument['id']}", headers=admin,
                      json={"version": instrument["version"], "location": "Magazzino"})
    assert ok.status_code == 200 and ok.json()["version"] == instrument["version"] + 1
    stale = client.patch(f"/api/v1/instruments/{instrument['id']}", headers=admin,
                         json={"version": instrument["version"], "location": "Altro"})
    assert stale.status_code == 409 and stale.json()["code"] == "stale_version"

    # masse campione con certificato (riferibilità)
    today = date.today()
    masses = {}
    for code, nominal, corr, U in (("M5", "5", "0.00001", "0.00008"), ("M10A", "10", "-0.00002", "0.00016"),
                                   ("M10B", "10", "0.00001", "0.00016")):
        r = client.post("/api/v1/reference-masses", headers=admin, json={
            "code": code, "nominal_value": nominal, "unit": "kg", "accuracy_class": "F1",
            "certificate": {"certificate_number": f"LAT-{code}", "issuer": "Centro LAT 999",
                            "issue_date": str(today - timedelta(days=100)), "expiry_date": str(today + timedelta(days=265)),
                            "conventional_mass_correction": corr, "expanded_uncertainty": U}})
        assert r.status_code == 201, r.text
        masses[code] = r.json()["id"]

    # tecnico senza autorizzazione → taratura rifiutata
    r = client.post("/api/v1/technicians", headers=admin, json={"first_name": "Luca", "last_name": "Bianchi"})
    tech = r.json()
    cal_body = {"instrument_id": instrument["id"], "technician_id": tech["id"], "calibration_date": str(today),
                "temperature_start": "20.1", "temperature_end": "20.6", "humidity": "45"}
    r = client.post("/api/v1/calibrations", headers=admin, json=cal_body)
    assert r.status_code == 422 and r.json()["code"] == "technician_not_authorized"
    # autorizzazione con portata massima (sempre in kg) inferiore alla portata dello strumento → ancora rifiutata
    r = client.post(f"/api/v1/technicians/{tech['id']}/authorizations", headers=admin, json={
        "activity": "calibrate", "accuracy_classes": "II,III", "max_capacity_limit": "20", "unit": "g",
        "authorized_by": "Resp. Tecnico", "valid_from": str(today - timedelta(days=30))})
    assert r.status_code == 201 and r.json()["unit"] == "kg"
    assert client.post("/api/v1/calibrations", headers=admin, json=cal_body).status_code == 422
    client.post(f"/api/v1/technicians/{tech['id']}/authorizations", headers=admin, json={
        "activity": "calibrate", "accuracy_classes": "II,III", "authorized_by": "Resp. Tecnico",
        "valid_from": str(today - timedelta(days=30))})

    r = client.post("/api/v1/calibrations", headers=admin, json=cal_body)
    assert r.status_code == 201, r.text
    cal = r.json()
    assert cal["number"].startswith(f"TAR-{today.year}-")

    r = client.put(f"/api/v1/calibrations/{cal['id']}/tests", headers=admin, json={
        "version": cal["version"],
        # carichi di ripetibilità ed eccentricità dati dalle masse selezionate
        "repeatability": [{"mass_ids": [masses["M10A"], masses["M5"]], "indications": ["15.000", "15.001", "15.000", "15.001", "15.000"]}],
        "eccentricity": {"mass_ids": [masses["M10A"]], "positions": {"1": "10.001", "2": "10.000", "3": "9.999", "4": "10.001", "5": "10.000"}},
        "indication": [
            {"mass_ids": [masses["M5"]], "indication": "5.000"},
            {"mass_ids": [masses["M10A"]], "indication": "10.000"},
            {"mass_ids": [masses["M10A"], masses["M10B"]], "indication": "20.001"},
        ]})
    assert r.status_code == 200, r.text
    cal = r.json()
    rep_t = next(t for t in cal["tests"] if t["test_type"] == "repeatability")
    ecc_t = next(t for t in cal["tests"] if t["test_type"] == "eccentricity")
    assert float(rep_t["load"]) == 15 and len(rep_t["readings"][0]["mass_ids"]) == 2
    assert float(ecc_t["load"]) == 10 and len(ecc_t["readings"]) == 5
    assert all(rd["position"] != "C" for rd in ecc_t["readings"])

    r = client.post(f"/api/v1/calibrations/{cal['id']}/calculate", headers=admin, json={"version": cal["version"]})
    assert r.status_code == 200, r.text
    cal = r.json()
    assert cal["status"] == "calculated"
    assert len(cal["results"]["points"]) == 3
    # eccentricità senza centro: scostamenti rispetto al nominale (10 kg)
    assert cal["results"]["eccentricity"]["max_abs_deviation"] == pytest.approx(0.001)
    assert cal["results"]["repeatability"][0]["load"] == pytest.approx(15)
    assert cal["results"]["masses_used"][0]["certificate"].startswith("LAT-")
    assert cal["profile_snapshot"]["method"].startswith("EURAMET")

    # emissione prima dell'approvazione → vietata
    assert client.post(f"/api/v1/calibrations/{cal['id']}/report", headers=admin, json={}).status_code == 422

    cal = client.post(f"/api/v1/calibrations/{cal['id']}/review", headers=reviewer, json={"version": cal["version"]}).json()
    assert cal["status"] == "reviewed"
    # chi ha riesaminato non può approvare
    r = client.post(f"/api/v1/calibrations/{cal['id']}/approve", headers=reviewer, json={"version": cal["version"]})
    assert r.status_code == 403
    cal = client.post(f"/api/v1/calibrations/{cal['id']}/approve", headers=qm, json={"version": cal["version"]}).json()
    assert cal["status"] == "approved"

    # emissione certificato firmato PAdES
    r = client.post(f"/api/v1/calibrations/{cal['id']}/report", headers=qm, json={"sign": True})
    assert r.status_code == 201, r.text
    report = r.json()
    assert report["signed"] and report["revision"] == 0 and report["number"].startswith("LAT-")
    pdf = client.get(f"/api/v1/reports/{report['id']}/pdf", headers=viewer)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and b"/ByteRange" in pdf.content

    inst = client.get(f"/api/v1/instruments/{instrument['id']}", headers=viewer).json()
    assert inst["last_calibration_date"] == str(today)
    assert inst["next_calibration_date"] is not None

    # revisione: riapertura motivata → ricalcolo → nuovo iter → rev. 1 sostituisce rev. 0
    cal = client.post(f"/api/v1/calibrations/{cal['id']}/reopen", headers=qm,
                      json={"version": cal["version"], "reason": "Correzione refuso temperatura"}).json()
    cal = client.patch(f"/api/v1/calibrations/{cal['id']}", headers=admin,
                       json={"version": cal["version"], "temperature_end": "20.4"}).json()
    cal = client.post(f"/api/v1/calibrations/{cal['id']}/calculate", headers=admin, json={"version": cal["version"]}).json()
    cal = client.post(f"/api/v1/calibrations/{cal['id']}/review", headers=reviewer, json={"version": cal["version"]}).json()
    cal = client.post(f"/api/v1/calibrations/{cal['id']}/approve", headers=qm, json={"version": cal["version"]}).json()
    assert client.post(f"/api/v1/calibrations/{cal['id']}/report", headers=qm, json={}).json()["code"] == "revision_reason_required"
    r = client.post(f"/api/v1/calibrations/{cal['id']}/report", headers=qm,
                    json={"revision_reason": "Correzione temperatura finale"})
    rev1 = r.json()
    assert rev1["revision"] == 1 and rev1["number"] == report["number"] and rev1["supersedes_id"] == report["id"]
    assert client.get(f"/api/v1/reports/{report['id']}", headers=viewer).json()["status"] == "superseded"

    # audit trail: valore precedente/nuovo per campo, con utente
    r = client.get("/api/v1/audit", headers=qm, params={"table_name": "instruments", "record_id": instrument["id"]})
    entries = r.json()["items"]
    loc = [e for e in entries if e["field_name"] == "location"]
    assert loc and loc[-1]["old_value"] == "Reparto confezionamento" and loc[-1]["new_value"] == "Magazzino"
    assert loc[-1]["username"] == "admin"
    assert client.get("/api/v1/audit", headers=viewer).status_code == 403

    # dashboard e scadenzario
    d = client.get("/api/v1/dashboard", headers=viewer).json()
    assert d["kpi"]["certificates_issued_ytd"] == 1
    assert client.get("/api/v1/deadlines", headers=viewer, params={"days": 400}).status_code == 200


def test_audit_log_is_append_only(client, db_url):
    import pytest
    import sqlalchemy as sa

    eng = sa.create_engine(db_url)
    with eng.connect() as c, pytest.raises(sa.exc.DBAPIError, match="append-only|permission denied"):
        c.execute(sa.text("DELETE FROM audit.audit_log"))
    eng.dispose()


def test_import_csv_dry_run(client):
    admin = login(client, "admin", "AdminPassword1!")
    csv_data = b"codice;ragione sociale;piva\n000123;Pastificio Verdi;0987\n;Senza codice;\n"
    r = client.post("/api/v1/imports", headers=admin, files={"file": ("clienti.csv", csv_data, "text/csv")},
                    data={"target": "customers", "source": "csv", "dry_run": "true",
                          "mapping": '{"code": "codice", "business_name": "ragione sociale", "vat_number": "piva"}'})
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["rows_total"] == 2 and job["rows_ok"] == 1 and job["rows_error"] == 1
    assert client.get("/api/v1/customers", headers=admin, params={"q": "Pastificio"}).json()["total"] == 0


def _registry_workbook() -> bytes:
    import io

    from openpyxl import Workbook

    wb = Workbook()
    wb.remove(wb.active)
    sheets = {
        "Clienti": [("Codice Cliente", "Ragione Sociale Principale", "Partita IVA", "Web"),
                    ("CLI-T1", "Fonderia Test S.p.A.", "1606370169", "www.test.example"),
                    ("TOTALE", None, None, None)],
        "Sedi": [("Codice Sede", "Codice Cliente", "Tipo Sede", "Nome Registrato", "Indirizzo", "CAP", "Località",
                  "Provincia", "Partita IVA", "Telefono", "FAX", "E-Mail", "Responsabile", "Note cliente"),
                 ("SED-T1", "CLI-T1", "L", "Fonderia Test", "Via Roma 1", "25030", "Brescia", "BS", None,
                  "030/123", None, "a@test.example", "Sig. Rossi", None),
                 ("SED-T2", "CLI-XX", "S", "Orfana", None, None, None, None, None, None, None, None, None, None)],
        "Strumenti": [("Codice Sede", "Classe", "Modello", "Serial Number", "Portate", "Divisioni", "Tipo",
                       "Matricola Utilizzatore", "Costruttore", "Ubicazione", "Note strumento"),
                      ("SED-T1", "III", "KD3590", "4596/A", "1500 kg\\3000 kg\\6000 kg", "0,5 kg\\1 kg\\2 kg",
                       "Pesetta elettronica", 438, "Baron", "Collaudo", None),
                      ("SED-T1", "III", "KD3590", "4596/A", "1500 kg\\3000 kg\\6000 kg", "0,5 kg\\1 kg\\2 kg",
                       "Pesetta elettronica", 438, "Baron", "Collaudo", "duplicato nel parco reale"),
                      ("SED-T1", "II", None, None, "220 g", "1E-05 g", "Bilancia analitica", None, None, None, None),
                      ("SED-T1", "III", "X", "1", "abc", "1 kg", None, None, None, None, None)],
        "Masse": [("Codice Massa", "Pesiera", "Matricola", "Peso nominale", "Peso effettivo (g)",
                   "Certificato/rapporto", "Data taratura", "Classe OIML", "Tipo", "Emittente", "Incertezza",
                   "Note / dati mancanti"),
                  ("MAS-T1", "D1", "1", "1 mg", "0,0009972", "LAT 1/2026", "01/04/2026", "M1", "Certificato LAT",
                   "Centro LAT", "0,050 mg", None),
                  ("MAS-T2", "Cesta", "C1", "30 kg", "29997,06", "05-26", "07/04/2026", "ND", "Rapporto interno",
                   "Laboratorio", "0,64 g", None),
                  ("MAS-T3", None, None, "2 kg", None, None, None, "M1-2", None, None, None, None)],
    }
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_registry_workbook_import(client):
    admin = login(client, "admin", "AdminPassword1!")
    data = _registry_workbook()
    send = lambda dry: client.post("/api/v1/imports/anagrafiche", headers=admin,  # noqa: E731
                                   files={"file": ("anagrafiche.xlsx", data)}, data={"dry_run": dry})

    r = send("true")
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["sheets"]["Clienti"] == {"total": 1, "created": 1, "updated": 0, "errors": 0}
    assert job["sheets"]["Sedi"]["errors"] == 1 and job["sheets"]["Strumenti"]["errors"] == 1
    assert client.get("/api/v1/customers", headers=admin, params={"q": "CLI-T1"}).json()["total"] == 0

    job = send("false").json()
    assert job["sheets"]["Strumenti"] == {"total": 4, "created": 3, "updated": 0, "errors": 1}
    assert job["sheets"]["Masse"] == {"total": 3, "created": 3, "updated": 0, "errors": 0}
    customer = client.get("/api/v1/customers", headers=admin, params={"q": "CLI-T1"}).json()["items"][0]
    assert customer["vat_number"] == "01606370169" and customer["website"] == "www.test.example"
    site = client.get("/api/v1/customer-sites", headers=admin, params={"q": "SED-T1"}).json()["items"][0]
    assert site["site_type"] == "L" and site["is_main"] and site["manager"] == "Sig. Rossi"
    insts = client.get("/api/v1/instruments", headers=admin, params={"site_id": site["id"]}).json()["items"]
    assert len(insts) == 3
    multi = next(i for i in insts if i["description"] == "Pesetta elettronica")
    assert multi["customer_id"] == customer["id"] and multi["internal_code"] == "438"
    assert float(multi["max_capacity"]) == 6000 and float(multi["division_d"]) == 2 and len(multi["ranges"]) == 3
    analytic = next(i for i in insts if i["serial_number"] is None)
    assert analytic["unit"] == "g" and float(analytic["division_d"]) == 0.00001

    masses = {m["code"]: m for m in client.get("/api/v1/reference-masses", headers=admin,
                                                params={"q": "MAS-T"}).json()["items"]}
    lat = masses["MAS-T1"]["certificates"][0]
    assert lat["expiry_date"] == "2028-04-01" and float(lat["conventional_mass_correction"]) == -0.0028
    internal = masses["MAS-T2"]
    assert internal["accuracy_class"] is None and internal["certificates"][0]["expiry_date"] == "2027-04-07"
    assert abs(float(internal["certificates"][0]["expanded_uncertainty"]) - 0.00064) < 1e-12
    assert masses["MAS-T3"]["accuracy_class"] == "M12" and masses["MAS-T3"]["certificates"] == []

    # re-import: aggiorna, non duplica (anche gli strumenti identici)
    job = send("false").json()
    assert job["sheets"]["Strumenti"] == {"total": 4, "created": 0, "updated": 3, "errors": 1}
    assert client.get("/api/v1/instruments", headers=admin, params={"site_id": site["id"]}).json()["total"] == 3
    r = client.get("/api/v1/imports/anagrafiche/template", headers=admin)
    assert r.status_code == 200 and r.content[:2] == b"PK"


def test_builtin_template_follows_program_file(client):
    """Il modello predefinito salvato nel DB viene aggiornato quando cambia il file del programma."""
    from app.application.services.reports import BUILTIN_TEMPLATE_NAME, ReportService
    from app.infrastructure.db.models import ReportTemplate
    from app.infrastructure.db.session import SessionLocal
    from app.infrastructure.pdf.renderer import DEFAULT_TEMPLATE

    s = SessionLocal()
    try:
        s.add(ReportTemplate(code="DEFAULT", revision=900, name=BUILTIN_TEMPLATE_NAME,
                             content_html="<p>vecchio</p>", is_active=True))
        s.flush()
        svc = ReportService.__new__(ReportService)
        svc.s = s
        tpl = svc.active_template("DEFAULT")
        assert tpl.revision == 901 and tpl.content_html == DEFAULT_TEMPLATE
        assert svc.active_template("DEFAULT").revision == 901  # già aggiornato: nessuna nuova revisione
    finally:
        s.rollback()
        s.close()


def test_search_and_column_filters(client):
    """Ricerca a più parole (anche parziali, anche su cliente/sede) e filtri di colonna lato server."""
    admin = login(client, "admin", "AdminPassword1!")
    r = client.post("/api/v1/customers", headers=admin, json={
        "code": "CLI-S1", "business_name": "Chimica Ricerca Spa",
        "sites": [{"name": "Stabilimento Nord", "city": "Povegliano", "code": "SED-S1"}]})
    assert r.status_code == 201, r.text
    site = r.json()["sites"][0]["id"]
    for sn, model in (("ZX-241871C", "SW22"), ("ZX-99", "KD3590")):
        r = client.post("/api/v1/instruments", headers=admin, json={
            "site_id": site, "serial_number": sn, "manufacturer": "Odeca", "model": model,
            "max_capacity": "3000", "division_d": "1", "accuracy_class": "III", "unit": "kg"})
        assert r.status_code == 201, r.text

    def total(**p):
        r = client.get("/api/v1/instruments", headers=admin, params=p)
        assert r.status_code == 200, r.text
        return r.json()["total"]

    assert total(q="ricerca sw22") == 1            # parola del cliente + modello
    assert total(q="odeca 2418") == 1               # matricola parziale
    assert total(q="SED-S1") == 2                   # codice sede
    assert total(q="chimica ricerca odeca") == 2
    assert total(filter_field="customer_name", filter_op="contains", filter_value="ricerca") == 2
    assert total(filter_field="model", filter_op="startsWith", filter_value="kd", q="ricerca") == 1
    assert total(filter_field="site_code", filter_op="equals", filter_value="sed-s1") == 2
    items = client.get("/api/v1/instruments", headers=admin,
                       params={"q": "ricerca", "order_by": "-serial_number"}).json()["items"]
    assert [i["serial_number"] for i in items] == ["ZX-99", "ZX-241871C"]
    bad = client.get("/api/v1/instruments", headers=admin, params={"filter_field": "nope", "filter_value": "x"})
    assert bad.status_code == 422
    g = client.get("/api/v1/search", headers=admin, params={"q": "ricerca sw22"}).json()
    assert len(g["instruments"]) == 1 and "Chimica Ricerca" in g["instruments"][0]["label"]
