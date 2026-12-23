"""2017 Kawasaki Ninja 300, from a 2017 Yamaha YZF-R3, the same class of small twin with a full fairing: repainted green and
black, lettering changed. The fairing's shape is still the Yamaha's."""
import numpy as np
from mathutils.bvhtree import BVHTree
from convert import adder, decal, dressed, recolour, stand
from meshkit import join

VIEW = (8.2, 0.60)
PAINT = ((0.045, 0.46, 0.010), 0.0, 0.28)
LOOK = {"plastico_negro.001": "paint", "plastico_negro": "trim", "ALUMINIO_negro": "trim", "aluminio_blanco": "steel", "metal_azul": "trim",
        "caucho_brillante": "saddle", "plastico_blanco": "steel", "luces_rojas": "lens_red", "vidrio": "lens_clear"}
NAMES = {"carenaje_1": "black", "neumatico delantero.007": None, "neumatico delantero.004": "reflector", "neumatico delantero.005": "screen"}


def build(root, mat):
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    recolour(mat, "black", "paint", (0.008, 0.008, 0.009))
    pieces = []
    for kind, s, n in dressed(root, "yamaha-r3", mat, LOOK, NAMES, turn=2):
        if n == "simetrico_0":                                     # the tyres share a mesh with the grips
            tall = s.box()[1][2] - s.box()[0][2]
            for i, p in enumerate(s.parts()):
                pieces.append(["rubber" if p.box()[1][2] - p.box()[0][2] > tall * 0.4 else kind, p, n + str(i)])
        else:
            pieces.append([kind, s, n])
    stand(pieces, 1.405, "sport")
    out, add = adder(mat)
    for kind, s, n in pieces:
        if n == "simetrico_3":                                     # number plate
            s = s.faces(lambda c: (c[:, 1] < 0.93) | (c[:, 2] > 0.76) | (np.abs(c[:, 0]) > 0.11))
        add(n, kind, s)
    body = join(*[s for k, s, _ in pieces if k == "paint"])
    tree = BVHTree.FromPolygons(body.P.tolist(), body.F.tolist())
    for side in (1, -1):
        add(f"name{side}", "black", decal("Kawasaki", -0.05, 0.90, 0.19, 0.0, tree, side))
        add(f"model{side}", "black", decal("Ninja", -0.35, 0.615, 0.15, 0.10, tree, side))
    return out
