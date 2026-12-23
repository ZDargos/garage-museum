"""Tyres with moulded tread, alloy wheels and brakes, made from scratch. Everything is centred on the axle and faces +X."""
import numpy as np
from meshkit import Soup, curve, dist, faced, join, lathe, offset, panel, push, resample, rounded, sweep, wall_of

# rows of tread blocks: (from, to) across the tyre as fractions of its half width, gap between blocks, offset, slant (both in pitches)
TREAD = {
    "sport": (40, 0.0070, [(0.60, 0.93, 0.13, 0.0, 0.55), (0.24, 0.53, 0.09, 0.4, 0.80), (-0.17, 0.17, 0.0, 0.0, 0.0),
                           (-0.53, -0.24, 0.09, 0.1, 0.80), (-0.93, -0.60, 0.13, 0.5, 0.55)]),
    "road": (62, 0.0075, [(0.64, 0.93, 0.16, 0.0, 0.25), (0.34, 0.58, 0.12, 0.5, 0.60), (0.05, 0.28, 0.07, 0.2, 0.45),
                          (-0.28, -0.05, 0.07, 0.7, 0.45), (-0.58, -0.34, 0.12, 0.0, 0.60), (-0.93, -0.64, 0.16, 0.5, 0.25)]),
    "truck": (46, 0.0105, [(0.62, 0.95, 0.20, 0.0, 0.12), (0.22, 0.55, 0.16, 0.5, 0.45), (-0.15, 0.15, 0.12, 0.2, -0.35),
                           (-0.55, -0.22, 0.16, 0.0, 0.45), (-0.95, -0.62, 0.20, 0.5, 0.12)]),
}


def turned(s, a):
    """The soup turned about the axle by a radians."""
    c, n = np.cos(a), np.sin(a)
    R = np.array([(1, 0, 0), (0, c, -n), (0, n, c)])
    return Soup(s.P @ R.T, s.N @ R.T, s.F)


def car_tyre(radius, width, rim, style="sport"):
    pitches, deep, rows = TREAD[style]
    h, side = width / 2, radius - rim
    crown = lambda x: radius - 0.0035 * (x / h) ** 2 - 0.016 * np.clip((np.abs(x) / h - 0.74) / 0.26, 0, 1) ** 2
    rib = [(0.985, 0.30), (1.0, 0.34), (0.985, 0.38), (1.0, 0.46), (0.998, 0.60), (0.992, 0.66), (0.980, 0.665), (0.968, 0.78)]
    wall = [(h * 0.78, rim), (h * 0.90, rim), (h * 0.945, rim + side * 0.10), (h * 0.925, rim + side * 0.13)]
    wall += [(h * a, rim + side * b) for a, b in rib] + [(h * 0.950, radius - 0.024), (h * 0.935, crown(h * 0.93) - deep)]
    floor = [(h * x, crown(h * x) - deep) for x in (0.6, 0.2)]
    half = wall + floor
    parts = [lathe((half + [(-x, r) for x, r in half[::-1]])[::-1], 72, crease=0.5)]
    blocks, step = [], 2 * np.pi / pitches
    for x0, x1, gap, phase, slant in rows:
        x0, x1 = x0 * h, x1 * h
        xs = np.linspace(x0, x1, 3)
        lean = slant * step * ((xs - x0) / (x1 - x0) - 0.5) * (1 if x0 >= 0 else -1)      # the grooves sweep back on both sides
        a0, a1 = lean, lean + step * (1 - gap)
        X = np.concatenate([xs, xs[::-1]])
        A = np.concatenate([a0, a1[::-1]]) + phase * step
        put = lambda r: np.stack([X, r * np.cos(A), r * np.sin(A)], 1)
        top, low = put(crown(X)), put(crown(X) - deep - 0.002)
        slope = (crown(X + 1e-4) - crown(X - 1e-4)) / 2e-4
        N = np.stack([-slope, np.cos(A), np.sin(A)], 1)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        blocks.append(Soup(top, N, [(0, 1, 4), (0, 4, 5), (1, 2, 3), (1, 3, 4)]))
        for i in range(6):
            j = (i + 1) % 6
            if gap == 0 and i in (2, 5):                         # a solid rib has no ends
                continue
            q = np.array([top[i], top[j], low[j], low[i]])
            n = np.cross(q[1] - q[0], q[3] - q[0])
            n *= np.sign(n @ (q.mean(0) - (top.mean(0) + low.mean(0)) / 2)) / np.linalg.norm(n)
            blocks.append(Soup(q, np.tile(n, (4, 1)), [(0, 1, 2), (0, 2, 3)]))
    pitch = join(*blocks)
    return faced(join(*parts, *[turned(pitch, k * step) for k in range(pitches)]))


