"""
TEST SCENE: dramatised reconstruction of a fake "CBI raid" inside a 1980s-style jewellery showroom.

Generic showroom (no real store name, logo or person's likeness). Figures are generic MakeHuman bodies
(--figures human, the default; no real person's likeness) or faceless mannequins (--figures mannequin).
Positions and actions are illustrative placeholders, to be replaced with the channel's own research.
Colours come from style.json (placeholder palette until the channel's brand colours are supplied).

Shots:
  wide   - establishing view from the entrance
  plan   - top-down orthographic plan with coloured position markers (officers = accent, staff = secondary)
  detail - close-up: an "officer" reaching into a gold display counter

Usage:
  python3 build_store.py -- --out renders/ [--shots wide,plan,detail] [--samples 128] [--pct 100] [--save-blend store.blend]
"""
import bpy, math, random, sys, os, json
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(n, d): return argv[argv.index(n) + 1] if n in argv else d
HERE = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(HERE, "assets")
OUT = os.path.abspath(arg("--out", "renders")) + "/"
SHOTS = arg("--shots", "wide,plan,detail").split(",")
SAMPLES = int(arg("--samples", "128"))
PCT = int(arg("--pct", "100"))
HAZE = float(arg("--haze", "0.005"))
random.seed(5)

STYLE = json.load(open(os.path.join(HERE, "style.json")))
def col(key):
    h = STYLE[key].lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, 1.0)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
coll = scene.collection

# ------------------------------------------------------------------ material helpers
def mat(name, color=(0.8, 0.8, 0.8, 1), rough=0.5, metal=0.0, **inputs):
    m = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0, 0): m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k, v in inputs.items():
        b.inputs[k.replace("_", " ")].default_value = v
    return m

def pbr(name, prefix, scale=1.0, normal=0.8, rough_mul=1.0):
    m = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0, 0): m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale,) * 3
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    def img(suffix, noncolor):
        t = n.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(A, f"{prefix}_{suffix}.jpg"), check_existing=True)
        if noncolor: t.image.colorspace_settings.name = "Non-Color"
        t.projection = "BOX"; t.projection_blend = 0.15
        l.new(mp.outputs[0], t.inputs["Vector"]); return t
    l.new(img("Diffuse", False).outputs["Color"], b.inputs["Base Color"])
    rmul = n.new("ShaderNodeMath"); rmul.operation = "MULTIPLY"; rmul.inputs[1].default_value = rough_mul
    l.new(img("Rough", True).outputs["Color"], rmul.inputs[0]); l.new(rmul.outputs[0], b.inputs["Roughness"])
    nm = n.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = normal
    l.new(img("nor_gl", True).outputs["Color"], nm.inputs["Color"]); l.new(nm.outputs[0], b.inputs["Normal"])
    return m

