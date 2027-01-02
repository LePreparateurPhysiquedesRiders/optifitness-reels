#!/usr/bin/env python3
"""Bibliothèque d'exercices de la mascotte « Le Rider » — v2 (appuis réels).
Chaque pose place le bassin (position + orientation) puis POSE les pieds / mains sur leurs vrais appuis
(sol, box, banc, barre) par cinématique inverse : plus de pieds dans le vide ni d'appuis qui flottent.
Les contacts déclarés sont vérifiés image par image par rider_lib.py (mode check_only).
usage : python3 exos.py RES SAMPLES [ids|ALL] [nframes]   (env JOBS, OUTD, CHECK=1)
"""
import json, math, os, sys, copy

OUT = "/root/lib/jobs"
DIMS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rigdims.json")))
ANK = DIMS["ank"]       # cheville au-dessus de la semelle (pied à plat)
HIPX, HIPY, HIPZ = DIMS["hip"]
SPX, SPY, SPZ = DIMS["spine"]; SHX, SHY, SHZ = DIMS["shoulder"]
LEGL = sum(DIMS["leg"]); ARML = sum(DIMS["arm"])
STAND = round(ANK + LEGL - HIPZ - 0.012, 3)   # hauteur du bassin debout, genoux déverrouillés
TOE, HEEL = DIMS["toe"], DIMS["heel"]
SHZT = SPZ + SHZ          # épaules au-dessus du bassin
KNEE_Z = 0.045            # articulation du genou au-dessus du sol, genou posé
SUP_Z = 0.075             # bassin au-dessus du sol, allongé sur le dos
WRIST_FLOOR = 0.035       # poignet au-dessus du sol, main posée

# ------------------------------------------------------------------ petite cinématique directe (pour placer mains / jambes libres)
def _rx(a):
    c, s = math.cos(a), math.sin(a); return [[1, 0, 0], [0, c, -s], [0, s, c]]
def _ry(a):
    c, s = math.cos(a), math.sin(a); return [[c, 0, s], [0, 1, 0], [-s, 0, c]]
def _rz(a):
    c, s = math.cos(a), math.sin(a); return [[c, -s, 0], [s, c, 0], [0, 0, 1]]
def _mm(a, b): return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
def _mv(a, v): return [sum(a[i][k] * v[k] for k in range(3)) for i in range(3)]
def R(e):
    x, y, z = [math.radians(t) for t in e]; return _mm(_rz(z), _mm(_ry(y), _rx(x)))
def add(a, b): return [x + y for x, y in zip(a, b)]
def mul(v, k): return [x * k for x in v]

def hip_w(p, s):
    k = 1 if s == "R" else -1
    return add(p["pelvis"], _mv(R(p["root_rot"]), [k * HIPX, HIPY, HIPZ]))
def sh_w(p, s):
    k = 1 if s == "R" else -1
    Rr = R(p["root_rot"]); Rs = R(p["j"].get("spine", [0, 0, 0]))
    return add(p["pelvis"], _mv(Rr, add([SPX, SPY, SPZ], _mv(Rs, [k * SHX, SHY, SHZ]))))
def up_w(p): return _mv(R(p["root_rot"]), [0, 0, 1])
def fwd_w(p): return _mv(R(p["root_rot"]), [0, -1, 0])

# ------------------------------------------------------------------ appuis
MTP = TOE - 0.062         # articulation des orteils, devant la cheville
def lift(phi):
    """déplacement (y, z) de la cheville quand le talon se lève de phi degrés, avant-pied à plat"""
    a = math.radians(phi); return (-MTP + MTP * math.cos(a) - ANK * math.sin(a), MTP * math.sin(a) + ANK * math.cos(a) - ANK)
def solve_plant(f):
    x, y, h, phi = f["plant"]; dy, dz = lift(phi); a = math.radians(f.get("yaw", 0.0))
    f["at"] = [x - dy * math.sin(a), y + dy * math.cos(a), h + ANK + dz]; f["pitch"] = phi; f["flex"] = phi; return f
def flat(x, y, h=0.0, yaw=0.0, phi=0.0):
    """pied posé en (x, y) ; phi = talon levé de phi degrés, l'avant-pied reste à plat au même endroit"""
    return solve_plant({"plant": [x, y, h, phi], "yaw": yaw, "_c": h})
def air(x, y, z, pitch=20.0, yaw=0.0):
    """pied en l'air : orienté par rapport au tibia (flexion plantaire 'pitch', anatomique)"""
    if z < ANK + 0.04: return {"at": [x, y, max(z, ANK)], "pitch": 0.0, "yaw": yaw, "flex": 0.0}     # pied au ras du sol : à plat
    return {"at": [x, y, z], "pitch": min(max(pitch, 10.0), 40.0), "yaw": yaw, "air": True, "flex": 0.0}

def kneel_foot(x, y):
    """tibia à plat au sol, dessus du pied posé (genou au sol)"""
    return {"at": [x, y, 0.065], "rot": [160, 0, 0], "pole": [0, -0.3, -1]}

def P(pel, rot=(0, 0, 0), spine=(0, 0, 0), neck=(0, 0, 0), feet=None, hands=None, j=None, contacts=None, arms=None):
    p = {"pelvis": list(pel), "root_rot": list(rot), "j": {"spine": list(spine), "neck": list(neck)}, "feet": {}, "hands": {}, "contacts": []}
    if arms: p["j"].update({k: list(v) for k, v in arms.items()})
    if j: p["j"].update({k: list(v) for k, v in j.items()})
    for s, f in (feet or {}).items():
        f = dict(f)
        if "_c" in f: p["contacts"].append([f"sole.{s}", f.pop("_c")])
        p["feet"][s] = f
    for s, h in (hands or {}).items():
        h = dict(h)
        if callable(h.get("at")): h["at"] = h["at"](p, s)
        if "_c" in h: p["contacts"].append([f"glove.{s}", h.pop("_c")])
        p["hands"][s] = h
    for c in contacts or []: p["contacts"].append(list(c))
    return p

def hand_rel(v, **kw):
    """main placée par rapport à son épaule (vecteur monde)"""
    return dict(at=lambda p, s: add(sh_w(p, s), v), **kw)
def hand_floor(x, y, h=0.0, **kw):
    return dict(at=[x, y, h + WRIST_FLOOR], _c=h, **kw)
def leg_dir(p, s, d, L=0.655, pitch=30.0):
    """jambe libre tendue dans la direction d (monde)"""
    n = math.sqrt(sum(t * t for t in d)); d = [t / n for t in d]
    return {"at": add(hip_w(p, s), mul(d, L)), "pitch": min(max(pitch, 10.0), 40.0), "air": True}

# bras en appui naturel (cinématique directe)
def arms(sl, sr=None, el=-15, er=None, abl=6, abr=None):
    sr = sl if sr is None else sr; er = el if er is None else er; abr = abl if abr is None else abr
    return {"shoulder.L": [sl, abl, 0], "shoulder.R": [sr, -abr, 0], "elbow.L": [el, 0, 0], "elbow.R": [er, 0, 0]}

EX = []
DUR = {}
def ex(id_, name, keys, n=16, view=60, elev=8, props=None, cat=""):
    EX.append({"id": id_, "name": name, "cat": cat, "keys": keys, "n": n, "view": view, "elev": elev, "props": props or []})
BOX = lambda xy=(0, -0.42), h=0.42, wd=(0.62, 0.5): {"type": "box", "xy": list(xy), "h": h, "wd": list(wd)}

def feet2(w=0.16, y=0.0, h=0.0, yaw=8, phi=0.0):
    return {"L": flat(-w, y, h, -yaw, phi), "R": flat(w, y, h, yaw, phi)}
def on_hips(p):
    """mains sur les hanches"""
    for s, k in (("L", -1), ("R", 1)):
        p["hands"][s] = {"at": add(p["pelvis"], _mv(R(p["root_rot"]), [k * 0.165, -0.02, 0.05])), "pole": [k * 1.0, 0.7, 0]}
    return p

# =============================================================== FORCE — BAS DU CORPS
def sym(f):
    """aller-retour avec étapes intermédiaires : les segments suivent un vrai arc de cercle"""
    a = [(0, 0), (0.12, 0.17), (0.20, 0.36), (0.28, 0.58), (0.37, 0.82), (0.48, 1)]
    return [(t, f(u)) for t, u in a] + [(1 - t + (0.02 if t == 0.48 else 0), f(u)) for t, u in a[::-1]]
def squat(u):
    return P((0, 0.10 * u, STAND - 0.37 * u), (26 * u, 0, 0), (10 * u, 0, 0), (-30 * u, 0, 0), feet2(0.17, yaw=10), arms=arms(-20 - 104 * u, el=-6))
ex("squat", "Squat", [(0, squat(0)), (0.5, squat(1)), (1, squat(0))], view=60, cat="force")

def pistol(u):
    p = P((-0.075, 0.12 * u, STAND - 0.355 * u), (34 * u, 0, 0), (10 * u, 0, 0), (-34 * u, 0, 0), {"L": dict(flat(-0.12, 0, yaw=-6), pole=[-0.05, -1, 0])}, arms=arms(-30 - 98 * u, el=-4, abl=6 + 4 * u))
    p["feet"]["R"] = leg_dir(p, "R", [0.02, -0.55 - 0.35 * u, -0.75 + 0.82 * u], pitch=5)
    return p
ex("squat_1j", "Squat sur une jambe", sym(pistol), view=84, cat="force")

def chair1(u):  # s'asseoir sur une chaise basse sur une jambe (dos à la chaise) puis se relever
    p = P((-0.06, 0.06 + 0.24 * u, STAND - 0.135 * u ** 1.6), (34 * u, 0, 0), (8 * u, 0, 0), (-30 * u, 0, 0), {"L": flat(-0.09, 0.02)},
          arms=arms(-35 - 92 * u, el=-8), contacts=[["hipball", 0.43, 0.03]] if u > 0.99 else None)
    p["feet"]["L"]["pole"] = [-0.08, -1, 0]
    p["feet"]["R"] = leg_dir(p, "R", [0.02, -0.75, -0.55 + 0.65 * u], pitch=5)
    return p