def slash(points, width):
    """A groove along points (n, 2), pointed at both ends."""
    c = resample(np.array(points, float), 0.008)
    d = np.gradient(c, axis=0)
    n = np.stack([-d[:, 1], d[:, 0]], 1) / np.linalg.norm(d, axis=1, keepdims=True)
    w = width / 2 * np.sin(np.linspace(0.12, np.pi - 0.12, len(c)))[:, None] ** 0.5
    return np.concatenate([c + n * w, (c - n * w)[::-1]])


def bike_tyre(radius, width, rim, style="sport"):
    """Round in section, with grooves cut into it."""
    n = 13 if style == "sport" else 20
    h, deep, end = width / 2, 0.0038, 1.30
    drop = min(h * 0.80, (radius - rim) * 0.72)
    length = 2 * np.pi * radius / n
    span = h * end * 0.93                                        # half the way round the section
    ang = lambda s: s / span * end

    def skin(u, s):
        a, b = u / radius, ang(s)
        r = radius - drop * (1 - np.cos(b))
        return np.stack([h * np.sin(b) / np.sin(end), r * np.sin(a), r * np.cos(a)], 1)
    lines = [np.array([(u, s) for s in np.linspace(-span, span, 25)]) for u in (length / 2, -length / 2)]
    ends = np.linspace(-length / 2, length / 2, 9)
    outline = np.concatenate([lines[0][:-1], np.stack([ends[::-1], 0 * ends + span], 1)[:-1], lines[1][::-1][:-1], np.stack([ends, 0 * ends - span], 1)[:-1]])
    L = length
    if style == "sport":
        half = [slash([(-0.30 * L, 0.10 * span), (-0.12 * L, 0.32 * span), (0.02 * L, 0.52 * span), (0.10 * L, 0.80 * span)], 0.0075),
                slash([(0.16 * L, 0.24 * span), (0.30 * L, 0.46 * span), (0.36 * L, 0.70 * span)], 0.0065)]
        other = [slash([(0.13 * L, -0.06 * span), (-0.02 * L, -0.30 * span), (-0.13 * L, -0.52 * span), (-0.19 * L, -0.80 * span)][::-1], 0.0075),
                 slash([(0.36 * L, -0.22 * span), (0.24 * L, -0.44 * span), (0.18 * L, -0.70 * span)][::-1], 0.0065)]
        cuts = half + other
    else:
        cuts = [slash([(-0.32 * L, 0.05 * span), (0.0, 0.16 * span), (0.32 * L, 0.05 * span)], 0.0055),
                slash([(-0.32 * L, -0.12 * span), (0.0, -0.24 * span), (0.32 * L, -0.12 * span)], 0.0055),
                slash([(-0.10 * L, 0.32 * span), (0.10 * L, 0.55 * span), (0.02 * L, 0.80 * span)], 0.0070),
                slash([(0.10 * L, -0.38 * span), (-0.10 * L, -0.58 * span), (-0.02 * L, -0.82 * span)], 0.0070)]
    up = (0, 0, 1)
    solid, *floors = panel(outline, cuts, skin, up, 0.026)
    pitch = join(solid, *[push(f, -deep) for f in floors], *[wall_of(c, skin, up, -deep) for c in cuts])
    x1, r1 = h, radius - drop * (1 - np.cos(end))
    side = [(h * 0.62, rim), (h * 0.80, rim + 0.002), (h * 0.93, rim + (r1 - rim) * 0.35), (x1, r1)]
    wall = lathe(side[::-1], 72, crease=0.5)
    return faced(join(*[turned(pitch, k * 2 * np.pi / n) for k in range(n)], wall, wall.mirrored()))


def retyred(soups, style):
    """New tyres of the same size and in the same places as the ones in soups, whose tread is plain or missing."""
    c = np.concatenate([s.P[np.unique(s.F)] for s in soups])
    bike = np.abs(c[:, 0]).max() < 0.4
    mid, out = (c[:, 1].min() + c[:, 1].max()) / 2, []
    for end in (-1, 1):
        for sx in ((0,) if bike else (1, -1)):
            q = c[((c[:, 1] - mid) * end > 0) & (c[:, 0] * sx >= 0)]
            lo, hi = np.percentile(q, 0.1, axis=0), np.percentile(q, 99.9, axis=0)
            (x, y, z), radius = (lo + hi) / 2, (hi[1] - lo[1]) / 2
            z = max(z, radius)
            r = np.hypot(q[:, 1] - y, q[:, 2] - z)
            rim, width = np.percentile(r, 1), hi[0] - lo[0]
            print(f"NOTE tyre {end}{sx} radius {radius:.3f} width {width:.3f} rim {rim:.3f} x {x:.3f} z {z:.3f}")
            t = (bike_tyre if bike else car_tyre)(radius, width, rim, style)
            out.append(Soup(t.P + (x, y, z), t.N, t.F))
    return out


