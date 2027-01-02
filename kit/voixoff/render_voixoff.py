#!/usr/bin/env python3
"""Montage voix off Opti' FITNESS, style « Rider ciné » (20 s - 1 min).

Usage : python3 render_voixoff.py spec.json
spec.json :
{
  "voice": "voix_finale.wav",          # voix déjà traitée (opti.py voice), commence par « Rider, »
  "script": "Rider, tes cuisses ...",  # texte exact dit par la voix (sous-titres)
  "keywords": ["cuisses", "freinant"], # mots en #009691 (2 ou 3 reçoivent un effet plus marqué)
  "hook": "Tes cuisses brûlent\\ndès la *3e descente* ?",  # texte du hook en haut (0-3 s)
  "title": "Rideur, Rideuse ?",        # titre au-dessus du hook (par défaut)
  "cta_text": "Commente *ATHLETE*\\net on construit ton programme",   # texte du CTA final (par défaut)
  "cover_clip": {"path": "c1.mp4", "t": 2.5},   # image de fond de la couverture (conseillé : rider net, en pleine action)
  "cover": "POURQUOI TES *CUISSES* BRÛLENT EN SKI",
  "clips": [{"path": "c1.mp4", "start": 0}, ...],          # rushs dans l'ordre d'apparition
  "music": "energique_7.mp3", "avatar": "avatar.jpg",
  "sfx_dir": "~/opti/sfx", "kit": "chemin/vers/kit (render_type1.py, polices)",
  "out": "reel.mp4", "seed": 3,
  "niveau": "masterclass",             # facultatif : exigences renforcées (4 vidéos par semaine)
  "motion": [...]                      # cartes de motion design : voir motion.py (4 à 7 beats)
}
Produit reel.mp4 (couverture intégrée) et reel_cover.jpg, plus reel_timeline.json.
"""
import json, os, re, subprocess, sys, random, math, difflib, unicodedata
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
ACCENT = (0, 150, 145)
SUB_Y = 1390          # centre des sous-titres (sous les pieds du personnage, au-dessus de la zone basse Instagram)
HOOK_Y = 1010
T_HOOK = 3.0          # le hook reste 3 s, image assombrie ; les sous-titres démarrent après


def sh(*a, **k):
    return subprocess.run(list(a), check=True, **k)


def probe_dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def ease_io(u):
    u = min(1, max(0, u)); return 4 * u ** 3 if u < .5 else 1 - (-2 * u + 2) ** 3 / 2


def ease_out(u):
    u = min(1, max(0, u)); return 1 - (1 - u) ** 3


def ease_back(u):
    u = min(1, max(0, u)); c = 1.6; return 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2


def norm(w):
    w = unicodedata.normalize("NFD", w.lower()); w = "".join(c for c in w if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", w)


# ---------- 1. temps des mots ----------
def word_times(voice, script):
    from faster_whisper import WhisperModel
    m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=2)
    import librosa
    audio, _ = librosa.load(voice, sr=16000)
    toks = script.split()
    dur = len(audio) / 16000.0
    # Whisper donne parfois des horodatages écrasés (tous les mots au même instant) :
    # on essaie plusieurs réglages et on garde celui dont les mots sont bien étalés dans le temps.
    best, best_sc = None, -1
    for prompt in (script, None, script):
        segs, _ = m.transcribe(audio, language="fr", word_timestamps=True, initial_prompt=prompt,
                               vad_filter=False, condition_on_previous_text=False, temperature=0.0)
        h = [(w.word.strip(), float(w.start), float(w.end)) for s in segs for w in s.words]
        if not h:
            continue
        starts = [x[1] for x in h]
        uniq = len({round(s, 1) for s in starts}) / len(h)
        span = (max(starts) - min(starts)) / max(1.0, dur)
        sc = uniq * min(1.0, span / 0.8) * min(1.0, len(h) / max(1, len(toks)))
        if sc > best_sc:
            best, best_sc = h, sc
        if uniq > 0.9 and span > 0.8:
            break
    hyp = best or []
    A = [norm(t) for t in toks]; B = [norm(h[0]) for h in hyp]
    times = [None] * len(toks)
    for blk in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        tag, i1, i2, j1, j2 = blk
        if tag in ("equal", "replace") and j2 > j1:
            for k in range(i1, i2):
                j = j1 + min(j2 - j1 - 1, int((k - i1) * (j2 - j1) / max(1, i2 - i1)))
                times[k] = (hyp[j][1], hyp[j][2])
    # interpolation des mots non trouvés
    known = [i for i, t in enumerate(times) if t]
    for i in range(len(toks)):
        if times[i] is None:
            prv = max([k for k in known if k < i], default=None); nxt = min([k for k in known if k > i], default=None)
            a = times[prv][1] if prv is not None else 0.0
            b = times[nxt][0] if nxt is not None else a + 0.35
            n = (nxt if nxt is not None else i + 1) - (prv if prv is not None else -1)
            pos = i - (prv if prv is not None else -1)
            t0 = a + (b - a) * (pos - 1) / n; times[i] = (t0, t0 + (b - a) / n)
    return [(toks[i], times[i][0], times[i][1]) for i in range(len(toks))]


