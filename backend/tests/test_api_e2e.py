"""Flusso completo: anagrafiche → taratura → calcolo → riesame → approvazione → certificato firmato → audit."""
from datetime import date, timedelta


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
    client.post(f"/api/v1/technicians/{tech['id']}/authorizations", headers=admin, json={
        "activity": "calibrate", "accuracy_classes": "II,III", "authorized_by": "Resp. Tecnico",
        "valid_from": str(today - timedelta(days=30))})

    r = client.post("/api/v1/calibrations", headers=admin, json=cal_body)
    assert r.status_code == 201, r.text
    cal = r.json()
    assert cal["number"].startswith(f"TAR-{today.year}-")

    r = client.put(f"/api/v1/calibrations/{cal['id']}/tests", headers=admin, json={
        "version": cal["version"],
        "repeatability": [{"load": "15", "indications": ["15.000", "15.001", "15.000", "15.001", "15.000"]}],
        "eccentricity": {"load": "10", "center": "10.000", "positions": {"1": "10.001", "2": "10.000", "3": "9.999", "4": "10.001"}},
        "indication": [
            {"mass_ids": [masses["M5"]], "indication": "5.000"},
            {"mass_ids": [masses["M10A"]], "indication": "10.000"},
            {"mass_ids": [masses["M10A"], masses["M10B"]], "indication": "20.001"},
        ]})
    assert r.status_code == 200, r.text
    cal = r.json()

    r = client.post(f"/api/v1/calibrations/{cal['id']}/calculate", headers=admin, json={"version": cal["version"]})
    assert r.status_code == 200, r.text
    cal = r.json()
    assert cal["status"] == "calculated"
    assert len(cal["results"]["points"]) == 3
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
