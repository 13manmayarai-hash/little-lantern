"""
Realistic, anonymous human figures for Blender (bpy 5.x) from MakeHuman 1.1 data.

Builds the base body (with optional shape targets), fits clothes / hair / eyes / eyebrows from .mhclo
proxies, creates the 163-bone default skeleton with its skin weights, and poses it by aiming bones.

The MakeHuman data is NOT part of this repo. Point MH_DATA at a MakeHuman 1.1 `data` folder
(Ubuntu package makehuman-data). Its files are marked AGPL-3: check licensing before commercial use.

    from mh_human import Human
    h = Human("Officer_1", outfit="male_casualsuit01", tint=(0.45, 0.36, 0.24), hair="short04")
    h.place((0, 0, 0), face=(0, 2))
    h.pose({"upperarm01.R": (0.1, 1, 0.0)})
"""
import os, json, math
import numpy as np
import bpy
from mathutils import Vector, Matrix

D = os.environ.get("MH_DATA", "/home/user/mhdata/x/usr/share/makehuman/data")
_CACHE = {}

def _load_npz_mesh(path):
    z = np.load(path, allow_pickle=True)
    idx = list(z["fgidx"]) + [len(z["fgstr"])]
    raw = b"".join(z["fgstr"])
    names = [raw[idx[i]:idx[i + 1]].decode() for i in range(len(idx) - 1)]
    return dict(coord=z["coord"].astype(np.float64), fvert=z["fvert"], texco=z["texco"], fuvs=z["fuvs"],
                group=z["group"], groups=names)

def _base():
    if "base" not in _CACHE:
        _CACHE["base"] = _load_npz_mesh(os.path.join(D, "3dobjs", "base.npz"))
        _CACHE["targets"] = np.load(os.path.join(D, "targets.npz"))
        _CACHE["skel"] = json.load(open(os.path.join(D, "rigs", "default.mhskel")))
        w = json.load(open(os.path.join(D, "rigs", "default_weights.mhw")))["weights"]
        bones = list(_CACHE["skel"]["bones"].keys())
        W = np.zeros((len(_CACHE["base"]["coord"]), len(bones)), np.float32)
        for bi, b in enumerate(bones):
            for v, wt in w.get(b, []):
                W[v, bi] = wt
        _CACHE["W"], _CACHE["bones"] = W, bones
    return _CACHE["base"]

def _to_blender(c):
    """MakeHuman decimetres, Y-up, facing +Z  ->  Blender metres, Z-up, facing +Y."""
    return np.stack([-c[:, 0], c[:, 2], c[:, 1]], 1) * 0.1

def _parse_mhclo(path):
    refs, offs, wts, scales, delete = [], [], [], {}, []
    mode = None
    for line in open(path):
        t = line.split()
        if not t or t[0].startswith("#"): continue
        if t[0] in ("x_scale", "y_scale", "z_scale"):
            scales[t[0][0]] = (int(t[1]), int(t[2]), float(t[3]))
        elif t[0] == "verts": mode = "verts"
        elif t[0] == "delete_verts": mode = "delete"
        elif t[0] in ("material", "obj_file", "name", "uuid", "basemesh", "z_depth", "max_pole", "tag", "author",
                      "license", "homepage", "version", "special_pose", "vertexboneweights_file"):
            continue
        elif mode == "verts":
            if len(t) == 9:
                refs.append([int(x) for x in t[:3]]); wts.append([float(x) for x in t[3:6]]); offs.append([float(x) for x in t[6:9]])
            elif len(t) == 1:
                refs.append([int(t[0])] * 3); wts.append([1.0, 0, 0]); offs.append([0, 0, 0])
        elif mode == "delete":
            i = 0
            while i < len(t):
                if i + 2 < len(t) and t[i + 1] == "-":
                    delete += range(int(t[i]), int(t[i + 2]) + 1); i += 3
                else:
                    delete.append(int(t[i])); i += 1
    return np.array(refs), np.array(wts), np.array(offs), scales, set(delete)

def _make_mesh(name, verts, fvert, keep, texco=None, fuvs=None):
    faces, uvs = [], []
    for fi in np.nonzero(keep)[0]:
        f = list(fvert[fi])
        if f[3] == f[0] or f[3] == f[2]: f = f[:3]
        faces.append(f)
        if fuvs is not None: uvs.append([fuvs[fi][k] for k in range(len(f))])
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], faces)
    if texco is not None:
        uvl = me.uv_layers.new(name="UV")
        loop = 0
        for f in uvs:
            for ti in f:
                uvl.data[loop].uv = texco[ti]; loop += 1
    for p in me.polygons: p.use_smooth = True
    me.validate(); me.update()
    return me

