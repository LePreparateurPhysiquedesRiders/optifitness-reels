#!/usr/bin/env python3
"""Motion design des reels voix off Opti' FITNESS (2026-12-15).

Cartes animées posées au centre de l'image (entre le hook et les sous-titres), calées sur un mot
dit par la voix. Chaque carte entre avec un ressort, vit, puis sort ; fond en verre dépoli flouté.

Dans spec.json, champ "motion" : liste de « beats ». Chaque beat a "type" et "at" (un mot du script,
le beat démarre quand ce mot est dit ; les beats sont résolus dans l'ordre du script) ou "t" (secondes).
"dur" est optionnel. Types :
  {"type":"stat", "at":"50", "value":"-50", "unit":"%", "label":"de blessures\\nau *genou*"}
  {"type":"exo", "at":"squat", "id":"squat_1j", "name":"Squat *1 jambe*", "sets":"3 x 8 / jambe",
   "cue":"Genou dans l'axe"}                  # id = kit/mascotte/catalogue.json (mascotte en short)
  {"type":"list", "at":"trois", "title":"3 *erreurs*", "items":["...","...","..."], "mark":"x"|"check"}
  {"type":"compare", "at":"fatigue", "label":"Force des *cuisses*", "a":["Début de journée",100],
   "b":["Fin de journée",72], "unit":"%"}
  {"type":"chip", "at":"excentrique", "text":"*Excentrique* = freinage"}
  {"type":"source", "at":"étude", "text":"Petersen 2011 · Am J Sports Med"}
Si "motion" est absent ou vide, des cartes « chip » sont créées automatiquement sur les mots clés
(une vidéo voix off n'est jamais rendue sans motion design).
"""
import os, re, math, json
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
ACCENT = (0, 150, 145)
CY = 790                      # centre vertical des cartes
CARD_FILL = (14, 20, 22, 205)


def ease_out(u):
    u = min(1, max(0, u)); return 1 - (1 - u) ** 3


def ease_back(u):
    u = min(1, max(0, u)); c = 1.7; return 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2


def norm(w):
    import unicodedata
    w = unicodedata.normalize("NFD", str(w).lower()); w = "".join(c for c in w if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", w)


def to_bgra(im):
    a = np.asarray(im.convert("RGBA"), np.uint8); return np.ascontiguousarray(a[:, :, [2, 1, 0, 3]])


def over(frame, ov, x, y, alpha=1.0):
    h, w = ov.shape[:2]
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0 or alpha <= 0.01: return
    o = ov[y0 - y:y1 - y, x0 - x:x1 - x]
    a = (o[:, :, 3:4].astype(np.uint16) * int(min(1, alpha) * 256)) >> 8
    roi = frame[y0:y1, x0:x1]
    roi[:] = ((roi.astype(np.uint16) * (255 - a) + o[:, :, :3].astype(np.uint16) * a) // 255).astype(np.uint8)


def rr_mask(w, h, r):
    """Masque de rectangle arrondi antialiasé (dessiné à 2x)."""
    im = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=r * 2, fill=255)
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.uint8)


class Fonts:
    def __init__(self, kit):
        self.kit = kit; self.c = {}

    def __call__(self, weight, size):
        k = (weight, size)
        if k not in self.c:
            self.c[k] = ImageFont.truetype(os.path.join(self.kit, f"Poppins-{weight}.ttf"), size)
        return self.c[k]


def rich(draw, xy, text, font, fill=(255, 255, 255, 255), acc=ACCENT + (255,), align="left", maxw=None):
    """Dessine un texte multi-lignes avec *mots* en accent. Renvoie la hauteur utilisée."""
    x0, y = xy; lh = int(font.size * 1.22); hh = 0
    for line in text.split("\n"):
        segs = [(p.strip("*"), p.startswith("*")) for p in re.split(r"(\*[^*]+\*)", line) if p]
        tot = sum(draw.textlength(s, font=font) for s, _ in segs)
        x = x0 + ((maxw - tot) / 2 if align == "center" and maxw else 0)
        for s, k in segs:
            draw.text((x, y), s, font=font, fill=acc if k else fill)
            x += draw.textlength(s, font=font)
        y += lh; hh += lh
    return hh


def wrap(text, font, maxw):
    d = ImageDraw.Draw(Image.new("RGBA", (4, 4))); out = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split(" "):
            t = (cur + " " + w).strip()
            if d.textlength(t.replace("*", ""), font=font) > maxw and cur:
                out.append(cur); cur = w
            else:
                cur = t
        out.append(cur)
    # une étoile ouverte sur une ligne et fermée sur la suivante : on referme proprement
    fixed = []
    for ln in out:
        if ln.count("*") % 2: ln = ln + "*" if not fixed or fixed[-1].count("*") % 2 == 0 else "*" + ln
        fixed.append(ln)
    return "\n".join(fixed)


