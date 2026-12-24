"""2006 Lexus IS250. The source has no cabin: seats, dashboard and trim are the Mercedes E320's. Its tyre came from a game and is replaced."""
import numpy as np
from convert import adder, brake, cabin, cabin_floor, car_tyre, lining, load, moved, place, wheels
from meshkit import Soup, join
from skin import box, worn
from moving import doors

PAINT = ((0.36, 0.37, 0.38), 0.80, 0.30)
LOOK = {"": "paint", "glass": "lens_clear", "underbody": "dark", "chrome": "chrome", "raceparts": "trim", "black": "trim",
        "rearlights": "lens_red", "rearlights_glow": "lens_red", "rearlights_light": "lens_red", "redglass": "lens_red",
        "rearlights_brakeglow": "lens_red", "foglights_red": "lens_red", "rearlights_raceparts": "lens_red",
        "indicator_L_orange": "lens_amber", "indicator_R_orange": "lens_amber", "reverselights": "reflector",
        "frontlights": "reflector", "frontlights2": "reflector", "indicator": "lens_amber", "indicator_L": "reflector",
        "indicator_R": "reflector", "foglights": "reflector", "mirror": "chrome", "grey": "alloy"}
PAINT_SHADE = 0.6                                                # the folded lips of the doors would be black
WB, TYRE_R = 2.730, 0.319


def build(root, mat):
    raw = [(s, m.name.replace("am5eunew1", "").lstrip("_")) for s, m in load(root, "lexus-is250").values()]
    loose = lambda s: np.abs(s.P[:, 1]).max() < 0.33 and s.P[:, 2].max() < 0.33      # the one wheel, at the origin
    rim = [(LOOK[m], s) for s, m in raw if loose(s) and m != "tire_01a"]
    raw = [(s, m) for s, m in raw if not loose(s) and not (m == "underbody" and s.box()[0][2] > 0.79 and s.box()[1][0] < 0.6)]
    k = place([s for s, _ in raw], -1.405, 1.322, 0.030, 0.0, WB)
    out, add = adder(mat)
    for i, (s, m) in enumerate(raw):
        if m == "glass":
            high = s.P[s.F].mean(1)[:, 2] > 0.98
            for part, look in ((high, "glass"), (~high, "lens_clear")):
                add(f"glass{i}{look}", look, Soup(s.P, s.N, s.F[part]))
        else:
            grip = np.zeros(len(s.F), bool)
            if LOOK[m] == "trim":                                # the door handles belong in the body's colour
                c = s.P[s.F].mean(1)
                grip = (np.abs(c[:, 0]) > 0.80) & (np.abs(c[:, 2] - 0.92) < 0.05) & (np.abs(c[:, 1] - 0.64) < 0.66)
            add(f"{m}{i}", LOOK[m], Soup(s.P, s.N, s.F[~grip]))
            add(f"{m}{i}grip", "paint", Soup(s.P, s.N, s.F[grip]))
    for i, (look, s) in enumerate(cabin(root, mat, "mercedes_e320_wagon_2004")):
        add(f"cabin{i}", look, moved(s, (0.93, 0.95, 1.0), (0, 0.0, 0.06)))
    body = join(*[Soup(s.P, s.N, s.F) for s, m in raw if m == ""])
    add("lining", "dash", lining(body, -0.85, 1.9), cabin_floor(-0.85, 1.7, 0.74))
    wheels(add, (-WB / 2, WB / 2), TYRE_R, ("rubber", car_tyre(TYRE_R, 0.225, 0.232, "road"), 0.765), ("steel", brake(0.150), 0.715),
           *[(m, Soup(s.P, s.N, s.F), 0.733) for m, s in rim])
    skin = worn(out)
    add("fuel", "dark", skin.line("left", box(1.475, 0.908, 1.667, 1.028, 0.026), 0.003, True))
    skin.plate(add, "IS 250", "rear", (0, 0.818))
    return out


def MOVES(car, mat):
    post = [(0.35, 0.2875), (0.32, 0.55), (0.3175, 0.725), (0.33, 0.95), (0.3375, 1.025), (0.4075, 1.385)]
    front = [(-0.675, 1.0125), (-0.725, 0.9625), (-0.78, 0.895), (-0.805, 0.70), (-0.7875, 0.45), (-0.7625, 0.2875), *post, (0.375, 1.397), (0.05, 1.377), (-0.225, 1.280), (-0.455, 1.160)]
    rear = [*post, (0.65, 1.392), (0.90, 1.360), (1.05, 1.315), (1.25, 1.2225), (1.2875, 1.205), (1.3375, 1.17), (1.36, 1.10), (1.3375, 0.975), (1.275, 0.85), (1.175, 0.7375),
            (1.05, 0.6125), (0.975, 0.475), (0.9125, 0.35), (0.85, 0.30), (0.40, 0.2825)]
    doors(car, mat, shapes=[front, rear], cut={"lining": 0.15, "underbody43": lambda P: np.where((P[:, 2] > 1.0) | (P[:, 1] > 0.9), 0.12, 0.40)})
