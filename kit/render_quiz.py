#!/usr/bin/env python3
"""Format « Quiz » Opti' FITNESS : question + 3 réponses + compte à rebours + réponse + explication + CTA, sur un rush.
Usage : python3 kit/render_quiz.py spec.json sortie.mp4
Produit sortie.mp4 (musique, tic-tac, son de révélation, voix CTA, couverture intégrée) et sortie_cover.jpg.
spec.json : {"clip", "clip_start", "question", "options": ["...", "...", "..."], "answer": 0-2, "explication",
             "commentaire": "Ta réponse en commentaire", "cover": "texte de couverture", "music": "musiques/tension_5.mp3"}   (mots entre *étoiles* = couleur #009691)
VERSION STORY (depuis le 2026-12-25, seule version encore utilisée) : ajouter "story": true -> vidéo de 5,5 s sans CTA ni voix : question, 3 réponses, compte à rebours, bonne réponse.
  "vraifaux": true (avec "story": true) -> format VRAI OU FAUX : "question" = une affirmation (12 mots max), "answer" 0 = Vrai, 1 = Faux, pas de champ "options".
  Depuis le 2026-12-30, chaque quiz ou vrai/faux est suivi d'une 2e story qui explique : kit/render_explication.py.
  Question de 12 mots maximum, réponses de 3 ou 4 mots maximum (lisible en 3 s). "relance" (facultatif) : pastille finale, par défaut « Pourquoi ? Story suivante ».
L'étude scientifique ne s'affiche pas : elle va dans la description.
"""
import os, sys, json, subprocess
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import render_type1 as R
import finition

W, H, FPS = 1080, 1920, 30
ACC = R.ACCENT; F = R.F
S = finition.insecables(json.load(open(sys.argv[1]))); OUT = sys.argv[2]
VF = bool(S.get("vraifaux"))
if VF: S["options"] = ["VRAI", "FAUX"]
SHIFT = 0 if S.get("story") else -40
T = dict(title_out=1.9, opts=(0.9, 1.3, 1.7), cd0=2.0, step=0.9, reveal=4.75, opts_out=7.0, expl=7.2, cta=10.1, end=12.6)
STORY = bool(S.get("story"))
if STORY: T = dict(title_out=-9, opts=(0.30, 0.42, 0.54), cd0=0.9, step=1.0, reveal=3.9, opts_out=99, expl=99, cta=99, end=5.5)
DUR = T["end"]
ease, back = R.ease_out, R.ease_out_back
clamp = lambda x, a=0, b=1: max(a, min(b, x))

def shifted(im): return im.transform((W, H), Image.AFFINE, (1, 0, -SHIFT, 0, 1, 0))
TITLE = shifted(R.layer(lambda im: R.draw_rich_block(im, "Rideur, Rideuse ?", F("800", 80), 330, 820, 6, base=ACC)))
QUEST = shifted(R.layer(lambda im: R.draw_rich_block(im, S["question"], F("800", 78 if STORY else 64), (610 if VF else 560) if STORY else 600, 880 if STORY else 820, 5)))
EXPL = shifted(R.layer(lambda im: R.draw_rich_block(im, S.get("explication", " "), F("700", 54), 1010, 820, 4, lh=1.22)))
OX0, OW, OH, OY = (140 if S.get("story") else 100), 800, 120, [830, 974, 1118]
if VF: OH, OY = 150, [870, 1050]; T["opts"] = (0.30, 0.42)
FONT_O = F("800", 64) if VF else F("700", 50); FONT_L = F("800", 46)

def option(i, state, a=1.0):
    """state : 'base' | 'good' | 'dim'"""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x0, y0 = OX0 + SHIFT, OY[i]; x1, y1 = x0 + OW, y0 + OH
    if state == "good":
        d.rounded_rectangle((x0, y0, x1, y1), radius=26, fill=ACC + (240,), outline=(255, 255, 255, 255), width=5)
    else:
        d.rounded_rectangle((x0, y0, x1, y1), radius=26, fill=(12, 20, 22, 190), outline=(255, 255, 255, 255), width=4)
    cx, cy, r = x0 + 62, y0 + OH / 2, 36
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 255))
    L = ("VF" if VF else "ABC")[i]; tw = d.textlength(L, font=FONT_L)
    d.text((cx - tw / 2, cy - 33), L, font=FONT_L, fill=(12, 30, 32, 255))
    d.text((x0 + 122, cy - (46 if VF else 36)), S["options"][i], font=FONT_O, fill=(255, 255, 255, 255))
    if state == "good":
        kx, ky = x1 - 70, cy; d.ellipse((kx - 32, ky - 32, kx + 32, ky + 32), fill=(255, 255, 255, 255))
        d.line([(kx - 15, ky + 1), (kx - 4, ky + 13), (kx + 17, ky - 12)], fill=ACC + (255,), width=8, joint="curve")
    if state == "dim": a *= 0.38
    if a < 1:
        al = im.split()[3].point(lambda v: int(v * a)); im.putalpha(al)
    return im

