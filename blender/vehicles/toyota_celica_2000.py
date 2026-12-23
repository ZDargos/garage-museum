"""2000 Toyota Celica GT-S, from a model of the 2002 car (same body; the restyle came in 2003).
The source has no cabin: seats and dashboard are the Audi S5's, another two-door with four seats. New wheels."""
import numpy as np
from convert import adder, brake, cabin, cabin_floor, car_tyre, housings, lining, load, moved, place, recolour, rims, wheels
from meshkit import join

PAINT = ((0.36, 0.37, 0.38), 0.80, 0.30)
LOOK = {"CarPaint": "paint", "Headlights": "lens_clear", "TailLights": "lens_red", "Plastic": "trim", "underCar": "dark",
        "HeadlightInside": "reflector", "Rubber": "trim", "BrushedMetal": "alloy", "Glass": "glass", "Mirror": "chrome",
        "BlackGlass": "tint", "WheelMat": "alloy"}
WB, TYRE_R = 2.601, 0.318


def build(root, mat):
    raw = [(s, m.name) for s, m in load(root, "toyota-celica-2002").values()]
    k = place([s for s, _ in raw], -5.395, 5.585, -0.024, 0.0, WB)
    out, add = adder(mat)
    for i, (s, m) in enumerate(raw):
        if m in ("Tire", "WheelMat"):
            continue
        add(f"{m}_{i}", LOOK[m], s)
    recolour(mat, "cloth", "seat", (0.030, 0.030, 0.033))
    for i, (look, s) in enumerate(cabin(root, mat, "audi_s5_2010", named="interior")):
        add(f"cabin{i}", "cloth" if look == "seat" else look, moved(s, (0.97, 0.95, 0.98), (0, -0.02, -0.045)))
    shell = lining(join(*[s for s, m in raw if m == "CarPaint"]), -1.0, 1.75)
    add("lining", "dash", shell, cabin_floor(-0.95, 1.6, 0.74))
    axle, x = 1.355 * k, 3.045 * k
    wheels(add, (-WB / 2, WB / 2), axle, ("rubber", car_tyre(axle, 0.215, 0.229), x), ("steel", brake(0.140), x - 0.045), *rims(0.231, "star", 5, x - 0.008))
    add("wells", "dark", housings((-WB / 2, WB / 2), 3.6 * k, axle * 1.12, axle))
    return out
