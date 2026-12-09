import sys, glob, os
import numpy as np
from scipy.signal import butter, lfilter, find_peaks

FS = 360  # Hz, cadence du simulateur et de l'Arduino


def detecter_battements(ecg):
    """Renvoie les indices des battements (Pan-Tompkins simplifie)."""
    ecg = np.asarray(ecg, dtype=float)

    # 1. Filtre passe-bande 5-15 Hz : on garde le QRS
    b, a = butter(2, [5, 15], btype="band", fs=FS)
    filtre = lfilter(b, a, ecg - ecg[0])

    # 2. Derivee puis carre : fait ressortir les pentes raides du QRS
    derivee = np.diff(filtre, prepend=filtre[0])
    carre = derivee ** 2

    # 3. Lissage sur 150 ms
    n = int(0.150 * FS)
    mwi = np.convolve(carre, np.ones(n) / n)[: len(carre)]

    # 4. Seuil adaptatif, initialise sur les 2 premieres secondes
    debut = mwi[: 2 * FS]
    spki, npki = 0.25 * debut.max(), 0.5 * debut.mean()
    seuil = npki + 0.25 * (spki - npki)

    candidats, _ = find_peaks(mwi, distance=int(0.2 * FS))
    battements, dernier, pente_prec = [], -FS, None
    for p in candidats:
        pente = np.abs(derivee[max(0, p - n) : p + 1]).max()
        if mwi[p] > seuil and p - dernier > 0.2 * FS:
            # Regle de l'onde T : moins de 360 ms apres le battement precedent,
            # une pente deux fois plus faible = onde T, pas un battement
            onde_t = (pente_prec is not None and p - dernier < 0.36 * FS
                      and pente < 0.5 * pente_prec)
            if not onde_t:
                # Position du battement : le point le plus eloigne de la ligne
                # de base, vers le haut ou vers le bas (QRS positif ou negatif)
                g = max(0, p - int(0.25 * FS))
                fenetre = ecg[g : p + 1]
                battements.append(g + int(np.argmax(np.abs(fenetre - np.median(fenetre)))))
                dernier, pente_prec = p, pente
                spki = 0.125 * mwi[p] + 0.875 * spki
            else:
                npki = 0.125 * mwi[p] + 0.875 * npki
        else:
            npki = 0.125 * mwi[p] + 0.875 * npki
        seuil = npki + 0.25 * (spki - npki)
    return np.unique(battements)


def analyser(chemin, tracer):
    ecg = np.loadtxt(chemin)
    r = detecter_battements(ecg)
    bpm = 60 / (np.diff(r) / FS)          # pouls a chaque battement
    nom = os.path.basename(chemin)
    if len(bpm) == 0:
        print(f"{nom} : aucun battement")
        return
    moyen = bpm.mean()
    print(f"{nom} : {len(r)} battements, pouls moyen {moyen:.0f} bpm "
          f"(min {bpm.min():.0f}, max {bpm.max():.0f})")
    if tracer:
        import matplotlib.pyplot as plt
        t = np.arange(len(ecg)) / FS
        plt.figure(figsize=(12, 4))
        plt.plot(t, ecg, lw=0.8)
        plt.plot(r / FS, ecg[r], "rx", markersize=10)
        plt.title(f"{nom} : {len(r)} battements, {moyen:.0f} bpm")
        plt.xlabel("temps (s)")
        plt.tight_layout()
        plt.show()


cible = sys.argv[1]
if os.path.isdir(cible):
    for f in sorted(glob.glob(os.path.join(cible, "*.csv"))):
        analyser(f, tracer=False)
else:
    analyser(cible, tracer=True)