ex("chaise_1j", "Chaise sur une jambe", [(0, chair1(0)), (0.22, chair1(0.55)), (0.34, chair1(0.85)), (0.42, chair1(1)), (0.58, chair1(1)), (0.66, chair1(0.85)), (0.78, chair1(0.55)), (1, chair1(0))], view=72, props=[{"type": "chair", "h": 0.40}], cat="force")

# montée sur box : pied droit sur la box, poussée, montée de genou gauche, redescente contrôlée
BOXF = (0, -0.47); BH = 0.42
def stepup(u, knee=0.0):
    yp = 0.02 - 0.42 * u; zp = 0.755 + (BH + STAND - 0.755) * u
    feet = {"R": dict(flat(0.11, -0.40, BH, 6), pole=[0.05, -1, 0])}
    if knee > 0: feet["L"] = air(-0.13, yp - 0.30 * knee, zp - 0.70 + 0.42 * knee, pitch=15)
    else: feet["L"] = flat(-0.12, 0.10, phi=min(52, 400 * u))
    return P((0.02, yp, zp), (18 * (1 - u) + 4, 0, 0), (6, 0, 0), (-14 * (1 - u), 0, 0), feet,
             arms=arms(-30 + 60 * u * (1 if knee else 0.5), 30 - 70 * u, el=-40))
def stepup_mid(u):
    p = stepup(u); p["feet"]["L"] = air(-0.13, -0.12, BH + ANK + 0.20, 20)
    p["contacts"] = [c for c in p["contacts"] if c[0] != "sole.L"]; return p
ex("step_up", "Montée sur box", [(0, stepup(0)), (0.14, stepup(0.13)), (0.27, stepup_mid(0.65)), (0.42, stepup(1, 1)), (0.58, stepup(1, 1)), (0.73, stepup_mid(0.65)), (0.86, stepup(0.13)), (1, stepup(0))],
   n=20, view=72, props=[BOX(BOXF, BH)], cat="force")

# step down lent : debout sur une box basse, on descend le talon droit toucher le sol devant, sans s'écrouler
SDH = 0.21
def stepdown(u):
    p = P((-0.065, 0.11 + 0.07 * u, SDH + STAND - 0.245 * u), (4 + 26 * u, 0, 0), (4, 0, 0), (-18 * u, 0, 0),
          {"L": flat(-0.10, 0.15, SDH, -4)}, arms=arms(-30 - 92 * u, el=-8))
    p["feet"]["R"] = {"at": [0.10, -0.17 - 0.10 * u, SDH + 0.16 + (ANK - SDH - 0.16 + 0.012) * u], "pitch": -14 * u, "flex": 0.0}
    if u > 0.99: p["contacts"].append(["sole.R", 0.0, 0.035])
    return p
ex("step_down", "Step down lent", [(0, stepdown(0)), (0.3, stepdown(0.5)), (0.6, stepdown(1)), (0.72, stepdown(1)), (1, stepdown(0))], view=78,
   props=[BOX((0, 0.12), SDH, (0.62, 0.46))], cat="excentrique")

def lunge_f(u, back=False):
    """fente : grand pas, tibia avant vertical, genou arrière sous la hanche, talon arrière levé"""
    g = min(1.0, u / 0.62); L_ = 0.74; sx = 0.055 * math.sin(math.pi * g)
    if not back:
        p = P((-sx, -0.41 * u, STAND - 0.315 * u), (4 * u, 0, 0), (0, 0, 0), (0, 0, 0),
              {"R": flat(0.12, -L_ * g) if u == 0 or u > 0.6 else air(0.12, -L_ * g, ANK + 0.12 * math.sin(math.pi * g), 0), "L": flat(-0.11, 0, phi=56 * u)})
    else:
        p = P((sx, 0.32 * u, STAND - 0.315 * u), (8 * u, 0, 0), (0, 0, 0), (-6 * u, 0, 0),
              {"R": flat(0.12, 0), "L": flat(-0.11, L_, phi=40 + 16 * u) if u > 0.6 else (flat(-0.11, 0) if u == 0 else air(-0.12, L_ * g, ANK + 0.11, 25))})
    return on_hips(p)
def lunge_keys(b): return [(0, lunge_f(0, b)), (0.14, lunge_f(0.33, b)), (0.28, lunge_f(0.62, b)), (0.48, lunge_f(1, b)), (0.54, lunge_f(1, b)), (0.74, lunge_f(0.62, b)), (0.88, lunge_f(0.33, b)), (1, lunge_f(0, b))]
ex("fente_avant", "Fente avant", lunge_keys(False), n=20, view=82, cat="force")
ex("fente_arriere", "Fente arrière", lunge_keys(True), n=20, view=82, cat="force")

def latl(u, step=None):
    step = u if step is None else step
    xr = 0.13 + 0.50 * step
    return P((0.02 + 0.41 * u, 0.17 * u, STAND - 0.30 * u), (36 * u, 0, 0), (6 * u, 0, 0), (-32 * u, 0, 0),
             {"L": flat(-0.20, 0, yaw=-6), "R": flat(xr, 0, yaw=10) if step >= 1 or step == 0 else air(xr, 0, ANK + 0.08, 0, 10)},
             arms=arms(-20 - 92 * u, el=-20))
ex("fente_laterale", "Fente latérale", [(0, latl(0)), (0.14, latl(0.10, 0.5)), (0.28, latl(0.40, 1)), (0.5, latl(1, 1)), (0.56, latl(1, 1)), (0.76, latl(0.40, 1)), (0.88, latl(0.10, 0.5)), (1, latl(0))],
   n=20, view=15, elev=10, cat="lateral")

BENCH = (0, 0.50)
def bulg(u):
    return on_hips(P((0, -0.10 + 0.03 * u, 0.70 - 0.24 * u), (10 + 8 * u, 0, 0), (2, 0, 0), (-8 * u, 0, 0),
             {"L": flat(-0.10, -0.42), "R": {"at": [0.09, 0.34, 0.42 + 0.06], "rot": [140, 0, 0], "pole": [0, -0.4, -1]}},
             contacts=[["boot.R", 0.42, 0.06]]))
ex("bulgare", "Squat bulgare", [(0, bulg(0)), (0.5, bulg(1)), (1, bulg(0))], view=82, props=[BOX(BENCH, 0.42, (0.5, 0.42))], cat="force")

def rdl(u):
    a = 78 * u
    p = P((-0.075, 0.10 * u, STAND - 0.035 - 0.03 * u), (a, 0, 0), (0, 0, 0), (-6 * u, 0, 0), {"L": dict(flat(-0.12, 0), pole=[-0.05, -1, 0])},
          j={"shoulder.L": [-a, 4, 0], "shoulder.R": [-a, -4, 0], "elbow.L": [-4, 0, 0], "elbow.R": [-4, 0, 0]})
    al = math.radians(15 + 0.88 * a)          # la jambe libre reste dans la ligne du tronc, genou tendu
    p["feet"]["R"] = leg_dir(p, "R", [0.0, math.sin(al), -math.cos(al)], L=0.625 + 0.034 * min(1, 2.5 * u), pitch=12)
    return p
ex("rdl_1j", "Soulevé de terre sur une jambe", sym(rdl), view=86, cat="force")

# hip thrust : haut du dos sur un banc DERRIÈRE, pieds au sol devant, on monte le bassin jusqu'à l'horizontale
HTB = 0.34
def thrust(u):
    phi = -58 - 32 * u                     # inclinaison du tronc (-90 = horizontal, sur le dos)
    S = [0, 0.53, HTB + 0.01]              # point d'appui des omoplates sur le bord du banc
    a = math.radians(phi); upv = [0, -math.sin(a), math.cos(a)]; n = [0, math.cos(a), math.sin(a)]
    pel = add(add(S, mul(upv, -0.27)), mul(n, -0.075))
    p = P(pel, (phi, 0, 0), (0, 0, 0), (22 + 18 * u, 0, 0), feet2(0.14, -0.06, yaw=6))
    for s, k in (("L", -1), ("R", 1)):   # coudes ouverts, mains posées sur le banc
        sw = sh_w(p, s); p["hands"][s] = {"at": [k * 0.48, max(sw[1], 0.56), max(sw[2] + 0.01, HTB + 0.05)], "pole": [k * 0.2, 0.3, 1]}
    return p
ex("hip_thrust", "Hip thrust", [(0, thrust(0)), (0.45, thrust(1)), (0.6, thrust(1)), (1, thrust(0))], view=88, props=[BOX((0, 0.70), HTB, (1.1, 0.42))], cat="force")

def bridge(u):
    phi = -90 - 34 * u
    S = [0, 0.50, 0.0]
    a = math.radians(phi); upv = [0, -math.sin(a), math.cos(a)]; n = [0, math.cos(a), math.sin(a)]
    pel = add(add(S, mul(upv, -0.28)), mul(n, -0.108 + 0.02 * u))
    p = P(pel, (phi, 0, 0), (0, 0, 0), (12 + 8 * u, 0, 0), {"L": flat(-0.10, -0.26)},
          j={"shoulder.L": [8, 22, 0], "shoulder.R": [8, -22, 0], "elbow.L": [0, 0, 0], "elbow.R": [0, 0, 0]}, contacts=[["hood", 0.0, 0.03]])
    p["head_min"] = 0.0
    p["feet"]["R"] = leg_dir(p, "R", [0.02, -0.80, 0.55 - 0.35 * u], pitch=10)
    return p
