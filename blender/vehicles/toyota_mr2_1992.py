"""1992 Toyota MR2, from a detailed model of the second-generation car with later Japanese ("kouki") tail lamps.
Left out: the add-on front lip and the oversized tyres. The source is thinned twice first, finely for the paint and
lamps and coarsely for the rest, see docs/ASSETS.md. The pop-up headlamps are parts of their own, named lamp_..., which
the app swings about the hinge given in vehicle.json."""
import numpy as np
from convert import adder, car_tyre, load, place, wheels
from meshkit import Soup
from moving import doors, lid

PAINT = ((0.40, 0.005, 0.007), 0.0, 0.30)
LOOK = {"Metal": "alloy", "PlasticDarkGray": "trim", "WindshieldFrit": "dark", "PlasticDarkBlue": "dark", "PlasticRed": "steel",
        "CarPaintMatteRed": "paint", "PlasticGray": "headliner", "GlassBlack": "tint", "MetalBrass": "steel", "MetalBlack": "alloy",
        "GlassRed": "lens_red", "Glass": "lens_clear", "FabricDarkBlue": "seat", "PaintWhite": "plate", "GlassOrange": "lens_amber",
        "GlassMirror": "chrome", "ShadowPlane": "dark"}
INSIDE = ("Dash", "Seats", "Doors", "Center", "Steering", "Carpet", "RearStorage", "RearTrim", "Instrument", "Shift", "Glove", "PillarA3")
WB = 2.44        # the real car's is 2.40 m; at that scale the model would be too short


def build(root, mat):
    fine = lambda n, m: m.name.startswith(("CarPaint", "GlassRed", "GlassOrange")) or n.startswith("Headlights")
    raw = {n: v for n, v in load(root, "toyota-mr2-1993-small").items() if not fine(n, v[1]) and not n.startswith(("Tire", "FrontLip"))}
    raw.update({n: v for n, v in load(root, "toyota-mr2-1993-fine").items() if fine(n, v[1])})
    k = place([s for s, _ in raw.values()], -1.20, 1.27, 0.004, 0.0, WB)
    out, add = adder(mat)
    for n, (s, m) in raw.items():
        look = LOOK[m.name.split(".")[0]]
        if look == "lens_clear" and "Windshield" in n or n.startswith("SideWindows") and look == "lens_clear":
            look = "glass"
        elif n.startswith("HeadlightsHousing2"):
            look = "reflector"
        elif n.startswith("Headlights_"):
            s = s.reshaded()        # the thinned rim shaded the whole lid
        elif look == "trim" and n.startswith(INSIDE):
            look = "dash"
        if n.startswith("ShadowPlanes"):
            low = (s.P[:, 1] < -1.4) & (s.P[:, 2] < 0.215)        # it stuck out where the lip was
            s = Soup(np.where(low[:, None], s.P * (0.97, 0.985, 0) + (0, 0, 0.215), s.P), s.N, s.F)
        add("lamp_" + n if n.startswith("Headlights") else n, look, s)
    tyre = car_tyre(0.310, 0.205, 0.213 * k, "road")
    wheels(add, (-WB / 2, WB / 2), 0.3135, ("rubber", tyre, 0.755 * k))
    return out


def MOVES(car, mat):
    car.take("lamps", [p for p in car.all if p["o"].name.startswith("lamp_")], (0, -1.545, 0.655), "x", -0.7)
    doors(car, mat, framed=False, never=lambda p, name: p["o"].name.startswith(("Seatbelt", "Pillar")))
    lid(car, mat, "trunk", (-0.66, 1.52, 0.70), (0.66, 2.06, 1.00), (0.85, 1.57), 0.9, floor=0.40, only="Trunk1")
