"""2010 Audi S5 coupe, from a model of the same car. Thinned first, see docs/ASSETS.md."""
from convert import adder, ready
from skin import worn
from moving import doors, lid

PAINT = ((0.050, 0.055, 0.062), 0.75, 0.30)
A = "AudiS5coupe09_"
LOOK = {A + k: v for k, v in {
    "carpaint": "paint", "chrome": "chrome", "disc": "alloy", "int0": "dash", "int01": "seat", "tire": "rubber", "black": "trim",
    "clearglass": "lens_clear", "clearglassbumped": None, "redglass": "lens_red", "redglassbumped": None, "greenglass": "glass",
    "mirror": "chrome", "darkglass": "trim", "orangeglassbumped": "lens_amber", "support": "lens_red", "brakedisk": "steel"}.items()}
LOOK |= {"wireframe": "lens_red", "Material__152": "lens_red"}


def build(root, mat):
    out = ready(root, "audi-s5-thin", mat, LOOK, 2.751)[0]
    for o in out:
        if o.name.startswith("mirrors_p05"):                     # every S5 has silver mirrors
            o.data.materials[0] = mat["alloy"]
    more, add = adder(mat)
    skin = worn(out)
    skin.plate(add, "AUDI S5", "rear", (0, 0.770))
    skin.plate(add, "S5 2010", "front", (0, 0.462), (0.40, 0.088), name="front_plate")
    return out + more


def MOVES(car, mat):
    doors(car, mat, framed=False)
    lid(car, mat, "trunk", (-0.65, 1.74, 0.64), (0.65, 2.37, 1.10), (1.04, 1.80), 1.0, floor=0.42)
