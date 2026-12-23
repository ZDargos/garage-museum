"""2003 Ford Mustang Cobra, from a low-polygon model of the 2000 Cobra R: rounded off, side pipes and race wing removed,
standard spoiler, lamps and tyres added."""
import numpy as np
from convert import adder, disc, housings, load, place, road_tyre, rounder, wheels, wing
from meshkit import Soup, join, push

PAINT = ((0.040, 0.043, 0.048), 0.75, 0.30)
WB, TYRE_R = 2.573, 0.325


def build(root, mat):
    raw = {n: Soup(s.P, s.N, s.F) for n, (s, _) in load(root, "ford-mustang-cobra-r").items()}
    a = np.arctan2(63.05, 79.0)                                  # the source stands at an angle
    R = np.array([(np.cos(a), -np.sin(a), 0), (np.sin(a), np.cos(a), 0), (0, 0, 1)])
    for s in raw.values():
        s.P, s.N = s.P @ R.T, s.N @ R.T
    place(list(raw.values()), -50.04, 51.085, -0.253, -0.71, WB)
    out, add = adder(mat)
    body = [p for p in raw["body_body_0"].parts() if not (p.box()[0][2] > 0.92 and p.box()[0][1] > 1.8)]
    add("body", "paint", rounder(join(*body), 2))
    for i, p in enumerate(raw["glass_glass_0"].parts()):
        add(f"glass{i}", "glass" if p.box()[1][2] > 0.8 else "lens_clear", rounder(p, 2))
    for i, p in enumerate(raw["plastic_plastic_lights_0"].parts()):
        lo, hi = p.box()
        x = max(abs(lo[0]), abs(hi[0]))
        look = "trim"
        if hi[1] < -1.7 and x > 0.55:                            # headlamps and fog lamps
            look = "reflector"
        elif lo[1] > 1.9 and x > 0.5:                            # three upright red segments in a dark frame
            q = rounder(p, 1)
            for j, (a, b) in enumerate(((0.462, 0.540), (0.556, 0.634), (0.650, 0.760))):
                add(f"tail{i}{j}", "lens_red", push(q.clip(lambda P: np.minimum(np.abs(P[:, 0]) - a, b - np.abs(P[:, 0]))), 0.003))
        elif lo[1] > 1.9:
            look = "lens_red"
        elif hi[2] > 1.2:
            look = "tint"                                        # window frames
        elif x > 0.85:
            look = "paint"                                       # mirror housings
        add(f"plastic{i}", look, rounder(p, 1))
    add("wipers", "trim", raw["wipers_plastic_lights_0"])
    add("inside", "dash", raw["door_interior001_void_0"])
    add("underneath", "dark", raw["bottom_bottom_0"])
    add("brakes", "steel", raw["brakes_brakes_0"])
    for i in (1, 2, 3, 4):
        add(f"rim{i}", "alloy", rounder(raw[f"wheel_0{i}_rim_0"], 1))
    add("spoiler", "paint", wing(0.62, 2.13, 1.005, 0.17, 0.90, 0.50))
    wheels(add, (-WB / 2, WB / 2), TYRE_R, ("rubber", road_tyre(TYRE_R, 0.265, 0.236), 0.736))
    add("wells", "dark", housings((-WB / 2, WB / 2), 0.84, TYRE_R * 1.12, TYRE_R))
    return out
