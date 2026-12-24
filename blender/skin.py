"""Details laid onto the curved outside of a body: panel gaps, fuel doors, lamps, badges. Everything is drawn flat, as seen
from one side, and dropped onto the surface. Coordinates of a drawing: left and right (y, z), front and rear (x, z), top (x, y)."""
import numpy as np
from mathutils.bvhtree import BVHTree
from convert import letters, number_plate
from meshkit import Soup, curve, faced, inside, join, lathe, panel, resample, rounded, sweep

VIEW = {"left": ((1, 2), 0, 1), "right": ((1, 2), 0, -1), "top": ((0, 1), 2, 1), "front": ((0, 2), 1, -1), "rear": ((0, 2), 1, 1)}


class Skin:
    def __init__(self, *soups):
        self.s = join(*[Soup(q.P, q.N, q.F) for q in soups])
        self.tree = BVHTree.FromPolygons(self.s.P.tolist(), self.s.F.tolist())

    def at(self, view, q):
        """Points on the outside under the drawing's points q (n, 2), the smooth normals there, and which rays hit."""
        (i, j), k, side = VIEW[view]
        o, d = np.zeros((len(q), 3)), np.zeros(3)
        o[:, i], o[:, j], o[:, k], d[k] = q[:, 0], q[:, 1], 9 * side, -side
        P, tri = np.zeros((len(q), 3)), np.full(len(q), -1)
        for n, p in enumerate(o.tolist()):
            hit, _, t, _ = self.tree.ray_cast(p, d.tolist())
            if hit:
                P[n], tri[n] = hit, t
        F = self.s.F[tri]
        a, b, c = (self.s.P[F[:, m]] for m in range(3))
        area = lambda u, v: np.linalg.norm(np.cross(u, v), axis=1)
        w = np.stack([area(b - P, c - P), area(c - P, a - P), area(a - P, b - P)], 1) + 1e-12
        N = np.einsum("ij,ijk->ik", w, self.s.N[F])
        N *= np.where(N[:, k] * side < 0, -1, 1)[:, None]
        return P, N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9), tri >= 0

    def flat(self, view, q, F, lift):
        P, N, ok = self.at(view, q)
        k = VIEW[view][1]
        F = np.asarray(F)[ok[F].all(1) & (np.ptp(P[F][..., k], axis=1) < 0.05)]
        return faced(Soup(P + N * lift, N, F)).compact()

    def patch(self, view, outline, lift=0.0015, spacing=0.02, edge=True):
        """A closed outline filled in, lying `lift` above the body, with sides that reach down to it."""
        outline = np.asarray(outline, float)
        top = panel(outline, [], lambda a, b: np.column_stack([a, b, 0 * a]), (0, 0, 1), spacing)[0]
        out = [self.flat(view, top.P[:, :2], top.F, lift)]
        if edge:
            P, N, ok = self.at(view, outline)
            n, m = len(P), (P + N * lift).mean(0)
            side = np.cross(np.roll(P, -1, 0) - np.roll(P, 1, 0), N)
            side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
            side *= np.sign(np.einsum("ij,ij->", side, P - m))
            ring = [f for i in range(n) if ok[i] and ok[(i + 1) % n] for f in ((i, (i + 1) % n, n + i), ((i + 1) % n, n + (i + 1) % n, n + i))]
            out.append(faced(Soup(np.concatenate([P + N * lift, P - N * 0.002]), np.concatenate([side, side]), ring)))
        return join(*out)

    def line(self, view, points, width=0.0035, closed=False, lift=0.0010, step=0.010):
        """A narrow band along points: a gap between panels, or a bright strip."""
        c = resample(np.asarray(points, float), step, closed)
        d = np.roll(c, -1, 0) - np.roll(c, 1, 0) if closed else np.gradient(c, axis=0)
        side = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9) * width / 2
        n = len(c)
        F = [f for i in range(n if closed else n - 1) for j in [(i + 1) % n] for f in ((i, j, n + j), (i, n + j, n + i))]
        return self.flat(view, np.concatenate([c + side, c - side]), F, lift)

    def text(self, view, words, centre, length, slope=0.0, font="arialbi", lift=0.0020):
        """Raised lettering that reads properly from that side."""
        V, F = letters(words, font, 1)
        u, v = (V * length).T
        turn = {"left": 1, "right": -1, "top": 1, "front": 1, "rear": -1}[view]
        return self.flat(view, np.column_stack([centre[0] + u * turn, centre[1] + v + u * slope]), F, lift)

    def grille(self, view, outline, spacing=0.018, width=0.004, style="mesh", lift=0.003):
        """Bars inside an outline: a diamond "mesh", "honeycomb", or horizontal "bars"."""
        outline = np.asarray(outline, float)
        lo, hi = outline.min(0), outline.max(0)
        m, r = (lo + hi) / 2, np.linalg.norm(hi - lo) / 2
        runs = []
        if style == "honeycomb":
            h = spacing / np.sqrt(3)
            for i in range(-int(r / h / 1.5) - 1, int(r / h / 1.5) + 2):
                for j in range(-int(r / spacing) - 1, int(r / spacing) + 2):
                    c = m + (1.5 * h * i, spacing * (j + (i % 2) / 2))
                    p = [c + h * np.array((np.cos(a), np.sin(a))) for a in np.radians((0, 60, 120, 180))]
                    runs += [np.array(p)]
        else:
            for a in ((0,) if style == "bars" else (35, -35)):
                d = np.array((np.cos(np.radians(a)), np.sin(np.radians(a))))
                n = np.array((-d[1], d[0]))
                runs += [m + n * k * spacing + d * np.linspace(-r, r, max(4, int(2 * r / 0.010)))[:, None] for k in range(-int(r / spacing) - 1, int(r / spacing) + 2)]
        out = []
        for p in runs:
            ok = inside(outline, p)
            cut = np.flatnonzero(np.diff(np.concatenate([[0], ok, [0]]).astype(int)))
            out += [self.line(view, p[i:j], width, lift=lift, step=0.02 if style != "honeycomb" else 0.004) for i, j in zip(cut[::2], cut[1::2]) if j - i > 1]
        return join(*[q for q in out if len(q.F)])

    def plate(self, add, text, view, at, size=(0.305, 0.152), lift=0.004, name="plate"):
        """A number plate resting on the highest spots behind it."""
        w, h = np.array(size) * 0.42
        q = np.array(at) + [(-w, -h), (w, -h), (w, h), (-w, h), (0, 0)]
        P, _, ok = self.at(view, q)
        P = P[ok]
        k, side = VIEW[view][1:]
        lean = np.polyfit(P[:, 2], P[:, k], 1)[0]
        n = np.zeros(3)
        n[k], n[2] = side, -lean * side
        n /= np.linalg.norm(n)
        c = np.zeros(3)
        c[VIEW[view][0][0]], c[2] = at
        c[k] = np.polyval(np.polyfit(P[:, 2], P[:, k], 1), at[1])
        c += n * (((P - c) @ n).max() + lift + 0.006)
        number_plate(add, text, c, n, size, name)


