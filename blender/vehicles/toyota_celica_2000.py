"""2000 Toyota Celica GT-S, from a model of the 2002 car (same body; the restyle came in 2003).
The source has no cabin, so its windows are dark and opaque."""
import numpy as np
from convert import adder, disc, housings, load, place, road_tyre, rounder
from meshkit import Soup, join

PAINT = ((0.36, 0.37, 0.38), 0.80, 0.30)
LOOK = {"CarPaint": "paint", "Headlights": "lens_clear", "TailLights": "lens_red", "Plastic": "trim", "underCar": "dark",
        "HeadlightInside": "reflector", "Rubber": "trim", "BrushedMetal": "alloy", "Glass": "tint", "Mirror": "chrome",
        "BlackGlass": "tint", "WheelMat": "alloy"}
WB, TYRE_R = 2.601, 0.318


def build(root, mat):
    raw = [(s, m.name) for s, m in load(root, "toyota-celica-2002").values()]
    k = place([s for s, _ in raw], -5.395, 5.585, -0.024, 0.0, WB)
    out, add = adder(mat)
    for i, (s, m) in enumerate(raw):
        if m == "Tire":
            continue
        add(f"{m}_{i}", LOOK[m], s)
    axle = 1.355 * k
    tyre, brake = road_tyre(axle, 0.215, 1.115 * k), disc(0.14)
    for sx in (1, -1):
        for y in (-WB / 2, WB / 2):
            at = lambda s, x: Soup((s.P if sx > 0 else s.mirrored().P) + (sx * x, y, axle), s.N if sx > 0 else s.mirrored().N, s.F if sx > 0 else s.mirrored().F)
            add(f"tyre{sx}{y:.0f}", "rubber", at(tyre, 3.045 * k))
            add(f"brake{sx}{y:.0f}", "steel", at(brake, 2.95 * k))
    add("wells", "dark", housings((-WB / 2, WB / 2), 3.6 * k, axle * 1.12, axle))
    return out
