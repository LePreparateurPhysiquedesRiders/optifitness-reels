#!/usr/bin/env python3
"""Musique de secours des vidéos automatiques (règle d'Etienne du 2026-12-27 : « à utiliser seulement si nécessaire »).
La musique prévue dans le spec est TOUJOURS gardée si elle est assez longue. Si elle est plus courte que la vidéo (elle tournerait en boucle),
on prend un des 15 morceaux maison (~75 s) de la branche boite-a-outils, choisi selon le sujet. Au moindre problème, la musique prévue est gardée."""
import datetime, json, os, subprocess, sys, tempfile, urllib.request
RAW = "https://raw.githubusercontent.com/LePreparateurPhysiquedesRiders/optifitness-reels/boite-a-outils/"


def duree(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True, check=True).stdout.strip())


def installe():
    K = os.path.expanduser("~/opti")
    if os.path.exists(f"{K}/musique.py") and os.path.exists(f"{K}/musiques/catalogue.json"): return f"{K}/musique.py"
    D = os.path.join(tempfile.gettempdir(), "musiques_maison"); os.makedirs(f"{D}/musiques", exist_ok=True)
    def prend(f):
        if not os.path.exists(f"{D}/{f}"):
            with urllib.request.urlopen(RAW + f, timeout=60) as r: b = r.read()
            open(f"{D}/{f}", "wb").write(b)
    prend("musique.py"); prend("musiques/catalogue.json")
    for c in json.load(open(f"{D}/musiques/catalogue.json")): prend("musiques/" + c["fichier"])
    return f"{D}/musique.py"


def choisir(musique, dur, contexte="", fmt="voix_off"):
    try:
        if duree(musique) >= dur - 0.3: return musique
        out = tempfile.mktemp(suffix="_musique.wav"); rang = 1 + datetime.date.today().toordinal() % 3   # varie d'un jour à l'autre
        r = subprocess.run([sys.executable, installe(), "choisir", contexte or "ski", "--format", fmt, "--dur", f"{dur:.2f}", "--rang", str(rang), "-o", out], capture_output=True, text=True)
        if r.returncode or not os.path.exists(out): raise RuntimeError(r.stderr.strip()[-200:])
        print("Musique maison utilisée (morceau prévu trop court) :", json.loads(r.stdout)["morceau"], file=sys.stderr); return out
    except Exception as e:
        print(f"Musique prévue gardée ({str(e)[:160]})", file=sys.stderr); return musique
