"""Service holter : lit l'Arduino, calcule le pouls, enregistre (SQLite) et diffuse (MQTT)."""
import json, os, sqlite3, subprocess, time
from array import array
from datetime import datetime

import paho.mqtt.client as mqtt

from detect_pouls_v3 import FS
from pouls_live import Moniteur, PORT

BASE = os.environ.get("HOLTER_DB", os.path.expanduser("~/holter/holter.db"))
MQTT_HOTE = os.environ.get("MQTT_HOTE", "localhost")


class Stockage:
    """ECG par blocs d'une seconde (360 mesures) + une ligne par battement."""

    def __init__(self, chemin=BASE):
        self.db = sqlite3.connect(chemin)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS ecg   (t REAL PRIMARY KEY, n INTEGER, valeurs BLOB);
            CREATE TABLE IF NOT EXISTS pouls (t REAL, bpm REAL);
            CREATE INDEX IF NOT EXISTS idx_pouls_t ON pouls(t);
        """)
        self.bloc = array("H")

    def mesure(self, valeur, maintenant):
        self.bloc.append(valeur)
        if len(self.bloc) == FS:
            debut = maintenant - (FS - 1) / FS        # heure de la 1re mesure du bloc
            self.db.execute("INSERT OR REPLACE INTO ecg VALUES (?, ?, ?)",
                            (debut, len(self.bloc), self.bloc.tobytes()))
            self.db.commit()
            self.bloc = array("H")

    def battement(self, t, bpm):
        self.db.execute("INSERT INTO pouls VALUES (?, ?)", (t, bpm))
        self.db.commit()


class Diffusion:
    """Publie sur MQTT : l'ECG par paquets de 36 mesures (10 par seconde) et chaque battement."""

    def __init__(self, hote="localhost"):
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        except AttributeError:                    # ancienne version de paho-mqtt
            self.client = mqtt.Client()
        self.client.connect_async(hote, 1883)     # se reconnecte tout seul si Mosquitto redemarre
        self.client.loop_start()
        self.paquet, self.t_paquet = [], None

    def mesure(self, valeur, maintenant):
        if not self.paquet:
            self.t_paquet = maintenant
        self.paquet.append(valeur)
        if len(self.paquet) == FS // 10:
            self.client.publish("holter/ecg", json.dumps({"t": round(self.t_paquet, 3), "v": self.paquet}))
            self.paquet = []

    def battement(self, t, bpm):
        message = {"t": round(t, 3), "bpm": round(bpm, 1) if bpm else None}
        self.client.publish("holter/pouls", json.dumps(message), retain=True)


def heure_synchronisee():
    # Dans Docker, timedatectl n'existe pas : on lit le fichier que systemd-timesyncd
    # cree sur la Pi une fois l'heure synchronisee (dossier partage avec le conteneur).
    if os.path.isdir("/run/systemd/timesync"):
        return os.path.exists("/run/systemd/timesync/synchronized")
    try:
        r = subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
                           capture_output=True, text=True)
        return r.stdout.strip() == "yes"
    except FileNotFoundError:
        print("Impossible de verifier l'heure, on continue.")
        return True


def attendre_heure():
    """Pas d'enregistrement tant que l'heure n'est pas synchronisee (NTP)."""
    while not heure_synchronisee():
        print("En attente de la synchronisation de l'heure...")
        time.sleep(5)


def main():
    import serial
    attendre_heure()
    mon, sto, dif = Moniteur(), Stockage(), Diffusion(MQTT_HOTE)
    ser = serial.Serial(PORT, 115200, timeout=1)
    vides = 0
    print(f"Enregistrement dans {BASE} (Ctrl+C pour arreter)")
    while True:
        ligne = ser.readline().decode(errors="ignore").strip()
        if not ligne:
            vides += 1
            if vides >= 3:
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
        maintenant = time.time()
        sto.mesure(valeur, maintenant)
        dif.mesure(valeur, maintenant)
        for pos in mon.ajouter(valeur):
            t = maintenant - (mon.n - pos) / FS          # heure du battement
            bpm = mon.pouls()
            sto.battement(t, bpm)
            dif.battement(t, bpm)
            heure = datetime.fromtimestamp(t).strftime("%H:%M:%S")
            print(f"{heure}  pouls : {bpm:.0f} bpm" if bpm else f"{heure}  battement")


if __name__ == "__main__":
    main()
