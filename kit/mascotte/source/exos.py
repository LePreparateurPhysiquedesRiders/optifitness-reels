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
def flat(x, y, h=0.0, yaw=0.0):
    return {"at": [x, y, h + ANK], "pitch": 0.0, "yaw": yaw, "_c": h}
def toe(x, ytoe, phi, h=0.0, yaw=0.0):
    """pied sur l'avant-pied (talon levé) : pointe posée en (x, ytoe, h), angle phi"""
    a = math.radians(phi)
    return {"at": [x, ytoe + TOE * math.cos(a) - ANK * math.sin(a), h + TOE * math.sin(a) + ANK * math.cos(a)], "pitch": phi, "yaw": yaw, "_c": h}
def air(x, y, z, pitch=20.0, yaw=0.0):
    """pied en l'air : orienté par rapport au tibia (flexion plantaire 'pitch', anatomique)"""
    if z < ANK + 0.04: return {"at": [x, y, max(z, ANK)], "pitch": 0.0, "yaw": yaw}     # pied au ras du sol : à plat
    return {"at": [x, y, z], "pitch": min(max(pitch, 10.0), 40.0), "yaw": yaw, "air": True}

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
def ex(id_, name, keys, n=16, view=60, elev=8, props=None, cat=""):
    EX.append({"id": id_, "name": name, "cat": cat, "keys": keys, "n": n, "view": view, "elev": elev, "props": props or []})
BOX = lambda xy=(0, -0.42), h=0.42, wd=(0.62, 0.5): {"type": "box", "xy": list(xy), "h": h, "wd": list(wd)}

def feet2(w=0.16, y=0.0, h=0.0, yaw=8):
    return {"L": flat(-w, y, h, -yaw), "R": flat(w, y, h, yaw)}

# =============================================================== FORCE — BAS DU CORPS
def squat(u):
    return P((0, 0.10 * u, STAND - 0.37 * u), (26 * u, 0, 0), (10 * u, 0, 0), (-30 * u, 0, 0), feet2(0.17, yaw=10), arms=arms(-25 - 60 * u, el=-10))
ex("squat", "Squat", [(0, squat(0)), (0.5, squat(1)), (1, squat(0))], view=60, cat="force")

def pistol(u):
    p = P((-0.12, 0.12 * u, STAND - 0.40 * u), (34 * u, 0, 0), (10 * u, 0, 0), (-34 * u, 0, 0), {"L": dict(flat(-0.12, 0, yaw=-6), pole=[-0.05, -1, 0])}, arms=arms(-30 - 75 * u, el=-4, abl=6 + 8 * u))
    p["feet"]["R"] = leg_dir(p, "R", [0.02, -0.55 - 0.35 * u, -0.75 + 1.0 * u], pitch=5)
    return p
ex("squat_1j", "Squat sur une jambe", [(0, pistol(0)), (0.5, pistol(1)), (1, pistol(0))], view=84, cat="force")

def chair1(u):  # s'asseoir sur une chaise basse sur une jambe (dos à la chaise) puis se relever
    p = P((-0.06, 0.06 + 0.24 * u, STAND - 0.135 * u ** 1.6), (34 * u, 0, 0), (8 * u, 0, 0), (-30 * u, 0, 0), {"L": flat(-0.09, 0.02)},
          arms=arms(-35 - 50 * u, el=-8), contacts=[["hipball", 0.43, 0.03]] if u > 0.99 else None)
    p["feet"]["L"]["pole"] = [-0.08, -1, 0]
    p["feet"]["R"] = leg_dir(p, "R", [0.02, -0.75, -0.55 + 0.65 * u], pitch=5)
    return p
ex("chaise_1j", "Chaise sur une jambe", [(0, chair1(0)), (0.22, chair1(0.55)), (0.34, chair1(0.85)), (0.42, chair1(1)), (0.58, chair1(1)), (0.66, chair1(0.85)), (0.78, chair1(0.55)), (1, chair1(0))], view=72, props=[{"type": "chair", "h": 0.40}], cat="force")

# montée sur box : pied droit sur la box, poussée, montée de genou gauche, redescente contrôlée
BOXF = (0, -0.47); BH = 0.42
def stepup(u, knee=0.0):
    yp = 0.06 - 0.46 * u; zp = 0.78 + (BH + STAND - 0.78) * u
    feet = {"R": dict(flat(0.11, -0.40, BH, 6), pole=[0.05, -1, 0])}
    if knee > 0: feet["L"] = air(-0.13, yp - 0.30 * knee, zp - 0.70 + 0.42 * knee, pitch=15)
    elif u > 0: feet["L"] = toe(-0.11, -0.08, 45)
    else: feet["L"] = flat(-0.13, 0.16)
    return P((0.02, yp, zp), (18 * (1 - u) + 4, 0, 0), (6, 0, 0), (-14 * (1 - u), 0, 0), feet,
             arms=arms(-30 + 60 * u * (1 if knee else 0.5), 30 - 70 * u, el=-40))
def stepup_mid(u):
    p = stepup(u); p["feet"]["L"] = air(-0.13, -0.12, BH + ANK + 0.20, 20)
    p["contacts"] = [c for c in p["contacts"] if c[0] != "sole.L"]; return p
