"""2012 Ford Mustang GT, from a Shelby GT500 of the same year: stripes and side badges left out. Its front bumper, grille,
bonnet vent and wheels are still the Shelby's."""
from convert import ready

PAINT = ((0.008, 0.020, 0.105), 0.55, 0.28)
LOOK = {"Body": "paint", "Body_carbone": "trim", "Interior": "dash", "Interior_metal": "alloy", "Jante": "alloy", "Chrome": "chrome",
        "Frein": "steel", "Disk": "steel", "Dessous": "dark", "Metal": "steel", "Metal_alu": "alloy", "Chassis": "dark", "Feux": "lens_red",
        "Feux_glass": "reflector", "Feux_blanc": "reflector", "Feux_chrome": "reflector", "Feux_cote_orange": "lens_amber", "Pneu": "rubber",
        "Cobra": None, "Black": None, "Phare": "reflector", "Phare_glass": "lens_clear", "Phare_orange": "lens_amber", "Vitre": "glass", "Vitre_noir": "trim",
        "Miroir": "chrome", "Motor": None}


def build(root, mat):
    return ready(root, "ford-shelby-2012", mat, LOOK, 2.720, tread="sport")[0]
