#!/usr/bin/env python3
"""Motion design des reels voix off Opti' FITNESS — v3 « studio 3D plein écran » (2026-12-25).

Référence : la voix off du 13 décembre (25 000 vues). Les petites cartes posées sur le rush sont ABANDONNÉES :
chaque idée forte devient une vraie scène plein écran (sol 3D quadrillé, halo, poussière lumineuse), qui alterne avec les rushs.

Dans spec.json, champ "motion" : liste de « beats ». Chaque beat a "type" et "at" (un mot du script : le beat démarre
quand ce mot est dit ; beats résolus dans l'ordre du script) ou "t" (secondes). "dur" optionnel (sinon durée par défaut,
raccourcie si le beat suivant arrive). "until" optionnel : mot du script à la FIN duquel la scène s'arrête (le plus précis).

SCÈNES PLEIN ÉCRAN (remplacent l'image du rush)
  {"type":"exo", "at":"squats", "until":"remonter", "id":"squat", "name":"Squat tempo 3-1", "cue":"Descente *lente*, remontée rapide",
   "sets":"3 x 8", "tempo":[3,1]}            # tempo = secondes [descente, remontée] : compteur + flèche affichés (facultatif)
                                             # "arrow":"down"|"up" + "note":"le muscle freine" : flèche animée et légende (facultatif)
  {"type":"stat", "at":"50", "value":"-50", "unit":"%", "label":"de blessures au *genou*"}   # anneau 3D + compteur
  {"type":"compare", "at":"fatigue", "label":"Force des *cuisses*", "a":["Matin",100], "b":["Fin de journée",72], "unit":"%"}  # barres 3D
  {"type":"list", "at":"trois", "title":"3 *erreurs*", "items":["...","...","..."], "mark":"x"|"check"|"num", "ats":["mot1","mot2","mot3"]}
                                             # ats (conseillé) : chaque ligne arrive quand la voix dit ce mot
SUR LE RUSH
  {"type":"chip", "at":"préparation", "text":"PRÉPARATION"}     # mot(s) géants cinétiques, 1 à 4 mots
  {"type":"source", "at":"étude", "text":"Petersen 2011 · Am J Sports Med"}
Si "motion" est vide, des mots cinétiques sont créés automatiquement sur les mots clés.
"""
import os, re, math, json
import sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scene3d as S3
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
ACCENT = (0, 150, 145)
CY = 790                      # centre vertical des cartes
CARD_FILL = (14, 20, 22, 205)


def ease_out(u):
    u = min(1, max(0, u)); return 1 - (1 - u) ** 3


def eo_(u): return ease_out(u)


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


FULL = ("exo", "stat", "compare", "list")
TEAL_L = (70, 222, 212)          # teal clair, lisible sur le studio sombre