def blocks_from_words(words, keywords):
    kw = {norm(k) for k in keywords}
    out, cur = [], []
    for i, (w, s, e) in enumerate(words):
        cur.append((w, s, e))
        nxt_gap = words[i + 1][1] - e if i + 1 < len(words) else 1
        punct = bool(re.search(r"[,.;:!?…]$", w))
        chars = sum(len(x[0]) for x in cur)
        if len(cur) >= 4 or punct or chars > 16 or nxt_gap > 0.35 or (len(cur) >= 2 and chars > 12):
            out.append(cur); cur = []
    if cur: out.append(cur)
    B = []
    for b in out:
        B.append({"words": [x[0] for x in b], "start": b[0][1], "end": b[-1][2],
                  "kw": [norm(x[0]) in kw for x in b]})
    for i in range(len(B) - 1):
        B[i]["end"] = min(max(B[i]["end"], B[i]["start"] + 0.35), B[i + 1]["start"])
    return B


# ---------- 2. texte ----------
class Txt:
    def __init__(self, kit):
        self.kit = kit
    def f(self, w, s):
        return ImageFont.truetype(os.path.join(self.kit, f"Poppins-{w}.ttf"), s)

    def block(self, words, kws, size=78, upper=False):
        """Bloc de sous-titre : une ligne (2 si trop long), contour noir, mots clés en accent."""
        font = self.f("800", size)
        words = [w.upper() if upper else w for w in words]
        d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        sp = d.textlength(" ", font=font)
        lines, cur, wl = [], [], 0
        for w, k in zip(words, kws):
            tw = d.textlength(w, font=font)
            if cur and wl + sp + tw > 780:  # reste hors des zones rouges (UI Instagram à droite)
                lines.append(cur); cur, wl = [], 0
            cur.append((w, k, tw)); wl += (sp if len(cur) > 1 else 0) + tw
        lines.append(cur)
        lh = int(size * 1.18)
        im = Image.new("RGBA", (W, lh * len(lines) + 40), (0, 0, 0, 0))
        dd = ImageDraw.Draw(im)
        for li, ln in enumerate(lines):
            tot = sum(x[2] for x in ln) + sp * (len(ln) - 1); x = (W - tot) / 2; y = 20 + li * lh
            for w, k, tw in ln:
                dd.text((x + 3, y + 6), w, font=font, fill=(0, 0, 0, 120))
                dd.text((x, y), w, font=font, fill=ACCENT + (255,) if k else (255, 255, 255, 255),
                        stroke_width=7, stroke_fill=(0, 0, 0, 255))
                x += tw + sp
        return im

    def rich(self, text, size, maxw=940):
        """Texte avec *mots* en accent, plusieurs lignes (\\n)."""
        font = self.f("800", size); d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        lines = text.split("\n"); lh = int(size * 1.2)
        im = Image.new("RGBA", (W, lh * len(lines) + 40), (0, 0, 0, 0)); dd = ImageDraw.Draw(im)
        for li, line in enumerate(lines):
            parts = re.split(r"(\*[^*]+\*)", line)
            segs = [(p.strip("*"), p.startswith("*")) for p in parts if p]
            tot = sum(d.textlength(s, font=font) for s, _ in segs); x = (W - tot) / 2; y = 20 + li * lh
            for s, k in segs:
                dd.text((x + 3, y + 6), s, font=font, fill=(0, 0, 0, 130))
                dd.text((x, y), s, font=font, fill=ACCENT + (255,) if k else (255, 255, 255, 255),
                        stroke_width=7, stroke_fill=(0, 0, 0, 255))
                x += d.textlength(s, font=font)
        return im


