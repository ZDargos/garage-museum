"""2023 Hyundai Elantra N, from a 2022 one (the same shape), without its number plates. Thinned first, see docs/ASSETS.md."""
from convert import ready

PAINT = ((0.075, 0.260, 0.520), 0.15, 0.30)
M = "M_2022_Hyundai_Elantra_N_"
LOOK = {M + k: v for k, v in {
    "Ceramic": "paint", "BlackTrim": "trim", "BlackChro": "trim", "DefaultMa": "dark", "Rims2": "trim", "Rims1": "alloy", "Interior": "dash",
    "ChromeTri": "chrome", "DRLs": "reflector", "Reflector": "lens_red", "RedBadges": "lens_red", "UnderCarr": "dark", "RedMain": "lens_red",
    "BrakeLigh": "privacy", "Tires": "rubber", "Mirrors": "chrome", "Windows": "privacy", "HeadLight": "lens_clear", "Black1": "trim",
    "DarkRed": "lens_red", "BrakeRoto": "steel", "OrangeSid": "lens_amber"}.items()}
LOOK["Philippine"] = None


def build(root, mat):
    return ready(root, "hyundai-elantra-n-thin", mat, LOOK, 2.720)[0]
