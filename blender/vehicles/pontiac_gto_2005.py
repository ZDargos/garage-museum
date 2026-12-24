"""2005 Pontiac GTO, from a drag-racing version: its engine, roll cage, wheelie bars, parachute, cut bumpers and big wing
are left out. It had no wheels; new five-spoke ones."""
import numpy as np
from convert import adder, brake, car_tyre, housings, load, place, rims, wheels
from meshkit import Soup
from skin import bent, evened, mirrored, ring, worn
from moving import doors, floor, lid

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
            lo, hi = s.box()
            if base == "badges" and look == "chrome" and lo[1] > 2 and max(abs(lo[0]), abs(hi[0])) > 0.2:
                continue                                         # blank badges; lettering takes their place
            if base == "grille" and s.box()[0][1] > 0:
                continue                                         # a painted-on strip across the rear bumper
            pieces.append((n, look, Soup(s.P, s.N, s.F)))
    k = place([s for _, _, s in pieces], -1.305, 1.325, 0.040, 0.0, WB)
    out, add = adder(mat)
    for n, look, s in pieces:
        add(n, look, s)
    wheels(add, (-WB / 2, WB / 2), TYRE_R, ("rubber", car_tyre(TYRE_R, 0.235, 0.229), 0.790), ("steel", brake(0.148), 0.745),
           *rims(0.231, "split", 5, 0.788))
    add("wells", "dark", housings((-WB / 2, WB / 2), 0.86, TYRE_R * 1.13, TYRE_R))
    skin = worn(out)
    nostril = bent([(0.035, 0.560), (0.050, 0.523), (0.170, 0.512), (0.265, 0.522), (0.322, 0.590), (0.330, 0.640), (0.290, 0.658), (0.060, 0.658), (0.035, 0.645)], 2, True)
    for i, p in enumerate((nostril, mirrored(nostril))):
        add(f"nostril{i}", "dark", skin.patch("front", p, 0.002, 0.03, edge=False))
        add(f"mesh{i}", "steel", skin.grille("front", p, 0.0125, 0.0026, lift=0.004))
        add(f"rim{i}", "trim", skin.line("front", p, 0.007, True, 0.005))
    add("badge", "chrome", evened(skin, "front", (0.12, 0.31), (0.53, 0.65)).text("front", "GTO", (0.235, 0.552), 0.080, lift=0.010))
    add("fuel", "steel", skin.line("right", ring(1.735, 1.035, 0.072, 0.046), 0.003, True))
    skin.plate(add, "GTO 05", "rear", (0, 0.800))
    add("name", "chrome", skin.text("rear", "PONTIAC", (0.395, 0.778), 0.150, font="arialbd", lift=0.004), skin.text("rear", "6.0", (-0.395, 0.785), 0.060, lift=0.004))
    return out


def MOVES(car, mat):
    doors(car, mat, framed=False)
    floor(car, mat, -0.95, 1.20, 0.72, 0.26)
    lid(car, mat, "trunk", (-0.80, 1.72, 0.70), (0.80, 2.42, 1.24), (1.12, 1.79), 1.0, floor=0.42, never=lambda p: p["o"].name.startswith("rylgto_rev"))