def to_bgra(im):
    a = np.asarray(im, np.uint8); return np.ascontiguousarray(a[:, :, [2, 1, 0, 3]])


def over(frame, ov, x, y, alpha=1.0):
    """Colle un calque BGRA (numpy) sur frame (BGR uint8) en (x,y), avec opacité."""
    h, w = ov.shape[:2]
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0 or alpha <= 0: return
    o = ov[y0 - y:y1 - y, x0 - x:x1 - x]
    a = (o[:, :, 3:4].astype(np.uint16) * int(alpha * 256)) >> 8
    roi = frame[y0:y1, x0:x1]
    roi[:] = ((roi.astype(np.uint16) * (255 - a) + o[:, :, :3].astype(np.uint16) * a) // 255).astype(np.uint8)


def scale_layer(ov, s):
    if abs(s - 1) < 1e-3: return ov
    h, w = ov.shape[:2]
    return cv2.resize(ov, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_LINEAR)


# ---------- 3. plan de montage ----------
MOVES = ["push", "pull", "slide_l", "slide_r", "drift", "push_r", "pull_l"]


def plan(blocks, total, nclips, rng, cta0=None):
    """Coupes calées sur les débuts de blocs de sous-titres, durées variées (pas de métronome)."""
    starts = sorted({round(b["start"], 3) for b in blocks if b["start"] > 0.6})
    targets = [1.3, 2.4, 0.9, 2.8, 1.6, 2.0, 1.1, 2.6, 1.4, 1.8, 0.8, 2.2]
    rng.shuffle(targets)
    cuts, t, k = [0.0], 0.0, 0
    while True:
        tgt = t + targets[k % len(targets)]; k += 1
        lim = (cta0 - 0.7) if cta0 else total - 3.6
        cand = [s for s in starts if s >= tgt - 0.25 and s > t + 0.75 and s <= lim]
        if not cand: break
        t = cand[0]; cuts.append(t)
    if cta0 and cta0 - cuts[-1] > 0.6: cuts.append(cta0)
    cuts.append(total)
    segs, last_move = [], None
    trans_pool = ["cut", "whip", "cut", "zoom", "whip", "cut", "slide", "cut", "whip", "zoom"]
    counts = {}
    for i in range(len(cuts) - 1):
        mv = rng.choice([m for m in MOVES if m != last_move]); last_move = mv
        tr = "cut"
        if i > 0:
            for _ in range(10):
                c = rng.choice(trans_pool)
                if counts.get(c, 0) < 3 and (not segs or segs[-1]["trans"] != c or c == "cut"):
                    tr = c; break
            counts[tr] = counts.get(tr, 0) + 1
        segs.append({"t0": cuts[i], "t1": cuts[i + 1], "clip": i % nclips, "move": mv,
                     "amp": rng.uniform(0.6, 1.0), "trans": tr})
    return segs


def cam(move, u, amp):
    """Renvoie (zoom, dx, dy) pour le mouvement de caméra virtuel au temps relatif u (0..1)."""
    e = ease_io(u); a = amp
    if move == "push": return 1.04 + 0.09 * a * e, 0, 0
    if move == "pull": return 1.13 * 1 - 0.09 * a * e, 0, 0
    if move == "slide_l": return 1.12, 50 * a * (1 - 2 * e), 0
    if move == "slide_r": return 1.12, -50 * a * (1 - 2 * e), 0
    if move == "push_r": return 1.05 + 0.07 * a * e, -30 * a * e, 0
    if move == "pull_l": return 1.12 - 0.07 * a * e, 30 * a * e, 0
    return 1.07, 8 * math.sin(u * 5.1) * a, 6 * math.sin(u * 3.7 + 1) * a   # drift épaule


# ---------- 4. lecture des rushs ----------
class Reader:
    def __init__(self, path, start):
        self.path, self.pos = path, start
        self.dur = probe_dur(path); self.p = None

    def open(self, t):
        if self.p: self.p.kill()
        t = t % max(0.5, self.dur - 0.2)
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", self.path, "-vf",
                                   f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},"
                                   f"eq=saturation=1.05:contrast=1.03", "-f", "rawvideo", "-pix_fmt", "bgr24",
                                   "-"], stdout=subprocess.PIPE)
        self.left = int((self.dur - t) * FPS) - 1

    def frame(self):
        if self.left <= 0: self.open(0)
        b = self.p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            self.open(0); b = self.p.stdout.read(W * H * 3)
        self.left -= 1
        return np.frombuffer(b, np.uint8).reshape(H, W, 3).copy()


