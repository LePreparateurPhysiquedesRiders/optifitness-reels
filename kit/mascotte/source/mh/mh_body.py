import math
"""Corps « Le Rider » réaliste — base MakeHuman hm08 (CC0) : corps d'athlète, short teal, chaussettes et baskets noires.
build_body(scale_to_leg) -> dict(arm=armature object, body=mesh, joints=positions monde au repos, ...)
"""
import bpy, json, math, os
from mathutils import Vector, Matrix

MH = os.path.dirname(os.path.abspath(__file__))
TEAL = (0.0, 0.588, 0.569)          # #009691

def _read_obj(path):
    vs, faces, grp, groups = [], [], None, {}
    for ln in open(path):
        if ln.startswith("v "):
            x, y, z = map(float, ln.split()[1:4]); vs.append((x, y, z))
        elif ln.startswith("g "):
            grp = ln.split()[1]
        elif ln.startswith("f "):
            idx = [int(t.split("/")[0]) - 1 for t in ln.split()[1:]]
            groups.setdefault(grp, []).append(idx)
    return vs, groups

def _read_target(path):
    d = {}
    for ln in open(path):
        if ln[:1] in "#\n": continue
        p = ln.split()
        if len(p) == 4: d[int(p[0])] = (float(p[1]), float(p[2]), float(p[3]))
    return d

def _mat(name, col, rough=0.5, sss=0.0, metal=0.0, spec=0.5):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if "Subsurface Weight" in b.inputs: b.inputs["Subsurface Weight"].default_value = sss
    if "Specular IOR Level" in b.inputs: b.inputs["Specular IOR Level"].default_value = spec
    return m