def _mhmat_textures(folder, base):
    """(diffuse, normal) texture paths named in the proxy's .mhmat, falling back to <base>_diffuse/_normal.png."""
    tex = {"diffuseTexture": f"{base}_diffuse.png", "normalmapTexture": f"{base}_normal.png"}
    mf = os.path.join(folder, f"{base}.mhmat")
    if os.path.exists(mf):
        for line in open(mf):
            t = line.split()
            if len(t) >= 2 and t[0] in tex: tex[t[0]] = t[1]
    return os.path.join(folder, tex["diffuseTexture"]), os.path.join(folder, tex["normalmapTexture"])

def _image_mat(name, folder, base, tint=None, normalize=False, alpha=False, rough=0.6, fallback=(0.5, 0.5, 0.5)):
    m = bpy.data.materials.new(name)
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]; b.inputs["Roughness"].default_value = rough
    dpath, npath = _mhmat_textures(folder, base)
    if not os.path.exists(dpath):
        b.inputs["Base Color"].default_value = (*fallback, 1); return m
    img = bpy.data.images.load(dpath, check_existing=True)
    tex = n.new("ShaderNodeTexImage"); tex.image = img
    out = tex.outputs["Color"]
    if tint is not None:
        bw = n.new("ShaderNodeRGBToBW"); l.new(out, bw.inputs[0])
        k = 1.0
        if normalize:  # make any source fabric the same brightness before tinting
            px = np.array(img.pixels[:]).reshape(-1, 4)
            vis = px[px[:, 3] > 0.5] if alpha else px
            lum = (0.2126 * vis[:, 0] + 0.7152 * vis[:, 1] + 0.0722 * vis[:, 2]).mean()
            k = 1.0 / max(lum, 0.02)
        sc = n.new("ShaderNodeMath"); sc.operation = "MULTIPLY"; sc.inputs[1].default_value = k
        l.new(bw.outputs[0], sc.inputs[0])
        mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        if len(tint) == 2:   # (upper, lower): top and trousers coloured separately, split by the "mh_upper" attribute
            at = n.new("ShaderNodeAttribute"); at.attribute_name = "mh_upper"
            two = n.new("ShaderNodeMix"); two.data_type = "RGBA"
            two.inputs["A"].default_value = (*tint[1], 1); two.inputs["B"].default_value = (*tint[0], 1)
            l.new(at.outputs["Fac"], two.inputs["Factor"]); l.new(two.outputs["Result"], mix.inputs["B"])
        else:
            mix.inputs["B"].default_value = (*tint, 1)
        l.new(sc.outputs[0], mix.inputs["A"]); out = mix.outputs["Result"]
    l.new(out, b.inputs["Base Color"])
    if alpha:
        l.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    if os.path.exists(npath):
        nt = n.new("ShaderNodeTexImage"); nt.image = bpy.data.images.load(npath, check_existing=True)
        nt.image.colorspace_settings.name = "Non-Color"
        nm = n.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.8
        l.new(nt.outputs["Color"], nm.inputs["Color"]); l.new(nm.outputs[0], b.inputs["Normal"])
    return m


