"""1995 Mitsubishi 3000GT SL, from a second-generation 3000GT. The source lacks one wheel and has aftermarket rims,
so all four wheels come from the 1991 model."""
import bpy
import numpy as np
import mitsubishi_3000gt_1991 as first_gen
from convert import adder, housings, load, picture, pixels, place, textured
from meshkit import Soup, join

PAINT = ((0.76, 0.76, 0.74), 0.0, 0.28)
WB, AXLE_X = 2.470, 0.775
# source object number -> palette material; 3 and 7 (gauges, engine) are not used
LOOK = {2: "reflector", 4: "dash", 6: "dark", 8: "trim", 9: "trim", 11: "dash", 12: "seat", 13: "paint", 14: "paint",
        15: "paint", 16: "trim", 17: "glass", 18: "trim"}


def body(root):
    raw = {int(n.split("_")[1]): s for n, (s, _) in load(root, "mitsubishi-3000gt-1999", turn=3).items()}
    place(list(raw.values()), -30.24, -20.14, 1.30, -8.21, WB)
    return raw


def build(root, mat):
    raw = body(root)
    lamp = pixels(bpy.data.images["Image_0"])[..., :3].copy()
    mat["lamps"] = textured("lamps", picture("lamps", lamp), coat=1.0, rough=0.15)
    out, add = adder(mat)
    for i, m in LOOK.items():
        s = raw[i]
        s.U = None
        add(f"{m}_{i}", m, s)
    add("lamps", "lamps", raw[10])
    raw[5].U = None                                    # what shows through the bumper openings
    add("radiator", "dark", raw[5].faces(lambda c: c[:, 1] < -1.6))
    wheel = first_gen.one_wheel(first_gen.parts(root, mat)[3])
    for sx in (1, -1):
        for y in (-WB / 2, WB / 2):
            w = wheel if sx > 0 else wheel.mirrored()
            add(f"wheel{sx}{y:.0f}", "wheels", Soup(w.P + (sx * AXLE_X, y, first_gen.TYRE_R), w.N, w.F, w.U))
    add("wells", "dark", housings((-WB / 2, WB / 2), 0.80, 0.37, first_gen.TYRE_R))
    return out
