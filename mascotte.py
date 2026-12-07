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
# ---------------------------------------------------------------- props
def prop_chair():
    m = M["frame"]; mw = mat("wood", (0.06, 0.06, 0.07), 0.5)
    seat = rbox("seat", (0.46, 0.42, 0.06), (0, 0.42, 0.44), mw, 0.3)
    back = rbox("back", (0.46, 0.05, 0.46), (0, 0.62, 0.70), mw, 0.3)
    for x in (-0.19, 0.19):
        for y in (0.25, 0.59): rbox("chairleg", (0.04, 0.04, 0.42), (x, y, 0.21), m, 0.3, sub=1)
def prop_box(h):
    rbox("box", (0.62, 0.50, h), (0, -0.42, h / 2), mat("boxm", (0.07, 0.08, 0.09), 0.45, coat=0.4), 0.06)
    rbox("boxedge", (0.63, 0.51, 0.02), (0, -0.42, h - 0.01), M["jacket"], 0.3, sub=1)

# ---------------------------------------------------------------- poses
def reset():
    for e in J.values(): e.rotation_euler = Euler((0, 0, 0))
    root.location = (0, 0, 0.84)
def base_arms():
    rot("shoulder.L", 0, -12, 0); rot("shoulder.R", 0, 12, 0); rot("elbow.L", -20, 0, 0); rot("elbow.R", -20, 0, 0)

def ground(prefix=("sole",), z=0.0):
    bpy.context.view_layer.update()
    low = min((o.matrix_world @ Vector(c)).z for o in sc.objects if o.type == "MESH" and o.name.startswith(prefix) for c in o.bound_box)
    root.location.z += z - low
    bpy.context.view_layer.update()

def place_xy(obj_name, x=None, y=None):
    bpy.context.view_layer.update()
    p = J[obj_name].matrix_world.translation
    if x is not None: root.location.x += x - p.x
    if y is not None: root.location.y += y - p.y
    bpy.context.view_layer.update()

def P_squat(depth=0.0, **k):
    reset(); base_arms()
    h = 12 + 70 * depth
    rot("hip.L", -h, 12, -8); rot("hip.R", -h, -12, 8); rot("knee.L", 2 * h * 0.95, 0, 0); rot("knee.R", 2 * h * 0.95, 0, 0)
    rot("ankle.L", -h * 0.9, -12, 0); rot("ankle.R", -h * 0.9, 12, 0)
    rot("spine", 32 * depth, 0, 0); rot("neck", -26 * depth, 0, 0)
    rot("shoulder.L", -30 - 55 * depth, -8, 0); rot("shoulder.R", -30 - 55 * depth, 8, 0); rot("elbow.L", -10, 0, 0); rot("elbow.R", -10, 0, 0)
    ground(("sole.L", "sole.R"))

def P_single(depth=0.0, valgus=0.0, drop=0.0, **k):
    """single-leg squat on the LEFT leg (screen left in front view); right leg held forward"""
    reset(); base_arms()
    h = 8 + 62 * depth
    vk = valgus * (0.3 + 0.7 * depth)
    rot("root", 0, 9 * drop, 0); rot("spine", 26 * depth, -6 * drop, 0); rot("neck", -20 * depth, -4 * drop, 0)
    rot("hip.L", -h, 4 - 30 * vk, 12 * vk); rot("knee.L", 2 * h * 0.95, 0, 0); rot("ankle.L", -h * 0.9, 24 * vk, 0)
    rot("hip.R", 22, -16, 0); rot("knee.R", 85, 0, 0); rot("ankle.R", -20, 0, 0)
    rot("shoulder.L", -70, -14, 0); rot("shoulder.R", -70, 14, 0); rot("elbow.L", -10, 0, 0); rot("elbow.R", -10, 0, 0)
    place_xy("ankle.L", x=-0.14)
    ground(("sole.L",))

