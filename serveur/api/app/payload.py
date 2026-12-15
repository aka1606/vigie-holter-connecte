"""Format des trames LoRa échangées avec le holter.

Montée (port 1), 6 octets :
  0  bits 0-1 : type (0 périodique, 1 événement, 2 démarrage)
     bit 7 : rythme renforcé en cours d'application sur le holter
  1  FC moyenne (bpm)
  2  FC min
  3  FC max
  4  état      bits 0-1 : 0 normal, 1 FC basse, 2 FC haute, 3 pas de signal
               bit 2 : rythme irrégulier, bit 3 : pause
  5  version des limites (4 bits hauts) et qualité du signal 0-15 (4 bits bas)
L'ancien format de 3 octets (FC, code, version) envoyé par le premier sketch est encore accepté.

Descente :
  port 2 : [limite basse, limite haute]
  port 3 : [intervalle en minutes, durée en tranches de 10 min (0 = sans limite)]
"""
from dataclasses import dataclass
from typing import Optional

MSG_TYPES = {0: "periodique", 1: "evenement", 2: "demarrage"}
STATES = {0: "normal", 1: "fc_basse", 2: "fc_haute", 3: "pas_de_signal"}
PORT_UPLINK, PORT_LIMITS, PORT_RHYTHM = 1, 2, 3


class PayloadError(ValueError):
    pass


@dataclass
class UplinkData:
    msg_type: str
    hr_mean: Optional[int]
    hr_min: Optional[int]
    hr_max: Optional[int]
    state: str
    irregular: bool
    pause: bool
    thr_version: Optional[int]
    quality: Optional[int]
    reinforced: Optional[bool] = None  # None : information absente (ancien format)


def decode_uplink(raw: bytes, thr_low: int = 50, thr_high: int = 120) -> UplinkData:
    if len(raw) == 6:
        state = STATES[raw[4] & 0x03]
        no_signal = state == "pas_de_signal"
        return UplinkData(
            msg_type=MSG_TYPES.get(raw[0] & 0x03, "inconnu"),
            hr_mean=None if no_signal else raw[1],
            hr_min=None if no_signal else raw[2],
            hr_max=None if no_signal else raw[3],
            state=state,
            irregular=bool(raw[4] & 0x04),
            pause=bool(raw[4] & 0x08),
            thr_version=raw[5] >> 4,
            quality=raw[5] & 0x0F,
            reinforced=bool(raw[0] & 0x80),
        )
    if len(raw) == 3:  # format du premier sketch : FC, code (0 = normal), version
        bpm, code, version = raw
        if code == 3:  # le holter tourne mais ne voit plus de battement : électrodes décollées
            return UplinkData("evenement", None, None, None, "pas_de_signal", False, False, version, None)
        state = "normal"
        if code:
            state = "fc_basse" if bpm < thr_low else "fc_haute" if bpm > thr_high else "normal"
        return UplinkData("evenement" if code else "periodique", bpm, bpm, bpm, state, False, False, version, None)
    raise PayloadError(f"trame de {len(raw)} octets inattendue")


def encode_limits(low: int, high: int) -> bytes:
    return bytes([low, high])


def encode_rhythm(interval_min: int, duration_min: int) -> bytes:
    return bytes([interval_min, min(255, duration_min // 10)])
