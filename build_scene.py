"""
"Little Lantern" — a 20-second original short film, built entirely in code.

Story: At dusk, a small lantern robot hops across a field to a wilted sprout.
It leans in and shines its lantern brighter. The sprout straightens, grows,
and blooms into a glowing flower that releases fireflies into the night sky.

Usage:
  python3 build_scene.py -- --out renders/ [--frames 1-480] [--samples 32] [--res 960x540]   (bpy 5.3.1 module)
  blender -b -P build_scene.py -- --out renders/ ...                                         (Blender app, 4.0+)
"""
import bpy, math, random, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv else default

OUT = os.path.abspath(arg("--out", "renders")) + "/"
FRAMES = arg("--frames", "1-480")
SAMPLES = int(arg("--samples", "32"))
RES = arg("--res", "960x540")
SAVE_BLEND = arg("--save-blend", "")

random.seed(7)
FPS = 24
END = 480

# ------------------------------------------------------------------ reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, END
scene.render.fps = FPS

# ------------------------------------------------------------------ helpers
def mat_principled(name, color, rough=0.5, metal=0.0, emit=None, emit_strength=0.0):
    m = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0, 0):   # node trees are always on from 5.0
        m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_strength
    return m

def key_emit(mat, frame, value):
    s = mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    s.default_value = value
    s.keyframe_insert("default_value", frame=frame)

