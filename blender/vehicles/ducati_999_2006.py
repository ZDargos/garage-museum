"""2006 Ducati 999 Biposto, from a Ducati SuperSport: the same red, V-twin and trellis frame. The 999's stacked headlamps,
double-sided swingarm and high exhaust are not there."""
from convert import adder, dressed, recolour, stand

VIEW = (8.2, 0.60)
PAINT = ((0.420, 0.004, 0.004), 0.0, 0.25)
LOOK = {"glass_clear": "lens_clear", "decals": None, "plastic": "trim", "plasticRed": "lens_red", "metal_blue": "steel", "metal_rough": "steel", "metal_frey": "steel",
        "metal_rough_plus": "steel", "metal_black": "trim", "goldChrome": "gold", "paintGoldSemi": "gold", "glass_red": "lens_red", "glass_orange": "lens_amber",
        "chrome": "alloy", "leather": "saddle", "brakes": "steel", "tire": "rubber", "paintRed": "paint", "carpaint": "paint"}


def build(root, mat, wheelbase=1.420, fix=lambda add, n, kind, s: add(n, kind, s)):
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    recolour(mat, "gold", "alloy", (0.55, 0.33, 0.07))
    raw = dressed(root, "ducati-supersport-thin", mat, LOOK)
    stand(raw, wheelbase)
    out, add = adder(mat)
    for kind, s, n in raw:
        fix(add, n, kind, s)
    return out
