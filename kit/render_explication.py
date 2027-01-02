#!/usr/bin/env python3
"""2e story d'un quiz ou d'un vrai/faux : l'EXPLICATION, publiée juste après la question (demande d'Etienne du 2026-12-30).
Usage : python3 kit/render_explication.py spec.json sortie.mp4   -> sortie.mp4 (10 s, musique) + sortie_apercu.jpg
spec.json : {"clip", "clip_start", "music",
  "reponse": "10 min de sommeil",            # pastille du haut : « Réponse : ... » (VRAI / FAUX pour un vrai/faux), 24 caractères max
  "titre": "Assez pour te *réveiller*, trop court pour t'assommer",   # le pourquoi en une phrase, 12 mots max
  "points": ["...", "..."],                    # 2 ou 3 faits vérifiés (PubMed), 14 mots max chacun
  "action": "...",                             # ce que le rider fait, 16 mots max
  "source": "Brooks et Lack, 2006 · Sleep"}   # auteur, année, revue
*étoiles* = mot en couleur. Tout le texte est affiché en 2 s, puis reste fixe pour être lu. Le script refuse un texte trop long.
"""
import os, sys, json, subprocess
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import render_type1 as R
import finition
W, H, FPS, DUR = 1080, 1920, 30, 10.0
ACC, F, TEAL = R.ACCENT, R.F, (70, 222, 212)
S = finition.insecables(json.load(open(sys.argv[1]))); OUT = sys.argv[2]
X0, X1 = 80, 1000
ease = R.ease_out
tmpd = ImageDraw.Draw(Image.new("RGBA", (10, 10)))

def rich(d, text, font, x, y, maxw, lh, base=(255, 255, 255), acc=TEAL, center=False, stroke=0):
    sp = d.textlength(" ", font=font) + stroke
    for ln in R.wrap_rich(text, font, maxw, d):
        lw = sum(d.textlength(w, font=font) for w, _ in ln) + sp * (len(ln) - 1); cx = (W - lw) / 2 if center else x
        for w, a in ln:
            d.text((cx, y), w, font=font, fill=(acc if a else base) + (255,), stroke_width=stroke, stroke_fill=(10, 20, 22, 255)); cx += d.textlength(w, font=font) + sp
        y += lh
    return y
nl = lambda t, f, w: len(R.wrap_rich(t, f, w, tmpd))
FT, FP, FA, FS, FB = F("800", 62), F("600", 43), F("700", 44), F("600", 32), F("800", 50)
PW = X1 - X0 - 150
# mise en page verticale : zone sûre 260 -> 1620
hT = nl(S["titre"], FT, 880) * 78
hp = [nl(p, FP, PW) * 58 + 52 for p in S["points"]]
hA = 58 + nl(S["action"], FA, X1 - X0 - 90) * 60 + 56
total = 92 + 44 + hT + 40 + sum(hp) + 22 * len(hp) + 14 + hA + 28 + 44
if total > 1360: sys.exit(f"texte trop long ({int(total)} px pour 1360) : raccourcis titre, points ou action")
y = 260 + (1360 - total) / 2
L = []   # (calque, apparition)
def add(fn, t0): L.append((R.layer(fn), t0))
def pill(im, y=y):
    d = ImageDraw.Draw(im); lab = "Réponse : " + S["reponse"]; tw = d.textlength(lab, font=FB); x = W / 2 - tw / 2 - 44
    d.rounded_rectangle((x, y, x + tw + 88, y + 92), radius=46, fill=ACC + (255,)); d.text((x + 44, y + 11), lab, font=FB, fill=(255, 255, 255, 255))
