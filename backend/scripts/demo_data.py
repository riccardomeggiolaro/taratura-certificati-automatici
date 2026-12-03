"""Popola un'installazione VUOTA con dati dimostrativi tramite le API REST.

    python scripts/demo_data.py http://localhost/api/v1 admin 'PasswordAdmin'

Crea utenti locali 'revisore' e 'rq' (password Demo-Password-1) per mostrare la segregazione dei compiti.
Non usare in produzione.
"""
import sys
from datetime import date, timedelta

import httpx

BASE, USER, PWD = sys.argv[1], sys.argv[2], sys.argv[3]
DEMO_PWD = "Demo-Password-1"  # noqa: S105
today = date.today()


def login(c: httpx.Client, u: str, p: str) -> dict:
    r = c.post(f"{BASE}/auth/login", json={"username": u, "password": p})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def post(c, h, path, body):  # noqa: ANN001, ANN201
    r = c.post(f"{BASE}{path}", json=body, headers=h)
    if r.status_code >= 400:
        raise SystemExit(f"{path}: {r.status_code} {r.text}")
    return r.json()


def main() -> None:
    c = httpx.Client(timeout=60)
    admin = login(c, USER, PWD)
    for u, name, role in (("revisore", "Paolo Verdi", "technical_manager"), ("rq", "Anna Neri", "quality_manager")):
        c.post(f"{BASE}/users", headers=admin, json={"username": u, "display_name": name, "auth_source": "local",
                                                     "password": DEMO_PWD, "roles": [role]})
    reviewer, qm = login(c, "revisore", DEMO_PWD), login(c, "rq", DEMO_PWD)

    customers = [post(c, admin, "/customers", body) for body in (
        {"code": "C0001", "business_name": "Molino Rossi S.p.A.", "vat_number": "01234567890", "email": "info@molinorossi.example",
         "sites": [{"name": "Stabilimento Nord", "city": "Verona", "province": "VR", "is_main": True}],
         "contacts": [{"full_name": "Mario Rossi", "job_title": "Resp. Qualità", "email": "qualita@molinorossi.example"}]},
        {"code": "C0002", "business_name": "Farmaceutica Adriatica S.r.l.", "vat_number": "09876543210",
         "sites": [{"name": "Laboratorio QC", "city": "Padova", "province": "PD", "is_main": True}],
         "contacts": [{"full_name": "Giulia Bianchi", "email": "qc@farmadriatica.example"}]},
        {"code": "C0003", "business_name": "Logistica Brenta S.p.A.", "vat_number": "11223344556",
         "sites": [{"name": "Hub Vicenza", "city": "Vicenza", "province": "VI", "is_main": True}]},
    )]
    instruments = [post(c, admin, "/instruments", body) for body in (
        {"customer_id": customers[0]["id"], "site_id": customers[0]["sites"][0]["id"], "serial_number": "B9918273",
         "manufacturer": "Mettler Toledo", "model": "ICS689", "max_capacity": "30", "division_d": "0.001",
         "verification_e": "0.001", "accuracy_class": "III", "location": "Confezionamento linea 2",
         "next_calibration_date": str(today + timedelta(days=12))},
        {"customer_id": customers[0]["id"], "serial_number": "DG-55102", "manufacturer": "Dini Argeo", "model": "DFWL",
         "max_capacity": "60", "division_d": "0.02", "accuracy_class": "III", "location": "Magazzino materie prime",
         "next_calibration_date": str(today - timedelta(days=5))},
        {"customer_id": customers[1]["id"], "site_id": customers[1]["sites"][0]["id"], "serial_number": "SAR-7781", "manufacturer": "Sartorius",
         "model": "Cubis II MCA", "unit": "g", "max_capacity": "220", "division_d": "0.0001", "verification_e": "0.001",
         "accuracy_class": "I", "location": "Sala bilance QC", "next_calibration_date": str(today + timedelta(days=40))},
        {"customer_id": customers[2]["id"], "serial_number": "PF-30001", "manufacturer": "Pfister", "model": "Pesa a ponte",
         "unit": "kg", "max_capacity": "60000", "division_d": "20", "accuracy_class": "IIII", "location": "Ingresso camion"},
    )]
    masses = {}
    for code, nominal, unit, cls, corr, U in (
        ("F1-5KG", "5", "kg", "F1", "0.000010", "0.000080"), ("F1-10KG-A", "10", "kg", "F1", "-0.000020", "0.000160"),
        ("F1-10KG-B", "10", "kg", "F1", "0.000010", "0.000160"), ("F1-20KG", "20", "kg", "F1", "0.000030", "0.000300"),
        ("E2-100G", "100", "g", "E2", "0.000020", "0.000050"), ("E2-200G", "200", "g", "E2", "-0.000030", "0.000100"),
    ):
        masses[code] = post(c, admin, "/reference-masses", {
            "code": code, "nominal_value": nominal, "unit": unit, "accuracy_class": cls, "set_code": cls,
            "certificate": {"certificate_number": f"LAT 999 {code}/{today.year - 1}", "issuer": "Centro LAT 999",
                            "issue_date": str(today - timedelta(days=300)), "expiry_date": str(today + timedelta(days=65 if cls == "E2" else 400)),
                            "conventional_mass_correction": corr, "expanded_uncertainty": U}})["id"]

    techs = [post(c, admin, "/technicians", b) for b in (
        {"first_name": "Luca", "last_name": "Bianchi", "employee_code": "T001", "email": "l.bianchi@lab.example"},
        {"first_name": "Sara", "last_name": "Galli", "employee_code": "T002", "email": "s.galli@lab.example"})]
    for t in techs:
        post(c, admin, f"/technicians/{t['id']}/authorizations", {"activity": "calibrate", "accuracy_classes": "I,II,III,IIII",
                                                                   "authorized_by": "Resp. Tecnico", "valid_from": str(today - timedelta(days=200))})
        post(c, admin, f"/technicians/{t['id']}/qualifications", {"kind": "training", "name": "Corso EURAMET cg-18",
                                                                   "issued_on": str(today - timedelta(days=200)), "expires_on": str(today + timedelta(days=20))})
    tpl = c.get(f"{BASE}/checklist-templates", headers=admin).json()["items"][0]["id"]
    for i, cust in enumerate(customers):
        post(c, admin, "/interventions", {"customer_id": cust["id"], "technician_id": techs[i % 2]["id"],
                                          "planned_date": str(today + timedelta(days=2 + i * 3)), "checklist_template_id": tpl,
                                          "description": "Taratura periodica strumenti di pesatura"})

    def calibration(inst, tech, approve: bool, calculate: bool = True):  # noqa: ANN001, ANN202
        cal = post(c, admin, "/calibrations", {"instrument_id": inst["id"], "technician_id": tech["id"], "calibration_date": str(today),
                                                "temperature_start": "20.2", "temperature_end": "20.7", "humidity": "48", "pressure_hpa": "1012"})
        r = c.put(f"{BASE}/calibrations/{cal['id']}/tests", headers=admin, json={
            "version": cal["version"],
            "repeatability": [{"load": "15", "indications": ["15.000", "15.001", "15.000", "15.000", "15.001", "15.000"]}],
            "eccentricity": {"load": "10", "center": "10.000", "positions": {"1": "10.001", "2": "10.000", "3": "10.000", "4": "9.999"}},
            "indication": [{"mass_ids": [masses["F1-5KG"]], "indication": "5.000"},
                           {"mass_ids": [masses["F1-10KG-A"]], "indication": "10.000"},
                           {"mass_ids": [masses["F1-20KG"]], "indication": "20.000"},
                           {"mass_ids": [masses["F1-20KG"], masses["F1-10KG-A"]], "indication": "30.001"}]})
        cal = r.json()
        if not calculate:
            return cal
        cal = post(c, admin, f"/calibrations/{cal['id']}/calculate", {"version": cal["version"]})
        if approve:
            cal = post(c, reviewer, f"/calibrations/{cal['id']}/review", {"version": cal["version"]})
            cal = post(c, qm, f"/calibrations/{cal['id']}/approve", {"version": cal["version"]})
            post(c, qm, f"/calibrations/{cal['id']}/report", {"sign": True})
        return cal

    calibration(instruments[0], techs[0], approve=True)
    calibration(instruments[1], techs[1], approve=False)
    calibration(instruments[0], techs[1], approve=False, calculate=False)
    print("Dati dimostrativi creati.")


if __name__ == "__main__":
    main()