ex("step_up", "Montée sur box", [(0, stepup(0)), (0.16, stepup(0.25)), (0.29, stepup_mid(0.65)), (0.42, stepup(1, 1)), (0.58, stepup(1, 1)), (0.71, stepup_mid(0.65)), (0.84, stepup(0.25)), (1, stepup(0))],
   n=20, view=72, props=[BOX(BOXF, BH)], cat="force")

# step down lent : debout sur une box basse, on descend le talon droit toucher le sol devant, sans s'écrouler
SDH = 0.30
def stepdown(u):
    p = P((-0.02, 0.11 + 0.07 * u, SDH + STAND - 0.31 * u), (6 + 30 * u, 0, 0), (4, 0, 0), (-18 * u, 0, 0),
          {"L": flat(-0.10, 0.15, SDH, -4)}, arms=arms(-40 - 40 * u, el=-10))
    p["feet"]["R"] = {"at": [0.10, -0.17 - 0.10 * u, SDH + 0.18 + (ANK - SDH - 0.18 + 0.005) * u], "pitch": -10 * u}
    if u > 0.99: p["contacts"].append(["sole.R", 0.0, 0.035])
    return p
ex("step_down", "Step down lent", [(0, stepdown(0)), (0.3, stepdown(0.5)), (0.6, stepdown(1)), (0.72, stepdown(1)), (1, stepdown(0))], view=78,
   props=[BOX((0, 0.12), SDH, (0.62, 0.46))], cat="excentrique")

def lunge_f(u, back=False):
    """fente : pied gauche fixe ; pied droit avance (back=False) ou pied gauche recule (back=True)"""
    if not back:
        fy = -0.62 * min(1, u * 1.6)
        p = P((0, -0.30 * u, STAND - 0.36 * u), (4 * u, 0, 0), (0, 0, 0), (0, 0, 0),
              {"R": flat(0.13, fy) if u > 0.6 else air(0.13, fy, ANK + 0.12 * math.sin(math.pi * min(1, u / 0.6)), 0),
               "L": toe(-0.11, -0.10, 70 * u) if u > 0 else flat(-0.11, 0)}, arms=arms(-8, el=-95, abl=40))
    else:
        by = 0.66 * min(1, u * 1.6)
        p = P((0, 0.30 * u, STAND - 0.36 * u), (10 * u, 0, 0), (0, 0, 0), (-8 * u, 0, 0),
              {"R": flat(0.13, 0),
               "L": toe(-0.11, by - 0.14, 70) if u > 0.6 else air(-0.13, by, ANK + 0.10 * math.sin(math.pi * min(1, u / 0.6)), 20 * u)}, arms=arms(-8, el=-95, abl=40))
    return p
ex("fente_avant", "Fente avant", [(0, lunge_f(0)), (0.25, lunge_f(0.62)), (0.5, lunge_f(1)), (0.75, lunge_f(0.62)), (1, lunge_f(0))], n=20, view=82, cat="force")
ex("fente_arriere", "Fente arrière", [(0, lunge_f(0, True)), (0.25, lunge_f(0.62, True)), (0.5, lunge_f(1, True)), (0.75, lunge_f(0.62, True)), (1, lunge_f(0, True))], n=20, view=82, cat="force")

def latl(u, step=None):
    step = u if step is None else step
    xr = 0.17 + 0.58 * step
    return P((0.08 + 0.40 * u, 0.10 * u, STAND - 0.32 * u), (32 * u, 0, -6 * u), (6 * u, 0, 0), (-30 * u, 0, 0),
             {"L": flat(-0.20, 0, yaw=-30), "R": flat(xr, 0, yaw=18) if step >= 1 or step == 0 else air(xr, 0, ANK + 0.03, 0, 18)},
             arms=arms(-30 - 55 * u, el=-20))
ex("fente_laterale", "Fente latérale", [(0, latl(0)), (0.22, latl(0.15, 0.45)), (0.32, latl(0.55, 1)), (0.55, latl(1, 1)), (0.68, latl(0.55, 1)), (0.8, latl(0.15, 0.45)), (1, latl(0))],
   n=20, view=15, elev=10, cat="lateral")

BENCH = (0, 0.50)
def bulg(u):
    return P((0, -0.10 + 0.03 * u, 0.70 - 0.24 * u), (10 + 8 * u, 0, 0), (2, 0, 0), (-8 * u, 0, 0),
             {"L": flat(-0.10, -0.42), "R": {"at": [0.09, 0.34, 0.42 + 0.06], "rot": [140, 0, 0], "pole": [0, -0.4, -1]}},
             arms=arms(-10, el=-12), contacts=[["boot.R", 0.42, 0.06]])
ex("bulgare", "Squat bulgare", [(0, bulg(0)), (0.5, bulg(1)), (1, bulg(0))], view=82, props=[BOX(BENCH, 0.42, (0.5, 0.42))], cat="force")

