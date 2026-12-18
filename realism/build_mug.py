"""
Realistic product shot: ceramic coffee mug on a wooden table (Blender 5.3.1, Cycles).

Each realism technique is tagged [REALISM n] so the .blend and this file can be studied:
  1 real-world scale (metres)        5 PBR textures (diffuse/roughness/normal)
  2 bevelled / rounded edges          6 HDRI lighting + one key light
  3 lathe-profile modelling           7 real camera: 85 mm, f/4, focus on subject
  4 roughness variation + clear coat  8 AgX colour, denoised path tracing

Usage:
  python3 build_mug.py -- --out mug.png [--samples 256] [--res 1920x1080] [--pct 100] [--save-blend mug.blend]
Assets (CC0, Poly Haven) are expected in ./assets next to this file.
"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(n, d): return argv[argv.index(n) + 1] if n in argv else d
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
OUT = os.path.abspath(arg("--out", "mug.png"))
SAMPLES = int(arg("--samples", "256"))
W, H = (int(v) for v in arg("--res", "1920x1080").split("x"))
PCT = int(arg("--pct", "100"))
HDRI_ROT = float(arg("--hdri-rot", "120"))
random.seed(11)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"           # [REALISM 1] everything is modelled in metres

def nodes_of(mat):
    if bpy.app.version < (5, 0, 0): mat.use_nodes = True
    return mat.node_tree.nodes, mat.node_tree.links

def link_obj(obj):
    scene.collection.objects.link(obj); return obj

# ------------------------------------------------------------------ [REALISM 6] HDRI world
world = bpy.data.worlds.new("Studio"); scene.world = world
if bpy.app.version < (5, 0, 0): world.use_nodes = True
wn, wl = world.node_tree.nodes, world.node_tree.links
wn.clear()
env = wn.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(os.path.join(ASSETS, "studio_2k.hdr"))
tc = wn.new("ShaderNodeTexCoord"); mp = wn.new("ShaderNodeMapping")
mp.inputs["Rotation"].default_value = (0, 0, math.radians(HDRI_ROT))
bg = wn.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = 0.8
out = wn.new("ShaderNodeOutputWorld")
wl.new(tc.outputs["Generated"], mp.inputs["Vector"]); wl.new(mp.outputs[0], env.inputs[0])
wl.new(env.outputs[0], bg.inputs[0]); wl.new(bg.outputs[0], out.inputs[0])

# one large soft key light from camera-left, like a softbox
key_data = bpy.data.lights.new("Softbox", "AREA"); key_data.shape = "RECTANGLE"
key_data.size, key_data.size_y, key_data.energy = 0.6, 0.4, 60
key_data.color = (1.0, 0.95, 0.88)
key = link_obj(bpy.data.objects.new("Softbox", key_data))
key.location = (-0.55, -0.35, 0.45)
key.rotation_euler = (Vector((0, 0, 0.05)) - key.location).to_track_quat("-Z", "Y").to_euler()

# ------------------------------------------------------------------ table: [REALISM 5] PBR wood
table_mat = bpy.data.materials.new("WoodTable")
n, l = nodes_of(table_mat)
bsdf = n["Principled BSDF"]
coord = n.new("ShaderNodeTexCoord"); tmap = n.new("ShaderNodeMapping")
tmap.inputs["Scale"].default_value = (0.9, 0.9, 0.9)   # one texture tile ~1.1 m
l.new(coord.outputs["Object"], tmap.inputs["Vector"])
def img(name, non_color=False):
    t = n.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(ASSETS, name))
    t.projection = "BOX"; t.projection_blend = 0.2
    if non_color: t.image.colorspace_settings.name = "Non-Color"
    l.new(tmap.outputs[0], t.inputs["Vector"]); return t
diff, rough, nor = img("wood_diff_2k.jpg"), img("wood_rough_2k.jpg", True), img("wood_nor_gl_2k.jpg", True)
l.new(diff.outputs["Color"], bsdf.inputs["Base Color"])
l.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
nmap = n.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 0.8
l.new(nor.outputs["Color"], nmap.inputs["Color"]); l.new(nmap.outputs[0], bsdf.inputs["Normal"])

bpy.ops.mesh.primitive_cube_add(size=1, location=(0.1, 0.15, -0.02))
table = bpy.context.object; table.name = "Table"
table.scale = (1.4, 0.9, 0.04)
bpy.ops.object.transform_apply(scale=True)
bev = table.modifiers.new("Bevel", "BEVEL"); bev.width = 0.004; bev.segments = 3   # [REALISM 2]
table.data.materials.append(table_mat)

# ------------------------------------------------------------------ mug: [REALISM 3] lathe profile
# (radius, height) in metres: outer wall -> rounded rim -> inner wall -> inner floor   [REALISM 1]
profile = [(0.0, 0.004), (0.028, 0.004), (0.031, 0.0005), (0.034, 0.0), (0.037, 0.002),
           (0.0395, 0.008), (0.0405, 0.030), (0.041, 0.070), (0.041, 0.092),
           (0.0408, 0.0950), (0.0398, 0.0962), (0.0386, 0.0958), (0.0378, 0.0945),   # [REALISM 2] rounded rim
           (0.0372, 0.090), (0.0362, 0.030), (0.0335, 0.0125), (0.026, 0.0090), (0.0, 0.0090)]
me = bpy.data.meshes.new("MugProfile"); bm = bmesh.new()
verts = [bm.verts.new((r, 0, z)) for r, z in profile]
for a, b in zip(verts, verts[1:]): bm.edges.new((a, b))
bm.to_mesh(me); bm.free()
mug = link_obj(bpy.data.objects.new("Mug", me))
scr = mug.modifiers.new("Lathe", "SCREW"); scr.steps = scr.render_steps = 96
scr.use_merge_vertices = True; scr.use_normal_calculate = True
sub = mug.modifiers.new("Subdiv", "SUBSURF"); sub.levels = 1; sub.render_levels = 2
for p in mug.data.polygons: p.use_smooth = True

# handle: bezier tube with an oval cross-section
cu = bpy.data.curves.new("HandleCurve", "CURVE"); cu.dimensions = "3D"
cu.bevel_depth = 0.0062; cu.bevel_resolution = 6; cu.resolution_u = 24
sp = cu.splines.new("BEZIER"); sp.bezier_points.add(2)
for bp, co, hl, hr in zip(sp.bezier_points,
        [(0.036, 0, 0.080), (0.070, 0, 0.056), (0.036, 0, 0.024)],
        [(0.030, 0, 0.081), (0.071, 0, 0.074), (0.050, 0, 0.026)],
        [(0.050, 0, 0.081), (0.071, 0, 0.040), (0.030, 0, 0.023)]):
    bp.co, bp.handle_left, bp.handle_right = co, hl, hr
handle = link_obj(bpy.data.objects.new("Handle", cu))
handle.scale = (1.0, 1.45, 1.0)          # wider than deep: a comfortable, real-looking grip
handle.parent = mug

# [REALISM 4] glazed ceramic: rough base under a glossy clear coat, with slight variation
glaze = bpy.data.materials.new("Glaze")
n, l = nodes_of(glaze); b = n["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.012, 0.055, 0.075, 1)
b.inputs["Roughness"].default_value = 0.35
b.inputs["Coat Weight"].default_value = 1.0
noise = n.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 180; noise.inputs["Detail"].default_value = 6
cr = n.new("ShaderNodeMapRange")
cr.inputs["To Min"].default_value, cr.inputs["To Max"].default_value = 0.02, 0.09   # coat roughness 0.02-0.09
l.new(noise.outputs["Fac"], cr.inputs["Value"]); l.new(cr.outputs["Result"], b.inputs["Coat Roughness"])
bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.03
l.new(noise.outputs["Fac"], bump.inputs["Height"]); l.new(bump.outputs[0], b.inputs["Coat Normal"])
mug.data.materials.append(glaze); cu.materials.append(glaze)
mug.rotation_euler = (0, 0, math.radians(-35))

# coffee: dark liquid with a lighter crema ring at the wall
coffee_mat = bpy.data.materials.new("Coffee")
n, l = nodes_of(coffee_mat); b = n["Principled BSDF"]
tco = n.new("ShaderNodeTexCoord"); vl = n.new("ShaderNodeVectorMath"); vl.operation = "LENGTH"
ramp = n.new("ShaderNodeValToRGB"); e = ramp.color_ramp.elements
e[0].position, e[0].color = 0.0, (0.012, 0.005, 0.002, 1)
e[1].position, e[1].color = 1.0, (0.20, 0.10, 0.045, 1)
mid = e.new(0.86); mid.color = (0.03, 0.013, 0.005, 1)
l.new(tco.outputs["Object"], vl.inputs[0])
scale_r = n.new("ShaderNodeMath"); scale_r.operation = "DIVIDE"; scale_r.inputs[1].default_value = 0.0368
l.new(vl.outputs["Value"], scale_r.inputs[0]); l.new(scale_r.outputs[0], ramp.inputs["Fac"])
l.new(ramp.outputs["Color"], b.inputs["Base Color"])
b.inputs["Roughness"].default_value = 0.03
bpy.ops.mesh.primitive_circle_add(vertices=96, radius=0.0369, fill_type="NGON", location=(0, 0, 0.080))
coffee = bpy.context.object; coffee.name = "Coffee"; coffee.parent = mug
coffee.data.materials.append(coffee_mat)

# coffee beans scattered on the table, each with its centre crease
bean_mat = bpy.data.materials.new("Bean")
n, l = nodes_of(bean_mat); b = n["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.045, 0.018, 0.008, 1); b.inputs["Roughness"].default_value = 0.28
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1)
bean_src = bpy.context.object; bean_src.scale = (0.0062, 0.0046, 0.0034)
bpy.ops.object.transform_apply(scale=True)
for v in bean_src.data.vertices:              # carve the crease along the top
    if v.co.z > 0:
        v.co.z -= 0.0016 * math.exp(-(v.co.y / 0.0007) ** 2)
for p in bean_src.data.polygons: p.use_smooth = True
bean_src.data.materials.append(bean_mat)
spots = [(0.085, -0.055), (0.11, -0.03), (0.07, -0.09), (-0.075, -0.06), (0.13, 0.02), (0.1, -0.075),
         (-0.06, -0.10), (0.15, -0.06), (-0.10, 0.03), (0.045, -0.115)]
for i, (x, y) in enumerate(spots):
    bn = bean_src.copy(); bn.data = bean_src.data; link_obj(bn)
    flip = random.random() < 0.3
    bn.location = (x + random.uniform(-0.006, 0.006), y + random.uniform(-0.006, 0.006), 0.0034 if not flip else 0.0030)
    bn.rotation_euler = (math.pi if flip else 0, random.uniform(-0.1, 0.1), random.uniform(0, math.pi))
bpy.data.objects.remove(bean_src)

# ------------------------------------------------------------------ [REALISM 7] camera
cam_data = bpy.data.cameras.new("Camera"); cam_data.lens = 85; cam_data.sensor_width = 36
cam = link_obj(bpy.data.objects.new("Camera", cam_data))
cam.location = (0.21, -0.66, 0.29)
target = Vector((0.05, -0.01, 0.05))         # subject sits on the left third
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_data.dof.use_dof = True; cam_data.dof.aperture_fstop = 4.0
cam_data.dof.focus_distance = (Vector((0, -0.03, 0.06)) - cam.location).length
scene.camera = cam

# ------------------------------------------------------------------ [REALISM 8] render
r = scene.render
r.engine = "CYCLES"; r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, PCT
c = scene.cycles
c.device = "CPU"; c.samples = SAMPLES; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.01
c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
c.max_bounces = 8; c.caustics_reflective = False; c.caustics_refractive = False
c.sample_clamp_indirect = 10
scene.view_settings.view_transform = "AgX"
looks = {i.identifier for i in scene.view_settings.bl_rna.properties["look"].enum_items}
for name in ("AgX - Medium High Contrast", "Medium High Contrast"):
    if name in looks: scene.view_settings.look = name; break
r.image_settings.file_format = "PNG"; r.filepath = OUT

if arg("--save-blend", ""):
    bpy.ops.file.pack_all()     # embed HDRI + textures so the .blend opens on any machine
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(arg("--save-blend", "")))
if OUT and arg("--out", "") != "none":
    bpy.ops.render.render(write_still=True)
