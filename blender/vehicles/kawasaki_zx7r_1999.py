"""1999 Kawasaki Ninja ZX-7R, from a Honda VFR400R: another twin-lamp race replica with an aluminium twin-spar frame.
Repainted green with Kawasaki lettering, black wheels, silencer moved to the right."""
import numpy as np
from mathutils.bvhtree import BVHTree
from convert import adder, decal, load, place, recolour, retyred, rounder
from meshkit import Soup, sweep

VIEW = (8.2, 0.60)
PAINT = ((0.030, 0.42, 0.012), 0.0, 0.28)
WB = 1.435
LOOK = {"old_rusted_metal_": "steel", "old_rusted_metal": "steel", "rough_matel": "trim", "Material.018": "steel", "Material.019": "alloy",
        "Material.020": "trim", "Material.023": "dark", "Material.024": "steel", "Material.015": "reflector", "Material.016": "reflector",
        "Material.017": "dash", "Material.025": "reflector", "rubbers": "rubber", "black_paint": "trim", "white_paint": "trim",
        "glass": "lens_clear", "mirror": "chrome"}
SPECIAL = {34: "saddle", 56: "alloy", 78: "reflector", 82: "screen", 85: "lens_amber", 87: "lens_amber", 89: "lens_amber", 91: "lens_amber", 95: "lens_red", 96: "lens_red"}
PANELS = (26, 47, 81)                                            # front mudguard, tank with tail, fairing
CHAIN = (7, 8)                                                   # it hung loose; a new one is made below
PIPES = (56, 74)                                                 # silencer and its link pipe


def build(root, mat):
    raw = {int(n.split("_")[1]): (Soup(s.P, s.N, s.F), m.name) for n, (s, m) in load(root, "honda-vfr400", turn=2).items()}
    place([s for s, _ in raw.values()], -0.865, 0.84, -0.671, 0.0, WB)
    recolour(mat, "white", "paint", (0.75, 0.75, 0.75))
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    recolour(mat, "black", "paint", (0.008, 0.008, 0.009))
    out, add = adder(mat)
    tyres = []
    for i, (s, m) in raw.items():
        if i in PANELS or i in CHAIN:
            continue
        base = m if m in LOOK else m.rsplit(".", 1)[0]
        if i not in SPECIAL and LOOK[base] == "rubber" and s.P[:, 2].min() < 0.05:   # the rest are hoses
            tyres.append(s)
            continue
        add(f"part{i}", SPECIAL.get(i) or LOOK[base], s.mirrored() if i in PIPES else s)
    add("tyres", "rubber", *retyred(tyres, "sport"))
    lo, hi = raw[114][0].box()                                   # rear sprocket
    (x, y1, z1), r1 = (lo + hi) / 2, (hi[1] - lo[1]) / 2
    y0, z0, r0 = 0.16, z1 + 0.03, 0.040                          # front sprocket, behind the frame
    a = np.linspace(-np.pi / 2, np.pi / 2, 24)
    loop = np.concatenate([np.stack([0 * a + x, y1 + r1 * np.cos(a), z1 + r1 * np.sin(a)], 1),
                           np.stack([0 * a + x, y0 - r0 * np.cos(a), z0 - r0 * np.sin(a)], 1)])
    add("chain", "steel", sweep(np.concatenate([loop, loop[:1]]), np.array([(-0.007, -0.006), (0.007, -0.006), (0.007, 0.006), (-0.007, 0.006)]), up=(1, 0, 0)))
    add("mudguard", "paint", rounder(raw[26][0]))
    add("tail", "paint", rounder(raw[47][0]))
    fairing = rounder(raw[81][0])
    line = lambda P: P[:, 2] - 0.30 - 0.42 * (P[:, 1] + 0.30)    # a white and black flash climbing to the rear
    add("fairing", "paint", fairing.clip(lambda P: line(P) - 0.055))
    add("flash", "white", fairing.clip(lambda P: np.minimum(line(P), 0.055 - line(P))))
    add("belly", "black", fairing.clip(lambda P: -line(P)))
    tree = {i: BVHTree.FromPolygons(raw[i][0].P.tolist(), raw[i][0].F.tolist()) for i in (47, 81)}
    for side in (1, -1):
        add(f"name{side}", "white", decal("Kawasaki", -0.05, 0.80, 0.24, 0.0, tree[47], side))
        add(f"model{side}", "black", decal("Ninja", -0.27, 0.475, 0.20, 0.20, tree[81], side))
        add(f"tail{side}", "black", decal("ZX-7R", 0.375, 0.660, 0.13, 0.28, tree[47], side))
    return out
