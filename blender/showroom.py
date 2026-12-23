"""Builds the showroom, bakes its lighting and renders the reflection map.

blender -b --factory-startup --python blender/showroom.py -- <job> [--draft]
jobs: preview | wall | floor | struct | shell | env | export
Each job is independent, so bakes can run side by side.
The car stands at the origin facing -Y (Blender) = +Z (three.js). The camera looks from -Y.
"""
import bpy, math, os, random, sys

args = sys.argv[sys.argv.index("--") + 1:]
JOB, DRAFT = args[0], "--draft" in args
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "app", "public", "showroom")
TMP = os.path.join(ROOT, "blender", "out")
os.makedirs(OUT, exist_ok=True)
os.makedirs(TMP, exist_ok=True)
random.seed(7)

W, BACK, FRONT, H = 9.5, 6.0, -10.0, 5.6  # half width, back wall y, front wall y, height

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == "OPTIX"
scene.cycles.device = "GPU"
scene.cycles.samples = 48 if DRAFT else 700
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.view_settings.view_transform = "Standard"


def mat(name, color, rough=0.8, noise=0.0, scale=6.0, bump=0.0, emit=0.0, stretch=(1, 1, 1)):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    if noise or bump:
        co = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        n1 = nt.nodes.new("ShaderNodeTexNoise")
        n1.inputs["Scale"].default_value = scale
        n1.inputs["Detail"].default_value = 12
        n1.inputs["Roughness"].default_value = 0.68
        nt.links.new(co.outputs["Object"], mp.inputs[0])
        nt.links.new(mp.outputs[0], n1.inputs["Vector"])
        r = nt.nodes.new("ShaderNodeMapRange")
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = 0.3, 0.7
        r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = 1 - noise, 1 + noise
        nt.links.new(n1.outputs[0], r.inputs["Value"])
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation = "SCALE"
        mul.inputs[0].default_value = color
        nt.links.new(r.outputs[0], mul.inputs["Scale"])
        nt.links.new(mul.outputs[0], b.inputs["Base Color"])
        if bump:
            bp = nt.nodes.new("ShaderNodeBump")
            bp.inputs["Strength"].default_value = bump
            bp.inputs["Distance"].default_value = 0.01
            nt.links.new(n1.outputs[0], bp.inputs["Height"])
            nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m


CLAD = mat("cladding", (0.50, 0.51, 0.52), 0.6, 0.06, 1.4, stretch=(1, 1, 0.25))
STEEL = mat("steel", (0.045, 0.048, 0.052), 0.5, 0.25, 5)
DOOR = mat("door", (0.60, 0.61, 0.62), 0.5, 0.05, 2.0, stretch=(0.3, 1, 1))
CONC = mat("concrete", (0.135, 0.136, 0.14), 0.55, 0.34, 0.55, 0.15)
SHELL = mat("shell", (0.16, 0.165, 0.17), 0.8, 0.08, 1.5)
CEIL = mat("ceiling", (0.05, 0.052, 0.055), 0.9)
RED = mat("red", (0.42, 0.022, 0.018), 0.4, 0.05, 3)
RUBBER = mat("rubber", (0.018, 0.018, 0.019), 0.8, 0.2, 20)
ALLOY = mat("alloy", (0.42, 0.43, 0.44), 0.35)
PAINT = mat("floorline", (0.55, 0.55, 0.54), 0.6, 0.35, 5)
groups = {"wall": [], "floor": [], "struct": [], "shell": [], "lights": []}


def add(group, ob, m):
    ob.data.materials.clear()
    ob.data.materials.append(m)
    groups[group].append(ob)
    return ob


def box(group, m, c, s, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=rot)
    ob = bpy.context.object
    ob.scale = s
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        md = ob.modifiers.new("b", "BEVEL")
        md.width, md.segments = bevel, 2
        bpy.ops.object.modifier_apply(modifier="b")
    return add(group, ob, m)


def beam(group, m, a, b, w, d):
    """Rectangular bar in the XZ plane from a to b at constant y."""
    ax, y, az = a
    bx, _, bz = b
    ln = math.hypot(bx - ax, bz - az)
    return box(group, m, ((ax + bx) / 2, y, (az + bz) / 2), (ln, d, w), (0, -math.atan2(bz - az, bx - ax), 0))


