"""Turns a vehicle build script into the files the app loads.

  blender -b --factory-startup --python-exit-code 1 --python blender/vehicle.py -- <script> <app folder> [preview|export]
  e.g.  ... -- toyota_sequoia_2003 toyota-sequoia-2003 export

<script> is blender/vehicles/<script>.py with build(root, materials) -> objects: metres, Z up, ground at
z = 0, centred, front towards -Y. `preview` renders stills only. `export` bakes ambient occlusion and the
floor shadow, renders the thumbnail and writes model.glb, shadow.webp and thumb.webp.
"""
import bpy, importlib, math, os, sys
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(HERE, "vehicles")]
script, folder, mode = (sys.argv[sys.argv.index("--") + 1:] + ["preview"])[:3]
OUT, APP = os.path.join(HERE, "out"), os.path.join(ROOT, "app", "src", "vehicles", folder)
SHADOW = 8.0  # metres; must match SHADOW_SIZE in app/src/scene.ts
os.makedirs(OUT, exist_ok=True)
os.makedirs(APP, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

#        base colour (linear)      metal rough  coat alpha
LOOK = {
    "paint":     ((0.135, 0.140, 0.146), 0.80, 0.32, 1.0, 1.0),
    "trim":      ((0.007, 0.007, 0.0075), 0.0, 0.42, 0.0, 1.0),
    "dark":      ((0.006, 0.006, 0.006), 0.0, 0.85, 0.0, 1.0),
    "chrome":    ((0.72, 0.73, 0.74),    1.0, 0.07, 0.0, 1.0),
    "reflector": ((0.50, 0.51, 0.52),    1.0, 0.16, 0.0, 1.0),
    "alloy":     ((0.50, 0.51, 0.52),    1.0, 0.30, 0.0, 1.0),
    "steel":     ((0.20, 0.20, 0.20),    1.0, 0.45, 0.0, 1.0),
    "rubber":    ((0.026, 0.026, 0.027), 0.0, 0.74, 0.0, 1.0),
    "glass":     ((0.010, 0.014, 0.013), 0.0, 0.03, 0.0, 0.42),
    "privacy":   ((0.004, 0.005, 0.005), 0.0, 0.03, 0.0, 0.84),
    "tint":      ((0.006, 0.007, 0.008), 0.0, 0.03, 0.0, 1.0),   # for models without a cabin
    "screen":    ((0.010, 0.012, 0.014), 0.0, 0.03, 0.0, 0.58),   # motorcycle windscreens
    "lens_clear": ((0.30, 0.31, 0.32),   0.0, 0.03, 0.0, 0.10),
    "lens_red":  ((0.30, 0.004, 0.003),  0.0, 0.08, 1.0, 1.0),
    "lens_amber": ((0.62, 0.17, 0.01),   0.0, 0.25, 0.0, 1.0),
    "plate":     ((0.62, 0.62, 0.60),    0.0, 0.45, 0.0, 1.0),
    "seat":      ((0.13, 0.105, 0.08),   0.0, 0.75, 0.0, 1.0),
    "interior":  ((0.11, 0.09, 0.07),    0.0, 0.80, 0.0, 1.0),
    "dash":      ((0.035, 0.033, 0.031), 0.0, 0.70, 0.0, 1.0),
    "headliner": ((0.09, 0.08, 0.07),    0.0, 0.95, 0.0, 1.0),
    "carpet":    ((0.03, 0.027, 0.024),  0.0, 0.95, 0.0, 1.0),
}


def material(name, look):
    col, metal, rough, coat, alpha = look
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.03
    b.inputs["Alpha"].default_value = alpha
    m.use_backface_culling = alpha == 1
    if alpha < 1:
        m.surface_render_method = "BLENDED"
    return m


def gpu(samples):
    sc.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "GPU", samples, True


def camera(yaw, pitch, dist, lens=70, aim=0.86):
    """yaw 0 looks at the nose; positive turns towards the vehicle's left side."""
    cam = sc.camera or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    if not sc.camera:
        sc.collection.objects.link(cam)
        sc.camera = cam
    d = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    cam.location = Vector((0, 0, aim)) + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    return cam


def render(path, w, h, fmt="PNG"):
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.image_settings.file_format = fmt
    sc.render.image_settings.quality = 88
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def room_light():
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    env, bg = nt.nodes.new("ShaderNodeTexEnvironment"), next(n for n in nt.nodes if n.type == "BACKGROUND")
    env.image = bpy.data.images.load(os.path.join(ROOT, "app", "public", "showroom", "env.hdr"))
    nt.links.new(env.outputs[0], bg.inputs[0])
    return bg


from moving import split
mats = {k: material(k, v) for k, v in LOOK.items()}
recipe = importlib.import_module(script)
if hasattr(recipe, "PAINT"):  # (colour, metallic, roughness)
    b = next(n for n in mats["paint"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value, b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = (*recipe.PAINT[0], 1), *recipe.PAINT[1:]
# distance and height the preview and thumbnail cameras aim from; motorcycles need to be closer and lower
DIST, AIM = getattr(recipe, "VIEW", (14, 0.93))
obs, parts = split(recipe, recipe.build(ROOT, mats), mats)   # parts: what opens, see moving.py
tris = sum(len(o.data.polygons) for o in obs)
V = np.concatenate([np.array([v.co[:] for v in o.data.vertices]) for o in obs])
print("VEHICLE triangles", tris, "size m", (V.max(0) - V.min(0)).round(3).tolist(), "min", V.min(0).round(3).tolist())

if mode == "preview":
    room_light()
    gpu(24)
    sc.view_settings.view_transform = "AgX"
    bpy.ops.mesh.primitive_plane_add(size=30)
    bpy.context.object.data.materials.append(material("ground", ((0.12, 0.12, 0.12), 0, 0.5, 0, 1)))
    for n, y, p, d in (("front", 0.85, 0.13, 11), ("rear", 2.45, 0.16, 11), ("quarter", 1.95, 0.22, 6.5), ("nose", 0.45, 0.1, 6)):
        camera(y, p, d * DIST / 14, aim=AIM * 0.92)
        render(os.path.join(OUT, f"{folder}-{n}.png"), 1300, 620)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{folder}.blend"))
    print("PREVIEW done")
    sys.exit(0)

# --- ambient occlusion into vertex colours ---
glass = {m.name for m in mats.values() if m.surface_render_method == "BLENDED"}
solid = [o for o in obs if o.data.materials[0].name not in glass]
clear = [o for o in obs if o not in solid]
bpy.ops.object.select_all(action="DESELECT")
for o in clear:
    o.hide_render = True
gpu(64)
sc.cycles.use_denoising = False
sc.world = bpy.data.worlds.new("ao")
sc.world.light_settings.distance = 0.7
bpy.ops.mesh.primitive_plane_add(size=12)
ground = bpy.context.object
for o in solid:
    a = o.data.color_attributes.new("AO", "FLOAT_COLOR", "POINT")
    o.data.color_attributes.active_color = a
bpy.ops.object.select_all(action="DESELECT")
for o in solid:
    o.select_set(True)
bpy.context.view_layer.objects.active = solid[0]
sc.render.bake.target = "VERTEX_COLORS"


def flat_on(obs, depth=0.015):
    """Letters, seams, lamp patches: the objects that lie on a much bigger one. Their shadow would smear across its large triangles."""
    P, F, own, area = [], [], [], []
    for i, o in enumerate(obs):
        o.data.calc_loop_triangles()
        p, f = np.empty(len(o.data.vertices) * 3), np.empty(len(o.data.loop_triangles) * 3, int)
        o.data.vertices.foreach_get("co", p)
        o.data.loop_triangles.foreach_get("vertices", f)
        p, f = p.reshape(-1, 3), f.reshape(-1, 3)
        own += [i] * len(f)
        F.append(f + sum(map(len, P)))
        P.append(p)
        area.append(np.linalg.norm(np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), axis=1).sum())
    tree = BVHTree.FromPolygons(np.concatenate(P).tolist(), np.concatenate(F).tolist())
    lies = lambda i, p: any(area[own[h[2]]] > 4 * area[i] for h in tree.find_nearest_range(p, depth))
    return [o for i, o in enumerate(obs) if np.mean([lies(i, p) for p in P[i][:: max(1, len(P[i]) // 150)].tolist()]) > 0.95]


flat = flat_on(solid)
print("NOTE flat", len(flat), "of", len(solid))


def shade(without=()):
    for o in solid:
        o.hide_render = o in flat or o in without
        o.select_set(not o.hide_render)
    bpy.context.view_layer.objects.active = next(o for o in solid if not o.hide_render)
    bpy.ops.object.bake(type="AO")
    for o in solid:
        o.hide_render = o in without
        o.select_set(o in flat and o not in without)
    if bpy.context.selected_objects:
        bpy.context.view_layer.objects.active = bpy.context.selected_objects[0]
        bpy.ops.object.bake(type="AO")
    got = []
    for o in solid:
        c = np.empty(len(o.data.vertices) * 4)
        o.data.color_attributes["AO"].data.foreach_get("color", c)
        got.append(np.zeros_like(c) if o in without else c)
    for o in without:
        o.hide_render = False
    return got


closed = shade([o for o in solid if "added" in o])    # the panels moving.py adds lie so close behind the paint that they would blacken it
if parts:                                             # what is pitch dark when closed gets the shading it has when all is open
    for o in obs:
        if "swing" in o:
            p = parts[o["swing"]]
            hinge = Matrix.Translation(p["at"])
            o.matrix_world = hinge @ Matrix.Rotation(p["turn"], 4, p["axis"].upper()) @ hinge.inverted()
    for o, shut, wide in zip(solid, closed, shade()):
        t = np.clip((shut - 0.05) / 0.2, 0, 1)
        o.data.color_attributes["AO"].data.foreach_set("color", np.maximum(shut, wide + (shut - wide) * t))
    for o in obs:
        o.matrix_world = Matrix()
        o.pop("added", None)

for o in solid:                                       # grooves modelled into coarse panels would look sooty
    if hasattr(recipe, "PAINT_SHADE") and o.data.materials[0].name.startswith("paint"):
        c = np.empty(len(o.data.vertices) * 4)
        o.data.color_attributes["AO"].data.foreach_get("color", c)
        o.data.color_attributes["AO"].data.foreach_set("color", np.maximum(c, recipe.PAINT_SHADE))
    if getattr(recipe, "EVEN_SHADE", False):            # single points trapped in the folds of a scan would show as black nicks
        c, p = np.empty(len(o.data.vertices) * 4), np.empty(len(o.data.vertices) * 3)
        o.data.color_attributes["AO"].data.foreach_get("color", c)
        o.data.vertices.foreach_get("co", p)
        c = c.reshape(-1, 4)
        at, first, inv = np.unique(p.reshape(-1, 3).round(4), axis=0, return_index=True, return_inverse=True)
        tree = KDTree(len(at))
        for i, q in enumerate(at.tolist()):
            tree.insert(q, i)
        tree.balance()
        least = np.array([np.median(c[first[[i for _, i, _ in tree.find_n(q, 12)]], 0]) for q in at.tolist()])
        c[:, :3] = np.maximum(c[:, :3], least[inv.ravel()][:, None])
        o.data.color_attributes["AO"].data.foreach_set("color", c.ravel())

# --- floor shadow: how much of the ceiling's light still reaches the floor around the vehicle ---
for o in clear:
    o.hide_render = False
ground.scale = (SHADOW / 12,) * 3
bpy.ops.object.select_all(action="DESELECT")
ground.select_set(True)
bpy.context.view_layer.objects.active = ground
gm = material("ground", ((1, 1, 1), 0, 1, 0, 1))
ground.data.materials.append(gm)
img = bpy.data.images.new("shadow", 512, 512, float_buffer=True)
tex = gm.node_tree.nodes.new("ShaderNodeTexImage")
tex.image = img
gm.node_tree.nodes.active = tex
sc.world.light_settings.distance = 3.0
sc.cycles.samples = 512
sc.render.bake.target = "IMAGE_TEXTURES"
sc.render.bake.margin = 0
bpy.ops.object.bake(type="AO")
px = np.array(img.pixels[:]).reshape(512, 512, 4)[..., :3].mean(2)
edge = np.concatenate([px[0], px[-1], px[:, 0], px[:, -1]]).mean()
px = np.clip(px / edge, 0, 1)
k = np.array([1, 2, 3, 2, 1]) / 9
for ax in (0, 1):
    px = np.apply_along_axis(lambda r: np.convolve(np.pad(r, 2, "edge"), k, "valid"), ax, px)
u = np.linspace(-1, 1, 512)
fade = np.clip((1 - np.maximum(np.abs(u)[:, None], np.abs(u)[None])) / 0.12, 0, 1)
px = 1 - (1 - px) * fade
# three.js samples with x to the right and z (= -y) downwards from the first row
px = px[::-1]
flat = bpy.data.images.new("shadow8", 512, 512)
flat.colorspace_settings.name = "Non-Color"
flat.pixels = np.dstack([px[::-1]] * 3 + [np.ones_like(px)]).astype(np.float32).ravel()
sc.view_settings.view_transform = "Standard"
flat.filepath_raw, flat.file_format = os.path.join(APP, "shadow.webp"), "WEBP"
flat.save(quality=88)
bpy.data.objects.remove(ground)

# --- thumbnail ---
room_light()
gpu(96)
sc.render.film_transparent = True
sc.view_settings.view_transform = "AgX"
sc.view_settings.exposure = 0.35
sc.render.image_settings.color_mode = "RGBA"
camera(math.pi / 2, 0.05, DIST, 74, AIM)
render(os.path.join(APP, "thumb.webp"), 480, 208, "WEBP")

# --- one mesh per material (and one more where it moves), so the phone draws the vehicle in a handful of calls ---
bpy.data.objects.remove(sc.camera)
groups = {}
for o in obs:
    groups.setdefault((o.get("swing"), o.data.materials[0].name), []).append(o)
for (part, name), group in groups.items():
    bpy.ops.object.select_all(action="DESELECT")
    for o in group:
        o.select_set(True)
    bpy.context.view_layer.objects.active = group[0]
    if len(group) > 1:
        bpy.ops.object.join()
    group[0].name = f"{part}_{name}" if part else name
    if part:                                          # in the app's coordinates: Y up, the front towards Z
        p, (x, y, z) = parts[part], parts[part]["at"]
        group[0]["hinge"], group[0]["axis"], group[0]["turn"] = [x, z, -y], {"x": "x", "z": "y"}[p["axis"]], p["turn"]
bpy.ops.object.select_all(action="SELECT")
groups_left = lambda: [o for o in sc.objects if o.type == "MESH"]
raw = os.path.join(OUT, f"{folder}.glb")
bpy.ops.export_scene.gltf(filepath=raw, export_format="GLB", use_selection=True, export_yup=True, export_texcoords=any(o.data.uv_layers for o in groups_left()),
                          export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_animations=False, export_extras=bool(parts))
print("EXPORT", raw, os.path.getsize(raw) // 1024, "KB")
