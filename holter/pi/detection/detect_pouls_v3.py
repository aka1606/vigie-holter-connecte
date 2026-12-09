import sys, glob, os
import numpy as np
from scipy.signal import butter, lfilter, find_peaks

FS = 360  # Hz, cadence du simulateur et de l'Arduino


def detecter_battements(ecg):
    """Renvoie les indices des battements (methode de Pan-Tompkins)."""
    ecg = np.asarray(ecg, dtype=float)

    # 1. Filtre passe-bande 5-15 Hz : on garde le QRS
    b, a = butter(2, [5, 15], btype="band", fs=FS)
    filtre = lfilter(b, a, ecg - ecg[0])

    # 2. Derivee : fait ressortir les pentes raides du QRS
    derivee = np.diff(filtre, prepend=filtre[0])

    # 3. Carre puis lissage sur 150 ms
    n = int(0.150 * FS)
    mwi = np.convolve(derivee ** 2, np.ones(n) / n)[: len(ecg)]

    # 4. Seuils de depart, appris sur les 2 premieres secondes : mediane des
    #    3 plus grands pics (une grosse extrasystole ne fausse pas tout)
    debut = mwi[: 2 * FS]
    pics, _ = find_peaks(debut, distance=int(0.2 * FS))
    hauts = np.sort(debut[pics])[::-1][:3] if len(pics) else np.array([debut.max()])
    spki, npki = float(np.median(hauts)), 0.5 * debut.mean()
    seuil = npki + 0.25 * (spki - npki)

    battements = []                   # positions des battements dans l'ECG
    dernier = None                    # indice du dernier battement (dans mwi)
    pente_der = force_der = None      # pente et energie du dernier battement
    rr = []                           # 8 derniers intervalles R-R
    ignores = []                      # pics sous le seuil depuis le dernier battement

    def position(p):
        # point le plus eloigne de la ligne de base, vers le haut ou vers le bas
        g = max(0, p - int(0.25 * FS))
        f = ecg[g : p + 1]
        return g + int(np.argmax(np.abs(f - np.median(f))))

    def accepter(p, coef, remplacer=False):
        nonlocal dernier, pente_der, force_der, spki
        if remplacer:
            battements[-1] = position(p)
            if rr:
                rr[-1] += p - dernier
        else:
            if dernier is not None:
                rr.append(p - dernier)
                del rr[:-8]
            battements.append(position(p))
        dernier = p
        pente_der = np.abs(derivee[max(0, p - n) : p + 1]).max()
        force_der = mwi[p]
        spki = coef * mwi[p] + (1 - coef) * spki

    candidats, _ = find_peaks(mwi, distance=int(0.2 * FS))
    for p in candidats:
        # 5. Recherche arriere : trop longtemps sans battement, on reprend
        #    le meilleur pic ignore avec un seuil divise par deux
        if dernier is not None:
            rr_moy = np.mean(rr) if rr else FS
            if p - dernier > 1.66 * rr_moy:
                ok = [s for s in ignores if s - dernier > 0.36 * FS and mwi[s] > seuil / 2]
                if ok:
                    accepter(max(ok, key=lambda s: mwi[s]), 0.25)
                    seuil = npki + 0.25 * (spki - npki)
                ignores = [s for s in ignores if s > dernier]

        pente = np.abs(derivee[max(0, p - n) : p + 1]).max()
        if mwi[p] > seuil and (dernier is None or p - dernier > 0.2 * FS):
            proche = dernier is not None and p - dernier < 0.36 * FS
            if proche and pente < 0.5 * pente_der:
                # 6. Onde T : juste apres un battement, pente deux fois plus faible
                npki = 0.125 * mwi[p] + 0.875 * npki
            elif proche and mwi[p] > 3 * force_der:
                # 7. Onde P : le pic precedent etait trop faible, c'est celui-ci le QRS
                accepter(p, 0.125, remplacer=True)
                ignores = []
            else:
                accepter(p, 0.125)
                ignores = []
        else:
            npki = 0.125 * mwi[p] + 0.875 * npki
            ignores.append(p)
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


if __name__ == "__main__":
    cible = sys.argv[1]
    if os.path.isdir(cible):
        for f in sorted(glob.glob(os.path.join(cible, "*.csv"))):
            analyser(f, tracer=False)
    else:
        analyser(cible, tracer=True)
