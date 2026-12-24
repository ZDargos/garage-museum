"""2026 GMC Sierra 1500 Denali, from a Sierra 2500 HD Denali of the same family, scaled to the 1500's wheelbase. Number
plates, stickers and tow hitch left out."""
import numpy as np
from convert import adder, dressed, front_clear, number_plate, stand
from meshkit import sweep
from skin import box, worn
from moving import doors, lid

PAINT = ((0.74, 0.74, 0.73), 0.0, 0.28)
PAINT_SHADE = 0.72
LOOK = {f"material_{k}": v for v, ks in {
    "paint": (0,), "trim": (2, 4, 3, 24, 39, 28, 33, 23, 55, 17, 32, 13, 59, 61, 25, 62, 5, 12), "dash": (22, 8, 60, 57, 65, 64, 66),
    "dark": (9, 1, 54, 51, 52), "chrome": (16, 7, 10, 14, 6, 11, 70, 21, 76, 79, 81, 82), "steel": (53, 93), "alloy": (92, 94, 95, 96), "rubber": (91,),
    "lens_red": (19, 73, 74, 80, 83), "lens_amber": (72,), "privacy": (77, 84), None: (71, 46, 26, 18, 78, 85, 86, 87, 88, 89, 90)}.items() for k in ks}


def build(root, mat):
    raw = dressed(root, "gmc-sierra-hd", mat, LOOK, dict.fromkeys(("Object_678", "Object_680", "Object_710")))
    d = np.array([6.9, 12.65]) / np.hypot(6.9, 12.65)               # the source stands at an angle
    R = np.array([(-d[1], d[0], 0), (-d[0], -d[1], 0), (0, 0, 1)])
    for _, s, _ in raw:
        s.P, s.N = s.P @ R.T, s.N @ R.T
    stand(raw, 3.745, "truck")
    out, add = adder(mat)
    for kind, s, n in raw:
        if kind == "privacy":
            front_clear(add, n, s, 0.10)
            continue
        if kind == "trim":                                          # "Denali HD" on the front doors
            s = s.faces(lambda c: (np.abs(c[:, 0]) < 0.85) | (c[:, 1] < -1.25) | (c[:, 1] > 0) | (c[:, 2] < 0.70) | (c[:, 2] > 0.92))
        if kind != "paint":                                         # the heavy truck's roof lamps; the aerial at x 0.44 stays
            s = s.faces(lambda c: (c[:, 2] < 1.78) | (c[:, 1] < -0.80) | (c[:, 1] > -0.45) | (np.abs(c[:, 0] - 0.44) < 0.050) | (np.abs(c[:, 0]) > 0.60))
        if kind == "lens_red":                                      # the 1500 Denali wears its GMC letters in black
            letters = lambda c: (np.abs(c[:, 0]) < 0.40) & (np.abs(c[:, 1]) > 2.4) & (c[:, 2] < 1.5)
            add(n + " letters", "trim", s.faces(letters))
            s = s.faces(lambda c: ~letters(c))
        if kind == "chrome":                                        # torn lettering on the tailgate, set anew below
            s = s.faces(lambda c: (c[:, 1] < 2.7) | ~((c[:, 2] > 0.925) & (c[:, 2] < 1.005) & (np.abs(c[:, 0]) < 0.24) | (c[:, 2] > 0.805) & (c[:, 2] < 0.865) & (c[:, 0] < -0.42)))
            s = s.clip(lambda P: np.max([P[:, 2] - 0.605, np.abs(P[:, 0]) - 0.80, 2.7 - P[:, 1]], 0))     # its lower edge tore where the hitch was
        add(n, kind, s.faces(lambda c: (c[:, 1] < 2.75) | (np.abs(c[:, 0]) > 0.15) | (c[:, 2] > 0.68)))      # no hitch
    skin = worn(out)
    add("names", "trim", skin.text("rear", "D E N A L I", (0, 0.985), 0.34, font="arialbd", lift=0.004),
        skin.text("rear", "S I E R R A", (-0.575, 0.838), 0.22, font="arialbd", lift=0.004))
    x = np.linspace(-0.79, 0.79, 41)
    y = np.interp(np.abs(x), (0, 0.55, 0.65, 0.72, 0.79), (2.990, 2.985, 2.972, 2.950, 2.915))
    add("bumper_step", "trim", sweep(np.column_stack([x, y, 0 * x + 0.555]), box(-0.020, -0.055, 0.020, 0.058, 0.010, 0.004)))
    number_plate(add, "DENALI", (0, 2.975, 0.697), (0, 1, 0))
    add("fuel", "dark", skin.line("left", box(1.00, 0.88, 1.18, 1.045, 0.020), 0.003, True))
    return out


def MOVES(car, mat):
    doors(car, mat, thick=0.26, never=lambda p, name: max(-p["lo"][0], p["hi"][0]) < 0.71       # seats and belts, up against them
          or p["hi"][2] - p["lo"][2] > 0.8 and p["hi"][1] - p["lo"][1] < 0.3
          or p["o"].name[7:].isdigit() and 356 <= int(p["o"].name[7:]) <= 481 and p["look"].name == "dash" and p["hi"][1] < -1.0)      # the ends of the dashboard
    lid(car, mat, "tailgate", (-0.77, 2.82, 0.72), (0.77, 3.04, 1.41), (0.81, 2.92), -1.5, (0, -1, 0), back=None, thick=0.2)