def build_body(leg_len=0.66, muscle=0.9):
    vs, groups = _read_obj(os.path.join(MH, "base.obj"))
    # morphologie : athlète musclé et sec
    vs = [list(v) for v in vs]
    for f, w in (("caucasian-male-young.target", 0.6), ("african-male-young.target", 0.25), ("asian-male-young.target", 0.15),
                 ("universal-male-young-maxmuscle-minweight.target", 0.55 * muscle), ("universal-male-young-maxmuscle-averageweight.target", 0.6 * muscle)):
        for i, d in _read_target(os.path.join(MH, f)).items():
            for k in range(3): vs[i][k] += w * d[k]
    skel = json.load(open(os.path.join(MH, "default.mhskel")))
    def jpos_mh(name):
        ids = skel["joints"][name]; n = len(ids)
        return [sum(vs[i][k] for i in ids) / n for k in range(3)]
    conv = lambda p: Vector((p[0], -p[2], p[1]))            # MH (y haut, face +z) -> Blender (z haut, face -y)
    # échelle : longueur hanche->cheville = leg_len
    hip = conv(jpos_mh(skel["bones"]["upperleg01.L"]["head"])); ank = conv(jpos_mh(skel["bones"]["foot.L"]["head"]))
    s = leg_len / (hip - ank).length
    P = [conv(v) * s for v in vs]
    zmin = min(p.z for i, p in enumerate(P) if i < 13380)
    P = [p - Vector((0, 0, zmin)) for p in P]
    J = {}
    for b, bd in skel["bones"].items():
        for e in ("head", "tail"):
            J[bd[e]] = conv(jpos_mh(bd[e])) * s - Vector((0, 0, zmin))
    # maillage du corps
    faces = groups["body"]
    used = sorted({i for f in faces for i in f}); remap = {o: n for n, o in enumerate(used)}
    me = bpy.data.meshes.new("body"); me.from_pydata([P[i] for i in used], [], [[remap[i] for i in f] for f in faces]); me.update()
    for p in me.polygons: p.use_smooth = True
    body = bpy.data.objects.new("body", me); bpy.context.scene.collection.objects.link(body)
    # armature
    ad = bpy.data.armatures.new("rig"); arm = bpy.data.objects.new("rig", ad); bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    for b, bd in skel["bones"].items():
        eb = ad.edit_bones.new(b); eb.head = J[bd["head"]]; eb.tail = J[bd["tail"]]
        if (eb.tail - eb.head).length < 1e-4: eb.tail = eb.head + Vector((0, 0, 0.01))
    for b, bd in skel["bones"].items():
        if bd["parent"]: ad.edit_bones[b].parent = ad.edit_bones[bd["parent"]]
    # rouleau : axe X des os aligné sur le latéral du personnage (+X), pour des articulations propres
    for eb in ad.edit_bones:
        y = (eb.tail - eb.head).normalized()
        ref = Vector((1, 0, 0)) if abs(y.x) < 0.9 else Vector((0, -1, 0))
        eb.align_roll(ref - y * ref.dot(y))
    bpy.ops.object.mode_set(mode="OBJECT")
    # poids
    W = json.load(open(os.path.join(MH, "default_weights.mhw")))["weights"]
    for b, lst in W.items():
        vg = body.vertex_groups.new(name=b)
        for vi, w in lst:
            if vi in remap: vg.add([remap[vi]], w, "REPLACE")
    # ------------------------------------------------------------ vêtements (au repos)
    import bmesh
    B = skel["bones"]
    hipz = J[B["upperleg01.L"]["head"]].z; knee = J[B["lowerleg01.L"]["head"]].z; ankz = J[B["foot.L"]["head"]].z
    waist = hipz + 0.40 * (J[B["spine03"]["head"]].z - hipz) + 0.04
    hem = hipz - 0.46 * (hipz - knee)
    sock_top = ankz + 0.30 * (knee - ankz)
    mats = [_mat("skin", (0.36, 0.36, 0.37), 0.34, 0.12, spec=0.65), _mat("shorts", TEAL, 0.72), _mat("sock", (0.018, 0.018, 0.02), 0.9),
            _mat("shoe", (0.02, 0.02, 0.022), 0.32), _mat("sole", (0.0, 0.22, 0.21), 0.4), _mat("stripe", TEAL, 0.3)]
    for m in mats: body.data.materials.append(m)
    co = [v.co.copy() for v in me.vertices]
    vg_name = {vg.index: vg.name for vg in body.vertex_groups}
    def dom(i):
        g = max(me.vertices[i].groups, key=lambda g: g.weight, default=None)
        return vg_name[g.group] if g else ""
    ARMB = ("lowerarm", "wrist", "finger", "metacarpal", "upperarm")
    armish = [dom(i).startswith(ARMB) for i in range(len(co))]
    def shell(name, fids, push, mat_idx, cuts=(), smooth=0, solid=0.005, flare=None):
        vids = sorted({i for fi in fids for i in me.polygons[fi].vertices}); rm = {o: n for n, o in enumerate(vids)}
        newv = []
        for i in vids:
            k = push + (flare(co[i]) if flare else 0.0)
            newv.append(co[i] + me.vertices[i].normal * k)
        m2 = bpy.data.meshes.new(name); m2.from_pydata(newv, [], [[rm[i] for i in me.polygons[fi].vertices] for fi in fids]); m2.update()
        o = bpy.data.objects.new(name, m2); bpy.context.scene.collection.objects.link(o)
        for vg in body.vertex_groups: o.vertex_groups.new(name=vg.name)
        for i in vids:
            for ge in me.vertices[i].groups: o.vertex_groups[ge.group].add([rm[i]], ge.weight, "REPLACE")
        bm = bmesh.new(); bm.from_mesh(m2)
        dl = bm.verts.layers.deform.verify()
        for (pz, keep_above) in cuts:      # coupe nette (ourlet / taille / haut de chaussette)
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, pz), plane_no=(0, 0, 1), clear_inner=keep_above, clear_outer=not keep_above)
        bm.to_mesh(m2); bm.free()
        for p in m2.polygons: p.use_smooth = True; p.material_index = 0
        for m in mats: o.data.materials.append(m)
        for p in m2.polygons: p.material_index = mat_idx
        if smooth:
            sm = o.modifiers.new("smooth", "SMOOTH"); sm.factor = 0.9; sm.iterations = smooth
        if solid:
            so = o.modifiers.new("solid", "SOLIDIFY"); so.thickness = solid; so.offset = 1
        return o
    # short : bandeau taille -> mi-cuisse, légèrement ample à l'ourlet
    band = [f.index for f in me.polygons if hem - 0.05 < f.center.z < waist + 0.05 and not any(armish[i] for i in f.vertices)]
    shorts = shell("shorts", band, 0.012, 1, cuts=((hem, True), (waist, False)), solid=0.006,
                   flare=lambda p: 0.022 * max(0.0, min(1.0, (hem + 0.10 - p.z) / 0.10)))
    # chaussettes
    sockf = [f.index for f in me.polygons if f.center.z < sock_top + 0.04]
    socks = shell("socks", sockf, 0.003, 2, cuts=((sock_top, False),), solid=0)
    # baskets : volume lisse (enveloppe convexe du pied) + semelle épaisse, solidaires de l'os du pied
    shoes = None; soles = []
    for side, sx in (("L", 1), ("R", -1)):
        ids = [i for i in range(len(co)) if co[i].z < ankz + 0.06 and co[i].x * sx > 0.0 and not armish[i]]
        pts = [co[i] + me.vertices[i].normal * 0.013 for i in ids]
        bm = bmesh.new()
        for p in pts: bm.verts.new(p)
        bmesh.ops.convex_hull(bm, input=bm.verts[:])
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, ankz + 0.035), plane_no=(0, 0, 1), clear_outer=True)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        m3 = bpy.data.meshes.new(f"shoe.{side}"); bm.to_mesh(m3); bm.free()
        o = bpy.data.objects.new(f"shoe.{side}", m3); bpy.context.scene.collection.objects.link(o)
        for p in m3.polygons: p.use_smooth = True
        o.data.materials.append(mats[3]); o.data.materials.append(mats[5])
        # bande teal sur le côté de la tige
        for p in m3.polygons:
            if 0.028 < p.center.z < 0.045 and abs(p.normal.x) > 0.5: p.material_index = 1
        rm_ = o.modifiers.new("rm", "REMESH"); rm_.mode = "SMOOTH"; rm_.octree_depth = 6; rm_.use_smooth_shade = True
        sm = o.modifiers.new("sm", "SMOOTH"); sm.factor = 0.8; sm.iterations = 6
        pts2 = [co[i] for i in ids if co[i].z < 0.02]
        x0 = min(p.x for p in pts2) - 0.009; x1 = max(p.x for p in pts2) + 0.009; y0 = min(p.y for p in pts2) - 0.016; y1 = max(p.y for p in pts2) + 0.012
        bpy.ops.mesh.primitive_cube_add(size=1); so = bpy.context.object; so.name = f"shoesole.{side}"
        so.scale = (x1 - x0, y1 - y0, 0.022); bpy.ops.object.transform_apply(scale=True)
        # contour arrondi (vraie forme de semelle), subdivisé en longueur pour plier aux orteils
        bm = bmesh.new(); nseg = 26; rows = []
        cxs, wd = 0.0, (x1 - x0) / 2; L_ = y1 - y0
        for q in range(nseg + 1):
            v = q / nseg; yy = -L_ / 2 + L_ * v          # v=0 : pointe
            ed = min(1.0, math.sqrt(max(0.0, 1 - (1 - min(1, v / 0.22)) ** 2))) * min(1.0, math.sqrt(max(0.0, 1 - (1 - min(1, (1 - v) / 0.16)) ** 2)))
            arch = 1 - 0.16 * math.exp(-((v - 0.60) / 0.16) ** 2)
            hw = max(0.006, wd * ed * arch * (1.0 if v < 0.55 else 0.90))
            rows.append([bm.verts.new((sg * hw, yy, zz)) for sg, zz in ((-1, -0.011), (1, -0.011), (1, 0.011), (-1, 0.011))])
        for a_, b_ in zip(rows, rows[1:]):
            for q in range(4): bm.faces.new((a_[q], a_[(q + 1) % 4], b_[(q + 1) % 4], b_[q]))
        bm.faces.new(rows[0][::-1]); bm.faces.new(rows[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(so.data); bm.free()
        for p_ in so.data.polygons: p_.use_smooth = True
        so.location = ((x0 + x1) / 2, (y0 + y1) / 2, 0.011)
        bv = so.modifiers.new("bev", "BEVEL"); bv.width = 0.004; bv.segments = 2; bv.limit_method = "ANGLE"
        so.data.materials.append(mats[4])
        soles += [(o, f"foot.{side}"), (so, f"foot.{side}")]
    ax = {1: J[B["foot.L"]["head"]], -1: J[B["foot.R"]["head"]]}
    for o_ in (body, socks):      # le pied (invisible) est rentré dans la basket : il ne dépasse plus quand elle plie
        for v_ in o_.data.vertices:
            if v_.co.z < ankz - 0.004 and v_.co.z < 0.2 and abs(v_.co.x) < 0.3:
                a_ = ax[1 if v_.co.x > 0 else -1]
                v_.co = Vector((a_.x + (v_.co.x - a_.x) * 0.45, a_.y + (v_.co.y - a_.y) * 0.25, a_.z + (v_.co.z - a_.z) * 0.45))
    objs = [body, shorts, socks]
    for o in objs:
        o.parent = arm
        md = o.modifiers.new("arm", "ARMATURE"); md.object = arm
        o.modifiers.move(len(o.modifiers) - 1, 1 if o.modifiers.get("smooth") else 0)
        sub = o.modifiers.new("sub", "SUBSURF"); sub.levels = 1; sub.render_levels = 1; sub.show_viewport = False
    for so, bone in soles:
        mw = so.matrix_world.copy(); so.parent = arm; so.parent_type = "BONE"; so.parent_bone = bone
        bpy.context.view_layer.update(); so.matrix_world = mw
        objs.append(so)
    # repères de pied (au repos, par rapport à la cheville)
    a = J[B["foot.L"]["head"]]
    shoe_pts = [co[i] for i in range(len(co)) if co[i].z < 0.02 and co[i].x > 0.02]
    foot = dict(ank=a.z, toe=a.y - (min(p.y for p in shoe_pts) - 0.022), heel=(max(p.y for p in shoe_pts) + 0.018) - a.y, sole=0.0)
    info = {"arm": arm, "objs": objs, "joints": J, "skel": skel, "scale": s, "foot": foot, "body": body,
            "hipz": hipz, "ankz": ankz, "knee": knee}
    return info
