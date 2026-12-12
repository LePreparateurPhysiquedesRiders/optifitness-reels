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

# ---------------------------------------------------------------- body (Z up, facing -Y)
root = joint("root", (0, 0, 0.84))
pelvis = rbox("pelvis", (0.40, 0.26, 0.20), (0, 0, 0.0), M["pants"], 0.4, parent=root)
spine = joint("spine", (0, 0, 0.08), root)
torso = rbox("torso", (0.54, 0.36, 0.56), (0, 0, 0.28), M["jacket"], 0.45, parent=spine)
bpy.ops.object.text_add(location=(0, 0, 0)); logo = bpy.context.object; logo.name = "logo"
logo.data.body = "OF"; logo.data.size = 0.07; logo.data.extrude = 0.006; logo.data.align_x = "CENTER"; logo.data.align_y = "CENTER"
logo.data.materials.append(M["jacket"] if A.style != "C" else M["accent"]); logo.parent = spine; logo.location = (0.13, -0.192, 0.42); logo.rotation_euler = (math.radians(90), 0, 0)
zipl = rbox("zip", (0.02, 0.02, 0.44), (0, -0.182, 0.30), M["zip"], 0.3, sub=0, parent=spine)
chest = rbox("chest_patch", (0.11, 0.02, 0.065), (0.13, -0.18, 0.42), M["accent"], 0.4, sub=1, parent=spine)
neck = joint("neck", (0, 0, 0.58), spine)
buff = sph("buff", 0.185, (0, -0.01, 0.10), M["buff"], (1, 0.95, 0.85), neck)
hood = sph("hood", 0.20, (0, 0.13, 0.02), M["jacket"], (1.1, 0.7, 0.6), neck)
head = joint("head", (0, 0, 0.12), neck)
face = sph("face", 0.215, (0, -0.01, 0.16), M["skin"], (1, 0.95, 1.08), head)
# helmet: upper part of a sphere
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.27, segments=48, ring_count=24); hel = bpy.context.object; hel.name = "helmet"
bm = bmesh.new(); bm.from_mesh(hel.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.10 or (v.co.z < 0.02 and v.co.y < 0.0)], context="VERTS"); bm.to_mesh(hel.data); bm.free()
sol = hel.modifiers.new("sol", "SOLIDIFY"); sol.thickness = 0.025
hel.scale = (1.0, 1.08, 1.0); finish(hel, M["helmet"], 2); hel.parent = head; hel.location = (0, 0.015, 0.19)
# goggles on the face: frame + iridescent lens + strap
gog = joint("goggles", (0, -0.205, 0.19), head)
frm = rbox("goggle_frame", (0.44, 0.10, 0.17), (0, 0, 0), M["frame"], 0.45, parent=gog)
lens = rbox("goggle_lens", (0.40, 0.06, 0.135), (0, -0.04, 0.0), M["lens"], 0.45, parent=gog)
bpy.ops.mesh.primitive_torus_add(major_radius=0.255, minor_radius=0.022, location=(0, 0, 0)); strap = bpy.context.object; strap.name = "strap"
strap.scale = (1.0, 1.12, 0.45); finish(strap, M["accent"] if A.style != "A" else M["jacket"], 1); strap.parent = head; strap.location = (0, 0.01, 0.19)

def arm(side):
    s = 1 if side == "R" else -1
    sh = joint(f"shoulder.{side}", (s * 0.31, 0, 0.47), spine)
    sph(f"delt.{side}", 0.105, (0, 0, 0), M["jacket"], (1, 1, 1), sh)
    capsule(f"upperarm.{side}", 0.28, 0.10, 0.085, M["jacket"], sh)
    el = joint(f"elbow.{side}", (0, 0, -0.28), sh)
    capsule(f"forearm.{side}", 0.24, 0.085, 0.075, M["jacket"], el)
    cuff = sph(f"cuff.{side}", 0.08, (0, 0, -0.23), M["accent"], (1, 1, 0.45), el)
    wr = joint(f"wrist.{side}", (0, 0, -0.25), el)
    sph(f"glove.{side}", 0.085, (0, 0, -0.06), M["glove"], (0.95, 1.05, 1.2), wr)
    return sh, el, wr

