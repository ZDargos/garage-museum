"""2010 Audi S5 coupe, from a model of the same car. Thinned first, see docs/ASSETS.md."""
from convert import ready

PAINT = ((0.050, 0.055, 0.062), 0.75, 0.30)
A = "AudiS5coupe09_"
LOOK = {A + k: v for k, v in {
    "carpaint": "paint", "chrome": "chrome", "disc": "alloy", "int0": "dash", "int01": "seat", "tire": "rubber", "black": "trim",
    "clearglass": "lens_clear", "clearglassbumped": None, "redglass": "lens_red", "redglassbumped": None, "greenglass": "glass",
    "mirror": "chrome", "darkglass": "trim", "orangeglassbumped": "lens_amber", "support": "lens_red", "brakedisk": "steel"}.items()}
LOOK |= {"wireframe": "lens_red", "Material__152": "lens_red"}


def build(root, mat):
    return ready(root, "audi-s5-thin", mat, LOOK, 2.751)[0]