def pbr_tinted(name, prefix, tint, scale=1.0, normal=0.6, rough_mul=1.0, sss=0.0):
    """Palette colour x texture detail: keeps the channel's colours but adds real surface variation."""
    m = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0, 0): m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale,) * 3
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    def img(suffix, noncolor):
        path = os.path.join(A, f"{prefix}_{suffix}.jpg")
        if not os.path.exists(path): return None
        t = n.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(path, check_existing=True)
        if noncolor: t.image.colorspace_settings.name = "Non-Color"
        t.projection = "BOX"; t.projection_blend = 0.2
        l.new(mp.outputs[0], t.inputs["Vector"]); return t
    d = img("Diffuse", False)
    if d:
        mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        bw = n.new("ShaderNodeRGBToBW"); l.new(d.outputs["Color"], bw.inputs[0])
        boost = n.new("ShaderNodeMath"); boost.operation = "MULTIPLY"; boost.inputs[1].default_value = 1.6
        l.new(bw.outputs[0], boost.inputs[0])
        l.new(boost.outputs[0], mix.inputs["A"]); mix.inputs["B"].default_value = tint
        l.new(mix.outputs["Result"], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = tint
    rt = img("Rough", True)
    if rt:
        rm = n.new("ShaderNodeMath"); rm.operation = "MULTIPLY"; rm.inputs[1].default_value = rough_mul
        l.new(rt.outputs["Color"], rm.inputs[0]); l.new(rm.outputs[0], b.inputs["Roughness"])
    nt = img("nor_gl", True)
    if nt:
        nm = n.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = normal
        l.new(nt.outputs["Color"], nm.inputs["Color"]); l.new(nm.outputs[0], b.inputs["Normal"])
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
    return m

M = {
    "floor": pbr("GraniteFloor", "granite_tile", scale=0.55, normal=0.5, rough_mul=0.45),
    "wood": pbr("OakVeneer", "oak_veneer_01", scale=1.2, normal=0.4),
    "wall": pbr_tinted("WallPaint", "beige_wall_001", col("wall"), scale=0.5, normal=0.8),
    "ceiling": pbr_tinted("Ceiling", "grey_plaster", (0.78, 0.77, 0.74, 1), scale=0.5, normal=0.5),
    "glass": mat("Glass", (1, 1, 1, 1), rough=0.0, Transmission_Weight=1.0, IOR=1.5),
    "frame": mat("AluminiumFrame", (0.25, 0.25, 0.27, 1), rough=0.35, metal=1.0),
    "steel": mat("SafeSteel", (0.32, 0.34, 0.33, 1), rough=0.4, metal=0.85),
    "mirror": mat("Mirror", (0.9, 0.9, 0.9, 1), rough=0.02, metal=1.0),
    "gold": mat("Gold", (1.0, 0.80, 0.42, 1), rough=0.12, metal=1.0),
    "velvet": mat("Velvet", col("velvet"), rough=0.95, Sheen_Weight=0.25, Sheen_Roughness=0.5, Sheen_Tint=col("velvet")),
    "suit": pbr_tinted("SafariSuit", "fabric_pattern_07", col("officer_suit"), scale=6, normal=0.7),
    "shirt": pbr_tinted("StaffShirt", "fabric_pattern_07", col("staff_shirt"), scale=6, normal=0.6),
    "trousers": pbr_tinted("StaffTrousers", "fabric_pattern_07", col("staff_trousers"), scale=6, normal=0.7),
    "skin": mat("MannequinSkin", col("mannequin_skin"), rough=0.4, Subsurface_Weight=0.15),
    "shoe": mat("Shoes", (0.02, 0.015, 0.012, 1), rough=0.3),
    "leather": mat("BriefcaseLeather", (0.06, 0.035, 0.02, 1), rough=0.45),
    "tube": mat("TubeLight", (1, 1, 1, 1), Emission_Color=col("tube_light"), Emission_Strength=10.0),
    "accent": mat("MarkerAccent", col("accent"), rough=0.6, Emission_Color=col("accent"), Emission_Strength=1.5),
    "secondary": mat("MarkerSecondary", col("secondary"), rough=0.6, Emission_Color=col("secondary"), Emission_Strength=1.5),
    "label": mat("LabelText", col("text"), Emission_Color=col("text"), Emission_Strength=2.0),
}

def box(name, center, size, material, bevel=0.0, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        bv = o.modifiers.new("Bevel", "BEVEL"); bv.width = bevel; bv.segments = 2
    o.data.materials.append(material)
    if parent: o.parent = parent
    return o

def pane(name, center, size):
    """Glass pane as a real 8 mm slab, so refraction behaves."""
    return box(name, center, size, M["glass"])

def limb(name, p1, p2, r, material, parent):
    p1, p2 = Vector(p1), Vector(p2)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r, depth=(p2 - p1).length, location=(p1 + p2) / 2)
    o = bpy.context.object; o.name = name
    o.rotation_euler = (p2 - p1).to_track_quat("Z", "Y").to_euler()
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material); o.parent = parent
    return o

def ellipsoid(name, center, radii, material, parent=None, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=center)
    o = bpy.context.object; o.name = name; o.scale = radii
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material)
    if parent: o.parent = parent
    return o

# ------------------------------------------------------------------ room: 8 m x 6 m x 3.2 m (real showroom scale)
RX, RY, RH = 4.0, 3.0, 3.2
box("Floor", (0, 0, -0.05), (2 * RX, 2 * RY, 0.1), M["floor"])
ceiling = box("Ceiling", (0, 0, RH + 0.05), (2 * RX, 2 * RY, 0.1), M["ceiling"])
for name, c, s in [("WallBack", (0, RY + 0.05, RH / 2), (2 * RX, 0.1, RH)),
                   ("WallLeft", (-RX - 0.05, 0, RH / 2), (0.1, 2 * RY, RH)),
                   ("WallRight", (RX + 0.05, 0, RH / 2), (0.1, 2 * RY, RH))]:
    box(name, c, s, M["wall"])
