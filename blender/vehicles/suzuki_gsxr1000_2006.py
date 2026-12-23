"""2006 Suzuki GSX-R1000, from a 2010 GSX-R750: the same family with a newer fairing. Blue and white here."""
from convert import adder, dressed, recolour, stand

VIEW = (8.2, 0.60)
PAINT = ((0.006, 0.040, 0.330), 0.25, 0.28)
LOOK = {"Car_Paint_-_Red": "paint", "Car_Paint_-_Black": "second", "renan": "trim", "Roue": "rubber", "aluminium": "alloy", "Motor": "steel", "Echape": "steel",
        "Material": "steel", "Material.001": "saddle", "Material.002": "lens_red", "Material.003": "reflector", "Material.004": "dark",
        "Matte": "steel", "Matte__662F2F2F": "screen", "Matte__57CCCCCC": "lens_clear", "Matte__FF00FFC8": "lens_amber", "Matte__FFFF3C00": "lens_red",
        "Matte__6BFFFFFF": None, "Matte__FF292929": "trim", "Matte__FFB90000": "lens_red", "Matte__FFFF0000": "lens_red", "Matte__FFFFFFFF": "second",
        "Matte__FFFFFFFF__env_6": "reflector", "metalpipegold": "steel", "branco": "alloy", "dourado": "steel", "fronts": "trim"}


def build(root, mat, second=(0.75, 0.75, 0.75)):
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    recolour(mat, "second", "paint", second)
    raw = dressed(root, "suzuki-gsxr750-thin", mat, LOOK, {"Object_38": "trim", "Object_45": "trim"}, turn=3)
    stand(raw, 1.405)
    out, add = adder(mat)
    for kind, s, n in raw:
        add(n, kind, s)
    return out