def worn(out, *skip):
    """The outside of everything built so far that is not see-through."""
    skip += ("glass", "privacy", "lens_clear", "screen")
    return Skin(*[Soup.of(o) for o in out if o.data.materials[0].name not in skip])


def evened(skin, view, a, b, order=3):
    """A smooth stand-in for a rough or broken stretch of the body: a curved sheet through most of it. a, b: from-to ranges."""
    k = VIEW[view][1]
    u, v = (g.ravel() for g in np.meshgrid(np.linspace(*a, 33), np.linspace(*b, 17)))
    q = np.column_stack([u, v])
    P, _, ok = skin.at(view, q)
    s, t = (u - np.mean(a)) / np.ptp(a) * 2, (v - np.mean(b)) / np.ptp(b) * 2
    M = np.column_stack([s ** i * t ** j for i in range(order + 2) for j in range(order) if i + j <= order + 1])
    w = np.linalg.lstsq(M[ok], P[ok][:, k], rcond=None)[0]
    for _ in range(6):
        r = np.abs(M @ w - P[:, k])
        ok &= r < max(0.003, np.percentile(r[ok], 85))
        w = np.linalg.lstsq(M[ok], P[ok][:, k], rcond=None)[0]
    P = np.zeros((len(q), 3))
    P[:, VIEW[view][0][0]], P[:, VIEW[view][0][1]], P[:, k] = u, v, M @ w
    g = P.reshape(17, 33, 3)
    N = np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0)).reshape(-1, 3)
    N *= np.where(N[:, k] * VIEW[view][2] < 0, -1, 1)[:, None] / np.linalg.norm(N, axis=1, keepdims=True)
    i = np.array([r * 33 + c for r in range(16) for c in range(32)])
    return Skin(faced(Soup(P, N, np.concatenate([np.stack([i, i + 1, i + 34], 1), np.stack([i, i + 34, i + 33], 1)]))))