# wood panelling on the lower metre of the walls
for c, s in [((0, RY - 0.02, 0.5), (2 * RX, 0.04, 1.0)), ((-RX + 0.02, 0, 0.5), (0.04, 2 * RY, 1.0)),
             ((RX - 0.02, 0, 0.5), (0.04, 2 * RY, 1.0))]:
    box("Panelling", c, s, M["wood"], bevel=0.005)
# shopfront: glass with aluminium frame, open doorway in the middle
for x0, x1 in [(-RX, -0.7), (0.7, RX)]:
    cx, w = (x0 + x1) / 2, x1 - x0
    box("FrontBase", (cx, -RY, 0.2), (w, 0.12, 0.4), M["frame"], bevel=0.004)
    pane("FrontGlass", (cx, -RY, 1.5), (w, 0.008, 2.2))
box("FrontHeader", (0, -RY, 2.9), (2 * RX, 0.12, 0.6), M["frame"], bevel=0.004)
for x in (-RX + 0.03, -2.3, -0.7, 0.7, 2.3, RX - 0.03):
    box("Mullion", (x, -RY, 1.5), (0.06, 0.12, 2.6), M["frame"], bevel=0.003)

# ------------------------------------------------------------------ gold pieces
def bangle_stack(loc, n=6, parent=None):
    for i in range(n):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.034, minor_radius=0.0035, major_segments=40, minor_segments=8,
                                         location=(loc[0], loc[1], loc[2] + 0.004 + i * 0.0075))
        o = bpy.context.object; o.name = "Bangle"; bpy.ops.object.shade_smooth()
        o.data.materials.append(M["gold"])

def necklace(loc, rx=0.08, ry=0.06, rot=0.0):
    bpy.ops.curve.primitive_bezier_circle_add(radius=1, location=loc, rotation=(0, 0, rot))
    o = bpy.context.object; o.name = "Necklace"; o.scale = (rx, ry, 1)
    o.data.bevel_depth = 0.0025 / max(rx, ry) * 0.9; o.data.bevel_resolution = 3
    o.data.materials.append(M["gold"])
    ellipsoid("Pendant", (loc[0], loc[1] - ry * math.cos(rot) - 0.01, loc[2] + 0.004), (0.012, 0.016, 0.004), M["gold"])

def display_counter(center, length, along_x, pieces=True):
    """Wooden base 0.85 m high, 0.6 m deep, with a 0.25 m glass display case on top."""
    cx, cy = center
    L, D = length, 0.6
    sx, sy = (L, D) if along_x else (D, L)
    box("CounterBase", (cx, cy, 0.425), (sx, sy, 0.85), M["wood"], bevel=0.01)
    box("VelvetTray", (cx, cy, 0.86), (sx - 0.04, sy - 0.04, 0.02), M["velvet"], bevel=0.004)
    pane("CaseTop", (cx, cy, 1.10), (sx, sy, 0.008))
    for dx, dy in ([(0, -D / 2), (0, D / 2)] if along_x else [(-D / 2, 0), (D / 2, 0)]):
        pane("CaseSide", (cx + dx, cy + dy, 0.98), (sx if along_x else 0.008, 0.008 if along_x else sy, 0.24))
    for d in (-1, 1):
        off = (d * L / 2, 0) if along_x else (0, d * L / 2)
        box("CaseEnd", (cx + off[0], cy + off[1], 0.98), (0.012 if along_x else sx, sy if along_x else 0.012, 0.24), M["frame"])
    # display light strip under the glass top
    ld = bpy.data.lights.new("CaseLight", "AREA"); ld.shape = "RECTANGLE"
    ld.size, ld.size_y = (sx - 0.1, 0.05) if along_x else (0.05, sy - 0.1)
    ld.energy = 5 * L; ld.color = col("display_light")[:3]
    lo = bpy.data.objects.new("CaseLight", ld); coll.objects.link(lo); lo.location = (cx, cy, 1.08)
    if not pieces: return
    steps = int(L / 0.28)
    for i in range(steps):
        t = -L / 2 + 0.16 + i * (L - 0.32) / max(1, steps - 1)
        px, py = (cx + t, cy) if along_x else (cx, cy + t)
        if i % 2 == 0:
            bangle_stack((px, py, 0.87), n=random.randint(4, 8))
        else:
            necklace((px, py, 0.875), rot=0 if along_x else math.pi / 2)