def rdl(u):
    a = 82 * u
    p = P((-0.12, 0.10 * u, STAND - 0.06 * u), (a, 0, 0), (0, 0, 0), (-6 * u, 0, 0), {"L": flat(-0.12, 0)},
          j={"shoulder.L": [-a, 4, 0], "shoulder.R": [-a, -4, 0], "elbow.L": [-4, 0, 0], "elbow.R": [-4, 0, 0]})
    up = up_w(p)
    p["feet"]["R"] = leg_dir(p, "R", [0.0, -up[1] + 0.30 * (1 - u), -up[2] - 0.9 * (1 - u)], L=0.60 + 0.055 * u, pitch=25 + 40 * u)
    return p
ex("rdl_1j", "Soulevé de terre sur une jambe", [(0, rdl(0)), (0.5, rdl(1)), (1, rdl(0))], view=86, cat="force")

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
    if catch: hands = {s: hand_floor(k * 0.17, -0.70, 0) for s, k in (("L", -1), ("R", 1))}
    else: hands = {s: hand_rel([k * -0.07, -0.20, -0.16 - 0.10 * a / 60]) for s, k in (("L", -1), ("R", 1))}
    return P(pel, (a, 0, 0), (0, 0, 0), (-0.35 * a, 0, 0), feet, hands, contacts=[["kneecap", 0.0, 0.035]])
ex("nordic", "Nordic hamstring", [(0, nordic(0)), (0.55, nordic(52)), (0.7, nordic(66, True)), (0.78, nordic(60, True)), (1, nordic(0))], n=20, view=88,
   props=[{"type": "pad", "at": [0, 0.40, 0.17]}, {"type": "mat", "y": -0.2, "l": 1.9}], cat="excentrique")

def wallsit(u):
    return P((0, 0.08, 0.63 - 0.18 * u), (0, 0, 0), (0, 0, 0), (0, 0, 0), feet2(0.13, -0.26, yaw=6), arms=arms(-10 - 70 * u, el=-8))
ex("chaise_mur", "Chaise au mur", [(0, wallsit(0)), (0.35, wallsit(1)), (0.8, wallsit(1)), (1, wallsit(0))], view=75, props=[{"type": "wall", "xy": [0, 0.24], "w": 1.4}], cat="isometrique")

def calf(phi):
    a = math.radians(phi); az = TOE * math.sin(a) + ANK * math.cos(a)
    return P((0, -0.02 + (TOE * math.cos(a) - ANK * math.sin(a)) - TOE, az + 0.71), (2, 0, 0), (0, 0, 0), (0, 0, 0),
             {"L": toe(-0.15, -TOE, phi), "R": toe(0.15, -TOE, phi)}, arms=arms(-4, el=-8))
ex("mollets", "Mollets debout", [(0, calf(0)), (0.4, calf(55)), (0.6, calf(55)), (1, calf(0))], view=86, cat="force")

# =============================================================== EXPLOSIVITÉ / RÉCEPTIONS
def jfeet(z=None, y=0.0, w=0.16, pitch=30):
    if z is None: return feet2(w, y)
    pitch = max(0.0, min(pitch, (z - ANK) * 220))
    return {"L": air(-w, y, z, pitch, -8), "R": air(w, y, z, pitch, 8)}
def sq(d, y=0.0, h=0.0, ar=None, extra=0.0):
    return P((0, y + 0.10 * d, h + STAND - 0.36 * d), (24 * d, 0, 0), (8 * d, 0, 0), (-26 * d, 0, 0), feet2(0.16, y, h, 8), arms=ar or arms(-30 - 50 * d, el=-12))
def fly(z, y=0.0, ar=None, tuck=0.0, h0=0.0):
    zp = h0 + STAND + 0.03 + z
    return P((0, y + 0.03 * tuck, zp), (8 * tuck, 0, 0), (6 * tuck, 0, 0), (-10 * tuck, 0, 0),
             jfeet(zp - 0.73 + 0.36 * tuck, y - 0.10 * tuck), arms=ar or arms(-150, el=-5))
ex("squat_saute", "Squat sauté", [(0, sq(0)), (0.28, sq(0.75, ar=arms(45, el=-10))), (0.42, sq(0.05, ar=arms(-150, el=-5))), (0.55, fly(0.34)),
    (0.7, sq(0.05, ar=arms(-60))), (0.82, sq(0.5, ar=arms(-70))), (1, sq(0))], n=20, view=60, cat="pliometrie")

DJ = (0, 0.50); DJH = 0.40
def dj_stand(): return P((0, 0.50, DJH + STAND), (0, 0, 0), (0, 0, 0), (0, 0, 0), feet2(0.16, 0.50, DJH), arms=arms(-8))
def dj_step():
    return P((0, 0.30, DJH + STAND - 0.05), (6, 0, 0), (0, 0, 0), (0, 0, 0), {"L": flat(-0.16, 0.50, DJH), "R": air(0.16, 0.08, DJH + ANK + 0.05, 10)}, arms=arms(-20))
