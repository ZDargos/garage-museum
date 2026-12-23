"""1999 Dodge Dakota Club Cab, from the Ram the 2001 Ram 1500 uses: Dodge gave both trucks the same face. Scaled to the
Dakota's wheelbase and width, on smaller tyres and lower; bull bar, roll bar and side steps left out, new five-spoke wheels."""
import numpy as np
from convert import adder, load, place
from meshkit import Soup
from vehicles.dodge_ram_1500_2001 import LOOK, SKIP, WHEELS, cast_wheels

PAINT = ((0.006, 0.060, 0.030), 0.45, 0.28)
WB = 3.327


def build(root, mat):
    raw = {int(n.split("_")[1]): (Soup(s.P, s.N, s.F), m.name.split(".")[0]) for n, (s, m) in load(root, "dodge-ram-1500").items()}
    raw = {i: v for i, v in raw.items() if i < 205 and i not in SKIP}
    place([s for s, _ in raw.values()], -5081, 4990.6, -6.4, 0.0, WB)
    out, add = adder(mat)
    for i, (s, m) in raw.items():
        s.P[:, 0] *= 0.955
        if i in WHEELS:
            continue
        if m == "Tires":
            axle = np.where(s.P[:, 1] < 0, -WB / 2, WB / 2)
            s.P[:, 1] = axle + (s.P[:, 1] - axle) * 0.92
            s.P[:, 2] *= 0.92
        else:
            s.P[:, 2] -= 0.10
        add(f"{m}{i}", LOOK[m], s)
    cast_wheels(add, [s for s, m in raw.values() if m == "Tires"], 6)
    return out