# --- back wall: horizontal cladding panels with real grooves
rows, gap = 7, 0.022
ph = H / rows
for i in range(rows):
    box("wall", CLAD, (0, BACK + 0.05, (i + 0.5) * ph), (2 * W, 0.1, ph - gap), bevel=0.008)
box("wall", STEEL, (0, BACK + 0.12, H / 2), (2 * W, 0.04, H))

# --- structure in front of the wall
cols = (-8.2, -4.4, -0.6, 5.7, 9.0)
for x in cols:
    box("struct", STEEL, (x, BACK - 0.10, H / 2), (0.05, 0.20, H), bevel=0.004)
    for dy in (0.0, -0.2):
        box("struct", STEEL, (x, BACK + dy, H / 2), (0.20, 0.018, H), bevel=0.003)
    box("struct", STEEL, (x, BACK - 0.10, 0.012), (0.34, 0.34, 0.024))
for z in (2.5,):
    box("struct", STEEL, (-4.4, BACK - 0.06, z), (7.6, 0.10, 0.12), bevel=0.004)
box("struct", STEEL, (0, BACK - 0.06, 4.9), (2 * W, 0.10, 0.12))
for a, b in ((-8.2, -4.4), (-4.4, -0.6)):
    for za, zb in ((0.15, 4.85), (4.85, 0.15)):
        beam("struct", STEEL, (a, BACK - 0.13, za), (b, BACK - 0.13, zb), 0.055, 0.05)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.16, depth=0.03, location=((a + b) / 2, BACK - 0.16, 2.5), rotation=(math.pi / 2, 0, 0))
    add("struct", bpy.context.object, STEEL)

# --- roller shutter
dx0, dx1, dz = -0.1, 5.2, 4.3
n = 34
for i in range(n):
    z = (i + 0.5) * dz / n
    box("struct", DOOR, ((dx0 + dx1) / 2, BACK - 0.05, z), (dx1 - dx0, 0.05, dz / n - 0.012), (0.10, 0, 0), bevel=0.012)
box("struct", STEEL, ((dx0 + dx1) / 2, BACK - 0.02, dz / 2), (dx1 - dx0, 0.02, dz))
for x in (dx0 - 0.08, dx1 + 0.08):
    box("struct", STEEL, (x, BACK - 0.09, dz / 2 + 0.1), (0.16, 0.18, dz + 0.2), bevel=0.006)
box("struct", STEEL, ((dx0 + dx1) / 2, BACK - 0.20, dz + 0.24), (dx1 - dx0 + 0.32, 0.42, 0.48), bevel=0.02)
box("struct", RUBBER, ((dx0 + dx1) / 2, BACK - 0.06, 0.03), (dx1 - dx0, 0.07, 0.06))
box("struct", RED, (5.45, BACK - 0.05, 1.35), (0.13, 0.09, 0.20), bevel=0.01)

# --- props: tool chest, tyre stacks
box("struct", RED, (-6.9, BACK - 0.55, 0.62), (1.55, 0.55, 0.92), bevel=0.02)
box("struct", STEEL, (-6.9, BACK - 0.55, 1.10), (1.62, 0.62, 0.05), bevel=0.01)
for r in range(5):
    for c in (-0.385, 0.385):
        z = 0.27 + r * 0.175
        box("struct", RED, (-6.9 + c, BACK - 0.835, z), (0.74, 0.03, 0.155), bevel=0.008)
        box("struct", ALLOY, (-6.9 + c, BACK - 0.862, z + 0.05), (0.60, 0.03, 0.018), bevel=0.004)
for x in (-7.5, -6.3):
    box("struct", RUBBER, (x, BACK - 0.55, 0.08), (0.08, 0.4, 0.16))
for sx, cnt in ((7.35, 4), (8.25, 3)):
    for i in range(cnt):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.29, minor_radius=0.115, major_segments=48, minor_segments=14,
                                         location=(sx + random.uniform(-0.02, 0.02), BACK - 0.6, 0.125 + i * 0.235))
        t = bpy.context.object
        t.scale.z = 1.05
        add("struct", t, RUBBER)