def dj_fall(): return P((0, 0.06, 0.26 + STAND), (4, 0, 0), (0, 0, 0), (0, 0, 0), {"L": air(-0.16, 0.08, 0.50, 25), "R": air(0.16, 0.0, 0.44, 25)}, arms=arms(-40, el=-20, abl=25))
ex("drop_jump", "Drop jump", [(0, dj_stand()), (0.15, dj_step()), (0.3, dj_fall()), (0.4, sq(0.32, -0.02, ar=arms(35))), (0.48, sq(0.0, -0.02, ar=arms(-150, el=-5))),
    (0.6, fly(0.36, -0.04)), (0.72, sq(0.0, -0.06, ar=arms(-60))), (0.84, sq(0.42, -0.06, ar=arms(-70))), (1, sq(0, -0.06))], n=24, view=82, props=[BOX(DJ, DJH, (0.62, 0.42))], cat="pliometrie")

BJ = (0, -0.55); BJH = 0.42
ex("box_jump", "Box jump", [(0, sq(0, 0.08)), (0.2, sq(0.7, 0.08, ar=arms(50))), (0.32, sq(0.05, 0.02, ar=arms(-120))),
    (0.48, P((0, -0.25, 1.38), (14, 0, 0), (6, 0, 0), (-10, 0, 0), jfeet(BJH + 0.30, -0.18, pitch=10), arms=arms(-90))),
    (0.62, sq(0.6, -0.55, BJH, ar=arms(-80))), (0.8, sq(0.45, -0.55, BJH, ar=arms(-70))), (1, sq(0, -0.55, BJH))], n=22, view=82, props=[BOX(BJ, BJH, (0.62, 0.42))], cat="pliometrie")

def skater(side, d=1.0, x=0.0):
    """réception skater sur 'side', jambe libre croisée derrière"""
    o = "L" if side == "R" else "R"; k = 1 if side == "R" else -1
    p = P((x - k * 0.06, 0.10 * d, STAND - 0.30 * d), (34 * d, 0, -10 * k * d), (6, 0, 0), (-28 * d, 0, 0), {side: flat(x, 0.0, yaw=k * 6)},
          j={f"shoulder.{side}": [30, -k * 10, 0], f"shoulder.{o}": [-75, k * 12, 0], "elbow.L": [-20, 0, 0], "elbow.R": [-20, 0, 0]})
    p["feet"][o] = air(x - k * 0.18, 0.42, ANK + 0.10, 45, -k * 10)
    return p
def skfly(x, k):
    return P((x, 0.04, STAND + 0.22), (18, 0, 0), (4, 0, 0), (-12, 0, 0), {"L": air(x - 0.15, 0.10, 0.48, 30), "R": air(x + 0.15, 0.10, 0.48, 30)},
             j={"shoulder.L": [-30 * k, 10, 0], "shoulder.R": [30 * k, -10, 0], "elbow.L": [-20, 0, 0], "elbow.R": [-20, 0, 0]})
ex("skater_jump", "Skater jump", [(0, skater("R", 1, 0.55)), (0.25, skfly(0.0, 1)), (0.5, skater("L", 1, -0.55)), (0.75, skfly(0.0, -1)), (1, skater("R", 1, 0.55))], n=24, view=22, elev=14, cat="lateral")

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
    lean = 26 * d + 4 if lean is None else lean
    zp = (h + STAND - 0.34 * d) if z is None else z
    p = P((x - k * 0.08, y + 0.10 * d, zp), (lean, 0, 0), (4, 0, 0), (-lean * 0.8, 0, 0),
          {side: flat(x, y, h) if z is None else air(x, y, zp - 0.74 + 0.30 * d, 15)}, arms=ar or arms(-50 - 30 * d, el=-15, abl=20))
    hw = hip_w(p, o)
    if free == "back": p["feet"][o] = air(hw[0], hw[1] + 0.30, max(hw[2] - 0.38, h + 0.30), 40)
    elif free == "front": p["feet"][o] = air(hw[0], hw[1] - 0.40, hw[2] - 0.40, 10)
    elif free == "bent": p["feet"][o] = air(hw[0], hw[1] + 0.10, max(hw[2] - 0.44, h + 0.24), 30)
    elif free == "tuck": p["feet"][o] = air(hw[0], hw[1] - 0.14, hw[2] - 0.30, 20)
    return p
ex("reception_1j", "Réception sur une jambe tenue", [(0, single("L", 0.05, z=STAND + 0.20, ar=arms(-120, el=-10, abl=25))), (0.3, single("L", 0.0, ar=arms(-90, abl=25))),
    (0.45, single("L", 0.62, ar=arms(-70, abl=30))), (1, single("L", 0.55, ar=arms(-70, abl=30)))], n=18, view=40, cat="reception")

