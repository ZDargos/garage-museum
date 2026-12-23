"""2012 BMW X5 xDrive35d, from a 2009 X5 4.8i: the same body before its small 2011 facelift."""
import numpy as np
from convert import ready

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
    # the xDrive4.8i lettering on the front doors
    return s.faces(lambda c: (np.abs(c[:, 0]) < 0.9) | (c[:, 1] < -0.92) | (c[:, 1] > -0.40) | (c[:, 2] < 0.60) | (c[:, 2] > 0.80))


def build(root, mat):
    return ready(root, "bmw-x5", mat, LOOK, 2.933, turn=1, fix=fix, tread="road")[0]