class Human:
    def __init__(self, name, outfit="male_casualsuit01", tint=None, hair="short02", hair_color=(0.02, 0.015, 0.012),
                 shoes="shoes03", targets=None, skin_mix=0.78, coll=None, waist_offset=0.0):
        """tint: one RGB (whole outfit) or (upper RGB, lower RGB) for shirt and trousers, both linear."""
        base = _base()
        coll = coll or bpy.context.scene.collection
        T = _CACHE["targets"]
        mh = base["coord"].copy()
        for tname, w in (targets or {}).items():
            key = f"targets/{tname}"
            if key + ".index" in T.files and len(T[key + ".index"]):
                mh[T[key + ".index"]] += T[key + ".vector"].astype(np.float64) * 1e-3 * w
        self.mh = mh
        bl = _to_blender(mh)

        # --- armature from joint helper vertices
        skel = _CACHE["skel"]
        jpos = {j: bl[idx].mean(0) for j, idx in skel["joints"].items()}
        arm_data = bpy.data.armatures.new(name + "_Rig")
        self.rig = bpy.data.objects.new(name, arm_data); coll.objects.link(self.rig)
        bpy.context.view_layer.objects.active = self.rig
        bpy.ops.object.mode_set(mode="EDIT")
        ebs = {}
        for bname, bd in skel["bones"].items():
            eb = arm_data.edit_bones.new(bname)
            eb.head, eb.tail = Vector(jpos[bd["head"]]), Vector(jpos[bd["tail"]])
            if (eb.tail - eb.head).length < 1e-4: eb.tail = eb.head + Vector((0, 0, 0.01))
            ebs[bname] = eb
        for bname, bd in skel["bones"].items():
            if bd["parent"]: ebs[bname].parent = ebs[bd["parent"]]
        bpy.ops.object.mode_set(mode="OBJECT")
        self.rig.show_in_front = False
        arm_data.display_type = "STICK"; self.rig.hide_render = True if False else False

        # --- body (minus parts hidden under clothes)
        proxies = [("clothes", outfit, tint, False), ("clothes", shoes, None, False),
                   ("hair", hair, hair_color, True), ("eyebrows", "eyebrow001", hair_color, True),
                   ("eyes", "low-poly", None, False)]
        hidden = set()
        fitted = []
        for kind, pname, ptint, alpha in proxies:
            if not pname: continue
            folder = os.path.join(D, kind, pname)
            mhclo = os.path.join(folder, f"{pname}.mhclo")
            if not os.path.exists(mhclo): continue
            refs, wts, offs, scales, delete = _parse_mhclo(mhclo)
            hidden |= delete
            fitted.append((kind, pname, ptint, alpha, folder, refs, wts, offs, scales))

        body_gi = base["groups"].index("body")
        fv = base["fvert"]
        keep = (base["group"] == body_gi)
        if hidden:
            hid = np.zeros(len(mh), bool); hid[list(hidden)] = True
            keep &= ~hid[fv].any(1)
        used = np.unique(fv[keep].ravel())
        remap = -np.ones(len(mh), np.int64); remap[used] = np.arange(len(used))
        fv2 = remap[fv]
        body_me = _make_mesh(name + "_Body", bl[used], fv2, keep, base["texco"], base["fuvs"])
        body = bpy.data.objects.new(name + "_Body", body_me); coll.objects.link(body)
        skin_m = bpy.data.materials.new(name + "_Skin")
        sn, sl = skin_m.node_tree.nodes, skin_m.node_tree.links
        sb = sn["Principled BSDF"]; sb.inputs["Roughness"].default_value = 0.5
        # blend MakeHuman's light- and dark-skinned male textures: real detail (lips, pores) at a medium-brown tone
        tdir = os.path.join(D, "skins", "textures")
        t1, t2 = sn.new("ShaderNodeTexImage"), sn.new("ShaderNodeTexImage")
        t1.image = bpy.data.images.load(os.path.join(tdir, "middleage_lightskinned_male_diffuse.png"), check_existing=True)
        t2.image = bpy.data.images.load(os.path.join(tdir, "middleage_darkskinned_male_diffuse.png"), check_existing=True)
        mx = sn.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["Factor"].default_value = skin_mix
        sl.new(t1.outputs["Color"], mx.inputs["A"]); sl.new(t2.outputs["Color"], mx.inputs["B"])
        sl.new(mx.outputs["Result"], sb.inputs["Base Color"])
        sb.inputs["Subsurface Weight"].default_value = 0.15
        sb.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
        sb.inputs["Subsurface Scale"].default_value = 0.01
        body_me.materials.append(skin_m)
        self._skin(body, _CACHE["W"][used])
        self.parts = [body]

        # --- proxies, fitted to the shaped body
        for kind, pname, ptint, alpha, folder, refs, wts, offs, scales in fitted:
            pm = _load_npz_mesh(os.path.join(folder, f"{pname}.npz"))
            sc = np.ones(3)
            for ax, i in (("x", 0), ("y", 1), ("z", 2)):
                if ax in scales:
                    a, b, den = scales[ax]; sc[i] = abs(mh[a, i] - mh[b, i]) / den
            fitted_mh = (mh[refs] * wts[:, :, None]).sum(1) + offs * sc
            n = min(len(fitted_mh), len(pm["coord"]))
            verts = _to_blender(fitted_mh[:n])
            keepf = np.ones(len(pm["fvert"]), bool)
            pme = _make_mesh(f"{name}_{pname}", verts, pm["fvert"], keepf, pm["texco"], pm["fuvs"])
            po = bpy.data.objects.new(f"{name}_{pname}", pme); coll.objects.link(po)
            if kind == "clothes" and ptint is not None and len(ptint) == 2:
                # rest-pose height above the waistband -> 1 (shirt), below -> 0 (trousers); arms stay "shirt"
                waist = jpos[skel["bones"]["spine04"]["head"]][2] + waist_offset
                up = (verts[:, 2] > waist).astype(np.float32)
                at = pme.attributes.new("mh_upper", "FLOAT", "POINT"); at.data.foreach_set("value", up)
            if kind == "eyes":
                em = bpy.data.materials.new(name + "_Eyes"); en = em.node_tree.nodes
                eb_ = en["Principled BSDF"]; eb_.inputs["Roughness"].default_value = 0.08
                et = en.new("ShaderNodeTexImage")
                et.image = bpy.data.images.load(os.path.join(D, "eyes", "materials", "brown_eye.png"), check_existing=True)
                hsv = en.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = 0.45
                hsv.inputs["Value"].default_value = 0.8
                em.node_tree.links.new(et.outputs["Color"], hsv.inputs["Color"])
                em.node_tree.links.new(hsv.outputs["Color"], eb_.inputs["Base Color"])
                pme.materials.append(em)
            else:
                pme.materials.append(_image_mat(f"{name}_{pname}", folder, pname, tint=ptint,
                                                normalize=(kind == "clothes" and ptint is not None),
                                                alpha=alpha, rough=0.75 if kind == "clothes" else 0.45))
            pw = (_CACHE["W"][refs] * wts[:, :, None]).sum(1)[:n]
            self._skin(po, pw)
            self.parts.append(po)
        # MakeHuman's origin is near the hips: remember where the lowest point (shoe soles) is, to stand on z=0
        self.min_z = min(min(v.co.z for v in p.data.vertices) for p in self.parts)
        self.rig.location.z = -self.min_z

    def _skin(self, obj, W):
        bones = _CACHE["bones"]
        for bi in np.nonzero(W.max(0) > 0.001)[0]:
            vg = obj.vertex_groups.new(name=bones[bi])
            col = W[:, bi]
            for v in np.nonzero(col > 0.001)[0]:
                vg.add([int(v)], float(col[v]), "REPLACE")
        mod = obj.modifiers.new("Armature", "ARMATURE"); mod.object = self.rig
        obj.parent = self.rig

    def place(self, loc, face):
        d = Vector((face[0] - loc[0], face[1] - loc[1], 0))
        self.rig.location = (loc[0], loc[1], (loc[2] if len(loc) > 2 else 0) - self.min_z)
        self.rig.rotation_euler = (0, 0, math.atan2(-d.x, d.y))
        bpy.context.view_layer.update()

    def aim(self, bone, direction):
        """Rotate a pose bone (about its head) so it points along `direction`, given in the figure's own space
        (+Y forward, +Z up, +X to the figure's left)."""
        pb = self.rig.pose.bones[bone]
        cur = pb.matrix.copy()
        cur_dir = (cur.to_3x3() @ Vector((0, 1, 0))).normalized()
        q = cur_dir.rotation_difference(Vector(direction).normalized())
        head = cur.translation.copy()
        pb.matrix = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ cur
        bpy.context.view_layer.update()

    def pose(self, aims, legs=True):
        for bone, direction in ({**LEGS, **aims} if legs else aims).items():
            self.aim(bone, direction)