ex("pont_1j", "Pont fessier sur une jambe", [(0, bridge(0)), (0.45, bridge(1)), (0.6, bridge(1)), (1, bridge(0))], view=88, props=[{"type": "mat", "y": 0.0, "l": 2.0}], cat="force")

# nordic : genoux au sol, chevilles bloquées sous un boudin, le corps bascule en bloc genoux→tête, réception sur les mains
KN = 0.125
def nordic(a, catch=False):
    ar = math.radians(a)
    hip = [0, -math.sin(ar) * DIMS["leg"][0], KNEE_Z + 0.03 * min(1, a / 50) + math.cos(ar) * DIMS["leg"][0]]
    pel = add(hip, _mv(R([a, 0, 0]), [0, 0, 0.06]))
    feet = {s: kneel_foot(k * 0.09, DIMS["leg"][1]) for s, k in (("L", -1), ("R", 1))}
    if catch: hands = {s: hand_floor(k * 0.20, -0.72, 0.03, wrot=[-65, 0, 0]) for s, k in (("L", -1), ("R", 1))}
    else: hands = {s: hand_rel([k * -0.07, -0.20, -0.16 - 0.10 * a / 60], wrot=[-15, 0, 0]) for s, k in (("L", -1), ("R", 1))}
    return P(pel, (a, 0, 0), (0, 0, 0), (-0.35 * a, 0, 0), feet, hands, contacts=[["kneecap", 0.0, 0.035]])
ex("nordic", "Nordic hamstring", [(0, nordic(0)), (0.55, nordic(52)), (0.7, nordic(66, True)), (0.78, nordic(60, True)), (1, nordic(0))], n=20, view=88,
   props=[{"type": "pad", "at": [0, 0.40, 0.17]}, {"type": "mat", "y": -0.2, "l": 1.9}], cat="excentrique")

def wallsit(u):
    return P((0, 0.08, 0.63 - 0.18 * u), (0, 0, 0), (0, 0, 0), (0, 0, 0), feet2(0.13, -0.26, yaw=6), arms=arms(-10 - 70 * u, el=-8))
ex("chaise_mur", "Chaise au mur", [(0, wallsit(0)), (0.35, wallsit(1)), (0.8, wallsit(1)), (1, wallsit(0))], view=75, props=[{"type": "wall", "xy": [0, 0.24], "w": 1.4}], cat="isometrique")

def calf(phi):
    dy, dz = lift(phi)
    return P((0, dy - 0.035 * phi / 48, STAND + 0.006 + dz), (2, 0, 0), (0, 0, 0), (0, 0, 0), feet2(0.10, yaw=5, phi=phi), arms=arms(-4, el=-8))
ex("mollets", "Mollets debout", [(0, calf(0)), (0.35, calf(48)), (0.5, calf(48)), (1, calf(0))], view=86, cat="force")

# =============================================================== EXPLOSIVITÉ / RÉCEPTIONS
def jfeet(z=None, y=0.0, w=0.16, pitch=30):
    if z is None: return feet2(w, y)
    pitch = max(0.0, min(pitch, (z - ANK) * 220))
    return {"L": air(-w, y, z, pitch, -8), "R": air(w, y, z, pitch, 8)}
def sq(d, y=0.0, h=0.0, ar=None, extra=0.0):
    return P((0, y + 0.10 * d, h + STAND - 0.36 * d), (24 * d, 0, 0), (8 * d, 0, 0), (-26 * d, 0, 0), feet2(0.16, y, h, 8), arms=ar or arms(-30 - 50 * d, el=-12))
def toff(y=0.0, h=0.0, ar=None, phi=48, x=0.0, w=0.16):
    """fin de poussée : chevilles, genoux et hanches en extension, avant-pied encore au sol"""
    dy, dz = lift(phi)
    return P((x, y + dy - 0.02, h + STAND + dz), (3, 0, 0), (0, 0, 0), (-3, 0, 0), {"L": flat(x - w, y, h, -8, phi), "R": flat(x + w, y, h, 8, phi)}, arms=ar or arms(-140, el=-6))
def land(y=0.0, h=0.0, ar=None, d=0.12, phi=20, x=0.0, w=0.16):
    """premier contact : avant-pied au sol, genoux déjà déverrouillés"""
    dy, dz = lift(phi)
    return P((x, y + 0.10 * d + dy * 0.5, h + STAND + dz - 0.36 * d), (24 * d + 6, 0, 0), (8 * d, 0, 0), (-20 * d - 4, 0, 0), {"L": flat(x - w, y, h, -8, phi), "R": flat(x + w, y, h, 8, phi)}, arms=ar or arms(-70, el=-12))
def fly(z, y=0.0, ar=None, tuck=0.0, h0=0.0):
    zp = h0 + STAND + 0.03 + z
    return P((0, y + 0.03 * tuck, zp), (8 * tuck, 0, 0), (6 * tuck, 0, 0), (-10 * tuck, 0, 0),
             jfeet(zp - 0.692 + 0.36 * tuck, y - 0.10 * tuck), arms=ar or arms(-150, el=-5))
ex("squat_saute", "Squat sauté", [(0, sq(0, ar=arms(-20))), (0.27, sq(0.72, ar=arms(45, el=-10))), (0.38, toff()), (0.53, fly(0.32, -0.02)),
    (0.68, land(-0.02, ar=arms(-80))), (0.80, sq(0.5, -0.02, ar=arms(-75))), (1, sq(0, 0, ar=arms(-20)))], n=20, view=60, cat="pliometrie")

DJ = (0, 0.50); DJH = 0.40
def dj_stand(): return P((0, 0.50, DJH + STAND), (0, 0, 0), (0, 0, 0), (0, 0, 0), feet2(0.16, 0.50, DJH), arms=arms(-8))
def dj_step():
    return P((0, 0.30, DJH + STAND - 0.05), (6, 0, 0), (0, 0, 0), (0, 0, 0), {"L": flat(-0.16, 0.50, DJH), "R": air(0.16, 0.08, DJH + ANK + 0.05, 10)}, arms=arms(-20))
def dj_fall(): return P((0, 0.06, 0.26 + STAND), (4, 0, 0), (0, 0, 0), (0, 0, 0), {"L": air(-0.16, 0.02, 0.47, 25), "R": air(0.16, 0.0, 0.34, 25)}, arms=arms(-40, el=-20, abl=25))
ex("drop_jump", "Drop jump", [(0, dj_stand()), (0.10, dj_stand()), (0.24, dj_step()), (0.33, dj_fall()), (0.41, land(-0.02, ar=arms(30))), (0.46, sq(0.26, -0.02, ar=arms(35))), (0.53, toff(-0.02)),
    (0.66, fly(0.34, -0.04)), (0.79, land(-0.06)), (0.87, sq(0.42, -0.06, ar=arms(-70))), (1, sq(0, -0.06, ar=arms(-20)))], n=24, view=82, props=[BOX(DJ, DJH, (0.62, 0.42))], cat="pliometrie")

BJ = (0, -0.55); BJH = 0.42
ex("box_jump", "Box jump", [(0, sq(0, 0.08, ar=arms(-10))), (0.22, sq(0.68, 0.08, ar=arms(48))), (0.32, toff(0.08, ar=arms(-125))),
    (0.44, P((0, -0.26, 1.27), (16, 0, 0), (8, 0, 0), (-12, 0, 0), jfeet(BJH + 0.24, -0.30, pitch=10), arms=arms(-100))),
    (0.53, land(-0.55, BJH, ar=arms(-85), d=0.3, phi=8)), (0.63, sq(0.5, -0.55, BJH, ar=arms(-80))), (0.85, sq(0, -0.55, BJH, ar=arms(-10))), (1, sq(0, -0.55, BJH, ar=arms(-10)))], n=22, view=82, props=[BOX(BJ, BJH, (0.62, 0.42))], cat="pliometrie")

def skater(side, d=1.0, x=0.0):
    """réception skater sur 'side', jambe libre croisée derrière"""
    o = "L" if side == "R" else "R"; k = 1 if side == "R" else -1
    p = P((x - k * 0.035, 0.11 * d, STAND - 0.19 * d), (32 * d, 0, -10 * k * d), (6, 0, 0), (-28 * d, 0, 0), {side: flat(x, 0.0, yaw=k * 6)},
          j={f"shoulder.{side}": [30, -k * 10, 0], f"shoulder.{o}": [-75, k * 12, 0], "elbow.L": [-20, 0, 0], "elbow.R": [-20, 0, 0]})
    p["feet"][o] = air(x - k * 0.18, 0.42, ANK + 0.10, 45, -k * 10)
    return p
def skpush(side, x):
    """poussée latérale : jambe d'appui qui finit en extension, corps incliné vers l'intérieur, genou libre qui part"""
    o = "L" if side == "R" else "R"; k = 1 if side == "R" else -1
    p = P((x - k * 0.30, 0.03, STAND - 0.10), (18, k * 6, 0), (4, 0, 0), (-14, 0, 0), {side: flat(x, 0.0, yaw=k * 6, phi=30)},
          j={f"shoulder.{side}": [-35, -k * 14, 0], f"shoulder.{o}": [10, k * 20, 0], "elbow.L": [-35, 0, 0], "elbow.R": [-35, 0, 0]})
    p["feet"][o] = air(x - k * 0.46, 0.06, 0.26, 15); return p
def skfly(x, k):
    """vol vers le côté -k : la jambe qui va réceptionner passe devant"""
    p = P((x, 0.05, STAND + 0.07), (20, 0, 0), (4, 0, 0), (-14, 0, 0), None,
          j={"shoulder.L": [-10, 22, 0], "shoulder.R": [-10, -22, 0], "elbow.L": [-35, 0, 0], "elbow.R": [-35, 0, 0]})
    ld, tr = ("L", "R") if k > 0 else ("R", "L")
    p["feet"] = {ld: air(x - k * 0.20, 0.0, 0.22, 10), tr: air(x + k * 0.26, 0.20, 0.30, 35)}; return p
