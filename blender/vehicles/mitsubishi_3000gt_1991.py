"""1991 Mitsubishi 3000GT VR-4, from a model of the Japanese version (the GTO): repainted, cleaned of its
painted-on dirt, with real windows and the left-hand-drive cabin of the later car."""
import bpy
import numpy as np
from convert import adder, cabin, cabin_floor, car_tyre, housings, lining, load, picture, pixels, place, textured, wheels as mount
from meshkit import Soup, join, push
from skin import bent, box, mirrored, uv_under, worn
from moving import doors, lamps

RED = (0.60, 0.028, 0.030)   # sRGB, as painted into the texture
PAINT = ((0.319, 0.0022, 0.0023), 0.0, 0.30)   # the same red, for the mirrors
WB, TYRE_R, RIM = 2.470, 0.330, 0.250


def parts(root, mat, paint=RED):
    """Soups in metres and their materials: body, glass (with lamps) and wheels."""
    raw = load(root, "mitsubishi-gto")
    by = {name.split("_")[0]: v for name, v in raw.items()}
    body, glass, wheels = (by[k][0] for k in ("car undercarrige", "windows", "tires"))
    place([body, glass, wheels], -46.0, 56.15, -0.356, -0.19, WB)
    for s in (body, glass, wheels):                    # the source sits slightly turned and tilted
        for a, b, e in ((0, 1, 0.0206), (0, 2, 0.006)):
            for q in (s.P, s.N):
                q[:, a], q[:, b] = q[:, a] + e * q[:, b], q[:, b] - e * q[:, a]
    img = lambda i: pixels(bpy.data.images[f"Image_{i}"])

    # body: columns right of 0.40 are all paint, apart from the badge, white marks and a black strip at the top
    base, surf = img(3)[..., :3].copy(), img(4)[..., :3].copy()
    h, w = base.shape[:2]
    v, u = np.mgrid[0:h, 0:w] / (h, w)[0]
    shade = np.clip(surf[..., 0], 0, 1)                # drawn-in panel gaps
    purple = base[..., 2] > base[..., 1] * 1.8
    area = ((u > 0.475) | purple) & (v < 0.975) & (base.min(2) < 0.45)
    base[area] = paint
    surf[area] = (1, 0.30, 0.0)
    q = uv_under(body, "rear", (-0.86, -0.42), (0.700, 0.752))       # the blurred badge; raised lettering takes its place
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            at = ((q[:, 1] % 1) * h).astype(int) + dy, ((q[:, 0] % 1) * w).astype(int) + dx
            at = at[0] % h, at[1] % w
            base[at], surf[at], shade[at] = paint, (1, 0.30, 0.0), 1.0
    base *= (0.12 + 0.88 * shade ** 1.5)[..., None]
    mat["body"] = textured("body", picture("body", base), picture("body_surface", surf, True), coat=1.0)

    # lamps and windows: remove the GTO lettering from the tail panel
    lamp = img(0)[..., :3].copy()
    y0, y1, x0, x1 = int(0.905 * h), int(0.965 * h), int(0.415 * w), int(0.585 * w)
    lamp[y0:y1, x0:x1] = lamp[y0:y1, x0 - 6:x0 - 5]
    mat["lamps"] = textured("lamps", picture("lamps", lamp), coat=1.0, rough=0.15)

    metal, msurf = img(6)[..., :3].copy(), img(7)[..., :3].copy()
    red = metal[..., 0] > metal[..., 1] * 2
    metal[red], msurf[red] = (0.35, 0.35, 0.36), (1, 0.5, 0.8)
    rim = (metal.min(2) > 0.3) & ~red
    metal[rim] = metal[rim] * 0.6 + 0.36
    msurf[rim] = (1, 0.26, 1.0)
    mat["wheels"] = textured("wheels", picture("wheels", metal), picture("wheels_surface", msurf, True))
    c = glass.P[glass.F].mean(1)                       # lamps and windows share a mesh
    window = (c[:, 2] > 0.84) & (c[:, 1] > -1.15) & (c[:, 1] < 1.95)
    pick = lambda s, m: Soup(s.P, s.N, s.F[m], s.U).compact()
    return body, pick(glass, ~window), pick(glass, window), wheels


def one_wheel(wheels):
    """The left front wheel, centred on its axle, at the right size, without its plain tyre."""
    w = wheels.faces(lambda c: (c[:, 0] > 0) & (c[:, 1] < 0)).compact()
    lo, hi = w.box()
    w.P = (w.P - (lo + hi) / 2) * TYRE_R / ((hi[2] - lo[2]) / 2)
    return w.faces(lambda c: np.hypot(c[:, 1], c[:, 2]) < RIM).compact()


