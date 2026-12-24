"""2017 Chevrolet Camaro SS 1LE, from a 2019 Camaro: white with the 1LE's black bonnet, mirrors, wing and wheels. The 2019
front and tail lamps differ. The heaviest parts come from a thinned copy, see docs/ASSETS.md."""
import numpy as np
from convert import adder, dressed, front_clear, stand
from skin import bent, evened, ring, worn
from moving import doors, floor, lid

PAINT = ((0.74, 0.74, 0.73), 0.0, 0.28)
LOOK = {"chrome": "reflector", "Brushed": "steel", "tire": "rubber", "Material_2147474750": "dash", "color": "paint", "glass": "lens_clear",
        "material": "lens_red", "grey_matt": "dark", "Glass_red": "lens_red", "chrome_gloss": "trim", "glass_black": "trim",
        "glass.001": "privacy", "mirror": "chrome", "red_color": "lens_red", "Glass_orange": "lens_amber", "light": "reflector",
        "white": "chrome", "blue": "chrome", "Material_2147475496": "reflector"}
NAMES = {"hood_color": "trim", "spoiler": "trim", "Plane002_chrome": "chrome", "Plane002_red_color": None, "Plane002_red color": None, "left front rim_chrome": "wheel", "left rear rim_chrome": "wheel",
         "right front rim_chrome": "wheel", "right rear rim_chrome": "wheel"}


def build(root, mat):
    mat["wheel"] = mat["trim"].copy()
    light = [p for p in dressed(root, "chevrolet-camaro-2019", mat, LOOK, NAMES, turn=1) if len(p[1].F) < 30000]
    done = {n for _, _, n in light}
    raw = light + [p for p in dressed(root, "chevrolet-camaro-2019-thin", mat, LOOK, NAMES, turn=1) if p[2] not in done]
    stand(raw, 2.812)
    out, add = adder(mat)
    for kind, s, n in raw:
        if kind == "privacy":
            front_clear(add, n, s, 0.62)
        elif n.startswith("radiator grille_glass"):                  # in 2017 the bar between the two grilles was body-coloured
            add(n + "bar", "paint", s.clip(lambda P: P[:, 2] - 0.452))
            add(n, kind, s.clip(lambda P: 0.452 - P[:, 2]))
        elif n.startswith("Plane002"):                               # its RS badges
            add(n, kind, s.faces(lambda c: np.abs(c[:, 0]) < 0.25))
        else:
            add(n, kind, s)
    skin = worn(out)
    add("ss", "lens_red", evened(skin, "front", (0.28, 0.48), (0.585, 0.655), 2).text("front", "SS", (0.385, 0.618), 0.085, lift=0.010), skin.text("rear", "SS", (0.49, 0.640), 0.090, lift=0.003))
    for side in ("left", "right"):
        add("door" + side, "dark", skin.line(side, bent([(-0.625, 0.930), (-0.660, 0.760), (-0.655, 0.480), (-0.640, 0.205), (0.42, 0.262), (0.62, 0.330),
                                                         (0.700, 0.430), (0.765, 0.700), (0.755, 0.860), (0.665, 0.985)], 2), 0.003))
    add("fuel", "dark", skin.line("right", ring(1.107, 0.888, 0.076), 0.003, True))
    skin.plate(add, "1LE 17", "rear", (0, 0.655))
    return out


def MOVES(car, mat):
    doors(car, mat, framed=False, never=lambda p, name: p["look"].name == "dash" and p["hi"][2] < 0.56)     # the covers of the sills
    floor(car, mat, -0.92, 1.30, 0.74, 0.27)
    lid(car, mat, "trunk", (-0.85, 1.76, 0.82), (0.85, 2.52, 1.28), (1.06, 1.83), 0.95, floor=0.42)
