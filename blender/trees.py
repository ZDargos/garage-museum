"""Photographs a Poly Haven tree from the side, once in its own colours and once as directions (normals), for the race track's tree cards.

blender -b --factory-startup --python blender/trees.py -- <tree folder in assets/original/track>
Writes blender/out/trees/<name>_<n>_{colour,normal}.png and <name>.json with the size of each picture in metres.
"""
import bpy, json, os, sys
import numpy as np

NAME = sys.argv[sys.argv.index("--") + 1]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "blender", "out", "trees")
os.makedirs(OUT, exist_ok=True)
CELL = (512, 640)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "assets", "original", "track", NAME, NAME + ".gltf"))
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == "OPTIX"
scene.cycles.device = "GPU"
scene.cycles.samples = 64
scene.cycles.use_denoising = False
scene.cycles.transparent_max_bounces = 64
scene.render.film_transparent = True
scene.render.resolution_x, scene.render.resolution_y = CELL
scene.view_settings.view_transform = "Raw"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "8"
scene.world = bpy.data.worlds.new("none")

outputs = []
for m in bpy.data.materials:
    if not m.node_tree:
        continue
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if not bsdf or not out:
        continue
    glow, clear, mix = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeBsdfTransparent"), nt.nodes.new("ShaderNodeMixShader")
    gamma = nt.nodes.new("ShaderNodeGamma")                      # Raw output, so the colours are encoded here
    gamma.inputs[1].default_value = 1 / 2.2
    colour = bsdf.inputs["Base Color"]
    if colour.links:
        nt.links.new(colour.links[0].from_socket, gamma.inputs[0])
    else:
        gamma.inputs[0].default_value = colour.default_value
    geo, turn, half = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeVectorMath")
    turn.operation = half.operation = "MULTIPLY_ADD"
    turn.inputs[1].default_value, turn.inputs[2].default_value = (0.5, -0.5, 0.5), (0.5, 0.5, 0.5)      # right, towards the camera, up
    nt.links.new(geo.outputs["Normal"], turn.inputs[0])
    alpha = bsdf.inputs["Alpha"]
    if alpha.links:
        nt.links.new(alpha.links[0].from_socket, mix.inputs[0])
    else:
        mix.inputs[0].default_value = alpha.default_value
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(glow.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    outputs.append((nt, glow, gamma, turn))

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.type = "ORTHO"
cam.data.clip_end = 500
cam.rotation_euler = (np.pi / 2, 0, 0)
scene.collection.objects.link(cam)
scene.camera = cam

trees = [o for o in scene.objects if o.type == "MESH"]
for o in trees:
    print("TREE", o.name, len(o.data.polygons), [round(v, 1) for v in o.dimensions])
sizes = []
for k, o in enumerate(trees):
    for t in trees:
        t.hide_render = t is not o
    pts = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", pts)
    world = np.array(o.matrix_world)
    pts = pts.reshape(-1, 3)[::7] @ world[:3, :3].T + world[:3, 3]
    lo, hi = pts.min(0), pts.max(0)
    height = float(max(hi[2] - max(lo[2], 0), (hi[0] - lo[0]) * CELL[1] / CELL[0])) * 1.02
    cam.data.ortho_scale = height
    cam.location = ((lo[0] + hi[0]) / 2, lo[1] - 20, max(lo[2], 0) + height / 2)
    for kind in ("colour", "normal"):
        for nt, glow, gamma, turn in outputs:
            nt.links.new((gamma if kind == "colour" else turn).outputs[0], glow.inputs[0])
        scene.render.filepath = os.path.join(OUT, f"{NAME}_{k}_{kind}.png")
        bpy.ops.render.render(write_still=True)
    sizes.append([round(height * CELL[0] / CELL[1], 2), round(height, 2)])
json.dump(sizes, open(os.path.join(OUT, NAME + ".json"), "w"))
print("DONE", NAME, sizes)
