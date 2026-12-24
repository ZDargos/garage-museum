"""1995 Mitsubishi 3000GT SL, from a second-generation 3000GT. The source lacks one wheel and has aftermarket rims,
so all four wheels come from the 1991 model."""
import bpy
import numpy as np
import mitsubishi_3000gt_1991 as first_gen
from skin import bent, box, mirrored, mitsubishi, pipe, worn
from convert import adder, load, picture, pixels, place, textured
from moving import doors

PAINT = ((0.76, 0.76, 0.74), 0.0, 0.28)
WB = 2.470
# source object number -> palette material; 3 and 7 (gauges, engine) are not used
LOOK = {2: "reflector", 4: "dash", 6: "dark", 8: "trim", 9: "trim", 11: "dash", 12: "seat", 13: "paint", 14: "paint",
        15: "paint", 16: "trim", 17: "glass", 18: "trim"}


def body(root):
    raw = {int(n.split("_")[1]): s for n, (s, _) in load(root, "mitsubishi-3000gt-1999", turn=3).items()}
    place(list(raw.values()), -30.24, -20.14, 1.30, -8.21, WB)
    return raw


def build(root, mat, name="3000GT"):
    raw = body(root)
    lamp = pixels(bpy.data.images["Image_0"])[..., :3].copy()
    mat["lamps"] = textured("lamps", picture("lamps", lamp), coat=1.0, rough=0.15)
    out, add = adder(mat)
    for i, m in LOOK.items():
        s = raw[i]
        s.U = None
        if i == 16 and name != "3000GT":               # black lettering would vanish on the black car
            letters = lambda c: (c[:, 1] > 2.0) & (c[:, 2] > 0.755) & (c[:, 2] < 0.785)
            add("names", "plate", s.faces(letters))
            s = s.faces(lambda c: ~letters(c))
        add(f"{m}_{i}", m, s)
    signal = lambda c: (c[:, 1] < -1.5) & (np.abs(c[:, 0]) > 0.62)
    add("lamps", "lamps", raw[10].faces(lambda c: ~signal(c)))
    lens = raw[10].faces(signal)
    lens.U = None
    add("signals", "lens_amber", lens)
    raw[5].U = None                                    # what shows through the bumper openings
    add("radiator", "dark", raw[5].faces(lambda c: c[:, 1] < -1.6))
    first_gen.on_wheels(add, first_gen.one_wheel(first_gen.parts(root, mat)[3]))
    skin = worn(out)
    for side in ("left", "right"):
        add("door" + side, "dark", skin.line(side, bent([(-0.630, 0.890), (-0.685, 0.740), (-0.690, 0.570), (-0.605, 0.342), (-0.50, 0.340), (0.50, 0.340), (0.565, 0.350),
                                                         (0.630, 0.560), (0.690, 0.790), (0.672, 0.930)], 2), 0.003))
    add("fuel", "dark", skin.line("right", box(1.620, 0.692, 1.795, 0.832, 0.022), 0.003, True))
    add("emblem", "chrome", mitsubishi(skin, "front", (0, 0.555), 0.075))
    skin.plate(add, name, "rear", (0, 0.560))
    for sx in (1, -1):
        for x in (0.545, 0.635):
            tip, hole = pipe(sx * x, 2.20, 0.335, 0.036, 0.35)
            add(f"tip{sx}{x}", "chrome", tip)
            add(f"tiphole{sx}{x}", "dark", hole)
    return out



def MOVES(car, mat):
    doors(car, mat, framed=False, back=False, never=lambda p, name: p["hi"][2] > 1.24 and p["look"].name == "paint")