def on_wheels(add, wheel):
    mount(add, (-WB / 2, WB / 2), TYRE_R, ("wheels", wheel, 0.775), ("rubber", car_tyre(TYRE_R, 0.235, RIM - 0.002), 0.775))
    add("wells", "dark", housings((-WB / 2, WB / 2), 0.80, 0.405, TYRE_R))


def build(root, mat, paint=RED):
    import mitsubishi_3000gt_1995 as second_gen
    body, lamps, window, wheels = parts(root, mat, paint)
    c, u = body.P[body.F].mean(1), body.U[body.F].mean(1)
    old_cabin = (u[:, 0] < 0.14) & (u[:, 1] > 0.68) & (u[:, 1] < 0.78) & (c[:, 2] > 0.3)       # right-hand drive
    shell = Soup(body.P, body.N, body.F[~old_cabin], body.U).compact()
    out, add = adder(mat)
    c, n = shell.P[shell.F].mean(1), shell.N[shell.F].mean(1)
    sill = (c[:, 2] < 0.27) & (np.abs(c[:, 0]) > 0.74) & (np.abs(c[:, 1]) < 0.86) & (np.abs(n[:, 0]) > 0.35)     # scuffed in the source
    chin = (c[:, 2] < 0.285) & (c[:, 1] < -1.55) & (n[:, 2] > -0.8)
    fresh = sill | chin
    add("body", "body", Soup(shell.P, shell.N, shell.F[~fresh], shell.U))
    add("fresh", "paint", Soup(shell.P, shell.N, shell.F[fresh]))
    add("lamps", "lamps", lamps)
    add("glass", "glass", Soup(window.P, window.N, window.F))
    for i, (look, s) in enumerate(cabin(root, mat, "mitsubishi_3000gt_1995", skip=("paint", "glass", "trim", "chrome", "alloy", "steel", "dark"),
                                        within=((-0.95, -1.0, 0.14), (0.95, 2.2, 1.35)))):
        add(f"cabin{i}", look, s)
    lined = Soup(shell.P, shell.N, shell.F)
    add("lining", "dash", lining(lined, -0.95, 1.9), cabin_floor(-0.95, 1.6, 0.74))
    on_wheels(add, one_wheel(wheels))
    # the source has no door mirrors; the later car's are the same shape
    later, glazed = second_gen.body(root), set()
    for i, m in ((14, "paint"), (15, "paint"), (16, "chrome")):
        for j, p in enumerate(later[i].parts()):
            lo, hi = p.box()
            if lo[2] > 0.83 and hi[1] < -0.2 and lo[1] > -0.5 and max(abs(lo[0]), abs(hi[0])) > 1.0:
                p.U = None
                if m == "chrome":                                          # each mirror glass is there twice
                    if (side := lo[0] > 0) in glazed:
                        continue
                    glazed.add(side)
                    p = push(p if p.N[:, 1].mean() > 0 else p.flipped(), 0.003)
                add(f"mirror{i}{j}", m, p)
    skin = worn(out)
    add("names", "plate" if paint is RED else "trim", skin.text("rear", "3000GT", (-0.565, 0.727), 0.175, font="arialbi", lift=0.006), *[skin.text("rear", "VR-4", (-0.735, 0.727), 0.085, font="arialbi", lift=0.006)] * (paint is RED))
    add("maker", "lens_red", skin.text("rear", "MITSUBISHI", (0, 0.835), 0.36, font="arialbd", lift=0.008))
    for sx in (1, -1):                                 # crisp edges for the painted lamps
        for k, (a, b) in enumerate(((0.300, 0.385), (0.425, 0.735))):
            add(f"lampedge{sx}{k}", "trim", skin.line("rear", box(*sorted((sx * a, sx * b))[:1], 0.785, sorted((sx * a, sx * b))[1], 0.882, 0.008), 0.004, True, 0.002))
        add(f"reverse{sx}", "reflector", skin.patch("rear", box(min(sx * 0.305, sx * 0.380), 0.790, max(sx * 0.305, sx * 0.380), 0.877, 0.006), 0.0015))
    skin.plate(add, "VR-4 91" if paint is RED else "3000GT", "rear", (0, 0.480))
    return out


def MOVES(car, mat):
    for p in [p for p in car.all if p["look"].name == "glass" and p["lo"][1] < -0.6 and p["hi"][1] > 0.8 and p["hi"][0] * p["lo"][0] > 0]:
        car.cut(p, lambda P: P[:, 1] - 0.655)          # the door's window and the one behind it are one pane
    doors(car, mat, framed=False)
    lamps(car, mat, [p for p in car.all if p["look"].name == "body" and p["lo"][1] > -2.02 and p["hi"][1] < -1.70 and p["lo"][2] > 0.6 and p["hi"][0] - p["lo"][0] < 0.35 and p["hi"][1] - p["lo"][1] > 0.2], 0.62)
