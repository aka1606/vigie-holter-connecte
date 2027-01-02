"""Service holter : lit l'Arduino, calcule le pouls, enregistre (SQLite), diffuse (MQTT)
et commande les envois LoRa vers TTN (lignes TX) en appliquant les seuils recus (lignes DL)."""
import json, os, sqlite3, statistics, subprocess, time
from array import array
from datetime import datetime

import paho.mqtt.client as mqtt

from detect_pouls_v3 import FS
from pouls_live import Moniteur, PORT

BASE = os.environ.get("HOLTER_DB", os.path.expanduser("~/holter/holter.db"))
MQTT_HOTE = os.environ.get("MQTT_HOTE", "localhost")
SEUILS = os.environ.get("HOLTER_SEUILS", os.path.join(os.path.dirname(BASE) or ".", "seuils.json"))
INTERVALLE_TX = int(os.environ.get("TX_INTERVALLE_S", "600"))   # envoi periodique : 10 min
ECART_MIN_TX = int(os.environ.get("TX_ECART_MIN_S", "60"))      # au moins 1 min entre deux envois
DUREE_ALERTE = 10                                               # un changement d'etat doit durer 10 s
FENETRE_ETAT = 10                                               # l'etat se juge sur la mediane des 10 dernieres s
SANS_BATTEMENT = 10                                             # ECG recu mais aucun battement : electrodes
# Fair use TTN : 30 s d'emission par jour et par appareil. Une trame de 6 octets dure ~50 ms en SF7
# et ~1,2 s en SF12 ; on compte 100 ms par trame par prudence, soit 300 envois par jour au plus.
TEMPS_ANTENNE_MS = int(os.environ.get("TX_TEMPS_ANTENNE_MS", "100"))
BUDGET_JOUR_S = 30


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


