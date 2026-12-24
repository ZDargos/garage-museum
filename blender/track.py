"""Builds the race track, bakes its light and writes the line the vehicles follow.

blender -b --factory-startup --python blender/track.py -- <job>
jobs: layout (track.json + a plan picture) | export (track.glb with baked light) | light (light + ground pictures) | env

An invented circuit. X is east, Y north, Z up. Everything placed along it is given as (s, d): metres driven from the start line and
metres to the left of the middle. The ground is one surface whose materials come from a picture seen from above ("ground").
"""
import bpy, bmesh, json, math, os, random, sys
import numpy as np
from mathutils import Vector, kdtree

JOB = sys.argv[sys.argv.index("--") + 1]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, TMP = os.path.join(ROOT, "app", "public", "track"), os.path.join(ROOT, "blender", "out")
SRC = os.path.join(ROOT, "assets", "original", "track")
os.makedirs(OUT, exist_ok=True)
random.seed(8)
rng = np.random.default_rng(8)

HALF = 6.5                                                       # half the width of the road
BOX = (-520.0, -320.0, 520.0, 320.0)                             # what the pictures from above cover; must match app/src/track.ts
SUN_AZ, SUN_EL = math.radians(168), math.radians(25)             # where the sun stands: west, a little north, low
SUN = np.array([math.cos(SUN_AZ) * math.cos(SUN_EL), math.sin(SUN_AZ) * math.cos(SUN_EL), math.sin(SUN_EL)])
LIGHT = 4.0                                                      # baked light is stored as sqrt(light / LIGHT)

# --- the line -------------------------------------------------------------------------------------------------------------------
POINTS = [
    (-300, 200, 0), (-150, 200, 0), (0, 200, 0), (140, 200, 0), (262, 199, 0.5), (338, 178, 1), (366, 124, 0.5), (374, 70, -1),
    (404, 22, -2.5), (440, -32, -4), (436, -96, -5), (394, -132, -5), (342, -122, -4), (296, -78, -2), (250, -34, 1), (196, -8, 3.5),
    (142, -14, 5), (92, -46, 6.2), (38, -56, 7), (-14, -24, 7.2), (-68, -4, 6), (-124, -26, 4), (-156, -80, 2), (-154, -142, 0),
    (-186, -196, -1.5), (-250, -214, -2), (-322, -200, -2), (-388, -152, -1.5), (-424, -76, -0.5), (-418, 6, 0.5), (-386, 70, 1),
    (-392, 128, 0.8), (-366, 180, 0.3),
]


def loop(points, step=2.0, sigma=9.0):
    """A closed smooth line through roughly these points, a sample every `step` metres."""
    p = np.array(points, float)
    n = len(p)
    fine = []
    for i in range(n):                                           # Catmull-Rom, then smoothed, which evens out the bends
        a, b, c, d = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        for t in np.linspace(0, 1, 60, endpoint=False):
            fine.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    fine = np.array(fine)

    def even(q, step):
        closed = np.vstack([q, q[:1]])
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(closed[:, :2], axis=0), axis=1))])
        count = round(run[-1] / step)
        s = np.arange(count) * run[-1] / count
        return np.stack([np.interp(s, run, closed[:, k]) for k in range(q.shape[1])], 1), run[-1]

    line, length = even(fine, step)
    f = np.fft.fftfreq(len(line), step)
    blur = np.exp(-2 * (np.pi * f * sigma) ** 2)
    line = np.real(np.fft.ifft(np.fft.fft(line, axis=0) * blur[:, None], axis=0))
    return even(line, step)


LINE, LENGTH = loop(POINTS)
start = np.argmin(np.hypot(LINE[:, 0] - 40, LINE[:, 1] - 200))   # the start line
LINE = np.roll(LINE, -start, 0)
N = len(LINE)
STEP = LENGTH / N
AHEAD = np.roll(LINE, -1, 0) - np.roll(LINE, 1, 0)
AHEAD /= np.linalg.norm(AHEAD[:, :2], axis=1)[:, None]
LEFT = np.stack([-AHEAD[:, 1], AHEAD[:, 0]], 1)
turn = np.unwrap(np.arctan2(AHEAD[:, 1], AHEAD[:, 0]))
BEND = (np.roll(turn, -1) - np.roll(turn, 1)) / (2 * STEP)       # one over the radius, positive to the left
BEND[[0, -1]] = BEND[1], BEND[-2]


def ring_blur(v, metres):
    f = np.fft.fftfreq(len(v), STEP)
    return np.real(np.fft.ifft(np.fft.fft(v) * np.exp(-2 * (np.pi * f * metres) ** 2)))


S = np.arange(N) * STEP
MAIN = (S < 222) | (S > LENGTH - 335)                            # the start straight


def walls():
    """How far from the middle the barriers stand, left and right, with room to run wide outside the bends."""
    # a car leaves the road after it should have turned, so the room is needed a little later than the bend itself
    late = np.roll(BEND, int(14 / STEP))
    room = {}
    for side in (1, -1):
        outside = np.clip(-late * side, 0, None)
        w = 12.5 + 24 * np.clip(outside / 0.016, 0, 1)
        w = np.where(MAIN, 10.0, w)
        room[side] = ring_blur(w, 13)
    # never closer to another part of the track than its own barrier needs
    tree = kdtree.KDTree(N)
    for i, p in enumerate(LINE):
        tree.insert((p[0], p[1], 0), i)
    tree.balance()
    for side in (1, -1):
        for i in range(N):
            w = room[side][i]
            q = LINE[i, :2] + LEFT[i] * side * w
            while w > 9:
                _, j, far = tree.find((q[0], q[1], 0))
                gap = min(abs(i - j), N - abs(i - j)) * STEP
                if gap < 60 or far > w + 6:
                    break
                w -= 1
                q = LINE[i, :2] + LEFT[i] * side * w
            room[side][i] = w
        room[side] = ring_blur(room[side], 5)
    return room[1], room[-1]


WALL_L, WALL_R = walls()


def at(s, d, z=0.0):
    """The place `d` metres left of the middle after `s` metres."""
    i = (s % LENGTH) / STEP
    a, t = int(i) % N, i - int(i)
    b = (a + 1) % N
    p = LINE[a] * (1 - t) + LINE[b] * t
    l = LEFT[a] * (1 - t) + LEFT[b] * t
    l = l / np.linalg.norm(l)
    return Vector((p[0] + l[0] * d, p[1] + l[1] * d, p[2] + z))


def along(v, s):
    return float(np.interp((s % LENGTH) / STEP, np.arange(N + 1), np.append(v, v[0])))


NOISE = [(rng.uniform(-1, 1, 2) / size, rng.uniform(0, 6.28), weight) for size, weight in ((160, 1), (110, 0.8), (70, 0.5), (45, 0.3), (28, 0.12)) for _ in range(4)]


def hills(x, y):
    v = np.zeros_like(x)
    for k, phase, weight in NOISE:
        v += weight * np.sin((x * k[0] + y * k[1]) * 6.28 + phase)
    return v / 3.2


