"""2002 Chevrolet Corvette (C5), from a model of the fixed-roof coupe with Z06 wheels."""
from convert import adder, ready
from skin import ring, worn
from moving import doors, lamps, lid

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


def MOVES(car, mat):
    panel = next(p for p in car.all if p["hi"][0] < -0.6 and p["hi"][1] - p["lo"][1] > 1.3 and p["lo"][2] < 0.3 and not p["look"].name.startswith("paint"))
    car.twin(panel)                                    # the left door's lining hangs on the rest of the cabin
    doors(car, mat, framed=False)
    lid(car, mat, "trunk", (-0.76, 1.40, 0.88), (0.76, 2.08, 0.97), (0.93, 1.47), 0.9, (0, 0, -1), floor=0.50)
    lamps(car, mat, [car.smooth((x, -1.82, 0.70)) for x in (0.62, -0.62)], 0.62)
