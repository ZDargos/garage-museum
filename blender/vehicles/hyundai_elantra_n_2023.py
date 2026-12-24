"""2023 Hyundai Elantra N, from a 2022 one (the same shape), without its number plates. Thinned first, see docs/ASSETS.md."""
from convert import adder, dressed, front_clear, stand
from skin import worn
from moving import doors, lid

PAINT = ((0.075, 0.260, 0.520), 0.15, 0.30)
M = "M_2022_Hyundai_Elantra_N_"
LOOK = {M + k: v for k, v in {
    "Ceramic": "paint", "BlackTrim": "trim", "BlackChro": "trim", "DefaultMa": "dark", "Rims2": "trim", "Rims1": "alloy", "Interior": "dash",
    "ChromeTri": "chrome", "DRLs": "reflector", "Reflector": "lens_red", "RedBadges": "lens_red", "UnderCarr": "dark", "RedMain": "lens_red",
    "BrakeLigh": "lens_clear", "Tires": "rubber", "Mirrors": "chrome", "Windows": "privacy", "HeadLight": "lens_clear", "Black1": "trim",
    "DarkRed": "lens_red", "BrakeRoto": "steel", "OrangeSid": "lens_amber"}.items()}
LOOK["Philippine"] = None


def build(root, mat):
    raw = dressed(root, "hyundai-elantra-n-thin", mat, LOOK)
    stand(raw, 2.720, "sport")
    out, add = adder(mat)
    for kind, s, n in raw:
        if kind == "privacy":
            front_clear(add, n, s, 0.36)
        else:
            add(n, kind, s)
    worn(out).plate(add, "ELANTRA", "rear", (0, 0.500))
    return out


def MOVES(car, mat):
    doors(car, mat, cut={"Object_114": 0.17}, never=lambda p, name: max(-p["lo"][0], p["hi"][0]) < 0.715)  # the seats, up against them
    lid(car, mat, "trunk", (-0.85, 1.80, 0.64), (0.85, 2.45, 1.24), (1.07, 1.87), 1.0, floor=0.40)
