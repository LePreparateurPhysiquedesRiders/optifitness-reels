"""Le Rider — mascotte 3D Opti' FITNESS (coloris A). Rend des séquences de poses + positions 2D des articulations.
usage : ~/opti/bl/bin/python ~/opti/mascotte.py job.json   (installation : bash mascotte.sh)
job.json : {"out_dir": ..., "view": 0-90, "res": 540, "samples": 16, "prop": "chair"|"box"|null,
            "frames": [{"pose": "squat"|"single"|"chair"|"step", "depth"/"u": 0-1, "valgus": 0-1, "drop": 0-1}, ...]}
Sortie : f_000.png… (fond transparent) + joints.json (position 2D des articulations, pour caler flèches et repères).
"""
import bpy, bmesh, math, sys, json, os
from mathutils import Vector, Euler
from bpy_extras.object_utils import world_to_camera_view
JOB = json.load(open(sys.argv[-1]))
class _A: style = "A"
A = _A()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------------------------------------------------------------- palette per style
TEAL = (0.0, 0.30, 0.28)            # #009691 in linear-ish
STYLES = {
    "A": dict(jacket=TEAL, pants=(0.025, 0.028, 0.032), helmet=(0.85, 0.86, 0.87), accent=(0.9, 0.9, 0.9), glove=(0.02, 0.02, 0.025), boot=(0.03, 0.03, 0.035), buff=(0.02, 0.02, 0.025)),
    "B": dict(jacket=(0.02, 0.022, 0.026), pants=(0.025, 0.028, 0.032), helmet=TEAL, accent=TEAL, glove=TEAL, boot=(0.03, 0.03, 0.035), buff=TEAL),
    "C": dict(jacket=(0.80, 0.80, 0.78), pants=TEAL, helmet=(0.02, 0.02, 0.025), accent=TEAL, glove=(0.02, 0.02, 0.025), boot=(0.8, 0.8, 0.8), buff=(0.02, 0.02, 0.025)),
}
P = STYLES[A.style]

def mat(name, col, rough=0.55, metal=0.0, sheen=0.0, coat=0.0, film=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if sheen: b.inputs["Sheen Weight"].default_value = sheen
    if coat: b.inputs["Coat Weight"].default_value = coat
    if film:
        b.inputs["Thin Film Thickness"].default_value = film; b.inputs["Thin Film IOR"].default_value = 1.6
    return m

M = dict(jacket=mat("jacket", P["jacket"], 0.62, sheen=0.4), pants=mat("pants", P["pants"], 0.7, sheen=0.3),
         helmet=mat("helmet", P["helmet"], 0.25, coat=0.6), accent=mat("accent", P["accent"], 0.5),
         glove=mat("glove", P["glove"], 0.6), boot=mat("boot", P["boot"], 0.45, coat=0.3), buff=mat("buff", P["buff"], 0.8, sheen=0.5),
         lens=mat("lens", (0.45, 0.06, 0.55), 0.08, metal=1.0, film=380), frame=mat("frame", (0.92, 0.92, 0.92), 0.35, coat=0.5),
         skin=mat("skin", (0.62, 0.38, 0.27), 0.5), zip=mat("zip", (0.6, 0.6, 0.6), 0.3, metal=1.0))

# ---------------------------------------------------------------- primitives
def finish(o, m, sub=2, smooth=True):
    o.data.materials.append(m)
    if sub:
        md = o.modifiers.new("sub", "SUBSURF"); md.levels = sub; md.render_levels = sub
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    return o

def rbox(name, size, loc, m, bevel=0.35, sub=2, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0)); o = bpy.context.object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True)
    bv = o.modifiers.new("bev", "BEVEL"); bv.width = min(size) * bevel; bv.segments = 3
    finish(o, m, sub); o.location = loc
    if parent: o.parent = parent
    return o

def sph(name, r, loc, m, scale=(1, 1, 1), parent=None, sub=1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=32, ring_count=16, location=(0, 0, 0)); o = bpy.context.object; o.name = name
    o.scale = scale; bpy.ops.object.transform_apply(scale=True)
    finish(o, m, sub); o.location = loc
    if parent: o.parent = parent
    return o

def capsule(name, length, r0, r1, m, parent, down=True):
    """tapered limb hanging down (-Z) from its parent joint"""
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=r0, radius2=r1, depth=length, location=(0, 0, 0)); o = bpy.context.object; o.name = name
    for v in o.data.vertices: v.co.z -= length / 2      # top at 0, bottom at -length
    bev = o.modifiers.new("bev", "BEVEL"); bev.width = min(r0, r1) * 0.9; bev.segments = 4
    finish(o, m, 2); o.parent = parent; o.location = (0, 0, 0)
    return o

def joint(name, loc, parent=None):
    e = bpy.data.objects.new(name, None); sc.collection.objects.link(e)
    e.empty_display_size = 0.05; e.location = loc; e.parent = parent
    e.rotation_mode = "XYZ"
    return e

