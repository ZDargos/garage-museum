"""2024 Ford Mustang GT, from a 2018 one: nearly the same outline, but the real 2024 front and tail lamps differ."""
from convert import ready

PAINT = ((0.400, 0.006, 0.008), 0.0, 0.28)
LOOK = {"CarPaint2": "paint", "Weels": "wheel", "Silver": "chrome", "WindowGlass": "lens_clear", "material_15": "rubber", "Chrome": "chrome",
        "Material.003": "lens_red", "material": "reflector", "Material.007": "lens_red", "Material.006": "lens_amber",
        "Material.005": "reflector", "Mustang-logo": None}


def build(root, mat):
    mat["wheel"] = mat["trim"].copy()
    names = {"CaliperLR_Car": "lens_red", "CaliperLF_Car": "lens_red", "rUMPF.001_WindowGlass": "glass"}
    return ready(root, "ford-mustang-2018", mat, LOOK, 2.720, names, turn=2, tread="sport")[0]
