"""2026 GMC Sierra 1500 Denali, from a Sierra 2500 HD Denali of the same family, scaled to the 1500's wheelbase. Number
plates, stickers and tow hitch left out."""
import numpy as np
from convert import adder, dressed, front_clear, stand

PAINT = ((0.74, 0.74, 0.73), 0.0, 0.28)
LOOK = {f"material_{k}": v for v, ks in {
    "paint": (0,), "trim": (2, 4, 3, 24, 39, 28, 33, 23, 55, 17, 32, 13, 59, 61, 25, 62, 5, 12), "dash": (22, 8, 60, 57, 65, 64, 66),
    "dark": (9, 1, 54, 51, 52), "chrome": (16, 7, 10, 14, 6, 11, 70, 21, 76, 79, 81, 82), "steel": (53, 93), "alloy": (92, 94, 95, 96), "rubber": (91,),
    "lens_red": (19, 73, 74, 80, 83), "lens_amber": (72,), "privacy": (77, 84), None: (71, 46, 26, 18, 78, 85, 86, 87, 88, 89, 90)}.items() for k in ks}


def build(root, mat):
    raw = dressed(root, "gmc-sierra-hd", mat, LOOK, dict.fromkeys(("Object_678", "Object_680", "Object_710")))
    d = np.array([6.9, 12.65]) / np.hypot(6.9, 12.65)               # the source stands at an angle
    R = np.array([(-d[1], d[0], 0), (-d[0], -d[1], 0), (0, 0, 1)])
    for _, s, _ in raw:
        s.P, s.N = s.P @ R.T, s.N @ R.T
    stand(raw, 3.745, "truck")
    out, add = adder(mat)
    for kind, s, n in raw:
        if kind == "privacy":
            front_clear(add, n, s, 0.10)
            continue
        if kind == "trim":                                          # "Denali HD" on the front doors
            s = s.faces(lambda c: (np.abs(c[:, 0]) < 0.85) | (c[:, 1] < -1.25) | (c[:, 1] > 0) | (c[:, 2] < 0.70) | (c[:, 2] > 0.92))
        add(n, kind, s.faces(lambda c: (c[:, 1] < 2.75) | (np.abs(c[:, 0]) > 0.15) | (c[:, 2] > 0.68)))      # no hitch
    return out