class Beat:
    def __init__(self, spec, t0, t1):
        self.s, self.t0, self.t1 = spec, t0, t1


class Motion:
    DUR = {"stat": 2.4, "exo": 3.0, "list": 3.4, "compare": 2.8, "chip": 1.8, "source": 2.6}

    def __init__(self, beats, words, blocks, kit, t_min, t_max, sfx_dir=None):
        self.kit = kit; self.F = Fonts(kit); self.sfx = []
        self.cat = {}
        cp = os.path.join(kit, "mascotte", "catalogue.json")
        if os.path.exists(cp):
            self.cat = {e["id"]: e for e in json.load(open(cp))}
        if not beats:
            beats = self.auto(blocks, t_min, t_max)
        self.beats = self.resolve(beats, words, t_min, t_max)
        for b in self.beats:
            self.build(b)
        snd = os.path.join(kit, "sons")
        sd = os.path.expanduser(sfx_dir or "~/opti/sfx")
        pop = next((p for p in [os.path.join(sd, "pop.wav"), os.path.join(sd, "swipe.wav"), os.path.join(sd, "whoosh_court.wav"),
                                os.path.join(snd, "whoosh.ogg")] if os.path.exists(p)), None)
        tic = os.path.join(snd, "tic.wav") if os.path.exists(os.path.join(snd, "tic.wav")) else None
        ding = next((p for p in [os.path.join(sd, "ding_mot_cle.wav"), os.path.join(snd, "ding.wav")] if os.path.exists(p)), None)
        for b in self.beats:   # sons discrets : un à l'entrée, un seul accent par carte au maximum
            if pop and b.s["type"] != "source": self.sfx.append((b.t0 - 0.06, pop, -21))
            if b.s["type"] == "stat" and ding: self.sfx.append((b.t0 + 0.75, ding, -22))
            if b.s["type"] == "list" and tic:
                for i in range(len(b.s.get("items", []))): self.sfx.append((b.t0 + 0.45 + i * b.stag, tic, -23))

    # ---------- placement ----------
    def auto(self, blocks, t_min, t_max):
        out, last = [], -9
        for b in blocks:
            if b["start"] < t_min or b["start"] > t_max - 1.6 or not any(b["kw"]): continue
            if b["start"] - last < 3.6: continue
            txt = " ".join(f"*{w}*" if k else w for w, k in zip(b["words"], b["kw"]))
            out.append({"type": "chip", "t": b["start"], "text": txt}); last = b["start"]
            if len(out) >= 5: break
        return out

    def resolve(self, beats, words, t_min, t_max):
        res, wi = [], 0
        for s in beats:
            if "t" in s:
                t0 = float(s["t"])
            else:
                key = norm(s.get("at", "")); t0 = None
                src = s["type"] == "source"          # la source est cherchée dans tout le script
                for j in range(0 if src else wi, len(words)):
                    if key and norm(words[j][0]).startswith(key):
                        t0 = words[j][1]
                        if not src: wi = j + 1
                        break
                if t0 is None:
                    print(f"[motion] mot introuvable pour le beat {s.get('type')} : {s.get('at')!r} (ignoré)")
                    continue
            t0 = max(t_min, t0 - 0.05)
            res.append([s, t0])
        res.sort(key=lambda x: x[1]); out = []
        srcs = [(s, t0) for s, t0 in res if s["type"] == "source"]   # la source se superpose (en bas à gauche)
        res = [(s, t0) for s, t0 in res if s["type"] != "source"]
        for s, t0 in srcs:
            t1 = min(t0 + float(s.get("dur", self.DUR["source"])), t_max)
            if t1 - t0 >= 1.0: out.append(Beat(s, t0, t1))
        for i, (s, t0) in enumerate(res):
            prev = [b for b in out if b.s["type"] != "source"]
            if prev and t0 < prev[-1].t1 + 0.1: t0 = prev[-1].t1 + 0.1
            dur = float(s.get("dur", self.DUR.get(s["type"], 2.4)))
            t1 = t0 + dur
            if i + 1 < len(res): t1 = min(t1, max(res[i + 1][1] - 0.12, t0 + 1.2))
            t1 = min(t1, t_max)
            if t1 - t0 < 1.0: print(f"[motion] beat {s['type']} trop court, ignoré"); continue
            out.append(Beat(s, t0, t1))
        return sorted(out, key=lambda b: b.t0)

    # ---------- dessin statique ----------
    def card(self, w, h):
        im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=56, fill=CARD_FILL,
                            outline=(255, 255, 255, 46), width=4)
        d.rounded_rectangle((0, 40, 18, h * 2 - 40), radius=9, fill=ACCENT + (255,))
        return im.resize((w, h), Image.LANCZOS)

    def build(self, b):
        s = b.s; t = s["type"]; F = self.F
        if t == "stat":
            w, h = 820, 400
            im = self.card(w, h); d = ImageDraw.Draw(im)
            lab = wrap(s.get("label", ""), F("700", 50), w - 120)
            rich(d, (0, 250), lab, F("700", 50), align="center", maxw=w)
            h = max(h, 250 + int(50 * 1.22) * lab.count("\n") + 110)
            if h != 400:
                im = self.card(w, h); d = ImageDraw.Draw(im); rich(d, (0, 250), lab, F("700", 50), align="center", maxw=w)
            m = re.match(r"^\s*([+\-−]?)(\d+(?:[.,]\d+)?)", str(s.get("value", "0")))
            b.sign, b.num = (m.group(1).replace("−", "-"), m.group(2)) if m else ("", "0")
            b.dec = len(b.num.split(",")[-1].split(".")[-1]) if re.search(r"[.,]", b.num) else 0
            b.sep = "," if "," in b.num or "." in b.num else ""
            b.val = float(b.num.replace(",", "."))
        elif t == "exo":
            w, h = 880, 560
            im = self.card(w, h); d = ImageDraw.Draw(im)
            name = wrap(s.get("name", ""), F("800", 54), 470)
            y = 70 + rich(d, (360, 70), name, F("800", 54))
            if s.get("sets"):
                f = F("700", 40); tw = d.textlength(s["sets"], font=f)
                d.rounded_rectangle((360, y + 18, 360 + tw + 44, y + 84), radius=33, fill=ACCENT + (255,))
                d.text((382, y + 25), s["sets"], font=f, fill=(255, 255, 255, 255)); y += 110
            if s.get("cue"):
                rich(d, (360, y + 14), wrap(s["cue"], F("600", 36), 470), F("600", 36), fill=(200, 210, 212, 255))
            e = self.cat.get(s.get("id"))
            b.frames = []
            if e:
                sh = Image.open(os.path.join(self.kit, "mascotte", e["file"])).convert("RGBA")
                k = 470 / e["h"]
                for i in range(e["frames"]):
                    fr = sh.crop((i * e["w"], 0, (i + 1) * e["w"], e["h"]))
                    b.frames.append(to_bgra(fr.resize((max(1, int(e["w"] * k)), 470), Image.LANCZOS)))
            else:
                print(f"[motion] exercice {s.get('id')!r} absent du catalogue de la mascotte")
        elif t == "list":
            items = s.get("items", [])[:4]; w = 880
            ft, fi = F("800", 56), F("700", 44)
            rows = [wrap(x, fi, w - 230) for x in items]
            rh = [max(96, int(44 * 1.22) * (r.count("\n") + 1) + 40) for r in rows]
            h = 150 + sum(rh) + 30
            im = self.card(w, h); d = ImageDraw.Draw(im)
            rich(d, (70, 48), s.get("title", ""), ft)
            b.rows = []; y = 150
            for r, hh in zip(rows, rh):
                ri = Image.new("RGBA", (w - 70, hh), (0, 0, 0, 0)); dr = ImageDraw.Draw(ri)
                rich(dr, (110, (hh - int(44 * 1.22) * (r.count("\n") + 1)) // 2), r, fi)
                b.rows.append((to_bgra(ri), y, hh)); y += hh
            b.mark = s.get("mark", "check"); b.stag = min(0.45, (b.t1 - b.t0 - 1.0) / max(1, len(items)))
        elif t == "compare":
            w, h = 880, 470
            im = self.card(w, h); d = ImageDraw.Draw(im)
            rich(d, (70, 46), wrap(s.get("label", ""), F("800", 50), w - 140), F("800", 50))
            f = F("600", 40)
            for i, key in enumerate(("a", "b")):
                d.text((70, 170 + i * 140), str(s[key][0]), font=f, fill=(215, 222, 224, 255))
                d.rounded_rectangle((70, 230 + i * 140, 70 + 600, 230 + i * 140 + 46), radius=23, fill=(255, 255, 255, 34))
            b.vals = [float(s["a"][1]), float(s["b"][1])]; b.unit = s.get("unit", "")
        elif t == "chip":
            f = F("800", 60); d0 = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
            txt = s.get("text", ""); tw = d0.textlength(txt.replace("*", ""), font=f)
            w, h = int(min(960, tw + 120)), 130
            if tw + 120 > 960:
                txt = wrap(txt, f, 840); h = 60 + int(60 * 1.22) * (txt.count("\n") + 1)
            im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            d.rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=min(h, 70) * 2 // 2 * 1, fill=CARD_FILL,
                                outline=ACCENT + (255,), width=6)
            im = im.resize((w, h), Image.LANCZOS); d = ImageDraw.Draw(im)
            rich(d, (0, 28), txt, f, align="center", maxw=w)
        elif t == "source":
            f = F("600", 34); d0 = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
            txt = "Étude · " + s.get("text", ""); tw = d0.textlength(txt, font=f)
            w, h = int(min(900, tw + 110)), 74
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            d.rounded_rectangle((0, 0, w - 1, h - 1), radius=37, fill=(14, 20, 22, 190))
            d.rounded_rectangle((26, 20, 48, 54), radius=4, outline=ACCENT + (255,), width=4)
            d.line((31, 30, 43, 30), fill=ACCENT + (255,), width=3); d.line((31, 38, 43, 38), fill=ACCENT + (255,), width=3)
            d.text((66, 15), txt, font=f, fill=(230, 236, 236, 255))
        else:
            raise ValueError(f"type de beat inconnu : {t}")
        b.img = to_bgra(im); b.w, b.h = b.img.shape[1], b.img.shape[0]
        if t == "source":
            b.x, b.y = 60, 1365
        else:
            b.x, b.y = (W - b.w) // 2, CY - b.h // 2
        b.mask = rr_mask(b.w, b.h, 28 if t not in ("chip", "source") else min(b.h // 2, 65)) if t != "source" else None

    # ---------- rendu par image ----------
    def kick(self, t):
        """Petit coup de zoom caméra à l'entrée d'une carte (sauf la source)."""
        z = 1.0
        for b in self.beats:
            if b.s["type"] != "source" and 0 <= t - b.t0 < 0.3:
                z *= 1 + 0.03 * (1 - (t - b.t0) / 0.3) ** 2
        return z

    def glass(self, fr, b, a, dy):
        x, y, w, h = b.x, b.y + dy, b.w, b.h
        if y < 0 or y + h > H: return
        roi = fr[y:y + h, x:x + w]
        sm = cv2.resize(roi, (max(1, w // 6), max(1, h // 6)), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (0, 0), 2.2)
        bl = cv2.resize(sm, (w, h), interpolation=cv2.INTER_LINEAR)
        bl = cv2.convertScaleAbs(bl, alpha=0.55)
        m = (b.mask.astype(np.uint16) * int(a * 256) >> 8)[:, :, None]
        roi[:] = ((roi.astype(np.uint16) * (255 - m) + bl.astype(np.uint16) * m) // 255).astype(np.uint8)

    def draw(self, fr, t):
        for b in self.beats:
            if not (b.t0 <= t < b.t1): continue
            u_in = (t - b.t0) / 0.38; u_out = (b.t1 - t) / 0.26
            k = ease_back(u_in); a = min(1, (t - b.t0) / 0.16, max(0, u_out))
            ex = 1 - min(1, u_out)                                  # 0 -> 1 pendant la sortie
            sc = (0.78 + 0.22 * k) * (1 - 0.05 * ex)
            dy = int(46 * (1 - ease_out(u_in))) - int(36 * ex)
            typ = b.s["type"]
            if typ == "source":
                dx = int(-80 * (1 - ease_out(u_in)))
                over(fr, b.img, b.x + dx, b.y, a); continue
            self.glass(fr, b, a, dy)
            layer = b.img.copy()
            self.dynamic(b, layer, t)
            if abs(sc - 1) > 0.004:
                layer = cv2.resize(layer, (max(1, int(b.w * sc)), max(1, int(b.h * sc))), interpolation=cv2.INTER_LINEAR)
            over(fr, layer, (W - layer.shape[1]) // 2 if typ != "source" else b.x,
                 CY - layer.shape[0] // 2 + dy, a)

    def dynamic(self, b, layer, t):
        typ = b.s["type"]; lt = t - b.t0; F = self.F
        if typ == "stat":
            k = ease_out((lt - 0.12) / 0.75); v = b.val * k
            num = f"{v:.{b.dec}f}".replace(".", b.sep or ".") if b.dec else f"{int(round(v))}"
            txt = f"{b.sign}{num}"; unit = str(b.s.get("unit", ""))
            f1, f2 = F("800", 190), F("800", 104)
            d0 = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
            w1 = d0.textlength(txt, font=f1); w2 = d0.textlength(unit, font=f2) if unit else 0
            im = Image.new("RGBA", (b.w, 250), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            x = (b.w - w1 - w2 - (8 if unit else 0)) / 2
            d.text((x, -10), txt, font=f1, fill=ACCENT + (255,))
            if unit: d.text((x + w1 + 8, 64), unit, font=f2, fill=ACCENT + (255,))
            lw = int(260 * ease_out((lt - 0.7) / 0.35))          # trait qui se dessine sous le chiffre
            if lw > 2: d.rounded_rectangle(((b.w - lw) / 2, 232, (b.w + lw) / 2, 242), radius=5, fill=(255, 255, 255, 220))
            over_bgra(layer, to_bgra(im), 0, 10)
        elif typ == "exo" and b.frames:
            n = len(b.frames); cyc = 1.7
            p = (lt % cyc) / cyc; p = 1 - abs(1 - 2 * p)               # aller-retour fluide
            fr = b.frames[min(n - 1, int(p * (n - 1) + 0.5))]
            over_bgra(layer, fr, 40 + (300 - fr.shape[1]) // 2, (b.h - fr.shape[0]) // 2)
        elif typ == "list":
            for i, (row, y, hh) in enumerate(b.rows):
                lt_i = lt - 0.45 - i * b.stag
                if lt_i < 0: continue
                k = ease_back(lt_i / 0.3); a = min(1, lt_i / 0.15)
                r = row.copy()
                ic = Image.new("RGBA", (84, 84), (0, 0, 0, 0)); d = ImageDraw.Draw(ic)
                bad = b.mark == "x"
                d.ellipse((4, 4, 80, 80), fill=(205, 60, 60, 255) if bad else ACCENT + (255,))
                if bad:
                    d.line((28, 28, 56, 56), fill="white", width=9); d.line((56, 28, 28, 56), fill="white", width=9)
                else:
                    d.line((24, 44, 37, 57), fill="white", width=9); d.line((37, 57, 60, 30), fill="white", width=9)
                ics = max(1, int(84 * max(0.01, k)))
                icb = cv2.resize(to_bgra(ic), (ics, ics), interpolation=cv2.INTER_LINEAR)
                over_bgra(r, icb, 20 + (84 - ics) // 2, (hh - ics) // 2)
                ra = r.copy(); ra[:, :, 3] = (ra[:, :, 3].astype(np.float32) * a).astype(np.uint8)
                over_bgra(layer, ra, 70 + int(30 * (1 - ease_out(lt_i / 0.3))), y)
        elif typ == "compare":
            f = F("800", 44)
            for i, v in enumerate(b.vals):
                k = ease_out((lt - 0.25 - i * 0.35) / 0.7)
                if k <= 0: continue
                mx = max(b.vals) or 1; bw = int(600 * (v / mx) * k)
                im = Image.new("RGBA", (b.w, 60), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
                if bw > 46:
                    d.rounded_rectangle((70, 7, 70 + bw, 53), radius=23,
                                        fill=ACCENT + (255,) if i == 1 else (160, 170, 172, 255))
                d.text((690, 0), f"{int(round(v * k))}{b.unit}", font=f, fill=(255, 255, 255, 255))
                over_bgra(layer, to_bgra(im), 0, 223 + i * 140)

    def timeline(self):
        return [{"type": b.s["type"], "t0": round(b.t0, 2), "t1": round(b.t1, 2),
                 "txt": b.s.get("text") or b.s.get("label") or b.s.get("name") or b.s.get("title") or ""} for b in self.beats]


def over_bgra(dst, src, x, y):
    """Compose un calque BGRA sur un autre calque BGRA (alpha « over »)."""
    h, w = src.shape[:2]; H_, W_ = dst.shape[:2]
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(W_, x + w), min(H_, y + h)
    if x1 <= x0 or y1 <= y0: return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32) / 255
    d = dst[y0:y1, x0:x1].astype(np.float32) / 255
    sa, da = s[:, :, 3:4], d[:, :, 3:4]
    oa = sa + da * (1 - sa)
    oc = (s[:, :, :3] * sa + d[:, :, :3] * da * (1 - sa)) / np.maximum(oa, 1e-6)
    dst[y0:y1, x0:x1] = (np.concatenate([oc, oa], 2) * 255 + 0.5).astype(np.uint8)
