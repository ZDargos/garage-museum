"""2001 Dodge Ram 1500 Quad Cab long bed, from a model of the Club Cab short bed: the bed and wheelbase are stretched by 16 in,
the bull bar, roll bar and side steps are left out, and rear door seams are added. The file also hides a small Audi, skipped."""
import numpy as np
from mathutils.bvhtree import BVHTree
from convert import adder, load, place
from meshkit import Soup, join, resample, sweep

PAINT = ((0.70, 0.70, 0.69), 0.0, 0.30)
LOOK = {"interior": "interior", "black_plastic": "trim", "black_plastic1": "trim", "EVM_chrome_headl": "chrome", "Tires": "rubber",
        "Base": "paint", "chrome1": "chrome", "pure_black": "dark", "hl_lamps": "reflector", "plexiglass": "lens_clear",
        "taillight_red_pl": "lens_red", "grey_plastic": "trim", "mirror": "chrome", "hl_blinkers": "lens_amber", "Glass": "glass"}
WHEELS, HANDLES = (15, 24, 45, 135), (72, 75, 78)
SKIP = (84, 192, 198)                                            # bull bar, roll bar, side steps
K = 0.00035                                                      # metres per source unit
STRETCH = 0.406                                                  # 154.7 in wheelbase instead of 138.7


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
        look = LOOK[m]
        if i in WHEELS:
            look = "alloy"
        add(f"{m}{i}", look, s)
    skin = join(*(s for s, m in raw.values() if m == "Base"))
    tree = BVHTree.FromPolygons(skin.P.tolist(), skin.F.tolist())
    side = lambda a: tree.ray_cast((2, a, 3240 * K), (-1, 0, 0))[0][0]
    front = y(-1000) - STRETCH / 2
    move = side(front + 1400 * K) - side(front)
    for i in HANDLES:                                            # the rear doors get the same handles
        s, m = raw[i]
        add(f"rear_handle{i}", LOOK[m], Soup(s.P + np.stack([np.sign(s.P[:, 0]) * move, 0 * s.P[:, 0] + 1400 * K, 0 * s.P[:, 0]], 1), s.N, s.F))
    z0, z1, y1 = 1560 * K, 3640 * K, y(1240) - STRETCH / 2
    path = resample(np.array([(y1, z1), (y1, z0 + 0.12), (y1 - 0.05, z0), (y(-120) - STRETCH / 2, z0)]), 0.02)
    for sx in (1, -1):
        hit = [tree.ray_cast((sx * 2, a, b), (-sx, 0, 0))[0] for a, b in path]
        line = np.array([h for h in hit if h and abs(h[0]) > 0.7])
        add(f"seam{sx}", "dark", sweep(line + (sx * 0.0005, 0, 0), np.array([(0.0025, 0.003), (0.0025, -0.003), (-0.0025, -0.003), (-0.0025, 0.003)]), up=(sx, 0, 0)))
    return out
