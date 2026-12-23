"""2004 Mercedes-Benz E320 wagon, from an E55 AMG wagon: AMG lettering, stickers, engine and four tailpipes left out, and
the parts named after a BeamNG.drive car are not used. It had no wheels, so it borrows the MR2's five-spoke ones."""
import numpy as np
from convert import adder, disc, dressed, housings, load, place, road_tyre, wheels
from meshkit import Soup, join

PAINT = ((0.330, 0.335, 0.330), 0.80, 0.30)
LOOK = {"s211_" + k: v for k, v in {
    "paint": "paint", "black": "trim", "chrome": "chrome", "glossyblack": "trim", "metal": "steel", "interior": "seat",
    "black_leather": "dash", "glass": "glass", "darkred": "lens_red", "interior_roof_white": "headliner", "taillightglass": "lens_clear",
    "glass_tinted": None, "wood": "dash", "kopparberg": None, "interiortexture": "dash", "foglight": "reflector", "highbeam": "reflector",
    "streck": None, "white": None, "signal": "lens_amber", "reverse": "reflector", "brakelight": "lens_red", "underede": "dark",
    "petrol": "dash", "diesel": None, "speakers": "dash", "runninglight": "reflector", "gabarit": "lens_red", "headlight": "reflector",
    "needles": None, "orangereflex": "lens_amber", "moncler": None, "symbols": None, "carpet": "carpet", "suntrip": None,
    "enginetexture": None, "chrome.001": None, "metal.001": None, "black.001": None, "glossyblack.001": None, "black.002": None,
    "metal.002": None, "chrome.002": None}.items()}
LOOK |= dict.fromkeys(("etk800", "glass_invisible", "aluminum", "amg", "checkengine", "signal", "material", "highbeam", "parkingbrake",
                       "lowfuel", "lowbeam"))
WB, TYRE_R = 2.854, 0.318


def build(root, mat):
    wheel = [s for n, (s, _) in load(root, "toyota-mr2-1993-small").items() if n.startswith(("WheelFrontLeft", "WheelNutsFrontLeft"))]
    wheel = join(*[Soup(s.P - (0.755, -1.20, 0.320), s.N, s.F) for s in wheel])
    raw = dressed(root, "mercedes-s211", mat, LOOK, {"s211_chrome-material.025": None, "s211_chrome-material.027": None, "s211_paint-material.017": None, "s211_paint-material.018": None})
    place([s for _, s, _ in raw], -1.45, 1.404, 0.06, 0.0, WB)
    out, add = adder(mat)
    seen = set()
    for kind, s, n in raw:
        shape = (kind, len(s.F), *np.round(np.concatenate(s.box()), 2))
        if shape in seen:                                        # the file stacks copies of some parts, which shade each other
            print("NOTE copy left out", n, len(s.F))
            continue
        seen.add(shape)
        if kind == "steel":
            s = s.faces(lambda c: c[:, 2] > 0.45)                # no suspension
        add(n, kind, s.reshaded(30) if kind == "paint" else s)
    wheels(add, (-WB / 2, WB / 2), TYRE_R, ("rubber", road_tyre(TYRE_R, 0.225, 0.216), 0.790), ("steel", disc(0.148), 0.760),
           ("alloy", wheel, 0.790))
    add("wells", "dark", housings((-WB / 2, WB / 2), 0.84, TYRE_R * 1.13, TYRE_R))
    return out
