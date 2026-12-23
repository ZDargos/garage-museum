"""Home-screen icons, rendered from the vehicle saved by `vehicle.py -- ... preview`.

  blender -b --factory-startup blender/out/mitsubishi-3000gt-vr4-1991.blend --python-exit-code 1 --python blender/icons.py
"""
import bpy, math, os
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLIC = os.path.join(os.path.dirname(HERE), "app", "public")
YAW, PITCH = 0.40, 0.10
WIDTH, MIDDLE = 0.86, 0.485                                      # share of the icon the vehicle spans; height of its centre

sc = bpy.context.scene
for o in list(sc.objects):
    if o.name.startswith("Plane"):
        bpy.data.objects.remove(o)
P = np.concatenate([np.array([o.matrix_world @ v.co for v in o.data.vertices]) for o in sc.objects if o.type == "MESH"])
bpy.ops.mesh.primitive_plane_add(size=30)
bpy.context.object.is_shadow_catcher = True

d = Vector((math.sin(YAW) * math.cos(PITCH), -math.cos(YAW) * math.cos(PITCH), math.sin(PITCH)))
cam = sc.camera
cam.location, cam.rotation_euler = Vector((0, 0, 0.62)) + d * 16, (-d).to_track_quat("-Z", "Y").to_euler()
bpy.context.view_layer.update()
q = np.c_[P, np.ones(len(P))] @ np.array(cam.matrix_world.inverted()).T
x, y = q[:, 0] / -q[:, 2], q[:, 1] / -q[:, 2]
zoom = WIDTH / np.ptp(x)
cam.data.lens = zoom * cam.data.sensor_width
cam.data.shift_x = (x.min() + x.max()) / 2 * zoom
cam.data.shift_y = (y.min() + y.max()) / 2 * zoom + 0.5 - MIDDLE

sc.cycles.samples = 256
sc.render.film_transparent = True
sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
sc.view_settings.view_transform, sc.view_settings.exposure = "Standard", -0.55     # AgX turns the red pink

for name, size in (("icon-512", 512), ("icon-192", 192), ("apple-touch-icon", 180)):
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.filepath = os.path.join(HERE, "out", "icon.png")
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath, check_existing=False)
    car = np.array(im.pixels[:]).reshape(size, size, 4)
    v, u = np.meshgrid(np.linspace(0, 1, size), np.linspace(0, 1, size), indexing="ij")
    glow = np.exp(-(((u - 0.5) / 0.46) ** 2 + ((v - 0.56) / 0.36) ** 2))[..., None]
    bg = np.array([0.070, 0.074, 0.080]) + glow * np.array([0.275, 0.285, 0.300])
    a = car[..., 3:]
    grey = car[..., :3].mean(2, keepdims=True)
    car[..., :3] = np.clip(grey + (car[..., :3] - grey) * 1.28, 0, 1)     # stronger colour, for the small sizes
    flat = np.dstack([car[..., :3] * a + bg * (1 - a), np.ones((size, size))])
    out = bpy.data.images.new(name, size, size)
    out.pixels = flat.astype(np.float32).ravel()
    out.filepath_raw, out.file_format = os.path.join(PUBLIC, name + ".png"), "PNG"
    out.save()
print("ICONS done")