# --- floor with painted bay lines
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, (BACK + FRONT) / 2, 0))
f = bpy.context.object
f.scale = (2 * W, BACK - FRONT, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
add("floor", f, CONC)
nt = CONC.node_tree  # expansion joints and bay lines, drawn in the shader so the floor stays one quad
bsdf = next(k for k in nt.nodes if k.type == "BSDF_PRINCIPLED")
geo = nt.nodes.new("ShaderNodeNewGeometry")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(geo.outputs["Position"], sep.inputs[0])
src = bsdf.inputs["Base Color"].links[0].from_socket


def band(axis, center, half):
    s = nt.nodes.new("ShaderNodeMath")
    s.operation = "SUBTRACT"
    nt.links.new(sep.outputs[axis], s.inputs[0])
    s.inputs[1].default_value = center
    a = nt.nodes.new("ShaderNodeMath")
    a.operation = "ABSOLUTE"
    nt.links.new(s.outputs[0], a.inputs[0])
    l = nt.nodes.new("ShaderNodeMath")
    l.operation = "LESS_THAN"
    nt.links.new(a.outputs[0], l.inputs[0])
    l.inputs[1].default_value = half
    return l.outputs[0]


def layer(mask, color, strength):
    global src
    k = nt.nodes.new("ShaderNodeMath")
    k.operation = "MULTIPLY"
    nt.links.new(mask, k.inputs[0])
    k.inputs[1].default_value = strength
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    nt.links.new(k.outputs[0], mx.inputs[0])
    nt.links.new(src, mx.inputs[6])
    mx.inputs[7].default_value = (*color, 1)
    src = mx.outputs[2]


# fine aggregate and worn patches on top of the broad mottling
for sc, lo, hi, col, st in ((38, 0.56, 0.72, (0.05, 0.05, 0.052), 0.35), (5.5, 0.55, 0.75, (0.24, 0.24, 0.24), 0.30), (140, 0.5, 0.8, (0.3, 0.3, 0.3), 0.18)):
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value, nz.inputs["Roughness"].default_value = sc, 12, 0.75
    nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
    rg = nt.nodes.new("ShaderNodeMapRange")
    rg.inputs["From Min"].default_value, rg.inputs["From Max"].default_value = lo, hi
    nt.links.new(nz.outputs[0], rg.inputs["Value"])
    layer(rg.outputs[0], col, st)
for x in (-6.3, -2.1, 2.1, 6.3):
    layer(band("X", x, 0.006), (0.03, 0.03, 0.03), 0.8)
for y in (-6.0, -1.8, 2.4):
    layer(band("Y", y, 0.006), (0.03, 0.03, 0.03), 0.8)
nt.links.new(src, bsdf.inputs["Base Color"])

# --- side walls, front wall, ceiling
box("shell", SHELL, (-W - 0.05, (BACK + FRONT) / 2, H / 2), (0.1, BACK - FRONT, H))
box("shell", SHELL, (W + 0.05, (BACK + FRONT) / 2, H / 2), (0.1, BACK - FRONT, H))
box("shell", SHELL, (0, FRONT - 0.05, H / 2), (2 * W, 0.1, H))
box("shell", CEIL, (0, (BACK + FRONT) / 2, H + 0.05), (2 * W + 0.2, BACK - FRONT + 0.2, 0.1))
for y in (-7.5, -4.5, -1.5, 1.5, 4.5):
    box("shell", STEEL, (0, y, H - 0.16), (2 * W, 0.14, 0.32))


# --- studio lighting: long overhead softboxes shape the body highlights
def light(c, s, strength, rot=(0, 0, 0), color=(1.0, 0.985, 0.96)):
    lm = mat(f"light{len(groups['lights'])}", color, emit=strength)
    ob = box("lights", lm, c, s, rot)
    return ob


light((0, -0.6, 4.75), (2.6, 7.4, 0.05), 11.0)
light((-3.9, -0.6, 4.55), (0.42, 8.2, 0.05), 13.0, (0, 0.35, 0))
light((3.9, -0.6, 4.55), (0.42, 8.2, 0.05), 13.0, (0, -0.35, 0))
light((0, BACK - 0.75, 5.1), (17.0, 0.16, 0.05), 16.0, (0.5, 0, 0))
light((-9.1, -2.5, 2.4), (0.05, 0.35, 3.6), 7.0, color=(0.92, 0.96, 1.0))
light((9.1, -2.5, 2.4), (0.05, 0.35, 3.6), 7.0, color=(0.92, 0.96, 1.0))
light((0, -9.6, 3.1), (9.0, 0.05, 1.2), 1.6)


def join(name):
    obs = groups[name]
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.name = ob.data.name = name
    return ob


obj = {k: join(k) for k in groups}


def planar(ob, ux, uy, x0, x1, y0, y1):
    uv = ob.data.uv_layers.active or ob.data.uv_layers.new(name="UVMap")
    for l in ob.data.loops:
        v = ob.data.vertices[l.vertex_index].co
        uv.data[l.index].uv = ((v[ux] - x0) / (x1 - x0), (v[uy] - y0) / (y1 - y0))


planar(obj["wall"], 0, 2, -W, W, 0, H)
planar(obj["floor"], 0, 1, -W, W, FRONT, BACK)
for name in ("struct", "shell"):
    bpy.ops.object.select_all(action="DESELECT")
    obj[name].select_set(True)
    bpy.context.view_layer.objects.active = obj[name]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.0015)
    bpy.ops.object.mode_set(mode="OBJECT")