# ---------------------------------------------------------------- corps réaliste (MakeHuman CC0) + squelette d'IK invisible
sys.path.insert(0, os.environ.get("MH_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "mh")))
import mh_body
from mathutils import Matrix
MHI = mh_body.build_body(leg_len=0.66, muscle=1.4)
RIG = MHI["arm"]; MJ = MHI["joints"]; MB = MHI["skel"]["bones"]
def mh(b, e="head"): return MJ[MB[b][e]].copy()
SIDE = {"R": "L", "L": "R"}          # notre côté « R » (+X) = côté .L de MakeHuman (+X)
hipc = (mh("upperleg01.L") + mh("upperleg01.R")) / 2
HD = 0.05
root = joint("root", (0, hipc.y, hipc.z + HD))
DIMS = {}
spine_p = mh("spine03"); neck_p = mh("neck01"); head_p = mh("head")
spine = joint("spine", tuple(spine_p - root.location), root)
neck = joint("neck", tuple(neck_p - spine_p), spine)
head = joint("head", tuple(head_p - neck_p), neck)
for s, m in SIDE.items():
    sh = mh(f"upperarm01.{m}"); el = mh(f"lowerarm01.{m}"); wr = mh(f"wrist.{m}")
    hp = mh(f"upperleg01.{m}"); kn = mh(f"lowerleg01.{m}"); an = mh(f"foot.{m}")
    a1, a2 = (el - sh).length, (wr - el).length; l1, l2 = (kn - hp).length, (an - kn).length
    jsh = joint(f"shoulder.{s}", tuple(sh - spine_p), spine); jel = joint(f"elbow.{s}", (0, 0, -a1), jsh); joint(f"wrist.{s}", (0, 0, -a2), jel)
    jhp = joint(f"hip.{s}", tuple(hp - root.location), root); jkn = joint(f"knee.{s}", (0, 0, -l1), jhp); joint(f"ankle.{s}", (0, 0, -l2), jkn)
    DIMS[s] = dict(arm=(a1, a2), leg=(l1, l2))
LEG_LEN = tuple((DIMS["R"]["leg"][k] + DIMS["L"]["leg"][k]) / 2 for k in range(2))
ARM_LEN = tuple((DIMS["R"]["arm"][k] + DIMS["L"]["arm"][k]) / 2 for k in range(2))
J = {o.name: o for o in sc.objects if o.type == "EMPTY"}
def rot(name, x=0, y=0, z=0): J[name].rotation_euler = Euler((math.radians(x), math.radians(y), math.radians(z)))
bpy.context.view_layer.update()
# dimensions pour la bibliothèque d'exercices
F = MHI["foot"]
RIGDIMS = dict(hip=list(J["hip.R"].location), spine=list(J["spine"].location), shoulder=list(J["shoulder.R"].location),
               neck=list(J["neck"].location), leg=list(LEG_LEN), arm=list(ARM_LEN), ank=F["ank"], toe=F["toe"], heel=F["heel"],
               root_rest=list(root.location))
if JOB.get("dims_out"):
    json.dump(RIGDIMS, open(JOB["dims_out"], "w"), indent=1); print("dims", RIGDIMS); sys.exit(0)

# ---- transfert de pose : squelette d'IK -> os MakeHuman
REST = {b.name: b.matrix_local.copy() for b in RIG.data.bones}
PAR = {b.name: (b.parent.name if b.parent else None) for b in RIG.data.bones}
ORDER = []
def _walk(b):
    ORDER.append(b.name)
    for c in b.children: _walk(c)
for b in RIG.data.bones:
    if b.parent is None: _walk(b)
def _ortho(x, y):
    x = x - y * x.dot(y)
    return x.normalized() if x.length > 1e-6 else None
AIM = {}      # os -> (joint début, joint fin)
for s, m in SIDE.items():
    for b in ("upperarm01", "upperarm02"): AIM[f"{b}.{m}"] = (f"shoulder.{s}", f"elbow.{s}")
    for b in ("lowerarm01", "lowerarm02"): AIM[f"{b}.{m}"] = (f"elbow.{s}", f"wrist.{s}")
    for b in ("upperleg01", "upperleg02"): AIM[f"{b}.{m}"] = (f"hip.{s}", f"knee.{s}")
    for b in ("lowerleg01", "lowerleg02"): AIM[f"{b}.{m}"] = (f"knee.{s}", f"ankle.{s}")
DELTA = {"root": "root", "spine05": "root", "spine04": "root", "spine03": "spine", "spine02": "spine", "spine01": "spine",
         "neck01": "neck", "neck02": "neck", "neck03": "neck", "head": "head"}
for s, m in SIDE.items(): DELTA[f"foot.{m}"] = f"ankle.{s}"
WRIST = {f"wrist.{m}": f"wrist.{s}" for s, m in SIDE.items()}
TWIST = {}
for bn in AIM:
    R0 = REST[bn].to_3x3(); y = R0.col[1].normalized(); x = R0.col[0].normalized()
    xr = _ortho(Vector((1, 0, 0)), y) or _ortho(Vector((0, -1, 0)), y)
    TWIST[bn] = math.atan2(xr.cross(x).dot(y), xr.dot(x))
ROOT_OFF = REST["root"].translation - root.location
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))     # axes de nos articulations -> axes des os
def sync_mh():
    bpy.context.view_layer.update()
    P = {}
    for bn in ORDER:
        rest = REST[bn]; pn = PAR[bn]
        if pn is None:
            E = J["root"].matrix_world
            R = E.to_3x3().normalized() @ rest.to_3x3()
            head_ = E @ (root.location + ROOT_OFF - root.location) if False else E.to_3x3().normalized() @ ROOT_OFF + E.translation
            P[bn] = Matrix.Translation(head_) @ R.to_4x4(); continue
        inh = P[pn] @ (REST[pn].inverted() @ rest)
        head_ = inh.translation
        if bn in AIM:
            ja, jb = AIM[bn]
            d = (J[jb].matrix_world.translation - J[ja].matrix_world.translation).normalized()
            xw = J[ja].matrix_world.to_3x3().normalized().col[0]
            X = _ortho(xw, d) or _ortho(Vector((1, 0, 0)), d)
            X = Matrix.Rotation(TWIST[bn], 3, d) @ X
            Rm = Matrix((X, d, X.cross(d))).transposed()
            P[bn] = Matrix.Translation(head_) @ Rm.to_4x4()
        elif bn in DELTA:
            Ew = J[DELTA[bn]].matrix_world.to_3x3().normalized()
            P[bn] = Matrix.Translation(head_) @ (Ew @ rest.to_3x3()).to_4x4()
        elif bn in WRIST:
            loc = J[WRIST[bn]].rotation_euler.to_matrix()
            P[bn] = inh @ (C @ loc @ C.inverted()).to_4x4()
        else:
            P[bn] = inh
    for bn in ORDER:
        pn = PAR[bn]; rest = REST[bn]
        if pn is None: basis = rest.inverted() @ P[bn]
        else: basis = (REST[pn].inverted() @ rest).inverted() @ P[pn].inverted() @ P[bn]
        RIG.pose.bones[bn].matrix_basis = basis
    bpy.context.view_layer.update()