ex("skater_jump", "Skater jump", [(0, skater("R", 1, 0.55)), (0.15, skpush("R", 0.55)), (0.27, skfly(0.0, 1)), (0.39, skater("L", 0.25, -0.55)), (0.5, skater("L", 1, -0.55)),
    (0.65, skpush("L", -0.55)), (0.77, skfly(0.0, -1)), (0.89, skater("R", 0.25, 0.55)), (1, skater("R", 1, 0.55))], n=24, view=22, elev=14, cat="lateral")

def lat2(x, z=None, d=0.22):
    if z is None:
        return P((x, 0.06 * d, STAND - 0.30 * d), (18 * d, 0, 0), (4, 0, 0), (-16 * d, 0, 0), {"L": flat(x - 0.11, 0), "R": flat(x + 0.11, 0)}, arms=arms(-35, el=-55, abl=18))
    return P((x, 0.02, STAND + z), (8, 0, 0), (2, 0, 0), (-6, 0, 0), {"L": air(x - 0.11, 0.0, STAND + z - 0.70, 25), "R": air(x + 0.11, 0.0, STAND + z - 0.70, 25)}, arms=arms(-40, el=-55, abl=22))
ex("sauts_lateraux", "Sauts latéraux pieds joints", [(0, lat2(0.28)), (0.25, lat2(0.0, 0.20)), (0.5, lat2(-0.28)), (0.75, lat2(0.0, 0.20)), (1, lat2(0.28))], n=20, view=8, elev=10,
   props=[{"type": "hurdle", "xy": [0, 0], "h": 0.12, "w": 0.7, "rz": 90}], cat="lateral")

def single(side, d, y=0.0, x=None, h=0.0, z=None, free="back", ar=None, lean=None):
    """appui sur une jambe (ou en l'air si z) — jambe libre fléchie derrière / devant"""
    o = "L" if side == "R" else "R"; k = 1 if side == "R" else -1
    x = k * 0.10 if x is None else x
    lean = 44 * d + 4 if lean is None else lean
    zp = (h + STAND - 0.34 * d) if z is None else z
    p = P((x - k * (0.08 if z is not None else 0.04), y + 0.13 * d, zp), (lean, 0, 0), (4, 0, 0), (-lean * 0.8, 0, 0),
          {side: flat(x, y, h) if z is None else air(x, y, zp - 0.70 + 0.30 * d, 15)}, arms=ar or arms(-50 - 30 * d, el=-15, abl=20))
    hw = hip_w(p, o)
    if free == "back": p["feet"][o] = air(hw[0], hw[1] + 0.30, max(hw[2] - 0.38, h + 0.30), 40)
    elif free == "front": p["feet"][o] = air(hw[0], hw[1] - 0.40, hw[2] - 0.40, 10)
    elif free == "bent": p["feet"][o] = air(hw[0], hw[1] + 0.10, max(hw[2] - 0.44, h + 0.24), 30)
    elif free == "tuck": p["feet"][o] = air(hw[0], hw[1] - 0.14, hw[2] - 0.30, 20)
    return p
ex("reception_1j", "Réception sur une jambe tenue", [(0, single("L", 0.05, z=STAND + 0.20, ar=arms(-120, el=-10, abl=25))), (0.26, single("L", 0.10, ar=arms(-90, abl=25))),
    (0.46, single("L", 0.44, ar=arms(-75, abl=30))), (0.62, single("L", 0.38, ar=arms(-72, abl=30))), (1, single("L", 0.38, ar=arms(-72, abl=30)))], n=18, view=40, cat="reception")

def off1(side, y=0.0, x=None, h=0.0, free="front", ar=None, phi=46, dx=0.0, adv=0.03):
    """fin de poussée sur une jambe : extension complète, genou libre qui monte"""
    p = single(side, 0.0, y, x, h, free=free, ar=ar or arms(-120, el=-10, abl=15), lean=6)
    dy, dz = lift(phi); p["pelvis"][1] += dy - adv; p["pelvis"][0] += dx; p["pelvis"][2] += dz - 0.012
    xx = p["feet"][side]["plant"][0]; f = flat(xx, y, h, 0, phi); f.pop("_c"); p["feet"][side] = f
    o = "L" if side == "R" else "R"; hw = hip_w(p, o)
    p["feet"][o] = air(hw[0], hw[1] - 0.10, hw[2] - 0.42, 20) if free == "front" else air(hw[0], hw[1] + 0.22, hw[2] - 0.46, 35)
    return p
# =============================================================== GAINAGE / TRONC
def plank(dip=0.0):
    phi = 87 - 1 * dip
    a = math.radians(phi); u = [0, -math.sin(a), math.cos(a)]
    S = [0, -0.40, DIMS["arm"][0] + 0.035]   # épaules à l'aplomb des coudes
    pel = add(S, mul(u, -SHZT))
    an = add(pel, mul(u, HIPZ - LEGL))
    return P(pel, (phi, 0, 0), (0, 0, 0), (-12, 0, 0), {s: {"at": [k * 0.12, an[1], an[2]], "pitch": 80, "flex": 62} for s, k in (("L", -1), ("R", 1))},
             {s: dict(at=[k * 0.10, -0.40 - DIMS["arm"][1], WRIST_FLOOR], pole=[k * 0.2, 0.3, -1], _c=0.0) for s, k in (("L", -1), ("R", 1))})
ex("planche", "Planche", [(0, plank(0)), (0.5, plank(1)), (1, plank(0))], n=12, view=88, props=[{"type": "mat", "l": 2.0}], cat="gainage")

SHV = [SHX, SHY, SHZT]
def _sp_pose(phi, S):
    Rm = R([0, phi, 0]); pel = add(S, mul(_mv(Rm, SHV), -1))
    return Rm, pel, add(pel, _mv(Rm, [HIPX, 0, HIPZ - LEGL]))
def side_plank(dip=0.0):
    S = [0.62, -0.02, DIMS["arm"][0] + 0.06]
    phi = min(range(60, 90), key=lambda f: abs(_sp_pose(f, S)[2][2] - 0.05)) + 3 * dip
    Rm, pel, aR = _sp_pose(phi, S)
    feet = {"R": {"at": aR, "rot": [0, 90, 0], "pole": [0, -1, 0]}, "L": {"at": [aR[0] + 0.05, -0.13, 0.05], "rot": [0, 90, 0], "pole": [0, -1, 0]}}
    return P(pel, (0, phi, 0), (0, 0, 0), (0, -12, 0), feet,
             {"R": dict(at=[0.62, -0.02 - DIMS["arm"][1], WRIST_FLOOR + 0.04], pole=[0.4, 0.2, -1], _c=0.0), "L": hand_rel([0, 0, ARML - 0.01], pole=[0, 1, 0])},
             contacts=[["boot.R", 0.0, 0.04], ["boot.L", 0.0, 0.04]])
ex("planche_laterale", "Planche latérale", [(0, side_plank(0)), (0.5, side_plank(1)), (1, side_plank(0))], view=8, elev=6, props=[{"type": "mat", "l": 0.9, "w": 2.0}], cat="gainage")

PALLOF_P = [{"type": "post", "xy": [1.0, -0.25]}, {"type": "band", "anchor": [1.0, -0.25, 0.93]}]
def pallof(u):
    return P((0, 0.03, STAND - 0.07), (6, 0, 0), (0, 0, 0), (-4, 0, 0), feet2(0.20, 0.0, yaw=6),
             {"L": dict(at=[-0.03, -0.15 - 0.20 * u, 0.93], pole=[-0.5, 0.6, -1]), "R": dict(at=[0.03, -0.15 - 0.20 * u, 0.93], pole=[0.5, 0.6, -1])})
ex("pallof", "Pallof press", [(0, pallof(0)), (0.4, pallof(1)), (0.6, pallof(1)), (1, pallof(0))], view=40, elev=12, props=PALLOF_P, cat="anti-rotation")

def supine(phi=-90.0, lift=0.0):
    """sur le dos : bassin au sol (lombaires plaquées)"""
    return (0, 0.0, SUP_Z + lift), (phi, 0, 0)
def hollow(r):
    pel, rot = supine(-90 - 4 * r, 0.0)
    p = P(pel, rot, (26, 0, 0), (16, 0, 0), j={"shoulder.L": [-168, 6, 0], "shoulder.R": [-168, -6, 0], "elbow.L": [0, 0, 0], "elbow.R": [0, 0, 0]}, contacts=[["pelvis", 0.0, 0.06]])
    p["head_min"] = 0.03
    for s in "LR": p["feet"][s] = leg_dir(p, s, [0, -0.95, 0.38 + 0.06 * r], pitch=40)
    return p
ex("hollow", "Hollow body", [(0, hollow(0)), (0.5, hollow(1)), (1, hollow(0))], n=12, view=88, props=[{"type": "mat", "l": 2.0}], cat="gainage")

def deadbug(ph):
    pel, rot = supine()
    p = P(pel, rot, (4, 0, 0), (12, 0, 0), contacts=[["hood", 0.0, 0.03]]); p["head_min"] = 0.0
    ext = {"L": ph == 2, "R": ph == 1}     # phase 1 : bras G + jambe D ; phase 2 : bras D + jambe G
    for s in "LR":
        h = hip_w(p, s)
        p["feet"][s] = air(h[0], h[1] - 0.64, 0.14, 40) if ext[s] else air(h[0], h[1] - 0.32, h[2] + 0.33, 10)
        p["feet"][s]["pole"] = [0, -0.2, 1]
    for s in "LR":
        armext = (s == "L" and ph == 1) or (s == "R" and ph == 2)
        p["hands"][s] = {"at": add(sh_w(p, s), [0, 0.37, 0.07] if armext else [0, -0.03, ARML - 0.01]), "pole": [0, -1, 0]}
    return p