class Radio:
    """Decide quand demander un envoi LoRa a l'Arduino et garde les seuils recus de TTN.

    Ordre envoye a l'Arduino : "TX,<o0>,<o1>,<o2>,<o3>,<o4>,<o5>", les 6 octets de la trame
    montante (port 1), que l'Arduino envoie tels quels :
      o0  type : 0 periodique, 1 evenement, 2 demarrage (bit 7, rythme renforce : pas encore utilise)
      o1  FC de la trame : moyenne depuis le dernier envoi, ou mediane des 10 dernieres s
          pour un evenement ou une alerte en cours (la valeur qui justifie l'etat annonce)
      o2  FC minimale et o3 FC maximale depuis le dernier envoi
      o4  etat : 0 normal, 1 FC basse, 2 FC haute, 3 aucun battement alors que l'ECG arrive
          (electrodes decollees) ; bits 2 et 3 (irregulier, pause) : pas encore calcules
      o5  version des seuils (4 bits hauts) ; 4 bits bas, qualite du signal : pas encore calculee (0)
    La version des seuils renvoyee dans chaque trame sert d'accuse de reception a Vigie.
    """

    def __init__(self, chemin=SEUILS, horloge=time.monotonic):
        self.chemin, self.horloge = chemin, horloge
        self.bas, self.haut, self.version = 50, 120, 1
        try:
            with open(chemin) as f:
                d = json.load(f)
            self.bas, self.haut, self.version = int(d["bas"]), int(d["haut"]), int(d["version"])
        except (OSError, ValueError, KeyError):
            pass
        # On suppose l'Arduino connecte : s'il a fait son join avant le demarrage du service,
        # on n'a pas vu passer "# JOIN ok". S'il ne l'est pas, il repond "# TX ignore".
        self.connecte = True
        self.dernier_tx = None         # instant de la derniere demande d'envoi
        self.etat_envoye = 0           # code annonce dans la derniere trame
        self.recents = []              # (instant, pouls) des FENETRE_ETAT dernieres secondes
        self.candidat = None           # etat lu sur la mediane, pas encore confirme
        self.candidat_depuis = None    # depuis quand ce candidat dure
        self.etat_confirme = None      # dernier etat tenu pendant DUREE_ALERTE (None au demarrage)
        self.forcer = True             # premier envoi des que le pouls est connu
        self.demarrage = True          # la premiere trame (apres demarrage ou join) est de type 2
        self.pouls = []                # (instant, pouls) depuis le dernier envoi
        self.dernier_battement = self.horloge()
        self.jour, self.envois_jour = time.strftime("%Y-%m-%d", time.gmtime()), 0

    def quota_atteint(self):
        jour = time.strftime("%Y-%m-%d", time.gmtime())   # TTN compte par jour UTC
        if jour != self.jour:
            self.jour, self.envois_jour = jour, 0
        return self.envois_jour * TEMPS_ANTENNE_MS >= BUDGET_JOUR_S * 1000

    def _ordre(self, maintenant, valeur, etat, periodique=False):
        if self.quota_atteint():
            if self.etat_envoye != -1:
                print("Quota TTN du jour atteint : plus d'envoi LoRa avant minuit UTC")
            self.etat_envoye = -1      # pour renvoyer l'etat reel des que le quota revient
            return None
        type_trame = 2 if self.demarrage else 0 if periodique else 1
        octet = lambda x: max(0, min(255, round(x)))
        if etat == 3 or not self.pouls:
            fc = mini = maxi = 0
        else:
            valeurs = [b for _, b in self.pouls]
            fc, mini, maxi = octet(valeur), octet(min(valeurs)), octet(max(valeurs))
        self.envois_jour += 1
        self.pouls, self.dernier_tx, self.etat_envoye = [], maintenant, etat
        self.forcer = self.demarrage = False
        return f"TX,{type_trame},{fc},{mini},{maxi},{etat},{(self.version % 16) << 4}"

    def _peut_envoyer(self, maintenant, etat):
        ecart = None if self.dernier_tx is None else maintenant - self.dernier_tx
        periodique = ecart is None or ecart >= INTERVALLE_TX
        evenement = (etat != self.etat_envoye or self.forcer) and (ecart is None or ecart >= ECART_MIN_TX)
        return periodique, evenement

    def verifier(self):
        """Appelee a chaque mesure : signale l'absence de battement alors que l'ECG arrive
        (patch retire, electrode decollee). Le holter, lui, continue d'emettre."""
        maintenant = self.horloge()
        if not self.connecte or maintenant - self.dernier_battement < SANS_BATTEMENT:
            return None
        periodique, evenement = self._peut_envoyer(maintenant, 3)
        return self._ordre(maintenant, 0, 3, periodique and not evenement) if periodique or evenement else None

    def code(self, bpm):
        return 1 if bpm < self.bas else 2 if bpm > self.haut else 0

    def mediane(self):
        return statistics.median(b for _, b in self.recents) if self.recents else None

    def battement(self, bpm):
        """Nouveau pouls calcule : renvoie la ligne TX a ecrire, ou None.

        Le pouls d'un seul battement peut sauter (rythme irregulier, artefact). L'etat se juge
        donc sur la mediane des 10 dernieres secondes, et un changement d'etat (vers une alerte
        comme vers le retour a la normale) n'est annonce que s'il dure DUREE_ALERTE secondes.
        """
        if bpm is None:
            return None
        maintenant = self.horloge()
        self.dernier_battement = maintenant
        self.pouls.append((maintenant, bpm))
        self.pouls = [(t, b) for t, b in self.pouls if maintenant - t <= INTERVALLE_TX]
        self.recents.append((maintenant, bpm))
        self.recents = [(t, b) for t, b in self.recents if maintenant - t <= FENETRE_ETAT]
        mediane = self.mediane()
        candidat = self.code(mediane)
        if candidat != self.candidat:
            self.candidat, self.candidat_depuis = candidat, maintenant
        if maintenant - self.candidat_depuis >= DUREE_ALERTE:
            self.etat_confirme = candidat
        if not self.connecte or self.etat_confirme is None:
            return None                # rien d'annonce tant qu'aucun etat n'a tenu 10 s
        confirme = self.etat_confirme
        periodique, evenement = self._peut_envoyer(maintenant, confirme)
        if not (periodique or evenement):
            return None
        # evenement ou alerte en cours : la mediane des 10 s, celle qui justifie le code annonce ;
        # periodique en situation normale : la moyenne depuis le dernier envoi (resume de la periode)
        if evenement or confirme in (1, 2):
            valeur = mediane
        else:
            valeur = sum(b for _, b in self.pouls) / len(self.pouls)
        return self._ordre(maintenant, valeur, confirme, periodique and not evenement)

    def seuils_recus(self, bas, haut):
        """Ligne DL de l'Arduino. La version n'avance que si les seuils changent vraiment,
        pour qu'un downlink renvoye par Vigie ne decale pas la numerotation."""
        if (bas, haut) != (self.bas, self.haut):
            self.bas, self.haut, self.version = bas, haut, self.version + 1
            tmp = self.chemin + ".tmp"
            with open(tmp, "w") as f:
                json.dump({"bas": bas, "haut": haut, "version": self.version}, f)
            os.replace(tmp, self.chemin)
        self.forcer = True             # le prochain envoi confirmera la version a Vigie

    def etat_arduino(self, ligne):
        # Pendant un join ou un envoi, l'Arduino ne lit plus l'ECG : ce silence n'est pas une absence
        # de battement. Le delai SANS_BATTEMENT repart de zero, sinon une fausse alerte electrodes
        # partirait juste apres le join (vu le 2 janvier : trame 02 00 00 00 03 40).
        if "JOIN" in ligne or "TX" in ligne:
            self.ecg_interrompu()
        if "JOIN ok" in ligne:
            self.connecte, self.forcer, self.demarrage = True, True, True
        elif "JOIN echec" in ligne or "TX ignore" in ligne:
            self.connecte = False

    def ecg_interrompu(self):
        """L'ECG reprend apres une coupure (join, envoi, reconnexion serie) : on laisse a la detection
        SANS_BATTEMENT secondes pour retrouver des battements avant de conclure aux electrodes."""
        self.dernier_battement = self.horloge()
        self.recents = []              # pas de mediane a cheval sur la coupure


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
    mon, sto, dif, radio = Moniteur(), Stockage(), Diffusion(MQTT_HOTE), Radio()
    ser = serial.Serial(PORT, 115200, timeout=1)
    vides = 0
    silence_jusqua = time.monotonic() + 15     # join au demarrage : l'Arduino se tait quelques secondes
    print(f"Enregistrement dans {BASE} (Ctrl+C pour arreter)")
    print(f"Seuils {radio.bas}-{radio.haut} bpm (version {radio.version}), envoi LoRa toutes les {INTERVALLE_TX // 60} min")
    while True:
        ligne = ser.readline().decode(errors="ignore").strip()
        if not ligne:
            vides += 1
            # pendant un envoi LoRa ou un join, l'Arduino ne lit plus l'ECG : ce n'est pas une panne
            # tant que le join TTN n'est pas fait, l'Arduino le retente et se tait : on patiente plus
            if vides >= (3 if radio.connecte else 15) and time.monotonic() > silence_jusqua:
                print("Aucune mesure depuis 3 s, reconnexion a l'Arduino...")
                ser.close(); time.sleep(1)
                ser = serial.Serial(PORT, 115200, timeout=1)
                vides = 0
                silence_jusqua = time.monotonic() + 15
                radio.ecg_interrompu()
            continue
        vides = 0
        if ligne.startswith("#"):
            print(f"Arduino {ligne}")
            radio.etat_arduino(ligne)
            if "TX debut" in ligne or "JOIN" in ligne:
                silence_jusqua = time.monotonic() + 15
            continue
        if ligne.startswith("DL,"):
            try:
                bas, haut = (int(x) for x in ligne[3:].split(",")[:2])
            except ValueError:
                continue
            radio.seuils_recus(bas, haut)
            print(f"Nouveaux seuils recus de TTN : {bas}-{haut} bpm (version {radio.version})")
            continue
        if not ligne.startswith("E,"):
            continue
        try:
            valeur = int(ligne[2:])
        except ValueError:
            continue
        maintenant = time.time()
        ordre = radio.verifier() if mon.n % FS == 0 else None    # une verification par seconde
        if ordre:
            ser.write((ordre + "\n").encode())
            silence_jusqua = time.monotonic() + 15
            print(f"{datetime.now():%H:%M:%S}  aucun battement depuis {SANS_BATTEMENT} s, envoi LoRa : {ordre}")
        sto.mesure(valeur, maintenant)
        dif.mesure(valeur, maintenant)
        for pos in mon.ajouter(valeur):
            t = maintenant - (mon.n - pos) / FS          # heure du battement
            bpm = mon.pouls()
            sto.battement(t, bpm)
            dif.battement(t, bpm)
            heure = datetime.fromtimestamp(t).strftime("%H:%M:%S")
            print(f"{heure}  pouls : {bpm:.0f} bpm" if bpm else f"{heure}  battement")
            ordre = radio.battement(bpm)
            if ordre:
                ser.write((ordre + "\n").encode())
                silence_jusqua = time.monotonic() + 15
                print(f"{heure}  envoi LoRa demande : {ordre}")


if __name__ == "__main__":
    main()
