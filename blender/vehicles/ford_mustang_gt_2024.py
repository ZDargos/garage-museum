"""2024 Ford Mustang GT, from a 2018 one: nearly the same outline, but the real 2024 front and tail lamps differ."""
from convert import adder, ready
from skin import bent, box, evened, pony, worn
from moving import doors, floor

PAINT = ((0.400, 0.006, 0.008), 0.0, 0.28)
LOOK = {"CarPaint2": "paint", "Weels": "wheel", "Silver": "chrome", "WindowGlass": "lens_clear", "material_15": "rubber", "Chrome": "chrome",
        "Material.003": "lens_red", "material": "reflector", "Material.007": "lens_red", "Material.006": "lens_amber",
        "Material.005": "reflector", "Mustang-logo": None}


def build(root, mat):
    mat["wheel"] = mat["trim"].copy()
    names = {"CaliperLR_Car": "lens_red", "CaliperLF_Car": "lens_red", "rUMPF.001_WindowGlass": "glass"}
    out = ready(root, "ford-mustang-2018", mat, LOOK, 2.720, names, turn=2, tread="sport")[0]
    more, add = adder(mat)
    skin = worn(out)
    for side in ("left", "right"):
        add("door" + side, "dark", skin.line(side, bent([(-0.560, 0.975), (-0.640, 0.840), (-0.655, 0.560), (-0.610, 0.235), (-0.50, 0.222), (0.42, 0.222), (0.575, 0.290),
                                                         (0.665, 0.480), (0.730, 0.760), (0.700, 0.985)], 2), 0.003))
        add("five" + side, "chrome", skin.text(side, "5.0", (-0.86, 0.700), 0.095, lift=0.006))
    add("fuel", "dark", skin.line("right", box(1.42, 0.800, 1.585, 0.935, 0.030), 0.003, True))
    add("pony", "alloy", pony(evened(skin, "front", (-0.25, 0.25), (0.48, 0.68), 2), "front", (0, 0.575), 0.200, 0.024))
    add("medal", "alloy", skin.text("rear", "GT", (0, 0.822), 0.066, font="arialbd", lift=0.005))
    skin.plate(add, "GT 2024", "rear", (0, 0.575))
    return out + more


def MOVES(car, mat):
    doors(car, mat, framed=False, cut={"rUMPF.005_Plastik_0": 0.2})
    floor(car, mat, -0.92, 1.30, 0.78)