def uv_under(soup, view, a, b, step=0.0015):
    """Texture coordinates of the outside of a textured soup inside a from-to box, to repaint what is drawn there."""
    (i, j), k, side = VIEW[view]
    tree = BVHTree.FromPolygons(soup.P.tolist(), soup.F.tolist())
    out, d = [], np.zeros(3)
    d[k] = -side
    for u in np.arange(min(a), max(a), step):
        for v in np.arange(min(b), max(b), step):
            o = np.zeros(3)
            o[i], o[j], o[k] = u, v, 9 * side
            hit, _, t, _ = tree.ray_cast(o.tolist(), d.tolist())
            if hit:
                A = np.vstack([soup.P[soup.F[t]].T, np.ones(3)])
                w = np.linalg.lstsq(A, np.array([*hit, 1.0]), rcond=None)[0]
                out.append(w @ soup.U[soup.F[t]])
    return np.array(out)


def bent(points, times=3, closed=False):
    """Rounds the corners of a line."""
    p = np.asarray(points, float)
    for _ in range(times):
        q = np.roll(p, -1, 0) if closed else p[1:]
        a = p if closed else p[:-1]
        c = np.stack([a * 0.75 + q * 0.25, a * 0.25 + q * 0.75], 1).reshape(-1, p.shape[1])
        p = c if closed else np.concatenate([p[:1], c, p[-1:]])
    return p


def mirrored(points):
    return np.asarray(points, float)[::-1] * (-1, 1)


def box(a0, b0, a1, b1, radius=0.01, step=0.008):
    return rounded([(a0, b0), (a1, b0), (a1, b1), (a0, b1)], radius, step)


def ring(a, b, radius, radius2=None, n=48):
    t = np.linspace(0, 2 * np.pi, n + 1)[:-1]
    return np.column_stack([a + radius * np.cos(t), b + (radius2 or radius) * np.sin(t)])


def pipe(x, y, z, radius=0.032, length=0.12, flat=1.0):
    """An exhaust tip that points backwards, its end at y. (bright pipe, black inside)"""
    turn = lambda s: Soup(s.P[:, (1, 0, 2)] * (1, 1, flat) + (x, y, z), s.N[:, (1, 0, 2)], s.F)
    r = radius
    tube = lathe([(-length, r), (-0.004, r), (0, r - 0.0015), (-0.003, r - 0.004), (-0.05, r - 0.005)][::-1], 32)
    hole = lathe([(-0.045, 0.0005), (-0.045, r - 0.004)], 32)
    return faced(turn(tube)), faced(turn(hole))


def oval_ring(a, b, rx, rz, width):
    """An elliptic ring as an outline that can be handed to patch: outer edge there, inner edge back."""
    out, inn = ring(a, b, rx, rz), ring(a, b, rx - width, rz - width)
    return np.concatenate([out, out[:1], inn[:1], inn[::-1]])


def toyota(skin, view, at, size):
    """The three-oval emblem, `size` wide."""
    a, b = at
    k = size / 2
    L = lambda rx, rz, da=0, db=0: skin.line(view, ring(a + da, b + db, rx * k, rz * k), 0.11 * k, True, 0.004, 0.004)
    return join(L(0.95, 0.63), L(0.27, 0.56), L(0.58, 0.24, db=0.33 * k))


PONY = [(-1, .22), (-.92, .36), (-.78, .50), (-.70, .46), (-.52, .40), (-.30, .25), (-.05, .20), (.25, .24), (.45, .22), (.62, .30), (.85, .28), (1, .18),
        (.80, .16), (.60, .12), (.50, .02), (.55, -.12), (.78, -.28), (.92, -.42), (.80, -.42), (.60, -.30), (.40, -.18), (.30, -.22), (.38, -.38), (.30, -.46),
        (.18, -.24), (.10, -.08), (-.20, -.10), (-.36, -.12), (-.48, -.30), (-.66, -.38), (-.70, -.30), (-.56, -.20), (-.50, -.06), (-.66, -.10), (-.86, -.20),
        (-.92, -.12), (-.70, .02), (-.58, .10), (-.64, .24), (-.78, .24), (-.90, .16)]


def pony(skin, view, at, size, lift=0.004):
    """A galloping horse, `size` wide."""
    return skin.patch(view, bent(np.array(PONY) * size / 2 + at, 1, True), lift, 0.008)