# ---- zones du corps pour le contrôle des appuis (indices de sommets)
BODYOBJS = [o for o in MHI["objs"]]
_body = MHI["body"]; _vgn = {g.index: g.name for g in _body.vertex_groups}
_rest = [v.co.copy() for v in _body.data.vertices]
def _dom(v):
    g = max(v.groups, key=lambda g: g.weight, default=None); return _vgn[g.group] if g else ""
_DOM = [_dom(v) for v in _body.data.vertices]
PARTS = {}
for s, m in SIDE.items():
    PARTS[f"glove.{s}"] = ("body", [i for i, d in enumerate(_DOM) if d.endswith("." + m) and d.startswith(("wrist", "finger", "metacarpal"))])
    kc = mh(f"lowerleg01.{m}")
    PARTS[f"kneecap.{s}"] = ("body", [i for i, p in enumerate(_rest) if (p - kc).length < 0.075 and p.y < kc.y + 0.01])
    PARTS[f"sole.{s}"] = ("obj", [f"shoesole.{m}"]); PARTS[f"boot.{s}"] = ("obj", [f"shoe.{m}", f"shoesole.{m}"])
PARTS["kneecap"] = ("body", PARTS["kneecap.R"][1] + PARTS["kneecap.L"][1])
PARTS["glove"] = ("body", PARTS["glove.R"][1] + PARTS["glove.L"][1])
PARTS["sole"] = ("obj", ["shoesole.L", "shoesole.R"]); PARTS["boot"] = ("obj", ["shoe.L", "shoe.R", "shoesole.L", "shoesole.R"])
_sh = bpy.data.objects["shorts"]; _hy = mh("upperleg01.L").y
PARTS["hipball"] = ("objv", "shorts", [i for i, v in enumerate(_sh.data.vertices) if v.co.y > _hy + 0.03])
PARTS["pelvis"] = ("obj", ["shorts"]); PARTS["thigh"] = ("obj", ["shorts"])
_sp = mh("spine02")
PARTS["torso"] = ("body", [i for i, d in enumerate(_DOM) if d.startswith(("spine0", "clavicle", "shoulder01", "breast"))])
PARTS["hood"] = ("body", [i for i in PARTS["torso"][1] if _rest[i].y > _sp.y and _rest[i].z > _sp.z])
PARTS["helmet"] = ("body", [i for i, d in enumerate(_DOM) if d.startswith(("head", "neck", "jaw", "eye", "levator", "oris", "orbicularis", "special", "temporalis", "risorius", "tongue"))])
for k in ("goggle", "face", "buff"): PARTS[k] = PARTS["helmet"]
# ================================================================ moteur d'animation (bibliothèque d'exos)
# Ajouté après l'en-tête du rig (head.py). JOB = {"out_dir", "frames":[pose...], "props":[...], "view", "elev", "res", "samples"}
# pose = {"j": {joint: [x,y,z]}, "root_rot": [x,y,z], "ground": [prefixes] | null, "gz": float, "air": float,
#         "dx": float, "dy": float, "anchor": joint|null, "anchor_xy": [x,y]}
from mathutils import Matrix
LEG = LEG_LEN; ARMS = ARM_LEN
IKLOG = []
FLEX_L = 0.062      # longueur de l'avant-pied qui reste à plat quand le talon monte
SHOES = {}
for _s, _m in SIDE.items():
    _a = mh(f"foot.{_m}"); _py = _a.y - (MHI["foot"]["toe"] - FLEX_L)
    SHOES[_s] = []
    for _n in (f"shoe.{_m}", f"shoesole.{_m}"):
        _o = bpy.data.objects[_n]; bpy.context.view_layer.update()
        SHOES[_s].append((_o, [v.co.copy() for v in _o.data.vertices], None))
_SHREST = {}
def _shoe_init():
    # coordonnées monde au repos (chaussure liée à l'os, squelette au repos)
    for s_, lst in SHOES.items():
        for o_, cs, _ in lst: _SHREST[o_.name] = (o_.matrix_world.copy(), cs)
_shoe_init()
def flex_shoe(side, deg):
    m_ = SIDE[side]; a_ = mh(f"foot.{m_}"); py = a_.y - (MHI["foot"]["toe"] - FLEX_L)
    for o_, cs, _ in SHOES[side]:
        mw, _c = _SHREST[o_.name]; inv = mw.inverted()
        for v, c in zip(o_.data.vertices, cs):
            w = mw @ c; t = (py + 0.018 - w.y) / 0.036
            t = max(0.0, min(1.0, t)); t = t * t * (3 - 2 * t)
            if t > 0 and deg:
                an_ = -math.radians(deg) * t; dy, dz = w.y - py, w.z - 0.0
                w = Vector((w.x, py + dy * math.cos(an_) - dz * math.sin(an_), dy * math.sin(an_) + dz * math.cos(an_)))
            v.co = inv @ w
        o_.data.update()
