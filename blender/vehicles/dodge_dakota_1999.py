"""1999 Dodge Dakota Club Cab, from the Ram the 2001 Ram 1500 uses: Dodge gave both trucks the same face. Scaled to the
Dakota's wheelbase and width, on smaller tyres and lower; bull bar, roll bar and side steps left out, new five-spoke wheels."""
import numpy as np
from convert import adder, load, place
from meshkit import Soup
from skin import box, ring, worn
from vehicles.dodge_ram_1500_2001 import LOOK, SKIP, WHEELS, cast_wheels
from moving import doors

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
        lo, hi = s.box()
        look = LOOK[m]
        if m == "EVM_chrome_headl":                                       # Sport trim: grille and front bumper in the body's colour
            c = s.P[s.F].mean(1)
            front = (c[:, 1] < -1.5) & (np.abs(c[:, 0]) + 9 * (c[:, 2] < 0.9) > 0.07)
            add(f"{m}{i}front", "paint", Soup(s.P, s.N, s.F[front]))
            s = Soup(s.P, s.N, s.F[~front])
        if max(-lo[0], hi[0]) > 0.88 and lo[2] > 1.05 and look in ("chrome", "paint"):
            look = "trim" if m != "mirror" else look             # black door mirrors
        add(f"{m}{i}", look, s)
    cast_wheels(add, [s for s, m in raw.values() if m == "Tires"], 6)
    skin = worn(out)
    for side in ("left", "right"):
        add("name" + side, "chrome", *[skin.text(side, t, (-0.73 + d * (1 if side == "left" else -1), 0.80), n, font=f, lift=0.004) for t, d, n, f in (("DAKOTA", -0.13, 0.26, "arialbd"), ("SPORT", 0.13, 0.20, "arialbi"))])
    for sx in (1, -1):                                           # the turn signal runs along under the headlamp
        a, b = sorted((sx * 0.575, sx * 0.800))
        add(f"turn{sx}", "lens_amber", skin.patch("front", box(a, 0.742, b, 0.782, 0.008), 0.006))
    add("fuel", "dark", skin.line("left", ring(1.197, 0.801, 0.068, 0.066), 0.004, True))
    add("dodge", "steel", skin.text("rear", "DODGE", (0.33, 0.840), 0.36, font="ariblk", lift=0.003))
    skin.plate(add, "DAKOTA", "rear", (0, 0.560))
    return out


def MOVES(car, mat):
    doors(car, mat, shapes=[[(-1.13, 1.075), (-1.1925, 1.0625), (-1.2125, 1.0), (-1.22, 0.85), (-1.2125, 0.70), (-1.1925, 0.5625), (-1.155, 0.452), (-0.1875, 0.455), (-0.10, 0.4875), (-0.0675, 0.5625),
                             (-0.05, 0.825), (-0.045, 1.1125), (-0.0625, 1.45), (-0.08, 1.555), (-0.625, 1.545), (-0.72, 1.50), (-0.87, 1.345), (-1.06, 1.135)]], cut={"interior90": 0.20})
