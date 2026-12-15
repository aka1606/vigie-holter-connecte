"""Pouls en direct a partir des mesures de l'Arduino (lignes "E,<valeur>")."""
import os, time
from collections import deque
from datetime import datetime

import numpy as np
from detect_pouls_v3 import detecter_battements, FS

PORT = os.environ.get("PORT_ARDUINO", "/dev/serial/by-id/usb-Arduino_LLC_Arduino_Leonardo-if00")
FENETRE = 10 * FS        # on analyse les 10 dernieres secondes
PAS = FS                 # ... toutes les secondes
MARGE = int(0.5 * FS)    # on ignore la derniere demi-seconde (pas encore stable)


class Moniteur:
    """Recoit les mesures une par une et renvoie les nouveaux battements."""

    def __init__(self):
        self.signal = deque(maxlen=FENETRE)
        self.n = 0                  # nombre total de mesures recues
        self.battements = []        # positions absolues des battements
        self.rr = deque(maxlen=8)   # 8 derniers intervalles R-R (en mesures)

    def ajouter(self, valeur):
        self.signal.append(valeur)
        self.n += 1
        if self.n % PAS or len(self.signal) < 4 * FS:
            return []
        debut = self.n - len(self.signal)          # position absolue du 1er point
        nouveaux = []
        for i in detecter_battements(np.array(self.signal)):
            pos = debut + int(i)
            if pos > self.n - MARGE:
                continue                           # trop recent
            if self.battements and pos <= self.battements[-1] + int(0.2 * FS):
                continue                           # deja connu
            if self.battements:
                self.rr.append(pos - self.battements[-1])
            self.battements.append(pos)
            nouveaux.append(pos)
        return nouveaux

    def pouls(self):
        """Pouls moyen sur les 8 derniers battements (None au debut)."""
        return 60 * FS / np.mean(self.rr) if self.rr else None


def main():
    import serial
    mon = Moniteur()
    ser = serial.Serial(PORT, 115200, timeout=1)
    vides = 0
    print("Lecture de l'Arduino... (Ctrl+C pour arreter)")
    while True:
        ligne = ser.readline().decode(errors="ignore").strip()
        if not ligne:
            vides += 1
            if vides >= 3:   # 3 s sans rien : on relance la liaison
                print("Aucune mesure depuis 3 s, reconnexion a l'Arduino...")
                ser.close(); time.sleep(1)
                ser = serial.Serial(PORT, 115200, timeout=1)
                vides = 0
            continue
        vides = 0
        if not ligne.startswith("E,"):
            continue
        try:
            valeur = int(ligne[2:])
        except ValueError:
            continue
        for _ in mon.ajouter(valeur):
            bpm = mon.pouls()
            heure = datetime.now().strftime("%H:%M:%S")
            print(f"{heure}  battement  pouls : {bpm:.0f} bpm" if bpm else f"{heure}  battement")


if __name__ == "__main__":
    main()
