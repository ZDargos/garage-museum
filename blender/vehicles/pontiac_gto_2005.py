"""2005 Pontiac GTO, from a drag-racing version: its engine, roll cage, wheelie bars, parachute, cut bumpers and big wing
are left out. It had no wheels; new five-spoke ones."""
import numpy as np
from convert import adder, brake, car_tyre, housings, load, place, rims, wheels
from meshkit import Soup

PAINT = ((0.0045, 0.0045, 0.005), 0.0, 0.25)
ALL = range(200)
KEEP = {"body": ((0, 1, 2, 3, 4, 5, 6, 7, 8, 12), "paint"), "plastic_b": ((0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 29), "tint"),
        "plastic_r": ((0,), "lens_red"), "underbody": ((0, 1, 2, 3), "dark"), "chrome": (range(7), "chrome"),
        "grilles": ((0, 1), "trim"), "foglight": (ALL, "reflector"), "glass": ((1,), "lens_clear"), "grille": (ALL, "lens_amber"),
        "badges": ((1, 2, 3, 4, 5, 6), "chrome"), "interior": (ALL, "dash"), "gauges": (ALL, "dash"), "fabric_b": ((0,), "trim"),
        "lights_glass": (ALL, "lens_clear"), "taillights": (ALL, "reflector"), "darkred": (ALL, "lens_red"),
        "signal_L": (ALL, "lens_amber"), "signal_R": (ALL, "lens_amber"), "hsignal_L": (ALL, "lens_amber"),
        "hsignal_R": (ALL, "lens_amber"), "rev": (ALL, "reflector"), "highbeam": (ALL, "reflector"), "lowbeam": (ALL, "reflector"),
        "chmsl": (ALL, "lens_red"), "brushed_chrome": ((0, 1), "steel"), "pickup_glass": (range(6), "glass")}
WB, TYRE_R = 2.789, 0.326


def build(root, mat):
    pieces = []
    for n, (s, _) in load(root, "pontiac-gto").items():
        base, _, number = n.partition("-material")
        base = base.replace("rylgto_", "")
        numbers, look = KEEP.get(base, ((), ""))
        if int(number[1:] or 0) in numbers and len(s.F):
            if n.endswith(("badges-material.001", "badges-material.006")):
                look = "paint"                                   # door handles
            if base == "grille" and s.box()[0][1] > 0:
                continue                                         # a painted-on strip across the rear bumper
            pieces.append((n, look, Soup(s.P, s.N, s.F)))
    k = place([s for _, _, s in pieces], -1.305, 1.325, 0.040, 0.0, WB)
    out, add = adder(mat)
    for n, look, s in pieces:
        add(n, look, s)
    wheels(add, (-WB / 2, WB / 2), TYRE_R, ("rubber", car_tyre(TYRE_R, 0.235, 0.229), 0.790), ("steel", brake(0.148), 0.745),
           *rims(0.231, "five", 5, 0.788))
    add("wells", "dark", housings((-WB / 2, WB / 2), 0.86, TYRE_R * 1.13, TYRE_R))
    return out