def P_chair(u=0.0, **k):
    """sit down onto a chair on the LEFT leg, right leg extended forward"""
    reset(); base_arms()
    h = 8 + 82 * u
    rot("hip.L", -h, -4, 0); rot("knee.L", h * 1.05, 0, 0); rot("ankle.L", -h * 0.15, 4, 0)
    rot("hip.R", -70 - 15 * u, 4, 0); rot("knee.R", 12, 0, 0); rot("ankle.R", -15, 0, 0)
    rot("spine", 18 + 14 * u, 0, 0); rot("neck", -16 - 10 * u, 0, 0)
    rot("shoulder.L", -80, -10, 0); rot("shoulder.R", -80, 10, 0); rot("elbow.L", -5, 0, 0); rot("elbow.R", -5, 0, 0)
    place_xy("ankle.L", y=0.0)
    ground(("sole.L",))

BOX_H = 0.42
def P_step(u=0.0, **k):
    """step-up: right foot on the box, rise until standing on it (left leg trails)"""
    reset(); base_arms()
    hr = 92 * (1 - u); rot("hip.R", -hr, 4, 0); rot("knee.R", hr * 1.15, 0, 0); rot("ankle.R", -hr * 0.2, -4, 0)
    rot("hip.L", 14 - 40 * u, -4, 0); rot("knee.L", 20 + 50 * u, 0, 0); rot("ankle.L", -10 * u, 4, 0)
    rot("spine", 22 * (1 - u) + 4, 0, 0); rot("neck", -18 * (1 - u), 0, 0)
    rot("shoulder.L", 25 - 40 * u, -12, 0); rot("shoulder.R", -35 + 40 * u, 12, 0)
    place_xy("ankle.R", y=-0.42 + 0.07)
    ground(("sole.R",), BOX_H)

POSES = dict(squat=P_squat, single=P_single, chair=P_chair, step=P_step)

# ---------------------------------------------------------------- stage
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.68, 1); world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
def light(name, loc, energy, size, col=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA"); d.energy = energy; d.size = size; d.color = col
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0, 0, 1.0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
light("key", (-2.2, -3.0, 3.2), 380, 2.0, (1.0, 0.95, 0.88))
light("fill", (2.6, -2.2, 1.6), 110, 3.0, (0.8, 0.9, 1.0))
light("rim", (1.2, 2.6, 2.6), 520, 1.2, (0.5, 1.0, 0.95))
light("rim2", (-2.4, 2.2, 2.0), 300, 1.2, (0.5, 1.0, 0.95))
if JOB.get("floor", True):
    bpy.ops.mesh.primitive_plane_add(size=3.0, location=(0, 0, 0)); fl = bpy.context.object; fl.is_shadow_catcher = True
if JOB.get("prop") == "chair": prop_chair()
if JOB.get("prop") == "box": prop_box(BOX_H)

cam_d = bpy.data.cameras.new("cam"); cam_d.lens = JOB.get("lens", 70)
cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
ang = math.radians(JOB.get("view", 0)); dist = JOB.get("dist", 6.2); tz = JOB.get("target_z", 0.78)
cam.location = (dist * math.sin(ang), -dist * math.cos(ang), JOB.get("cam_z", 1.2))
cam.rotation_euler = (Vector((0, 0, tz)) - cam.location).to_track_quat("-Z", "Y").to_euler()

sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = JOB.get("samples", 20)
sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4
sc.render.film_transparent = True
RX = JOB.get("res", 560); RY = int(RX * JOB.get("aspect", 1.25))
sc.render.resolution_x = RX; sc.render.resolution_y = RY
sc.view_settings.view_transform = "Standard"; sc.view_settings.exposure = -0.3

out = JOB["out_dir"]; os.makedirs(out, exist_ok=True)
JN = ["root", "hip.L", "hip.R", "knee.L", "knee.R", "ankle.L", "ankle.R", "shoulder.L", "shoulder.R", "head", "neck"]
meta = []
for i, fr in enumerate(JOB["frames"]):
    POSES[fr["pose"]](**fr)
    bpy.context.view_layer.update()
    pts = {}
    for n in JN:
        p = world_to_camera_view(sc, cam, J[n].matrix_world.translation)
        pts[n] = [round(p.x * RX, 1), round((1 - p.y) * RY, 1)]
    meta.append(pts)
    sc.render.filepath = f"{out}/f_{i:03d}.png"
    bpy.ops.render.render(write_still=True)
json.dump({"res": [RX, RY], "frames": meta}, open(f"{out}/joints.json", "w"))
print("done", out, len(meta))
