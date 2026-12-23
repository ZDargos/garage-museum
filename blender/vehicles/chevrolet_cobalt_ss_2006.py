"""2006 Chevrolet Cobalt SS, from a model of its Pontiac twin, the G5: new grille, bowties and the supercharged SS's tall wing.
The source's cabin was too crude to show, so seats and dashboard are the Audi S5's, another two-door with four seats. New wheels."""
import numpy as np
from convert import adder, brake, cabin, cabin_floor, car_tyre, housings, lining, load, moved, place, recolour, rims, rounder, wheels, wing
from meshkit import Soup, join, panel, rounded

PAINT = ((0.006, 0.045, 0.26), 0.45, 0.28)
LOOK = {3: "paint", 4: "reflector", 5: "dark", 6: "steel", 7: "lens_red", 8: "lens_red", 9: "lens_red", 10: "steel", 11: "trim",
        15: "chrome", 16: "paint", 17: "reflector", 18: "lens_amber", 19: "lens_clear", 20: "trim",
        22: "glass", 23: "trim"}
WB, TYRE_R = 2.624, 0.318
BOWTIE = np.array([(-1, -.3), (-.38, -.3), (-.46, -.62), (.30, -.62), (.38, -.3), (.86, -.3), (1, .3), (.38, .3), (.46, .62),
                   (-.30, .62), (-.38, .3), (-.86, .3)])


def surface(P):
    """A smooth y(x, z) through nearby body points."""
    basis = lambda x, z: np.stack([1 + 0 * x, x ** 2, x ** 4, z, z * z, z ** 3, z * x * x], 1)
    w = np.linalg.lstsq(basis(P[:, 0], P[:, 2]), P[:, 1], rcond=None)[0]
    return lambda x, z: basis(x, z) @ w


def build(root, mat):
    recolour(mat, "gold", "chrome", (0.62, 0.40, 0.10))
    raw = {int(n.split("_")[1]): Soup(s.P, s.N, s.F) for n, (s, _) in load(root, "pontiac-g5").items()}
    place(list(raw.values()), -3.995, 4.035, -2.973, 0.0, WB)
    out, add = adder(mat)
    badge = lambda c: (np.abs(c[:, 0]) < 0.05) & (np.abs(c[:, 1]) > 2.05) & (c[:, 2] > 0.66)
    for i, look in LOOK.items():
        s = raw[i]
        if i not in (3, 16):
            s = s.faces(lambda c: ~badge(c))
        if i == 11:
            s = s.faces(lambda c: c[:, 1] > 0)
        if i == 9:
            s = Soup(s.P + (0, 0.008, 0.004), s.N, s.F)          # the high brake light sat half inside the boot lid
        add(f"part{i}", look, rounder(s, 1) if i in (3, 16, 23) else s)

    P = raw[3].P[np.unique(raw[3].F)]
    front = surface(P[(np.abs(P[:, 0]) < 0.55) & (P[:, 2] > 0.55) & (P[:, 2] < 0.80) & (P[:, 1] < -1.95)])
    rear = surface(P[(np.abs(P[:, 0]) < 0.35) & (P[:, 2] > 0.80) & (P[:, 2] < 1.04) & (P[:, 1] > 2.05)])
    on = lambda f, d: lambda x, z: np.stack([x, f(x, z) + d, z], 1)
    outline = lambda w0, z0, w1, z1, r: rounded([(-w0, z0), (w0, z0), (w1, z1), (-w1, z1)], r)
    # one wide grille with a body-coloured bar, instead of Pontiac's two nostrils
    around, hole = panel(outline(0.39, 0.605, 0.40, 0.765, 0.03), [outline(0.345, 0.62, 0.375, 0.745, 0.025)], on(front, -0.012), (0, -1, 0.2))
    add("nose", "paint", around)
    add("grille", "dark", hole)
    add("bar", "paint", *panel(outline(0.36, 0.668, 0.365, 0.700, 0.008), [], on(front, -0.020), (0, -1, 0.2)))
    add("bowtie", "gold", *panel(BOWTIE * (0.080, 0.050) + (0, 0.684), [], on(front, -0.028), (0, -1, 0.2)))
    add("bowtie_rear", "gold", *panel(BOWTIE * (0.070, 0.044) + (0, 0.955), [], on(rear, 0.010), (0, 1, 0.2)))
    add("wing", "paint", wing(0.62, 2.10, 1.225, 0.20, 1.02, 0.52))
    recolour(mat, "cloth", "seat", (0.030, 0.030, 0.033))
    for i, (look, s) in enumerate(cabin(root, mat, "audi_s5_2010", named="interior")):
        add(f"cabin{i}", "cloth" if look == "seat" else look, moved(s, (1.0, 0.97, 1.0), (0, -0.03, 0.05)))
    add("lining", "dash", lining(join(raw[3], raw[16]), -1.05, 1.8), cabin_floor(-1.0, 1.65, 0.76))
    wheels(add, (-WB / 2, WB / 2), 0.3185, ("rubber", car_tyre(TYRE_R, 0.215, 0.240), 0.735), ("steel", brake(0.150), 0.690), *rims(0.242, "five", 5, 0.727))
    add("wells", "dark", housings((-WB / 2, WB / 2), 0.80, TYRE_R * 1.1, TYRE_R))
    return out