# windows between the spokes, drawn for a 17 inch wheel: angles in degrees, radii in metres
def windows(style):
    at = lambda r, a: (r * np.cos(np.radians(a)), r * np.sin(np.radians(a)))
    holes = []
    for k in range(5):
        c = 90 + 72 * k
        m = c + 36
        turn = lambda r, t: at(np.hypot(r, t), c + np.degrees(np.arctan2(t, r)))
        if style == "split":                                     # a slot inside each spoke
            holes.append(rounded([turn(0.102, -0.006), turn(0.198, -0.014), turn(0.198, 0.014), turn(0.102, 0.006)], [0.005, 0.006, 0.006, 0.005], 0.006))
        if style == "twin":                                      # ten slim spokes in pairs
            holes.append(rounded([turn(0.092, -0.008), turn(0.200, -0.027), turn(0.200, 0.027), turn(0.092, 0.008)], [0.007, 0.012, 0.012, 0.007], 0.006))
        inner, outer, low = {"split": (10, 24, 0.090), "twin": (12, 21, 0.088), "five": (18, 25, 0.090), "star": (17, 28, 0.086)}[style]
        holes.append(rounded([at(low, m - inner), *[at(0.195 if style == "five" else 0.200, m + outer * f) for f in (-1, -0.5, 0, 0.5, 1)], at(low, m + inner)], [0.010, 0.014, 0.05, 0.05, 0.05, 0.014, 0.010], 0.008))
    return holes


def alloy(radius=0.2290, style="split", lugs=6):
    """A cast wheel with five spokes: (metal, nuts, nut pockets). radius is that of the rim's edge."""
    at = lambda r, a: (r * np.cos(np.radians(a)), r * np.sin(np.radians(a)))
    holes = windows(style)
    depth = curve([0, 0.05, 0.075, 0.105, 0.150, 0.209], [0.074, 0.074, 0.072, 0.068, 0.072, 0.086])

    def face(y, z):
        q = np.stack([y, z], 1)
        d = np.min([dist(h, q, True) for h in holes], 0)
        return np.stack([depth(np.hypot(y, z)) - 0.006 * np.clip(1 - d / 0.010, 0, 1) ** 2, y, z], 1)
    a = np.linspace(0, 2 * np.pi, 97)[:-1]
    ring = 0.209 * np.stack([np.cos(a), np.sin(a)], 1)
    near = np.concatenate([offset(h, o) for h in holes for o in (0.0045, 0.0095)])
    metal = [panel(ring, holes, face, (1, 0, 0), 0.016, near)[0]] + [wall_of(h, face, (1, 0, 0), -0.028) for h in holes]
    metal.append(lathe([(0.102, 0.2290), (0.109, 0.2265), (0.110, 0.2220), (0.107, 0.2160), (0.086, 0.2088), (0.02, 0.200), (-0.10, 0.196)], 72))
    metal.append(lathe([(0.0745, 0.036), (0.081, 0.034), (0.083, 0.026), (0.0835, 0.0005)], 32))
    ring_r, k = 0.0698 if lugs > 5 else 0.0572, radius / 0.2290
    turn = lambda s, i: Soup(s.P + (0, *at(ring_r, 360 / lugs * i + 30)), s.N, s.F)
    nut = lathe([(0.070, 0.0105), (0.083, 0.0105), (0.086, 0.007), (0.086, 0.0005)], 12)
    pocket = lathe([(0.0745, 0.0155), (0.0745, 0.0005)], 24)
    size = lambda s: Soup(s.P * (1, k, k), s.N, s.F)
    return size(join(*[faced(m) for m in metal])), size(join(*[turn(nut, i) for i in range(lugs)])), size(join(*[turn(pocket, i) for i in range(lugs)]))


def brake(radius, x=0.0):
    """A vented disc on its hub, with a caliper towards the rear."""
    rotor = lathe([(x - 0.013, radius * 0.60), (x - 0.013, radius), (x - 0.003, radius), (x - 0.003, radius - 0.008), (x + 0.003, radius - 0.008),
                   (x + 0.003, radius), (x + 0.013, radius), (x + 0.013, radius * 0.60)][::-1], 64)
    hat = lathe([(x + 0.012, radius * 0.60), (x + 0.040, radius * 0.56), (x + 0.044, radius * 0.50), (x + 0.044, 0.002)], 40)
    a = np.linspace(-0.25, 0.85, 14)
    path = np.stack([0 * a + x, radius * 0.84 * np.cos(a), radius * 0.84 * np.sin(a)], 1)
    grip = sweep(path, rounded([(-0.040, -0.036), (0.040, -0.036), (0.040, 0.036), (-0.040, 0.036)], 0.012, 0.01), up=(1, 0, 0))
    return join(rotor, hat, grip)
