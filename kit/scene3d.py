#!/usr/bin/env python3
"""Studio 3D Opti' FITNESS (2026-12-25) : décor plein écran + personnage en short, communs aux voix off et aux « 3 exos ».

Stage : sol quadrillé en perspective qui avance, halo teal, poussière lumineuse, léger travelling.
Seq   : lecture d'un exercice à sa VRAIE vitesse (champ "dur" du catalogue) et toujours DANS LE BON SENS.
        Les exercices qui ne bouclent pas (box jump, drop jump, sauts en longueur...) sont joués une fois,
        tenus à la réception, puis relancés en fondu : on ne les lit JAMAIS à l'envers.
"""
import os, json, math, random
import numpy as np, cv2

W, H = 1080, 1920
TEAL = (145, 150, 0)          # BGR de #009691
TEAL_L = (208, 214, 60)       # teal clair (lisible sur fond sombre)
HORIZON, FEET = 1175, 1272


def eo(u): u = min(1, max(0, u)); return 1 - (1 - u) ** 3
def eio(u): u = min(1, max(0, u)); return 4 * u ** 3 if u < .5 else 1 - (-2 * u + 2) ** 3 / 2


class Stage:
    def __init__(self, seed=3, halo_y=930):
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        v = yy / H
        r = np.sqrt(((xx - W / 2) / 560) ** 2 + ((yy - halo_y) / 620) ** 2)
        g = np.clip(1 - r, 0, 1) ** 1.7
        base = np.empty((H, W, 3), np.float32)
        for c, (a, b, h) in enumerate(((15, 26, 92), (13, 27, 98), (8, 8, 6))):      # BGR
            base[:, :, c] = a * (1 - v) + b * v + h * g
        vig = 1 - 0.55 * np.clip(np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 1.7 - 0.45, 0, 1)
        base *= vig[:, :, None]
        base += np.random.default_rng(1).normal(0, 1.1, (H, W, 1)).astype(np.float32)     # tramage : pas de bandes dans le dégradé
        self.base = np.clip(base, 0, 255).astype(np.uint8)
        fog = np.clip((yy - HORIZON) / 330, 0, 1) ** 0.7 * np.clip(1 - np.abs(xx - W / 2) / (W * 0.75), 0, 1) ** 0.6
        fog = np.clip(fog, 0.0, 1) * np.clip(1 - (yy - 1560) / 520, 0.25, 1)
        self.fog = cv2.merge([(fog * 255).astype(np.uint8)] * 3)[HORIZON:]
        hz = np.exp(-((yy - HORIZON) / 5.0) ** 2) * np.exp(-((xx - W / 2) / 330) ** 2)
        self.hline = np.clip(hz[:, :, None] * np.array(TEAL_L, np.float32) * 0.55, 0, 255).astype(np.uint8)
        rng = random.Random(seed)
        self.dust = [(rng.random() * W, rng.random() * H, rng.uniform(0.35, 1), rng.random() * 6.28) for _ in range(46)]

    def frame(self, t, speed=0.45):
        fr = self.base.copy()
        hh = H - HORIZON; g = np.zeros((hh, W, 3), np.uint8)
        cx = W / 2 + 26 * math.sin(t * 0.5)
        for k in range(-13, 14):
            cv2.line(g, (int((cx + k * 26) * 16), 0), (int((cx + k * 330) * 16), hh * 16), TEAL_L, 2, cv2.LINE_AA, 4)
        ph = (t * speed) % 1.0
        for k in range(1, 16):
            z = k - ph
            if z <= 0.05: continue
            y = int(hh * 0.92 / z)
            if y < hh: cv2.line(g, (0, y), (W, y), TEAL_L, 3 if z < 2 else 2, cv2.LINE_AA)
        g = cv2.multiply(g, self.fog, scale=1 / 255 * 0.62)
        fr[HORIZON:] = cv2.add(fr[HORIZON:], g)
        fr = cv2.add(fr, self.hline)
        for x, y, z, p in self.dust:
            yy = (y - t * 34 * z) % H; xx = (x + 22 * math.sin(t * 0.7 + p)) % W
            a = 0.35 + 0.35 * math.sin(t * 1.7 + p)
            c = tuple(int(v * a * z) for v in TEAL_L)
            cv2.circle(fr, (int(xx * 8), int(yy * 8)), int((1.2 + 2.6 * z) * 8), tuple(min(255, int(b) + v) for b, v in zip(fr[int(yy) % H, int(xx) % W], c)), -1, cv2.LINE_AA, 3)
        return fr