def warp(fr, z, dx, dy, blur_x=0):
    M = np.float32([[z, 0, (1 - z) * W / 2 + dx], [0, z, (1 - z) * H / 2 + dy]])
    out = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if blur_x > 2:
        k = int(blur_x) | 1
        sm = cv2.resize(out, (W // 4, H // 4)); sm = cv2.blur(sm, (max(3, k // 4) | 1, 1))
        out = cv2.resize(sm, (W, H), interpolation=cv2.INTER_LINEAR)
    return out


# ---------- 5. rendu ----------
def main():
    S = json.load(open(sys.argv[1]))
    rng = random.Random(S.get("seed", 3))
    kit = os.path.expanduser(S["kit"]); sys.path.insert(0, kit)
    import render_type1 as R1
    out = os.path.abspath(S["out"]); tmp = out + ".tmp"; os.makedirs(tmp, exist_ok=True)
    v_at = 0.15
    vdur = probe_dur(S["voice"])
    words = word_times(S["voice"], S["script"])
    words = [(w, s + v_at, e + v_at) for w, s, e in words]
    blocks = blocks_from_words(words, S.get("keywords", []))
    v_end = words[-1][2]
    cta0 = v_end + 0.25
    total = round(cta0 + 3.0, 2)
    segs = plan(blocks, total, len(S["clips"]), rng, cta0)

    T = Txt(kit)
    # 2 ou 3 blocs « forts » (mot clé) reçoivent l'effet cinétique marqué
    strong = [i for i, b in enumerate(blocks) if any(b["kw"])]
    strong = set(rng.sample(strong, min(3, len(strong))))
    for i, b in enumerate(blocks):
        b["img"] = to_bgra(T.block(b["words"], b["kw"], size=84 if i in strong else 76))
        b["strong"] = i in strong
    def fit(txt, size, maxw=860):
        from motion import wrap
        d = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
        while size > 60 and any(d.textlength(l.replace("*", ""), font=T.f("800", size)) > maxw for l in wrap(txt.replace("\n", " "), T.f("800", size), maxw).split("\n")): size -= 2
        return to_bgra(T.rich(wrap(txt.replace("\n", " "), T.f("800", size), maxw), size))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    hook_img = fit(S["hook"], 88) if S.get("hook") else None
    title_img = to_bgra(T.rich("*" + S.get("title", "Rideur, Rideuse ?") + "*", 92))
    cta_img = to_bgra(T.rich(S.get("cta_text", "Commente *ATHLETE*\net on construit\nton programme"), 78))
    # motion design (cartes animées : chiffres, exos mascotte, listes, comparaisons, pastilles, source)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from motion import Motion
    MO = Motion(S.get("motion", []), words, blocks, kit, T_HOOK + 0.1, cta0 - 0.15, S.get("sfx_dir"))
    # standard de montage (LISEZMOI.md) : le rendu refuse un montage trop pauvre
    if not S.get("force"):
        tl = MO.timeline(); full = [b for b in tl if b["plein_ecran"]]; part = sum(b["t1"] - b["t0"] for b in full) / total; pb = []
        nd = len({os.path.basename(c["path"]) for c in S["clips"]})
        if nd < 7: pb.append(f"{nd} rushs différents : il en faut 7 à 10")
        if len(full) < 3: pb.append(f"{len(full)} scène(s) plein écran : il en faut 3 à 5 (exo, stat, compare, list)")
        if not 0.28 <= part <= 0.58: pb.append(f"scènes plein écran = {part:.0%} de la vidéo : viser 35 à 55 %")
        if not any(b["type"] == "chip" for b in tl): pb.append("aucun mot géant (chip)")
        if S.get("niveau") == "masterclass":     # mardi, jeudi, samedi, dimanche (LISEZMOI.md)
            if nd < 9: pb.append(f"masterclass : {nd} rushs différents, il en faut 9 à 12")
            if len(full) < 4: pb.append(f"masterclass : {len(full)} scènes plein écran, il en faut 4 ou 5")
            if len({b["type"] for b in full}) < 3: pb.append("masterclass : au moins 3 types de scènes plein écran différents")
            if not S.get("cover_clip"): pb.append("masterclass : cover_clip obligatoire")
        if pb: raise SystemExit("[standard de montage] à corriger dans spec.json : " + " ; ".join(pb) + "  (voir kit/voixoff/LISEZMOI.md)")
    if not S.get("motion"): print("[motion] aucun beat dans le spec : pastilles automatiques sur les mots clés")

    # CTA (reprend celui du format type 1)
    av = to_bgra(R1.circle_avatar(S["avatar"], 230)); cur = to_bgra(R1.cursor_img(1.3))
    btn_font = T.f("700", 46)
    click = cta0 + 1.15

    # finition : vignette + grain
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    vig = np.clip(1 - 0.28 * np.clip(r - 0.55, 0, 1) ** 1.6, 0, 1)
    vig = cv2.merge([vig, vig, vig])

    vig8 = (vig * 255).astype(np.uint8); grain = []
    for q in range(8):
        g = np.random.default_rng(q).normal(0, 5.0, (H // 2, W // 2)).astype(np.float32); g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
        grain.append(tuple(cv2.merge([np.clip(k * g, 0, 255).astype(np.uint8)] * 3) for k in (-1, 1)))
    acc, raw = 0.0, None
    readers = [Reader(os.path.expanduser(c["path"]), c.get("start", 0)) for c in S["clips"]]
    offs = [c.get("start", 0) for c in S["clips"]]
    nfr = int(round(total * FPS))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-maxrate", "9M", "-bufsize", "18M",
                            "-pix_fmt", "yuv420p", os.path.join(tmp, "video.mp4")], stdin=subprocess.PIPE)
    seg_i = -1; prev_last = None; sfx = []
    # image de couverture : uniquement un plan de rush (jamais une scène 3D ni une transition)
    libre = [i for i in range(int(3.1 * FPS), int((cta0 - 0.3) * FPS)) if not MO.full_at(i / FPS) and all(abs(i / FPS - g_["t0"]) > 0.25 for g_ in segs)] or list(range(30, 60))
    cover_fi = sorted({libre[int((k + 0.5) * len(libre) / 14)] for k in range(14)})
    grain_seed = np.random.default_rng(7)
    for fi in range(nfr):
        t = fi / FPS
        while seg_i + 1 < len(segs) and t >= segs[seg_i + 1]["t0"] - 1e-6:
            seg_i += 1; sg = segs[seg_i]
            rd = readers[sg["clip"]]
            rd.open(offs[sg["clip"]]); offs[sg["clip"]] += (sg["t1"] - sg["t0"]) + 0.8; acc = 0.0; raw = None
            if sg["trans"] == "whip": sfx.append((sg["t0"] - 0.12, "whoosh"))
            if MO.cover_level(sg["t0"] + 0.05): sfx = [q for q in sfx if abs(q[0] - sg["t0"]) > 0.15]
            elif sg["trans"] == "zoom": sfx.append((sg["t0"] - 0.1, "impact"))
            elif sg["trans"] == "slide": sfx.append((sg["t0"] - 0.08, "swipe"))
        sg = segs[seg_i]; rd = readers[sg["clip"]]
        if MO.cover_level(t):                      # scène plein écran : le rush est caché, on ne le calcule pas
            fr = np.zeros((H, W, 3), np.uint8); MO.draw_full(fr, t)
        else:
            fr = None
        # rampe de vitesse : le plan entre vite puis se pose (sauf le premier et le CTA)
        spd = 1.0 + (1.3 * max(0.0, 1 - (t - sg["t0"]) / 0.35) if seg_i > 0 and t < cta0 and sg["trans"] != "cut" else 0.0)
        acc += spd
        while acc >= 1.0 or raw is None: raw = rd.frame() if fr is None or raw is None else raw; acc -= 1.0
        u = (t - sg["t0"]) / max(0.01, sg["t1"] - sg["t0"])
        z, dx, dy = cam(sg["move"], u, sg["amp"])
        blur = 0
        # transitions d'entrée (motivées, courtes)
        din = t - sg["t0"]
        if sg["trans"] == "whip" and din < 0.2:
            k = 1 - din / 0.2; dx += 260 * k * k; blur = 90 * k
        elif sg["trans"] == "zoom" and din < 0.2:
            k = 1 - din / 0.2; z *= 1 + 0.35 * k * k; blur = 30 * k
        elif sg["trans"] == "slide" and din < 0.17:
            k = 1 - din / 0.17; dx -= 180 * k * k; blur = 50 * k
        # sortie : le plan précédent part dans le sens du whip
        nxt = segs[seg_i + 1] if seg_i + 1 < len(segs) else None
        if nxt and nxt["trans"] == "whip" and nxt["t0"] - t < 0.12:
            k = 1 - (nxt["t0"] - t) / 0.12; dx -= 300 * k * k; blur = max(blur, 110 * k)
        if nxt and nxt["trans"] == "zoom" and nxt["t0"] - t < 0.1:
            k = 1 - (nxt["t0"] - t) / 0.1; z *= 1 + 0.25 * k; blur = max(blur, 25 * k)
        z *= MO.kick(t)
        if fr is None:
            fr = warp(raw, z, dx, dy, blur)
            if blur > 6 and prev_last is not None: fr = cv2.addWeighted(fr, 0.62, prev_last, 0.38, 0)     # traînée fantôme sur les mouvements rapides
            prev_last = fr
            fr = cv2.multiply(fr, vig8, scale=1 / 255)
            fr = cv2.add(cv2.subtract(fr, grain[fi % len(grain)][0]), grain[fi % len(grain)][1])
            MO.draw_full(fr, t)
        if fi in cover_fi: cv2.imwrite(os.path.join(tmp, f"c{cover_fi.index(fi)}.png"), fr)
        # bandes noires brèves sur l'intro
        if t < 1.1:
            bh = int(150 * (1 - ease_io(max(0, t - 0.55) / 0.55)))
            if bh > 0: fr[:bh] = 0; fr[H - bh:] = 0
        # hook : titre + hook au centre, rush assombri (comme la voix off du 13 décembre)
        if hook_img is not None and t < T_HOOK:
            dim = 0.42 * min(1, max(0, (T_HOOK - t) / 0.3)); fr = cv2.convertScaleAbs(fr, alpha=1 - dim)
            out_ = min(1, max(0, (T_HOOK - t) / 0.22))
            if t >= 0.07:
                u = (t - 0.07) / 0.25; im = scale_layer(title_img, 0.5 + 0.5 * ease_back(u)); over(fr, im, (W - im.shape[1]) // 2, 330 - im.shape[0] // 2, min(1, u * 2.5) * out_)
            # hook lisible dès la 1re image (rétention, 2027-01-02)
            k = ease_out(t / 0.22); im = scale_layer(hook_img, (1.10 - 0.10 * k) * (1 + 0.012 * t)); over(fr, im, (W - im.shape[1]) // 2, HOOK_Y - im.shape[0] // 2, out_)
        # cartes de motion design (sous les sous-titres)
        MO.draw(fr, t)
        # sous-titres
        for b in blocks:
            if b["start"] - 0.02 <= t < b["end"] and T_HOOK - 0.05 <= t < cta0 and (b["start"] > T_HOOK - 0.12 or hook_img is None) and not MO.hide_subs(t):
                d = t - b["start"]; n = 7 / FPS
                if b["strong"]:
                    k = ease_back(d / (8 / FPS)); s = 0.6 + 0.4 * k; a = min(1, d / n + 0.3)
                    im = scale_layer(b["img"], s)
                    over(fr, im, (W - im.shape[1]) // 2, SUB_Y - im.shape[0] // 2, a)
                else:
                    k = ease_out(d / n); a = min(1, d / n + 0.2)
                    side = 1 if (segs[seg_i]["move"] in ("slide_l", "pull_l")) else -1
                    over(fr, b["img"], int(side * 40 * (1 - k)), SUB_Y - b["img"].shape[0] // 2 + int(14 * (1 - k)), a)
        # CTA
        if t >= cta0:
            fr = cv2.convertScaleAbs(fr, alpha=1 - 0.55 * min(1, (t - cta0) / 0.25))
            kt = ease_out((t - cta0) / 0.35); over(fr, cta_img, 0, 590 - cta_img.shape[0] // 2 + int(30 * (1 - kt)), kt)
            k = ease_back((t - cta0) / 0.4); s = max(0.01, k)
            im = scale_layer(av, s)
            over(fr, im, 240 + (av.shape[1] - im.shape[1]) // 2, 860 + (av.shape[0] - im.shape[0]) // 2)
            kb = ease_out((t - cta0 - 0.2) / 0.35)
            if kb > 0:
                pil = Image.new("RGBA", (420, 140), (0, 0, 0, 0)); d = ImageDraw.Draw(pil)
                done = t >= click; press = 0.92 if click <= t < click + 0.12 else 1.0
                bw, bh = 330 * press, 96 * press; x0 = (330 - bw) / 2 + 10; y0 = (96 - bh) / 2 + 10
                d.rounded_rectangle((x0 + 4, y0 + 8, x0 + bw + 4, y0 + bh + 8), radius=bh / 2, fill=(0, 0, 0, 90))
                d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=bh / 2,
                                    fill=(235, 240, 240, 255) if done else ACCENT + (255,))
                lab = "Abonné" if done else "S'abonner"; tw = d.textlength(lab, font=btn_font)
                d.text((x0 + (bw - tw) / 2, y0 + bh / 2 - 31), lab, font=btn_font,
                       fill=(20, 30, 32, 255) if done else (255, 255, 255, 255))
                over(fr, to_bgra(pil), 510 + int((1 - kb) * 60), 925, kb)
            if t >= cta0 + 0.35:
                km = ease_out((t - cta0 - 0.35) / 0.8)
                cx = 980 + (520 + 330 * 0.62 - 980) * km; cy = 1350 + (935 + 96 * 0.55 - 1350) * km
                c = cur if not (click <= t < click + 0.12) else scale_layer(cur, 0.85)
                over(fr, c, int(cx), int(cy))
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait()
    for r_ in readers:
        if r_.p: r_.p.kill()

    # ---------- 6. audio ----------
    # ambiance : vrai son des rushs, segment par segment, comme l'image
    amb_parts = []; offs2 = [c.get("start", 0) for c in S["clips"]]
    for k, sg in enumerate(segs):
        c = S["clips"][sg["clip"]]; p = os.path.join(tmp, f"a{k}.wav"); d_ = sg["t1"] - sg["t0"]
        src = os.path.expanduser(c["path"]); st = offs2[sg["clip"]] % max(0.5, probe_dur(src) - 0.2)
        offs2[sg["clip"]] += d_ + 0.8
        has_a = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                                "-of", "csv=p=0", src], capture_output=True, text=True).stdout.strip()
        if not has_a:  # rush sans piste audio : silence de même durée
            sh("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{d_:.3f}", p)
        else:
            sh("ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-ss", f"{st:.3f}", "-i", src, "-t", f"{d_:.3f}",
               "-vn", "-ac", "2", "-ar", "48000", "-af", "afade=t=in:d=0.03,afade=t=out:st=%.3f:d=0.04" % max(0, d_ - 0.04), p)
        amb_parts.append(p)
    lst = os.path.join(tmp, "amb.txt"); open(lst, "w").write("".join(f"file '{p}'\n" for p in amb_parts))
    amb = os.path.join(tmp, "amb.wav")
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", amb)
    voice_pad = os.path.join(tmp, "voice.wav")
    sh("ffmpeg", "-v", "error", "-y", "-i", S["voice"], "-af", f"adelay={int(v_at*1000)}:all=1,apad",
       "-t", f"{total:.3f}", "-ar", "48000", "-ac", "2", voice_pad)
    sd = os.path.expanduser(S.get("sfx_dir", "~/opti/sfx"))
    lib = {"whoosh": ["whoosh_court.wav", "swipe.wav"], "impact": ["impact.wav", "sub_drop.wav"],
           "swipe": ["swipe.wav", "whoosh_court.wav"]}
    sfx_args = []; last = None
    for t_, kind in sfx:
        opts = [f for f in lib[kind] if os.path.exists(os.path.join(sd, f))]
        if not opts: continue
        f = opts[0] if opts[0] != last or len(opts) == 1 else opts[1]; last = f
        sfx_args += ["--sfx", f"{max(0, t_):.2f}:{os.path.join(sd, f)}:{rng.choice([-12, -14, -15, -16])}"]
    if hook_img is not None and os.path.exists(os.path.join(sd, "swipe.wav")):
        sfx_args += ["--sfx", f"0.18:{os.path.join(sd, 'swipe.wav')}:-17"]
    if os.path.exists(os.path.join(sd, "riser.wav")):
        sfx_args += ["--sfx", f"{max(0, cta0 - 1.4):.2f}:{os.path.join(sd, 'riser.wav')}:-18"]
    if os.path.exists(os.path.join(sd, "clic_souris.wav")):
        sfx_args += ["--sfx", f"{click:.2f}:{os.path.join(sd, 'clic_souris.wav')}:-10"]
    for t_, path_, db_ in MO.sfx:
        sfx_args += ["--sfx", f"{max(0, t_):.2f}:{path_}:{db_}"]
    mix = os.path.join(tmp, "mix.wav")
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import musique_auto      # garde S["music"] si elle est assez longue, sinon prend un morceau maison
    musique = musique_auto.choisir(os.path.expanduser(S["music"]), total, " ".join(str(S.get(k, "")) for k in ("hook", "cover", "sport", "script")), "voix_off")
    sh("python3", os.path.expanduser("~/opti/opti.py"), "mix", "--voice", voice_pad, "--ambiance", amb,
       "--music", musique, *sfx_args, "--dur", f"{total:.2f}", "-o", mix)

    # ---------- 7. couverture + assemblage ----------
    best, bscore = None, -1
    for k in range(14):
        fp = os.path.join(tmp, f"c{k}.png")
        if not os.path.exists(fp): continue
        g = cv2.Laplacian(cv2.imread(fp, 0), cv2.CV_32F).var()
        if g > bscore: best, bscore = fp, g
    cover_jpg = os.path.splitext(out)[0] + "_cover.jpg"
    if S.get("cover_clip"):          # {"path": ..., "t": secondes} : choisir soi-même la plus belle image
        best = os.path.join(tmp, "cc.png"); sh("ffmpeg", "-v", "error", "-y", "-ss", str(S["cover_clip"].get("t", 1)), "-i", os.path.expanduser(S["cover_clip"]["path"]), "-frames:v", "1", "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", best)
    R1.cover(best, S["cover"], cover_jpg)
    noc = os.path.join(tmp, "noc.mp4")
    sh("ffmpeg", "-v", "error", "-y", "-i", os.path.join(tmp, "video.mp4"), "-i", mix, "-map", "0:v", "-map", "1:a",
       "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", noc)
    sh("ffmpeg", "-v", "error", "-y", "-i", noc, "-i", cover_jpg, "-map", "0", "-map", "1", "-c", "copy",
       "-c:v:1", "mjpeg", "-disposition:v:1", "attached_pic", "-movflags", "+faststart", out)
    json.dump({"total": total, "cta0": cta0, "segments": [{k: v for k, v in s.items()} for s in segs],
               "blocks": [{"t": round(b["start"], 2), "txt": " ".join(b["words"])} for b in blocks],
               "motion": MO.timeline()},
              open(os.path.splitext(out)[0] + "_timeline.json", "w"), ensure_ascii=False, indent=1)
    subprocess.run(["rm", "-rf", tmp])
    print(json.dumps({"video": out, "cover": cover_jpg, "duree": total, "plans": len(segs), "motion": len(MO.beats), "scenes_plein_ecran": sum(b["plein_ecran"] for b in MO.timeline()), "clips": len(S["clips"])}))


if __name__ == "__main__":
    main()
