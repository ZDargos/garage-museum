"""2012 Ford Mustang GT, from a Shelby GT500 of the same year: stripes, snake badges, splitter and bonnet vent left out, and
the GT's fog lamps set into the grille. The bumper's outline and the wheels are still the Shelby's."""
import numpy as np
from convert import adder, ready, recolour
from meshkit import Soup
from skin import box, evened, pony, ring, worn
from moving import doors

PAINT = ((0.008, 0.020, 0.105), 0.55, 0.28)
LOOK = {"Body": "paint", "Body_carbone": "trim", "Interior": "dash", "Interior_metal": "alloy", "Jante": "alloy", "Chrome": "chrome",
        "Frein": "steel", "Disk": "steel", "Dessous": "dark", "Metal": "steel", "Metal_alu": "alloy", "Chassis": "dark", "Feux": "lens_red",
        "Feux_glass": "reflector", "Feux_blanc": "reflector", "Feux_chrome": "reflector", "Feux_cote_orange": "lens_amber", "Pneu": "rubber",
        "Cobra": None, "Black": None, "Phare": "reflector", "Phare_glass": "lens_clear", "Phare_orange": "lens_amber", "Vitre": "glass", "Vitre_noir": "dark",
        "Miroir": "chrome", "Motor": None}


def tidy(kind, s):
    if kind not in ("trim", "dark"):
        return s
    vent = lambda c: (np.abs(c[:, 0]) < 0.43) & (c[:, 1] > -1.95) & (c[:, 1] < -1.65) & (c[:, 2] > 0.85)
    lip = lambda c: (c[:, 1] < -1.72) & (c[:, 2] < 0.245)
    return s.faces(lambda c: ~vent(c) & ~lip(c))


def build(root, mat):
    out = ready(root, "ford-shelby-2012", mat, LOOK, 2.720, fix=tidy, tread="sport")[0]
    more, add = adder(mat)
    skin = worn(out)
    cover = evened(skin, "top", (-0.52, 0.52), (-2.05, -1.45))
    add("bonnet", "paint", cover.patch("top", box(-0.425, -1.935, 0.425, -1.690, 0.030), 0.0015, 0.03))
    mesh = evened(skin, "front", (-0.47, 0.47), (0.59, 0.75), 2)
    for sx in (1, -1):
        add(f"grille_fog{sx}", "reflector", mesh.patch("front", ring(sx * 0.355, 0.668, 0.056), 0.012, 0.015))
        add(f"grille_foglens{sx}", "lens_clear", mesh.patch("front", ring(sx * 0.355, 0.668, 0.058), 0.018, 0.015))
        add(f"grille_fogrim{sx}", "trim", mesh.line("front", ring(sx * 0.355, 0.668, 0.061), 0.010, True, 0.019))
    add("pony", "alloy", pony(mesh, "front", (0, 0.672), 0.210, 0.012))
    disc = evened(skin, "rear", (-0.20, 0.20), (0.83, 0.98), 2)
    add("medal_disc", "trim", disc.patch("rear", ring(0, 0.905, 0.056), 0.016))
    recolour(mat, "letters", "plate", (0.60, 0.60, 0.61))
    add("medal", "letters", disc.text("rear", "GT", (0, 0.905), 0.070, font="arialbd", lift=0.020))
    for side in ("left", "right"):
        add("five" + side, "chrome", skin.text(side, "5.0", (-0.86, 0.690), 0.090, lift=0.005))
    skin.plate(add, "GT 2012", "rear", (0, 0.628), (0.29, 0.145))
    return out + more


def MOVES(car, mat):
    doors(car, mat, framed=False, shapes=[[(-0.625, 0.972), (-0.625, 0.725), (-0.61, 0.50), (-0.55, 0.300), (0.5625, 0.3125), (0.6375, 0.50), (0.695, 0.70), (0.720, 0.875), (0.7125, 1.015)]])
