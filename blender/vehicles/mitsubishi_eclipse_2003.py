"""2003 Mitsubishi Eclipse GT, from a low-polygon model: rounded off, repainted, new tyres.
Its panel gaps and lamps are drawn in the texture. The painted windows are cut out and glazed, over the Audi S5's cabin. New wheels."""
import bpy
import numpy as np
from convert import adder, brake, cabin, cabin_floor, car_tyre, housings, lining, load, moved, picture, pixels, place, recolour, rims, rounder, textured, wheels
from meshkit import Soup, join
from skin import bent, mirrored, mitsubishi, pipe, ring, worn
from moving import doors

SILVER = (0.61, 0.62, 0.635)       # sRGB
WB = 2.560
SEAM = [(-0.70, 0.885), (-0.755, 0.75), (-0.768, 0.52), (-0.705, 0.315), (-0.4, 0.310), (0.15, 0.318), (0.42, 0.40), (0.555, 0.60), (0.545, 0.78), (0.505, 0.925)]     # the door's edge


def build(root, mat):
    raw = load(root, "mitsubishi-eclipse-2003")
    body = next(s for n, (s, _) in raw.items() if "eclipse" in n)
    acc = next(s for n, (s, _) in raw.items() if "wheels" in n)
    # --- texture: every pixel is paint red plus neutral, so the red can be swapped for silver exactly ---
    px = pixels(bpy.data.images["Image_0"])[..., :3].copy()
    px[697:781, 350:498] = 0.62                                       # blank plate
    def fade(r0, r1, c0, c1):                                         # its GTS and emblems give way to raised ones
        t = np.linspace(0, 1, r1 - r0)[:, None, None]
        px[r0:r1, c0:c1] = px[r0, c0:c1] * (1 - t) + px[r1, c0:c1] * t
    fade(622, 652, 530, 616)
    fade(586, 624, 400, 450)
    px[898:928, 1445:1475] = px[898:928, 1440:1441]
    h, w = px.shape[:2]
    v, u = np.mgrid[0:h, 0:w] / h
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    red = np.clip(r - (g + b) / 2, 0, 1)
    amber = np.clip((g - b) / np.maximum(r - b, 0.05) * 4 - 0.4, 0, 1)
    lamps = (u > 0.13) & (u < 0.25) & (v < 0.09)                      # red lamps stay red
    for row, col in ((slice(686, 718), slice(34, 61)), (slice(686, 718), slice(787, 814)), (slice(560, 578), slice(376, 472))):
        lamps[row, col] = True
    k = red * (1 - amber) * ~lamps
    base = px - np.stack([k, 0 * k, 0 * k], 2) + (k / 0.84)[..., None] * SILVER
    lampblack = (u < 0.42) & (v > 0.27) & (v < 0.33) & (px.max(2) < 0.2)
    px[lampblack] = 0.045                                             # one even black around the tail lamps
    glass = (px.max(2) < 0.42) & (px.max(2) > 0.11) & (red < 0.05)
    base[glass] = (0.025, 0.028, 0.032)
    paint = np.clip(k / 0.35, 0, 1)
    dark = (px.max(2) < 0.13) & ~lampblack & ~((u < 0.24) & (v < 0.09))
    rough = np.where(glass, 0.04, np.where(dark, 0.6, 0.15)) * (1 - paint) + 0.32 * paint
    mat["body"] = textured("body", picture("body", base), picture("body_surface", np.dstack([np.ones_like(k), rough, 0.75 * paint])[::2, ::2], True), coat=1.0)
    place([body, acc], -0.5, 0.52, 0.072, 0.0, WB)
    trim = pixels(bpy.data.images["Image_1"])[..., :3].copy()
    alloy = trim.max(2) > 0.3
    trim[alloy] = trim[alloy] * 0.7 + 0.28
    mat["fittings"] = textured("fittings", picture("fittings", trim), picture("fittings_surface", np.dstack([np.ones(alloy.shape), np.where(alloy, 0.3, 0.5), alloy * 1.0]), True))
    out, add = adder(mat)
    body = rounder(body, 2)
    soft = glass.astype(float)
    for ax in (0, 1):
        for _ in range(9):
            soft = (np.roll(soft, 1, ax) + soft + np.roll(soft, -1, ax)) / 3

    def pane(uv):                                                     # positive where the texture shows a window
        x, y = (uv[:, 0] % 1) * w - 0.5, (uv[:, 1] % 1) * h - 0.5
        i, j = np.floor(y).astype(int), np.floor(x).astype(int)
        fy, fx = y - i, x - j
        at = lambda a, b: soft[a % h, b % w]
        return (at(i, j) * (1 - fy) * (1 - fx) + at(i + 1, j) * fy * (1 - fx) + at(i, j + 1) * (1 - fy) * fx + at(i + 1, j + 1) * fy * fx) - 0.38
    c = body.P[body.F].mean(1)
    upper = (c[:, 2] > 0.80) & (c[:, 1] > -1.25) & (c[:, 1] < 1.75)
    part = lambda m: Soup(body.P, body.N, body.F[m], body.U).compact()
    cab, rest = part(upper), part(~upper)
    panes = cab.clip(pane, 0.012, by_uv=True)
    cab = cab.clip(lambda uv: -pane(uv), 0.012, by_uv=True)
    add("body", "body", cab, rest)
    add("windows", "glass", Soup(panes.P - panes.N * 0.004, panes.N, panes.F))
    recolour(mat, "cloth", "seat", (0.030, 0.030, 0.033))
    for i, (look, s) in enumerate(cabin(root, mat, "audi_s5_2010", named="interior")):
        add(f"cabin{i}", "cloth" if look == "seat" else look, moved(s, (0.95, 0.95, 0.97), (0, -0.04, -0.03)))
    plain = lambda s: Soup(s.P, s.N, s.F)
    add("lining", "dash", lining(join(plain(cab), plain(rest)), -1.1, 1.7), cabin_floor(-1.0, 1.55, 0.72))
    axle = 0.1285 * WB / 1.025
    recolour(mat, "shell", "paint", (0.33, 0.34, 0.355))
    for i, p in enumerate(acc.parts()):
        lo, hi = p.box()
        if hi[2] > 0.8:                                               # wipers and the like; the wheels are new
            add(f"fitting{i}", "shell" if max(-lo[0], hi[0]) > 0.86 else "fittings", p if max(-lo[0], hi[0]) <= 0.86 else plain(p))
    x = 0.297 * WB / 1.025
    wheels(add, (-WB / 2, WB / 2), axle, ("rubber", car_tyre(axle, 0.215, 0.229), x), ("steel", brake(0.140), x - 0.045), *rims(0.231, "star", 5, x - 0.008))
    add("wells", "dark", housings((-WB / 2, WB / 2), 0.80, axle * 1.1, axle))
    skin = worn(out, "rubber")
    for side in ("left", "right"):
        add("door" + side, "dark", skin.line(side, bent(SEAM, 2)))
    edge = bent([(0.715, -0.90), (0.755, -1.25), (0.745, -1.60), (0.700, -1.80)], 2)
    add("hood", "dark", skin.line("top", edge), skin.line("top", mirrored(edge)), skin.line("top", bent([(-0.47, -2.12), (-0.25, -2.158), (0, -2.168), (0.25, -2.158), (0.47, -2.12)], 2)))
    add("fuel", "dark", skin.line("right", ring(1.555, 0.890, 0.066, 0.056), closed=True))
    add("emblem", "chrome", mitsubishi(skin, "front", (0, 0.605), 0.080), mitsubishi(skin, "rear", (0, 0.875), 0.085))
    add("badgetext", "chrome", skin.text("rear", "GT", (-0.30, 0.828), 0.080), skin.text("rear", "ECLIPSE", (0.295, 0.828), 0.15, font="arialbd"))
    skin.plate(add, "ECLIPSE", "rear", (0, 0.622))
    for sx in (1, -1):
        add(f"rings{sx}", "steel", skin.line("rear", ring(sx * 0.565, 0.862, 0.050), 0.006, True), skin.line("front", ring(sx * 0.428, 0.355, 0.047), 0.007, True))
    tip, hole = pipe(0.475, 2.15, 0.318, 0.042, 0.30)
    add("tip", "chrome", tip)
    add("tiphole", "dark", hole)
    return out


def MOVES(car, mat):
    for p in [p for p in car.all if p["o"].name == "windows" and p["lo"][1] < 0 and p["hi"][1] > 0.8 and p["hi"][0] * p["lo"][0] > 0]:
        car.cut(p, lambda P: P[:, 1] - 0.505)          # the door's window and the one behind it are one pane
    doors(car, mat, framed=False, shapes=[[*bent(SEAM, 2), (0.505, 0.945), (-0.49, 0.915), (-0.66, 0.897)]], cut={"lining": 0.15})