ex("dead_bug", "Dead bug", [(0, deadbug(0)), (0.25, deadbug(1)), (0.5, deadbug(0)), (0.75, deadbug(2)), (1, deadbug(0))], n=20, view=70, elev=20, props=[{"type": "mat", "l": 2.0}], cat="gainage")

def quad(ph, half=False):
    """quadrupédie : mains sous les épaules, genoux sous les hanches ; ph 1 = bras D + jambe G tendus ; half = membres en transit"""
    phi = 74
    pel = [0, 0.30, KNEE_Z + DIMS["leg"][0] + 0.0]
    p = P(pel, (phi, 0, 0), (0, 0, 0), (-28, 0, 0))
    for s, k in (("L", -1), ("R", 1)):
        h = hip_w(p, s)
        if (ph == 1 and s == "L") or (ph == 2 and s == "R"):
            p["feet"][s] = {"at": add(h, [0, 0.655, 0.06]) if not half else [h[0], h[1] + 0.30, 0.16], "rot": [80 if not half else 130, 0, 0], "pole": [0, -0.3, -1]}
        else:
            p["feet"][s] = kneel_foot(h[0], h[1] + DIMS["leg"][1])
            p["contacts"].append([f"kneecap.{s}", 0.0, 0.04])
        sw = sh_w(p, s)
        if (ph == 1 and s == "R") or (ph == 2 and s == "L"):
            p["hands"][s] = {"at": add(sw, [0, -ARML + 0.01, 0.02]) if not half else [sw[0], sw[1] - 0.10, 0.16], "pole": [0, 0, 1] if not half else [0, 1, 0], "wrot": [0, 0, 0] if not half else [-40, 0, 0]}
        else:
            p["hands"][s] = {"at": [sw[0] - k * 0.02, sw[1], WRIST_FLOOR + 0.031], "pole": [k * 0.3, 1, 0], "wrot": [-80, 0, 0]}; p["contacts"].append([f"glove.{s}", 0.0, 0.03])
    return p
ex("bird_dog", "Bird dog", [(0, quad(0)), (0.12, quad(1, True)), (0.25, quad(1)), (0.38, quad(1, True)), (0.5, quad(0)), (0.62, quad(2, True)), (0.75, quad(2)), (0.88, quad(2, True)), (1, quad(0))], n=20, view=62, elev=26, props=[{"type": "mat", "l": 1.6}], cat="gainage")

ROT_P = [{"type": "post", "xy": [1.1, -0.05]}, {"type": "band", "anchor": [1.1, -0.05, 0.90]}]
def rotation(z):
    p = P((0, 0.04, STAND - 0.08), (6, 0, z * 0.15), (4, 0, z * 0.85), (0, 0, -z * 0.5), {"L": flat(-0.20, 0, yaw=-8 - 0.15 * z), "R": flat(0.20, 0, yaw=8 - 0.15 * z)})
    a = math.radians(z); d = [math.sin(a), -math.cos(a), 0]
    mid = add([0, 0.04, 0.90], mul(d, 0.32))
    p["hands"] = {"L": {"at": add(mid, [-0.03, 0, 0])}, "R": {"at": add(mid, [0.03, 0, 0])}}
    return p
ex("rotation_elastique", "Rotation du buste à l'élastique", [(0, rotation(48)), (0.5, rotation(-42)), (1, rotation(48))], n=18, view=20, elev=14, props=ROT_P, cat="rotation")

# =============================================================== MOBILITÉ / PRÉVENTION
def kneewall(u):
    """orteils à ~8 cm du mur, talon collé au sol, le genou vient toucher le mur dans l'axe du pied"""
    return P((0, -0.23 - 0.225 * u, 0.695 - 0.055 * u), (10 - 6 * u, 0, 0), (2, 0, 0), (-4, 0, 0),
             {"L": dict(flat(-0.09, -0.426), pole=[0, -1, 0]), "R": flat(0.09, 0.02, phi=38 + 8 * u)},
             {s: dict(at=[k * 0.20, -0.635, 0.90], wrot=[-78, 0, 0], pole=[k * 0.8, 0.5, -0.6], _c=None) for s, k in (("L", -1), ("R", 1))})
def _fix_kw(p):
    p["contacts"] = [c for c in p["contacts"] if c[1] is not None]; return p
ex("mobilite_cheville", "Mobilité de cheville genou au mur", [(0, _fix_kw(kneewall(0))), (0.5, _fix_kw(kneewall(1))), (1, _fix_kw(kneewall(0)))], view=82,
   props=[{"type": "wall", "xy": [0, -0.72], "w": 0.9}], cat="mobilite")

def hipflex(u):
    p = P((0.0, 0.04 - 0.13 * u, KNEE_Z + DIMS["leg"][0] + 0.06 - 0.06 * u), (-6 * u, 0, 0), (-10 * u, -6 * u, -8 * u), (0, 0, 0),
          {"L": flat(-0.11, -0.44), "R": kneel_foot(0.10, 0.04 + DIMS["leg"][1])},
          j={"shoulder.R": [-165, -14, 0], "elbow.R": [-5, 0, 0], "shoulder.L": [-5, 10, 0], "elbow.L": [-60, 0, 0]}, contacts=[["kneecap.R", 0.0, 0.04]])
    return p
ex("mobilite_hanche", "Fente de mobilité des hanches", [(0, hipflex(0)), (0.5, hipflex(1)), (1, hipflex(0))], view=85, props=[{"type": "mat", "l": 1.6}], cat="mobilite")

def copen(u):
    phi = 84
    Rm = R([0, phi, 0]); S = [0.70, -0.02, DIMS["arm"][0] + 0.06]
    pel = add(S, mul(_mv(Rm, SHV), -1))
    aL = add(pel, _mv(Rm, [-HIPX, 0, HIPZ - LEGL]))
    hR = add(pel, _mv(Rm, [HIPX, 0, HIPZ]))
    tR = add(aL, [0.0, 0.0, -0.20]) if u > 0.99 else None
    dR = [tR[i] - hR[i] for i in range(3)] if tR else [-0.62, 0.0, -0.78]
    if 0 < u < 1: dR = [-0.62 + (aL[0] - hR[0] + 0.62) * u, 0, -0.78 + (aL[2] - 0.20 - hR[2] + 0.78) * u]
    nd = math.sqrt(sum(t * t for t in dR)); dR = [t / nd for t in dR]
    feet = {"L": {"at": aL, "rot": [0, 90, 0], "pole": [0, -1, 0]},
            "R": {"at": [hR[0] + dR[0] * 0.655, hR[1], max(hR[2] + dR[2] * 0.655, 0.07)], "rot": [0, 90, 0], "pole": [0, -1, 0]}}
    p = P(pel, (0, phi, 0), (0, 0, 0), (0, -10, 0), feet,
          {"R": dict(at=[0.70, -0.02 - DIMS["arm"][1], WRIST_FLOOR + 0.04], pole=[0.4, 0.2, -1], _c=0.0), "L": hand_rel([-0.24, 0.03, 0.03], pole=[0.3, 0, 1])})
    p["_bench"] = [aL[0] + 0.02, aL[2] - 0.05]
    return p
_c0 = copen(0)
ex("copenhagen", "Copenhagen (adducteurs)", [(0, copen(0)), (0.45, copen(1)), (0.6, copen(1)), (1, copen(0))], view=8, elev=6,
   props=[{"type": "bench", "xy": [_c0["_bench"][0] + 0.02, 0.0], "h": _c0["_bench"][1], "wd": [0.36, 0.6]}, {"type": "mat", "l": 0.9, "w": 2.0}], cat="adducteurs")

# =============================================================== ATHLÉTIQUE SKI
ex("saut_longueur_1j", "Saut en longueur sur une jambe", [(0, single("L", 0.05, 0.40, ar=arms(-20))), (0.22, single("L", 0.42, 0.40, ar=arms(50, el=-10))),
    (0.34, off1("L", 0.40, adv=0.14)), (0.46, single("L", 0.2, -0.04, z=STAND + 0.13, free="tuck", lean=14, ar=arms(-110))),
    (0.58, single("L", 0.12, -0.45, ar=arms(-85, abl=25), lean=16)), (0.70, single("L", 0.46, -0.45, ar=arms(-80, abl=25))), (1, single("L", 0.38, -0.45, ar=arms(-75, abl=25)))], n=22, view=88, cat="horizontal")

def stride(side, y, d=0.3):
    """appui de foulée bondissante sur 'side' ; genou opposé monté devant"""
    o = "L" if side == "R" else "R"; k = 1 if side == "R" else -1
    p = P((0, y - 0.04, STAND - 0.30 * d), (14, 0, 0), (4, 0, 0), (-8, 0, 0), {side: flat(k * 0.12, y)},
          j={f"shoulder.{side}": [-60, -k * 8, 0], f"shoulder.{o}": [40, k * 8, 0], f"elbow.{side}": [-70, 0, 0], f"elbow.{o}": [-25, 0, 0]})
    hw = hip_w(p, o); p["feet"][o] = air(hw[0], hw[1] - 0.05, hw[2] - 0.42, 25); return p
def bpush(side, y, lean=14, adv=0.27):
    """fin de poussée d'une foulée : jambe arrière tendue derrière le bassin, genou opposé haut"""
    o = "L" if side == "R" else "R"; k = 1 if side == "R" else -1
    p = P((0, y - adv, STAND - 0.015), (lean, 0, 0), (4, 0, 0), (-8, 0, 0), {side: flat(k * 0.10, y, phi=52)},
          j={f"shoulder.{side}": [-55, -k * 8, 0], f"shoulder.{o}": [45, k * 8, 0], f"elbow.{side}": [-75, 0, 0], f"elbow.{o}": [-60, 0, 0]})
    hw = hip_w(p, o); p["feet"][o] = air(hw[0], hw[1] - 0.24, hw[2] - 0.36, 12); return p
