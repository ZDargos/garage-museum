"""2004 Mercedes-Benz E320 wagon, from an E55 AMG wagon: AMG lettering, stickers, engine and four tailpipes left out, and
the parts named after a BeamNG.drive car are not used. It had no wheels; new ones with five pairs of spokes."""
import numpy as np
from convert import adder, brake, car_tyre, dressed, housings, place, rims, wheels
from skin import worn
from moving import doors, lid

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
    raw = dressed(root, "mercedes-s211", mat, LOOK, {"s211_chrome-material.025": None, "s211_chrome-material.027": None, "s211_paint-material.017": None, "s211_paint-material.018": None,
            # the AMG front lip and rear apron, and three more copies of the lower rear bumper that tore through each other
            **dict.fromkeys(("s211_glossyblack-material.010", "s211_glossyblack-material.011", "s211_paint-material.021", "s211_paint-material.022", "s211_paint-material.023"))})
    place([s for _, s, _ in raw], -1.45, 1.404, 0.06, 0.0, WB)
    out, add = adder(mat)
    seen = set()
    for kind, s, n in raw:
        shape = (kind, len(s.F), *np.round(np.concatenate(s.box()), 2))
        if shape in seen:                                        # the file stacks copies of some parts, which shade each other
            print("NOTE copy left out", n, len(s.F))
            continue
        seen.add(shape)
        if kind == "lens_amber" and s.P[:, 1].min() > 2:         # the rear signals sit behind the clear strip of the tail lamps
            kind = "reflector"
        if kind == "steel":
            s = s.faces(lambda c: c[:, 2] > 0.45)                # no suspension
        add(n, kind, s.reshaded(30) if kind == "paint" else s)
    wheels(add, (-WB / 2, WB / 2), TYRE_R, ("rubber", car_tyre(TYRE_R, 0.225, 0.216, "road"), 0.790), ("steel", brake(0.140), 0.745),
           *rims(0.218, "twin", 5, 0.784))
    add("wells", "dark", housings((-WB / 2, WB / 2), 0.84, TYRE_R * 1.13, TYRE_R))
    skin = worn(out)
    add("name", "chrome", skin.text("rear", "E 320", (0.50, 0.525), 0.150, font="arialbd", lift=0.003))
    skin.plate(add, "E 320", "rear", (0, 0.655))
    return out


def MOVES(car, mat):
    doors(car, mat, low=0.22, thick=0.25)
    lid(car, mat, "tailgate", (-0.72, 1.84, 0.44), (0.72, 2.60, 1.37), (1.35, 1.97), 1.35, (0, -1, 0), back=None, also=lambda p: p["o"].name.startswith("s211_black-material.001"))
    lid(car, mat, "hood", (-0.78, -2.14, 0.62), (0.78, -0.73, 1.03), (0.92, -0.80), -0.95, (0, 0, -1), back="paint", thick=0.03, sill=0.012)
