"""Renders the jewellery-store scene in alternative visual styles, for picking a channel look.

  python3 style_frames.py -- --blend store.blend --style diorama|noir [--cam wide|lineup|detail] --out frame.png [--samples 64] [--pct 50]

diorama: isometric cut-away miniature: bright, clean, soft shadows, outlines, tilt-shift blur.
noir:    cinematic crime-thriller still: dark room, hard cold light through the shopfront, heavy haze.
"""
import bpy, sys, math
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
def arg(n, d=None): return argv[argv.index(n) + 1] if n in argv else d
bpy.ops.wm.open_mainfile(filepath=arg("--blend"))
scene = bpy.context.scene
STYLE = arg("--style")

def mats_of(o): return [s.material.name for s in o.material_slots if s.material]
def hide(pred):
    for o in scene.objects:
        if pred(o): o.hide_render = True

# never show plan-view markers in these frames
hide(lambda o: o.name.startswith("Label") or any(m.startswith("Marker") for m in mats_of(o)))

def flat_material(name, rgb, rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m

if STYLE == "diorama":
    # cut away the front wall, left wall, ceiling and ceiling fittings so the room reads like a doll's-house model
    hide(lambda o: o.name.startswith(("Front", "Mullion", "Ceiling", "Tube", "Fan", "WallLeft", "Haze"))
         or (o.name.startswith("Panelling") and o.location.x < -3.5))
    # clean, slightly saturated "miniature" materials (palette colours kept for clothes / velvet / gold)
    swaps = {
        "GraniteFloor": flat_material("D_Floor", (0.55, 0.53, 0.5), 0.35),
        "WallPaint": flat_material("D_Wall", (0.78, 0.72, 0.58), 0.9),
        "OakVeneer": flat_material("D_Wood", (0.45, 0.24, 0.1), 0.45),
    }
    for o in scene.objects:
        for s in o.material_slots:
            if s.material and s.material.name in swaps: s.material = swaps[s.material.name]
    # a plinth under the cut-away room
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.2)); pl = bpy.context.object
    pl.scale = (8.3, 6.3, 0.3); pl.data.materials.append(flat_material("D_Plinth", (0.08, 0.08, 0.09), 0.5))
    # light: soft sky + one sun, no ceiling lights
    for o in scene.objects:
        if o.type == "LIGHT" and o.data.type == "AREA" and o.name.startswith("Tube"): o.data.energy = 0
    sun = scene.objects["Sun"]; sun.data.energy = 3.5; sun.data.angle = math.radians(8); sun.data.color = (1, 0.96, 0.9)
    sun.rotation_euler = Vector((0.5, 0.35, -0.8)).normalized().to_track_quat("-Z", "Y").to_euler()
    w = scene.world.node_tree.nodes
    for n in list(w):
        if n.type == "TEX_ENVIRONMENT": scene.world.node_tree.nodes.remove(n)
    w["Background"].inputs["Color"].default_value = (0.55, 0.6, 0.68, 1); w["Background"].inputs["Strength"].default_value = 1.0
    # isometric-style camera with tilt-shift depth of field
    cd = bpy.data.cameras.new("Iso"); cd.lens = 70; cd.sensor_width = 36
    cam = bpy.data.objects.new("Iso", cd); scene.collection.objects.link(cam)
    target = Vector((0.3, 0.4, 0.6)); cam.location = target + Vector((-1, -1.05, 1.05)).normalized() * 17
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cd.clip_end = 100; cd.dof.use_dof = True; cd.dof.aperture_fstop = 1.2
    cd.dof.focus_distance = (target - cam.location).length
    scene.camera = cam
    # outlines
    scene.render.use_freestyle = True; scene.render.line_thickness_mode = "ABSOLUTE"; scene.render.line_thickness = 1.0
    fs = scene.view_layers[0].freestyle_settings
    ls = fs.linesets[0] if len(fs.linesets) else fs.linesets.new("Outlines")
    if ls.linestyle is None: ls.linestyle = bpy.data.linestyles.new("Outline")
    ls.linestyle.color = (0.05, 0.04, 0.04); ls.select_by_visibility = True
    scene.view_settings.exposure = 0.3

elif STYLE == "noir":
    hide(lambda o: False)
    for o in scene.objects:
        if o.type == "LIGHT" and o.data.type == "AREA": o.data.energy *= 0.12      # ceiling + case lights nearly off
    for m in bpy.data.materials:
        if m.name == "TubeLight": m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.5
    sun = scene.objects["Sun"]; sun.data.energy = 14; sun.data.color = (0.75, 0.85, 1.0); sun.data.angle = math.radians(0.4)
    sun.rotation_euler = Vector((0.55, 0.75, -0.3)).normalized().to_track_quat("-Z", "Y").to_euler()
    haze = scene.objects["Haze"].active_material.node_tree.nodes
    for n in haze:
        if n.type == "PRINCIPLED_VOLUME": n.inputs["Density"].default_value = 0.03
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.25
    scene.camera = scene.objects["Cam_" + arg("--cam", "wide").capitalize()]
    if arg("--cam", "wide") == "wide": scene.camera.data.lens = 32
    scene.view_settings.exposure = 0.4
    looks = {i.identifier for i in scene.view_settings.bl_rna.properties["look"].enum_items}
    for name in ("AgX - High Contrast", "High Contrast"):
        if name in looks: scene.view_settings.look = name; break

scene.cycles.samples = int(arg("--samples", "64"))
scene.render.resolution_percentage = int(arg("--pct", "50"))
scene.render.filepath = arg("--out")
bpy.ops.render.render(write_still=True)
