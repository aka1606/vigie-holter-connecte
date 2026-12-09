"""Simule les messages que Node-RED transmet à l'API quand TTN reçoit une trame.

    python tools/simulate.py demo                  rejoue toutes les alertes de démo d'un coup
    python tools/simulate.py normal 231            envoi périodique normal
    python tools/simulate.py retour 231            retour dans les limites (ferme une alerte prise en charge)
    python tools/simulate.py bradycardie 231       FC basse
    python tools/simulate.py tachycardie 207       FC haute
    python tools/simulate.py irregulier 1          FC normale mais rythme irrégulier signalé
    python tools/simulate.py limites 231 2         le holter annonce la version 2 des limites (confirmation)
Patients de démo : 1 (holter réel), 231, 207, 209, 117.
"""
import base64
import os
import random
import sys

import httpx

API = os.getenv("VIGIE_API", "http://127.0.0.1:8000")
TOKEN = os.getenv("VIGIE_INGEST_TOKEN", "")
DEVICES = {"1": "holter-patient-1", "231": "holter-231", "207": "holter-207", "209": "holter-209", "117": "holter-117"}


def frame(state: int, mean: int, version: int = 1, kind: int = 0, irregular: bool = False) -> bytes:
    lo, hi = mean - random.randint(2, 6), mean + random.randint(3, 9)
    return bytes([kind, mean, lo, hi, state | (4 if irregular else 0), (version << 4) | random.randint(10, 15)])


def send(code: str, raw: bytes):
    msg = {"end_device_ids": {"device_id": DEVICES[code]},
           "uplink_message": {"f_port": 1, "f_cnt": random.randint(1, 60000),
                              "frm_payload": base64.b64encode(raw).decode(),
                              "rx_metadata": [{"rssi": round(random.uniform(-66, -56), 1),
                                               "snr": round(random.uniform(6, 10), 1),
                                               "gateway_ids": {"gateway_id": "ttn-ceri-v3"}}]}}
    r = httpx.post(f"{API}/api/v1/internal/ttn/uplink", json=msg, headers={"Authorization": f"Bearer {TOKEN}"})
    print(f"patient {code:>3} : {r.status_code} {r.text}")


SCENARIOS = {
    "normal": lambda v: frame(0, random.randint(66, 78), v),
    "retour": lambda v: frame(0, random.randint(66, 78), v),
    "bradycardie": lambda v: frame(1, random.randint(32, 40), v, kind=1),
    "tachycardie": lambda v: frame(2, random.randint(150, 175), v, kind=1),
    "irregulier": lambda v: frame(0, random.randint(70, 95), v, irregular=True),
    "limites": lambda v: frame(0, random.randint(66, 78), v),
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in (*SCENARIOS, "demo"):
        raise SystemExit(__doc__)
    if sys.argv[1] == "demo":
        for code in ("231", "207", "117", "1"):  # referme d'abord les anciennes alertes prises en charge
            send(code, SCENARIOS["retour"](1))
        send("231", SCENARIOS["bradycardie"](1))
        send("207", SCENARIOS["tachycardie"](1))
        send("117", SCENARIOS["tachycardie"](1))
        send("1", SCENARIOS["bradycardie"](1))
    else:
        version = int(sys.argv[3]) if len(sys.argv) > 3 else 1
        send(sys.argv[2], SCENARIOS[sys.argv[1]](version))