def add_sphere(name, loc, scale, mat, seg=32, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
    return o

def add_cyl(name, loc, radius, depth, mat, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=radius, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
    return o

def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    scene.collection.objects.link(o)
    o.location = loc
    if parent:
        o.parent = parent
    return o

def smooth(t):  # smoothstep 0..1
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)

def interp_keys(obj, path, keys, index=-1):
    """keys: list of (frame, value). Inserts keyframes with bezier easing."""
    for f, v in keys:
        if index >= 0:
            getattr(obj, path)[index] = v
            obj.keyframe_insert(path, index=index, frame=f)
        else:
            setattr(obj, path, v)
            obj.keyframe_insert(path, frame=f)

# ------------------------------------------------------------------ world: dusk gradient + stars
world = bpy.data.worlds.new("Dusk")
scene.world = world
if bpy.app.version < (5, 0, 0):
    world.use_nodes = True
wn, wl = world.node_tree.nodes, world.node_tree.links
wn.clear()
out = wn.new("ShaderNodeOutputWorld")
bg = wn.new("ShaderNodeBackground")
tc = wn.new("ShaderNodeTexCoord")
sep = wn.new("ShaderNodeSeparateXYZ")
ramp = wn.new("ShaderNodeValToRGB")
cr = ramp.color_ramp
cr.elements[0].position, cr.elements[0].color = 0.0, (0.55, 0.22, 0.12, 1)   # warm horizon
cr.elements[1].position, cr.elements[1].color = 0.35, (0.012, 0.018, 0.06, 1) # night blue
mid = cr.elements.new(0.08); mid.color = (0.18, 0.08, 0.20, 1)                  # violet band
wl.new(tc.outputs["Generated"], sep.inputs[0])
wl.new(sep.outputs["Z"], ramp.inputs["Fac"])
# stars: voronoi on view direction, sharp threshold, fade in above horizon
vor = wn.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 260
star_ramp = wn.new("ShaderNodeValToRGB")
star_ramp.color_ramp.elements[0].position, star_ramp.color_ramp.elements[0].color = 0.0, (1, 1, 1, 1)
star_ramp.color_ramp.elements[1].position, star_ramp.color_ramp.elements[1].color = 0.035, (0, 0, 0, 1)
wl.new(tc.outputs["Generated"], vor.inputs["Vector"])
wl.new(vor.outputs["Distance"], star_ramp.inputs["Fac"])
sky_mask = wn.new("ShaderNodeMapRange")
sky_mask.inputs["From Min"].default_value, sky_mask.inputs["From Max"].default_value = 0.12, 0.35
wl.new(sep.outputs["Z"], sky_mask.inputs["Value"])
star_amt = wn.new("ShaderNodeMath"); star_amt.operation = "MULTIPLY"
wl.new(star_ramp.outputs["Color"], star_amt.inputs[0])
wl.new(sky_mask.outputs["Result"], star_amt.inputs[1])
star_scale = wn.new("ShaderNodeMath"); star_scale.operation = "MULTIPLY"; star_scale.inputs[1].default_value = 2.5
wl.new(star_amt.outputs[0], star_scale.inputs[0])
add = wn.new("ShaderNodeMix"); add.data_type = "RGBA"; add.blend_type = "ADD"
add.inputs["Factor"].default_value = 1.0
wl.new(ramp.outputs["Color"], add.inputs["A"])
wl.new(star_scale.outputs[0], add.inputs["B"])
wl.new(add.outputs["Result"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.0
wl.new(bg.outputs[0], out.inputs[0])

# low warm sun (dusk key) + cool moon fill
bpy.ops.object.light_add(type="SUN", location=(0, 0, 10), rotation=(math.radians(83), 0, math.radians(-60)))
sun = bpy.context.object; sun.data.energy = 2.6; sun.data.color = (1.0, 0.55, 0.3); sun.data.angle = math.radians(3)
bpy.ops.object.light_add(type="SUN", location=(0, 0, 10), rotation=(math.radians(40), 0, math.radians(140)))
moon = bpy.context.object; moon.data.energy = 0.7; moon.data.color = (0.5, 0.6, 1.0)
# the sun sinks during the film
sun.data.keyframe_insert("energy", frame=1)
sun.data.energy = 0.9
sun.data.keyframe_insert("energy", frame=END)

# ------------------------------------------------------------------ ground and hills
ground_mat = mat_principled("Grass", (0.06, 0.11, 0.045), rough=0.9)
gn = ground_mat.node_tree.nodes
noise = gn.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 40
bump = gn.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.4
ground_mat.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
ground_mat.node_tree.links.new(bump.outputs["Normal"], gn["Principled BSDF"].inputs["Normal"])
bpy.ops.mesh.primitive_plane_add(size=120, location=(0, 0, 0))
ground = bpy.context.object; ground.name = "Ground"; ground.data.materials.append(ground_mat)
hill_mat = mat_principled("Hill", (0.02, 0.04, 0.025), rough=0.95)
for x, y, sx, sz in [(-14, 22, 16, 5), (6, 30, 20, 7), (24, 18, 12, 4), (-30, 12, 10, 3.5)]:
    add_sphere("Hill", (x, y, -sz * 0.35), (sx, sx * 0.6, sz), hill_mat, seg=48)

# a few rocks for scale
rock_mat = mat_principled("Rock", (0.08, 0.075, 0.07), rough=0.8)
for x, y, s in [(-3.2, 1.2, 0.25), (1.6, 1.8, 0.35), (2.4, -0.9, 0.18), (-5.5, 2.5, 0.4)]:
    r = add_sphere("Rock", (x, y, s * 0.3), (s, s * 0.8, s * 0.6), rock_mat, seg=12)

# ------------------------------------------------------------------ the robot, "Pip"
body_mat = mat_principled("PipBody", (0.85, 0.82, 0.75), rough=0.35, metal=0.2)
dark_mat = mat_principled("PipDark", (0.02, 0.02, 0.025), rough=0.25)
eye_mat = mat_principled("PipEye", (0.1, 0.8, 1.0), emit=(0.2, 0.85, 1.0), emit_strength=10)
lantern_mat = mat_principled("Lantern", (1.0, 0.75, 0.3), emit=(1.0, 0.7, 0.25), emit_strength=12)

pip = empty("Pip", (-7, 0, 0))
squash = empty("PipSquash", (0, 0, 0), parent=pip)          # scale pivot at the feet
lean = empty("PipLean", (0, 0, 0.0), parent=squash)          # lean pivot at the feet
body = add_sphere("PipBodyMesh", (0, 0, 0.45), (0.38, 0.38, 0.45), body_mat, parent=lean)
visor = add_sphere("PipVisor", (0.27, 0, 0.55), (0.14, 0.26, 0.16), dark_mat, parent=lean)
eye = add_sphere("PipEyeMesh", (0.39, 0, 0.56), (0.03, 0.11, 0.09), eye_mat, seg=16, parent=lean)
for side in (-1, 1):
    add_sphere("PipFoot", (0.05, side * 0.2, 0.06), (0.14, 0.09, 0.07), dark_mat, seg=16, parent=lean)
stalk = add_cyl("PipStalk", (0, 0, 1.0), 0.015, 0.25, dark_mat, parent=lean)
bulb = add_sphere("PipLanternBulb", (0, 0, 1.17), (0.08, 0.08, 0.1), lantern_mat, seg=24, parent=lean)
bpy.ops.object.light_add(type="POINT", location=(0, 0, 1.17))
lamp = bpy.context.object; lamp.name = "PipLamp"; lamp.parent = lean
lamp.data.color = (1.0, 0.7, 0.35); lamp.data.shadow_soft_size = 0.08

# --- shot 1 (1-120): hop from x=-7 to x=-0.9, 5 hops with squash & stretch
HOP_START, HOP_END, N_HOPS = 6, 112, 5
x0, x1 = -7.0, -1.1
for f in range(1, 121):
    t = (f - HOP_START) / (HOP_END - HOP_START)
    t = max(0.0, min(1.0, t))
    x = x0 + (x1 - x0) * t
    phase = (t * N_HOPS) % 1.0 if t < 1.0 else 0.0
    z = 0.35 * math.sin(math.pi * phase) if 0 < t < 1 else 0.0
    pip.location = (x, 0, z)
    pip.keyframe_insert("location", frame=f)
    # stretch in the air, squash near contact
    if 0 < t < 1:
        near_ground = 1 - math.sin(math.pi * phase)
        sz = 1.0 + 0.12 * math.sin(math.pi * phase) - 0.18 * max(0, near_ground - 0.7) / 0.3
    else:
        sz = 1.0
    squash.scale = (1 / math.sqrt(sz), 1 / math.sqrt(sz), sz)
    squash.keyframe_insert("scale", frame=f)
# settle bounce on arrival
interp_keys(squash, "scale", [(114, (1.12, 1.12, 0.8)), (119, (0.97, 0.97, 1.05)), (124, (1, 1, 1))])

# --- shot 2 (121-264): look at the wilted sprout, dim, lean in, shine
interp_keys(lean, "rotation_euler", [
    (130, (0, 0, 0)),
    (150, (0, math.radians(8), 0)),     # looks down at sprout
    (175, (0, math.radians(8), 0)),
    (185, (0, math.radians(2), math.radians(6))),  # small sad head tilt
    (200, (0, math.radians(2), math.radians(6))),
    (222, (0, math.radians(24), 0)),    # leans in over the sprout
    (300, (0, math.radians(24), 0)),
    (322, (0, 0, 0)),                   # straightens to watch the bloom
])
# lantern: normal -> dims (sad) -> flares bright (giving its light)
for f, lamp_w, emit in [(1, 25, 12), (150, 25, 12), (180, 6, 3), (205, 6, 3),
                        (232, 140, 45), (300, 140, 45), (330, 30, 14), (480, 30, 14)]:
    lamp.data.energy = lamp_w
    lamp.data.keyframe_insert("energy", frame=f)
    key_emit(lantern_mat, f, emit)
# happy hops at the end (shot 3)
for start in (392, 418):
    interp_keys(pip, "location", [(start, (x1, 0, 0)), (start + 6, (x1, 0, 0.4)), (start + 12, (x1, 0, 0))])
    interp_keys(squash, "scale", [(start - 2, (1, 1, 1)), (start, (1.12, 1.12, 0.8)), (start + 5, (0.92, 0.92, 1.15)),
                                  (start + 12, (1.1, 1.1, 0.85)), (start + 16, (1, 1, 1))])

# ------------------------------------------------------------------ the sprout -> flower
stem_mat = mat_principled("Stem", (0.12, 0.35, 0.08), rough=0.6)
leaf_mat = mat_principled("Leaf", (0.15, 0.45, 0.1), rough=0.55)
petal_mat = mat_principled("Petal", (0.95, 0.45, 0.65), rough=0.4,
                           emit=(1.0, 0.5, 0.75), emit_strength=0)
core_mat = mat_principled("Core", (1.0, 0.85, 0.3), rough=0.4, emit=(1.0, 0.8, 0.3), emit_strength=0)

sprout = empty("Sprout", (0, 0, 0))
lower = empty("StemLower", (0, 0, 0), parent=sprout)
add_cyl("StemLowerMesh", (0, 0, 0.4), 0.03, 0.8, stem_mat, parent=lower)
for side in (-1, 1):
    lf = add_sphere("Leaf", (0, side * 0.16, 0.3), (0.05, 0.16, 0.025), leaf_mat, seg=16, parent=lower)
    lf.rotation_euler = (side * math.radians(25), 0, 0)
upper = empty("StemUpper", (0, 0, 0.8), parent=lower)
add_cyl("StemUpperMesh", (0, 0, 0.35), 0.025, 0.7, stem_mat, parent=upper)
flower = empty("Flower", (0, 0, 0.72), parent=upper)
core = add_sphere("FlowerCore", (0, 0, 0.02), (0.08, 0.08, 0.06), core_mat, seg=24, parent=flower)
petals = []
for i in range(7):
    pivot = empty(f"PetalPivot{i}", (0, 0, 0), parent=flower)
    pivot.rotation_euler = (0, 0, i * 2 * math.pi / 7)
    hinge = empty(f"PetalHinge{i}", (0.04, 0, 0), parent=pivot)
    p = add_sphere(f"Petal{i}", (0.2, 0, 0), (0.2, 0.085, 0.02), petal_mat, seg=20, parent=hinge)
    petals.append(hinge)
bpy.ops.object.light_add(type="POINT", location=(0, 0, 0.1))
flower_lamp = bpy.context.object; flower_lamp.parent = flower
flower_lamp.data.color = (1.0, 0.6, 0.8); flower_lamp.data.shadow_soft_size = 0.2

# wilted: lower stem leans, upper stem hangs down, sprout small
interp_keys(sprout, "scale", [(1, (0.65, 0.65, 0.65)), (238, (0.65, 0.65, 0.65)), (300, (1.25, 1.25, 1.25))])
interp_keys(lower, "rotation_euler", [(1, (0, math.radians(-18), 0)), (238, (0, math.radians(-18), 0)),
                                      (285, (0, math.radians(3), 0)), (300, (0, 0, 0))])
interp_keys(upper, "rotation_euler", [(1, (0, math.radians(-115), 0)), (180, (0, math.radians(-118), 0)),
                                      (244, (0, math.radians(-110), 0)), (292, (0, math.radians(6), 0)),
                                      (305, (0, 0, 0))])
# bud closed -> petals open (staggered)
for i, h in enumerate(petals):
    closed, opened = math.radians(-82), math.radians(-12)
    o = 300 + i * 4
    interp_keys(h, "rotation_euler", [(1, (0, closed, 0)), (o, (0, closed, 0)),
                                      (o + 28, (0, opened + math.radians(6), 0)), (o + 40, (0, opened, 0))])
# glow
for f, pe, ce, lw in [(1, 0, 0, 0), (305, 0, 0, 0), (345, 0.8, 5, 40), (480, 1.0, 6, 45)]:
    key_emit(petal_mat, f, pe)
    key_emit(core_mat, f, ce)
    flower_lamp.data.energy = lw
    flower_lamp.data.keyframe_insert("energy", frame=f)

# ------------------------------------------------------------------ fireflies released from the flower
fly_mat = mat_principled("Firefly", (0.9, 1.0, 0.5), emit=(0.85, 1.0, 0.45), emit_strength=40)
flower_world = Vector((0, 0, 0.72 + 0.7 + 0.8)) * 1.25  # flower top at full size
for n in range(28):
    f0 = 340 + n * 3 + random.randint(0, 4)
    ang = random.uniform(0, 2 * math.pi)
    spin = random.choice((-1, 1)) * random.uniform(0.8, 1.6)
    rise = random.uniform(0.022, 0.04)
    rad = random.uniform(0.6, 2.2)
    fly = add_sphere(f"Firefly{n}", tuple(flower_world), (0.025, 0.025, 0.025), fly_mat, seg=8)
    fly.scale = (0, 0, 0)
    fly.keyframe_insert("scale", frame=1)
    fly.keyframe_insert("scale", frame=f0)
    for f in range(f0, END + 1, 2):
        age = f - f0
        r = rad * smooth(age / 60)
        a = ang + spin * age / 24
        fly.location = (flower_world.x + r * math.cos(a), flower_world.y + r * math.sin(a),
                        flower_world.z + rise * age + 0.08 * math.sin(age / 5 + n))
        fly.keyframe_insert("location", frame=f)
        s = 1.0 if age > 4 else age / 4
        flick = 0.75 + 0.25 * math.sin(age * 0.9 + n)
        fly.scale = (0.025 * s * flick,) * 3
        fly.keyframe_insert("scale", frame=f)

# ------------------------------------------------------------------ cameras (cut via timeline markers)
def camera(name, lens, target_keys, loc_keys, dof_obj=None, fstop=2.8):
    tgt = empty(name + "Target")
    interp_keys(tgt, "location", target_keys)
    cd = bpy.data.cameras.new(name); cd.lens = lens
    cd.sensor_width = 36
    if dof_obj is not None:
        cd.dof.use_dof = True; cd.dof.focus_object = dof_obj; cd.dof.aperture_fstop = fstop
    cam = bpy.data.objects.new(name, cd); scene.collection.objects.link(cam)
    interp_keys(cam, "location", loc_keys)
    c = cam.constraints.new("TRACK_TO"); c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    return cam, tgt

# Shot 1 — wide, slow dolly following Pip across the field
cam1, _ = camera("Cam1_Wide", 32,
                 [(1, (-5.5, 0, 0.6)), (120, (-0.6, 0, 0.5))],
                 [(1, (-2.5, -9.5, 1.8)), (120, (1.8, -8.0, 1.5))])
# Shot 2 — low close-up, focus on the sprout
cam2, t2 = camera("Cam2_Close", 55,
                  [(121, (-0.55, 0, 0.6)), (264, (-0.45, 0, 0.6))],
                  [(121, (0.2, -4.6, 0.55)), (264, (0.0, -4.0, 0.6))], fstop=2.8)
cam2.data.dof.use_dof = True; cam2.data.dof.focus_object = t2; cam2.data.dof.aperture_fstop = 2.8
# Shot 3 — bloom, then crane up into the starry sky with the fireflies
cam3, _ = camera("Cam3_Crane", 35,
                 [(265, (-0.4, 0, 0.9)), (330, (-0.4, 0, 1.2)), (400, (-0.3, 0, 1.6)), (480, (0, 1.5, 4.2))],
                 [(265, (1.6, -4.6, 0.8)), (330, (2.0, -5.6, 1.0)), (400, (2.2, -6.2, 1.2)), (480, (3.4, -9.5, 2.4))])

scene.camera = cam1
for frame, cam in [(1, cam1), (121, cam2), (265, cam3)]:
    m = scene.timeline_markers.new(cam.name, frame=frame)
    m.camera = cam

# ------------------------------------------------------------------ render settings
w, h = (int(v) for v in RES.split("x"))
r = scene.render
r.engine = "CYCLES"
r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
scene.cycles.device = "CPU"
scene.cycles.samples = SAMPLES
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.03
# Official builds (4.x/5.x from blender.org or PyPI bpy) ship OpenImageDenoise;
# Ubuntu's apt package does not, so fall back to no denoiser there.
try:
    import _cycles
    HAS_OIDN = bool(getattr(_cycles, "with_openimagedenoise", False))
except ImportError:
    HAS_OIDN = False
scene.cycles.use_denoising = HAS_OIDN
if HAS_OIDN:
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.max_bounces = 4
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 2
scene.cycles.transmission_bounces = 2
scene.cycles.blur_glossy = 1.0
scene.cycles.sample_clamp_indirect = 5.0
r.use_motion_blur = True
r.motion_blur_shutter = 0.4
scene.view_settings.view_transform = "AgX"
looks = {i.identifier for i in scene.view_settings.bl_rna.properties["look"].enum_items}
for name in ("AgX - Medium High Contrast", "Medium High Contrast"):
    if name in looks:
        scene.view_settings.look = name
        break
r.image_settings.file_format = "PNG"
r.filepath = OUT + "frame_"
r.use_overwrite = False       # makes the render resumable
r.use_placeholder = True

if SAVE_BLEND:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(SAVE_BLEND))

# ------------------------------------------------------------------ render requested frames
frames = []
for part in ([] if FRAMES == "none" else FRAMES.split(",")):
    if "-" in part:
        a, b = part.split("-"); frames += list(range(int(a), int(b) + 1))
    else:
        frames.append(int(part))
if FRAMES != "none":
    if frames == list(range(frames[0], frames[-1] + 1)):
        scene.frame_start, scene.frame_end = frames[0], frames[-1]
        bpy.ops.render.render(animation=True)
    else:
        for f in frames:
            scene.frame_set(f)
            r.filepath = OUT + f"frame_{f:04d}"
            bpy.ops.render.render(write_still=True)
