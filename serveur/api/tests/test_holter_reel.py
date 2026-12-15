"""Cas de la chaîne réelle : trame de 3 octets du sketch, électrodes décollées, quota de downlinks TTN."""
from conftest import client, login, uplink


def test_trame_3_octets_et_electrodes_decollees(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    pid = world["patient"].id
    assert uplink(c, bytes([78, 0, 1])).json()["state"] == "normal"
    # le holter émet toujours mais ne voit plus de battement (code 3)
    assert uplink(c, bytes([0, 3, 1])).json()["state"] == "pas_de_signal"
    alerts = c.get("/api/v1/alerts").json()
    assert [a["kind"] for a in alerts] == ["electrodes"] and alerts[0]["severity"] == "importante"
    # un seul alerte, même si plusieurs trames sans signal arrivent
    uplink(c, bytes([0, 3, 1]))
    assert len(c.get("/api/v1/alerts").json()) == 1
    # les battements reviennent : l'alerte reste à prendre en charge, marquée revenue
    uplink(c, bytes([76, 0, 1]))
    a = c.get("/api/v1/alerts").json()[0]
    assert a["kind"] == "electrodes" and a["resolved_at"] is not None
    p = c.get(f"/api/v1/patients/{pid}").json()
    assert p["last_uplink"]["hr_mean"] == 76


def test_quota_downlinks_ttn(app_db, world):
    c = login(client(app_db), "durand@hopital.test", {})
    pid = world["patient"].id
    for i in range(10):
        r = c.put(f"/api/v1/patients/{pid}/limits", json={"low": 40 + i, "high": 120})
        assert r.status_code == 200, r.text
    p = c.get(f"/api/v1/patients/{pid}").json()
    assert p["downlinks_24h"] == 10 and p["downlink_quota"] == 10
    r = c.put(f"/api/v1/patients/{pid}/limits", json={"low": 55, "high": 120})
    assert r.status_code == 429 and "quota TTN" in r.json()["detail"]
    r = c.put(f"/api/v1/patients/{pid}/rhythm", json={"mode": "renforce", "duration_min": 60})
    assert r.status_code == 429
