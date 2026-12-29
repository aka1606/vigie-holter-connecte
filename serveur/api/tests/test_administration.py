"""Espace administrateur : comptes, parc de holters, patients."""
from datetime import timedelta

from app.db import SessionLocal, utcnow
from app.models import Alert, Holter, Patient, User
from app.services import monitoring
from conftest import PASSWORD, client, login, uplink

A = "/api/v1/admin"
ALERTE_FC_BASSE = bytes([1, 36, 34, 39, 1, 0x10])
NORMAL = bytes([0, 70, 64, 78, 0, 0x10])


def _admin(app_db):
    return login(client(app_db), "admin@hopital.test", {})


def _get(model, id_):
    db = SessionLocal()
    try:
        return db.get(model, id_)
    finally:
        db.close()


def _last(c, event):
    return next(e for e in c.get("/api/v1/audit").json() if e["event"] == event)


# ---------- comptes ----------

def test_reinitialiser_un_mot_de_passe(app_db, world):
    doc = login(client(app_db), "durand@hopital.test", {})
    c = _admin(app_db)
    r = c.patch(f"{A}/users/{world['durand'].id}", json={"reset_password": True})
    temp = r.json()["temporary_password"]
    assert doc.get("/api/v1/patients").status_code == 401  # sessions fermées
    assert client(app_db).post("/api/v1/auth/login", json={"email": "durand@hopital.test", "password": PASSWORD}).status_code == 401
    assert client(app_db).post("/api/v1/auth/login", json={"email": "durand@hopital.test", "password": temp}).status_code == 200
    assert _get(User, world["durand"].id).must_change_password
    entry = _last(c, "compte_modifie")
    assert entry["details"] == {"compte": "durand@hopital.test", "mot_de_passe_reinitialise": True}


def test_reinitialiser_le_code_ferme_les_sessions(app_db, world):
    doc = login(client(app_db), "durand@hopital.test", {})
    _admin(app_db).patch(f"{A}/users/{world['durand'].id}", json={"reset_mfa": True})
    assert doc.get("/api/v1/patients").status_code == 401
    assert not _get(User, world["durand"].id).mfa_enabled


def test_medecin_avec_patients_non_desactivable(app_db, world):
    c = _admin(app_db)
    url = f"{A}/users/{world['durand'].id}"
    r = c.patch(url, json={"active": False})
    assert r.status_code == 409 and "1 patient " in r.json()["detail"]
    assert _get(User, world["durand"].id).active
    assert c.patch(f"{A}/patients/{world['patient'].id}", json={"referent_id": world["martin"].id}).status_code == 200
    assert c.patch(url, json={"active": False}).json()["active"] is False


def test_admin_ne_modifie_pas_son_propre_compte(app_db, world):
    r = _admin(app_db).patch(f"{A}/users/{world['admin'].id}", json={"active": False})
    assert r.status_code == 409
    assert _get(User, world["admin"].id).active


def test_corriger_nom_et_email(app_db, world):
    c = _admin(app_db)
    url = f"{A}/users/{world['martin'].id}"
    r = c.patch(url, json={"full_name": " Dr Martin-Roy ", "email": "MARTIN.ROY@hopital.test"})
    assert (r.json()["full_name"], r.json()["email"]) == ("Dr Martin-Roy", "martin.roy@hopital.test")
    assert c.patch(url, json={"email": "durand@hopital.test"}).status_code == 409
    r = c.patch(url, json={"email": "pas-une-adresse"})
    assert r.status_code == 422 and r.json()["detail"] == "L'adresse e-mail n'est pas valide."


def test_deverrouiller(app_db, world):
    for _ in range(5):
        client(app_db).post("/api/v1/auth/login", json={"email": "martin@hopital.test", "password": "faux"})
    c = _admin(app_db)
    locked = lambda: next(u for u in c.get(f"{A}/users").json() if u["email"] == "martin@hopital.test")["locked"]  # noqa: E731
    assert locked()
    c.patch(f"{A}/users/{world['martin'].id}", json={"unlock": True})
    assert not locked()
    assert client(app_db).post("/api/v1/auth/login", json={"email": "martin@hopital.test", "password": PASSWORD}).status_code == 200


# ---------- holters ----------

def _holter(c, label="holter 231"):
    return next(h for h in c.get(f"{A}/holters").json() if h["label"] == label)


def test_etat_d_un_holter(app_db, world):
    c = _admin(app_db)
    assert _holter(c)["state"] == "en_attente"
    uplink(c, NORMAL)
    assert _holter(c)["state"] == "emet"
    db = SessionLocal()
    db.get(Holter, world["holter"].id).last_seen_at = utcnow() - timedelta(minutes=26)
    db.commit()
    db.close()
    assert _holter(c)["state"] == "silencieux"
    c.patch(f"{A}/patients/{world['patient'].id}", json={"unassign_holter": True})
    assert _holter(c)["state"] == "libre"


