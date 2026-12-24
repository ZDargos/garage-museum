"""1992 Toyota MR2, from a detailed model of the second-generation car. Its tail lamps are drawn anew.
Left out: the add-on front lip and the oversized tyres. The source is thinned twice first, finely for the paint and
lamps and coarsely for the rest, see docs/ASSETS.md."""
import numpy as np
from convert import adder, car_tyre, load, place, recolour, wheels
from meshkit import Soup
from skin import bent, box, evened, ring, worn

PAINT = ((0.40, 0.005, 0.007), 0.0, 0.30)
LOOK = {"Metal": "alloy", "PlasticDarkGray": "trim", "WindshieldFrit": "dark", "PlasticDarkBlue": "dark", "PlasticRed": "steel",
        "CarPaintMatteRed": "paint", "PlasticGray": "headliner", "GlassBlack": "tint", "MetalBrass": "steel", "MetalBlack": "alloy",
        "GlassRed": "lens_red", "Glass": "lens_clear", "FabricDarkBlue": "seat", "PaintWhite": "plate", "GlassOrange": "lens_amber",
        "GlassMirror": "chrome", "ShadowPlane": "dark"}
INSIDE = ("Dash", "Seats", "Doors", "Center", "Steering", "Carpet", "RearStorage", "RearTrim", "Instrument", "Shift", "Glove", "PillarA3")
WB = 2.44        # the real car's is 2.40 m; at that scale the model would be too short


def build(root, mat):
    fine = lambda m: m.name.startswith(("CarPaint", "GlassRed", "GlassOrange"))
    raw = {n: v for n, v in load(root, "toyota-mr2-1993-small").items() if not fine(v[1]) and not n.startswith(("Tire", "FrontLip"))}
    raw.update({n: v for n, v in load(root, "toyota-mr2-1993-fine").items() if fine(v[1])})
    k = place([s for s, _ in raw.values()], -1.20, 1.27, 0.004, 0.0, WB)
    out, add = adder(mat)
    for n, (s, m) in raw.items():
        look = LOOK[m.name.split(".")[0]]
        if look == "lens_clear" and "Windshield" in n or n.startswith("SideWindows") and look == "lens_clear":
            look = "glass"
        elif look == "trim" and n.startswith(INSIDE):
            look = "dash"
        if n.startswith("ShadowPlanes"):
            low = (s.P[:, 1] < -1.4) & (s.P[:, 2] < 0.215)        # it stuck out where the lip was
            s = Soup(np.where(low[:, None], s.P * (0.97, 0.985, 0) + (0, 0, 0.215), s.P), s.N, s.F)
        add(n, look, s)
    tyre = car_tyre(0.310, 0.205, 0.213 * k, "road")
    wheels(add, (-WB / 2, WB / 2), 0.3135, ("rubber", tyre, 0.755 * k))
    skin = worn(out)
    recolour(mat, "deepred", "lens_red", (0.055, 0.002, 0.002))
    recolour(mat, "silver", "alloy", (0.42, 0.43, 0.44))
    tail = evened(skin, "rear", (-0.68, 0.68), (0.600, 0.735))
    add("tail_strip", "silver", tail.patch("rear", box(-0.283, 0.608, 0.283, 0.726, 0.010), 0.008))
    add("tail_name", "dark", tail.text("rear", "MR2", (0, 0.667), 0.130, font="arialbd", lift=0.011))
    for sx in (1, -1):
        add(f"tail_reverse{sx}", "reflector", tail.patch("rear", box(min(sx * 0.10, sx * 0.19), 0.650, max(sx * 0.10, sx * 0.19), 0.684, 0.005), 0.011))
        add(f"tail_lamp{sx}", "deepred", tail.patch("rear", box(min(sx * 0.288, sx * 0.655), 0.608, max(sx * 0.288, sx * 0.655), 0.726, 0.035), 0.009))
        for i, x in enumerate((0.372, 0.560)):
            add(f"tail_round{sx}{i}", "lens_red", tail.patch("rear", ring(sx * x, 0.667, 0.068, 0.050), 0.014))
            add(f"tail_ring{sx}{i}", "deepred", tail.line("rear", ring(sx * x, 0.667, 0.043, 0.030), 0.004, True, 0.0155))
        add(f"signal{sx}", "lens_amber", skin.patch("front", box(min(sx * 0.462, sx * 0.72), 0.444, max(sx * 0.462, sx * 0.72), 0.490, 0.008), 0.003, 0.012))
    intake = np.array([(0.520, 0.512), (0.575, 0.388), (0.745, 0.372), (0.822, 0.520)])
    for side in ("left", "right"):
        add("intake" + side, "dark", skin.patch(side, bent(intake, 2, True), 0.003, 0.012, edge=False))
        add("door" + side, "dark", skin.line(side, bent([(-0.690, 0.775), (-0.745, 0.700), (-0.745, 0.480), (-0.700, 0.258), (0.385, 0.252), (0.445, 0.420), (0.495, 0.640), (0.465, 0.815)], 2), 0.003))
    add("fuel", "dark", skin.line("left", box(0.765, 0.665, 0.955, 0.810, 0.025), 0.003, True))
    return out
