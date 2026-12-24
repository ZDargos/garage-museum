"""2006 Ducati 999 Biposto, from a Ducati SuperSport: the same red, V-twin and trellis frame. The 999's stacked headlamps,
double-sided swingarm and high exhaust are not there."""
import numpy as np
from convert import adder, dressed, recolour, stand
from skin import worn

VIEW = (8.2, 0.60)
PAINT = ((0.420, 0.004, 0.004), 0.0, 0.25)
LOOK = {"glass_clear": "lens_clear", "decals": None, "plastic": "trim", "plasticRed": "lens_red", "metal_blue": "steel", "metal_rough": "steel", "metal_frey": "steel",
        "metal_rough_plus": "steel", "metal_black": "trim", "goldChrome": "gold", "paintGoldSemi": "gold", "glass_red": "lens_red", "glass_orange": "lens_amber",
        "chrome": "alloy", "leather": "saddle", "brakes": "steel", "tire": "rubber", "paintRed": "paint", "carpaint": "paint"}


def black_wheels(add, n, kind, s):
    if n != "Object_54":                                           # wheels, front mudguard and frame
        return add(n, kind, s)
    wheel = lambda c: np.hypot(np.abs(c[:, 1]) - 0.710, c[:, 2] - 0.30) < 0.27
    add(n + "wheels", "trim", s.faces(wheel))
    add(n, kind, s.faces(lambda c: ~wheel(c)))


def build(root, mat, wheelbase=1.420, fix=black_wheels):
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    recolour(mat, "gold", "alloy", (0.55, 0.33, 0.07))
    raw = dressed(root, "ducati-supersport-thin", mat, LOOK)
    stand(raw, wheelbase)
    out, add = adder(mat)
    for kind, s, n in raw:
        fix(add, n, kind, s)
    if fix is black_wheels:
        recolour(mat, "letters", "plate", (0.42, 0.42, 0.43))
        skin = worn(out)
        for view, side in (("left", 1), ("right", -1)):
            add(f"name{side}", "letters", skin.text(view, "DUCATI", (-0.430 - side * 0.050, 0.765), 0.150, 0.0, "arialbd"))
            add(f"model{side}", "letters", skin.text(view, "999", (-0.430 + side * 0.088, 0.767), 0.085, 0.0, "arial"))
    return out
