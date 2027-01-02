#!/usr/bin/env python3
"""Contrôle de rétention, commun à tous les formats (trial, classique, voix off). Mesure le rythme réel de la vidéo.
Usage : python3 kit/controle_retention.py video.mp4 [--format court|exos|voixoff|masterclass] [--planche planche.png]
Code 0 et "verdict":"OK" si tout passe ; sinon la liste "a_corriger" dit quoi reprendre. Aucune IA, quelques secondes.
"""
import argparse, json, subprocess, sys
import numpy as np, cv2

A, B, FPS = 270, 480, 10
SEUILS = {   # premier changement fort au plus tard (s), plus long passage sans changement (s). Repère : la voix off du 13 décembre (26 000 vues) = 5,7 s au pire
    "court": (3.0, 3.4), "exos": (3.6, 5.0), "voixoff": (3.3, 6.0), "masterclass": (3.0, 5.0)}

def main():
    p = argparse.ArgumentParser(); p.add_argument("video"); p.add_argument("--format", default="court", choices=SEUILS); p.add_argument("--planche")
    a = p.parse_args()
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", a.video, "-map", "0:v:0", "-vf", f"fps={FPS},scale={A}:{B}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
    F = np.frombuffer(raw, np.uint8).reshape(-1, B, A, 3)
    if len(F) < 20: sys.exit("vidéo trop courte")
    dur = len(F) / FPS; pb = []
    G = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in F]
    hist = [cv2.normalize(cv2.calcHist([cv2.cvtColor(f, cv2.COLOR_BGR2HSV)], [0, 1, 2], None, [12, 6, 8], [0, 180, 0, 256, 0, 256]), None, 1, 0, cv2.NORM_L1) for f in F]
    diff = np.array([0.0] + [float(np.abs(G[i].astype(np.int16) - G[i - 1]).mean()) for i in range(1, len(G))])
    hd = np.array([0.0] + [cv2.compareHist(hist[i], hist[i - 1], cv2.HISTCMP_BHATTACHARYYA) for i in range(1, len(G))])
    base = np.array([np.median(diff[max(1, i - 8):i + 9]) for i in range(len(diff))])
    forts = []
    for i in range(1, len(diff)):     # coupe, arrivée d'une scène, zoom ou texte géant
        if (diff[i] > 14 and diff[i] > 1.7 * base[i]) or hd[i] > 0.42:
            if not forts or i / FPS - forts[-1] > 0.35: forts.append(round(i / FPS, 1))
    tmax, trou_max = SEUILS[a.format]
    fin = dur - 2.9                     # le CTA final n'est pas compté
    pts = [0.0] + [t for t in forts if t < fin] + [fin]
    trous = [(round(y - x, 1), x) for x, y in zip(pts, pts[1:])]
    pire, ou = max(trous)
    prem = next((t for t in forts if t > 0.3), None)
    if prem is None or prem > tmax: pb.append(f"premier changement de plan à {prem} s : il doit arriver avant {tmax} s")
    if pire > trou_max: pb.append(f"{pire} s sans changement à partir de {ou} s (maximum {trou_max} s) : ajouter une coupe, un autre rush ou une scène")
    lum = float(G[0].mean()); net = float(cv2.Laplacian(G[0], cv2.CV_32F).var())
    if lum < 28: pb.append(f"1re image trop sombre (luminosité {lum:.0f}) : commencer sur une image claire, rider visible")
    if net < (40 if a.format in ("court", "exos") else 15): pb.append("1re image floue ou vide : choisir un autre départ")
    mv = float(diff[1:11].mean())
    if mv < 3.0: pb.append("presque aucun mouvement dans la 1re seconde : démarrer en pleine action")
    if a.planche:
        ids = [int(min(len(F) - 1, t * FPS)) for t in [0, .5, 1, 2, 3] + list(np.arange(5, dur, 2))]
        V = [cv2.putText(F[i].copy(), f"{i / FPS:.1f}s", (8, 26), 0, .8, (0, 255, 255), 2) for i in ids]
        while len(V) % 5: V.append(np.zeros_like(F[0]))
        cv2.imwrite(a.planche, np.vstack([np.hstack(V[k:k + 5]) for k in range(0, len(V), 5)]))
    print(json.dumps({"verdict": "A CORRIGER" if pb else "OK", "duree": round(dur, 1), "changements": forts, "plus_long_sans_changement": pire,
                      "premier_changement": prem, "mouvement_1re_s": round(mv, 1), "luminosite_0s": round(lum), "a_corriger": pb}, ensure_ascii=False))
    sys.exit(1 if pb else 0)

if __name__ == "__main__": main()