def over(frame, ov, x, y, alpha=1.0):
    """colle un calque BGRA prémultiplié=non sur frame BGR"""
    h, w = ov.shape[:2]; FH, FW = frame.shape[:2]
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(FW, x + w), min(FH, y + h)
    if x1 <= x0 or y1 <= y0 or alpha <= 0.01: return
    o = ov[y0 - y:y1 - y, x0 - x:x1 - x]
    a = (o[:, :, 3:4].astype(np.uint16) * int(min(1, alpha) * 256)) >> 8
    roi = frame[y0:y1, x0:x1]
    roi[:] = ((roi.astype(np.uint16) * (255 - a) + o[:, :, :3].astype(np.uint16) * a) // 255).astype(np.uint8)


class Seq:
    """un exercice du catalogue ; get(t) -> (image BGRA, opacité)"""
    _cat = {}

    @classmethod
    def catalogue(cls, kit):
        if kit not in cls._cat:
            cls._cat[kit] = {e["id"]: e for e in json.load(open(os.path.join(kit, "mascotte", "catalogue.json")))}
        return cls._cat[kit]

    def __init__(self, kit, id_, box_w=860, box_h=800, tempo=None, speed=1.0):
        e = self.catalogue(kit)[id_]; self.e = e
        sh = cv2.imread(os.path.join(kit, "mascotte", e["file"]), cv2.IMREAD_UNCHANGED)
        n, w, h = e["frames"], e["w"], e["h"]
        self.k = k = min(box_h / h, box_w / w); self.w, self.h = int(w * k), int(h * k)
        raw = []
        for i in range(n):
            r, c = divmod(i, e.get('cols', n)); f = sh[r * h:(r + 1) * h, c * w:(c + 1) * w].astype(np.float32)
            f[:, :, :3] *= f[:, :, 3:4] / 255          # prémultiplié : bords propres à l'agrandissement
            raw.append(f)
        self.loop = e.get("loop", True); self.dur = float(e.get("dur", 2.0)) / speed; self.tempo = tempo
        seq = []
        dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        gray = [np.clip(f[:, :, :3].mean(2) * 0.75 + f[:, :, 3] * 0.25, 0, 255).astype(np.uint8) for f in raw]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        fluide = n / float(e.get('dur', 2.0)) >= 22        # assez d'images calculées : rien à interpoler
        for i in range(n):                              # image intermédiaire par flot optique : mouvement fluide à 30 i/s
            seq.append(raw[i])
            if fluide: continue
            j = i + 1 if i + 1 < n else (0 if self.loop else None)
            if j is None: break
            fa = dis.calc(gray[i], gray[j], None); fb = dis.calc(gray[j], gray[i], None)
            A = cv2.remap(raw[i], xx - 0.5 * fa[:, :, 0], yy - 0.5 * fa[:, :, 1], cv2.INTER_LINEAR)
            B = cv2.remap(raw[j], xx - 0.5 * fb[:, :, 0], yy - 0.5 * fb[:, :, 1], cv2.INTER_LINEAR)
            seq.append((A + B) * 0.5 if np.abs(A - B)[:, :, 3].mean() < 2.2 else raw[i])     # flot incohérent : pas d'image fantôme
        self.fr = []
        for f in seq:
            f = cv2.resize(f, (self.w, self.h), interpolation=cv2.INTER_CUBIC)
            f = np.clip(f + 0.35 * (f - cv2.GaussianBlur(f, (0, 0), 1.6)), 0, 255)
            a = f[:, :, 3:4]; f[:, :, :3] = np.where(a > 1, f[:, :, :3] * 255 / np.maximum(a, 1), 0)
            self.fr.append(np.clip(f, 0, 255).astype(np.uint8))
        self.n = len(self.fr)

    def get(self, t):
        t = max(0.0, t)
        if self.tempo and self.loop:                    # [descente, remontée] en secondes
            d, u = self.tempo; tt = t % (d + u)
            p = 0.5 * tt / d if tt < d else 0.5 + 0.5 * (tt - d) / u
            return self.fr[int(p * self.n) % self.n], 1.0
        if self.loop: return self.fr[int((t % self.dur) / self.dur * self.n) % self.n], 1.0
        cyc = self.dur + 0.55; tt = t % cyc             # joué une fois, tenu, puis relancé en fondu (jamais à l'envers)
        i = min(self.n - 1, int(tt / self.dur * self.n))
        a = min(1.0, (cyc - tt) / 0.16)
        if t > cyc: a = min(a, tt / 0.16)
        return self.fr[i], a

    def draw(self, fr, t, cx=W // 2, feet=FEET, alpha=1.0, zoom=1.0):
        im, a = self.get(t); a *= alpha
        if abs(zoom - 1) > 0.003: im = cv2.resize(im, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_LINEAR)
        h, w = im.shape[:2]; x, y = int(cx - w / 2), int(feet - h)
        # ombre de contact : silhouette aplatie et floutée
        sh = cv2.resize(im[int(h * 0.45):, :, 3], (w, 46)); pad = cv2.copyMakeBorder(sh, 40, 40, 60, 60, cv2.BORDER_CONSTANT)
        pad = cv2.GaussianBlur(cv2.resize(pad, None, fx=0.25, fy=0.25), (0, 0), 5); pad = cv2.resize(pad, (w + 120, 126))
        S = np.zeros((126, w + 120, 4), np.uint8); S[:, :, 3] = (pad * 0.75).astype(np.uint8); over(fr, S, x - 60, feet - 72, a)
        # reflet sur le sol
        rh = min(190, h); rf = im[h - rh:][::-1].copy()
        rf[:, :, 3] = (rf[:, :, 3] * np.linspace(0.20, 0, rh, dtype=np.float32)[:, None]).astype(np.uint8); over(fr, rf, x, feet - 8, a)
        over(fr, im, x, y, a)
        return x, y, w, h