# Directions are in the figure's own space: +Y forward, +Z up, -X is the figure's LEFT (.L), +X its RIGHT (.R).
DOWN_L, DOWN_R = {"upperarm01.L": (-0.2, 0.02, -1), "lowerarm01.L": (-0.08, 0.18, -1)}, \
                 {"upperarm01.R": (0.2, 0.02, -1), "lowerarm01.R": (0.08, 0.18, -1)}
# MakeHuman's rest stance is wide (feet ~0.44 m apart): bring the thighs and shins in and keep the feet flat
LEGS = {"upperleg02.L": (0.01, 0.0, -1), "upperleg02.R": (-0.01, 0.0, -1),
        "lowerleg01.L": (-0.01, -0.06, -1), "lowerleg01.R": (0.01, -0.06, -1),
        "foot.L": (-0.08, 0.88, -0.48), "foot.R": (0.08, 0.88, -0.48)}
POSES = {
    "stand": {**DOWN_L, **DOWN_R},
    "point": {**DOWN_L, "upperarm01.R": (0.12, 1, 0.05), "lowerarm01.R": (0.04, 1, 0.1)},
    "reach": {**DOWN_L, "upperarm01.R": (0.2, 0.75, -0.45), "lowerarm01.R": (0.02, 0.9, -0.45)},
    "hold": {"upperarm01.L": (-0.12, 0.3, -1), "upperarm01.R": (0.12, 0.3, -1),
             "lowerarm01.L": (0.2, 1, -0.15), "lowerarm01.R": (-0.2, 1, -0.15)},
    "hands_front": {"upperarm01.L": (-0.1, 0.2, -1), "upperarm01.R": (0.1, 0.2, -1),
                    "lowerarm01.L": (0.65, 0.7, -0.05), "lowerarm01.R": (-0.65, 0.7, -0.05)},
}
ARMS_DOWN = POSES["stand"]