# U-shaped counters
display_counter((-2.6, 0.2), 3.6, along_x=False)
display_counter((2.6, 0.2), 3.6, along_x=False)
display_counter((0.0, 1.75), 4.0, along_x=True)

# back wall: mirrored, glass-fronted cabinets with necklaces on velvet busts
box("BackMirror", (0, RY - 0.06, 1.85), (5.6, 0.02, 1.3), M["mirror"])
for i, x in enumerate([-2.2, -1.1, 0.0, 1.1, 2.2]):
    box("CabinetShelf", (x, RY - 0.25, 1.25), (1.0, 0.36, 0.04), M["wood"], bevel=0.004)
    bust = ellipsoid("VelvetBust", (x, RY - 0.25, 1.45), (0.12, 0.07, 0.18), M["velvet"])
    necklace((x, RY - 0.33, 1.47), rx=0.075, ry=0.05)
    pane("CabinetGlass", (x, RY - 0.44, 1.85), (1.0, 0.008, 1.2))
    box("CabinetFrame", (x - 0.5, RY - 0.25, 1.85), (0.025, 0.4, 1.3), M["wood"])
box("CabinetFrame", (2.7, RY - 0.25, 1.85), (0.025, 0.4, 1.3), M["wood"])

# safe in the back-right corner, door ajar
safe = box("Safe", (3.45, 2.45, 0.7), (0.8, 0.7, 1.4), M["steel"], bevel=0.02)
door = box("SafeDoor", (3.05, 2.12, 0.7), (0.06, 0.7, 1.3), M["steel"], bevel=0.01)
door.rotation_euler = (0, 0, math.radians(-35))
limb("SafeHandle", (3.0, 1.9, 0.7), (2.98, 1.86, 0.7), 0.05, M["gold"], None)

# ceiling tube lights (1980s cool-white fluorescent) + their actual light
for x in (-2.4, 0.0, 2.4):
    for y in (-1.6, 0.4, 2.0):
        t = limb("TubeLight", (x - 0.6, y, RH - 0.06), (x + 0.6, y, RH - 0.06), 0.016, M["tube"], None)
        box("TubeFitting", (x, y, RH - 0.03), (1.26, 0.08, 0.03), M["frame"])
        if y != 0.4: continue          # uneven light = depth: only the middle row is strong
        ld = bpy.data.lights.new("TubeArea", "AREA"); ld.shape = "RECTANGLE"
        ld.size, ld.size_y, ld.energy = 1.2, 0.08, 95; ld.color = col("tube_light")[:3]
        lo = bpy.data.objects.new("TubeArea", ld); coll.objects.link(lo); lo.location = (x, y, RH - 0.09)

# late-afternoon sun through the shopfront: hard shadows of the window frames and figures across the floor
sun_d = bpy.data.lights.new("Sun", "SUN"); sun_d.energy = 7.0; sun_d.angle = math.radians(1.2)
sun_d.color = (1.0, 0.86, 0.68)
sun = bpy.data.objects.new("Sun", sun_d); coll.objects.link(sun)
sun.rotation_euler = Vector((0.45, 0.8, -0.42)).normalized().to_track_quat("-Z", "Y").to_euler()

# light haze so the sunbeams are visible (volume inside the room)
haze_m = bpy.data.materials.new("Haze")
if bpy.app.version < (5, 0, 0): haze_m.use_nodes = True
hn = haze_m.node_tree.nodes; hn.remove(hn["Principled BSDF"])
pv = hn.new("ShaderNodeVolumePrincipled"); pv.inputs["Density"].default_value = HAZE
pv.inputs["Anisotropy"].default_value = 0.4
haze_m.node_tree.links.new(pv.outputs[0], hn["Material Output"].inputs["Volume"])
haze = box("Haze", (0, 0, RH / 2), (2 * RX - 0.02, 2 * RY - 0.02, RH - 0.02), haze_m)
haze.visible_shadow = False