def _ik(side, kind, spec, rroot):
    s = 1 if side == "R" else -1
    if kind == "leg": top, mid, end_, (L1, L2) = J[f"hip.{side}"], J[f"knee.{side}"], J[f"ankle.{side}"], LEG
    else: top, mid, end_, (L1, L2) = J[f"shoulder.{side}"], J[f"elbow.{side}"], J[f"wrist.{side}"], ARMS
    H = top.matrix_world.translation.copy(); T = Vector(spec["at"])
    d = T - H; dist = d.length
    if dist > L1 + L2 - 1e-4:
        IKLOG.append((kind, side, round(dist - (L1 + L2), 3)))
        dist = L1 + L2 - 1e-4
    dist = max(dist, abs(L1 - L2) + 0.02)
    u = d.normalized()
    if "pole" in spec: P = Vector(spec["pole"])
    elif kind == "leg": P = rroot @ Vector((s * 0.22, -1, 0))
    else: P = (J["spine"].matrix_world.to_3x3().normalized()) @ Vector((s * 0.5, 1.0, -0.4))
    Pp = P - u * P.dot(u)
    if Pp.length < 1e-4: Pp = rroot @ Vector((0, -1 if kind == "leg" else 1, 0)); Pp = Pp - u * Pp.dot(u)
    v = Pp.normalized()
    a = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist); h = math.sqrt(max(L1 * L1 - a * a, 0))
    K = H + u * a + v * h; E = H + u * dist
    t = (K - H).normalized(); sdir = (E - K).normalized()
    Zc = -t
    Xc = t.cross(-v) if kind == "leg" else t.cross(v)
    Xc.normalize(); Yc = Zc.cross(Xc).normalized()
    Rw = Matrix((Xc, Yc, Zc)).transposed()
    Rp = top.parent.matrix_world.to_3x3().normalized()
    top.rotation_euler = (Rp.inverted() @ Rw).to_euler("XYZ")
    ang = t.angle(sdir) if (t - sdir).length > 1e-6 else 0.0
    mid.rotation_euler = Euler((ang if kind == "leg" else -ang, 0, 0))
    bpy.context.view_layer.update()
    if kind == "leg" and spec.get("air") and spec["at"][2] < MHI["foot"]["ank"] + 0.04:
        spec = dict(spec); spec.pop("air"); spec["pitch"] = 0.0      # pied qui arrive au sol : il se pose à plat
    if kind == "leg" and spec.get("air"):
        pf = spec.get("pitch", 20.0)
        for _ in range(10):      # la pointe (ou le talon) ne passe jamais sous le sol
            end_.rotation_euler = Euler((math.radians(pf), 0, math.radians(spec.get("yaw", 0.0)) * 0.3))
            bpy.context.view_layer.update()
            M_ = end_.matrix_world
            low = min((M_ @ Vector((0, -MHI["foot"]["toe"], -MHI["foot"]["ank"]))).z, (M_ @ Vector((0, MHI["foot"]["heel"], -MHI["foot"]["ank"]))).z)
            if low >= 0.055 or pf <= -20: break
            pf -= 6
    elif kind == "leg":
        rr = spec.get("rot")
        if rr is None:
            yaw = math.degrees(rroot.to_euler("XYZ").z) + spec.get("yaw", 0.0)
            rr = [spec.get("pitch", 0.0), 0, yaw]
        Rf = Euler([math.radians(x) for x in rr], "XYZ").to_matrix()
        Rk = mid.matrix_world.to_3x3().normalized()
        end_.rotation_euler = (Rk.inverted() @ Rf).to_euler("XYZ")
    elif "wrot" in spec:
        end_.rotation_euler = Euler([math.radians(x) for x in spec["wrot"]])
    bpy.context.view_layer.update()

CURP = {}
def apply_pose(p):
    CURP.clear(); CURP.update(p)
    for e in J.values(): e.rotation_euler = Euler((0, 0, 0))
    root.location = (0, 0, 0.84)
    for n, v in p.get("j", {}).items():
        if n in J: rot(n, *v)
    rr = p.get("root_rot", [0, 0, 0]); rot("root", *rr)
    if "pelvis" in p:
        root.location = Vector(p["pelvis"])
        bpy.context.view_layer.update()
        R = root.matrix_world.to_3x3().normalized()
        for s, sp in p.get("feet", {}).items():
            _ik(s, "leg", sp, R); flex_shoe(s, sp.get("flex", 0.0))
        for s, sp in p.get("hands", {}).items(): _ik(s, "arm", sp, R)
        sync_mh()
        if p.get("head_min") is not None:
            for _ in range(22):
                if _minz("helmet") >= p["head_min"] - 0.004: break
                J["neck"].rotation_euler.x += math.radians(3); sync_mh()
        return
    bpy.context.view_layer.update()
    if p.get("anchor"):
        ax, ay = p.get("anchor_xy", [0, 0])
        pt = J[p["anchor"]].matrix_world.translation
        root.location.x += ax - pt.x; root.location.y += ay - pt.y
        bpy.context.view_layer.update()
    g = p.get("ground", ["sole"])
    if g:
        body = [o for o in sc.objects if o.type == "MESH" and not o.name.startswith("PROP") and o.name not in ("floor",)]
        sel = body if g == ["all"] else [o for o in body if o.name.startswith(tuple(g))]
        low = min((o.matrix_world @ Vector(c)).z for o in sel for c in o.bound_box)
        root.location.z += p.get("gz", 0.0) - low
    root.location.x += p.get("dx", 0.0); root.location.y += p.get("dy", 0.0); root.location.z += p.get("air", 0.0)
    bpy.context.view_layer.update()

