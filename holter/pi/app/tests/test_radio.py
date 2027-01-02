"""Tests de la decision d'envoi LoRa (classe Radio), sans Arduino ni MQTT."""
import os, sys, types

# service_holter importe paho-mqtt et la detection (numpy, scipy) : inutiles ici
sys.modules.setdefault("paho", types.ModuleType("paho"))
sys.modules.setdefault("paho.mqtt", types.ModuleType("paho.mqtt"))
sys.modules.setdefault("paho.mqtt.client", types.ModuleType("paho.mqtt.client"))
sys.modules.setdefault("detect_pouls_v3", types.SimpleNamespace(FS=360))
sys.modules.setdefault("pouls_live", types.SimpleNamespace(Moniteur=object, PORT=""))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import service_holter as sh


class Horloge:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def radio(tmp_path, bas=35, haut=145):
    h = Horloge()
    r = sh.Radio(chemin=str(tmp_path / "seuils.json"), horloge=h)
    r.bas, r.haut = bas, haut
    return r, h


def jouer(r, h, pouls, pas=0.5):
    """Envoie une suite de pouls, un battement toutes les `pas` secondes ; renvoie les ordres TX."""
    ordres = []
    for bpm in pouls:
        h.t += pas
        o = r.battement(bpm)
        if o:
            ordres.append((h.t, o))
    return ordres


def test_rien_avant_10_s_de_mesure(tmp_path):
    r, h = radio(tmp_path)
    assert jouer(r, h, [80] * 18) == []          # 9 s
    assert jouer(r, h, [80] * 4)[0][1] == "TX,80,0,1"


def test_battement_isole_ne_change_pas_l_etat(tmp_path):
    r, h = radio(tmp_path)
    jouer(r, h, [80] * 30)                        # etat normal confirme et annonce
    h.t += 120
    # un pic a 190 au milieu d'un rythme normal : pas d'alerte
    assert jouer(r, h, [80, 82, 190, 79, 81] * 8) == []


def test_fc_haute_confirmee_sur_la_mediane(tmp_path):
    r, h = radio(tmp_path)
    jouer(r, h, [80] * 30)
    h.t += 120
    # rythme irregulier mais majoritairement au-dessus de 145 : alerte apres 10 s
    ordres = jouer(r, h, [160, 175, 140, 180, 170] * 8)
    assert len(ordres) == 1
    bpm, code, _ = ordres[0][1][3:].split(",")
    assert code == "2" and int(bpm) > 145         # la valeur envoyee justifie le code


def test_pas_de_retour_a_la_normale_sur_un_battement(tmp_path):
    r, h = radio(tmp_path)
    jouer(r, h, [80] * 30)
    h.t += 120
    jouer(r, h, [170] * 30)                       # alerte annoncee
    h.t += 120
    assert jouer(r, h, [170, 170, 120, 170, 170] * 4) == []
    # le retour a la normale doit lui aussi durer 10 s
    ordres = jouer(r, h, [90] * 40)
    assert [o.split(",")[2] for _, o in ordres] == ["0"]


def test_seuils_persistes_et_version(tmp_path):
    r, h = radio(tmp_path)
    r.seuils_recus(50, 180)
    r2 = sh.Radio(chemin=str(tmp_path / "seuils.json"), horloge=h)
    assert (r2.bas, r2.haut, r2.version) == (50, 180, 2)
    r.seuils_recus(50, 180)                       # downlink renvoye : la version n'avance pas
    assert r.version == 2
