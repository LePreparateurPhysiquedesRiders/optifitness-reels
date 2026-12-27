#!/usr/bin/env python3
"""Musiques Opti' FITNESS (créées avec ACE-Step 1.5, sans voix) : choisit un morceau selon le contexte et en extrait le bon passage.
  musique.py liste
  musique.py choisir "réception de backflip, blessure genou" --format voix_off --dur 32 -o musique.wav [--eviter 02,08] [--id 05] [--rang 2]
Formats : court, trick, exos, voix_off, facecam. --eviter : morceaux des derniers montages. --rang 2 : deuxième choix, pour proposer une variante.
Le passage démarre sur un temps fort, garde l'énergie dès les 3 premières secondes, et finit en fondu."""
import argparse, datetime, json, os, re, sys, unicodedata
import numpy as np

H = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(H, "musiques"); C = json.load(open(f"{D}/catalogue.json"))


def mots(t): return [w for w in re.findall(r"[a-z0-9]+", unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode()) if len(w) > 2]


def classe(ctx, fmt, eviter):
    W = mots(ctx); j = datetime.date.today().toordinal(); R = []
    for i, c in enumerate(C):
        if c["id"] in eviter: continue
        M = c["mots"].split(); n = sum(any(w == m or (min(len(w), len(m)) >= 4 and w[:5] == m[:5]) for m in M) for w in set(W))
        R.append((-(2 * n + (2 if fmt in c["formats"] else 0)), (i + j) % len(C), c))   # à égalité, l'ordre change chaque jour
    return [r[2] for r in sorted(R, key=lambda r: r[:2])]


def extrait(c, dur, out, fmt):
    import librosa, soundfile as sf, tempfile, subprocess
    t = tempfile.mktemp(suffix=".wav"); subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{D}/{c['fichier']}", "-ar", "48000", t], check=True)
    x, sr = sf.read(t); os.remove(t); T = len(x) / sr
    if dur > T: sys.exit(f"Morceau trop court ({T:.0f} s) pour {dur:.0f} s : ne pas boucler, générer plus long avec acestep.sh")
    m = librosa.resample(x.mean(1), orig_sr=sr, target_sr=22050)
    o = librosa.onset.onset_strength(y=m, sr=22050); _, b = librosa.beat.beat_track(onset_envelope=o, sr=22050, start_bpm=c["bpm"], tightness=300, trim=False)
    bt = librosa.frames_to_time(b, sr=22050); rms = np.array([np.sqrt((m[int(a * 22050):int((a + 1) * 22050)] ** 2).mean()) for a in np.arange(0, T - 1, .5)])
    E = lambda a, n: float(rms[int(a * 2):max(int(a * 2) + 1, int((a + n) * 2))].mean())
    cand = [(k, a) for k, a in enumerate(bt) if a + dur <= T] or [(0, 0.0)]
    k = o[b] / (o.max() + 1e-9) if len(b) else np.ones(1)
    def note(q):
        i, a = q; avant = E(max(0, a - 2), 2) if a > 2 else E(a, 3)
        return E(a, min(dur, 3)) / rms.max() + .5 * E(a, dur) / rms.max() + .4 * float(k[i]) + (.6 * max(0, E(a, 2) - avant) / rms.max() if fmt in ("court", "trick", "exos") else 0)
    a = max(cand, key=note)[1]; i = max(0, int((a - .03) * sr)); y = x[i:i + int(dur * sr)].copy()
    n = int(.025 * sr); y[:n] *= np.linspace(0, 1, n)[:, None]; n = int(min(1.2, dur / 6) * sr); y[-n:] *= np.linspace(1, 0, n)[:, None] ** 1.5
    sf.write(out, y, sr, subtype="PCM_24"); return round(a, 2), [round(float(z - a), 2) for z in bt if a <= z < a + dur]


p = argparse.ArgumentParser(); s = p.add_subparsers(dest="c", required=True); s.add_parser("liste")
q = s.add_parser("choisir"); q.add_argument("contexte"); q.add_argument("--format", default="voix_off", choices=["court", "trick", "exos", "voix_off", "facecam"]); q.add_argument("--dur", type=float, default=30)
q.add_argument("--eviter", default=""); q.add_argument("--id"); q.add_argument("--rang", type=int, default=1); q.add_argument("-o", "--output", default="musique.wav")
a = p.parse_args()
if a.c == "liste":
    for c in C: print(c["id"], c["fichier"], f"{c['bpm']} bpm", "/".join(c["formats"]))
else:
    R = [c for c in C if c["id"] == a.id] if a.id else classe(a.contexte, a.format, a.eviter.split(","))
    if not R: sys.exit("Aucun morceau")
    c = R[min(a.rang, len(R)) - 1]; d, bt = extrait(c, a.dur, a.output, a.format)
    print(json.dumps({"fichier": a.output, "morceau": c["fichier"], "bpm": c["bpm"], "debut_dans_le_morceau_s": d, "temps_forts_s": "tempo flou : caler les coupes à l'image" if c.get("flou") else bt[::4], "suivants": [z["id"] for z in R[:4]]}, ensure_ascii=False))