_EVC = {}
def _eval_coords(o):
    dg = bpy.context.evaluated_depsgraph_get(); oe = o.evaluated_get(dg); me = oe.to_mesh(); mw = o.matrix_world
    c = [mw @ v.co for v in me.vertices]; oe.to_mesh_clear(); return c
def _minz(prefix):
    if isinstance(prefix, tuple): return min(z for z in (_minz(p) for p in prefix) if z is not None)
    if prefix in BODY_PREFIX_SET: return min(min(p.z for p in _eval_coords(o)) for o in BODYOBJS)
    kind, ids = (PARTS.get(prefix) or PARTS.get(prefix.split(".")[0], (None, None)))[:2]
    if kind is None: return None
    if kind == "obj": return min(min(p.z for p in _eval_coords(bpy.data.objects[n])) for n in ids)
    if kind == "objv":
        c = _eval_coords(bpy.data.objects[ids]); return min(c[i].z for i in PARTS[prefix][2])
    c = _eval_coords(_body); return min(c[i].z for i in ids) if ids else None
BODY_PREFIX_SET = {"__body__"}
BODY_PREFIX = "__body__"
def _deg(a, b): return math.degrees(a.angle(b)) if a.length > 1e-6 and b.length > 1e-6 else 0.0
def anat(i, fr):
    """amplitudes articulaires humaines (adulte actif) — renvoie la liste des écarts"""
    W = lambda n: J[n].matrix_world
    P_ = lambda n: J[n].matrix_world.translation
    rep = []
    Rr = W("root").to_3x3().normalized(); Rs = W("spine").to_3x3().normalized()
    up_tr = Rs @ Vector((0, 0, 1)); up_pel = Rr @ Vector((0, 0, 1)); fw_pel = Rr @ Vector((0, -1, 0)); lat = Rr @ Vector((1, 0, 0))
    # colonne : rotation du thorax par rapport au bassin
    rel = (Rr.inverted() @ Rs).to_euler("XYZ"); fx, ly, rz = (math.degrees(v) for v in rel)
    if fx > 50: rep.append(f"colonne fléchie {fx:.0f}°")
    if fx < -30: rep.append(f"colonne en extension {fx:.0f}°")
    if abs(ly) > 30: rep.append(f"inclinaison latérale {ly:.0f}°")
    if abs(rz) > 50: rep.append(f"rotation du buste {rz:.0f}°")
    nk = (Rs.inverted() @ W("neck").to_3x3().normalized()).to_euler("XYZ")
    if math.degrees(nk.x) > 55 or math.degrees(nk.x) < -60: rep.append(f"cou {math.degrees(nk.x):.0f}°")
    for s in "LR":
        k = 1 if s == "R" else -1
        h, kn, an = P_(f"hip.{s}"), P_(f"knee.{s}"), P_(f"ankle.{s}")
        th, sh = (kn - h), (an - kn)
        flex_k = _deg(th, sh)
        if flex_k > 150: rep.append(f"genou {s} fléchi {flex_k:.0f}°")
        # hanche : flexion / extension / abduction par rapport au bassin
        down = -up_pel
        thl = Rr.inverted() @ th.normalized()                   # cuisse dans le repère du bassin (x latéral, -y avant, z haut)
        flex_h = math.degrees(math.atan2(-thl.y, -thl.z))       # + = cuisse vers l'avant
        abd = math.degrees(math.asin(max(-1, min(1, thl.x * k))))
        if flex_h > 135: rep.append(f"hanche {s} flexion {flex_h:.0f}°")
        if flex_h < -30: rep.append(f"hanche {s} extension {flex_h:.0f}°")
        if abd > 55: rep.append(f"hanche {s} abduction {abd:.0f}°")
        if abd < -25: rep.append(f"hanche {s} adduction {abd:.0f}°")
        # cheville : angle tibia / pied (90° = neutre)
        Ra = W(f"ankle.{s}").to_3x3().normalized(); foot_f = Ra @ Vector((0, -1, 0)); foot_up = Ra @ Vector((0, 0, 1))
        a_tib = _deg(-sh, foot_f)
        if a_tib < 42: rep.append(f"cheville {s} flexion dorsale {90 - a_tib:.0f}°")
        if a_tib > 172: rep.append(f"cheville {s} extension {a_tib - 90:.0f}°")
        # alignement genou / pied (valgus, rotation du tibia) quand le genou est fléchi
        bearing = any(c[0] == f"sole.{s}" for c in fr.get("contacts", [])) and foot_up.z > 0.85
        thh = Vector((th.x, th.y, 0)); ffh = Vector((foot_f.x, foot_f.y, 0))
        if bearing and flex_k > 25 and thh.length > 0.12:
            dev = _deg(thh, ffh)
            if dev > 25: rep.append(f"genou {s} hors axe du pied {dev:.0f}°")
        # bras
        shp, el, wr = P_(f"shoulder.{s}"), P_(f"elbow.{s}"), P_(f"wrist.{s}")
        flex_e = _deg(el - shp, wr - el)
        if flex_e > 150: rep.append(f"coude {s} fléchi {flex_e:.0f}°")
        ua = Rs.inverted() @ (el - shp).normalized()
        ext_s = math.degrees(math.atan2(ua.y, -ua.z))           # + = bras vers l'arrière
        if ext_s > 65 and ua.z < 0.3 and abs(ua.x) < 0.5: rep.append(f"épaule {s} extension {ext_s:.0f}°")
        add_s = math.degrees(math.asin(max(-1, min(1, -ua.x * k))))
        if add_s > 45: rep.append(f"bras {s} croisé {add_s:.0f}°")
        wre = J[f"wrist.{s}"].rotation_euler
        if abs(math.degrees(wre.x)) > 85: rep.append(f"poignet {s} {math.degrees(wre.x):.0f}°")
    # équilibre : le centre de masse (segments de Dempster) doit être au-dessus des appuis au sol
    if JOB.get("static"):
        W_ = 0; C_ = Vector((0, 0, 0))
        def seg(a, b, f_, m_):
            nonlocal W_, C_
            C_ += (P_(a).lerp(P_(b), f_)) * m_; W_ += m_
        seg("root", "neck", 0.45, 0.497); seg("neck", "head", 1.4, 0.081)
        for s in "LR":
            seg(f"hip.{s}", f"knee.{s}", 0.433, 0.100); seg(f"knee.{s}", f"ankle.{s}", 0.433, 0.0465); seg(f"ankle.{s}", f"ankle.{s}", 0, 0.0145)
            seg(f"shoulder.{s}", f"elbow.{s}", 0.436, 0.028); seg(f"elbow.{s}", f"wrist.{s}", 0.55, 0.022)
        C_ /= W_; pts = []
        for s in "LR":
            if any(c[0] in (f"sole.{s}", f"boot.{s}") for c in fr.get("contacts", [])):
                A_ = P_(f"ankle.{s}"); Fd = W(f"ankle.{s}").to_3x3().normalized() @ Vector((0, -1, 0)); Fd.z = 0; Fd.normalize(); Lt = Vector((-Fd.y, Fd.x, 0))
                for u_ in (-0.064, 0.165):
                    for v_ in (-0.04, 0.04): pts.append(A_ + Fd * u_ + Lt * v_)
        if pts:
            xs = [q.x for q in pts]; ys = [q.y for q in pts]
            ox = max(min(xs) - C_.x, C_.x - max(xs), 0); oy = max(min(ys) - C_.y, C_.y - max(ys), 0)
            if ox > 0.02 or oy > 0.02: rep.append(f"déséquilibre x{C_.x - sum(xs) / len(xs):+.2f} y{C_.y - (min(ys) + max(ys)) / 2:+.2f} (hors appui {max(ox, oy):.2f})")
    if rep: print(f"ANAT f{i:02d}: " + " | ".join(rep))