# daylight street outside, seen through the shopfront
world = bpy.data.worlds.new("Street"); scene.world = world
if bpy.app.version < (5, 0, 0): world.use_nodes = True
wn, wl = world.node_tree.nodes, world.node_tree.links
env = wn.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(os.path.join(A, "street_2k.hdr"))
bg = wn["Background"]; bg.inputs["Strength"].default_value = 0.7
wl.new(env.outputs[0], bg.inputs["Color"])

# period detail
for fx in (-1.3, 1.3):
    limb("FanRod", (fx, 0.4, RH), (fx, 0.4, RH - 0.45), 0.012, M["frame"], None)
    ellipsoid("FanMotor", (fx, 0.4, RH - 0.5), (0.11, 0.11, 0.06), M["ceiling"])
    for k in range(3):
        a = k * 2 * math.pi / 3 + (0.3 if fx < 0 else 1.1)
        bl = box("FanBlade", (fx + 0.38 * math.cos(a), 0.4 + 0.38 * math.sin(a), RH - 0.52), (0.62, 0.1, 0.006), M["ceiling"], bevel=0.003)
        bl.rotation_euler = (math.radians(8), 0, a)
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.17, depth=0.04, location=(-RX + 0.03, 0.9, 2.45), rotation=(0, math.radians(90), 0))
clock = bpy.context.object; clock.data.materials.append(M["frame"])
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.15, depth=0.045, location=(-RX + 0.035, 0.9, 2.45), rotation=(0, math.radians(90), 0))
bpy.context.object.data.materials.append(M["ceiling"])
for x in (-1.2, 1.3):
    limb("StoolLeg", (x, 1.05, 0), (x, 1.05, 0.6), 0.02, M["frame"], None)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.18, depth=0.06, location=(x, 1.05, 0.63))
    bpy.ops.object.shade_smooth(); bpy.context.object.data.materials.append(M["leather"])
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.2, depth=0.02, location=(x, 1.05, 0.01))
    bpy.context.object.data.materials.append(M["frame"])

# ------------------------------------------------------------------ faceless mannequin figures
POSES = {  # unit directions (local space, figure faces +Y) for upper arm and forearm, right then left
    "stand": [((0.12, 0.02, -1), (0.08, 0.1, -1)), ((-0.12, 0.02, -1), (-0.08, 0.1, -1))],
    "point": [((0.1, 0.9, 0.05), (0.05, 1, 0.1)), ((-0.12, 0.02, -1), (-0.08, 0.1, -1))],
    "reach": [((0.15, 0.75, -0.3), (0.05, 0.95, -0.12)), ((-0.12, 0.02, -1), (-0.08, 0.1, -1))],
    "hold":  [((0.05, 0.25, -1), (0.0, 1, -0.15)), ((-0.05, 0.25, -1), (0.0, 1, -0.15))],
    "hands_front": [((0.05, 0.15, -1), (-0.5, 0.6, -0.2)), ((-0.05, 0.15, -1), (0.5, 0.6, -0.2))],
}
figures = []
def mannequin(name, loc, face, role, pose="stand"):
    root = bpy.data.objects.new(name, None); coll.objects.link(root)
    d = Vector((face[0] - loc[0], face[1] - loc[1], 0))
    root.location = (loc[0], loc[1], 0); root.rotation_euler = (0, 0, math.atan2(-d.x, d.y))
    top = M["suit"] if role == "officer" else M["shirt"]
    bottom = M["suit"] if role == "officer" else M["trousers"]
    for s in (-1, 1):
        box("Shoe", (s * 0.1, 0.05, 0.04), (0.1, 0.27, 0.08), M["shoe"], bevel=0.02, parent=root)
        limb("Shin", (s * 0.1, 0, 0.08), (s * 0.1, 0, 0.5), 0.062, bottom, root)
        limb("Thigh", (s * 0.1, 0, 0.5), (s * 0.1, 0, 0.94), 0.078, bottom, root)
    ellipsoid("Pelvis", (0, 0, 0.97), (0.18, 0.12, 0.12), bottom, root)
    ellipsoid("Torso", (0, 0, 1.23), (0.21, 0.13, 0.29), top, root)
    limb("Neck", (0, 0, 1.48), (0, 0, 1.57), 0.048, M["skin"], root)
    ellipsoid("Head", (0, 0.005, 1.67), (0.088, 0.1, 0.118), M["skin"], root)
    for side, (up, fore) in zip((1, -1), POSES[pose]):
        S = Vector((side * 0.215, 0, 1.43))
        E = S + Vector(up).normalized() * 0.29
        Wr = E + Vector(fore).normalized() * 0.26
        ellipsoid("Shoulder", S, (0.06, 0.06, 0.06), top, root, seg=12)
        limb("UpperArm", S, E, 0.045, top, root)
        limb("Forearm", E, Wr, 0.038, top if role == "officer" else M["skin"], root)
        ellipsoid("Hand", Wr + Vector(fore).normalized() * 0.04, (0.035, 0.045, 0.05), M["skin"], root, seg=12)
    if pose == "hold":
        case = box("Briefcase", (0, 0.42, 1.02), (0.45, 0.12, 0.32), M["leather"], bevel=0.01, parent=root)
    figures.append((root, role))
    return root