def bfly(front, y):
    back = "R" if front == "L" else "L"; k = 1 if front == "R" else -1
    p = P((0, y, STAND + 0.14), (12, 0, 0), (4, 0, 0), (-8, 0, 0),
          j={f"shoulder.{back}": [-65, -k * 8, 0], f"shoulder.{front}": [45, k * 8, 0], f"elbow.{back}": [-70, 0, 0], f"elbow.{front}": [-25, 0, 0]})
    hf, hb = hip_w(p, front), hip_w(p, back)
    p["feet"][front] = air(hf[0], hf[1] - 0.28, hf[2] - 0.40, 12); p["feet"][back] = air(hb[0], hb[1] + 0.38, hb[2] - 0.45, 35); return p
ex("bounds", "Foulées bondissantes", [(0, stride("L", 0.75)), (0.15, bpush("L", 0.75)), (0.32, bfly("R", 0.26)), (0.5, stride("R", 0.0)), (0.65, bpush("R", 0.0)), (0.82, bfly("L", -0.49)), (1, stride("L", -0.75))], n=22, view=88, cat="horizontal")

def run(side, y, lean=22):
    p = stride(side, y, 0.25); p["root_rot"] = [lean, 0, 0]
    o = "L" if side == "R" else "R"; hw = hip_w(p, o); p["feet"][o] = air(hw[0], hw[1] + 0.30, hw[2] - 0.42, 45); return p
ex("saut_sprint", "Saut en longueur puis sprint", [(0, sq(0.5, 0.75, ar=arms(55))), (0.12, toff(0.75, ar=arms(-120))), (0.25, fly(0.18, 0.25, ar=arms(-110), tuck=0.7)),
    (0.37, land(-0.18, d=0.35, ar=arms(-60))), (0.45, sq(0.45, -0.18, ar=arms(-40))), (0.56, bpush("L", -0.18, 30)), (0.66, run("R", -0.55)), (0.74, bpush("R", -0.55, 28)), (0.84, run("L", -0.98, 20)), (0.92, bpush("L", -0.98, 24)), (1, run("R", -1.42, 18))], n=24, view=88, cat="horizontal")

def trap(d, z=None, phi=0.0):
    zp = STAND - 0.30 * d + lift(phi)[1] if z is None else STAND + z
    p = P((0, 0.06 * d + lift(phi)[0], zp), (20 * d, 0, 0), (4 * d, 0, 0), (-18 * d, 0, 0), feet2(0.17, phi=phi) if z is None else jfeet(zp - 0.692, 0.0, 0.15, 30))
    p["hands"] = {s: {"at": add(sh_w(p, s), [k * 0.02, 0.0, -ARML + 0.005]), "pole": [k * 1, 0.3, 0]} for s, k in (("L", -1), ("R", 1))}
    return p
ex("trap_bar_jump", "Trap bar jump", [(0, trap(0.6)), (0.12, trap(0.6)), (0.30, trap(0.0, phi=46)), (0.43, trap(0.0, 0.20)), (0.56, trap(0.12, phi=15)), (0.70, trap(0.5)), (1, trap(0.6))], n=20, view=30, elev=10,
   props=[{"type": "trapbar"}], cat="force-vitesse")
ex("squat_saute_charge", "Squat sauté avec charge légère", [(0, trap(0.0)), (0.28, trap(0.6)), (0.40, trap(0.0, phi=46)), (0.53, trap(0.0, 0.24)), (0.66, trap(0.12, phi=15)), (0.79, trap(0.45)), (1, trap(0.0))],
   n=20, view=35, props=[{"type": "dumbbells"}], cat="force-vitesse")

def splitsq(front, d=0.8, z=None):
    back = "R" if front == "L" else "L"; kf = 1 if front == "R" else -1
    zp = STAND - 0.34 * d if z is None else STAND + z
    p = P((0, 0.0, zp), (6, 0, 0), (2, 0, 0), (-4, 0, 0),
          j={f"shoulder.{front}": [40, -kf * 8, 0], f"shoulder.{back}": [-55, kf * 8, 0], "elbow.L": [-40, 0, 0], "elbow.R": [-40, 0, 0]})
    if z is None:
        p["feet"][front] = flat(kf * 0.11, -0.34); p["feet"][back] = flat(-kf * 0.11, 0.42, phi=56); p["contacts"] = [[f"sole.{front}", 0.0], [f"sole.{back}", 0.0]]
    else:
        p["feet"][front] = air(kf * 0.13, -0.10, zp - 0.70, 15); p["feet"][back] = air(-kf * 0.13, 0.10, zp - 0.70, 30)
    return p
ex("fentes_sautees", "Fentes sautées alternées", [(0, splitsq("L")), (0.14, splitsq("L", 0.55)), (0.25, splitsq("L", 0, 0.16)), (0.36, splitsq("R", 0.55)), (0.5, splitsq("R")),
    (0.64, splitsq("R", 0.55)), (0.75, splitsq("R", 0, 0.16)), (0.86, splitsq("L", 0.55)), (1, splitsq("L"))], n=24, view=82, cat="pliometrie")

B1 = (0, -0.50); B1H = 0.30
ex("box_jump_1j", "Saut sur box sur une jambe", [(0, single("L", 0.05, 0.12, ar=arms(-20))), (0.22, single("L", 0.42, 0.12, ar=arms(50))),
    (0.33, off1("L", 0.12, adv=0.06)), (0.45, single("L", 0.5, -0.26, z=STAND + 0.40, free="tuck", lean=16, ar=arms(-100))),
    (0.55, single("L", 0.18, -0.50, h=B1H, ar=arms(-80, abl=25))), (0.65, single("L", 0.42, -0.50, h=B1H, ar=arms(-70, abl=25))), (0.86, single("L", 0.05, -0.50, h=B1H, ar=arms(-30))), (1, single("L", 0.05, -0.50, h=B1H, ar=arms(-30)))], n=22, view=82, props=[BOX(B1, B1H, (0.62, 0.44))], cat="pliometrie")

def lat1(x, z=None, d=0.34):
    p = single("R", 0.15 if z else d, 0.0, x=x, z=None if z is None else STAND + z, ar=arms(-40, el=-40, abl=28), lean=18 if z else None)
    return p
def lat1off(x, dr): return off1("R", 0.0, x=x, free="back", dx=dr * 0.12, adv=0.0, ar=arms(-60, el=-40, abl=32))
ex("haie_laterale_1j", "Saut latéral sur une jambe par-dessus une haie", [(0, lat1(0.36)), (0.13, lat1off(0.36, -1)), (0.26, lat1(0.0, 0.27)), (0.39, lat1(-0.36, d=0.12)), (0.5, lat1(-0.36)),
    (0.63, lat1off(-0.36, 1)), (0.76, lat1(0.0, 0.27)), (0.89, lat1(0.36, d=0.12)), (1, lat1(0.36))],
   n=22, view=8, elev=10, props=[{"type": "hurdle", "xy": [0, 0], "h": 0.18, "w": 0.7, "rz": 90}], cat="lateral")

BL = (-0.62, 0.0); BLH = 0.32
def lsq(x, d, h=0.0, ar=None):
    return P((x, 0.08 * d, h + STAND - 0.34 * d), (22 * d, 0, 0), (6 * d, 0, 0), (-22 * d, 0, 0), {"L": flat(x - 0.16, 0, h, -8), "R": flat(x + 0.16, 0, h, 8)}, arms=ar or arms(-30 - 50 * d))
ex("box_jump_lateral", "Saut latéral sur box", [(0, lsq(0.30, 0.05)), (0.22, lsq(0.30, 0.6, ar=arms(45))), (0.33, toff(x=0.30, ar=arms(-110))),
    (0.45, P((-0.20, 0.02, BLH + STAND + 0.09), (8, 0, -6), (4, 0, 0), (-6, 0, 0), {"L": air(-0.32, 0.0, BLH + 0.30, 15), "R": air(-0.06, 0.0, BLH + 0.36, 15)}, arms=arms(-90))),
    (0.55, land(h=BLH, x=-0.62, d=0.25, phi=8)), (0.65, lsq(-0.62, 0.5, BLH, ar=arms(-70))), (0.8, lsq(-0.62, 0.4, BLH, ar=arms(-60))), (1, lsq(-0.62, 0.05, BLH))], n=22, view=8, elev=10, props=[BOX(BL, BLH, (0.55, 0.62))], cat="lateral")

DLB = (0.66, 0.0); DLH = 0.32
ex("drop_lateral_1j", "Drop jump latéral, réception sur une jambe", [(0, lsq(0.66, 0.05, DLH)),
    (0.2, P((0.50, 0.0, DLH + STAND - 0.02), (2, 0, -4), (0, 0, 0), (0, 0, 0), {"R": flat(0.82, 0, DLH, 8), "L": air(0.30, 0.0, DLH + ANK + 0.06, 10)}, arms=arms(-30, abl=25))),
    (0.34, single("L", 0.05, 0.0, x=0.05, z=STAND + 0.18, free="bent", ar=arms(-60, abl=30))), (0.44, single("L", 0.12, 0.0, x=0.0, ar=arms(-65, abl=30))), (0.56, single("L", 0.46, 0.0, x=0.0, ar=arms(-70, abl=30))), (0.7, single("L", 0.40, 0.0, x=0.0, ar=arms(-70, abl=30))),
    (1, single("L", 0.40, 0.0, x=0.0, ar=arms(-70, abl=30)))], n=20, view=8, elev=10, props=[BOX(DLB, DLH, (0.55, 0.62))], cat="reception")

SB = 0.02
def slide(x, side):
    """slide board : pied extérieur en butée, appui bas ; side = côté de la butée"""
    k = 1 if side == "R" else -1
    return P((x, 0.10, SB + 0.56), (34, 0, 0), (6, 0, 0), (-30, 0, 0),
             {side: flat(k * 1.02, 0.0, SB, k * 4), ("L" if side == "R" else "R"): flat(x - k * 0.26, 0.0, SB, -k * 4)},
             j={"shoulder.L": [-30 + 35 * k, 12, 0], "shoulder.R": [-30 - 35 * k, -12, 0], "elbow.L": [-35, 0, 0], "elbow.R": [-35, 0, 0]})