def check(i, fr):
    rep = []
    for k in IKLOG: rep.append(f"IK trop court {k}")
    low = _minz(BODY_PREFIX)
    if low is not None and low < -0.02:
        worst = min(BODYOBJS, key=lambda o: min(p.z for p in _eval_coords(o)))
        rep.append(f"traverse le sol ({low:.3f} {worst.name})")
    for c in fr.get("contacts", []):
        z = _minz(c[0])
        tol = c[2] if len(c) > 2 else 0.03
        if z is not None and abs(z - c[1]) > tol: rep.append(f"contact {c[0]} décalé de {z - c[1]:+.3f}")
    for pr in [o for o in sc.objects if o.type == "MESH" and o.name.startswith(("PROPbox", "PROPwall", "PROPseat", "PROPback", "PROPpad", "PROPbenchtop", "PROPbenchleg"))]:
        cs = [pr.matrix_world @ Vector(c) for c in pr.bound_box]
        lo_ = Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs))) + Vector((0.025, 0.025, 0.025))
        hi_ = Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs))) - Vector((0.025, 0.025, 0.025))
        hits = {}
        for o in BODYOBJS:
            k = sum(1 for w in _eval_coords(o) if lo_.x < w.x < hi_.x and lo_.y < w.y < hi_.y and lo_.z < w.z < hi_.z)
            if k > 3: hits[o.name] = k
        if hits: rep.append(f"traverse {pr.name}: " + ",".join(sorted(hits)))
    if fr.get("support") and low is not None and low > 0.04 and not fr.get("contacts"): rep.append(f"flotte ({low:.3f})")
    if rep: print(f"CHECK f{i:02d}: " + " | ".join(rep))

def hands_mid():
    a = RIG.pose.bones["wrist.R"].tail.copy(); b = RIG.pose.bones["wrist.L"].tail.copy()
    return (a + b) / 2, a, b

PM = dict(box=mat("PROPbox", (0.018, 0.019, 0.021), 0.5, coat=0.3), wall=mat("PROPwall", (0.05, 0.055, 0.06), 0.85),
          band=mat("PROPband", (0.0, 0.30, 0.28), 0.5), ball=mat("PROPball", (0.05, 0.05, 0.06), 0.55),
          metal=mat("PROPmetal", (0.55, 0.57, 0.6), 0.3, metal=1.0), orange=mat("PROPor", (0.9, 0.35, 0.05), 0.5),
          board=mat("PROPboard", (0.30, 0.31, 0.32), 0.15, coat=0.6), mat=mat("PROPmat", (0.035, 0.037, 0.04), 0.7))

def pbox(name, size, loc, m, bev=0.06, sub=2):
    o = rbox("PROP" + name, size, loc, m, bev, sub=sub); return o

def cyl_between(name, p0, p1, r, m):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r, depth=d.length, location=(p0 + p1) / 2)
    o = bpy.context.object; o.name = "PROP" + name
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); o.data.materials.append(m)
    for pl in o.data.polygons: pl.use_smooth = True
    return o