FIGURES = arg("--figures", "human")   # human = MakeHuman figures (needs MH_DATA), mannequin = faceless dolls

class _Root:   # gives Human figures the same .name/.location interface the plan markers use
    def __init__(self, h, name): self.h, self.name = h, name
    @property
    def location(self): return self.h.rig.location

def figure(name, loc, face, role, pose="stand", **kw):
    if FIGURES != "human":
        return mannequin(name, loc, face, role, pose)
    import mh_human
    h = mh_human.Human(name, coll=coll, **kw)
    h.place(loc, face)
    h.pose(mh_human.POSES[pose])
    if pose == "hold":   # briefcase carried in front, in the figure's own space
        case = box("Briefcase", (0, 0.36, h.min_z + 1.0), (0.42, 0.11, 0.3), M["leather"], bevel=0.01, parent=h.rig)
    figures.append((_Root(h, name), role))
    return h

if FIGURES == "human":
    sys.path.insert(0, HERE)

# illustrative placement only: 4 "officers", 5 staff lined up along the right counter
OLD = "macrodetails/universal-male-old-minmuscle-averageweight"
HEAVY = "macrodetails/universal-male-old-maxmuscle-averageweight"
SAFARI = (col("officer_suit")[:3], [c * 0.8 for c in col("officer_suit")[:3]])     # 1980s safari suit
SHIRT = lambda shirt: (shirt, [c * 0.15 for c in col("staff_trousers")[:3]])
figure("Officer_1", (0.2, 0.9), (0.2, 2.0), "officer", "point", outfit="male_elegantsuit01", hair="short04", targets={HEAVY: 0.3})
figure("Officer_2", (-1.95, 0.6), (-2.6, 0.6), "officer", "reach", outfit="male_casualsuit01", tint=SAFARI, hair="short01", skin_mix=0.85)
figure("Officer_3", (3.4, 1.45), (3.45, 2.45), "officer", "hold", outfit="male_elegantsuit01", hair="short03", targets={OLD: 0.4})
figure("Officer_4", (0.0, -2.3), (0.0, 0.5), "officer", "hands_front", outfit="male_casualsuit01", tint=SAFARI, hair="short02", targets={HEAVY: 0.5})
STAFF = [dict(outfit="male_casualsuit01", tint=SHIRT(col("staff_shirt")[:3]), hair="short02", skin_mix=0.7, shoes="shoes01"),
         dict(outfit="male_casualsuit03", tint=SHIRT((0.48, 0.55, 0.62)), waist_offset=-0.09, hair="short04", skin_mix=0.9, targets={OLD: 0.6}),
         dict(outfit="male_casualsuit01", tint=SHIRT((0.62, 0.6, 0.5)), hair="short01", skin_mix=0.8, shoes="shoes01"),
         dict(outfit="male_casualsuit01", tint=SHIRT(col("staff_shirt")[:3]), hair="short03", skin_mix=0.75, targets={HEAVY: 0.3}),
         dict(outfit="male_casualsuit03", tint=SHIRT((0.7, 0.68, 0.62)), waist_offset=-0.09, hair="short02", skin_mix=0.95, targets={OLD: 0.3})]
