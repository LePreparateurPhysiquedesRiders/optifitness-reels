#!/usr/bin/env python3
"""Format « 3 exos en démo » Opti' FITNESS : hook sur rush + 3 exos animés (mascotte 3D) + CTA.
Usage : python3 kit/render_exos.py spec.json sortie.mp4
Produit sortie.mp4 (musique, whooshs, voix CTA, couverture intégrée) et sortie_cover.jpg.
spec.json : {"clip", "clip_start", "t_hook", "t_exo", "t_cta", "hook", "chip", "cta_text",
             "cover": "texte de couverture", "music": "musiques/energique_3.mp3",
             "exos": [{"id": <id du catalogue kit/mascotte/catalogue.json>, "name", "sets", "cue", "tempo": [3,1] (facultatif : secondes de descente et de remontée, compteur affiché)}]}
Chaque exercice est joué à sa vraie vitesse et toujours dans le bon sens (scene3d.Seq). Ancien champ "motion":"tempo" = "tempo":[3.6,0.6].
"""
import os, sys, json, math, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import render_type1 as R
import finition
import scene3d as S3

W, H, FPS = 1080, 1920, 30
ACC = R.ACCENT
F = R.F
SPEC = json.load(open(sys.argv[1]))
T_HOOK = SPEC["t_hook"]; T_EXO = SPEC["t_exo"]; T_CTA = SPEC["t_cta"]
DUR = T_HOOK + 3 * T_EXO + T_CTA
EXOS = SPEC["exos"]

def ease(t): return R.ease_out(t)
def clamp(x, a=0, b=1): return max(a, min(b, x))

# ---------- personnage 3D en short (studio plein écran partagé avec les voix off)
FEET = 1470
SHIFT = -55
def tempo_of(e):
    return e["tempo"] if isinstance(e.get("tempo"), list) else ([3.6, 0.6] if e.get("motion") == "tempo" else None)
SEQ = [S3.Seq(HERE, e["id"], box_w=820, box_h=SPEC.get("mascot_h", 640), tempo=tempo_of(e)) for e in EXOS]
S3.FEET = FEET
STAGE = S3.Stage(halo_y=1120)
def bg(t): return Image.fromarray(cv2.cvtColor(STAGE.frame(t), cv2.COLOR_BGR2RGB)).convert("RGBA")

# ---------- static layers
def text_center(d, txt, font, y, fill, stroke=0, sf=(10, 20, 22, 255)):
    w = d.textlength(txt, font=font)
    d.text(((W - w) / 2, y), txt, font=font, fill=fill, stroke_width=stroke, stroke_fill=sf)

def exo_static(k, e):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    # numéro
    cx, cy, r = W / 2, 300, 62
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=ACC + (255,))
    text_center(d, str(k + 1), F("800", 84), cy - 64, (255, 255, 255, 255))
    size = 66
    while size > 44 and len(R.wrap_rich(e["name"], F("800", size), 800, d)) > 1: size -= 2
    R.draw_rich_block(im, e["name"], F("800", size), 455, 800, 5, lh=1.1)
    # pastille séries
    f = F("700", 46); lab = e["sets"]; tw = d.textlength(lab, font=f)
    x0 = (W - tw) / 2 - 34; y0 = 560
    d.rounded_rectangle((x0, y0, x0 + tw + 68, y0 + 82), radius=41, fill=(255, 255, 255, 235))
    d.text((x0 + 34, y0 + 10), lab, font=f, fill=(12, 40, 40, 255))
    # consigne
    R.draw_rich_block(im, e["cue"], F("600", 42), 720, 800, 3, lh=1.15)
    # progression 1-2-3
    for j in ([] if True else range(3)):
        x = W / 2 - 60 + j * 60
        d.ellipse((x - 11, 1530 - 11, x + 11, 1530 + 11), fill=ACC + (255,) if j <= k else (255, 255, 255, 70))
    return im
STATIC = [exo_static(k, e).transform((W, H), Image.AFFINE, (1, 0, -SHIFT, 0, 1, 0)) for k, e in enumerate(EXOS)]