# =============================================================== GAINAGE / TRONC
def plank(dip=0.0):
    phi = 87 - 1 * dip
    a = math.radians(phi); u = [0, -math.sin(a), math.cos(a)]
    S = [0, -0.40, DIMS["arm"][0] + 0.035]   # épaules à l'aplomb des coudes
    pel = add(S, mul(u, -SHZT))
    an = add(pel, mul(u, HIPZ - LEGL))
    return P(pel, (phi, 0, 0), (0, 0, 0), (-12, 0, 0), {s: {"at": [k * 0.12, an[1], an[2]], "pitch": 82} for s, k in (("L", -1), ("R", 1))},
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
    return P((0, 0.0 - 0.15 * u, 0.71 - 0.07 * u), (6, 0, 0), (2, 0, 0), (0, 0, 0),
             {"L": flat(-0.10, -0.30), "R": toe(0.10, 0.16, 40)},
             {s: dict(at=[k * 0.16, -0.53, 0.98], pole=[k * 0.6, 0.6, -0.6], _c=None) for s, k in (("L", -1), ("R", 1))})
def _fix_kw(p):
    p["contacts"] = [c for c in p["contacts"] if c[1] is not None]; return p
ex("mobilite_cheville", "Mobilité de cheville genou au mur", [(0, _fix_kw(kneewall(0))), (0.5, _fix_kw(kneewall(1))), (1, _fix_kw(kneewall(0)))], view=82,
   props=[{"type": "wall", "xy": [0, -0.72], "w": 1.4}], cat="mobilite")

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
ex("saut_longueur_1j", "Saut en longueur sur une jambe", [(0, single("L", 0.05, 0.40, ar=arms(-20))), (0.22, single("L", 0.55, 0.40, ar=arms(50, el=-10))),
    (0.34, single("L", 0.05, 0.30, lean=18, ar=arms(-120))), (0.5, single("L", 0.2, -0.05, z=STAND + 0.20, free="tuck", lean=14, ar=arms(-120))),
    (0.66, single("L", 0.62, -0.45, ar=arms(-80, abl=25))), (1, single("L", 0.55, -0.45, ar=arms(-75, abl=25)))], n=22, view=88, cat="horizontal")

def stride(side, y, d=0.3):
    """appui de foulée bondissante sur 'side' ; genou opposé monté devant"""
    o = "L" if side == "R" else "R"; k = 1 if side == "R" else -1
    p = P((0, y - 0.04, STAND - 0.30 * d), (14, 0, 0), (4, 0, 0), (-8, 0, 0), {side: flat(k * 0.12, y)},
          j={f"shoulder.{side}": [-60, -k * 8, 0], f"shoulder.{o}": [40, k * 8, 0], f"elbow.{side}": [-70, 0, 0], f"elbow.{o}": [-25, 0, 0]})
    hw = hip_w(p, o); p["feet"][o] = air(hw[0], hw[1] - 0.18, hw[2] - 0.40, 20); return p
def bfly(front, y):
    back = "R" if front == "L" else "L"; k = 1 if front == "R" else -1
    p = P((0, y, STAND + 0.14), (12, 0, 0), (4, 0, 0), (-8, 0, 0),
          j={f"shoulder.{back}": [-65, -k * 8, 0], f"shoulder.{front}": [45, k * 8, 0], f"elbow.{back}": [-70, 0, 0], f"elbow.{front}": [-25, 0, 0]})
    hf, hb = hip_w(p, front), hip_w(p, back)
    p["feet"][front] = air(hf[0], hf[1] - 0.20, hf[2] - 0.38, 15); p["feet"][back] = air(hb[0], hb[1] + 0.45, hb[2] - 0.48, 50); return p
ex("bounds", "Foulées bondissantes", [(0, stride("L", 0.75)), (0.25, bfly("R", 0.38)), (0.5, stride("R", 0.0)), (0.75, bfly("L", -0.38)), (1, stride("L", -0.75))], n=22, view=88, cat="horizontal")

def run(side, y, lean=22):
    p = stride(side, y, 0.25); p["root_rot"] = [lean, 0, 0]
    o = "L" if side == "R" else "R"; hw = hip_w(p, o); p["feet"][o] = air(hw[0], hw[1] + 0.30, hw[2] - 0.42, 45); return p
ex("saut_sprint", "Saut en longueur puis sprint", [(0, sq(0.6, 0.75, ar=arms(55))), (0.18, sq(0.05, 0.62, ar=arms(-130))), (0.32, fly(0.28, 0.25, ar=arms(-120), tuck=0.8)),
    (0.46, sq(0.5, -0.18, ar=arms(-60))), (0.62, run("R", -0.42)), (0.78, run("L", -0.80)), (1, run("R", -1.18))], n=24, view=88, cat="horizontal")

def trap(d, z=None):
    zp = STAND - 0.30 * d if z is None else STAND + z
    p = P((0, 0.06 * d, zp), (20 * d, 0, 0), (4 * d, 0, 0), (-18 * d, 0, 0), feet2(0.17) if z is None else jfeet(zp - 0.72, 0.0, 0.17, 30))
    p["hands"] = {s: {"at": add(sh_w(p, s), [k * 0.02, 0.0, -ARML + 0.005]), "pole": [k * 1, 0.3, 0]} for s, k in (("L", -1), ("R", 1))}
    return p
ex("trap_bar_jump", "Trap bar jump", [(0, trap(0.45)), (0.3, trap(0.0, 0.22)), (0.42, trap(0.0, 0.30)), (0.56, trap(0.0, 0.18)), (0.7, trap(0.45)), (1, trap(0.45))], n=20, view=30, elev=10,
   props=[{"type": "trapbar"}], cat="force-vitesse")
ex("squat_saute_charge", "Squat sauté avec charge légère", [(0, trap(0.0)), (0.28, trap(0.6)), (0.42, trap(0.0, 0.05)), (0.52, trap(0.0, 0.26)), (0.64, trap(0.0, 0.05)), (0.78, trap(0.45)), (1, trap(0.0))],
   n=20, view=35, props=[{"type": "dumbbells"}], cat="force-vitesse")

def splitsq(front, d=0.8, z=None):
    back = "R" if front == "L" else "L"; kf = 1 if front == "R" else -1
    zp = STAND - 0.34 * d if z is None else STAND + z
    p = P((0, 0.0, zp), (4, 0, 0), (2, 0, 0), (-4, 0, 0),
          j={f"shoulder.{front}": [40, -kf * 8, 0], f"shoulder.{back}": [-55, kf * 8, 0], "elbow.L": [-40, 0, 0], "elbow.R": [-40, 0, 0]})
    if z is None:
        p["feet"][front] = flat(kf * 0.11, -0.46); p["feet"][back] = toe(-kf * 0.11, 0.30, 68); p["contacts"] = [[f"sole.{front}", 0.0], [f"sole.{back}", 0.0]]
    else:
        p["feet"][front] = air(kf * 0.13, -0.10, zp - 0.70, 15); p["feet"][back] = air(-kf * 0.13, 0.10, zp - 0.70, 30)
    return p
ex("fentes_sautees", "Fentes sautées alternées", [(0, splitsq("L")), (0.14, splitsq("L", 0.55)), (0.25, splitsq("L", 0, 0.16)), (0.36, splitsq("R", 0.55)), (0.5, splitsq("R")),
    (0.64, splitsq("R", 0.55)), (0.75, splitsq("R", 0, 0.16)), (0.86, splitsq("L", 0.55)), (1, splitsq("L"))], n=24, view=82, cat="pliometrie")

B1 = (0, -0.50); B1H = 0.30
ex("box_jump_1j", "Saut sur box sur une jambe", [(0, single("L", 0.05, 0.12, ar=arms(-20))), (0.22, single("L", 0.55, 0.12, ar=arms(50))),
    (0.34, single("L", 0.05, 0.06, ar=arms(-110))), (0.5, single("L", 0.3, -0.28, z=STAND + 0.58, free="tuck", ar=arms(-100))),
    (0.66, single("L", 0.55, -0.50, h=B1H, ar=arms(-70, abl=25))), (1, single("L", 0.1, -0.50, h=B1H, ar=arms(-30)))], n=22, view=82, props=[BOX(B1, B1H, (0.62, 0.44))], cat="pliometrie")

def lat1(x, z=None, d=0.4):
    p = single("R", 0.15 if z else d, 0.0, x=x, z=None if z is None else STAND + z, ar=arms(-40, el=-40, abl=28), lean=18 if z else None)
    return p
ex("haie_laterale_1j", "Saut latéral sur une jambe par-dessus une haie", [(0, lat1(0.40)), (0.25, lat1(0.0, 0.34)), (0.5, lat1(-0.40)), (0.75, lat1(0.0, 0.34)), (1, lat1(0.40))],
   n=22, view=8, elev=10, props=[{"type": "hurdle", "xy": [0, 0], "h": 0.25, "w": 0.7, "rz": 90}], cat="lateral")

BL = (-0.62, 0.0); BLH = 0.32
def lsq(x, d, h=0.0, ar=None):
    return P((x, 0.08 * d, h + STAND - 0.34 * d), (22 * d, 0, 0), (6 * d, 0, 0), (-22 * d, 0, 0), {"L": flat(x - 0.16, 0, h, -8), "R": flat(x + 0.16, 0, h, 8)}, arms=ar or arms(-30 - 50 * d))
ex("box_jump_lateral", "Saut latéral sur box", [(0, lsq(0.30, 0.05)), (0.22, lsq(0.30, 0.6, ar=arms(45))), (0.34, lsq(0.22, 0.05, ar=arms(-110))),
    (0.48, P((-0.20, 0.02, BLH + STAND + 0.12), (8, 0, -6), (4, 0, 0), (-6, 0, 0), {"L": air(-0.32, 0.0, BLH + 0.30, 15), "R": air(-0.06, 0.0, BLH + 0.36, 15)}, arms=arms(-90))),
    (0.64, lsq(-0.62, 0.55, BLH, ar=arms(-70))), (0.8, lsq(-0.62, 0.4, BLH, ar=arms(-60))), (1, lsq(-0.62, 0.05, BLH))], n=22, view=8, elev=10, props=[BOX(BL, BLH, (0.55, 0.62))], cat="lateral")

DLB = (0.66, 0.0); DLH = 0.32
ex("drop_lateral_1j", "Drop jump latéral, réception sur une jambe", [(0, lsq(0.66, 0.05, DLH)),
    (0.2, P((0.50, 0.0, DLH + STAND - 0.02), (2, 0, -4), (0, 0, 0), (0, 0, 0), {"R": flat(0.82, 0, DLH, 8), "L": air(0.30, 0.0, DLH + ANK + 0.06, 10)}, arms=arms(-30, abl=25))),
    (0.36, single("L", 0.05, 0.0, x=0.05, z=STAND + 0.24, free="bent", ar=arms(-60, abl=30))), (0.5, single("L", 0.62, 0.0, x=0.0, ar=arms(-70, abl=30))),
    (1, single("L", 0.55, 0.0, x=0.0, ar=arms(-70, abl=30)))], n=20, view=8, elev=10, props=[BOX(DLB, DLH, (0.55, 0.62))], cat="reception")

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
    (0.36, single("L", 0.05, -0.04, z=STAND + 0.30, free="bent", ar=arms(-60, abl=30))), (0.5, single("L", 0.66, -0.10, free="bent", ar=arms(-75, abl=30))),
    (1, single("L", 0.6, -0.10, free="bent", ar=arms(-75, abl=30)))], n=20, view=82, props=[BOX(DLX, DLXH, (0.62, 0.42))], cat="excentrique")