def vf_pill():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = F("800", 50); lab = "VRAI OU FAUX ?"; tw = d.textlength(lab, font=f)
    x0 = W / 2 - tw / 2 - 44; d.rounded_rectangle((x0, 285, x0 + tw + 88, 377), radius=46, fill=ACC + (255,)); d.text((x0 + 44, 296), lab, font=f, fill=(255, 255, 255, 255)); return im
VFP = vf_pill() if VF else None
if VF and len(R.wrap_rich(S["question"], F("800", 78), 880, ImageDraw.Draw(Image.new("RGBA", (9, 9))))) > 3: sys.exit("affirmation trop longue : 3 lignes maximum, raccourcis-la")

def countdown(n, u):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    cx, cy, r = W / 2 + SHIFT, 1335, 60
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(12, 20, 22, 220))
    d.arc((cx - r, cy - r, cx + r, cy + r), start=-90, end=-90 + 360 * (1 - u), fill=ACC + (255,), width=10)
    f = F("800", 76); tw = d.textlength(str(n), font=f)
    d.text((cx - tw / 2, cy - 54), str(n), font=f, fill=(255, 255, 255, 255))
    if STORY: return im
    # invitation à commenter
    lab = S.get("commentaire", "Ta réponse en commentaire"); f2 = F("700", 40); tw = d.textlength(lab, font=f2)
    x0 = cx - tw / 2 - 30; y0 = 1440
    d.rounded_rectangle((x0, y0, x0 + tw + 60 + 40, y0 + 70), radius=35, fill=(255, 255, 255, 235))
    d.text((x0 + 30, y0 + 11), lab, font=f2, fill=(12, 40, 40, 255))
    ax = x0 + tw + 52; ay = y0 + 35   # flèche vers le bas
    d.polygon([(ax - 13, ay - 6), (ax + 13, ay - 6), (ax, ay + 12)], fill=ACC + (255,))
    d.rectangle((ax - 4, ay - 20, ax + 4, ay - 4), fill=ACC + (255,))
    return im

def relance_layer():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = F("700", 46); lab = S.get("relance", "Pourquoi ? Story suivante"); tw = d.textlength(lab, font=f)
    x0 = W / 2 + SHIFT - tw / 2 - 40; d.rounded_rectangle((x0, 1300, x0 + tw + 80, 1390), radius=45, fill=(255, 255, 255, 240)); d.text((x0 + 40, 1312), lab, font=f, fill=(12, 40, 40, 255)); return im
RELANCE = relance_layer() if STORY else None
AV = R.circle_avatar(os.path.join(HERE, "avatar.jpg"), 230); CUR = R.cursor_img(1.3); BTN = F("700", 46)
def cta(fr, t):
    d = ImageDraw.Draw(fr); click = 1.15
    avx, avy = 190, 860; bx, by, bw, bh = 470, 935, 330, 96
    k = back(t / 0.4); sz = max(1, int(AV.width * k))
    fr.alpha_composite(AV.resize((sz, sz), Image.LANCZOS), (int(avx + (AV.width - sz) / 2), int(avy + (AV.height - sz) / 2)))
    kb = ease((t - 0.2) / 0.35)
    if kb > 0:
        done = t >= click; press = 0.92 if click <= t < click + 0.12 else 1.0
        ww, hh = bw * press, bh * press; x0 = bx + (bw - ww) / 2 + (1 - kb) * 60; y0 = by + (bh - hh) / 2
        d.rounded_rectangle((x0 + 4, y0 + 8, x0 + ww + 4, y0 + hh + 8), radius=hh / 2, fill=(0, 0, 0, int(90 * kb)))
        d.rounded_rectangle((x0, y0, x0 + ww, y0 + hh), radius=hh / 2, fill=(235, 240, 240, int(255 * kb)) if done else ACC + (int(255 * kb),))
        lab = "Abonné" if done else "S'abonner"; tw = d.textlength(lab, font=BTN)
        d.text((x0 + (ww - tw) / 2, y0 + hh / 2 - 31), lab, font=BTN, fill=(20, 30, 32, int(255 * kb)) if done else (255, 255, 255, int(255 * kb)))
    km = ease((t - 0.35) / 0.8)
    if t >= 0.35:
        sx, sy = 980, 1350; tx, ty = bx + bw * 0.62, by + bh * 0.55
        c = CUR if not (click <= t < click + 0.12) else CUR.resize((int(CUR.width * 0.85),) * 2)
        fr.alpha_composite(c, (int(sx + (tx - sx) * km), int(sy + (ty - sy) * km)))

