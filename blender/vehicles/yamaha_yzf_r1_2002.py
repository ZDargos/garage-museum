"""2002 Yamaha YZF-R1, from a Yamaha YZF600R Thundercat: a sister model of the same years with the same aluminium frame style.
Thundercat lettering left out. Headlamp, seat and tail are still the Thundercat's."""
from mathutils.bvhtree import BVHTree
from convert import adder, decal, dressed, recolour, retyred, stand
from meshkit import join

VIEW = (8.2, 0.60)
PAINT = ((0.420, 0.006, 0.006), 0.0, 0.25)
LOOK = {"Red_Paint": "paint", "white_stripes": "white", "NUT": "steel", "Steel": "alloy", "Polished": "alloy", "Super": "alloy", "Dark_Polished": "steel",
        "Brake_dics": "steel", "Material.001": "alloy", "Material.007": "steel", "Material.010": "reflector", "Glass_-_Red": "lens_red", "Glass_-": "lens_amber",
        "Glass_-_clear": "lens_clear", "Material.003": "screen", "Leather": "saddle", "RUBBER": "saddle", "paint": "alloy", "Material.008": "steel"}
NAMES = {"Tire": "rubber", "Aerosupersport": None, "LOGO.002": None, "Deltabox": None, "Yamaha logo.001": None, "forward light glass": "lens_clear"}


def build(root, mat):
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    recolour(mat, "white", "paint", (0.75, 0.75, 0.75))
    raw = dressed(root, "yamaha-thundercat-thin", mat, LOOK, NAMES)
    stand(raw, 1.395)
    out, add = adder(mat)
    for kind, s, n in raw:
        if kind != "rubber":
            add(n, kind, s.reshaded(60 if kind == "screen" else 35) if kind in ("paint", "steel", "alloy", "screen") else s)
    add("tyres", "rubber", *retyred([s for k, s, _ in raw if k == "rubber"], "sport"))
    body = join(*[s for k, s, _ in raw if k == "paint"])
    tree = BVHTree.FromPolygons(body.P.tolist(), body.F.tolist())
    for side in (1, -1):
        add(f"model{side}", "white", decal("R1", 0.55, 0.755, 0.09, 0.15, tree, side))
    return out
