"""The school bus of the bus jump, made from nothing but numbers: blender -b --python bus.py -> app/public/sky/bus.glb
One mesh of some 2,500 triangles, since up to 170 of them stand in a row. Colours are per vertex, with the shade between the parts
baked in; u says what a surface is: 0 paint, 0.5 glass, 1 a lamp. Front towards -Y, as with the vehicles."""
import bpy, os, sys
import numpy as np
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from meshkit import Soup, join

YELLOW, BLACK, GREY, WHITE, RED, AMBER, STEEL, GLASS = (0.86, 0.40, 0.012), (0.012, 0.012, 0.013), (0.09, 0.09, 0.095), (0.80, 0.79, 0.74), (0.60, 0.010, 0.008), (0.85, 0.24, 0.005), (0.33, 0.34, 0.35), (0.010, 0.013, 0.017)
HALF, TOP, LONG = 1.22, 3.12, 5.4  # half its width, its roof, half its length: must match BUS in app/src/stunt.ts
parts = []


def add(s, colour, kind=0.0):
    parts.append((s, colour, kind))


def flat(P, F):
    """Triangles or quads, each facet with its own normal."""
    P = np.asarray(P, float)
    T = np.concatenate([[(q[0], q[i], q[i + 1]) for i in range(1, len(q) - 1)] for q in F])
    q = P[T]
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return Soup(q.reshape(-1, 3), np.repeat(n, 3, 0), np.arange(len(T) * 3).reshape(-1, 3))


def box(x0, x1, y0, y1, z0, z1, colour, kind=0.0, both=False):
    P = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    s = flat(P, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    add(s, colour, kind)
    if both:
        box(-x1, -x0, y0, y1, z0, z1, colour, kind)


def shell(section, ys, colour):
    """A section (x, z), drawn along y with smooth sides; ys holds (y, scale of x, scale of z about the floor)."""
    n = len(section)
    s = np.asarray(section, float)
    d = np.roll(s, -1, 0) - np.roll(s, 1, 0)
    N2 = np.stack([d[:, 1], -d[:, 0]], 1)
    N2 /= np.linalg.norm(N2, axis=1, keepdims=True)
    P = np.concatenate([np.stack([s[:, 0] * a, np.full(n, y), 0.62 + (s[:, 1] - 0.62) * b], 1) for y, a, b in ys])
    N = np.concatenate([np.stack([N2[:, 0], np.zeros(n), N2[:, 1]], 1)] * len(ys))
    F = []
    for k in range(len(ys) - 1):
        for i in range(n):
            j = (i + 1) % n
            a, b, c, e = k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i
            F += [(a, c, b), (a, e, c)]
    body = Soup(P, N, F)
    q = P[np.array(F)]
    wrong = np.einsum("ij,ij->i", np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), N[np.array(F)[:, 0]]) < 0
    body.F[wrong] = body.F[wrong][:, ::-1]
    add(body, colour)
    for k, face in ((0, -1), (len(ys) - 1, 1)):
        ring = P[k * n:(k + 1) * n]
        s2 = flat(np.concatenate([ring, [ring.mean(0)]]), [(i, (i + 1) % n, n) for i in range(n)])
        turn = s2.N[:, 1] * face < 0
        s2.N[turn] *= -1
        s2.F[turn[::3]] = s2.F[turn[::3]][:, ::-1]
        add(s2, colour)


# the body: straight sides with a rounded roof
t = np.linspace(0, np.pi, 13)
roof = [(HALF * np.sign(np.cos(a)) * abs(np.cos(a)) ** 0.55, 2.52 + (TOP - 2.52) * np.sin(a) ** 0.62) for a in t]
section = [(HALF, 0.62), (HALF, 1.45), *roof, (-HALF, 1.45), (-HALF, 0.62)]
FRONT = -3.55
shell(section, [(FRONT, 0.955, 0.985), (FRONT + 0.10, 1, 1), (LONG - 0.12, 1, 1), (LONG, 0.95, 0.975)], YELLOW)
# the bonnet
nose = [(0.98, 0.62), (0.99, 1.30), (0.93, 1.55), (0.72, 1.66), (0, 1.70), (-0.72, 1.66), (-0.93, 1.55), (-0.99, 1.30), (-0.98, 0.62)]
shell(nose, [(-LONG + 0.05, 0.86, 0.90), (-LONG + 0.22, 0.93, 0.95), (FRONT + 0.02, 1.04, 1.03)], YELLOW)
for sx in (1, -1):  # wings over the front wheels
    a = np.linspace(0, np.pi, 9)
    arc = [(-4.42 - 0.66 * np.cos(v), 0.55 + 0.66 * np.sin(v)) for v in a]
    P = [(sx * x, y, z) for x in (0.90, 1.21) for y, z in arc]
    add(flat(P, [((i, i + 1, i + 10, i + 9) if sx < 0 else (i + 9, i + 10, i + 1, i)) for i in range(8)]), YELLOW)
    P = [(sx * 1.21, y, z) for y, z in arc] + [(sx * 1.21, -4.42 - 0.55 * np.cos(v), 0.55 + 0.55 * np.sin(v)) for v in a]
    add(flat(P, [((i, i + 9, i + 10, i + 1) if sx > 0 else (i + 1, i + 10, i + 9, i)) for i in range(8)]), YELLOW)