def skipos(p_=0.0):
    p = P((0, 0.12, STAND - 0.30), (30, 0, p_), (6, 0, 0), (-30, 0, 0), feet2(0.15, 0.0, yaw=0),
          {"L": dict(at=[-0.16, -0.30, 0.60]), "R": dict(at=[0.16, -0.30, 0.60])})
    return p
ex("iso_ski_elastique", "Iso position de ski contre élastique", [(0, skipos(0)), (0.5, skipos(-5)), (1, skipos(0))], n=12, view=30, elev=12,
   props=[{"type": "post", "xy": [1.0, -0.2]}, {"type": "band", "anchor": [1.0, -0.30, 0.60]}], cat="isometrique")

FB = 0.60
def midthigh(u):
    p = P((0, 0.10, 0.66 + 0.015 * u), (34 - 3 * u, 0, 0), (0, 0, 0), (-26, 0, 0), feet2(0.15, 0.0, yaw=4))
    p["hands"] = {s: dict(at=[k * 0.24, -0.21, FB], pole=[k, 0.4, 0]) for s, k in (("L", -1), ("R", 1))}
    return p
ex("iso_mi_cuisse", "Iso mi-cuisse contre barre fixe", [(0, midthigh(0)), (0.5, midthigh(1)), (1, midthigh(0))], n=12, view=35, elev=10, props=[{"type": "fixbar", "h": FB - 0.01, "y": -0.21}], cat="isometrique")