def glide(x, k):
    return P((x, 0.10, SB + 0.58), (34, 0, 0), (6, 0, 0), (-30, 0, 0), {"L": flat(x - 0.19, 0.0, SB, -4), "R": flat(x + 0.19, 0.0, SB, 4)},
             j={"shoulder.L": [-30, 12, 0], "shoulder.R": [-30, -12, 0], "elbow.L": [-35, 0, 0], "elbow.R": [-35, 0, 0]})
ex("slide_board", "Slide board latéral", [(0, slide(0.68, "R")), (0.25, glide(0.0, -1)), (0.5, slide(-0.68, "L")), (0.75, glide(0.0, 1)), (1, slide(0.68, "R"))], n=24, view=6, elev=12,
   props=[{"type": "slideboard"}], cat="lateral")

DLX = (0, 0.48); DLXH = 0.45
ex("drop_landing_1j", "Réception sur une jambe depuis une box haute", [(0, P((0, 0.48, DLXH + STAND), (0, 0, 0), (0, 0, 0), (0, 0, 0), feet2(0.14, 0.48, DLXH), arms=arms(-10))),
    (0.2, P((0, 0.30, DLXH + STAND - 0.04), (4, 0, 0), (0, 0, 0), (0, 0, 0), {"R": flat(0.14, 0.48, DLXH), "L": air(-0.12, 0.10, DLXH + ANK + 0.05, 10)}, arms=arms(-30, abl=25))),
    (0.33, single("L", 0.05, -0.04, z=STAND + 0.24, free="tuck", ar=arms(-60, abl=30))), (0.44, single("L", 0.12, -0.10, free="bent", ar=arms(-65, abl=30))), (0.57, single("L", 0.52, -0.10, free="bent", ar=arms(-75, abl=30))), (0.72, single("L", 0.45, -0.10, free="bent", ar=arms(-75, abl=30))),
    (1, single("L", 0.45, -0.10, free="bent", ar=arms(-75, abl=30)))], n=20, view=82, props=[BOX(DLX, DLXH, (0.62, 0.42))], cat="excentrique")

def skipos(p_=0.0):
    p = P((0, 0.12, STAND - 0.30), (30, 0, p_), (6, 0, 0), (-30, 0, 0), feet2(0.15, 0.0, yaw=0),
          {"L": dict(at=[-0.16, -0.30, 0.60]), "R": dict(at=[0.16, -0.30, 0.60])})
    return p
ex("iso_ski_elastique", "Iso position de ski contre élastique", [(0, skipos(0)), (0.5, skipos(-5)), (1, skipos(0))], n=12, view=30, elev=12,
   props=[{"type": "post", "xy": [1.0, -0.2]}, {"type": "band", "anchor": [1.0, -0.30, 0.60]}], cat="isometrique")

FB = 0.575
def midthigh(u):
    """traction isométrique à mi-cuisse : buste presque droit, genoux ~40°, bras tendus qui tirent sur une barre bloquée"""
    p = P((0, 0.075, 0.664 + 0.004 * u), (17 - 2 * u, 0, 0), (0, 0, 0), (-14, 0, 0), feet2(0.13, 0.0, yaw=5))
    p["hands"] = {s: dict(at=[k * 0.205, -0.125, FB], pole=[k, 0.6, 0]) for s, k in (("L", -1), ("R", 1))}
    return p
ex("iso_mi_cuisse", "Iso mi-cuisse contre barre fixe", [(0, midthigh(0)), (0.5, midthigh(1)), (1, midthigh(0))], n=12, view=35, elev=10, props=[{"type": "fixbar", "h": FB - 0.06, "y": -0.135}], cat="isometrique")

def pogo(phi, z=0.0, d=0.0):
    dy, dz = lift(phi)
    if z <= 0: return P((0, dy - 0.02, STAND + dz - d), (3, 0, 0), (0, 0, 0), (0, 0, 0), feet2(0.11, yaw=4, phi=phi), arms=arms(-10, el=-80, abl=12))
    return P((0, dy - 0.02, STAND + dz + z), (3, 0, 0), (0, 0, 0), (0, 0, 0), {"L": air(-0.11, dy, ANK + dz + z, 28, -4), "R": air(0.11, dy, ANK + dz + z, 28, 4)}, arms=arms(-32, el=-80, abl=12))
PG = [(0, pogo(14, d=0.035)), (0.12, pogo(44)), (0.27, pogo(44, 0.15)), (0.42, pogo(30, d=0.008))]
ex("pogo", "Pogo jumps", PG + [(0.5 + t, p) for t, p in PG] + [(1, PG[0][1])], n=20, view=82, cat="reactivite")

def hj(y, d): return single("R", d, y, ar=arms(-10, el=-60))
def hoff(y): return off1("R", y, adv=0.10, ar=arms(-60, el=-60, abl=15))
def hfl(y): return single("R", 0.45, y, z=STAND + 0.24, free="tuck", lean=12, ar=arms(-70, el=-50))
ex("haies_1j", "Haies basses enchaînées sur une jambe", [(0, hj(0.62, 0.34)), (0.13, hoff(0.62)), (0.26, hfl(0.25)), (0.39, hj(-0.10, 0.12)), (0.5, hj(-0.10, 0.34)), (0.63, hoff(-0.10)), (0.76, hfl(-0.45)), (0.89, hj(-0.80, 0.12)), (1, hj(-0.80, 0.34))],
   n=22, view=88, props=[{"type": "hurdle", "xy": [0, 0.25], "h": 0.18, "w": 0.6}, {"type": "hurdle", "xy": [0, -0.45], "h": 0.18, "w": 0.6}], cat="reactivite")

def kpallof(u):
    p = P((0, 0.02, KNEE_Z + DIMS["leg"][0] - HIPZ), (2, 0, 0), (0, 0, 0), (0, 0, 0),
          {s: kneel_foot(k * 0.09, 0.02 + DIMS["leg"][1]) for s, k in (("L", -1), ("R", 1))},
          {"L": dict(at=[-0.03, -0.13 - 0.20 * u, 0.62], pole=[-0.5, 0.6, -1]), "R": dict(at=[0.03, -0.13 - 0.20 * u, 0.62], pole=[0.5, 0.6, -1])},
          contacts=[["kneecap", 0.0, 0.035]])
    return p
ex("pallof_genoux", "Pallof press à genoux explosif", [(0, kpallof(0)), (0.18, kpallof(1)), (0.6, kpallof(1)), (1, kpallof(0))], view=25, elev=14,
   props=[{"type": "post", "xy": [1.15, -0.30]}, {"type": "band", "anchor": [1.15, -0.30, 0.62]}, {"type": "mat", "l": 1.2}], cat="anti-rotation")

def mb(z, reach=0.42, h=0.95, hipz=None, ball=None):
    hz = z * 0.45 if hipz is None else hipz
    p = P((0, 0.06, STAND - 0.10), (8, 0, hz), (6, 0, z - hz), (0, 0, -(z) * 0.4), {"L": flat(-0.20, 0.0, yaw=-10 - 0.4 * hz), "R": flat(0.20, 0.0, yaw=10 - 0.4 * hz) if z > -30 else flat(0.20, 0.0, yaw=-10, phi=35)})
    a = math.radians(z); d = [math.sin(a), -math.cos(a), 0]
    mid = add([0, 0.06, h], mul(d, reach))
    p["hands"] = {"L": {"at": add(mid, [-0.07, 0, 0.03])}, "R": {"at": add(mid, [0.07, 0, -0.03])}}
    p["ball"] = ball or add(mid, mul(d, 0.09)); return p
ex("medball_rotation", "Lancer de médecine-ball en rotation", [(0, mb(8, 0.26, 0.84)), (0.30, mb(66, 0.22, 0.78)), (0.44, mb(0, 0.28, 0.84)), (0.54, mb(-62, 0.34, 0.92)),
    (0.68, mb(-66, 0.30, 0.90, ball=[-1.04, 0.02, 0.98])), (0.84, mb(-30, 0.28, 0.86)), (1, mb(8, 0.26, 0.84))],
   n=20, view=18, elev=12, props=[{"type": "ball", "r": 0.11}, {"type": "wall", "xy": [-1.2, 0], "w": 1.6, "rz": 90}], cat="rotation")

BOSU = 0.18
def bosu(sw):
    p = single("L", 0.22, 0.0, x=0.0, h=BOSU, ar=arms(-12, el=-10, abl=58), lean=8)
    p["root_rot"][1] = 4 * sw; p["j"]["spine"][1] = -3 * sw; p["pelvis"][0] += 0.015 * sw
    return p
ex("bosu_1j", "Équilibre sur une jambe sur demi-sphère", [(0, bosu(1)), (0.5, bosu(-1)), (1, bosu(1))], n=16, view=25, elev=10, props=[{"type": "bosu"}], cat="proprioception")

def star(x, y, d=0.30, z=None):
    return single("L", d, y, x=x, z=z, ar=arms(-45, el=-35, abl=30))
ex("sauts_etoile_1j", "Sauts en étoile sur une jambe", [(0, star(0, 0)), (0.12, star(0, -0.18, 0.12, STAND + 0.14)), (0.25, star(0, -0.36)), (0.37, star(0, -0.18, 0.12, STAND + 0.14)),
    (0.5, star(0, 0)), (0.62, star(0.18, 0, 0.12, STAND + 0.14)), (0.75, star(0.36, 0)), (0.87, star(0.18, 0, 0.12, STAND + 0.14)), (1, star(0, 0))], n=26, view=30, elev=25, cat="proprioception")