SIZES = {"wall": (4096, 1208), "floor": (2048, 1725), "struct": (2048, 2048), "shell": (1024, 1024)}


def bake(name):
    ob, (w, h) = obj[name], SIZES[name]
    if name == "wall":  # one quad is all the phone needs; it receives the bake of the detailed panels
        bpy.ops.mesh.primitive_plane_add(size=1, location=(0, BACK - 0.012, H / 2), rotation=(math.pi / 2, 0, 0))
        q = bpy.context.object
        q.scale = (2 * W, H, 1)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        planar(q, 0, 2, -W, W, 0, H)
        q.data.materials.append(mat("quad", (0.5, 0.5, 0.5)))
        q.visible_camera = q.visible_diffuse = q.visible_glossy = q.visible_shadow = False
        target, source = q, ob
    else:
        target, source = ob, None
    img = bpy.data.images.new(name, w, h, float_buffer=True)
    for m in target.data.materials:
        node = m.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = img
        m.node_tree.nodes.active = node
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    if source:
        source.select_set(True)
    bpy.context.view_layer.objects.active = target
    bk = scene.render.bake
    bk.use_selected_to_active = bool(source)
    bk.cage_extrusion, bk.max_ray_distance = 0.05, 0.4
    bk.margin = 4
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT", "COLOR"})
    img.filepath_raw = os.path.join(TMP, name + ".exr")
    img.file_format = "OPEN_EXR"
    img.save()
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.quality = 92
    img.save_render(os.path.join(OUT, name + ".webp"), scene=scene)
    px = img.pixels[:]
    lum = sorted(px[0::4][:: 97])
    print("BAKED", name, "median %.3f p99 %.3f max %.3f" % (lum[len(lum) // 2], lum[int(len(lum) * 0.99)], lum[-1]))


if JOB == "env":
    cam = bpy.data.objects.new("env", bpy.data.cameras.new("env"))
    scene.collection.objects.link(cam)
    cam.location, cam.rotation_euler = (0, 0, 1.1), (math.pi / 2, 0, 0)
    cam.data.type = "PANO"
    cam.data.panorama_type = "EQUIRECTANGULAR"
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = 1024, 512
    scene.render.image_settings.file_format = "HDR"
    scene.render.filepath = os.path.join(OUT, "env.hdr")
    bpy.ops.render.render(write_still=True)
elif JOB == "preview":
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    cam.location, cam.rotation_euler = (0, -8.6, 1.55), (math.radians(88), 0, 0)
    cam.data.lens = 34
    scene.camera = cam
    scene.cycles.samples = 64
    scene.render.resolution_x, scene.render.resolution_y = 1280, 590
    scene.render.filepath = os.path.join(TMP, "preview.png")
    bpy.ops.render.render(write_still=True)
elif JOB == "export":
    bpy.data.objects.remove(obj["wall"])
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, BACK - 0.012, H / 2), rotation=(math.pi / 2, 0, 0))
    q = bpy.context.object
    q.name = "wall"
    q.scale = (2 * W, H, 1)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    planar(q, 0, 2, -W, W, 0, H)
    for ob in list(scene.objects):
        ob.data.materials.clear()
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "room.glb"), export_format="GLB", export_materials="NONE", export_normals=False)
else:
    bake(JOB)
print("DONE", JOB)