def bmw(add, skin, mat, view, at, r, name):
    """The round emblem: bright rim, black ring, blue and white quarters."""
    from convert import recolour
    recolour(mat, "blue", "trim", (0.005, 0.10, 0.42))
    a, b = at
    add(name + "ring", "trim", skin.patch(view, ring(a, b, r), 0.0020, 0.01))
    add(name + "rim", "chrome", skin.line(view, ring(a, b, r), r * 0.07, True, 0.0035, 0.004), skin.line(view, ring(a, b, r * 0.60), r * 0.05, True, 0.0035, 0.004))
    for k in range(4):
        t = np.radians(np.linspace(90 * k, 90 * k + 90, 13))
        q = np.concatenate([[(a, b)], np.column_stack([a + 0.59 * r * np.cos(t), b + 0.59 * r * np.sin(t)])])
        add(f"{name}{k}", "plate" if k % 2 == 0 else "blue", skin.patch(view, q, 0.0030, 0.01, edge=False))


def mitsubishi(skin, view, at, size):
    """Three diamonds."""
    k, out = size * 0.29, []
    for a in (90, 210, 330):
        d = np.array((np.cos(np.radians(a)), np.sin(np.radians(a))))
        n = np.array((-d[1], d[0])) * np.tan(np.radians(30))
        out.append(skin.patch(view, resample(np.array([0 * d, (d + n) / 1.0, 2 * d, d - n]) * k + at, 0.004, True), 0.003, 0.01))
    return join(*out)


def grid(P, rows, cols, towards):
    """A smooth sheet from rows x cols points, facing `towards`."""
    g = P.reshape(rows, cols, 3)
    N = np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0)).reshape(-1, 3)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    N *= np.where(np.einsum("ij,ij->i", N, np.broadcast_to(towards, N.shape)) < 0, -1, 1)[:, None]
    i = (np.arange(rows - 1)[:, None] * cols + np.arange(cols - 1)).ravel()
    return faced(Soup(P, N, np.concatenate([np.stack([i, i + 1, i + cols + 1], 1), np.stack([i, i + cols + 1, i + cols], 1)])))


def rod(points, radius, n=12, flat=1.0):
    a = np.linspace(0, 2 * np.pi, n + 1)[:-1]
    return sweep(resample(bent(points, 2), 0.02), np.column_stack([np.cos(a) * radius, np.sin(a) * radius * flat]), up=(0, 0.3, 1))


def mirrors(add, foot, head, look="trim", half=(0.078, 0.046, 0.040), stalk=0.009, square=0.6):
    """A pair of rear-view mirrors. foot, head: where the left stalk starts and the middle of its housing."""
    foot, head = np.array(foot, float), np.array(head, float)
    t = np.linspace(0, 2 * np.pi, 49)
    p = lambda v: np.sign(v) * np.abs(v) ** square
    edge = np.stack([p(np.cos(t)) * half[0], 0 * t, p(np.sin(t)) * half[1]], 1)
    s = np.linspace(0, np.pi / 2, 12)
    P = (edge[None] * np.cos(s)[:, None, None] ** 0.7 - np.outer(np.sin(s), (0, half[2], 0))[:, None]).reshape(-1, 3)
    shell = grid(P, 12, 49, P + (0, 1e-4, 0))
    lip = grid(np.concatenate([edge, edge * 0.90 - (0, 0.004, 0)]), 2, 49, (0, 1, 0))
    glass = grid(np.concatenate([edge * 0.90, edge * 0]) - (0, 0.004, 0), 2, 49, (0, 1, 0))
    glass.N[:] = 0, 1, 0
    turn = np.radians(8)                                          # the glass looks a little inwards, at the rider
    M = np.array([(np.cos(turn), np.sin(turn), 0), (-np.sin(turn), np.cos(turn), 0), (0, 0, 1)])
    put = lambda q: Soup(q.P @ M + head, q.N @ M, q.F)
    arm = rod([foot, foot * (0.45, 0.6, 0.35) + head * (0.55, 0.4, 0.65), head - (half[0] * 0.35, half[2] * 0.4, 0)], stalk, flat=0.8)
    for side, turned in ((1, lambda q: q), (-1, Soup.mirrored)):
        add(f"mirror{side}", look, turned(join(put(shell), put(lip), arm)))
        add(f"mirrorglass{side}", "chrome", turned(put(glass)))