def leg(side):
    s = 1 if side == "R" else -1
    hp = joint(f"hip.{side}", (s * 0.135, 0, -0.06), root)
    sph(f"hipball.{side}", 0.145, (0, 0, 0), M["pants"], (1, 1, 1), hp)
    capsule(f"thigh.{side}", 0.34, 0.145, 0.125, M["pants"], hp)
    kn = joint(f"knee.{side}", (0, 0, -0.34), hp)
    sph(f"kneecap.{side}", 0.128, (0, -0.005, 0.0), M["pants"], (1, 1, 1), kn)
    capsule(f"shin.{side}", 0.30, 0.125, 0.145, M["pants"], kn)
    an = joint(f"ankle.{side}", (0, 0, -0.32), kn)
    rbox(f"boot.{side}", (0.20, 0.32, 0.17), (0, -0.07, -0.04), M["boot"], 0.42, parent=an)
    rbox(f"sole.{side}", (0.21, 0.33, 0.045), (0, -0.07, -0.12), M["accent"], 0.4, sub=1, parent=an)
    return hp, kn, an

ARM = {s: arm(s) for s in "LR"}; LEGS = {s: leg(s) for s in "LR"}
J = {o.name: o for o in sc.objects if o.type == "EMPTY"}
def rot(name, x=0, y=0, z=0): J[name].rotation_euler = Euler((math.radians(x), math.radians(y), math.radians(z)))

# ================================================================ moteur d'animation (bibliothèque d'exos)
# Ajouté après l'en-tête du rig (head.py). JOB = {"out_dir", "frames":[pose...], "props":[...], "view", "elev", "res", "samples"}
# pose = {"j": {joint: [x,y,z]}, "root_rot": [x,y,z], "ground": [prefixes] | null, "gz": float, "air": float,
#         "dx": float, "dy": float, "anchor": joint|null, "anchor_xy": [x,y]}
from mathutils import Matrix
LEG = (0.34, 0.32); ARMS = (0.28, 0.25)
IKLOG = []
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
    if kind == "leg":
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

def apply_pose(p):
    for e in J.values(): e.rotation_euler = Euler((0, 0, 0))
    root.location = (0, 0, 0.84)
    for n, v in p.get("j", {}).items():
        if n in J: rot(n, *v)
    rr = p.get("root_rot", [0, 0, 0]); rot("root", *rr)
    if "pelvis" in p:
        root.location = Vector(p["pelvis"])
        bpy.context.view_layer.update()
        R = root.matrix_world.to_3x3().normalized()
        for s, sp in p.get("feet", {}).items(): _ik(s, "leg", sp, R)
        for s, sp in p.get("hands", {}).items(): _ik(s, "arm", sp, R)
        if p.get("head_min") is not None:
            for _ in range(22):
                if _minz(("helmet", "goggle", "face", "hood")) >= p["head_min"] - 0.004: break
                J["neck"].rotation_euler.x += math.radians(3); bpy.context.view_layer.update()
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

def _minz(prefix):
    zs = []
    for o in sc.objects:
        if o.type == "MESH" and o.name.startswith(prefix):
            dg = bpy.context.evaluated_depsgraph_get(); oe = o.evaluated_get(dg); me = oe.to_mesh()
            mw = o.matrix_world; zs.append(min((mw @ v.co).z for v in me.vertices)); oe.to_mesh_clear()
    return min(zs) if zs else None