STATIC = []
def build_static(props):
    for pr in props:
        t = pr["type"]
        if t == "box":
            h = pr.get("h", 0.42); x, y = pr.get("xy", [0, -0.42]); w, dpt = pr.get("wd", [0.62, 0.5])
            pbox("box", (w, dpt, h), (x, y, h / 2), PM["box"], 0.06)
            pbox("boxedge", (w + 0.01, dpt + 0.01, 0.02), (x, y, h - 0.01), PM["band"], 0.3, sub=1)
        elif t == "chair":
            mw = PM["box"]; sh = pr.get("h", 0.44)   # hauteur de l'assise
            pbox("seat", (0.46, 0.42, 0.06), (0, 0.42, sh), mw, 0.3)
            pbox("back", (0.46, 0.05, 0.46), (0, 0.62, sh + 0.26), mw, 0.3)
            for x in (-0.19, 0.19):
                for y in (0.25, 0.59): pbox("chairleg", (0.04, 0.04, sh - 0.02), (x, y, (sh - 0.02) / 2), PM["metal"], 0.3, sub=1)
        elif t == "wall":
            x, y = pr.get("xy", [0, 0.45]); w = pr.get("w", 1.6); h = pr.get("h", 1.45); rz = pr.get("rz", 0)
            o = pbox("wall", (w, 0.08, h), (x, y, h / 2), PM["wall"], 0.02, sub=1); o.rotation_euler = (0, 0, math.radians(rz))
        elif t == "hurdle":
            x, y = pr.get("xy", [0, 0]); h = pr.get("h", 0.3); w = pr.get("w", 0.6); rz = math.radians(pr.get("rz", 0))
            c, s = math.cos(rz), math.sin(rz)
            for k in (-1, 1):
                px, py = x + k * w / 2 * c, y + k * w / 2 * s
                cyl_between("hpost", (px, py, 0), (px, py, h), 0.018, PM["orange"])
                pbox("hfoot", (0.05, 0.25, 0.03), (px, py, 0.015), PM["orange"], 0.3, sub=1).rotation_euler = (0, 0, rz)
            cyl_between("hbar", (x - w / 2 * c, y - w / 2 * s, h), (x + w / 2 * c, y + w / 2 * s, h), 0.02, PM["orange"])
        elif t == "slideboard":
            pbox("board", (2.2, 0.62, 0.02), (0, 0, 0.01), PM["board"], 0.3, sub=1)
            for k in (-1, 1): pbox("stop", (0.08, 0.62, 0.1), (k * 1.14, 0, 0.05), PM["box"], 0.2)
        elif t == "bosu":
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3, segments=32, ring_count=16, location=(0, 0, 0)); o = bpy.context.object
            bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.001], context="VERTS"); bm.to_mesh(o.data); bm.free()
            o.name = "PROPbosu"; o.scale = (1, 1, 0.6); o.data.materials.append(PM["band"]); o.location = (pr.get("x", 0), pr.get("y", 0), 0)
            for pl in o.data.polygons: pl.use_smooth = True
            pbox("bosubase", (0.6, 0.6, 0.03), (pr.get("x", 0), pr.get("y", 0), 0.0), PM["box"], 0.5, sub=1)
        elif t == "fixbar":
            h = pr.get("h", 0.75); y = pr.get("y", -0.32)
            for k in (-1, 1): cyl_between("rack", (k * 0.52, y + 0.05, 0), (k * 0.52, y + 0.05, 1.25), 0.03, PM["box"])
            cyl_between("fbar", (-0.62, y, h), (0.62, y, h), 0.014, PM["metal"])
        elif t == "post":
            x, y = pr["xy"]; cyl_between("post", (x, y, 0), (x, y, 1.15), 0.035, PM["box"])
        elif t == "pad":
            x, y, z = pr["at"]; pbox("pad", (0.5, 0.18, 0.12), (x, y, z), PM["box"], 0.4)
        elif t == "bench":   # banc : plateau sur 2 pieds (on peut passer la jambe dessous)
            x, y = pr.get("xy", [0, 0]); h = pr.get("h", 0.42); w, dpt = pr.get("wd", [0.42, 0.6])
            pbox("benchtop", (w, dpt, 0.07), (x, y, h - 0.035), PM["box"], 0.2)
            for k in (-1, 1): pbox("benchleg", (0.05, dpt * 0.8, h - 0.07), (x + k * (w / 2 - 0.04), y, (h - 0.07) / 2), PM["metal"], 0.2, sub=1)
        elif t == "mat":
            pbox("mat", (pr.get("w", 0.8), pr.get("l", 1.9), 0.012), (0, pr.get("y", 0), 0.006), PM["mat"], 0.3, sub=1)

DYN = []
def build_dynamic(props):
    for o in DYN: bpy.data.objects.remove(o, do_unlink=True)
    DYN.clear()
    mid, a, b = hands_mid()
    for pr in props:
        t = pr["type"]
        if t == "band":
            DYN.append(cyl_between("band", pr["anchor"], mid, 0.012, PM["band"]))
        elif t == "ball":
            bpy.ops.mesh.primitive_uv_sphere_add(radius=pr.get("r", 0.13), location=Vector(CURP["ball"]) if CURP.get("ball") else mid + Vector(pr.get("off", [0, -0.06, 0])))
            o = bpy.context.object; o.name = "PROPball"; o.data.materials.append(PM["ball"])
            for pl in o.data.polygons: pl.use_smooth = True
            DYN.append(o)
        elif t == "dumbbells":
            for w in (a, b):
                c0 = w + Vector((0, -0.015, -0.035))
                DYN.append(cyl_between("db", c0 + Vector((0, -0.065, 0)), c0 + Vector((0, 0.065, 0)), 0.013, PM["metal"]))
                for k in (-1, 1):
                    DYN.append(cyl_between("dbw", c0 + Vector((0, k * 0.065, 0)), c0 + Vector((0, k * 0.10, 0)), 0.038, PM["box"]))
        elif t == "trapbar":
            z = mid.z - 0.01; cx, cy = root.location.x, root.location.y
            pts = [(cx + 0.36 * math.cos(math.radians(30 + 60 * k)), cy + 0.30 * math.sin(math.radians(30 + 60 * k)), z) for k in range(7)]
            for k in range(6): DYN.append(cyl_between("tb", pts[k], pts[k + 1], 0.013, PM["metal"]))
            for sx in (-1, 1):
                DYN.append(cyl_between("tbsleeve", (cx + sx * 0.36, cy, z), (cx + sx * 0.60, cy, z), 0.016, PM["metal"]))
                DYN.append(cyl_between("plate", (cx + sx * 0.44, cy, z), (cx + sx * 0.49, cy, z), 0.15, PM["box"]))

