"""Home-screen icons, rendered from the vehicle saved by `vehicle.py -- ... preview`.

  blender -b --factory-startup blender/out/toyota-sequoia-2001.blend --python-exit-code 1 --python blender/icons.py
"""
import bpy, math, os
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLIC = os.path.join(os.path.dirname(HERE), "app", "public")
sc = bpy.context.scene
for o in list(sc.objects):
    if o.name.startswith("Plane"):
        bpy.data.objects.remove(o)
sc.render.film_transparent = True
sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
sc.render.resolution_x = sc.render.resolution_y = 512
sc.view_settings.exposure = 0.5
d = Vector((math.sin(0.62) * 0.99, -math.cos(0.62) * 0.99, 0.12)).normalized()
sc.camera.location = Vector((0, 0, 0.93)) + d * 13
sc.camera.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
sc.camera.data.lens = 104
tmp = os.path.join(HERE, "out", "icon.png")
sc.render.filepath = tmp
bpy.ops.render.render(write_still=True)

car = np.array(bpy.data.images.load(tmp).pixels[:]).reshape(512, 512, 4)
y = np.linspace(0, 1, 512)[:, None, None]
bg = np.array([0.055, 0.058, 0.062]) * (1 - y) + np.array([0.20, 0.21, 0.22]) * y
bg = np.broadcast_to(bg, (512, 512, 3)).copy()
bg[:150] = [0.768, 0.169, 0.125]
a = car[..., 3:]
flat = np.dstack([car[..., :3] * a + bg * (1 - a), np.ones((512, 512))])
for name, size in (("icon-512", 512), ("icon-192", 192), ("apple-touch-icon", 180)):
    im = bpy.data.images.new(name, 512, 512)
    im.pixels = flat.astype(np.float32).ravel()
    im.scale(size, size)
    im.filepath_raw, im.file_format = os.path.join(PUBLIC, name + ".png"), "PNG"
    im.save()
print("ICONS done")