def pogo(phi, z=0.0):
    a = math.radians(phi); az = TOE * math.sin(a) + ANK * math.cos(a)
    yA = TOE * math.cos(a) - ANK * math.sin(a) - TOE
    if z <= 0:
        return P((0, yA + 0.01, az + 0.71), (3, 0, 0), (0, 0, 0), (0, 0, 0), {"L": toe(-0.13, -TOE, phi), "R": toe(0.13, -TOE, phi)}, arms=arms(-20, el=-80, abl=10))
    return P((0, yA + 0.01, az + 0.71 + z), (3, 0, 0), (0, 0, 0), (0, 0, 0), {"L": air(-0.13, yA, az + z, phi), "R": air(0.13, yA, az + z, phi)}, arms=arms(-20, el=-80, abl=10))
ex("pogo", "Pogo jumps", [(0, pogo(30)), (0.12, pogo(45)), (0.25, pogo(45, 0.14)), (0.38, pogo(45)), (0.5, pogo(30)), (0.62, pogo(45)), (0.75, pogo(45, 0.14)), (0.88, pogo(45)), (1, pogo(30))],
   n=20, view=82, cat="reactivite")

ex("haies_1j", "Haies basses enchaînées sur une jambe", [(0, single("R", 0.42, 0.62, ar=arms(-40, el=-60))), (0.25, single("R", 0.2, 0.25, z=STAND + 0.36, free="tuck", ar=arms(-70, el=-50))),
    (0.5, single("R", 0.42, -0.10, ar=arms(-40, el=-60))), (0.75, single("R", 0.2, -0.45, z=STAND + 0.36, free="tuck", ar=arms(-70, el=-50))), (1, single("R", 0.42, -0.80, ar=arms(-40, el=-60)))],
   n=22, view=88, props=[{"type": "hurdle", "xy": [0, 0.25], "h": 0.22, "w": 0.6}, {"type": "hurdle", "xy": [0, -0.45], "h": 0.22, "w": 0.6}], cat="reactivite")

def kpallof(u):
    p = P((0, 0.02, KNEE_Z + DIMS["leg"][0] - HIPZ), (2, 0, 0), (0, 0, 0), (0, 0, 0),
          {s: kneel_foot(k * 0.09, 0.02 + DIMS["leg"][1]) for s, k in (("L", -1), ("R", 1))},
          {"L": dict(at=[-0.03, -0.13 - 0.20 * u, 0.62], pole=[-0.5, 0.6, -1]), "R": dict(at=[0.03, -0.13 - 0.20 * u, 0.62], pole=[0.5, 0.6, -1])},
          contacts=[["kneecap", 0.0, 0.035]])
    return p
