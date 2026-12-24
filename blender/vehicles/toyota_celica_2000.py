"""2000 Toyota Celica GT-S, from a model of the 2002 car (same body; the restyle came in 2003).
The source has no cabin: seats and dashboard are the Audi S5's, another two-door with four seats. New wheels."""
import numpy as np
from convert import adder, brake, cabin, cabin_floor, car_tyre, housings, lining, load, moved, place, recolour, rims, wheels
from meshkit import join
from skin import bent, box, pipe, ring, toyota, worn
from moving import doors

PAINT = ((0.36, 0.37, 0.38), 0.80, 0.30)
LOOK = {"CarPaint": "paint", "Headlights": "lens_clear", "TailLights": "lens_red", "Plastic": "trim", "underCar": "dark",
        "HeadlightInside": "reflector", "Rubber": "trim", "BrushedMetal": "alloy", "Glass": "glass", "Mirror": "chrome",
        "BlackGlass": "tint", "WheelMat": "alloy"}
WB, TYRE_R = 2.601, 0.318
SEAM = [(-0.76, 0.86), (-0.815, 0.66), (-0.82, 0.46), (-0.765, 0.25), (-0.4, 0.253), (0.30, 0.272), (0.445, 0.278), (0.50, 0.46), (0.53, 0.66), (0.51, 0.925)]     # the door's edge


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
    skin = worn(out)
    for side in ("left", "right"):
        add("door" + side, "dark", skin.line(side, bent(SEAM, 2)))
        add("marker" + side, "lens_amber", skin.patch(side, box(-1.80, 0.470, -1.70, 0.497, 0.010)))
        add("markerrear" + side, "lens_red", skin.patch(side, box(1.80, 0.470, 1.90, 0.497, 0.010)))
    add("fuel", "dark", skin.line("left", box(0.825, 0.632, 1.002, 0.785, 0.022), closed=True))
    add("emblem", "chrome", toyota(skin, "front", (0, 0.600), 0.100),
        skin.text("rear", "GT-S", (-0.40, 0.785), 0.13), skin.text("rear", "TOYOTA", (0.40, 0.785), 0.15, font="arialbd"))
    skin.plate(add, "CELICA", "rear", (0, 0.800))
    for sx in (1, -1):
        add(f"fog{sx}", "reflector", skin.patch("front", ring(sx * 0.605, 0.312, 0.036), 0.030))
        add(f"foglens{sx}", "lens_clear", skin.patch("front", ring(sx * 0.605, 0.312, 0.040), 0.034))
        for z, r in ((0.885, 0.052), (0.785, 0.046)):               # the round lamps inside the tail lamp
            add(f"lamp{sx}{z}", "steel", skin.line("rear", ring(sx * (0.640 + (z - 0.785) * 0.1), z, r), 0.005, True))
        add(f"reverse{sx}", "reflector", skin.patch("rear", ring(sx * 0.640, 0.785, 0.024), 0.002))
    tip, hole = pipe(-0.50, 2.06, 0.262, 0.040, 0.16, 0.8)
    add("tip", "chrome", tip)
    add("tiphole", "dark", hole)
    return out


def MOVES(car, mat):
    doors(car, mat, shapes=[[*bent(SEAM, 2), (0.465, 0.965), (0.410, 1.205), (0.375, 1.228), (0.15, 1.235), (-0.10, 1.178), (-0.35, 1.083), (-0.55, 0.972), (-0.64, 0.927)]], cut={"lining": 0.15, **{p["o"].name: 0.3 for p in car.all if p["o"].name.startswith("Rubber")}})
