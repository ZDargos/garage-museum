"""2002 Chevrolet Corvette (C5), from a model of the fixed-roof coupe with Z06 wheels."""
from convert import adder, ready
from skin import ring, worn

PAINT = ((0.640, 0.330, 0.004), 0.0, 0.28)
LOOK = {"Mesh2Mtl": "paint", "Mesh8Mtl": "own", "Mesh20Mtl": "alloy", "Mesh1Mtl": "trim", "Mesh9Mtl": "own", "Mesh13Mtl": "own",
        "Mesh7Mtl": "own", "Mesh18Mtl": "steel", "Mesh19Mtl": "rubber", "Mesh5Mtl": "glass"}


def build(root, mat):
    out = ready(root, "chevrolet-corvette-c5", mat, LOOK, 2.654, turn=2, fix=lambda k, s: s.reshaded(35) if k == "paint" else s, tread="sport")[0]
    more, add = adder(mat)
    skin = worn(out)
    skin.plate(add, "VETTE", "rear", (0, 0.588), (0.29, 0.145))
    for sx in (1, -1):                                           # the mirrors' glass was painted
        add(f"mirror{sx}", "chrome", skin.patch("rear", ring(sx * 0.945, 0.857, 0.078, 0.038), 0.002, 0.012, edge=False))
    return out + more