def nearest(x, y):
    """Distance to the middle line, which sample, and on which side, for arrays of places."""
    shape = x.shape
    x, y = x.ravel(), y.ravel()
    far, idx = np.empty(len(x)), np.empty(len(x), int)
    for a in range(0, len(x), 4000):
        d2 = (x[a:a + 4000, None] - LINE[None, :, 0]) ** 2 + (y[a:a + 4000, None] - LINE[None, :, 1]) ** 2
        idx[a:a + 4000] = d2.argmin(1)
        far[a:a + 4000] = np.sqrt(d2.min(1))
    side = (x - LINE[idx, 0]) * LEFT[idx, 0] + (y - LINE[idx, 1]) * LEFT[idx, 1]
    return far.reshape(shape), idx.reshape(shape), side.reshape(shape)


FLAT = [(-315, 208, 268, 262), (-310, 118, 268, 193)]            # x0, y0, x1, y1: stands to the north, pits to the south


def ground(x, y):
    """Height of the land."""
    shape = x.shape
    x, y = x.ravel(), y.ravel()
    z, far = np.empty(len(x)), np.empty(len(x))
    for a in range(0, len(x), 4000):
        d2 = (x[a:a + 4000, None] - LINE[None, :, 0]) ** 2 + (y[a:a + 4000, None] - LINE[None, :, 1]) ** 2
        w = 1 / (d2 + 2) ** 2
        z[a:a + 4000] = (w * LINE[None, :, 2]).sum(1) / w.sum(1)
        far[a:a + 4000] = np.sqrt(d2.min(1))
    rise = np.clip((far - 34) / 130, 0, 1)
    flat = np.ones(len(x))
    for x0, y0, x1, y1 in FLAT:
        out = np.hypot(np.clip(np.maximum(x0 - x, x - x1), 0, None), np.clip(np.maximum(y0 - y, y - y1), 0, None))
        flat = np.minimum(flat, np.clip(out / 60, 0, 1))
    wide = np.hypot(x / 520, y / 330)
    z = z + rise ** 1.4 * flat * (6 + 9 * hills(x, y)) + np.clip(wide - 1.05, 0, 2.2) * 34 * (1 + 0.55 * hills(x * 0.4, y * 0.4))
    # a dip below the road itself, which lies on top as a surface of its own
    z -= 0.35 * np.clip((HALF - 0.4 - far) / 1.2, 0, 1) + 0.02
    return z.reshape(shape)


# --- the race line and its speed -------------------------------------------------------------------------------------------------
def race_line():
    """Sideways positions that straighten the bends as far as the road allows."""
    n = N // 5                                                   # every ten metres is enough, and settles soon
    pick = np.arange(n) * N // n
    base, left = LINE[pick, :2], LEFT[pick]
    d, lim = np.zeros(n), HALF - 1.7
    second = lambda p: np.roll(p, 1, 0) - 2 * p + np.roll(p, -1, 0)
    for _ in range(40000):                                       # bends as little as it can
        d = np.clip(d - 0.06 * (second(second(base + left * d[:, None])) * left).sum(1), -lim, lim)
    d = np.interp(np.arange(N), np.append(pick, N), np.append(d, d[0]))
    return ring_blur(d, 4)


if JOB == "layout":
    race = race_line()
    keep = slice(None, None, 2)
    data = dict(length=round(LENGTH, 3), half=HALF, line=[[round(float(v), 3) for v in p] for p in LINE[keep]], race=[round(float(v), 2) for v in race[keep]],
                left=[round(float(v), 2) for v in WALL_L[keep]], right=[round(float(v), 2) for v in WALL_R[keep]],
                sun=[round(float(v), 4) for v in (SUN[0], SUN[2], -SUN[1])])
    json.dump(data, open(os.path.join(OUT, "track.json"), "w"), separators=(",", ":"))
    print(f"LAYOUT {LENGTH:.0f} m, {N} samples, tightest {1 / np.abs(BEND).max():.0f} m, walls {WALL_L.min():.1f}..{WALL_L.max():.1f} {WALL_R.min():.1f}..{WALL_R.max():.1f}, steepest {np.abs(AHEAD[:, 2]).max() * 100:.1f} %")
    # a plan to look at
    k = 1.0
    w, h = int((BOX[2] - BOX[0]) * k), int((BOX[3] - BOX[1]) * k)
    x, y = np.meshgrid(BOX[0] + (np.arange(w) + 0.5) / k, BOX[1] + (np.arange(h) + 0.5) / k)
    far, idx, side = nearest(x, y)
    pic = np.ones((h, w, 4), np.float32)
    pic[..., :3] = np.where((side > 0)[..., None], (0.35, 0.5, 0.25), (0.3, 0.45, 0.2))
    inside = np.where(side > 0, far < WALL_L[idx], far < WALL_R[idx])
    pic[inside, :3] = (0.75, 0.7, 0.5)
    pic[far < HALF, :3] = (0.2, 0.2, 0.22)
    pic[np.abs(side - race[idx]) < 0.8, :3] = (1, 0.2, 0.1)
    pic[(far < HALF) & (idx < 3), :3] = 1
    img = bpy.data.images.new("plan", w, h)
    img.pixels.foreach_set(pic.ravel())
    img.filepath_raw, img.file_format = os.path.join(TMP, "plan.png"), "PNG"
    img.save()
    sys.exit()

