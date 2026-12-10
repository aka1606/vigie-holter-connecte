"""Entrée réservée à Node-RED : trames montantes reçues de TTN."""
import base64
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db, utcnow
from ..models import Holter, Patient, Uplink
from ..payload import PORT_UPLINK, PayloadError, decode_uplink
from ..security import same_secret
from ..services import monitoring

router = APIRouter(prefix="/internal", tags=["interne"])


def ingest_auth(authorization: str = Header(default="")) -> None:
    token = authorization.removeprefix("Bearer ").strip()
    if not same_secret(token, get_settings().ingest_token):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "jeton invalide")


class TtnUplink(BaseModel):
    """Sous-ensemble du message TTN v3 (topic v3/<app>@ttn/devices/<dev>/up)."""
    end_device_ids: dict
    uplink_message: dict
    received_at: datetime | None = None


@router.post("/ttn/uplink", dependencies=[Depends(ingest_auth)])
def ttn_uplink(msg: TtnUplink, db: Session = Depends(get_db)):
    device_id = msg.end_device_ids.get("device_id", "")
    holter = db.execute(select(Holter).where(Holter.ttn_device_id == device_id)).scalar_one_or_none()
    if holter is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "holter inconnu")
    up = msg.uplink_message
    if up.get("f_port") != PORT_UPLINK:
        return {"ignored": "port"}
    raw = base64.b64decode(up.get("frm_payload", ""))
    f_cnt = up.get("f_cnt")
    if f_cnt is not None:
        # Même compteur et même contenu dans la dernière heure : trame rejouée (Node-RED relancé, MQTT QoS 1).
        dup = db.execute(select(Uplink.id).where(Uplink.holter_id == holter.id, Uplink.f_cnt == f_cnt,
                                                 Uplink.raw == raw.hex(),
                                                 Uplink.received_at >= utcnow() - timedelta(hours=1))).first()
        if dup:
            return {"ignored": "doublon"}
    patient = db.execute(select(Patient).where(Patient.holter_id == holter.id)).scalar_one_or_none()
    try:
        data = decode_uplink(raw, *( (patient.thr_low, patient.thr_high) if patient else (50, 120)))
    except PayloadError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    meta = (up.get("rx_metadata") or [{}])
    best = max(meta, key=lambda m: m.get("rssi", -999))  # passerelle qui a le mieux reçu
    monitoring.process_uplink(db, holter, data, utcnow(), f_cnt=f_cnt, rssi=best.get("rssi"),
                              snr=best.get("snr"), gateway_id=(best.get("gateway_ids") or {}).get("gateway_id"),
                              raw_hex=raw.hex())
    db.commit()
    return {"state": data.state}
