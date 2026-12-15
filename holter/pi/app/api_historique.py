"""Petite API web qui lit l'historique dans SQLite pour Node-RED.

GET /historique?minutes=10                                   -> 10 dernieres minutes
GET /historique?debut=2026-11-11T10:00&fin=2026-11-11T10:30  -> periode precise
Reponse JSON : ecg [[t_ms, valeur], ...], pouls [[t_ms, bpm], ...], resume.
"""
import json, math, os, sqlite3, time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import numpy as np

BASE = os.environ.get("HOLTER_DB", os.path.expanduser("~/holter/holter.db"))
HOTE, PORT = os.environ.get("API_HOTE", "127.0.0.1"), 8081
MAX_POINTS = 4000      # au-dela, on resume l'ECG (min et max par tranche : les pics restent visibles)


def lire_date(texte):
    texte = texte.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(texte, fmt).timestamp()
        except ValueError:
            pass
    raise ValueError(f"date illisible : {texte}")


def historique(debut, fin):
    db = sqlite3.connect(f"file:{BASE}?mode=ro", uri=True)
    blocs = db.execute("SELECT t, valeurs FROM ecg WHERE t >= ? AND t < ? ORDER BY t",
                       (debut, fin)).fetchall()
    pouls = db.execute("SELECT t, bpm FROM pouls WHERE t >= ? AND t < ? AND bpm IS NOT NULL ORDER BY t",
                       (debut, fin)).fetchall()
    db.close()

    t_list, v_list = [], []
    for t, valeurs in blocs:
        v = np.frombuffer(valeurs, dtype=np.uint16)
        t_list.append(t + np.arange(len(v)) / 360.0)
        v_list.append(v)
    ecg = []
    if v_list:
        t_all, v_all = np.concatenate(t_list), np.concatenate(v_list).astype(int)
        pas = max(1, math.ceil(len(v_all) / MAX_POINTS * 2))
        if pas == 1:
            ecg = [[round(t * 1000), int(v)] for t, v in zip(t_all, v_all)]
        else:
            for i in range(0, len(v_all), pas):
                tv, vv = t_all[i:i + pas], v_all[i:i + pas]
                a, b = int(np.argmin(vv)), int(np.argmax(vv))
                for k in sorted({a, b}):
                    ecg.append([round(tv[k] * 1000), int(vv[k])])

    bpm = [b for _, b in pouls]
    resume = {
        "debut": datetime.fromtimestamp(debut).strftime("%d/%m %H:%M:%S"),
        "fin": datetime.fromtimestamp(fin).strftime("%d/%m %H:%M:%S"),
        "secondes_ecg": round(sum(len(v) for v in v_list) / 360),
        "battements": len(bpm),
        "pouls_moyen": round(float(np.mean(bpm))) if bpm else None,
        "pouls_min": round(min(bpm)) if bpm else None,
        "pouls_max": round(max(bpm)) if bpm else None,
    }
    return {"ecg": ecg, "pouls": [[round(t * 1000), round(b)] for t, b in pouls], "resume": resume}


class Gestionnaire(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path != "/historique":
            self.send_error(404)
            return
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if "minutes" in q:
                fin = time.time()
                debut = fin - 60 * float(q["minutes"])
            else:
                debut, fin = lire_date(q["debut"]), lire_date(q["fin"])
            if fin <= debut:
                raise ValueError("la fin doit etre apres le debut")
            corps, code = historique(debut, fin), 200
        except (KeyError, ValueError) as e:
            corps, code = {"erreur": str(e)}, 400
        donnees = json.dumps(corps).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(donnees)))
        self.end_headers()
        self.wfile.write(donnees)

    def log_message(self, *args):
        pass  # pas de ligne a chaque requete


if __name__ == "__main__":
    print(f"API historique sur http://{HOTE}:{PORT}/historique (Ctrl+C pour arreter)")
    ThreadingHTTPServer((HOTE, PORT), Gestionnaire).serve_forever()