E = 0.006
# black rub rails along the sides, with the windows between them
for z, h in ((0.78, 0.05), (1.12, 0.06), (1.50, 0.06), (2.50, 0.05)):
    box(HALF - 0.01, HALF + 0.022, FRONT + 0.12, LONG - 0.10, z, z + h, BLACK, both=True)
count = 11
y0, step = FRONT + 0.95, (LONG - 0.35 - FRONT - 0.95) / count
for i in range(count):
    a, b = y0 + i * step + 0.045, y0 + (i + 1) * step - 0.045
    for sx in (1, -1):
        x0, x1 = sorted((sx * (HALF - 0.02), sx * (HALF + E)))
        box(x0, x1, a - 0.025, b + 0.025, 1.70, 2.42, BLACK)
        x0, x1 = sorted((sx * HALF, sx * (HALF + E * 2)))
        box(x0, x1, a, b, 1.73, 2.05, GLASS, 0.5)
        box(x0, x1, a, b, 2.09, 2.39, GLASS, 0.5)
# the door on the right, the driver's window on the left
box(-HALF - E, -HALF + 0.02, FRONT + 0.14, FRONT + 0.86, 0.70, 2.44, BLACK)
for a, b in ((0.18, 0.48), (0.52, 0.82)):
    box(-HALF - 2 * E, -HALF, FRONT + a, FRONT + b, 0.80, 1.48, GLASS, 0.5)
    box(-HALF - 2 * E, -HALF, FRONT + a, FRONT + b, 1.54, 2.38, GLASS, 0.5)
box(HALF - 0.02, HALF + E, FRONT + 0.16, FRONT + 0.86, 1.58, 2.42, BLACK)
box(HALF, HALF + 2 * E, FRONT + 0.20, FRONT + 0.82, 1.62, 2.38, GLASS, 0.5)
# windscreen, and the board above it
box(-1.08, 1.08, FRONT - E, FRONT + 0.03, 1.66, 2.48, BLACK)
box(-1.04, -0.02, FRONT - 2 * E, FRONT, 1.70, 2.44, GLASS, 0.5)
box(0.02, 1.04, FRONT - 2 * E, FRONT, 1.70, 2.44, GLASS, 0.5)
for y, face in ((FRONT, -1), (LONG, 1)):
    a, b = sorted((y + face * 0.012, y - face * 0.05))
    box(-0.62, 0.62, a, b, 2.60, 2.90, YELLOW)
    for x in (-0.98, -0.78, 0.78, 0.98):  # its warning lamps
        a, b = sorted((y + face * 0.05, y - face * 0.05))
        box(x - 0.115, x + 0.115, a, b, 2.58, 2.81, BLACK)
        a, b = sorted((y + face * 0.062, y))
        box(x - 0.08, x + 0.08, a, b, 2.615, 2.775, RED if abs(x) > 0.9 else AMBER, 1.0 if abs(x) > 0.9 else 0.0)
# the back: emergency door, windows, lamps, bumper
box(-0.42, 0.42, LONG - 0.02, LONG + E, 0.75, 2.44, BLACK)
box(-0.40, 0.40, LONG, LONG + 2 * E, 0.77, 1.50, YELLOW)
box(-0.35, 0.35, LONG, LONG + 2 * E, 1.62, 2.38, GLASS, 0.5)
box(0.52, 1.02, LONG, LONG + 2 * E, 1.68, 2.36, GLASS, 0.5, both=True)
box(0.86, 1.08, LONG - 0.02, LONG + 0.03, 1.18, 1.38, RED, 1.0, both=True)
box(-1.2, 1.2, LONG - 0.05, LONG + 0.14, 0.50, 0.74, BLACK)
# grille, headlamps, front bumper
box(-0.55, 0.55, -LONG - 0.005, -LONG + 0.3, 0.80, 1.38, BLACK)
for z in np.linspace(0.86, 1.30, 6):
    box(-0.52, 0.52, -LONG - 0.02, -LONG + 0.02, z, z + 0.03, STEEL)