BODY_PREFIX = ("pelvis", "torso", "buff", "hood", "face", "helmet", "goggle", "delt", "upperarm", "forearm", "cuff", "glove", "hipball", "thigh", "kneecap", "shin", "boot", "sole")
def check(i, fr):
    rep = []
    for k in IKLOG: rep.append(f"IK trop court {k}")
    low = _minz(BODY_PREFIX)
    if low is not None and low < -0.025:
        worst = min((o for o in sc.objects if o.type == "MESH" and o.name.startswith(BODY_PREFIX)), key=lambda o: _minz(o.name))
        rep.append(f"traverse le sol ({low:.3f} {worst.name})")
    for c in fr.get("contacts", []):
        z = _minz(c[0])
        tol = c[2] if len(c) > 2 else 0.03
        if z is not None and abs(z - c[1]) > tol: rep.append(f"contact {c[0]} décalé de {z - c[1]:+.3f}")
    for pr in [o for o in sc.objects if o.type == "MESH" and o.name.startswith(("PROPbox", "PROPwall", "PROPseat", "PROPback", "PROPpad", "PROPbenchtop", "PROPbenchleg"))]:
        cs = [pr.matrix_world @ Vector(c) for c in pr.bound_box]
        lo_ = Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs))) + Vector((0.025, 0.025, 0.025))
        hi_ = Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs))) - Vector((0.025, 0.025, 0.025))
        dg = bpy.context.evaluated_depsgraph_get(); hits = {}
        for o in sc.objects:
            if o.type != "MESH" or not o.name.startswith(BODY_PREFIX): continue
            oe = o.evaluated_get(dg); me = oe.to_mesh(); mw = o.matrix_world; k = 0
            for v in me.vertices:
                w = mw @ v.co
                if lo_.x < w.x < hi_.x and lo_.y < w.y < hi_.y and lo_.z < w.z < hi_.z: k += 1
            oe.to_mesh_clear()
            if k > 3: hits[o.name] = k
        if hits: rep.append(f"traverse {pr.name}: " + ",".join(sorted(hits)))
    if fr.get("support") and low is not None and low > 0.04 and not fr.get("contacts"): rep.append(f"flotte ({low:.3f})")
    if rep: print(f"CHECK f{i:02d}: " + " | ".join(rep))

def hands_mid():
    a = bpy.data.objects["glove.L"].matrix_world.translation; b = bpy.data.objects["glove.R"].matrix_world.translation
    return (a + b) / 2, a, b