# --- building blocks ------------------------------------------------------------------------------------------------------------
# cells of props.webp (app/scripts/signs.mjs) in pixels: x, y, width, height
SHEET = (2048, 1344)
CELLS = {f"ad{i}": (i % 4 * 512, i // 4 * 128, 512, 128) for i in range(12)}
CELLS.update(banner=(0, 384, 1024, 256), banner2=(1024, 384, 1024, 256), garage=(0, 640, 512, 512), windows=(512, 640, 512, 256), screen=(512, 896, 512, 256),
             concrete=(1024, 640, 512, 512), tyres=(1536, 640, 512, 512), b200=(0, 1152, 128, 192), b150=(128, 1152, 128, 192), b100=(256, 1152, 128, 192),
             b50=(384, 1152, 128, 192), steel=(512, 1152, 256, 192), white=(768, 1152, 128, 192), chequer=(896, 1152, 128, 192), rail=(1024, 1152, 512, 192))


class Mesh:
    """Quads with a cell of the picture sheet, a colour, and how much they shine by themselves."""

    def __init__(self, name):
        self.name, self.v, self.f, self.uv, self.tint, self.glow = name, [], [], [], [], []

    def quad(self, a, b, c, d, cell="white", tint=(1, 1, 1), glow=0.0, part=(0, 0, 1, 1)):
        """Corners run round from the lower left as seen from the front."""
        x, y, w, h = CELLS[cell]
        e = 3                                                    # pixels kept free of the neighbouring cell
        u = [(x + e + (w - 2 * e) * p) / SHEET[0] for p in (part[0], part[2])]
        v = [1 - (y + h - e - (h - 2 * e) * p) / SHEET[1] for p in (part[1], part[3])]
        i = len(self.v)
        self.v += [tuple(a), tuple(b), tuple(c), tuple(d)]
        self.f.append((i, i + 1, i + 2, i + 3))
        self.uv += [(u[0], v[0]), (u[1], v[0]), (u[1], v[1]), (u[0], v[1])]
        self.tint += [tint] * 4
        self.glow += [glow] * 4

    def box(self, frame, lo, hi, cell="white", tint=(1, 1, 1), glow=0.0, faces="xXyYZ", part=(0, 0, 1, 1)):
        """A box in a frame (origin, right, forward); faces: x left, X right, y front, Y back, z below, Z above."""
        o, r, f = frame
        up = Vector((0, 0, 1))
        p = lambda x, y, z: o + r * x + f * y + up * z
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        q = dict(y=((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)), Y=((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)),
                 x=((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)), X=((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)),
                 Z=((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), z=((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)))
        for k in faces:
            self.quad(*[p(*c) for c in q[k]], cell, tint, glow, part)

    def tube(self, a, b, r, tint=(0.5, 0.52, 0.55), sides=6, cell="white"):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        u = axis.orthogonal().normalized()
        w = axis.cross(u)
        ring = [u * math.cos(6.2832 * k / sides) * r + w * math.sin(6.2832 * k / sides) * r for k in range(sides + 1)]
        for k in range(sides):
            self.quad(a + ring[k], a + ring[k + 1], b + ring[k + 1], b + ring[k], cell, tint, 0, (k / sides, 0, (k + 1) / sides, 1))


def frame(s, d, z=0.0, face=0.0):
    """Origin, right and forward for something at (s, d) that faces the track from its side; forward points away from the road."""
    o = at(s, d, z)
    i = int((s % LENGTH) / STEP) % N
    side = 1 if d >= 0 else -1
    out = Vector((LEFT[i][0] * side, LEFT[i][1] * side, 0)).normalized()
    if face:
        c, sn = math.cos(face), math.sin(face)
        out = Vector((out.x * c - out.y * sn, out.x * sn + out.y * c, 0))
    right = out.cross(Vector((0, 0, 1)))                         # seen from the road
    return o, right, out


def land(p):
    return float(ground(np.array([p.x]), np.array([p.y]))[0])


def spans(length):
    count = int(LENGTH / length)
    return [(k * LENGTH / count, (k + 1) * LENGTH / count) for k in range(count)]


props, fence = Mesh("props"), Mesh("fence")
SHARP = ring_blur(np.abs(BEND), 8)


# --- kerbs ----------------------------------------------------------------------------------------------------------------------
def kerbs():
    for side in (1, -1):
        inner = np.clip(BEND * side, 0, None)
        outer = np.roll(np.clip(-BEND * side, 0, None), int(26 / STEP)) + np.roll(np.clip(-BEND * side, 0, None), -int(30 / STEP)) * 0.8
        on = ring_blur((np.maximum(inner, outer * 0.9) > 0.0062).astype(float), 5) > 0.5
        for k, (a, b) in enumerate(spans(1.6)):
            if not on[int((a + b) / 2 / STEP) % N]:
                continue
            tint = (0.62, 0.035, 0.03) if k % 2 else (0.86, 0.86, 0.84)
            edge = side * (HALF - 0.12)
            for d0, z0, d1, z1 in ((0, 0.015, 0.5, 0.055), (0.5, 0.055, 1.15, 0.075), (1.15, 0.075, 1.5, -0.03)):
                q = [at(a, edge + side * d0, z0), at(b, edge + side * d0, z0), at(b, edge + side * d1, z1), at(a, edge + side * d1, z1)]
                props.quad(*(q if side > 0 else (q[1], q[0], q[3], q[2])), "white", tint)
            grounds.append((a, b, side, 1.4))


grounds = []                                                     # kerbs, for the green strip behind them


# --- barriers and fences ----------------------------------------------------------------------------------------------------------
def barriers():
    order = list(range(12))
    for side, wall in ((1, WALL_L), (-1, WALL_R)):
        k = 0
        for a, b in spans(4.0):
            m = (a + b) / 2
            i = int(m / STEP) % N
            da, db = along(wall, a) * side, along(wall, b) * side
            bend = SHARP[i]
            outside = np.interp(m, S, np.roll(np.clip(-BEND * side, 0, None), int(20 / STEP)), period=LENGTH) > 0.007
            pit = side < 0 and MAIN[i]
            p, q = at(a, da), at(b, db)
            for v in (p, q):
                v.z = max(v.z, land(v)) if not MAIN[i] else v.z
            face = (p, q) if side < 0 else (q, p)
            up = Vector((0, 0, 1))
            out = Vector((LEFT[i][0], LEFT[i][1], 0)) * side
            l, r = face
            l, r = l - up * 0.3, r - up * 0.3
            if outside and not MAIN[i]:                          # tyres in front of a rail
                for t in range(6):
                    c = l.lerp(r, (t + 0.5) / 6) + out * 0.35
                    band = (0.75, 0.05, 0.04) if (k // 3) % 2 else (0.85, 0.85, 0.85)
                    for h, tint in ((0.0, (1, 1, 1)),):
                        props.tube(c, c + up * 1.35, 0.35, tint, 8, "tyres")
                    props.tube(c + up * 0.88, c + up * 1.1, 0.357, band, 8)
                    ring = [c + up * 1.35 + Vector((math.cos(t2) * 0.35, math.sin(t2) * 0.35, 0)) for t2 in (0.8, 2.37, 3.94, 5.5)]
                    props.quad(*ring, "white", (0.03, 0.03, 0.03))
                back = out * 0.95
                props.quad(l + back, r + back, r + back + up * 1.75, l + back + up * 1.75, f"ad{order[(k // 2) % 12]}", part=(0, 0, 1, 1))
                props.quad(r + back + out * .1, l + back + out * .1, l + back + out * .1 + up * 1.75, r + back + out * .1 + up * 1.75, "concrete", part=(0, 0, 1, 0.4))
                props.quad(l + back + up * 1.75, r + back + up * 1.75, r + back + out * .1 + up * 1.75, l + back + out * .1 + up * 1.75, "white", (0.6, 0.6, 0.6))
                base = back
            elif MAIN[i] or bend > 0.004 or (k // 9) % 2:        # concrete with advertising
                h = 1.25
                props.quad(l, r, r + up * h + out * 0.08, l + up * h + out * 0.08, "concrete", part=(0, 0, 1, 0.35))
                if not pit and ((k // 6) % 3 != 2):
                    t = out * -0.015
                    props.quad(l + t + up * 0.42, r + t + up * 0.42, r + t + up * 1.2 + out * .06, l + t + up * 1.2 + out * .06, f"ad{order[(k // 3 + (5 if side < 0 else 0)) % 12]}")
                props.quad(l + up * h + out * 0.08, r + up * h + out * 0.08, r + up * h + out * 0.4, l + up * h + out * 0.4, "white", (0.55, 0.54, 0.52))
                props.quad(r + out * 0.48, l + out * 0.48, l + out * 0.4 + up * h, r + out * 0.4 + up * h, "concrete", part=(0, 0, 1, 0.35))
                base = out * 0.25
            else:                                                # steel rail on posts
                props.quad(l + up * 0.6, r + up * 0.6, r + up * 1.25, l + up * 1.25, "rail")
                props.quad(r + up * 0.6 + out * .08, l + up * 0.6 + out * .08, l + up * 1.25 + out * .08, r + up * 1.25 + out * .08, "rail", (0.5, 0.5, 0.5))
                for t in (0.0, 0.5):
                    c = l.lerp(r, t) + out * 0.16
                    props.box((c, (r - l).normalized(), out), (-0.06, -0.06, 0), (0.06, 0.06, 1.3), tint=(0.42, 0.44, 0.45), faces="xXyY")
                base = out * 0.3
            if (outside or MAIN[i] or bend > 0.004) and not pit:  # catch fence
                o = base + out * 0.25
                z0, z1 = 1.0, 4.4
                f0, f1 = l + o + up * z0, r + o + up * z0
                fence.quad(f0, f1, f1 + up * (z1 - z0), f0 + up * (z1 - z0))
                fence.quad(f0 + up * (z1 - z0), f1 + up * (z1 - z0), f1 + up * (z1 - z0 + 0.6) - out * 0.7, f0 + up * (z1 - z0 + 0.6) - out * 0.7)
                props.tube(l + o, l + o + up * z1, 0.05, (0.45, 0.47, 0.5), 5)
                props.tube(l + o + up * z1, l + o + up * (z1 + 0.6) - out * 0.7, 0.04, (0.45, 0.47, 0.5), 5)
            k += 1


# --- the start straight -----------------------------------------------------------------------------------------------------------
def crowd(p, right, out, tint=None):
    """One seated spectator: a body, a head."""
    shirt = tint or random.choice([(.75, .04, .04), (.8, .8, .8), (.05, .12, .45), (.03, .03, .04), (.85, .55, .04), (.1, .35, .15), (.5, .5, .52), (.75, .04, .04), (.05, .4, .6), (.8, .25, .05)])
    skin = random.choice([(.65, .42, .3), (.5, .3, .2), (.28, .16, .1), (.72, .5, .38)])
    hair = random.choice([(.05, .035, .025), (.2, .11, .05), shirt, (.7, .7, .7)])
    f = (p, right, out)
    h = random.uniform(-0.05, 0.08)
    props.box(f, (-0.2, -0.14, 0.0), (0.2, 0.12, 0.62 + h), tint=shirt, faces="xXyZ")
    props.box(f, (-0.1, -0.1, 0.64 + h), (0.1, 0.1, 0.92 + h), tint=skin, faces="xXy")
    props.box(f, (-0.105, -0.09, 0.82 + h), (0.105, 0.11, 0.95 + h), tint=hair, faces="xXyZ")


def stand(s0, s1, d, rows=11, full=0.78, roof=True):
    """A grandstand facing the road between two places along it."""
    mid = (s0 + s1) / 2
    o, right, out = frame(mid, d)
    o.z = min(o.z, land(o)) - 0.1
    w = (at(s1, d) - at(s0, d)).length / 2
    f = (o, right, out)
    rise, deep, first = 0.52, 0.86, 2.2
    props.box(f, (-w, -0.1, 0), (w, 0, first), "concrete", faces="y", part=(0, 0, 1, 0.5))
    for x in np.arange(-w, w - 1, 6):
        props.quad(*[o + right * a + out * -0.13 + Vector((0, 0, z)) for a, z in ((x + .1, 0.5), (x + 5.9, 0.5), (x + 5.9, 1.95), (x + .1, 1.95))], f"ad{int(x // 6 + 40) % 12}")
    seat = [(0.55, 0.03, 0.03), (0.78, 0.78, 0.78)]
    for r in range(rows):
        y, z = r * deep, first + r * rise
        n = max(1, int(w / 3))
        for c in range(n):
            x0, x1 = -w + 2 * w * c / n, -w + 2 * w * (c + 1) / n
            tint = seat[(c // 3) % 2]
            props.box(f, (x0, y, z - rise), (x1, y + deep, z), tint=(0.42, 0.42, 0.41), faces="yZ")
            props.box(f, (x0 + 0.05, y + 0.42, z + 0.02), (x1 - 0.05, y + 0.5, z + 0.42), tint=tint, faces="yZ")
        for x in np.arange(-w + 0.5, w - 0.4, 0.56):
            if abs((x + w) % 9 - 4.5) < 0.6 or random.random() > full:
                continue
            crowd(o + right * (x + random.uniform(-.05, .05)) + out * (y + 0.3) + Vector((0, 0, z + 0.1)), right, out)
    back, top = rows * deep, first + rows * rise
    props.box(f, (-w, 0, 0), (w, back, top - 0.4), "steel", (0.7, 0.72, 0.75), faces="Y", part=(0, 0, 1, 1))
    for x, name in ((-w, "x"), (w, "X")):
        side = [o + right * x + out * y + Vector((0, 0, z)) for y, z in ((0, 0), (back, 0), (back, top + 1), (0, first))]
        props.quad(*(side if name == "X" else (side[1], side[0], side[3], side[2])), "steel", (0.6, 0.62, 0.65))
    if roof:
        h = top + 4.2
        for x0, x1 in zip(np.linspace(-w, w, int(w / 4) + 1)[:-1], np.linspace(-w, w, int(w / 4) + 1)[1:]):
            p = lambda x, y, z: o + right * x + out * y + Vector((0, 0, z))
            props.quad(p(x0, -1.5, h + 0.9), p(x1, -1.5, h + 0.9), p(x1, back + 0.5, h - 0.3), p(x0, back + 0.5, h - 0.3), "steel", (0.95, 0.95, 0.95))
            props.quad(p(x0, back + 0.5, h - 0.45), p(x1, back + 0.5, h - 0.45), p(x1, -1.5, h + 0.75), p(x0, -1.5, h + 0.75), "white", (0.62, 0.63, 0.65))
            props.quad(p(x0, -1.52, h + 0.1), p(x1, -1.52, h + 0.1), p(x1, -1.52, h + 1.1), p(x0, -1.52, h + 1.1), "white", (0.6, 0.02, 0.02))
            props.tube(p(x0, back, 0), p(x0, back, h - 0.3), 0.14, (0.7, 0.71, 0.73))
            props.tube(p(x0, back, h - 2.5), p(x0, 1.5, h + 0.5), 0.08, (0.7, 0.71, 0.73), 5)


def pits():
    """The pit wall, its lane, and the building with its garages."""
    n = 24
    wide = 7.0
    s0 = -n * wide / 2 + 10
    d = -27.0
    for k in range(n):
        o, right, out = frame(s0 + (k + 0.5) * wide, d)
        o.z = 0
        f = (o, right, out)
        x0, x1 = -wide / 2, wide / 2
        props.box(f, (x0, 0, 0), (x1, 14, 4.6), "garage", (1, 1, 1), 0.55, faces="y")
        props.box(f, (x0, -3.2, 4.6), (x1, 0, 4.9), tint=(0.75, 0.76, 0.77), faces="yzZ")
        props.box(f, (x0, 1.2, 4.9), (x1, 14, 8.3), "windows", faces="y")
        props.box(f, (x0, 0, 4.9), (x1, 1.2, 4.92), tint=(0.5, 0.5, 0.5), faces="Z")
        props.box(f, (x0, -2.2, 8.3), (x1, 14.4, 8.8), tint=(0.2, 0.21, 0.22), faces="yzZ")
        props.box(f, (x0, 0, 0), (x1, 14, 8.3), "windows" if k % 2 else "steel", (0.85, 0.85, 0.85), faces="Y")
        props.box(f, (x0, -3.25, 4.95), (x1, -3.2, 5.75), f"ad{(k * 5) % 12}", faces="y")
        props.box(f, (x0 - 0.12, -0.12, 0), (x0 + 0.12, 0.1, 4.6), tint=(0.85, 0.85, 0.85), faces="xXy")
        if k % 3 == 1:
            props.box(f, (-1.6, 5, 8.8), (1.6, 8, 10.3), "steel", (0.8, 0.8, 0.8))
        for x in np.arange(x0 + 0.5, x1, 0.8):                    # guests on the terrace
            if random.random() < 0.5:
                crowd(o + right * x + out * 0.35 + Vector((0, 0, 5.3)), right, out)
    for e, name in ((s0, "x"), (s0 + n * wide, "X")):
        o, right, out = frame(e, d)
        o.z = 0
        props.box((o, right, out), (-0.02, 0, 0), (0.02, 14, 8.3), "concrete", (1.1, 1.1, 1.1), faces="xX")
    # control tower
    o, right, out = frame(s0 + n * wide + 9, d)
    o.z = 0
    f = (o, right, out)
    props.box(f, (-6, 0, 0), (6, 12, 14), "concrete", (1.15, 1.15, 1.15))
    for z in (3.5, 7, 10.5):
        props.box(f, (-5.6, -0.06, z), (5.6, 0, z + 2.4), "windows", faces="y")
        props.box(f, (6, 0.5, z), (6.06, 11.5, z + 2.4), "windows", faces="X")
        props.box(f, (-6.06, 0.5, z), (-6, 11.5, z + 2.4), "windows", faces="x")
    props.box(f, (-7, -1, 14), (7, 13, 14.5), tint=(0.62, 0.03, 0.03))
    props.box(f, (-6.5, -0.4, 14.5), (6.5, 12, 17.3), "windows")
    props.box(f, (-7, -1.2, 17.3), (7, 13, 17.8), tint=(0.86, 0.87, 0.88), faces="xXyYzZ")
    # perches of the teams along the pit wall
    for k in range(9):
        o, right, out = frame(-62 + k * 16, -11.4)
        o.z = 0
        f = (o, right, out)
        tint = random.choice([(.5, .03, .03), (.04, .08, .28), (.4, .4, .42), (.6, .3, .02), (.03, .25, .2)])
        props.box(f, (-2.2, 0, 2.6), (2.2, 1.8, 2.75), tint=tint, faces="xXyYzZ")
        props.box(f, (-2.1, 1.6, 0), (2.1, 1.7, 2.6), tint=(0.1, 0.1, 0.11), faces="yY")
        for x in (-1.2, 0, 1.2):
            crowd(o + right * x + out * 0.9 + Vector((0, 0, 0.9)), right, out, tint)


def gantry(s, cell, lights=False, high=6.4, span=None):
    """A beam across the road on two towers."""
    i = int(s % LENGTH / STEP) % N
    a, b = along(WALL_L, s) + 1.3, along(WALL_R, s) + 1.3
    o = at(s, (a - b) / 2)
    w = (a + b) / 2
    fwd = Vector((AHEAD[i][0], AHEAD[i][1], 0)).normalized()
    right = fwd.cross(Vector((0, 0, 1)))
    f = (o, right, fwd)                                          # its front is what the drivers see
    for x in (-w, w):
        for dx in (-0.45, 0.45):
            for dy in (-0.45, 0.45):
                props.tube(o + right * (x + dx) + fwd * dy - Vector((0, 0, 0.4)), o + right * (x + dx) + fwd * dy + Vector((0, 0, high + 2.4)), 0.07, (0.25, 0.26, 0.28), 5)
        for z in np.arange(0, high + 1, 1.1):
            for q in (((-.45, -.45), (.45, -.45)), ((.45, -.45), (.45, .45)), ((.45, .45), (-.45, .45)), ((-.45, .45), (-.45, -.45))):
                (x0, y0), (x1, y1) = q
                props.tube(o + right * (x + x0) + fwd * y0 + Vector((0, 0, z)), o + right * (x + x1) + fwd * y1 + Vector((0, 0, z + 1.1)), 0.035, (0.25, 0.26, 0.28), 4)
    props.box(f, (-w - .5, -0.5, high), (w + .5, 0.5, high + 2.3), tint=(0.03, 0.032, 0.036), faces="xXyYzZ")
    half = 4.6
    for x in ((-half, half) if w > 9 else (0,)):
        props.box(f, (x - half + .1, -0.54, high + 0.08), (x + half - .1, -0.5, high + 2.22), cell, glow=0.25, faces="y")
        props.box(f, (x - half + .1, 0.5, high + 0.08), (x + half - .1, 0.54, high + 2.22), "banner2", faces="Y")
    if lights:
        props.box(f, (-2.6, -0.75, high - 1.25), (2.6, -0.45, high - 0.05), tint=(0.02, 0.02, 0.02), faces="xXyYzZ")


def mast(s, d):
    o, right, out = frame(s, d)
    o.z = land(o) - 0.3
    props.tube(o, o + Vector((0, 0, 19)), 0.22, (0.55, 0.57, 0.6), 7)
    f = (o, right, out)
    props.box(f, (-1.9, -0.3, 18.2), (1.9, 0.1, 20.4), tint=(0.12, 0.12, 0.13), faces="xXyYzZ")
    for x in (-1.3, -0.43, 0.43, 1.3):
        for z in (18.75, 19.85):
            props.box(f, (x - 0.34, -0.34, z - 0.4), (x + 0.34, -0.3, z + 0.4), tint=(1, 0.95, 0.85), glow=2.2, faces="y")


def boards():
    """Brake boards before the bends, marshals' posts, screens, flags."""
    corners = [i for i in range(N) if SHARP[i] > 0.0125 and SHARP[i] == SHARP[np.arange(i - 40, i + 41) % N].max()]
    for i in corners:
        s = S[i]
        entry = i
        while SHARP[entry % N] > 0.006 and i - entry < 60:
            entry -= 1
        side = -1 if BEND[i] > 0 else 1                          # outside of the bend
        wall = WALL_L if side > 0 else WALL_R
        for far, cell in ((150, "b150"), (100, "b100"), (50, "b50")):
            q = entry * STEP - far
            if SHARP[int(q % LENGTH / STEP) % N] > 0.007:
                continue
            o, right, out = frame(q, side * (along(wall, q) - 1.6))
            o.z = land(o)
            f = (o, right, out)
            yaw = 0.0
            fwd = out.cross(Vector((0, 0, 1))) * side * -1
            face = (o, out * side, -fwd if fwd.dot(Vector((*AHEAD[int(q % LENGTH / STEP) % N][:2], 0))) < 0 else fwd)
            ahead = Vector((AHEAD[int(q % LENGTH / STEP) % N][0], AHEAD[int(q % LENGTH / STEP) % N][1], 0)).normalized()
            face = (o, ahead.cross(Vector((0, 0, 1))), ahead)
            props.box(face, (-0.5, 0, 0.55), (0.5, 0.06, 2.05), cell, faces="y")
            props.box(face, (-0.5, 0, 0.55), (0.5, 0.06, 2.05), tint=(0.25, 0.25, 0.25), faces="xXYZ")
            props.box(face, (-0.04, 0.02, -0.2), (0.04, 0.05, 0.6), tint=(0.3, 0.3, 0.3), faces="xXyY")
        # a marshal's post beyond the exit
        o, right, out = frame(s + 45, side * (along(wall, s + 45) + 2.2))
        o.z = land(o)
        f = (o, right, out)
        props.box(f, (-1.3, 0, -0.3), (1.3, 1.9, 1.5), tint=(0.8, 0.33, 0.03))
        props.box(f, (-1.5, -0.3, 3.0), (1.5, 2.1, 3.15), tint=(0.85, 0.85, 0.85), faces="xXyYzZ")
        for x, y in ((-1.2, 0.1), (1.2, 0.1), (-1.2, 1.8), (1.2, 1.8)):
            props.tube(o + right * x + out * y + Vector((0, 0, 1.4)), o + right * x + out * y + Vector((0, 0, 3)), 0.04, (0.8, 0.8, 0.8), 4)
        crowd(o + right * -0.5 + out * 0.8 + Vector((0, 0, 1.5)), right, out, (0.85, 0.35, 0.02))
        crowd(o + right * 0.5 + out * 0.8 + Vector((0, 0, 1.5)), right, out, (0.85, 0.35, 0.02))
    for s, d in ((250, 36), (560, 34), (1180, 34), (1700, -36), (2010, 34)):
        side = 1 if d > 0 else -1
        d = side * max(abs(d), along(WALL_L if d > 0 else WALL_R, s) + 6)
        o, right, out = frame(s, d)
        o.z = land(o) - 0.2
        f = (o, right, out)
        for x in (-3, 3):
            props.tube(o + right * x + out * 0.3, o + right * x + out * 0.3 + Vector((0, 0, 8)), 0.16, (0.3, 0.31, 0.33))
        props.box(f, (-4.6, 0, 4), (4.6, 0.6, 8.6), tint=(0.05, 0.05, 0.055), faces="xXyYzZ")
        props.box(f, (-4.4, -0.04, 4.2), (4.4, 0, 8.4), "screen", glow=1.1, faces="y")


# --- the road and the land ---------------------------------------------------------------------------------------------------------
def road():
    """A ribbon; its uv is (metres left of the middle, metres driven)."""
    across = [-HALF - 0.25, -HALF, -3.2, 0, 3.2, HALF, HALF + 0.25]
    drop = [-0.12, 0, 0.03, 0.045, 0.03, 0, -0.12]
    rows = [k * 2 for k in range(N // 2)] + [N]
    v, f, uv = [], [], []
    for r in rows:
        for d, z in zip(across, drop):
            v.append(tuple(at(r * STEP if r < N else 0, d, z)))
            uv.append((d, min(r, N) * STEP))
    w = len(across)
    for a in range(len(rows) - 1):
        for c in range(w - 1):
            i = a * w + c
            f.append((i + 1, i, i + w, i + w + 1))
    return v, f, uv


def terrain():
    """Fine squares near the track, large ones out to the horizon."""
    def grid(x0, y0, x1, y1, cell, drop=0.0, hole=None):
        nx, ny = round((x1 - x0) / cell), round((y1 - y0) / cell)
        x, y = np.meshgrid(np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1))
        z = ground(x, y) - drop
        v = np.stack([x, y, z], -1).reshape(-1, 3)
        f = []
        for j in range(ny):
            for i in range(nx):
                cx, cy = x0 + (i + 0.5) * cell, y0 + (j + 0.5) * cell
                if hole and hole[0] < cx < hole[2] and hole[1] < cy < hole[3]:
                    continue
                a = j * (nx + 1) + i
                f.append((a, a + 1, a + nx + 2, a + nx + 1))
        return v, f
    x0, y0, x1, y1 = BOX
    near = grid(x0, y0, x1, y1, 4.0)
    far = grid(-2000, -1920, 2000, 1920, 80.0, 0.5, (x0 + 80, y0 + 80, x1 - 80, y1 - 80))
    return near, far


def mesh_object(name, v, f, uv=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in v], [], f)
    if uv is not None:
        layer = me.uv_layers.new(name="UVMap")
        loops = np.empty(len(me.loops), int)
        me.loops.foreach_get("vertex_index", loops)
        layer.uv.foreach_set("vector", np.array(uv, np.float32)[loops].ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# --- trees --------------------------------------------------------------------------------------------------------------------------
def forest():
    """Places for the tree cards: x, y, z, height in metres, kind."""
    out = []
    kinds = [0, 0, 1, 1, 2, 3, 3, 4]
    def far_enough(x, y, gap):
        return all((x - t[0]) ** 2 + (y - t[1]) ** 2 > gap * gap for t in out[-400:])
    tries = rng.uniform((BOX[0], BOX[1]), (BOX[2], BOX[3]), (9000, 2))
    far, idx, side = nearest(tries[:, 0], tries[:, 1])
    wall = np.where(side > 0, WALL_L[idx], WALL_R[idx])
    thick = hills(tries[:, 0] * 2.2 + 90, tries[:, 1] * 2.2)
    for (x, y), d, w, t, sd, i in zip(tries, far, wall, thick, side, idx):
        if d < w + 9 or rng.random() > 0.18 + 0.75 * max(t + 0.35, 0):
            continue
        if any(x0 - 14 < x < x1 + 14 and y0 - 10 < y < y1 + 10 for x0, y0, x1, y1 in FLAT) or any(math.hypot(x - a, y - b) < r for a, b, r in CLEAR):
            continue
        if len(out) > 1150 or not far_enough(x, y, 6):
            continue
        k = int(rng.choice(kinds))
        out.append((x, y, k))
    near = len(out)
    ring = rng.uniform((-1300, -1100), (1300, 1100), (6000, 2))
    for x, y in ring:
        if BOX[0] < x < BOX[2] and BOX[1] < y < BOX[3]:
            continue
        r = math.hypot(x / 520, y / 330)
        if rng.random() < 0.42 and r < 2.6 and len(out) < near + 1500:
            out.append((x, y, int(rng.choice([0, 0, 1, 1, 2, 3]))))
    a = np.array(out)
    z = ground(a[:, 0], a[:, 1])
    tall = np.array([19.0, 14.5, 14.5, 15.0, 8.0])[a[:, 2].astype(int)] * rng.uniform(0.75, 1.15, len(a))
    return a, z, tall, near


CLEAR = []                                                       # round the stands and screens: x, y, radius


def build():
    kerbs()
    barriers()
    for s0, s1, full in ((-150, -62, .8), (-56, 32, .86), (38, 126, .8)):
        stand(s0, s1, 15.5, 12, full)
    # stands at two bends
    for s, half, side in ((372, 26, 1), (770, 28, 1), (1530, 26, 1), (2170, 26, 1)):
        d = side * (max(along(WALL_L if side > 0 else WALL_R, s + e) for e in (-half, 0, half)) + 7)
        stand(s - half, s + half, d, 9, 0.7, False)
        p = at(s, d + side * 4)
        CLEAR.append((p.x, p.y, half + 12))
    pits()
    gantry(12, "banner", True)
    gantry(LENGTH - 260, "banner2")
    gantry(1010, "banner", high=6.6)
    for s in np.arange(-280, 210, 70):
        mast(s, 34)
    for s in np.arange(300, LENGTH - 340, 145):
        side = 1 if BEND[int(s / STEP) % N] < 0 else -1
        mast(s, side * (along(WALL_L if side > 0 else WALL_R, s) + 5))
    boards()


# --- light ---------------------------------------------------------------------------------------------------------------------------
def cycles(samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    sc.cycles.device = "GPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.transparent_max_bounces = 24
    return sc


def sky(sc, strength=1.0):
    """The sky of the app, turned so that its sun stands where ours does, and a lamp for the sun itself."""
    img = bpy.data.images.load(os.path.join(SRC, "sky", "table_mountain_2_puresky_1k.hdr"))
    w = sc.world = bpy.data.worlds.new("sky")
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    tex, coord, turned = nt.nodes.new("ShaderNodeTexEnvironment"), nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    tex.image = img
    turned.inputs["Rotation"].default_value = (0, 0, -sky_turn(img))
    nt.links.new(coord.outputs["Generated"], turned.inputs[0])
    nt.links.new(turned.outputs[0], tex.inputs[0])
    nt.links.new(tex.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = strength
    lamp = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    lamp.data.energy, lamp.data.angle, lamp.data.color = 5.2, math.radians(1.2), (1.0, 0.80, 0.56)
    lamp.rotation_euler = Vector(SUN).to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(lamp)


def sky_turn(img):
    """How far the sky must turn about the vertical for its brightest spot to stand at SUN_AZ."""
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    v = px.reshape(h, w, 4)[..., :3].sum(-1)
    col = np.unravel_index(v[h // 2:].argmax(), v[h // 2:].shape)[1]
    azimuth = math.pi - (col + 0.5) / w * 2 * math.pi            # Blender: the picture's middle is +X... seen from inside
    return SUN_AZ - azimuth


def grey(name, colour, attribute=False):
    m = bpy.data.materials.new(name)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = 1
    b.inputs["Specular IOR Level"].default_value = 0
    if attribute:
        a = m.node_tree.nodes.new("ShaderNodeAttribute")
        a.attribute_name = "tint"
        m.node_tree.links.new(a.outputs[0], b.inputs["Base Color"])
    return m


def tree_shadows(places, z, tall, near):
    """Crossed cards with the real leaves, to throw their shadows into the baked light."""
    names = [("fir_tree_01", 0), ("fir_tree_01", 1), ("fir_tree_01", 2), ("jacaranda_tree", 0), ("tree_small_02", 0)]
    for k, (name, n) in enumerate(names):
        sizes = json.load(open(os.path.join(TMP, "trees", name + ".json")))
        w, h = sizes[n]
        m = bpy.data.materials.new(name + str(n))
        nt = m.node_tree
        b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(TMP, "trees", f"{name}_{n}_colour.png"))
        nt.links.new(t.outputs[0], b.inputs["Base Color"])
        nt.links.new(t.outputs[1], b.inputs["Alpha"])
        v, f, uv = [], [], []
        for (x, y, kind), g, high in zip(places[:near], z[:near], tall[:near]):
            if int(kind) != k:
                continue
            wide = high * w / h / 2
            for ang in (0.6, 0.6 + math.pi / 2):
                c, s = math.cos(ang) * wide, math.sin(ang) * wide
                i = len(v)
                v += [(x - c, y - s, g - .2), (x + c, y + s, g - .2), (x + c, y + s, g + high), (x - c, y - s, g + high)]
                uv += [(0, 0), (1, 0), (1, 1), (0, 1)]
                f.append((i, i + 1, i + 2, i + 3))
        if v:
            ob = mesh_object(f"trees{k}", v, f, uv)
            ob.data.materials.append(m)
            ob.visible_camera = False


bpy.ops.wm.read_factory_settings(use_empty=True)
build()
places, tree_z, tall, near = forest()
print("TREES", near, len(places), "PROPS", len(props.f), "quads", "FENCE", len(fence.f))

if JOB == "light":
    # the light on the ground, photographed from straight above with everything else hidden from the camera
    sc = cycles(384)
    sky(sc)
    sc.view_settings.view_transform = "Raw"
    white = grey("ground", (0.32, 0.32, 0.30))
    (nv, nf), (fv, ff) = terrain()
    for n, (v, f) in (("near", (nv, nf)), ("far", (fv, ff))):
        o = mesh_object(n, v, f)
        o.data.materials.append(white)
        o.data.shade_smooth()
    v, f, uv = road()
    o = mesh_object("road", v, f)
    o.data.materials.append(white)
    o = mesh_object("props", props.v, props.f)
    a = o.data.attributes.new("tint", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.hstack([np.clip(np.array(props.tint, np.float32), 0, 1) * 0.7, np.ones((len(props.v), 1), np.float32)]).ravel())
    o.data.materials.append(grey("props", (1, 1, 1), True))
    o.visible_camera = False
    tree_shadows(places, tree_z, tall, near)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type, cam.data.clip_end = "ORTHO", 900
    cam.data.ortho_scale = BOX[2] - BOX[0]
    cam.location = ((BOX[0] + BOX[2]) / 2, (BOX[1] + BOX[3]) / 2, 500)
    sc.render.resolution_x, sc.render.resolution_y = 3120, 1920
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "OPEN_EXR", "32"
    sc.render.filepath = os.path.join(TMP, "track_light.exr")
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(sc.render.filepath)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    light = px.reshape(h, w, 4)[..., :3] / np.array((0.32, 0.32, 0.30), np.float32)     # divided by its colour: light alone
    print("LIGHT percentiles", np.percentile(light.mean(-1), (1, 10, 50, 90, 99)).round(2))
    out = np.ones((h, w, 4), np.float32)
    out[..., :3] = np.sqrt(np.clip(light / LIGHT, 0, 1))

    def save(name, a):
        im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=False)
        im.colorspace_settings.name = "Non-Color"
        im.pixels.foreach_set(a.astype(np.float32).ravel())
        im.filepath_raw, im.file_format = os.path.join(TMP, name + ".png"), "PNG"
        im.save()
    save("track_light", out)

    # what the ground is made of: red gravel, green asphalt, blue the green-painted strip behind the kerbs
    w, h = 2080, 1280
    x, y = np.meshgrid(BOX[0] + (np.arange(w) + 0.5) * (BOX[2] - BOX[0]) / w, BOX[1] + (np.arange(h) + 0.5) * (BOX[3] - BOX[1]) / h)
    far, idx, side = nearest(x, y)
    wall = np.where(side > 0, WALL_L[idx], WALL_R[idx])
    s = idx * STEP
    soft = lambda v, e=0.5: np.clip(v / e * 0.5 + 0.5, 0, 1)
    late = np.roll(BEND, int(16 / STEP))
    outside = np.where(side > 0, np.clip(-late, 0, None)[idx], np.clip(late, 0, None)[idx])
    wide = ring_blur((np.abs(late) > 0.0095).astype(float), 16)[idx]
    paved = np.isin(np.searchsorted([0, 480, 900, 1330, 1760, 2200], s), (1, 3, 5))      # some bends have asphalt instead of gravel
    room = np.minimum(far - HALF - 2.4, wall - 1.2 - far)
    room = np.minimum(room, (np.clip(outside / 0.009, 0, 1) * wide - 0.42) * 26)
    gravel = np.where(paved, 0, soft(room, 0.8))
    asphalt = np.where(paved, soft(room, 0.8), 0)
    main = MAIN[idx]
    asphalt = np.maximum(asphalt, np.where(main & (far < 11), soft(11 - far), 0))
    inside_pits = np.minimum(np.minimum(x + 210, 210 - x), np.minimum(y - 128, 193 - y))
    asphalt = np.maximum(asphalt, soft(inside_pits))
    asphalt = np.maximum(asphalt, soft(HALF + 0.3 - far))
    apron = np.minimum(np.minimum(x + 160, 180 - x), np.minimum(y - 208, 232 - y))
    asphalt = np.maximum(asphalt, soft(apron))
    kerb = np.zeros((2, N))
    for a, b, sd, _ in grounds:
        i0, i1 = int(a / STEP), int(b / STEP) + 1
        kerb[0 if sd > 0 else 1, np.arange(i0, i1 + 1) % N] = 1
    on = np.where(side > 0, kerb[0][idx], kerb[1][idx])
    paint = on * soft(np.minimum(far - HALF, HALF + 2.9 - far))
    pic = np.ones((h, w, 4), np.float32)
    pic[..., 0], pic[..., 1], pic[..., 2] = gravel * (1 - paint), asphalt, paint
    save("track_ground", pic)
    print("DONE light")

if JOB == "export":
    sc = cycles(96)
    sky(sc)
    dark = grey("land", (0.12, 0.13, 0.06))
    (nv, nf), (fv, ff) = terrain()
    land_near, land_far = mesh_object("land", nv, nf), mesh_object("far", fv, ff)
    v, f, uv = road()
    way = mesh_object("road", v, f, uv)
    for o in (land_near, land_far, way):
        o.data.materials.append(dark)
        o.data.shade_smooth()
    tree_shadows(places, tree_z, tall, near)

    # everything built, cut into stretches so that what is out of sight need not be drawn
    pv = np.array(props.v, np.float32)
    centres = pv.reshape(-1, 4, 3).mean(1)
    chunk = np.floor((centres[:, 0] - BOX[0]) / 104).astype(int) * 100 + np.floor((centres[:, 1] - BOX[1]) / 107).astype(int)
    tint = np.array(props.tint, np.float32).reshape(-1, 4, 3)
    glow = np.array(props.glow, np.float32).reshape(-1, 4)
    puv = np.array(props.uv, np.float32).reshape(-1, 4, 2)
    paint = grey("props", (1, 1, 1), True)
    built, real = [], {}
    for c in np.unique(chunk):
        q = np.flatnonzero(chunk == c)
        # light is measured a little inside every face and above the grass: right on an edge it would be black
        whole = pv.reshape(-1, 4, 3)[q]
        inset = whole.mean(1, keepdims=True) + (whole - whole.mean(1, keepdims=True)) * 0.93
        verts = inset.reshape(-1, 3)
        verts[:, 2] = np.maximum(verts[:, 2], ground(verts[:, 0], verts[:, 1]) + 0.08)
        o = mesh_object(f"props_{c}", verts, [(i, i + 1, i + 2, i + 3) for i in range(0, len(verts), 4)], puv[q].reshape(-1, 2))
        a = o.data.attributes.new("tint", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.hstack([np.clip(tint[q].reshape(-1, 3), 0, 1) * 0.7, np.ones((len(verts), 1), np.float32)]).ravel())
        o.data.materials.append(paint)
        built.append((o, q))
        real[o.name] = whole.reshape(-1, 3)
    bake = sc.render.bake
    bake.use_pass_direct = bake.use_pass_indirect = True
    bake.use_pass_color = False
    bake.target = "VERTEX_COLORS"
    sc.cycles.use_denoising = False
    sc.cycles.samples = 256
    todo = [(o, None) for o in (land_far,)] + built
    for o, q in todo:
        light = o.data.color_attributes.new("light", "FLOAT_COLOR", "POINT")
        o.data.color_attributes.active_color = light
    bpy.ops.object.select_all(action="DESELECT")
    for o, _ in todo:
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type="DIFFUSE")
    for o, q in todo:
        n = len(o.data.vertices)
        c = np.empty(n * 4, np.float32)
        o.data.color_attributes["light"].data.foreach_get("color", c)
        c = c.reshape(-1, 4)[:, :3]
        if q is not None:
            # a corner buried in its neighbour would be black: lift the darkest towards the rest of its face
            face = c.reshape(-1, 4, 3)
            face = np.maximum(face, face.mean(1, keepdims=True) * 0.35)
            g = glow[q][..., None]
            c = (np.where(g > 0, np.maximum(face, 0) * 0.6 + g, face) * tint[q]).reshape(-1, 3)
        if q is not None:
            o.data.vertices.foreach_set("co", real[o.name].astype(np.float32).ravel())
        c = np.sqrt(np.clip(c / LIGHT, 0, 1))
        for name in [a.name for a in o.data.attributes if a.name in ("light", "tint")]:
            o.data.attributes.remove(o.data.attributes[name])
        a = o.data.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.hstack([c, np.ones((n, 1), np.float32)]).ravel())
        o.data.color_attributes.active_color = a
        o.data.color_attributes.render_color_index = 0
    # the wire mesh of the fences
    fv = np.array(fence.v, np.float32).reshape(-1, 4, 3)
    side = np.floor((fv.mean(1)[:, 0] - BOX[0]) / 260).astype(int)
    for c in np.unique(side):
        q = np.flatnonzero(side == c)
        verts = fv[q].reshape(-1, 3)
        wide = np.linalg.norm(fv[q][:, 1] - fv[q][:, 0], axis=1)
        high = np.linalg.norm(fv[q][:, 3] - fv[q][:, 0], axis=1)
        z = np.zeros_like(wide)
        u = np.stack([np.stack([z, z], 1), np.stack([wide, z], 1), np.stack([wide, high], 1), np.stack([z, high], 1)], 1).reshape(-1, 2)
        o = mesh_object(f"fence_{c}", verts, [(i, i + 1, i + 2, i + 3) for i in range(0, len(verts), 4)], u)
        built.append((o, None))
    # the near land is cut into tiles too
    tile = np.array([(np.mean([nv[i][0] for i in f]), np.mean([nv[i][1] for i in f])) for f in nf])
    key = np.floor((tile[:, 0] - BOX[0]) / 208).astype(int) * 10 + np.floor((tile[:, 1] - BOX[1]) / 214).astype(int)
    lands = []
    normal = np.empty(len(land_near.data.vertices) * 3, np.float32)
    land_near.data.vertices.foreach_get("normal", normal)
    for k in np.unique(key):
        faces = [nf[i] for i in np.flatnonzero(key == k)]
        used = sorted({i for f in faces for i in f})
        at_ = {i: j for j, i in enumerate(used)}
        lands.append(mesh_object(f"land_{k}", [nv[i] for i in used], [tuple(at_[i] for i in f) for f in faces]))
    bpy.ops.object.select_all(action="DESELECT")
    for o in [land_far, way, *lands, *[o for o, _ in built]]:
        o.data.materials.clear()
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(TMP, "track.glb"), use_selection=True, export_format="GLB", export_materials="NONE", export_normals=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_yup=True)
    wide = [json.load(open(os.path.join(TMP, "trees", n + ".json")))[i] for n, i in (("fir_tree_01", 0), ("fir_tree_01", 1), ("fir_tree_01", 2), ("jacaranda_tree", 0), ("tree_small_02", 0))]
    json.dump(dict(near=near, trees=[[round(float(x), 1), round(float(g), 1), round(-float(y), 1), round(float(t), 1), int(k)] for (x, y, k), g, t in zip(places, tree_z, tall)]),
              open(os.path.join(OUT, "trees.json"), "w"), separators=(",", ":"))
    print("DONE export", len(built), "pieces")