class Motion:
    DUR = {"stat": 3.0, "exo": 4.4, "list": 4.2, "compare": 3.4, "chip": 1.5, "source": 2.6}
    IN, OUT = 0.30, 0.26

    def __init__(self, beats, words, blocks, kit, t_min, t_max, sfx_dir=None):
        self.kit = kit; self.F = Fonts(kit); self.sfx = []; self.words = words
        cp = os.path.join(kit, "mascotte", "catalogue.json")
        self.cat = S3.Seq.catalogue(kit) if os.path.exists(cp) else {}
        if not beats: beats = self.auto(blocks, t_min, t_max)
        self.beats = self.resolve(beats, words, t_min, t_max)
        self.stage = S3.Stage() if any(b.s["type"] in FULL for b in self.beats) else None
        for n, b in enumerate(self.beats):
            b.dir = 1 if n % 2 else -1
            self.build(b)
        snd = os.path.join(kit, "sons"); sd = os.path.expanduser(sfx_dir or "~/opti/sfx")
        f = lambda *n: next((p for p in [os.path.join(d, x) for x in n for d in (sd, snd)] if os.path.exists(p)), None)
        wl, ws, tic, ding, imp, pop = f("whoosh_long.wav", "whoosh.ogg"), f("whoosh_court.wav", "whoosh.ogg"), f("tic.wav"), f("ding_mot_cle.wav", "ding.wav"), f("impact.wav"), f("swipe.wav", "pop.wav")
        for n, b in enumerate(self.beats):   # un bruitage par événement visible, jamais deux fois le même de suite
            t = b.s["type"]
            if t in FULL:
                x = (wl, ws)[n % 2] or ws
                if x: self.sfx.append((b.t0 - 0.12, x, -15))
                if ws and b.t1 - b.t0 > 1.5: self.sfx.append((b.t1 - 0.2, ws, -20))
            if t == "stat" and ding: self.sfx.append((b.t0 + 1.0, ding, -20))
            if t == "compare" and imp: self.sfx += [(b.t0 + 0.75, imp, -20), (b.t0 + 1.2, imp, -18)]
            if t == "list" and tic: self.sfx += [(x - 0.02, tic, -18) for x in b.its]
            if t == "exo" and b.s.get("tempo") and tic:
                d, u = b.s["tempo"]; self.sfx += [(b.t0 + 0.35 + k, tic, -21) for k in range(int(d)) if b.t0 + 0.35 + k < b.t1 - 0.3]
            if t == "chip" and (imp or pop): self.sfx.append((b.t0 - 0.02, (imp, pop)[n % 2] or pop, -19))

    # ---------- placement ----------
    def auto(self, blocks, t_min, t_max):
        out, last = [], -9
        for b in blocks:
            if b["start"] < t_min or b["start"] > t_max - 1.6 or not any(b["kw"]) or b["start"] - last < 3.6: continue
            txt = " ".join(w.strip(",.;:!?") for w, k in zip(b["words"], b["kw"]) if k).upper()
            out.append({"type": "chip", "t": b["start"], "text": f"*{txt}*"}); last = b["start"]
            if len(out) >= 5: break
        return out

    def word_at(self, w, after):
        k = norm(w)
        return next(((a, b) for x, a, b in self.words if k and b > after and norm(x).startswith(k)), None)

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
            t0 = max(t_min, t0 - (0.18 if s["type"] in FULL else 0.05))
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
            if s.get("until"):
                u = self.word_at(s["until"], t0 + 0.6)
                if u: t1 = min(u[1] + 0.15, t0 + 8)
            if i + 1 < len(res): t1 = min(t1, max(res[i + 1][1] - 0.12, t0 + 1.2))
            t1 = min(t1, t_max)
            if t1 - t0 < 1.0: print(f"[motion] beat {s['type']} trop court, ignoré"); continue
            out.append(Beat(s, t0, t1))
        return sorted(out, key=lambda b: b.t0)

    # ---------- calques fixes ----------
    def pill(self, txt, size=46):
        f = self.F("800", size); d = ImageDraw.Draw(Image.new("RGBA", (4, 4))); w = int(d.textlength(txt, font=f)) + 84; h = int(size * 2.0)
        im = Image.new("RGBA", (w * 2, h * 2)); ImageDraw.Draw(im).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=h, fill=ACCENT + (255,))
        im = im.resize((w, h), Image.LANCZOS); a, de = f.getmetrics()
        ImageDraw.Draw(im).text((42, (h - a - de) // 2), txt, font=f, fill=(255, 255, 255, 255)); return to_bgra(im)

    def text(self, txt, size, maxw=900, weight="800", fill=(255, 255, 255, 255), acc=TEAL_L + (255,), glow=True):
        f = self.F(weight, size); t = wrap(txt, f, maxw); n = t.count("\n") + 1
        im = Image.new("RGBA", (W, int(size * 1.22) * n + 60), (0, 0, 0, 0)); rich(ImageDraw.Draw(im), (0, 24), t, f, fill=fill, acc=acc, align="center", maxw=W)
        if glow:
            sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); rich(ImageDraw.Draw(sh), (0, 30), t, f, fill=(0, 0, 0, 200), acc=(0, 0, 0, 200), align="center", maxw=W)
            sh.alpha_composite(im); im = sh
        return to_bgra(im)

    def build(self, b):
        s = b.s; t = s["type"]
        if t == "exo":
            if s.get("id") not in self.cat: raise SystemExit(f"[motion] exercice {s.get('id')!r} absent de kit/mascotte/catalogue.json")
            b.pill = self.pill(s.get("name", self.cat[s["id"]]["name"]).replace("*", "").upper())
            b.cue = self.text(s.get("cue", ""), 58) if s.get("cue") else None
            nl = 0 if b.cue is None else (b.cue.shape[0] - 60) // int(58 * 1.22)
            b.top = 330 + 92 + 71 * nl + 40
            e = self.cat[s["id"]]; side = bool(s.get("tempo") or s.get("note") or s.get("sets"))
            wide = e["w"] / e["h"] > 1.05
            b.wide = wide
            b.seq = S3.Seq(self.kit, s["id"], box_w=930 if wide else (640 if side else 760), box_h=min(790, S3.FEET - b.top - 10), tempo=s.get("tempo"))
            b.cx = W // 2 if wide or not side else 430
            b.sets = self.pill(s["sets"], 40) if s.get("sets") else None
            b.note = self.text(s["note"], 36, 300, "700") if s.get("note") else None
        elif t == "stat":
            m = re.match(r"^\s*([+\-−x×]?)\s*(\d+(?:[.,]\d+)?)", str(s.get("value", "0")))
            b.sign, b.num = (m.group(1).replace("-", "−"), m.group(2)) if m else ("", "0")
            b.dec = len(re.split("[.,]", b.num)[1]) if re.search("[.,]", b.num) else 0; b.val = float(b.num.replace(",", "."))
            b.lab = self.text(s.get("label", ""), 64, 860)
        elif t == "compare":
            b.lab = self.text(s.get("label", ""), 66, 900); b.vals = [float(s["a"][1]), float(s["b"][1])]; b.unit = s.get("unit", "")
            b.names = [self.text(str(s[k][0]), 42, 400, "700") for k in ("a", "b")]
        elif t == "list":
            items = s.get("items", [])[:4]; b.title = self.text(s.get("title", ""), 82)
            n = len(items); f = self.F("700", 52); b.rows = []; b.its = []
            span = max(0.5, b.t1 - b.t0 - 1.3); prev = b.t0 + 0.35
            for i, it in enumerate(items):
                ti = b.t0 + 0.45 + i * span / max(1, n)
                if i < len(s.get("ats", [])):
                    u = self.word_at(s["ats"][i], prev)
                    if u and u[0] < b.t1 - 0.3: ti = u[0] - 0.08
                prev = max(prev, ti); b.its.append(prev)
                tx = wrap(it, f, 700); nl = tx.count("\n") + 1; h = max(140, 64 * nl + 64)
                im = Image.new("RGBA", (930 * 2, h * 2)); d = ImageDraw.Draw(im)
                d.rounded_rectangle((3, 3, 1857, h * 2 - 4), radius=60, fill=(12, 44, 45, 215), outline=(70, 222, 212, 120), width=3)
                bad = s.get("mark") == "x"; cy = h
                d.ellipse((52, cy - 80, 212, cy + 80), fill=(214, 62, 62, 255) if bad else ACCENT + (255,))
                if bad: d.line((102, cy - 30, 162, cy + 30), fill="white", width=18); d.line((162, cy - 30, 102, cy + 30), fill="white", width=18)
                elif s.get("mark", "num") == "check": d.line((92, cy + 4, 122, cy + 34), fill="white", width=18); d.line((122, cy + 34, 174, cy - 28), fill="white", width=18)
                im = im.resize((930, h), Image.LANCZOS); d = ImageDraw.Draw(im)
                if s.get("mark", "num") == "num": f2 = self.F("800", 52); w_ = d.textlength(str(i + 1), font=f2); d.text((66 - w_ / 2, h / 2 - 39), str(i + 1), font=f2, fill="white")
                rich(d, (134, (h - 64 * nl) // 2), tx, f, acc=TEAL_L + (255,)); b.rows.append(to_bgra(im))
        elif t == "chip":
            txt = s.get("text", ""); txt = txt if "*" in txt else f"*{txt}*"; size = 128
            while size > 72 and wrap(txt.upper(), self.F("800", size), 900).count("\n") > 1: size -= 8
            f = self.F("800", size); tx = wrap(txt.upper(), f, 900); lh = int(size * 1.1); n = tx.count("\n") + 1
            b.lines = []
            for ln in tx.split("\n"):
                im = Image.new("RGBA", (W, lh + 70), (0, 0, 0, 0)); d = ImageDraw.Draw(im); segs = [(p.strip("*"), p.startswith("*")) for p in re.split(r"(\*[^*]+\*)", ln) if p]
                x = (W - sum(d.textlength(q, font=f) for q, _ in segs)) / 2
                for q, k in segs:
                    d.text((x + 5, 27), q, font=f, fill=(0, 0, 0, 150)); d.text((x, 18), q, font=f, fill=ACCENT + (255,) if k else (255, 255, 255, 255), stroke_width=8, stroke_fill=(0, 0, 0, 255)); x += d.textlength(q, font=f)
                b.lines.append(to_bgra(im))
            b.lh = lh
        elif t == "source":
            f = self.F("600", 34); d0 = ImageDraw.Draw(Image.new("RGBA", (4, 4))); txt = "Étude · " + s.get("text", ""); w = int(min(960, d0.textlength(txt, font=f) + 110)); h = 74
            im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im); d.rounded_rectangle((0, 0, w - 1, h - 1), radius=37, fill=(14, 20, 22, 205))
            d.rounded_rectangle((26, 20, 48, 54), radius=4, outline=TEAL_L + (255,), width=4); d.line((31, 30, 43, 30), fill=TEAL_L + (255,), width=3); d.line((31, 38, 43, 38), fill=TEAL_L + (255,), width=3)
            d.text((66, 13), txt, font=f, fill=(230, 236, 236, 255)); b.img = to_bgra(im)
        else: raise ValueError(f"type de beat inconnu : {t}")

    # ---------- rendu ----------
    def kick(self, t):
        z = 1.0
        for b in self.beats:
            if b.s["type"] == "chip" and 0 <= t - b.t0 < 0.35: z *= 1 + 0.07 * (1 - (t - b.t0) / 0.35) ** 2
        return z

    def cover_level(self, t):
        """1 = une scène plein écran cache totalement le rush (inutile de le calculer)"""
        return any(b.s["type"] in FULL and b.t0 + self.IN < t < b.t1 - self.OUT for b in self.beats)

    def draw_full(self, fr, t):
        for b in self.beats:
            if b.s["type"] not in FULL or not (b.t0 <= t < b.t1): continue
            lt = t - b.t0; im = self.stage.frame(t)
            z = 1 + 0.045 * min(1, lt / 5)                      # travelling avant lent
            getattr(self, "s_" + b.s["type"])(im, b, t, lt)
            punch = z * (1 + 0.16 * (1 - eo_(lt / 0.42)))
            if punch > 1.002:
                M = np.float32([[punch, 0, (1 - punch) * W / 2], [0, punch, (1 - punch) * 1000]]); im = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            if lt < self.IN: self.wipe(fr, im, eo_(lt / self.IN), b.dir)
            elif b.t1 - t < self.OUT: old = fr.copy(); fr[:] = im; self.wipe(fr, old, S3.eio(1 - (b.t1 - t) / self.OUT), b.dir)
            else: fr[:] = im

    @staticmethod
    def wipe(dst, src, u, dr):
        """volet diagonal bordé de teal : la transition signature"""
        sl = 420; x = int(-sl + (W + sl) * u); poly = np.array([[0, 0], [x + sl, 0], [x, H], [0, H]], np.int32); e = np.array([[x + sl, 0], [x, H]], np.int32)
        if dr < 0: poly[:, 0] = W - poly[:, 0]; e[:, 0] = W - e[:, 0]
        m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [poly], 255, cv2.LINE_AA); cv2.copyTo(src, m, dst)
        if 0 < u < 1:
            cv2.line(dst, tuple(map(int, e[0])), tuple(map(int, e[1])), (145, 150, 0), 34, cv2.LINE_AA); cv2.line(dst, tuple(map(int, e[0])), tuple(map(int, e[1])), (240, 245, 190), 6, cv2.LINE_AA)

    def head(self, im, b, lt, pill=None, txt=None, y=330):
        if pill is not None:
            k = ease_back((lt - 0.12) / 0.34)
            if lt > 0.12: p = cv2.resize(pill, None, fx=max(0.05, k), fy=max(0.05, k), interpolation=cv2.INTER_LINEAR); S3.over(im, p, (W - p.shape[1]) // 2, y + (pill.shape[0] - p.shape[0]) // 2, min(1, (lt - 0.12) / 0.1))
            y += 92
        if txt is not None and lt > 0.22:
            k = ease_out((lt - 0.22) / 0.35); S3.over(im, txt, 0, y + int(34 * (1 - k)), k)

    def s_exo(self, im, b, t, lt):
        s = b.s; seq = b.seq; tt = max(0, lt - 0.35)
        k = ease_out((lt - 0.05) / 0.45)
        seq.draw(im, tt, cx=b.cx + int(50 * (1 - k) * -b.dir), alpha=min(1, lt / 0.2))
        self.head(im, b, lt, b.pill, b.cue)
        rx = 860; F = self.F
        if b.wide:
            if b.sets is not None and lt > 0.5: k = ease_back((lt - 0.5) / 0.3); S3.over(im, b.sets, (W - b.sets.shape[1]) // 2, min(b.top + 30, S3.FEET - seq.h - 110) + int(20 * (1 - k)), min(1, (lt - 0.5) / 0.15))
            return
        y = 690
        if s.get("tempo"):
            d, u = s["tempo"]; q = tt % (d + u); down = q < d; n = int(q if down else q - d) + 1; fr_ = (q if down else q - d) % 1
            f = F("800", int(200 * (1 + 0.22 * (1 - ease_out(fr_ / 0.25))))); L = Image.new("RGBA", (380, 330)); D = ImageDraw.Draw(L); w = D.textlength(str(n), font=f)
            D.text((190 - w / 2, 20), str(n), font=f, fill=TEAL_L + (255,)); f2 = F("700", 40); la = "descente" if down else "remontée"; w = D.textlength(la, font=f2); D.text((190 - w / 2, 262), la, font=f2, fill=(255, 255, 255, 235))
            S3.over(im, to_bgra(L), rx - 190, y - 60, min(1, lt / 0.3)); self.arrow(im, rx, y + 262, 120, down, (t * 1.5) % 1); y += 425
        elif s.get("arrow") or b.note is not None:
            self.arrow(im, rx, y, 210, s.get("arrow", "down") == "down", (t * 1.3) % 1)
            if b.note is not None: S3.over(im, b.note, rx - W // 2, y + 225, min(1, max(0, (lt - 0.5) / 0.25)))
            y += 225 + (b.note.shape[0] if b.note is not None else 0)
        if b.sets is not None and lt > 0.5: k = ease_back((lt - 0.5) / 0.3); S3.over(im, b.sets, min(rx - b.sets.shape[1] // 2, W - 60 - b.sets.shape[1]), min(y, 1160) + int(24 * (1 - k)), min(1, (lt - 0.5) / 0.15))

    @staticmethod
    def arrow(im, x, y, L, down, ph):
        a, c = (y, y + L) if down else (y + L, y); col = (212, 222, 70); lay = im.copy()
        cv2.line(lay, (x, a), (x, c), col, 10, cv2.LINE_AA); s = 1 if down else -1
        cv2.polylines(lay, [np.array([[x - 32, c - 32 * s], [x, c], [x + 32, c - 32 * s]], np.int32)], False, col, 10, cv2.LINE_AA)
        cv2.circle(lay, (x, int(a + (c - a) * ph)), 13, (255, 255, 255), -1, cv2.LINE_AA); cv2.addWeighted(lay, 0.95, im, 0.05, 0, im)

    def s_stat(self, im, b, t, lt):
        k = ease_out((lt - 0.2) / 0.95); c = (W // 2, 790); R = 300; pc = str(b.s.get("unit", "")).strip() == "%" and b.val <= 100
        for r_, th, a in ((R + 46, 2, 0.35), (R, 26, 0.16)): lay = im.copy(); cv2.circle(lay, c, r_, (212, 222, 70), th, cv2.LINE_AA); cv2.addWeighted(lay, a, im, 1 - a, 0, im)
        ang = 360 * (b.val / 100 if pc else 1) * k
        g = np.zeros((H // 4, W // 4, 3), np.uint8); cv2.ellipse(g, (c[0] // 4, c[1] // 4), (R // 4, R // 4), -90, 0, ang, (150, 156, 20), 9, cv2.LINE_AA); g = cv2.GaussianBlur(g, (0, 0), 7); im[:] = cv2.add(im, cv2.resize(g, (W, H)))
        cv2.ellipse(im, c, (R, R), -90, 0, ang, (175, 182, 10), 28, cv2.LINE_AA)
        e = math.radians(ang - 90); cv2.circle(im, (int(c[0] + R * math.cos(e)), int(c[1] + R * math.sin(e))), 24, (255, 255, 255), -1, cv2.LINE_AA)
        for i in range(40):                                      # graduations qui tournent lentement
            e = i * math.pi / 20 + t * 0.12; q = 1.0 if i % 5 == 0 else 0.5; cv2.line(im, (int(c[0] + (R + 62) * math.cos(e)), int(c[1] + (R + 62) * math.sin(e))), (int(c[0] + (R + 62 + 22 * q) * math.cos(e)), int(c[1] + (R + 62 + 22 * q) * math.sin(e))), (130, 140, 40), 3, cv2.LINE_AA)
        v = b.val * k; n = (f"{v:.{b.dec}f}".replace(".", ",") if b.dec else str(int(round(v)))); unit = str(b.s.get("unit", "")).strip(); txt = b.sign + n
        s1 = 210
        d0 = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
        while s1 > 90 and d0.textlength(txt, font=self.F("800", s1)) + (d0.textlength(unit, font=self.F("800", int(s1 * .5))) + 10 if unit else 0) > 470: s1 -= 6
        f1, f2 = self.F("800", s1), self.F("800", int(s1 * 0.5)); w1 = d0.textlength(txt, font=f1); w2 = d0.textlength(unit, font=f2) + 10 if unit else 0
        L = Image.new("RGBA", (640, 340)); D = ImageDraw.Draw(L); x = (640 - w1 - w2) / 2; a1, a2 = f1.getmetrics()[0], f2.getmetrics()[0]; yb = 170 + int(s1 * 0.36)
        D.text((x, yb - a1), txt, font=f1, fill="white")
        if unit: D.text((x + w1 + 10, yb - a2), unit, font=f2, fill=TEAL_L + (255,))
        L = to_bgra(L); pu = 1 + 0.10 * math.exp(-max(0, lt - 1.1) * 7) * (1 if lt > 1.1 else 0); L = cv2.resize(L, None, fx=pu, fy=pu); S3.over(im, L, c[0] - L.shape[1] // 2, c[1] - L.shape[0] // 2, min(1, lt / 0.25))
        if lt > 0.45: q = ease_out((lt - 0.45) / 0.35); S3.over(im, b.lab, 0, 1185 - b.lab.shape[0] // 2 + 30 + int(36 * (1 - q)), q)

    def s_compare(self, im, b, t, lt):
        self.head(im, b, lt, None, b.lab, 330); mx = max(b.vals) or 1; base = 1195; top = 655 + 80 * max(0, (b.lab.shape[0] - 60) // int(66 * 1.22) - 1); bw, dx, dy = 210, 62, 40
        for i, v in enumerate(b.vals):
            u = ease_back((lt - 0.35 - i * 0.45) / 0.6) if lt > 0.35 + i * 0.45 else 0; h = int((base - top) * v / mx * u); x = 210 + i * 390
            hot = i == 1; fc, sc_, tc = ((150, 156, 0), (98, 102, 0), (212, 222, 70)) if hot else ((128, 122, 116), (84, 80, 76), (176, 170, 164))
            if h > 4:
                rf = min(110, h); g_ = np.linspace(0.22, 0, rf, dtype=np.float32)[:, None, None]; ro = im[base:base + rf, x:x + bw]; ro[:] = np.clip(ro + np.array(fc, np.float32) * g_, 0, 255).astype(np.uint8)
                P = lambda *q: np.array(q, np.int32); y = base - h
                cv2.fillPoly(im, [P((x + bw, y), (x + bw + dx, y - dy), (x + bw + dx, base - dy), (x + bw, base))], sc_, cv2.LINE_AA)
                cv2.fillPoly(im, [P((x, y), (x + dx, y - dy), (x + bw + dx, y - dy), (x + bw, y))], tc, cv2.LINE_AA)
                gr = np.linspace(1.12, 0.62, h, dtype=np.float32)[:, None, None]; im[y:base, x:x + bw] = np.clip(np.array(fc, np.float32) * gr, 0, 255).astype(np.uint8)
                val = v * min(1, u); s_ = f"{val:.1f}".replace(".", ",") if v % 1 else str(int(round(val))); L = self.text(f"{'*' if hot else ''}{s_}{' ' if len(b.unit) > 1 else ''}{b.unit}{'*' if hot else ''}", 78, 420)
                S3.over(im, L, x + bw // 2 + dx // 2 - W // 2, y - dy - 128, min(1, u * 2))
            if lt > 0.3 + i * 0.45: S3.over(im, b.names[i], x + bw // 2 + 20 - W // 2, base + 6, min(1, (lt - 0.3 - i * 0.45) / 0.2))

    def s_list(self, im, b, t, lt):
        tot = sum(r.shape[0] + 24 for r in b.rows); y0 = int(max(330, 760 - (tot + b.title.shape[0] + 20) / 2)); self.head(im, b, lt, None, b.title, y0); y = y0 + b.title.shape[0] + 20; last = max([i for i, x in enumerate(b.its) if t >= x], default=-1)
        for i, (r_, ti) in enumerate(zip(b.rows, b.its)):
            if t >= ti:
                k = ease_back((t - ti) / 0.36); act = i == last
                z = (0.97 + 0.05 * math.exp(-(t - ti) * 5)) if act else 0.95; r2 = cv2.resize(r_, None, fx=z, fy=z, interpolation=cv2.INTER_LINEAR)
                S3.over(im, r2, (W - r2.shape[1]) // 2 + int(b.dir * -260 * (1 - k)), y + (r_.shape[0] - r2.shape[0]) // 2, min(1, (t - ti) / 0.14) * (1.0 if act else 0.62))
            y += r_.shape[0] + 24

    def draw(self, fr, t):
        """éléments posés sur le rush"""
        for b in self.beats:
            if not (b.t0 <= t < b.t1): continue
            lt = t - b.t0; out = (b.t1 - t) / 0.22
            if b.s["type"] == "source":
                S3.over(fr, b.img, 60 - int(90 * (1 - ease_out(lt / 0.35))), 1480, min(1, lt / 0.2, out)); continue
            if b.s["type"] != "chip": continue
            n = len(b.lines); y0 = 640 - n * b.lh // 2
            for i, L in enumerate(b.lines):
                l2 = lt - i * 0.07
                if l2 <= 0: continue
                k = ease_out(l2 / 0.26); z = 1 + 0.9 * (1 - k) + 0.03 * lt; im = cv2.resize(L, None, fx=z, fy=z, interpolation=cv2.INTER_LINEAR)
                if l2 < 0.16: im = cv2.blur(im, (1, int(30 * (1 - l2 / 0.16)) | 1))
                S3.over(fr, im, (W - im.shape[1]) // 2 + int((1 - min(1, max(0, out))) * 160 * b.dir), y0 + i * b.lh - (im.shape[0] - L.shape[0]) // 2, min(1, l2 / 0.1, max(0, out)))

    def full_at(self, t): return any(b.s["type"] in FULL and b.t0 - 0.1 <= t <= b.t1 + 0.1 for b in self.beats)

    def hide_subs(self, t):
        """pas de sous-titre pendant un mot géant : on ne lit pas deux fois la même chose"""
        return any(b.s["type"] == "chip" and b.t0 <= t < b.t1 - 0.15 for b in self.beats)

    def timeline(self):
        return [{"type": b.s["type"], "t0": round(b.t0, 2), "t1": round(b.t1, 2), "plein_ecran": b.s["type"] in FULL,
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
