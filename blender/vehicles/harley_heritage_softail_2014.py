"""2014 Harley-Davidson Heritage Softail Classic, from a Fat Boy, the same Softail frame: black, with the Heritage's
windshield, saddlebags, whitewall tyres and wire wheels added. The tank console and headlamp are still the Fat Boy's."""
import numpy as np
from convert import adder, dressed, recolour, stand
from meshkit import Soup, faced, join, lathe, sweep

VIEW = (8.2, 0.60)
PAINT = ((0.006, 0.006, 0.007), 0.0, 0.25)
LOOK = {"chrome": "chrome", "black_medium": "trim", "black_matte": "dark", "black_shiny": "trim", "black_rubber": "saddle", "beige": "paint",
        "tire_rubber": "rubber", "seats": "saddle", "orange_signal": "lens_amber", "light_red": "lens_red", "headlight": "reflector", "Cylinder.077": "chrome"}
WB = 1.645


def sheet(P, N, rows, cols):
    """Triangles for a grid of points, row by row."""
    i = (np.arange(rows - 1)[:, None] * cols + np.arange(cols - 1)).ravel()
    return faced(Soup(P, N, np.concatenate([np.stack([i, i + 1, i + cols + 1], 1), np.stack([i, i + cols + 1, i + cols], 1)])))


def bag(x):
    """A soft-edged leather box."""
    a, b = [q.ravel() for q in np.meshgrid(np.linspace(-np.pi, np.pi, 41), np.linspace(-np.pi / 2, np.pi / 2, 21))]
    p = lambda v: np.sign(v) * np.abs(v) ** 0.35
    P = np.stack([p(np.cos(b)) * p(np.cos(a)), p(np.cos(b)) * p(np.sin(a)), p(np.sin(b))], 1)
    return sheet(P * (0.085, 0.215, 0.150) + (x, WB / 2 + 0.02, 0.54), P / np.linalg.norm(P, axis=1, keepdims=True), 21, 41).reshaded(50)


def windshield():
    u, v = [q.ravel() for q in np.meshgrid(np.linspace(-1, 1, 25), np.linspace(0, 1, 15))]
    P = np.stack([u * 0.27 * (1 - 0.30 * v ** 5), -0.72 + 0.17 * v + 0.10 * u ** 2, 0.97 + 0.44 * v - 0.05 * u ** 2 * v], 1)
    edge = np.concatenate([P[u == -1], P[v == 1][1:-1], P[u == 1][::-1], P[v == 0][::-1]])
    q = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * 0.004
    return sheet(P, np.tile((0.0, -0.94, 0.34), (len(P), 1)), 15, 25), sweep(edge, q)


def spokes(y, z, hub, rim, width):
    q, out = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * 0.0018, []
    for k in range(40):
        a, side = k * np.pi / 20, 1 if k % 2 else -1
        b = a + (0.55 if k % 4 < 2 else -0.55)
        ends = [(side * width, y + hub * np.cos(b), z + hub * np.sin(b)), (side * 0.010, y + rim * np.cos(a), z + rim * np.sin(a))]
        out.append(sweep(np.array(ends), q, up=(1, 0, 0.01), caps=False))
    core = lathe([(-width, 0.012), (-width, hub), (width, hub), (width, 0.012)], 32)
    return join(*out, Soup(core.P + (0, y, z), core.N, core.F))


def build(root, mat):
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    recolour(mat, "white", "rubber", (0.62, 0.61, 0.58))
    raw = dressed(root, "harley-fat-boy-thin", mat, LOOK, {"wheel": None}, turn=2)
    stand(raw, WB, "cruiser")
    out, add = adder(mat)
    for kind, s, n in raw:
        if kind == "rubber":
            y = -WB / 2 if s.P[:, 1].mean() < 0 else WB / 2
            z = s.box()[1][2] / 2
            r = lambda P: np.hypot(P[:, 1] - y, P[:, 2] - z) / z
            band = lambda P: np.minimum(r(P) - 0.77, 0.91 - r(P))
            add(n + "white", "white", s.clip(band))
            add(n, kind, s.clip(lambda P: -band(P)))
            add(n + "spokes", "chrome", spokes(y, z, 0.045, z * 0.72, 0.035))
        else:
            add(n, kind, s)
    glass, edge = windshield()
    add("windshield", "lens_clear", glass)
    add("windshieldedge", "chrome", edge)
    for sx in (1, -1):
        add(f"bag{sx}", "saddle", bag(sx * 0.225))
        stud = lathe([(0.0, 0.017), (0.006, 0.015), (0.009, 0.0)], 20)
        stud = stud if sx > 0 else stud.mirrored()
        for y in (-0.10, 0.10):
            add(f"stud{sx}{y}", "chrome", Soup(stud.P + (sx * 0.309, WB / 2 + 0.02 + y, 0.58), stud.N, stud.F))
    return out
