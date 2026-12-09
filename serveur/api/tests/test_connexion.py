from conftest import PASSWORD, client, login


def test_verrouillage_apres_5_echecs(app_db, world):
    c = client(app_db)
    for _ in range(5):
        assert c.post("/api/v1/auth/login", json={"email": "durand@hopital.test", "password": "faux"}).status_code == 401
    r = c.post("/api/v1/auth/login", json={"email": "durand@hopital.test", "password": PASSWORD})
    assert r.status_code == 423


def test_meme_reponse_compte_inconnu(app_db, world):
    c = client(app_db)
    r = c.post("/api/v1/auth/login", json={"email": "personne@hopital.test", "password": "x"})
    assert r.status_code == 401 and r.json()["detail"] == "identifiants incorrects"


def test_mot_de_passe_seul_ne_suffit_pas(app_db, world):
    c = client(app_db)
    c.post("/api/v1/auth/login", json={"email": "durand@hopital.test", "password": PASSWORD})
    assert c.get("/api/v1/patients").status_code == 401


def test_connexion_complete_et_rejeu_refuse(app_db, world):
    store = {}
    c = login(client(app_db), "durand@hopital.test", store)
    assert c.get("/api/v1/patients").status_code == 200
    # rejouer le dernier code accepté doit échouer
    c2 = client(app_db)
    c2.post("/api/v1/auth/login", json={"email": "durand@hopital.test", "password": PASSWORD})
    import pyotp
    st = store["durand@hopital.test"]
    old = pyotp.TOTP(st["secret"]).at((st["next"] - 1) * 30)
    assert c2.post("/api/v1/auth/mfa/verify", json={"code": old}).status_code == 401


def test_sans_entete_csrf(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    del c.headers["X-Vigie"]
    assert c.put("/api/v1/me/availability", json={"available": False}).status_code == 403


def test_deconnexion(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    c.post("/api/v1/auth/logout")
    assert c.get("/api/v1/patients").status_code == 401