def bullet(add, name, foot, tip, lens="lens_amber", back=1, radius=0.024, look="chrome"):
    """A pair of round lamps on stalks. foot, tip: stalk's start and the lamp's middle on the left; back: 1 shines backwards."""
    turn = lambda s: Soup(s.P[:, (1, 0, 2)] * (1, back, 1) + tip, s.N[:, (1, 0, 2)] * (1, back, 1), s.F)
    r = radius
    cup = faced(turn(lathe([(-0.045, 0.002), (-0.040, r * 0.45), (-0.022, r * 0.85), (0.004, r), (0.006, r * 0.94)], 28)))
    lamp = faced(turn(lathe([(0.004, r * 0.94), (0.012, r * 0.80), (0.017, r * 0.45), (0.018, 0.001)], 28)))
    for side, turned in ((1, lambda q: q), (-1, Soup.mirrored)):
        add(f"{name}{side}", look, turned(join(cup, rod([foot, tip], 0.006))))
        add(f"{name}lens{side}", lens, turned(lamp))


class Windscreen:
    """A smooth screen in place of a scanned one: its lower edge follows the points (x, z), its top is an arc.
    top: (y, z) of the middle of the upper edge."""

    def __init__(self, skin, edge, top, bulge=0.02):
        x, z = np.array(edge, float).T
        self.low, self.wide, self.top, self.bulge = curve(x, z), x[-1], top, bulge
        q = np.linspace(-1, 1, 41) * self.wide
        P, _, ok = skin.at("front", np.column_stack([q, self.low(np.abs(q)) - 0.010]))
        M = np.stack([(q / self.wide) ** (2 * i) for i in range(3)], 1)
        for _ in range(5):
            w = np.linalg.lstsq(M[ok], P[ok, 1], rcond=None)[0]
            r = np.abs(M @ w - P[:, 1])
            ok &= r < max(0.004, np.percentile(r[ok], 85))
        self.w = w

    def y(self, x, z):
        s = np.minimum(np.abs(x) / self.wide, 1)
        low, zl = np.stack([s ** (2 * i) for i in range(3)], -1) @ self.w - 0.006, self.low(s * self.wide)
        zt, yt = self.arc(s), self.top[0] + (self.w.sum() - 0.006 - self.top[0]) * s ** 2
        v = (z - zl) / np.maximum(zt - zl, 0.004)
        return low + (yt - low) * v - self.bulge * 4 * v * (1 - v) * (1 - s ** 2)

    def arc(self, s):
        return self.top[1] - (self.top[1] - self.low(self.wide) - 0.006) * s ** 2.4

    def covers(self, P, deep=0.04):
        """Above zero for the old screen, which can go."""
        s = np.minimum(np.abs(P[:, 0]), self.wide)
        return np.minimum(np.minimum(P[:, 2] - self.low(s) - 0.010, (self.wide - np.abs(P[:, 0])) * 2), self.y(P[:, 0], P[:, 2]) + deep - P[:, 1])

    def sheet(self):
        x, v = (g.ravel() for g in np.meshgrid(np.sin(np.linspace(-1, 1, 41) * np.pi / 2) * self.wide, np.linspace(0, 1, 17)))
        s = np.abs(x) / self.wide
        z = self.low(np.abs(x)) * (1 - v) + self.arc(s) * v
        return grid(np.column_stack([x, self.y(x, z), z]), 17, 41, (0, -0.8, 0.5))

    def rim(self):
        x = np.sin(np.linspace(-1, 1, 41) * np.pi / 2) * self.wide
        z = self.arc(np.abs(x) / self.wide)
        q = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * 0.0022
        return sweep(np.column_stack([x, self.y(x, z), z]), q)


def dial(add, skin, x, z, radius, words, name):
    """The scale and needle of a round instrument, seen from behind."""
    out = []
    for i, a in enumerate(np.radians(np.linspace(225, -45, 19))):
        d = np.array((-np.cos(a), np.sin(a)))                     # seen from behind, left is +x
        out.append(skin.line("rear", [(x, z) + d * radius * (0.72 if i % 2 == 0 else 0.80), (x, z) + d * radius * 0.90], 0.0022 if i % 2 == 0 else 0.0012, lift=0.0015, step=0.004))
    add(name, "white", join(*out, skin.text("rear", words, (x, z - radius * 0.42), radius * 0.5, font="arialbd", lift=0.0015)))
    d = np.array((-np.cos(np.radians(225)), np.sin(np.radians(225))))
    add(name + "needle", "lens_red", skin.line("rear", [(x, z) - d * radius * 0.12, (x, z) + d * radius * 0.74], 0.0030, lift=0.0030, step=0.004))
