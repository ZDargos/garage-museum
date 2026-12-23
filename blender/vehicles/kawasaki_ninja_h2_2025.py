"""2025 Kawasaki Ninja H2: a stand-in built from a Ducati SuperSport, which also has a trellis frame and a single-sided
swingarm. Mirror black with a green frame; the H2's own nose, wings and supercharged engine are not there."""
import numpy as np
from mathutils.bvhtree import BVHTree
from convert import decal, recolour
from vehicles.ducati_999_2006 import VIEW, build as ducati

PAINT = ((0.022, 0.024, 0.026), 0.90, 0.12)
WB = 1.455


def build(root, mat):
    recolour(mat, "frame", "paint", (0.060, 0.42, 0.015))
    next(n for n in mat["frame"].node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Metallic"].default_value = 0.0
    recolour(mat, "letters", "plate", (0.70, 0.70, 0.70))

    def fix(add, n, kind, s):
        if n == "Object_54":                                       # wheels, front mudguard and frame
            wheel = lambda c: np.hypot(np.abs(c[:, 1]) - WB / 2, c[:, 2] - 0.30) < 0.27
            guard = lambda c: c[:, 1] < -0.36
            add(n + "wheels", "trim", s.faces(wheel))
            add(n + "guard", "paint", s.faces(lambda c: ~wheel(c) & guard(c)))
            add(n + "frame", "frame", s.faces(lambda c: ~wheel(c) & ~guard(c)))
            return
        add(n, "trim" if kind == "gold" else kind, s)
        if n == "Object_56":
            tree = BVHTree.FromPolygons(s.P.tolist(), s.F.tolist())
            for side in (1, -1):
                add(f"name{side}", "letters", decal("Kawasaki", -0.12, 0.93, 0.20, 0.0, tree, side))
                add(f"model{side}", "letters", decal("Ninja H2", -0.50, 0.79, 0.15, 0.10, tree, side))
    return ducati(root, mat, WB, fix)