for i, y in enumerate([-1.2, -0.6, 0.0, 0.6, 1.2]):
    figure(f"Staff_{i + 1}", (1.95, y), (0.0, y), "staff", "stand", **STAFF[i])

# ------------------------------------------------------------------ plan-view markers (only rendered in the plan shot)
markers = []
LABEL_OFFSET = {"Officer_3": (0.0, -0.75)}
for idx, (root, role) in enumerate(figures, start=1):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.33, depth=0.01,
                                        location=(root.location.x, root.location.y, 0.006))
    disc = bpy.context.object; disc.data.materials.append(M["accent" if role == "officer" else "secondary"])
    txt = bpy.data.curves.new(f"Label{idx}", "FONT"); txt.body = str(idx); txt.size = 0.32
    txt.align_x, txt.align_y = "CENTER", "CENTER"; txt.materials.append(M["label"])
    t = bpy.data.objects.new(f"Label{idx}", txt); coll.objects.link(t)
    toward_centre = (Vector((0, 0.3, 0)) - Vector((root.location.x, root.location.y, 0))).normalized()
    t.location = Vector((root.location.x, root.location.y, 1.95)) + toward_centre * 0.55
    if root.name in LABEL_OFFSET:   # hand-placed where the automatic spot collides with another figure
        t.location = Vector((root.location.x + LABEL_OFFSET[root.name][0], root.location.y + LABEL_OFFSET[root.name][1], 1.95))
    t.visible_shadow = False; disc.visible_shadow = False
    markers += [disc, t]

# ------------------------------------------------------------------ cameras
def camera(name, loc, target, lens=35, ortho=None, fstop=None, focus=None):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_width = 36
    cd.clip_end = 100
    if ortho: cd.type = "ORTHO"; cd.ortho_scale = ortho
    if fstop:
        cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
        cd.dof.focus_distance = (Vector(focus) - Vector(loc)).length
    c = bpy.data.objects.new(name, cd); coll.objects.link(c); c.location = loc
    c.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return c

CAMS = {
    "wide": camera("Cam_Wide", (-3.45, -2.6, 1.5), (0.6, 1.2, 1.05), lens=26, fstop=4.0, focus=(0.2, 0.9, 1.3)),
    "plan": camera("Cam_Plan", (0, 0.1, 12), (0, 0.1, 0), ortho=8.6),
    "lineup": camera("Cam_Lineup", (-0.75, -2.0, 1.6), (1.95, 0.2, 1.35), lens=40, fstop=2.8, focus=(1.95, -1.2, 1.5)),
    "detail": camera("Cam_Detail", (-3.25, 1.55, 1.32), (-2.3, 0.45, 1.0), lens=35, fstop=2.8, focus=(-2.55, 0.62, 0.9)),
}

# ------------------------------------------------------------------ render settings
r = scene.render
r.engine = "CYCLES"; r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, PCT
c = scene.cycles
c.device = "CPU"; c.samples = SAMPLES; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.02
c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
c.max_bounces = 10; c.transmission_bounces = 10; c.transparent_max_bounces = 10; c.volume_bounces = 0
c.volume_step_rate = 4.0
c.caustics_reflective = c.caustics_refractive = False
c.sample_clamp_indirect = 10; c.blur_glossy = 0.5
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = 0.6
looks = {i.identifier for i in scene.view_settings.bl_rna.properties["look"].enum_items}
for name in ("AgX - Medium High Contrast", "Medium High Contrast"):
    if name in looks: scene.view_settings.look = name; break
r.image_settings.file_format = "PNG"

if arg("--save-blend", ""):
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(arg("--save-blend", "")))

for shot in SHOTS:
    if shot == "none": continue
    is_plan = shot == "plan"
    for o in markers: o.hide_render = not is_plan
    haze.hide_render = is_plan
    ceiling.hide_render = is_plan
    for o in bpy.data.objects:          # plan view: tube fittings would block the top-down view
        if o.name.startswith(("TubeLight", "TubeFitting", "Fan")): o.hide_render = is_plan
    scene.camera = CAMS[shot]
    r.filepath = OUT + f"{shot}.png"
    bpy.ops.render.render(write_still=True)