def shuf(x, w=0.30, air_=0.0, lead=None):
    pe = P((x, 0.10, STAND - 0.28 + air_), (30, 0, 0), (6, 0, 0), (-28, 0, 0), arms=arms(-45, el=-60, abl=22))
    if air_ > 0: pe["feet"] = {"L": air(x - w, 0, ANK + 0.06, 5, -6), "R": air(x + w, 0, ANK + 0.06, 5, 6)}
    else: pe["feet"] = {"L": flat(x - w, 0, yaw=-6), "R": flat(x + w, 0, yaw=6)}; pe["contacts"] = [["sole.L", 0.0], ["sole.R", 0.0]]
    return pe
ex("pas_chasses", "Pas chassés réactifs", [(0, shuf(0.45)), (0.17, shuf(0.26, 0.24, 0.04)), (0.33, shuf(0.08, 0.32)), (0.5, shuf(-0.10, 0.24, 0.04)), (0.67, shuf(-0.28, 0.32)),
    (0.83, shuf(0.08, 0.24, 0.04)), (1, shuf(0.45))], n=24, view=8, elev=10, cat="coordination")

# ---------------------------------------------------------------- interpolation (positions des appuis comprises)
def _tan(v0, v1, v2, h0, h1):
    """tangente monotone (PCHIP) : pas d'arrêt parasite entre deux étapes, jamais de dépassement"""
    a, b = (v1 - v0) / h0, (v2 - v1) / h1
    if a * b <= 0: return 0.0
    w1, w2 = 2 * h1 + h0, h1 + 2 * h0
    return (w1 + w2) / (w1 / a + w2 / b)
def _g(p, path, dflt=None):
    for k in path:
        if isinstance(p, dict):
            if k not in p: return dflt
            p = p[k]
        else: p = p[k]
    return p
def interp(keys, t):
    n = len(keys); cyc = json.dumps(keys[0][1]) == json.dumps(keys[-1][1])
    for i in range(n - 1):
        (t0, p0), (t1, p1) = keys[i], keys[i + 1]
        if not (t0 <= t <= t1): continue
        h = t1 - t0; f = (t - t0) / h
        prv = keys[i - 1] if i > 0 else ((keys[-2][0] - 1, keys[-2][1]) if cyc else None)
        nxt = keys[i + 2] if i + 2 < n else ((keys[1][0] + 1, keys[1][1]) if cyc else None)
        h00, h10, h01, h11 = 2*f**3 - 3*f**2 + 1, f**3 - 2*f**2 + f, -2*f**3 + 3*f**2, f**3 - f**2
        def num(a, b, path, dflt):
            va = _g(prv[1], path, dflt) if prv else None; vb = _g(nxt[1], path, dflt) if nxt else None
            m0 = _tan(va, a, b, t0 - prv[0], h) if isinstance(va, (int, float)) else 0.0
            m1 = _tan(a, b, vb, h, nxt[0] - t1) if isinstance(vb, (int, float)) else 0.0
            return h00 * a + h10 * h * m0 + h01 * b + h11 * h * m1
        def rec(a, b, path, dflt=None):
            if isinstance(a, bool) or isinstance(b, bool): return a if f < 0.5 else b
            if isinstance(a, (int, float)) and isinstance(b, (int, float)): return num(a, b, path, dflt)
            if isinstance(a, list) and isinstance(b, list) and len(a) == len(b): return [rec(x, y, path + [q]) for q, (x, y) in enumerate(zip(a, b))]
            if isinstance(a, dict) and isinstance(b, dict): return {k: rec(a[k], b[k], path + [k]) if k in b else a[k] for k in a}
            return a if f < 0.5 else b
        out = {k: rec(p0[k], p1[k], [k]) if k in p1 else p0[k] for k in p0 if k not in ("j", "contacts")}
        z = [0, 0, 0]; out["j"] = {}
        for k in set(p0["j"]) | set(p1["j"]):
            a, b = p0["j"].get(k, z), p1["j"].get(k, z); r = []
            for q in range(3):
                va = prv[1]["j"].get(k, z)[q] if prv else None; vb = nxt[1]["j"].get(k, z)[q] if nxt else None
                m0 = _tan(va, a[q], b[q], t0 - prv[0], h) if prv else 0.0; m1 = _tan(a[q], b[q], vb, h, nxt[0] - t1) if nxt else 0.0
                r.append(h00 * a[q] + h10 * h * m0 + h01 * b[q] + h11 * h * m1)
            out["j"][k] = r
        if f <= 1e-6: out["contacts"] = p0["contacts"]
        elif f >= 1 - 1e-6: out["contacts"] = p1["contacts"]
        else: out["contacts"] = [c for c in p0["contacts"] if c in p1["contacts"]]
        for s in ("feet", "hands"):
            if set(p0[s]) != set(p1[s]): raise SystemExit(f"appuis incohérents {s} {set(p0[s])} {set(p1[s])}")
        for s in out["feet"]:
            a, b = p0["feet"][s], p1["feet"][s]; o = out["feet"][s]
            if f <= 1e-6 or f >= 1 - 1e-6: out["feet"][s] = dict(a if f < 0.5 else b); out["feet"][s].pop("plant", None); continue
            if not (a.get("air") and b.get("air")): o.pop("air", None)
            if "plant" in a and "plant" in b: solve_plant(o)
            o.pop("plant", None)
        return out
    return keys[-1][1]

# durée réelle d'un cycle (s) : tempo contrôlé pour la force, temps de vol crédible pour les sauts
DUR.update(dict(squat=2.8, squat_1j=3.0, chaise_1j=3.2, step_up=3.0, step_down=3.6, fente_avant=3.0, fente_arriere=3.0, fente_laterale=3.0, bulgare=3.0, rdl_1j=3.2,
    hip_thrust=2.6, pont_1j=2.6, nordic=4.0, chaise_mur=3.6, mollets=2.0, squat_saute=1.7, drop_jump=2.4, box_jump=2.6, skater_jump=1.9, sauts_lateraux=1.3, reception_1j=2.2,
    planche=3.0, planche_laterale=3.0, pallof=2.8, hollow=3.0, dead_bug=4.4, bird_dog=4.6, rotation_elastique=2.4, mobilite_cheville=3.2, mobilite_hanche=3.6, copenhagen=2.8,
    saut_longueur_1j=2.4, bounds=1.7, saut_sprint=2.6, trap_bar_jump=1.8, squat_saute_charge=1.8, fentes_sautees=1.9, box_jump_1j=2.6, haie_laterale_1j=1.9, box_jump_lateral=2.6,
    drop_lateral_1j=2.6, slide_board=2.6, drop_landing_1j=2.8, iso_ski_elastique=2.6, iso_mi_cuisse=2.6, pogo=0.95, haies_1j=1.9, pallof_genoux=2.2, medball_rotation=2.2,
    bosu_1j=2.6, sauts_etoile_1j=2.6, pas_chasses=2.2))
FLUIDE = {'squat_saute', 'drop_jump', 'box_jump', 'skater_jump', 'sauts_lateraux', 'reception_1j', 'saut_longueur_1j', 'bounds', 'saut_sprint', 'trap_bar_jump', 'squat_saute_charge', 'fentes_sautees',
    'box_jump_1j', 'haie_laterale_1j', 'box_jump_lateral', 'drop_lateral_1j', 'slide_board', 'drop_landing_1j', 'pogo', 'haies_1j', 'medball_rotation', 'sauts_etoile_1j', 'pas_chasses'}
ONE_WAY = {"box_jump", "drop_jump", "reception_1j", "saut_longueur_1j", "bounds", "saut_sprint", "box_jump_1j", "box_jump_lateral", "drop_lateral_1j", "drop_landing_1j", "haies_1j"}

def main():
    res = int(sys.argv[1]) if len(sys.argv) > 1 else 480; samples = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    only = sys.argv[3].split(",") if len(sys.argv) > 3 and sys.argv[3] != "ALL" else None
    nf = int(sys.argv[4]) if len(sys.argv) > 4 else None
    out = os.environ.get("JOBS", OUT); os.makedirs(out, exist_ok=True)
    cat = []
    for e in EX:
        loop = e["id"] not in ONE_WAY
        n = nf or (14 if e["id"] in ("planche", "planche_laterale", "hollow", "bosu_1j", "iso_ski_elastique", "iso_mi_cuisse") else max(18, min(28, round(DUR[e["id"]] * 14))))
        fl = nf is None and e['id'] in FLUIDE      # mouvements rapides : 28 images calculées par seconde
        if fl: n = 2 * n if loop else 2 * n - 1
        frames = [json.loads(json.dumps(interp(e["keys"], i / (n if loop else n - 1)))) for i in range(n)]      # boucle : la dernière image enchaîne sur la première
        for f in frames: f.pop("_bench", None)
        job = {"out_dir": os.environ.get("OUTD", "/root/lib/out") + "/" + e["id"], "view": e["view"], "elev": e["elev"], "res": res, "samples": samples,
               "props": e["props"], "frames": frames, "fluide": fl, "key_side": 1 if e["id"] in ("mobilite_cheville", "medball_rotation") else -1, "static": e["cat"] in ("force", "excentrique", "isometrique", "proprioception", "anti-rotation", "mobilite", "reception") and e["id"] not in ("nordic", "chaise_mur", "hip_thrust", "pont_1j", "mollets"), "check_only": bool(os.environ.get("CHECK"))}
        if only is None or e["id"] in only:
            json.dump(job, open(f"{out}/{e['id']}.json", "w"))
        cat.append({"id": e["id"], "name": e["name"], "cat": e["cat"], "frames": n, "dur": DUR[e["id"]], "loop": loop})
    json.dump(cat, open(os.environ.get("CATALOG", "/root/lib/catalog.json"), "w"), ensure_ascii=False, indent=1)
    print(len(EX), "exercices")
if __name__ == "__main__": main()