if tmpd.textlength("Réponse : " + S["reponse"], font=FB) > 900: sys.exit("reponse trop longue pour la pastille")
add(pill, 0.0); y += 92 + 44
add(lambda im, y=y: rich(ImageDraw.Draw(im), S["titre"], FT, 0, y, 880, 78, center=True, stroke=4), 0.15); y += hT + 40
for i, p in enumerate(S["points"]):
    def card(im, y=y, p=p, h=hp[i], i=i):
        d = ImageDraw.Draw(im); d.rounded_rectangle((X0, y, X1, y + h), radius=30, fill=(12, 22, 25, 225), outline=(255, 255, 255, 70), width=2)
        cy = y + h / 2; d.ellipse((X0 + 28, cy - 32, X0 + 92, cy + 32), fill=ACC + (255,)); n = str(i + 1); f = F("800", 40); tw = d.textlength(n, font=f)
        d.text((X0 + 60 - tw / 2, cy - 30), n, font=f, fill=(255, 255, 255, 255)); rich(d, p, FP, X0 + 120, y + 24, PW, 58)
    add(card, 0.55 + 0.35 * i); y += hp[i] + 22
y += 14
def action(im, y=y):
    d = ImageDraw.Draw(im); d.rounded_rectangle((X0, y, X1, y + hA), radius=30, fill=(255, 255, 255, 245))
    d.text((X0 + 45, y + 24), "POUR TOI, RIDER", font=F("800", 34), fill=ACC + (255,)); rich(d, S["action"], FA, X0 + 45, y + 76, X1 - X0 - 90, 60, base=(14, 34, 36), acc=ACC)
add(action, 0.65 + 0.35 * len(S["points"])); y += hA + 28
def src(im, y=y):
    d = ImageDraw.Draw(im); t = "Source : " + S["source"]; tw = d.textlength(t, font=FS); d.text(((W - tw) / 2, y), t, font=FS, fill=(235, 242, 242, 255), stroke_width=2, stroke_fill=(10, 20, 22, 255))
add(src, 0.8 + 0.35 * len(S["points"]))
END = max(t for _, t in L) + 0.35

def overlay(t):
    fr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for im, t0 in L:
        k = 1.0 if t0 == 0 else ease((t - t0) / 0.3)
        if k <= 0.01: continue
        if k < 1: im = im.copy(); im.putalpha(im.split()[3].point(lambda v: int(v * k)))
        dy = int((1 - k) * 40)
        fr.alpha_composite(im.crop((0, 0, W, H - dy)), (0, dy)) if dy else fr.alpha_composite(im)
    return fr

def main():
    tmp = OUT + ".tmp"; os.makedirs(tmp, exist_ok=True); full = overlay(99)
    rd = subprocess.Popen(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-ss", str(S.get("clip_start", 0)), "-i", S["clip"], "-t", str(DUR),
        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},gblur=sigma=7", "-an", "-f", "rawvideo", "-pix_fmt", "rgba", "-"], stdout=subprocess.PIPE)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", f"{tmp}/muet.mp4"], stdin=subprocess.PIPE)
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 125)); last = None
    for i in range(int(DUR * FPS)):
        b = rd.stdout.read(W * H * 4)
        if len(b) == W * H * 4: last = b
        fr = Image.frombytes("RGBA", (W, H), last); fr.alpha_composite(dark); t = i / FPS
        fr.alpha_composite(full if t >= END else overlay(t)); p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait(); rd.stdout.close(); rd.wait()
    finition.finish(f"{tmp}/muet.mp4", OUT, DUR, os.path.join(HERE, S.get("music", "musiques/tension_5.mp3")), None, 0, [(0.15, os.path.join(HERE, "sons", "whoosh.ogg"), -10)])
    os.remove(f"{tmp}/muet.mp4"); os.rmdir(tmp); finition.limite(OUT); ap = os.path.splitext(OUT)[0] + "_apercu.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "4", "-i", OUT, "-frames:v", "1", "-q:v", "3", ap], check=True)
    print(json.dumps({"video": OUT, "apercu": ap, "dur": DUR, "hauteur": int(total)}))
if __name__ == "__main__": main()
