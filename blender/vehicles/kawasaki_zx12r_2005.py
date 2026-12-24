"""2005 Kawasaki Ninja ZX-12R, from a first-generation Suzuki Hayabusa, its direct rival: repainted, with Kawasaki
lettering. The nose, frame and pair of silencers are still the Suzuki's."""
from mathutils.bvhtree import BVHTree
from convert import adder, decal, dressed, recolour, stand
from meshkit import Soup, join

VIEW = (8.2, 0.60)
PAINT = ((0.006, 0.022, 0.130), 0.55, 0.28)
LOOK = {"Blue_Paint": "paint", "Line04": "steel", "14_": "steel", "15_": "trim", "16_": "saddle", "17_": "alloy", "18_": "trim", "Material_332": "screen",
        "Material_485": "lens_clear", "Material_489": "lens_red", "01_-_Default654": "lens_amber", "20_": "lens_amber", "Material_226": "dash",
        "23_": "lens_clear", "Metal_Chrome": "chrome", "01_": "steel", "03_": "steel", "04_": "steel", "Material_1": "steel", "Material_64": "trim"}
NAMES = {"Cylinder07_16": "rubber", "Cylinder08_16": "rubber", "Object12__0": "paint", "Circle05_18 - Default22_0": "steel"}


def build(root, mat):
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    recolour(mat, "white", "paint", (0.75, 0.75, 0.75))
    raw = dressed(root, "suzuki-hayabusa", mat, LOOK, NAMES, turn=2)
    stand(raw, 1.440, "sport")
    out, add = adder(mat)
    for kind, s, n in raw:
        inside_out = n.startswith(("Circle05", "Object31"))        # the engine covers
        add(n, kind, Soup(s.P, s.N, s.F[:, ::-1]) if inside_out else s)
    body = join(*[s for k, s, _ in raw if k == "paint"])
    tree = BVHTree.FromPolygons(body.P.tolist(), body.F.tolist())
    for side in (1, -1):
        add(f"name{side}", "white", decal("Kawasaki", -0.05, 0.81, 0.22, 0.0, tree, side))
        add(f"model{side}", "white", decal("ZX-12R", 0.70, 0.77, 0.15, 0.10, tree, side))
    return out