box(0.60, 0.82, -LONG - 0.01, -LONG + 0.25, 1.00, 1.22, WHITE, both=True)
box(-1.18, 1.18, -LONG - 0.14, -LONG + 0.08, 0.50, 0.76, BLACK)
# mirrors, hatches in the roof, undercarriage
box(1.24, 1.42, FRONT - 0.30, FRONT - 0.24, 1.72, 2.16, BLACK, both=True)
box(1.10, 1.30, FRONT - 0.27, FRONT + 0.05, 1.90, 1.94, BLACK, both=True)
for y in (-1.4, 2.4):
    box(-0.32, 0.32, y - 0.32, y + 0.32, TOP - 0.03, TOP + 0.045, WHITE)
box(-0.95, 0.95, -4.9, LONG - 0.1, 0.38, 0.64, BLACK)
for y in (-4.42, 2.75):
    for sx in (1, -1):
        profile = [(0.0, 0.0), (0.0, 0.20), (0.05, 0.27), (0.02, 0.30), (0.02, 0.46), (-0.03, 0.50), (-0.22, 0.50), (-0.25, 0.44)]  # out, radius
        a = np.linspace(0, 2 * np.pi, 21)[:-1]
        for (o0, r0), (o1, r1) in zip(profile, profile[1:]):
            P = [(sx * (1.13 + o), y + r * np.cos(v), 0.50 + r * np.sin(v)) for o, r in ((o0, r0), (o1, r1)) for v in a]
            m = len(a)
            s = flat(P, [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)])
            mid = s.P[s.F].mean(1) - (sx * 1.0, y, 0.50)
            wrong = np.einsum("ij,ij->i", mid, s.N[s.F[:, 0]]) < 0
            s.F[wrong] = s.F[wrong][:, ::-1]
            s.N[np.repeat(wrong, 3)] *= -1
            add(s, BLACK if r0 >= 0.30 else GREY if r0 < 0.2 else STEEL)
    box(-1.0, 1.0, y - 0.55, y + 0.55, 0.45, 0.95, BLACK)

# light from all round that reaches each point, by rays against the whole bus and the ground
s = join(*[p for p, _, _ in parts])
colour = np.concatenate([np.tile(c, (len(p.P), 1)) for p, c, _ in parts])
kind = np.concatenate([np.full(len(p.P), k) for p, _, k in parts])
used = np.zeros(len(s.P), bool)
used[s.F] = True
tree = BVHTree.FromPolygons(s.P.tolist(), s.F.tolist())
rng = np.random.default_rng(3)
ways = rng.normal(size=(72, 3))
ways /= np.linalg.norm(ways, axis=1, keepdims=True)
shade = np.ones(len(s.P))
seen = {}
for i in np.flatnonzero(used):
    p, n = s.P[i], s.N[i]
    key = (*p.round(3), *n.round(1))
    if key not in seen:
        got = whole = 0.0
        for w in ways:
            w = w if w @ n > 0 else -w
            c = w @ n
            whole += c
            free = tree.ray_cast((p + n * 0.012).tolist(), w.tolist(), 2.2)[0] is None
            ground = w[2] < 0 and p[2] < -w[2] * 2.2
            got += c * free * (0.45 if ground else 1)
        seen[key] = got / whole if whole else 1
    shade[i] = 0.12 + 0.88 * seen[key]
colour = colour * np.where(kind > 0.9, 1, shade)[:, None]

# one vertex for all corners that share place, normal, colour and kind
key = np.concatenate([s.P.round(4), s.N.round(2), colour.round(3), kind[:, None]], 1)
_, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
F = inv.ravel()[s.F]
F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
u, inv = np.unique(F, return_inverse=True)
P, N, C, K, F = s.P[first][u], s.N[first][u], colour[first][u], kind[first][u], inv.reshape(-1, 3)
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new("bus")
me.from_pydata(P.tolist(), [], F.tolist())
me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
me.uv_layers.new(name="UVMap").uv.foreach_set("vector", np.stack([K, 0 * K], 1)[F.ravel()].ravel().astype(np.float32))
me.attributes.new("custom_normal", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", N.astype(np.float32).ravel())
at = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
at.data.foreach_set("color", np.concatenate([C, np.ones((len(C), 1))], 1).astype(np.float32).ravel())
me.color_attributes.active_color = at
ob = bpy.data.objects.new("bus", me)
bpy.context.scene.collection.objects.link(ob)
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "out", "bus.glb"), export_format="GLB", export_materials="NONE", export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_yup=True)
print("DONE bus", len(P), "vertices", len(F), "triangles, height", round(float(P[:, 2].max()), 3), "length", round(float(np.ptp(P[:, 1])), 2))