def test_renommer_et_retirer_un_holter(app_db, world):
    c = _admin(app_db)
    url = f"{A}/holters/{world['holter'].id}"
    assert c.patch(url, json={"retired": True}).status_code == 409  # encore porté
    c.patch(f"{A}/patients/{world['patient'].id}", json={"unassign_holter": True})
    assert c.patch(url, json={"label": "holter rouge", "retired": True}).status_code == 200
    assert _holter(c, "holter rouge")["state"] == "retire"
    assign = lambda: c.patch(f"{A}/patients/{world['patient'].id}", json={"holter_id": world["holter"].id})  # noqa: E731
    assert assign().status_code == 422
    c.patch(url, json={"retired": False})
    assert assign().status_code == 200
    assert _last(c, "holter_modifie")["details"] == {"holter": "holter-patient-1", "retire": False}


# ---------- patients ----------

def test_creer_un_patient_equipe_et_suivi(app_db, world):
    c = _admin(app_db)
    hid = c.post(f"{A}/holters", json={"dev_eui": "70b3d57ed0000209", "ttn_device_id": "holter-209", "label": "holter 209"}).json()["id"]
    body = {"code": "209", "display_name": "Patient 209", "holter_id": hid, "referent_id": world["martin"].id}
    assert c.post(f"{A}/patients", json=body).status_code == 201
    assert "code" in c.post(f"{A}/patients", json=body).json()["detail"]
    r = c.post(f"{A}/patients", json={**body, "code": "210"})
    assert r.status_code == 409 and "holter" in r.json()["detail"]
    assert {p["code"] for p in c.get(f"{A}/patients").json()} == {"209", "231"}  # rien créé à moitié


def test_retirer_le_referent(app_db, world):
    c = _admin(app_db)
    c.patch(f"{A}/patients/{world['patient'].id}", json={"unassign_referent": True})
    assert _get(Patient, world["patient"].id).referent_id is None
    assert _last(c, "patient_modifie")["details"] == {"referent": None}


def test_modification_sans_changement_non_journalisee(app_db, world):
    c = _admin(app_db)
    c.patch(f"{A}/patients/{world['patient'].id}", json={"holter_id": world["holter"].id, "display_name": "Patient 231"})
    assert "patient_modifie" not in {e["event"] for e in c.get("/api/v1/audit").json()}


def test_telephone_absent_du_journal(app_db, world):
    c = _admin(app_db)
    c.patch(f"{A}/patients/{world['patient'].id}", json={"phone": "01 02 03 04 05"})
    assert c.get(f"{A}/patients").json()[0]["phone"] == "01 02 03 04 05"
    assert _last(c, "patient_modifie")["details"] == {"telephone": True}


def test_archiver_puis_reactiver(app_db, world):
    c, pid = _admin(app_db), world["patient"].id
    db = SessionLocal()
    monitoring.tick(db, utcnow() + timedelta(minutes=26))  # alerte technique : holter injoignable
    db.commit()
    db.close()
    assert c.patch(f"{A}/patients/{pid}", json={"active": False}).status_code == 200
    db = SessionLocal()
    assert [a.status for a in db.query(Alert)] == ["close"]
    db.close()
    p = _get(Patient, pid)
    assert not p.active and p.holter_id is None
    assert c.patch(f"{A}/patients/{pid}", json={"holter_id": world["holter"].id}).status_code == 409
    c.patch(f"{A}/users/{world['durand'].id}", json={"active": False})  # possible : plus de patient actif
    c.patch(f"{A}/patients/{pid}", json={"active": True})
    p = _get(Patient, pid)
    assert p.active and p.referent_id is None  # pas de référent désactivé


def test_archivage_bloque_par_une_alerte_cardiaque(app_db, world):
    doc, c, pid = login(client(app_db), "durand@hopital.test", {}), _admin(app_db), world["patient"].id
    uplink(doc, ALERTE_FC_BASSE)
    r = c.patch(f"{A}/patients/{pid}", json={"active": False})
    assert r.status_code == 409 and "alerte" not in r.json()["detail"]  # rien de médical dans le message
    assert _get(Patient, pid).active
    alert = doc.get("/api/v1/alerts").json()[0]
    doc.post(f"/api/v1/alerts/{alert['id']}/ack", json={"outcome": "appel_ras"})
    assert c.patch(f"{A}/patients/{pid}", json={"active": False}).status_code == 200
    assert _get(Alert, alert["id"]).status == "close"


def test_un_medecin_n_administre_pas(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    for path in ("users", "holters", "patients"):
        assert c.get(f"{A}/{path}").status_code == 403
    assert c.patch(f"{A}/holters/{world['holter'].id}", json={"label": "x"}).status_code == 403
    assert c.patch(f"{A}/users/{world['martin'].id}", json={"reset_password": True}).status_code == 403
