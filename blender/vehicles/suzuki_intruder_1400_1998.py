"""1998 Suzuki Intruder 1400, from an untextured Yamaha XV1000, the same kind of narrow air-cooled V-twin cruiser:
painted black and chrome here, backrest left out."""
import numpy as np
from convert import adder, load, number_plate, place, recolour, retyred, rounder
from meshkit import Soup
from skin import bullet, dial, mirrors, worn

VIEW = (8.2, 0.60)
PAINT = ((0.006, 0.006, 0.007), 0.0, 0.25)
WB = 1.620
LOOK = {
    "paint": (34, 144, 148, 176),
    "trim": (6, 14, 20, 24, 26, 36, 38, 160, 166, 170, 214, 222),
    "saddle": (178,),
    "rubber": (106, 108, 138, 142, 208),
    "steel": (22, 58, 60, 82, 84, 124, 126),
    "alloy": (4, 8, 10, 12, 16, 18, 56, 140, 152, 158, 162, 164, 168, 224, 250),
    "lens_clear": (80,),
    "lens_amber": (74, 76),
    "lens_red": (50, 136),
}
ROUND = {144: 2, 34: 1, 176: 1, 178: 1, 78: 1, 80: 1}
SKIP = (48, 198, 200, 202, 204, 206, 110, 112, 114)              # backrest, loose balls in the headlamp


def build(root, mat):
    raw = {int(n.split("_")[1]): Soup(s.P, s.N, s.F) for n, (s, _) in load(root, "yamaha-xv1000", turn=2).items()}
    raw = {i: s for i, s in raw.items() if i not in SKIP}
    for s in raw.values():                                       # the source stands 26 mm lower at the front
        s.P[:, 2] -= np.interp(s.P[:, 1], (-0.625, 0.91), (0.054, 0.080))
    place(list(raw.values()), -0.625, 0.91, 0.0, 0.0, WB)
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    of = {i: look for look, ids in LOOK.items() for i in ids}
    out, add = adder(mat)
    add("tyres", "rubber", *retyred([raw.pop(i) for i in (138, 142)], "cruiser"))
    for i, s in raw.items():
        if i in (130, 132):                                      # square plates stood in for the mirrors
            s = s.faces(lambda c: c[:, 2] < 1.285)
        add(f"part{i}", of.get(i, "chrome"), rounder(s, ROUND.get(i, 0)))
    recolour(mat, "white", "plate", (0.72, 0.72, 0.72))
    skin = worn(out)
    for view, side in (("left", 1), ("right", -1)):
        add(f"name{side}", "white", skin.text(view, "SUZUKI", (-0.075, 0.880), 0.170, -0.32, "arialbd"))
        add(f"model{side}", "white", skin.text(view, "Intruder", (0.405, 0.545), 0.120, -0.10))
        dial(add, skin, side * 0.075 - 0.003, 1.208, 0.046, "MPH" if side > 0 else "RPM", f"dial{side}")
    mirrors(add, (0.235, -0.250, 1.270), (0.300, -0.245, 1.330), "chrome", (0.062, 0.044, 0.026), 0.006, 0.85)
    bullet(add, "signal", (0.06, 1.02, 0.690), (0.150, 1.040, 0.690))
    number_plate(add, "VS1400", (0, 1.172, 0.560), (0, 1, 0.10), (0.178, 0.102))
    return out
