"""2022 Honda Fury, from an unbranded chopper of the same shape: long raked fork, high neck, fat rear tyre. Its backrest is
left out. The engine is not Honda's and it has chain drive where the Fury has a shaft."""
import numpy as np
from convert import adder, dressed, number_plate, recolour, retyred, stand
from meshkit import Soup, faced, join
from skin import bullet, grid, mirrors, rod, worn

VIEW = (8.2, 0.60)
PAINT = ((0.110, 0.003, 0.004), 0.45, 0.25)
A = "New_Game_Object_mat0__Instance__0"
NAMES = {"New_Game_Object_MaterialStandart": "chrome", **{f"{A}.{i:03}": "trim" for i in range(1, 39)}, A: "rubber", A + ".014": "rubber",
         A + ".001": "paint", A + ".002": "paint", A + ".008": "paint", A + ".003": "saddle"}
OTHER = {"006": "trim", "139": "reflector", "190": None,           # frame, headlamp, backrest
         "188": None, "189": None, "001": None, "187": None}       # wire spokes: the Fury has cast wheels


def cast(centre, rim, half):
    """Nine tapering spokes from hub to rim, on both sides of the wheel's middle."""
    out = []
    for i in range(9):
        a = 2 * np.pi * i / 9
        d, e, x = np.array((0, np.cos(a), np.sin(a))), np.array((0, -np.sin(a), np.cos(a))), np.array((1.0, 0, 0))
        ring = [[d * r + e * u * w + x * v * t for u, v in ((-1, -0.4), (-0.4, -1), (0.4, -1), (1, -0.4), (1, 0.4), (0.4, 1), (-0.4, 1), (-1, 0.4), (-1, -0.4))]
                for r, w, t in ((0.030, 0.021, half), (rim * 0.35, 0.013, half * 0.75), (rim * 0.75, 0.010, half * 0.62), (rim * 0.93, 0.013, half * 0.8), (rim, 0.022, half))]
        P = np.array(ring).reshape(-1, 3)
        out.append(grid(P, 5, 9, P - d * (P @ d)[:, None]))
    s = join(*out)
    return Soup(s.P + centre, s.N, s.F)


def mudguard(centre, r, half, a0, a1):
    """A rounded arch over a wheel, a0 to a1 degrees, 0 to the rear and 90 at the top. (outside, inside)"""
    a, u = (g.ravel() for g in np.meshgrid(np.radians(np.linspace(a0, a1, 49)), np.linspace(-1, 1, 21)))
    ends = np.clip((np.degrees(a) - a0) / 6, 0, 1) * np.clip((a1 - np.degrees(a)) / 6, 0, 1)
    def shell(g):
        q = r - g - 0.055 * np.abs(u) ** 4 - 0.010 * (1 - ends)
        P = np.column_stack([u * (half - g), q * np.cos(a), q * np.sin(a)])
        return P
    out = grid(shell(0), 21, 49, np.column_stack([u * 0.6, np.cos(a), np.sin(a)]))
    inn = grid(shell(0.003), 21, 49, -np.column_stack([u * 0.6, np.cos(a), np.sin(a)]))
    return [Soup(s.P + centre, s.N, s.F) for s in (out, inn)]


def build(root, mat):
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    raw = dressed(root, "chopper", mat, {}, NAMES, turn=2)
    stand(raw, 1.804)
    front = next(s for k, s, _ in raw if k == "rubber" and s.box()[0][1] < 0)
    lift = front.box()[0][2]
    for _, s, _ in raw:                                            # the source's front wheel hangs in the air
        s.P[:, 2] -= lift * np.clip(0.5 - s.P[:, 1] / 1.804, 0, 1)
    tyres = retyred([s for k, s, _ in raw if k == "rubber"], "cruiser")
    raw = [p for p in raw if p[0] != "rubber"]
    out, add = adder(mat)
    add("tyres", "rubber", *tyres)
    for kind, s, n in raw:
        kind = OTHER.get(n[-3:], kind) if "Standart" in n else kind
        if kind and not (kind == "paint" and s.box()[1][2] < 0.70):   # its mudguards cut into the tyres
            add(n, kind, s)
    front, rear = (0.026, -0.902, 0.291), (0.0, 0.902, 0.265)
    add("frontwheel", "alloy", cast(front, 0.243, 0.026))
    add("rearwheel", "alloy", cast(rear, 0.216, 0.060))
    for name, (outside, inside) in (("front", mudguard(front, 0.318, 0.066, -8, 112)), ("rear", mudguard(rear, 0.298, 0.128, 22, 168))):
        add(name + "guard", "paint", outside)
        add(name + "guardinside", "dark", inside)
    for i, z in enumerate((0.150, 0.235)):                         # the Fury's pair of long silencers on the right
        add(f"silencer{i}", "chrome", rod([(-0.195, 0.36, z - 0.03), (-0.205, 0.55, z), (-0.210, 1.00 + 0.06 * i, z + 0.055)], 0.036, 24))
        end, back = np.array((-0.210, 1.00 + 0.06 * i, z + 0.055)), np.array((0.005, -0.45, -0.055)) / 0.4534
        add(f"tip{i}", "dark", rod([end + back * 0.03, end + back * 0.01, end - back * 0.0015], 0.029, 24))     # the open end
    recolour(mat, "letters", "plate", (0.60, 0.60, 0.61))
    add("name1", "letters", worn(out).text("left", "HONDA", (0.00, 0.795), 0.150, -0.10, "arialbd"))
    add("name-1", "letters", worn(out).text("right", "HONDA", (0.00, 0.795), 0.150, -0.10, "arialbd"))
    mirrors(add, (0.200, -0.115, 0.985), (0.300, -0.130, 1.120), "chrome", (0.066, 0.040, 0.028), 0.006, 0.8)
    bullet(add, "signal", (0.110, -0.290, 0.770), (0.175, -0.300, 0.770), back=-1)
    bullet(add, "rearsignal", (0.110, 1.060, 0.440), (0.180, 1.090, 0.440))
    bullet(add, "tail", (0.0, 1.090, 0.480), (0.0, 1.150, 0.478), "lens_red", radius=0.034)
    number_plate(add, "FURY22", (0, 1.205, 0.352), (0, 1, 0.12), (0.178, 0.102))
    return out
