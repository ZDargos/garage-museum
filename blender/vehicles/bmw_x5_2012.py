"""2012 BMW X5 xDrive35d, from a 2009 X5 4.8i: the same body before its small 2011 facelift."""
import numpy as np
from convert import adder, ready
from meshkit import join
from skin import bmw, worn
from moving import doors, lid

PAINT = ((0.010, 0.0105, 0.012), 0.30, 0.25)
LOOK = {"body_color": "paint", "rims": "alloy", "Chrome": "chrome", "brake_caliper": "steel", "internal": "dark", "Interior_1": "dash",
        "silver_al": "steel", "Interior_2": "headliner", "Leather_1": "seat", "Leather_2": "dash", "Leather_S": "dash", "Interior_3": "seat",
        "lamp_": "lens_clear", "lamp_glass_red": "lens_red", "tail_light": "lens_red", "glass_window": "glass", "light": "reflector",
        "light_signal": "lens_amber", "Tires": "rubber", "brake_disc": "steel", "plastic_silver": "alloy", "logo": "chrome", "Wood": "dash",
        "Carpet": "carpet", "LCD": "dash"}


def fix(kind, s):
    if kind == "paint":
        return s.reshaded(30)
    if kind == "trim":
        return s
    if kind == "alloy" and s.box()[1][2] > 1:                                  # crumbs all over the car
        s = join(*[c for c in s.parts() if len(c.F) > 8])
    # the xDrive4.8i lettering on the front doors
    return s.faces(lambda c: (np.abs(c[:, 0]) < 0.9) | (c[:, 1] < -0.92) | (c[:, 1] > -0.40) | (c[:, 2] < 0.60) | (c[:, 2] > 0.80))


def build(root, mat):
    out = ready(root, "bmw-x5", mat, LOOK, 2.933, turn=1, fix=fix, tread="road")[0]
    more, add = adder(mat)
    skin = worn(out)
    bmw(add, skin, mat, "top", (0, -2.125), 0.040, "badge_front")
    bmw(add, skin, mat, "rear", (0, 1.143), 0.045, "badge_rear")
    for side in ("left", "right"):
        add("model" + side, "chrome", skin.text(side, "xDrive35d", (-0.70, 0.700), 0.17, font="arialbd", lift=0.003))
    skin.plate(add, "BMW X5", "rear", (0, 0.985), (0.290, 0.145))
    return out + more


def MOVES(car, mat):
    doors(car, mat, frame=0.06, cut={"Object_10": lambda P: np.where((P[:, 1] > 1.10) & (P[:, 2] > 0.75), 0.13, 0.27)}, edge_look="trim")
    lid(car, mat, "tailgate", (-0.74, 1.72, 0.835), (0.74, 2.52, 1.71), (1.68, 1.80), 1.3, (0, -1, 0),
        also=lambda p: p["o"].name in ("Object_8", "Object_22", "Object_25", "Object_57") and p["hi"][0] - p["lo"][0] > (0.03 if p["o"].name == "Object_25" and p["lo"][1] > 2.3 else 1))