HOOK = R.layer(lambda im: R.draw_rich_block(im, SPEC["hook"], F("800", 72), 860, 800, 6)).transform((W, H), Image.AFFINE, (1, 0, -SHIFT, 0, 1, 0))
TITLE = R.layer(lambda im: R.draw_rich_block(im, "Rideur, Rideuse ?", F("800", 80), 330, 820, 6, base=ACC)).transform((W, H), Image.AFFINE, (1, 0, -SHIFT, 0, 1, 0))
def chip_layer():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = F("700", 42); lab = SPEC["chip"]; tw = d.textlength(lab, font=f)
    x0 = (W - tw) / 2 - 40; y0 = 1150
    d.rounded_rectangle((x0, y0, x0 + tw + 80, y0 + 92), radius=46, fill=ACC + (255,))
    d.text((x0 + 40, y0 + 14), lab, font=f, fill=(255, 255, 255, 255))
    return im
CHIP = chip_layer().transform((W, H), Image.AFFINE, (1, 0, -SHIFT, 0, 1, 0))

AV = R.circle_avatar(os.path.join(HERE, "avatar.jpg"), 230)
CUR = R.cursor_img(1.3)
BTN = F("700", 46)

def cta_frame(t):
    fr = bg(t + 30); d = ImageDraw.Draw(fr)
    k0 = ease(t / 0.35)
    if k0 > 0:
        lay = R.layer(lambda im: R.draw_rich_block(im, SPEC["cta_text"], F("800", 66), 560, 800, 5)).transform((W, H), Image.AFFINE, (1, 0, -SHIFT, 0, 1, 0))
        im = R.scaled(lay, 0.94 + 0.06 * k0, k0, cy=560)
        if im: fr.alpha_composite(im)
    cta0 = 0.25; click = cta0 + 1.15
    avx, avy = 170, 860; bx, by, bw, bh = 450, 935, 330, 96
    if t >= cta0:
        k = R.ease_out_back((t - cta0) / 0.4); sz = max(1, int(AV.width * k))
        fr.alpha_composite(AV.resize((sz, sz), Image.LANCZOS), (int(avx + (AV.width - sz) / 2), int(avy + (AV.height - sz) / 2)))
        kb = ease((t - cta0 - 0.2) / 0.35)
        if kb > 0:
            done = t >= click; press = 0.92 if click <= t < click + 0.12 else 1.0
            ww, hh = bw * press, bh * press; x0 = bx + (bw - ww) / 2 + (1 - kb) * 60; y0 = by + (bh - hh) / 2
            d.rounded_rectangle((x0 + 4, y0 + 8, x0 + ww + 4, y0 + hh + 8), radius=hh / 2, fill=(0, 0, 0, int(90 * kb)))
            d.rounded_rectangle((x0, y0, x0 + ww, y0 + hh), radius=hh / 2, fill=(235, 240, 240, int(255 * kb)) if done else ACC + (int(255 * kb),))
            lab = "Abonné" if done else "S'abonner"; tw = d.textlength(lab, font=BTN)
            d.text((x0 + (ww - tw) / 2, y0 + hh / 2 - 31), lab, font=BTN, fill=(20, 30, 32, int(255 * kb)) if done else (255, 255, 255, int(255 * kb)))
        km = ease((t - cta0 - 0.35) / 0.8)
        if t >= cta0 + 0.35:
            sx, sy = 980, 1350; tx, ty = bx + bw * 0.62, by + bh * 0.55
            c = CUR if not (click <= t < click + 0.12) else CUR.resize((int(CUR.width * 0.85),) * 2)
            fr.alpha_composite(c, (int(sx + (tx - sx) * km), int(sy + (ty - sy) * km)))
    return fr

def exo_frame(k, t):
    e = EXOS[k]; fr = bg(t + k * 7)
    # entrée : glissement depuis la droite
    kin = ease(t / 0.35); dx = int((1 - kin) * 120)
    st = STATIC[k]
    if kin < 1:
        a = st.split()[3].point(lambda v: int(v * kin)); st = st.copy(); st.putalpha(a)
    fr.alpha_composite(st, (dx, 0) if dx else (0, 0)) if dx == 0 else fr.alpha_composite(st.crop((0, 0, W - dx, H)), (dx, 0))
    a = cv2.cvtColor(np.asarray(fr.convert("RGB")), cv2.COLOR_RGB2BGR)
    SEQ[k].draw(a, max(0, t - 0.25), cx=int(W / 2 + SHIFT + e.get("mx", 0) + dx - (90 if tempo_of(e) else 0)), feet=FEET + e.get("my", 0), alpha=kin, zoom=1 + 0.04 * min(1, t / 5))
    fr = Image.fromarray(cv2.cvtColor(a, cv2.COLOR_BGR2RGB)).convert("RGBA")
    # compteur de tempo
    if tempo_of(e) and SEQ[k].loop and t >= 0.25:
        dn, up = tempo_of(e); q = (t - 0.25) % (dn + up); down = q < dn; n = int(q if down else q - dn) + 1
        d = ImageDraw.Draw(fr); f = F("800", 150); f2 = F("700", 38)
        for lab, ff, yy, col in ((str(n), f, 930, (70, 222, 212, 255)), ("descente" if down else "remontée", f2, 1110, (255, 255, 255, 235))):
            d.text((820 - d.textlength(lab, font=ff) / 2, yy), lab, font=ff, fill=col, stroke_width=4, stroke_fill=(6, 20, 20, 255))
    return fr