PM = dict(box=mat("PROPbox", (0.07, 0.08, 0.09), 0.45, coat=0.4), wall=mat("PROPwall", (0.16, 0.18, 0.19), 0.8),
          band=mat("PROPband", (0.0, 0.30, 0.28), 0.5), ball=mat("PROPball", (0.05, 0.05, 0.06), 0.55),
          metal=mat("PROPmetal", (0.55, 0.57, 0.6), 0.3, metal=1.0), orange=mat("PROPor", (0.9, 0.35, 0.05), 0.5),
          board=mat("PROPboard", (0.85, 0.86, 0.87), 0.15, coat=0.6))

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
            pbox("boxedge", (w + 0.01, dpt + 0.01, 0.02), (x, y, h - 0.01), M["jacket"], 0.3, sub=1)
        elif t == "chair":
            mw = PM["box"]; sh = pr.get("h", 0.44)   # hauteur de l'assise
            pbox("seat", (0.46, 0.42, 0.06), (0, 0.42, sh), mw, 0.3)
            pbox("back", (0.46, 0.05, 0.46), (0, 0.62, sh + 0.26), mw, 0.3)
            for x in (-0.19, 0.19):
                for y in (0.25, 0.59): pbox("chairleg", (0.04, 0.04, sh - 0.02), (x, y, (sh - 0.02) / 2), PM["metal"], 0.3, sub=1)
        elif t == "wall":
            x, y = pr.get("xy", [0, 0.45]); w = pr.get("w", 1.6); h = pr.get("h", 2.1); rz = pr.get("rz", 0)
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
            for k in (-1, 1): cyl_between("rack", (k * 0.65, y + 0.05, 0), (k * 0.65, y + 0.05, 1.6), 0.035, PM["box"])
            cyl_between("fbar", (-0.75, y, h), (0.75, y, h), 0.017, PM["metal"])
        elif t == "post":
            x, y = pr["xy"]; cyl_between("post", (x, y, 0), (x, y, 1.6), 0.04, PM["box"])
        elif t == "pad":
            x, y, z = pr["at"]; pbox("pad", (0.5, 0.18, 0.12), (x, y, z), PM["box"], 0.4)
        elif t == "bench":   # banc : plateau sur 2 pieds (on peut passer la jambe dessous)
            x, y = pr.get("xy", [0, 0]); h = pr.get("h", 0.42); w, dpt = pr.get("wd", [0.42, 0.6])
            pbox("benchtop", (w, dpt, 0.07), (x, y, h - 0.035), PM["box"], 0.2)
            for k in (-1, 1): pbox("benchleg", (0.05, dpt * 0.8, h - 0.07), (x + k * (w / 2 - 0.04), y, (h - 0.07) / 2), PM["metal"], 0.2, sub=1)
        elif t == "mat":
            pbox("mat", (pr.get("w", 0.8), pr.get("l", 1.9), 0.02), (0, pr.get("y", 0), 0.01), PM["box"], 0.3, sub=1)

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
            bpy.ops.mesh.primitive_uv_sphere_add(radius=pr.get("r", 0.13), location=mid + Vector(pr.get("off", [0, -0.06, 0])))
            o = bpy.context.object; o.name = "PROPball"; o.data.materials.append(PM["ball"])
            for pl in o.data.polygons: pl.use_smooth = True
            DYN.append(o)
        elif t == "dumbbells":
            for w in (a, b):
                DYN.append(cyl_between("db", w + Vector((0, -0.11, -0.04)), w + Vector((0, 0.11, -0.04)), 0.02, PM["metal"]))
                for k in (-1, 1):
                    DYN.append(cyl_between("dbw", w + Vector((0, k * 0.11, -0.04)), w + Vector((0, k * 0.16, -0.04)), 0.055, PM["box"]))
        elif t == "trapbar":
            z = mid.z - 0.02; cx, cy = root.location.x, root.location.y
            pts = [(cx + 0.55 * math.cos(math.radians(30 + 60 * k)), cy + 0.42 * math.sin(math.radians(30 + 60 * k)), z) for k in range(7)]
            for k in range(6): DYN.append(cyl_between("tb", pts[k], pts[k + 1], 0.017, PM["metal"]))
            for sx in (-1, 1):
                DYN.append(cyl_between("tbsleeve", (cx + sx * 0.55, cy, z), (cx + sx * 0.85, cy, z), 0.02, PM["metal"]))
                DYN.append(cyl_between("plate", (cx + sx * 0.66, cy, z), (cx + sx * 0.72, cy, z), 0.2, PM["box"]))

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
for fr in FR:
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
light("key", ctr + Vector((-2.2, -3.0, 3.2)) * k / 2, 380 * k, 2.0, (1.0, 0.95, 0.88))
light("fill", ctr + Vector((2.6, -2.2, 1.6)) * k / 2, 110 * k, 3.0, (0.8, 0.9, 1.0))
light("rim", ctr + Vector((1.2, 2.6, 2.6)) * k / 2, 520 * k, 1.2, (0.5, 1.0, 0.95))
light("rim2", ctr + Vector((-2.4, 2.2, 2.0)) * k / 2, 300 * k, 1.2, (0.5, 1.0, 0.95))
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = JOB.get("samples", 14)
sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4
sc.render.film_transparent = True
sc.view_settings.view_transform = "Standard"; sc.view_settings.exposure = -0.3

if JOB.get("check_only"):
    for i, fr in enumerate(FR):
        IKLOG.clear(); apply_pose(fr); check(i, fr)
    print("checked", JOB["out_dir"]); sys.exit(0)
out = JOB["out_dir"]; os.makedirs(out, exist_ok=True)
for i, fr in enumerate(FR):
    apply_pose(fr); build_dynamic(DPROPS)
    sc.render.filepath = f"{out}/f_{i:03d}.png"
    bpy.ops.render.render(write_still=True)
print("done", out, len(FR), RX, RY)
