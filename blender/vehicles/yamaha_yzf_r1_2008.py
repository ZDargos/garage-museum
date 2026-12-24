"""2008 Yamaha YZF-R1, from a 2020 R1: the same line, two generations newer, in that model's own blue paint."""
from convert import adder, dressed, glossy, stand
from skin import mirrors

VIEW = (8.2, 0.60)
LOOK = dict.fromkeys(("Mechanicals", "Front_End", "Main_Decals", "Rims", "Exhaust", "Muffler", "Seats", "Chain", "Lights", "Brake_Discs", "Taillight",
                      "Display", "Reflectors", "Sprocket"), "own")
LOOK |= {"Front_Tire": "rubber", "Rear_Tire": "rubber", "Windshield": "screen", "Glass": "lens_clear", "Taillight_Glass": "lens_red", "DRLs": "reflector",
         "Headlights": "reflector", "Headlight_Reflectors": "reflector", "Mechanicals-Aluminum": "alloy", "Main_Decals_-_Aluminum": "alloy",
         "Front_End_-_Aluminum": "alloy", "Muffler-Aluminum": "alloy", "Exhaust-Aluminum": "alloy", "Forks": "alloy", "Bolts": "steel"}


def build(root, mat):
    raw = dressed(root, "yamaha-r1-2020", mat, LOOK, turn=2)
    stand(raw, 1.415, "sport")
    for k in ("Main_Decals", "Front_End", "Rims"):
        glossy(mat["own " + k])
    out, add = adder(mat)
    for kind, s, n in raw:
        add(n, kind, s)
    mirrors(add, (0.185, -0.520, 1.045), (0.350, -0.470, 1.165))
    return out
