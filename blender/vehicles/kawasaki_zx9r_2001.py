"""2001 Kawasaki Ninja ZX-9R, from a 2014 Honda VFR800F of the same layout: repainted blue, Kawasaki lettering, dark screen
and wheels. The source is thinned first, see docs/ASSETS.md."""
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from convert import adder, decal, load, picture, pixels, place, recolour, textured
from meshkit import Soup, join
from vehicles.kawasaki_ninja_500_2009 import SIZE, positions

VIEW = (8.2, 0.60)
WB, FRONT, REAR = 1.415, -0.404, 0.3645
BLUE = (0.020, 0.120, 0.520)                                     # sRGB


def build(root, mat):
    raw = load(root, "honda-vfr800f-small")
    s = join(*(q for q, _ in raw.values()))
    img = [pixels(bpy.data.images[f"Image_{i}"])[..., :3] for i in range(3)]
    base, surf = img[0], img[1]
    P = positions(s)
    x, y, z, side = np.abs(P[..., 0]), P[..., 1], P[..., 2], np.abs(P[..., 3])
    r, g, b = base[..., 0], base[..., 1], base[..., 2]
    hi, lo = base.max(2), base.min(2)
    red = (r - g > 0.10) & (r > 0.16) & (g < 0.45 * r)
    wheel = ((np.hypot(y - FRONT, z - 0.165) < 0.125) | (np.hypot(y - REAR, z - 0.165) < 0.125)) & (x < 0.06)
    tail_lamp = red & (((y > 0.50) & (z < 0.40)) | ((y > 0.545) & (x < 0.05)))
    bars = (y > -0.265) & (y < -0.165) & (z > 0.465)
    old_name = (y > -0.36) & (y < -0.19) & (z > 0.335) & (z < 0.42) & (side > 0.35) & (x > 0.07)
    screen = (z > 0.50) & (y < -0.22) & ~red
    body = (red & ~tail_lamp & ~bars & ~wheel) | old_name
    out = base.copy()
    warm = (r > b * 1.08) & (r - b < 0.35) & (z < 0.45) & ~body & ~tail_lamp    # bronze covers and red edges
    out[warm] = out[warm].mean(1, keepdims=True)
    out[bars & red] = 0.05
    rim = wheel & (r > b * 1.12) & (hi > 0.12)                   # bronze wheels
    out[rim] = 0.06
    out[screen] = 0.05
    out[body] = BLUE
    rough, metal = np.where((y < -0.38) & (z > 0.36), surf[..., 1], np.maximum(surf[..., 1], 0.38)), surf[..., 2].copy()   # headlamps stay shiny
    for where, ro, me in ((body, 0.28, 0.35), (rim, 0.35, 0.0), (screen, 0.06, 0.0)):
        rough[where], metal[where] = ro, me
    half = lambda a: a.reshape(SIZE // 2, 2, SIZE // 2, 2, 3).mean((1, 3))
    maps = picture("zx9r", half(out)), picture("zx9r_surface", half(np.dstack([np.ones_like(rough), rough, metal]))[::2, ::2], True)
    mat["fairing"], mat["bike"] = textured("fairing", *maps, coat=1.0), textured("bike", *maps)
    uv = s.U[s.F].mean(1) % 1 * SIZE
    painted, clear = [m[uv[:, 1].astype(int) % SIZE, uv[:, 0].astype(int) % SIZE] for m in (body | tail_lamp, screen)]
    place([s], FRONT, REAR, 0.0, 0.0, WB)
    s.P[:, 2] -= np.quantile(s.P[:, 2], 0.0002)
    out, add = adder(mat)
    add("fairing", "fairing", Soup(s.P, s.N, s.F[painted], s.U).compact())
    add("bike", "bike", Soup(s.P, s.N, s.F[~painted & ~clear], s.U).compact())
    add("screen", "screen", Soup(s.P, s.N, s.F[clear]).compact())
    recolour(mat, "white", "paint", (0.75, 0.75, 0.75))
    tree = BVHTree.FromPolygons(s.P.tolist(), s.F[painted].tolist())
    for side in (1, -1):
        add(f"name{side}", "white", decal("Kawasaki", -0.36, 0.60, 0.29, 0.12, tree, side))
        add(f"model{side}", "white", decal("ZX-9R", 0.455, 0.645, 0.12, 0.35, tree, side))
    return out
