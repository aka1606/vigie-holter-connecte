"""Simule les messages que Node-RED transmet à l'API quand TTN reçoit une trame.

    python tools/simulate.py normal 231
    python tools/simulate.py bradycardie 231
    python tools/simulate.py tachycardie 207
    python tools/simulate.py limites 231 2     (le holter annonce la version 2 des limites)
"""
import base64
import os
import random
import sys

import httpx

API = os.getenv("VIGIE_API", "http://127.0.0.1:8000")
TOKEN = os.getenv("VIGIE_INGEST_TOKEN", "")


def frame(state: int, mean: int, version: int = 1, kind: int = 0) -> bytes:
    lo, hi = mean - random.randint(2, 6), mean + random.randint(3, 9)
    return bytes([kind, mean, lo, hi, state, (version << 4) | random.randint(10, 15)])


def send(device: str, raw: bytes):
    msg = {"end_device_ids": {"device_id": device},
           "uplink_message": {"f_port": 1, "f_cnt": random.randint(1, 60000),
                              "frm_payload": base64.b64encode(raw).decode(),
                              "rx_metadata": [{"rssi": round(random.uniform(-66, -56), 1),
                                               "snr": round(random.uniform(6, 10), 1),
                                               "gateway_ids": {"gateway_id": "ttn-ceri-v3"}}]}}
    r = httpx.post(f"{API}/api/v1/internal/ttn/uplink", json=msg, headers={"Authorization": f"Bearer {TOKEN}"})
    print(r.status_code, r.text)


if __name__ == "__main__":
    scenario, code = sys.argv[1], sys.argv[2]
    device = "holter-patient-1" if code == "1" else f"holter-{code}"
    version = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    raw = {"normal": lambda: frame(0, random.randint(66, 78), version),
           "bradycardie": lambda: frame(1, 36, version, kind=1),
           "tachycardie": lambda: frame(2, 169, version, kind=1),
           "limites": lambda: frame(0, random.randint(66, 78), version)}[scenario]()
    send(device, raw)