ex("pallof_genoux", "Pallof press à genoux explosif", [(0, kpallof(0)), (0.18, kpallof(1)), (0.6, kpallof(1)), (1, kpallof(0))], view=25, elev=14,
   props=[{"type": "post", "xy": [1.15, -0.30]}, {"type": "band", "anchor": [1.0, -0.25, 0.62]}, {"type": "mat", "l": 1.2}], cat="anti-rotation")

def mb(z, reach=0.42, h=0.95, hipz=None):
    hz = z * 0.45 if hipz is None else hipz
    p = P((0, 0.06, STAND - 0.10), (8, 0, hz), (6, 0, z - hz), (0, 0, -(z) * 0.4), {"L": flat(-0.20, 0.0, yaw=-10 - 0.4 * hz), "R": flat(0.20, 0.0, yaw=10 - 0.4 * hz) if z > -30 else toe(0.20, -0.12, 35, yaw=-15)})
    a = math.radians(z); d = [math.sin(a), -math.cos(a), 0]
    mid = add([0, 0.06, h], mul(d, reach))
    p["hands"] = {"L": {"at": add(mid, [-0.07, 0, 0.03])}, "R": {"at": add(mid, [0.07, 0, -0.03])}}
    return p
ex("medball_rotation", "Lancer de médecine-ball en rotation", [(0, mb(10, 0.26, 0.84)), (0.35, mb(70, 0.22, 0.80)), (0.55, mb(0, 0.30, 0.84)), (0.7, mb(-70, 0.33, 0.88)), (1, mb(10, 0.26, 0.84))],
   n=20, view=18, elev=12, props=[{"type": "ball", "r": 0.11}, {"type": "wall", "xy": [-1.2, 0], "w": 1.6, "rz": 90}], cat="rotation")

BOSU = 0.18
def bosu(sw):
    p = single("L", 0.22, 0.0, x=0.0, h=BOSU, ar=arms(-12, el=-10, abl=58), lean=8)
    p["root_rot"][1] = 4 * sw; p["j"]["spine"][1] = -3 * sw; p["pelvis"][0] += 0.015 * sw
    return p
ex("bosu_1j", "Équilibre sur une jambe sur demi-sphère", [(0, bosu(1)), (0.5, bosu(-1)), (1, bosu(1))], n=16, view=25, elev=10, props=[{"type": "bosu"}], cat="proprioception")

def star(x, y, d=0.42, z=None):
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
def smooth(t): return t * t * (3 - 2 * t)
def lerp(a, b, f):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)): return a + (b - a) * f
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b): return [lerp(x, y, f) for x, y in zip(a, b)]
    if isinstance(a, dict) and isinstance(b, dict):
        return {k: lerp(a[k], b[k], f) if k in b else a[k] for k in a}
    return a if f < 0.5 else b
def interp(keys, t):
    for (t0, p0), (t1, p1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            f = smooth((t - t0) / (t1 - t0) if t1 > t0 else 0)
            out = lerp(p0, p1, f)
            out["j"] = {k: lerp(p0["j"].get(k, [0, 0, 0]), p1["j"].get(k, [0, 0, 0]), f) for k in set(p0["j"]) | set(p1["j"])}
            if f <= 1e-6: out["contacts"] = p0["contacts"]
            elif f >= 1 - 1e-6: out["contacts"] = p1["contacts"]
            else: out["contacts"] = [c for c in p0["contacts"] if c in p1["contacts"]]
            for s in ("feet", "hands"):
                if set(p0[s]) != set(p1[s]): raise SystemExit(f"appuis incohérents {s} {set(p0[s])} {set(p1[s])}")
            for s in out["feet"]:      # pied « en l'air » seulement si les deux poses l'ont en l'air
                if not (p0["feet"][s].get("air") and p1["feet"][s].get("air")): out["feet"][s].pop("air", None)
            return out
    return keys[-1][1]

def main():
    res = int(sys.argv[1]) if len(sys.argv) > 1 else 480; samples = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    only = sys.argv[3].split(",") if len(sys.argv) > 3 and sys.argv[3] != "ALL" else None
    nf = int(sys.argv[4]) if len(sys.argv) > 4 else None
    out = os.environ.get("JOBS", OUT); os.makedirs(out, exist_ok=True)
    cat = []
    for e in EX:
        n = nf or e["n"]
        frames = [interp(e["keys"], i / (n - 1) if n > 1 else 0) for i in range(n)]
        for f in frames: f.pop("_bench", None)
        job = {"out_dir": os.environ.get("OUTD", "/root/lib/out") + "/" + e["id"], "view": e["view"], "elev": e["elev"], "res": res, "samples": samples,
               "props": e["props"], "frames": frames, "check_only": bool(os.environ.get("CHECK"))}
        if only is None or e["id"] in only:
            json.dump(job, open(f"{out}/{e['id']}.json", "w"))
        cat.append({"id": e["id"], "name": e["name"], "cat": e["cat"], "frames": e["n"]})
    json.dump(cat, open(os.environ.get("CATALOG", "/root/lib/catalog.json"), "w"), ensure_ascii=False, indent=1)
    print(len(EX), "exercices")
if __name__ == "__main__": main()
