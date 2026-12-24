"""2003 Ford Mustang Cobra, from a low-polygon model of the 2000 Cobra R: rounded off, side pipes and race wing removed,
standard spoiler, lamps and tyres added."""
import numpy as np
from convert import adder, car_tyre, housings, lip, load, place, recolour, rounder, wheels
from meshkit import Soup, join, push, smooth
from skin import bent, box, mirrored, pipe, ring, worn
from moving import doors

PAINT = ((0.040, 0.043, 0.048), 0.75, 0.30)
WB, TYRE_R = 2.573, 0.325
SEAM = [(-0.60, 0.865), (-0.755, 0.80), (-0.800, 0.62), (-0.775, 0.30), (-0.70, 0.275), (0.52, 0.275), (0.605, 0.30), (0.650, 0.50), (0.665, 0.70), (0.655, 0.905)]     # the door's edge


def build(root, mat):
    raw = {n: Soup(s.P, s.N, s.F) for n, (s, _) in load(root, "ford-mustang-cobra-r").items()}
    a = np.arctan2(63.05, 79.0)                                  # the source stands at an angle
    R = np.array([(np.cos(a), -np.sin(a), 0), (np.sin(a), np.cos(a), 0), (0, 0, 1)])
    for s in raw.values():
        s.P, s.N = s.P @ R.T, s.N @ R.T
    place(list(raw.values()), -50.04, 51.085, -0.253, -0.71, WB)
    out, add = adder(mat)
    body = [p for p in raw["body_body_0"].parts() if not (p.box()[0][2] > 0.92 and p.box()[0][1] > 1.8)]
    shell = join(*body)
    shell = rounder(shell, 2)
    # the race car's splitter is drawn in under the bumper: nothing low down at the front reaches further out than the bumper does
    MID = (0, -1.55)
    polar = lambda P: (np.arctan2(P[:, 0] - MID[0], MID[1] - P[:, 1]), np.hypot(P[:, 0] - MID[0], P[:, 1] - MID[1]))
    t, r = polar(shell.P)
    grid = np.linspace(-1.8, 1.8, 61)
    band = (shell.P[:, 2] > 0.42) & (shell.P[:, 2] < 0.50) & (shell.P[:, 1] < -1.3)
    edge = np.array([r[band & (np.abs(t - g) < 0.06)].max(initial=0) for g in grid])
    edge = np.interp(grid, grid[edge > 0.5], edge[edge > 0.5])
    for s in (shell, raw["bottom_bottom_0"]):
        t, r = polar(s.P)
        most = np.interp(t, grid, edge) * (0.955 + 0.045 * smooth(0.20, 0.42, s.P[:, 2]))
        low = (s.P[:, 2] < 0.42) & (s.P[:, 1] < -1.50) & (r > most)
        k = np.where(low, most / np.maximum(r, 1e-6), 1)
        s.N[low] = s.N[low] * 0.3 + np.stack([np.sin(t), -np.cos(t), 0 * t], 1)[low]
        s.N /= np.linalg.norm(s.N, axis=1, keepdims=True)
        s.P[:, 0] = MID[0] + (s.P[:, 0] - MID[0]) * k
        s.P[:, 1] = MID[1] + (s.P[:, 1] - MID[1]) * k
    add("body", "paint", shell)
    for i, p in enumerate(raw["glass_glass_0"].parts()):
        add(f"glass{i}", "glass" if p.box()[1][2] > 0.8 else "lens_clear", rounder(p, 2))
    for i, p in enumerate(raw["plastic_plastic_lights_0"].parts()):
        lo, hi = p.box()
        x = max(abs(lo[0]), abs(hi[0]))
        look = "trim"
        if hi[1] < -1.7 and x > 0.55:                            # headlamps and fog lamps
            look = "trim"                                        # black insides
        elif lo[1] > 1.9 and x > 0.5:                            # three upright red segments in a dark frame
            q = rounder(p, 1)
            for j, (a, b) in enumerate(((0.462, 0.540), (0.556, 0.634), (0.650, 0.760))):
                add(f"tail{i}{j}", "lens_red", push(q.clip(lambda P: np.minimum(np.abs(P[:, 0]) - a, b - np.abs(P[:, 0]))), 0.003))
        elif lo[1] > 1.9:
            look = "lens_red"
        elif hi[2] > 1.2:
            look = "tint"                                        # window frames
        elif x > 0.85:
            look = "paint"                                       # mirror housings
        add(f"plastic{i}", look, rounder(p, 1))
    add("wipers", "trim", raw["wipers_plastic_lights_0"])
    add("inside", "dash", raw["door_interior001_void_0"])
    add("underneath", "dark", raw["bottom_bottom_0"])
    add("brakes", "steel", raw["brakes_brakes_0"])
    for i in (1, 2, 3, 4):
        add(f"rim{i}", "alloy", rounder(raw[f"wheel_0{i}_rim_0"], 1))
    add("spoiler", "paint", lip(0.68, 2.09, 0.985, 0.17, 0.060, 0.22, 0.90))
    wheels(add, (-WB / 2, WB / 2), TYRE_R, ("rubber", car_tyre(TYRE_R, 0.265, 0.236), 0.736))
    add("wells", "dark", housings((-WB / 2, WB / 2), 0.84, TYRE_R * 1.12, TYRE_R))
    skin = worn(out)
    for side in ("left", "right"):
        add("door" + side, "dark", skin.line(side, bent(SEAM, 2)))
        add("snake" + side, "chrome", skin.patch(side, bent([(-1.03, 0.640), (-0.995, 0.655), (-0.985, 0.735), (-1.005, 0.770), (-1.035, 0.745), (-1.020, 0.700)], 2, True), 0.004, 0.01))
        add("marker" + side, "lens_red", skin.patch(side, box(2.02, 0.470, 2.14, 0.500, 0.010)))
    add("fuel", "dark", skin.line("right", box(1.42, 0.715, 1.585, 0.870, 0.030), closed=True))
    mouth = [(-0.285, 0.632), (0.285, 0.632), (0.262, 0.560), (0.205, 0.522), (-0.205, 0.522), (-0.262, 0.560)]
    add("honeycomb", "trim", skin.grille("front", mouth, 0.034, 0.005, "honeycomb", 0.010))
    add("frontbadge", "chrome", skin.patch("front", bent([(-0.018, 0.535), (0.012, 0.540), (0.022, 0.580), (0.006, 0.622), (-0.022, 0.612), (-0.004, 0.580)], 2, True), 0.018, 0.01))
    slot = [(0.135, -1.600), (0.345, -1.535), (0.350, -1.505), (0.135, -1.560)]
    for i, p in enumerate((slot, mirrored(slot))):
        add(f"vent{i}", "dark", skin.patch("top", p, 0.0012, 0.02, edge=False))
    add("hood", "dark", *[skin.line("top", bent([(sx * 0.70, -0.92), (sx * 0.72, -1.30), (sx * 0.66, -1.75), (sx * 0.56, -2.02), (sx * 0.30, -2.13)], 2)) for sx in (1, -1)])
    add("word", "trim", skin.text("rear", "C O B R A", (0, 0.500), 0.62, font="arialbd", lift=0.0025))
    skin.plate(add, "SVT 03", "rear", (0, 0.735))
    recolour(mat, "blue", "trim", (0.005, 0.03, 0.22))
    add("oval", "blue", skin.patch("rear", ring(-0.39, 0.690, 0.036, 0.017), 0.004, 0.01))
    add("svt", "chrome", skin.text("rear", "SVT", (0.39, 0.690), 0.070, lift=0.004), skin.line("rear", ring(-0.39, 0.690, 0.038, 0.019), 0.003, True, 0.005))
    for sx in (1, -1):
        for a, r in ((0.365, 0.046), (0.485, 0.050)):
            add(f"bowl{sx}{a}", "reflector", skin.patch("front", ring(sx * a, 0.580, r, 0.036), 0.006, 0.012))
        add(f"corner{sx}", "lens_amber", skin.patch("front", bent([(sx * 0.590, 0.555), (sx * 0.690, 0.560), (sx * 0.680, 0.612), (sx * 0.590, 0.615)], 1, True), 0.006))
        add(f"fog{sx}", "reflector", skin.patch("front", ring(sx * 0.535, 0.295, 0.034), 0.006, 0.012))
        add(f"foglens{sx}", "lens_clear", skin.patch("front", ring(sx * 0.535, 0.295, 0.037), 0.009, 0.012))
        tip, hole = pipe(sx * 0.52, 2.27, 0.225, 0.040, 0.22)
        add(f"tip{sx}", "chrome", tip)
        add(f"tiphole{sx}", "dark", hole)
    return out


def MOVES(car, mat):
    seat = lambda p, name: p["o"].name == "inside" and max(abs(p["lo"][0]), abs(p["hi"][0])) < 0.70
    doors(car, mat, never=seat, framed=False, shapes=[[*bent(SEAM, 2), (0.655, 0.942), (-0.30, 0.913), (-0.52, 0.898)]], cut={"inside": 0.20, **{p["o"].name: 0.3 for p in car.all if p["look"].name == "tint"}})
