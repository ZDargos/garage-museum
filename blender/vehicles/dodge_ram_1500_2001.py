"""2001 Dodge Ram 1500 Quad Cab long bed, from a model of the Club Cab short bed: the bed and wheelbase are stretched by 16 in,
the bull bar, roll bar and side steps are left out, rear door seams and five-spoke wheels are added. The file also hides a small Audi, skipped."""
import numpy as np
from mathutils.bvhtree import BVHTree
from convert import adder, brake, load, place, rims, wheels
from meshkit import Soup, join, resample, sweep
from skin import ring, worn
from moving import doors

PAINT = ((0.70, 0.70, 0.69), 0.0, 0.30)
PAINT_SHADE = 0.80                                               # its long triangles smear the shade along the bed
LOOK = {"interior": "interior", "black_plastic": "trim", "black_plastic1": "trim", "EVM_chrome_headl": "chrome", "Tires": "rubber",
        "Base": "paint", "chrome1": "chrome", "pure_black": "dark", "hl_lamps": "reflector", "plexiglass": "lens_clear",
        "taillight_red_pl": "lens_red", "grey_plastic": "trim", "mirror": "chrome", "hl_blinkers": "lens_amber", "Glass": "glass"}
WHEELS, HANDLES = (15, 24, 45, 135), (72, 75, 78)
SKIP = (84, 192, 198)                                            # bull bar, roll bar, side steps
K = 0.00035                                                      # metres per source unit
STRETCH = 0.406                                                  # 154.7 in wheelbase instead of 138.7


def cast_wheels(add, tyres, lugs):
    """New rims and brakes inside the given tyres."""
    P = np.concatenate([s.P[np.unique(s.F)] for s in tyres])
    for end in (-1, 1):
        q = P[(P[:, 1] * end > 0) & (P[:, 0] > 0)]
        lo, hi = q.min(0), q.max(0)
        x, y, z = (lo + hi) / 2
        rim = np.percentile(np.hypot(q[:, 1] - y, q[:, 2] - z), 1)
        print(f"NOTE rim {rim:.3f} x {lo[0]:.3f} {hi[0]:.3f}")
        out = hi[0] - 0.135
        wheels(add, (y,), z, *rims(rim + 0.004, "five", lugs, out), ("steel", brake(rim * 0.70), out - 0.045))


def build(root, mat):
    raw = {int(n.split("_")[1]): (Soup(s.P, s.N, s.F), m.name.split(".")[0]) for n, (s, m) in load(root, "dodge-ram-1500").items()}
    raw = {i: v for i, v in raw.items() if i < 205 and i not in SKIP}
    base = (5081 + 4990.6) * K
    place([s for s, _ in raw.values()], -5081, 4990.6, -6.4, 0.0, base)
    y = lambda v: (v + 45.2) * K                                 # source length to metres
    a, b = y(1750), y(3650)                                      # the plain part of the bed, between cab and wheel arch
    for s, _ in raw.values():
        s.P[:, 1] += STRETCH * np.clip((s.P[:, 1] - a) / (b - a), 0, 1) - STRETCH / 2
    out, add = adder(mat)
    for i, (s, m) in raw.items():
        if i not in WHEELS:
            add(f"{m}{i}", LOOK[m], s)
    cast_wheels(add, [s for s, m in raw.values() if m == "Tires"], 5)
    skin = join(*(s for s, m in raw.values() if m == "Base"))
    tree = BVHTree.FromPolygons(skin.P.tolist(), skin.F.tolist())
    side = lambda a: tree.ray_cast((2, a, 3240 * K), (-1, 0, 0))[0][0]
    front = y(-1000) - STRETCH / 2
    move = side(front + 1400 * K) - side(front)
    for i in HANDLES:                                            # the rear doors get the same handles
        s, m = raw[i]
        add(f"rear_handle{i}", LOOK[m], Soup(s.P + np.stack([np.sign(s.P[:, 0]) * move, 0 * s.P[:, 0] + 1400 * K, 0 * s.P[:, 0]], 1), s.N, s.F))
    z0, z1, y1 = 1560 * K, 3640 * K, y(1240) - STRETCH / 2
    path = [(y1, z1), (y1, z0 + 0.12), (y1 - 0.05, z0), (y(-120) - STRETCH / 2, z0)]
    skin = worn(out)
    for side in ("left", "right"):
        add("seam" + side, "dark", skin.line(side, path, 0.005, lift=0.0015))
        add("name" + side, "chrome", skin.text(side, "RAM 1500", (-0.86, 0.985), 0.30, font="arialbi", lift=0.004))
    add("fuel", "dark", skin.line("left", ring(1.455, 0.955, 0.098, 0.068), 0.004, True))
    add("dodge", "trim", skin.text("rear", "DODGE", (0.36, 0.955), 0.40, font="ariblk", lift=0.003))
    skin.plate(add, "RAM 01", "rear", (0, 0.705))
    return out


def MOVES(car, mat):
    post = [(-0.325, 0.6125), (-0.28, 0.70), (-0.2575, 0.90), (-0.2475, 1.25), (-0.2625, 1.575), (-0.2875, 1.75)]
    front = [(-1.4125, 1.2375), (-1.4625, 1.23), (-1.4925, 1.10), (-1.495, 0.90), (-1.475, 0.75), (-1.4375, 0.5875), (-0.425, 0.5825), *post, (-0.725, 1.74), (-0.875, 1.715), (-1.0875, 1.52), (-1.3125, 1.305)]
    rear = [(-0.325, 0.546), *post, (0.17, 1.738), (0.225, 1.70), (0.245, 1.60), (0.245, 0.6625), (0.20, 0.546)]
    doors(car, mat, shapes=[front, rear], cut={"interior90": 0.20})