# ---------------------------------------------------------------- scène
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.68, 1); world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
def light(name, loc, energy, size, col=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA"); d.energy = energy; d.size = size; d.color = col
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0, 0, 0.8)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o
build_static(JOB.get("props", []))

# 1re passe : boîte englobante de toutes les images (corps + accessoires)
FR = JOB["frames"]; DPROPS = [p for p in JOB.get("props", []) if p["type"] in ("band", "ball", "dumbbells", "trapbar")]
lo = Vector((1e9, 1e9, 1e9)); hi = Vector((-1e9, -1e9, -1e9))
def grow(objs):
    global lo, hi
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z))); hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
meshes = lambda: [o for o in sc.objects if o.type == "MESH"]
for fr in (FR[::2] if JOB.get('fluide') else FR):
    IKLOG.clear(); apply_pose(fr); build_dynamic(DPROPS); grow(meshes())
lo.z = 0.0
ctr = (lo + hi) / 2
ang = math.radians(JOB.get("view", 0)); el = math.radians(JOB.get("elev", 8))
fwd = Vector((math.sin(ang) * math.cos(el), -math.cos(ang) * math.cos(el), math.sin(el)))  # du centre vers la caméra
right = Vector((math.cos(ang), math.sin(ang), 0)); up = fwd.cross(right).normalized() * -1
if up.z < 0: up = -up
corners = [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
wext = max(abs((c - ctr).dot(right)) for c in corners) * 2; hext = max(abs((c - ctr).dot(up)) for c in corners) * 2
dext = max(abs((c - ctr).dot(fwd)) for c in corners)
cam_d = bpy.data.cameras.new("cam"); cam_d.lens = 70; cam_d.sensor_width = 36; cam_d.sensor_fit = "AUTO"
LONG = JOB.get("res", 520); aspect = max(0.55, min(1.8, (hext + 0.12) / (wext + 0.12)))
RX, RY = (int(LONG / aspect), LONG) if aspect >= 1 else (LONG, int(LONG * aspect))
sc.render.resolution_x = RX; sc.render.resolution_y = RY
fov = 2 * math.atan(36 / 2 / 70); tf = math.tan(fov / 2)
tan_h = tf if RX >= RY else tf * RX / RY; tan_v = tf if RY > RX else tf * RY / RX
need_w = wext * 1.1 / 2 / tan_h; need_h = hext * 1.1 / 2 / tan_v
dist = max(need_w, need_h) + dext
cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.location = ctr + fwd * dist
cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
k = 2.0
def spot(name, loc, energy, size_deg, col=(1, 1, 1), radius=0.3):
    d = bpy.data.lights.new(name, "SPOT"); d.energy = energy; d.color = col; d.spot_size = math.radians(size_deg); d.spot_blend = 0.7; d.shadow_soft_size = radius
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (ctr - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); return o
H = max(hext, wext)
# douche de lumière par le haut (légèrement de face), contre-jours froids pour découper la silhouette
_R = right; _F = Vector((fwd.x, fwd.y, 0)).normalized(); _U = Vector((0, 0, 1))      # éclairage attaché à la caméra : même rendu quel que soit l'angle
spot("key", ctr + (_R * JOB.get("key_side", -1) + _F * 1.35 + _U * 2.0) * H, 1450 * H * H, 48, (1.0, 0.98, 0.95), 0.30 * H)
light("rim", ctr + (_R * 1.6 - _F * 1.7 + _U * 1.4) * H, 300 * H * H, 0.8 * H, (0.85, 0.95, 1.0))
light("rim2", ctr + (_R * -1.7 - _F * 1.5 + _U * 1.2) * H, 240 * H * H, 0.8 * H, (0.85, 0.95, 1.0))
light("fill", ctr + fwd * 3.0 * H + Vector((0, 0, -0.2 * H)), 22 * H * H, 3.0 * H, (0.9, 0.95, 1.0))
world.node_tree.nodes["Background"].inputs[1].default_value = 0.04
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = JOB.get("samples", 14)
sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4
sc.render.film_transparent = True
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = -0.35

if JOB.get("check_only"):
    for i, fr in enumerate(FR):
        IKLOG.clear(); apply_pose(fr); check(i, fr); anat(i, fr)
    print("checked", JOB["out_dir"]); sys.exit(0)
out = JOB["out_dir"]; os.makedirs(out, exist_ok=True)
for i, fr in enumerate(FR):
    if JOB.get('seulement') == 'impaires' and i % 2 == 0: continue
    apply_pose(fr); build_dynamic(DPROPS)
    sc.render.filepath = f"{out}/f_{i:03d}.png"
    bpy.ops.render.render(write_still=True)
print("done", out, len(FR), RX, RY)
