"""2003 Mitsubishi Eclipse GT, from a low-polygon model: rounded off, repainted, new tyres.
Its panel gaps, lamps and windows are drawn in the texture; there is no cabin."""
import bpy
import numpy as np
from convert import adder, disc, housings, load, picture, pixels, place, road_tyre, rounder, textured
from meshkit import Soup

SILVER = (0.61, 0.62, 0.635)       # sRGB
WB = 2.560


def build(root, mat):
    raw = load(root, "mitsubishi-eclipse-2003")
    body = next(s for n, (s, _) in raw.items() if "eclipse" in n)
    acc = next(s for n, (s, _) in raw.items() if "wheels" in n)
    # --- texture: every pixel is paint red plus neutral, so the red can be swapped for silver exactly ---
    px = pixels(bpy.data.images["Image_0"])[..., :3].copy()
    px[697:781, 350:498] = 0.62                                       # blank plate
    px[627:646, 581:611] = px[650, 581:611]                           # GTS to GT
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
    glass = (px.max(2) < 0.42) & (px.max(2) > 0.11) & (red < 0.05)
    base[glass] = (0.025, 0.028, 0.032)
    paint = np.clip(k / 0.35, 0, 1)
    dark = px.max(2) < 0.13
    rough = np.where(glass, 0.04, np.where(dark, 0.6, 0.15)) * (1 - paint) + 0.32 * paint
    mat["body"] = textured("body", picture("body", base), picture("body_surface", np.dstack([np.ones_like(k), rough, 0.75 * paint])[::2, ::2], True), coat=1.0)
    place([body, acc], -0.5, 0.52, 0.072, 0.0, WB)
    trim = pixels(bpy.data.images["Image_1"])[..., :3].copy()
    alloy = trim.max(2) > 0.3
    trim[alloy] = trim[alloy] * 0.7 + 0.28
    mat["fittings"] = textured("fittings", picture("fittings", trim), picture("fittings_surface", np.dstack([np.ones(alloy.shape), np.where(alloy, 0.3, 0.5), alloy * 1.0]), True))
    out, add = adder(mat)
    add("body", "body", rounder(body, 2))
    rim, axle = 0.0775 * WB / 1.025, 0.1285 * WB / 1.025
    for i, p in enumerate(acc.parts()):
        lo, hi = p.box()
        if hi[2] < 0.8:                                               # wheels: keep the rim, drop the coarse tyre
            y = (lo[1] + hi[1]) / 2
            p = p.faces(lambda c: np.hypot(c[:, 1] - y, c[:, 2] - axle) < rim)
        add(f"fitting{i}", "fittings", p)
    x = 0.297 * WB / 1.025
    tyre, brake = road_tyre(axle, 0.215, rim * 0.985), disc(0.14)
    for sx in (1, -1):
        for y in (-WB / 2, WB / 2):
            for name, m, s, o in (("tyre", "rubber", tyre, 0), ("brake", "steel", brake, -0.03)):
                s = s if sx > 0 else s.mirrored()
                add(f"{name}{sx}{y:.0f}", m, Soup(s.P + (sx * (x + o), y, axle), s.N, s.F))
    add("wells", "dark", housings((-WB / 2, WB / 2), 0.80, axle * 1.1, axle))
    return out
