"""2001 Kawasaki Ninja ZX-9R, from a 2014 Honda VFR800F of the same layout: repainted blue, Kawasaki lettering, dark screen
and wheels. The source is thinned first, see docs/ASSETS.md."""
import bpy
import numpy as np
from convert import adder, load, number_plate, picture, pixels, place, recolour, textured
from meshkit import Soup, join
from skin import Skin, Windscreen, mirrors, worn
from vehicles.kawasaki_ninja_500_2009 import GREY, SIZE, positions
from vehicles.kawasaki_zx10r_2007 import shaded_like

VIEW = (8.2, 0.60)
WB, FRONT, REAR = 1.415, -0.404, 0.3645
BLUE = (0.020, 0.120, 0.520)                                     # sRGB


def build(root, mat):
    raw = load(root, "honda-vfr800f-small")
    fine = join(*[Soup(q.P, q.N, q.F) for q, _ in load(root, "honda-vfr800f").values()])
    s = shaded_like(join(*(q for q, _ in raw.values())), fine.reshaded(40, 120))      # thinning had shattered the reflections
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
    m = WB / (REAR - FRONT)
    mx, my, mz = x * m, (y - (FRONT + REAR) / 2) * m, z * m
    knob, signal = [(mx > a) & (mx < b) & (my > c) & (my < d) & (mz > e) & (mz < f)                # a plug in the tank's side, fork lamps
                    for a, b, c, d, e, f in ((0.05, 0.22, -0.27, -0.15, 0.83, 0.94), (0.10, 0.21, -0.61, -0.52, 0.365, 0.45))]
    signal &= (r > 0.25) & (r > b * 1.4)
    body = (body | knob) & ~signal
    out = base.copy()
    warm = (r > b * 1.08) & (r - b < 0.35) & (z < 0.45) & ~body & ~tail_lamp    # bronze covers and red edges
    out[warm] = out[warm].mean(1, keepdims=True)
    out[bars & red] = 0.05
    rim = wheel & (r > b * 1.12) & (hi > 0.12)                   # bronze wheels
    out[rim] = 0.06
    out[screen] = 0.05
    out[signal] = (0.90, 0.36, 0.04)
    out[body] = BLUE
    out[body & (z * WB / (REAR - FRONT) < 0.255) & (y < 0.12)] = GREY    # black belly
    rough, metal = np.where((y < -0.38) & (z > 0.36), surf[..., 1], np.maximum(surf[..., 1], 0.38)), surf[..., 2].copy()   # headlamps stay shiny
    for where, ro, me in ((body, 0.28, 0.35), (rim, 0.35, 0.0), (screen, 0.06, 0.0)):
        rough[where], metal[where] = ro, me
    half = lambda a: a.reshape(SIZE // 2, 2, SIZE // 2, 2, 3).mean((1, 3))
    maps = picture("zx9r", half(out)), picture("zx9r_surface", half(np.dstack([np.ones_like(rough), rough, metal]))[::2, ::2], True)
    mat["fairing"], mat["bike"] = textured("fairing", *maps, coat=1.0), textured("bike", *maps)
    uv = s.U[s.F].mean(1) % 1 * SIZE
    painted = (body | tail_lamp)[uv[:, 1].astype(int) % SIZE, uv[:, 0].astype(int) % SIZE]
    place([s], FRONT, REAR, 0.0, 0.0, WB)
    s.P[:, 2] -= np.quantile(s.P[:, 2], 0.0002)
    out, add = adder(mat)
    fairing, bike = [Soup(s.P, s.N, s.F[k], s.U).compact() for k in (painted, ~painted)]
    glass = Windscreen(Skin(fairing), [(0, 0.893), (0.07, 0.903), (0.12, 0.935), (0.16, 0.985), (0.19, 1.030), (0.205, 1.055)], (-0.475, 1.165), 0.025)
    old = lambda P: np.minimum(np.maximum(glass.covers(P, 0.05), P[:, 2] - 1.050), -0.36 - P[:, 1])    # with the tourer's extra deflector
    fairing, bike = [q.clip(lambda P: -old(P)) for q in (fairing, bike)]
    add("fairing", "fairing", fairing)
    add("bike", "bike", bike)
    add("screen", "screen", glass.sheet())
    add("screenrim", "trim", glass.rim())
    recolour(mat, "white", "paint", (0.75, 0.75, 0.75))
    skin = worn(out)
    for view, side in (("left", 1), ("right", -1)):
        add(f"name{side}", "white", skin.text(view, "Kawasaki", (-0.085, 0.905), 0.230, -0.04))
        add(f"model{side}", "white", skin.text(view, "ZX-9R", (-0.430, 0.632), 0.205, 0.10))
        add(f"tail{side}", "white", skin.text(view, "Ninja", (0.455, 0.645), 0.130, 0.35))
    P = skin.at("rear", np.array([(0.0, 0.600), (0.0, 0.650)]))[0]
    lean = (P[1, 1] - P[0, 1]) / 0.050
    number_plate(add, "ZX9R", (P[0] + P[1]) / 2 + (0, 0.010, 0), (0, 1, -lean), (0.178, 0.102))
    mirrors(add, (0.185, -0.560, 1.005), (0.345, -0.500, 1.120))
    return out