def hook_overlay(t):
    fr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if 0.07 <= t < 2.0:
        if t < 0.32: u = (t - 0.07) / 0.25; s, a = 0.5 + 0.5 * R.ease_out_back(u), min(1, u * 2.5)
        elif t < 1.75: s, a = 1, 1
        else: u = (t - 1.75) / 0.25; s, a = 1 - 0.06 * u, max(0, 1 - u)
        im = R.scaled(TITLE, s, a, cy=330)
        if im: fr.alpha_composite(im)
    if t >= 0.25:
        k = ease((t - 0.25) / 0.3); im = R.scaled(HOOK, 0.92 + 0.08 * k, k, cy=860)
        if im: fr.alpha_composite(im)
    if t >= 1.5:
        k = R.ease_out_back((t - 1.5) / 0.4); im = R.scaled(CHIP, max(0.02, k), min(1, (t - 1.5) / 0.2), cy=1196)
        if im: fr.alpha_composite(im)
    return fr

def main(out):
    tmp = out + ".tmp"; os.makedirs(tmp, exist_ok=True)
    base = f"{tmp}/hook.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(SPEC["clip_start"]), "-i", SPEC["clip"], "-t", str(T_HOOK),
                    "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},eq=saturation=1.06:contrast=1.03",
                    "-an", "-f", "rawvideo", "-pix_fmt", "rgba", f"{tmp}/hook.rgba"], check=True)
    raw = np.memmap(f"{tmp}/hook.rgba", np.uint8, "r").reshape(-1, H, W, 4)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", f"{tmp}/muet.mp4"],
                         stdin=subprocess.PIPE)
    n = int(round(DUR * FPS))
    for i in range(n):
        t = i / FPS
        if t < T_HOOK:
            fr = Image.fromarray(np.array(raw[min(i, len(raw) - 1)])).convert("RGBA")
            # léger assombrissement pour la lisibilité
            fr.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 70)))
            fr.alpha_composite(hook_overlay(t))
            # transition : zoom + fondu vers le premier panneau
            if t > T_HOOK - 0.2:
                u = (t - (T_HOOK - 0.2)) / 0.2; nxt = exo_frame(0, 0)
                fr = Image.blend(fr, nxt, u)
        elif t < T_HOOK + 3 * T_EXO:
            k = int((t - T_HOOK) // T_EXO); fr = exo_frame(k, t - T_HOOK - k * T_EXO)
        else:
            fr = cta_frame(t - T_HOOK - 3 * T_EXO)
        p.stdin.write(fr.convert("RGBA").tobytes())
    p.stdin.close(); p.wait()
    os.remove(f"{tmp}/hook.rgba")
    cov = os.path.splitext(out)[0] + "_cover.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(SPEC.get("cover_at", SPEC["clip_start"] + 1.5)), "-i", SPEC["clip"], "-frames:v", "1", f"{tmp}/c.png"], check=True)
    R.cover(f"{tmp}/c.png", SPEC.get("cover", SPEC["chip"]), cov)
    wh = os.path.join(HERE, "sons", "whoosh.ogg")
    sons = [(T_HOOK - 0.1 + k * T_EXO, wh, -8) for k in range(3)] + [(T_HOOK + 3 * T_EXO - 0.1, wh, -8)]
    voice = os.path.join(HERE, "voix_cta.m4a"); vat = DUR - finition.probe_dur(voice) - 0.15
    finition.finish(f"{tmp}/muet.mp4", out, DUR, os.path.join(HERE, SPEC.get("music", "musiques/energique_3.mp3")), voice, vat, sons, cov, contexte=" ".join([SPEC.get("hook", ""), *(e["name"] for e in EXOS)]))
    os.remove(f"{tmp}/muet.mp4"); os.remove(f"{tmp}/c.png"); os.rmdir(tmp)
    print(json.dumps({"video": out, "cover": cov, "dur": DUR}))

if __name__ == "__main__":
    main(sys.argv[2] if len(sys.argv) > 2 else "out.mp4")
