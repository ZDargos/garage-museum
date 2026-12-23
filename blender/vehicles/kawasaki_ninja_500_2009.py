"""2009 Kawasaki Ninja 500R, from a 1991 Honda CBR600F2 of the same size and layout: repainted in Candy Plasma
Blue, Honda markings removed, Kawasaki lettering added, wheels black.

The source is one fused 1.5M-triangle mesh. Thin it out first (from the project folder, gltf-transform CLI):
  weld     assets/original/honda-cbr600f2-1991/model.glb  a.glb
  join     a.glb  b.glb
  simplify b.glb  assets/original/honda-cbr600f2-1991-small/model.glb --ratio 0.13 --error 0.002
"""
import bpy
import numpy as np
from convert import adder, load, picture, pixels, retyred, textured
from meshkit import Soup

VIEW = (8.2, 0.60)
WB, SIZE = 1.435, 4096                                 # painted at 4096, saved at 2048 for smooth edges
BLUE, GREY, WHITE = (0.030, 0.150, 0.560), (0.085, 0.090, 0.100), (0.86, 0.87, 0.88)   # sRGB
FRONT, REAR = (-0.387, 0.166), (0.4007, 0.158)            # axles in the source, (y, z)


def positions(s):
    """Where on the bike every texture pixel lies, with the way it faces; NaN where the texture is unused."""
    n = 22
    a, b = np.meshgrid(np.arange(n), np.arange(n))
    a, b = (a.ravel() + 0.33) / n, (b.ravel() + 0.33) / n
    k = a + b < 1
    w = np.stack([1 - a[k] - b[k], a[k], b[k]], 1)
    out = np.full((SIZE, SIZE, 6), np.nan, np.float32)
    for f in np.array_split(s.F, 40):
        uv = np.einsum("kc,fcd->fkd", w, s.U[f]).reshape(-1, 2) % 1 * SIZE
        i, j = uv[:, 1].astype(int) % SIZE, uv[:, 0].astype(int) % SIZE
        out[i, j, :3] = np.einsum("kc,fcd->fkd", w, s.P[f]).reshape(-1, 3)
        out[i, j, 3:] = np.einsum("kc,fcd->fkd", w, s.N[f]).reshape(-1, 3)
    for _ in range(5):                                    # bleed past the edges of each patch
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
            gap = np.isnan(out[..., 0])
            out[gap] = np.roll(out, d, ax)[gap]
    return out