def overlay(t):
    fr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if 0.07 <= t < T["title_out"] + 0.25:
        if t < 0.32: u = (t - 0.07) / 0.25; s, a = 0.5 + 0.5 * back(u), min(1, u * 2.5)
        elif t < T["title_out"]: s, a = 1, 1
        else: u = (t - T["title_out"]) / 0.25; s, a = 1 - 0.06 * u, max(0, 1 - u)
        im = R.scaled(TITLE, s, a, cy=330)
        if im: fr.alpha_composite(im)
    q0 = 0.0 if STORY else 0.25
    if q0 <= t < T["cta"]:
        k = ease((t - q0 + (0.12 if STORY else 0)) / 0.3); a = k if t < T["cta"] - 0.25 else max(0, (T["cta"] - t) / 0.25)
        im = R.scaled(QUEST, 0.94 + 0.06 * k, a, cy=600)
        if im: fr.alpha_composite(im)
    if VF: fr.alpha_composite(VFP)
    for i, t0 in enumerate(T["opts"]):
        if t0 <= t < T["opts_out"] + 0.3:
            k = ease((t - t0) / 0.3); a = k if t < T["opts_out"] else max(0, 1 - (t - T["opts_out"]) / 0.3)
            st = "base" if t < T["reveal"] else ("good" if i == S["answer"] else "dim")
            im = option(i, st, a)
            dx = int((1 - k) * -80)
            fr.alpha_composite(im.crop((max(0, -dx), 0, W, H)), (max(0, dx), 0)) if dx else fr.alpha_composite(im)
            if st == "good" and t < T["reveal"] + 0.25:   # petit rebond à la révélation
                pass
    if T["cd0"] <= t < T["reveal"]:
        n = 3 - int((t - T["cd0"]) / T["step"]); u = ((t - T["cd0"]) % T["step"]) / T["step"]
        fr.alpha_composite(countdown(max(1, n), u))
    if STORY and t >= T["reveal"] + 0.25:
        k = back((t - T["reveal"] - 0.25) / 0.35); im = R.scaled(RELANCE, max(0.05, k), min(1, (t - T["reveal"] - 0.25) / 0.12), cy=1345)
        if im: fr.alpha_composite(im)
    if T["expl"] <= t < T["cta"]:
        k = ease((t - T["expl"]) / 0.35); a = k if t < T["cta"] - 0.25 else max(0, (T["cta"] - t) / 0.25)
        im = R.scaled(EXPL, 0.95 + 0.05 * k, a, cy=1010)
        if im: fr.alpha_composite(im)
    if t >= T["cta"]: cta(fr, t - T["cta"])
    return fr

def main():
    tmp = OUT + ".tmp"; os.makedirs(tmp, exist_ok=True)
    n = int(round(DUR * FPS))
    loop = ["-stream_loop", "-1"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *loop, "-ss", str(S.get("clip_start", 0)), "-i", S["clip"], "-t", str(DUR),
                    "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},eq=saturation=1.04:contrast=1.03",
                    "-an", "-f", "rawvideo", "-pix_fmt", "rgba", f"{tmp}/bg.rgba"], check=True)
    raw = np.memmap(f"{tmp}/bg.rgba", np.uint8, "r").reshape(-1, H, W, 4)
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 105))
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", f"{tmp}/muet.mp4"], stdin=subprocess.PIPE)
    for i in range(n):
        t = i / FPS
        fr = Image.fromarray(np.array(raw[min(i, len(raw) - 1)])).convert("RGBA")
        fr.alpha_composite(dark); fr.alpha_composite(overlay(t))
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()
    os.remove(f"{tmp}/bg.rgba")
    if STORY:
        tic, ding = (os.path.join(HERE, "sons", x) for x in ("tic.wav", "ding.wav"))
        finition.finish(f"{tmp}/muet.mp4", OUT, DUR, os.path.join(HERE, S.get("music", "musiques/tension_5.mp3")), None, 0, [(T["cd0"] + k, tic, -4) for k in range(3)] + [(T["reveal"], ding, -3)])
        os.remove(f"{tmp}/muet.mp4"); os.rmdir(tmp); finition.limite(OUT)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "2.0", "-i", OUT, "-frames:v", "1", "-q:v", "3", os.path.splitext(OUT)[0] + "_apercu.jpg"], check=True)
        print(json.dumps({"video": OUT, "apercu": os.path.splitext(OUT)[0] + "_apercu.jpg", "dur": DUR})); return
    # couverture : image du rush la plus nette + texte
    cov = os.path.splitext(OUT)[0] + "_cover.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(S.get("clip_start", 0) + 1.5), "-i", S["clip"], "-frames:v", "1", f"{tmp}/c.png"], check=True)
    R.cover(f"{tmp}/c.png", S.get("cover", "QUIZ : " + S["question"].replace("\n", " ")), cov)
    sons = [(T["cd0"] + k * T["step"], os.path.join(HERE, "sons", "tic.wav"), -4) for k in range(3)] + [(T["reveal"], os.path.join(HERE, "sons", "ding.wav"), -3)]
    sons += [(T["opts_out"] + 0.1, os.path.join(HERE, "sons", "whoosh.ogg"), -10), (T["cta"], os.path.join(HERE, "sons", "whoosh.ogg"), -10)]
    voice = os.path.join(HERE, "voix_cta.m4a"); vat = DUR - finition.probe_dur(voice) - 0.15
    finition.finish(f"{tmp}/muet.mp4", OUT, DUR, os.path.join(HERE, S.get("music", "musiques/tension_5.mp3")), voice, vat, sons, cov)
    os.remove(f"{tmp}/muet.mp4"); os.remove(f"{tmp}/c.png"); os.rmdir(tmp)
    print(json.dumps({"video": OUT, "cover": cov, "dur": DUR}))

if __name__ == "__main__":
    main()