def lettering(text, y, z, length, slope, P):
    """Mask of the pixels covered by text centred at (y, z) on both sides of the bike."""
    c = bpy.data.curves.new(text, "FONT")
    c.body, c.font = text, bpy.data.fonts.load(r"C:\Windows\Fonts\arialbi.ttf")
    o = bpy.data.objects.new(text, c)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    me.calc_loop_triangles()
    V = np.array([v.co[:2] for v in me.vertices])
    T = np.array([t.vertices[:] for t in me.loop_triangles])
    bpy.data.objects.remove(o)
    lo, hi = V.min(0), V.max(0)
    V = (V - (lo + hi) / 2) / (hi[0] - lo[0])            # one unit long
    res = 1200
    img = np.zeros((res // 2, res), bool)
    gy, gx = np.mgrid[0:res // 2, 0:res]
    gx, gy = gx / res - 0.5, gy / res - 0.25
    for a, b, d in V[T]:
        s = [(q[0] - p[0]) * (gy - p[1]) - (q[1] - p[1]) * (gx - p[0]) for p, q in ((a, b), (b, d), (d, a))]
        img |= (np.min(s, 0) >= 0) | (np.max(s, 0) <= 0)
    side = np.where(P[..., 0] > 0, 1, -1)
    dy, dz = (P[..., 1] - y), (P[..., 2] - z)
    along, up = (dy + dz * slope) * side / length, (dz - dy * slope) / length
    i, j = np.nan_to_num((up + 0.25) * res, nan=-1).astype(int), np.nan_to_num((along + 0.5) * res, nan=-1).astype(int)
    ok = (i >= 0) & (i < res // 2) & (j >= 0) & (j < res) & (np.abs(P[..., 3]) > 0.35)
    return ok & img[np.clip(i, 0, res // 2 - 1), np.clip(j, 0, res - 1)]


def inside(y, z, corners):
    hit = np.zeros(y.shape, bool)
    for (y0, z0), (y1, z1) in zip(corners, corners[1:] + corners[:1]):
        with np.errstate(divide="ignore", invalid="ignore"):
            hit ^= ((z0 > z) != (z1 > z)) & (y < (y1 - y0) * (z - z0) / (z1 - z0) + y0)
    return hit


def exhaust(x, y, z):
    """The silencer on the right, a tilted cylinder."""
    along, off = (y - 0.14) * 0.881 + (z - 0.10) * 0.473, (z - 0.10) * 0.881 - (y - 0.14) * 0.473
    return (x < -0.075) & (along > 0.08) & (np.abs(off) < 0.05)


# side view outlines (y, z) of everything that is bodywork
BODY = [[(-0.43, 0.42), (-0.40, 0.56), (-0.33, 0.60), (-0.29, 0.47), (-0.19, 0.50), (-0.09, 0.575), (0.03, 0.575), (0.08, 0.53),
         (0.13, 0.44), (0.31, 0.51), (0.50, 0.56), (0.60, 0.56), (0.55, 0.49), (0.36, 0.38), (0.20, 0.33), (0.10, 0.33),
         (0.07, 0.30), (0.03, 0.22), (0.17, 0.12), (0.15, 0.08), (-0.24, 0.08), (-0.26, 0.24), (-0.36, 0.36)]]
TAIL_LAMP = [(0.525, 0.49), (0.525, 0.56), (0.60, 0.56), (0.60, 0.49)]


def build(root, mat):
    s = next(iter(load(root, "honda-cbr600f2-1991-small", turn=3).values()))[0]
    img = {i: pixels(bpy.data.images[f"Image_{i}"])[..., :3] for i in (0, 1)}
    base, surf = img[0].copy(), img[1]
    P = positions(s)
    x, y, z = np.abs(P[..., 0]), P[..., 1], P[..., 2]
    r, g, b = base[..., 0], base[..., 1], base[..., 2]
    hi, lo = base.max(2), base.min(2)
    rf, rr = np.hypot(y - FRONT[0], z - FRONT[1]), np.hypot(y - REAR[0], z - REAR[1])
    wheel = ((rf < 0.150) | (rr < 0.165)) & (x < 0.045)

    outline = np.any([inside(y, z, c) for c in BODY], 0)
    amber = (r > 0.35) & (g - b > 0.12) & ((z < 0.415) & (y < -0.2) & (y > -0.36) & (x > 0.085) | (y > 0.45) & (z < 0.46))
    red = (r - g > 0.12) & (r > 0.2) & ~amber
    faint = (r - g > 0.05) & (r > 0.12) & outline & ~amber & ((z < 0.56) | (x < 0.13))   # edges of the red panels
    pale = (hi > 0.42) & (hi - lo < 0.30)
    print_ = (b > 0.25) & (b > r * 1.12)                       # blue Honda lettering
    lamp = inside(y, z, TAIL_LAMP) & red
    light = (x < 0.067) & (y < -0.36) & (z > 0.425) & (z < 0.497) & (r - g < 0.10) & (hi > 0.12)
    body = ((red & (z > 0.10)) | ((pale | print_ | faint) & outline & ~wheel)) & ~lamp & ~light & (y < 0.60)
    body &= ~((z < 0.36) & (y > 0.40)) & ~(wheel & (z < 0.30)) # silencer tip and rear indicators
    screen = (z > 0.565) & (y < -0.24) & (x < 0.13) & ~body & (P[..., 3] ** 2 < 0.8)

    # graphite band sweeping down the fairing, and the lower edge of the tail
    line = 0.5 * (y + 0.24)
    band = (y < 0.07) & (z > 0.115 + line) & (z < 0.155 + line)
    tail = (y > 0.12) & (z < 0.375 + 0.36 * (y - 0.12))
    out = base.copy()
    plain = ~(amber | lamp)
    out[plain] = out[plain] * 0.15 + out[plain].mean(1, keepdims=True) * 0.85     # takes the rust tint off
    rim = wheel & (hi > 0.45) & (hi - lo < 0.25)
    out[rim] *= 0.06
    out[screen] = 0.05
    pipe = exhaust(P[..., 0], y, z) & (hi > 0.2)
    out[pipe] = 0.62 + 0.25 * out[pipe]
    out[light] = 0.45 + 0.5 * out[light]
    out[body] = BLUE
    out[body & (band | tail)] = GREY
    for t in (("Kawasaki", -0.045, 0.492, 0.200, 0.0), ("Ninja", -0.125, 0.268, 0.150, 0.25)):
        out[lettering(*t, P) & body] = WHITE
    rough, metal = surf[..., 1].copy(), surf[..., 2].copy()
    for where, ro, me in ((body, 0.30, 0.35), (rim, 0.35, 0.0), (screen, 0.06, 0.0), (pipe, 0.16, 1.0), (light, 0.12, 0.3)):
        rough[where], metal[where] = ro, me
    half = lambda a: a.reshape(SIZE // 2, 2, SIZE // 2, 2, 3).mean((1, 3))
    maps = picture("ninja", half(out)), picture("ninja_surface", half(np.dstack([np.ones_like(rough), rough, metal]))[::2, ::2], True)
    mat["fairing"], mat["bike"] = textured("fairing", *maps, coat=1.0), textured("bike", *maps)

    uv = s.U[s.F].mean(1) % 1 * SIZE
    painted, clear = [m[uv[:, 1].astype(int) % SIZE, uv[:, 0].astype(int) % SIZE] for m in (body | light | lamp, screen)]
    c = s.P[s.F].mean(1)
    silencer = exhaust(*c.T)
    # to metres, both wheels on the ground
    k, tilt = WB / (REAR[0] - FRONT[0]), (FRONT[1] - 0.158 - (REAR[1] - 0.158)) / (REAR[0] - FRONT[0])
    mid = (FRONT[0] + REAR[0]) / 2
    for q, o in ((s.P, mid), (s.N, 0.0)):
        q[:, 1], q[:, 2] = q[:, 1] - o + tilt * -q[:, 2], q[:, 2] + tilt * (q[:, 1] - o)
    s.P *= k
    s.P[:, 2] -= np.quantile(s.P[:, 2], 0.0002)
    c = s.P[s.F].mean(1)                                       # the scan's smooth tyres give way to ones with tread
    tyre = np.zeros(len(c), bool)
    for y0, z0 in ((-WB / 2, s.P[:, 2].min() + 0.300), (WB / 2, s.P[:, 2].min() + 0.300)):
        r = np.hypot(c[:, 1] - y0, c[:, 2] - z0)
        tyre |= (r > 0.226) & (r < 0.306) & (np.abs(c[:, 0]) < 0.085) & ~painted
    out, add = adder(mat)
    add("tyres", "rubber", *retyred([Soup(s.P, s.N, s.F[tyre]).compact()], "sport"))
    painted, clear, rest = painted & ~tyre, clear & ~tyre, ~painted & ~clear & ~tyre
    add("screen", "screen", Soup(s.P, s.N, s.F[clear]).compact())
    add("fairing", "fairing", Soup(s.P, s.N, s.F[painted], s.U).compact())
    add("bike", "bike", Soup(s.P, s.N, s.F[rest], s.U).compact())
    add("silencer", "bike", Soup(s.P, s.N, s.F[silencer & ~painted], s.U).compact().mirrored())   # the Ninja has one each side
    return out
