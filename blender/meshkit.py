"""Small numpy mesh toolkit for vehicle builds: triangle soups with normals, clipping, and panels
drawn as 2D outlines that are mapped onto a curved surface."""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


class Soup:
    """Triangles with one normal per vertex, and texture coordinates U when the source has them.
    Every operation here keeps U."""

    def __init__(self, P, N, F, U=None):
        self.P, self.N, self.F = np.asarray(P, float).reshape(-1, 3), np.asarray(N, float).reshape(-1, 3), np.asarray(F, int).reshape(-1, 3)
        self.U = U

    @staticmethod
    def of(ob):
        me = ob.data
        me.calc_loop_triangles()
        nl = len(me.loops)
        vi, n = np.empty(nl, int), np.empty(nl * 3)
        me.loops.foreach_get("vertex_index", vi)
        me.corner_normals.foreach_get("vector", n)
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        f = np.empty(len(me.loop_triangles) * 3, int)
        me.loop_triangles.foreach_get("loops", f)
        U = None
        if me.uv_layers.active:
            U = np.empty(nl * 2)
            me.uv_layers.active.uv.foreach_get("vector", U)
            U = U.reshape(-1, 2)
        return Soup(co.reshape(-1, 3)[vi], n.reshape(-1, 3), f, U)

    def reshaded(self, crease=40, passes=30):
        """New smooth normals: hard edges above `crease` degrees stay, facets inside a surface are ironed out."""
        _, first, inv = np.unique(self.P.round(5), axis=0, return_index=True, return_inverse=True)
        F = inv.ravel()[self.F]
        src = np.flatnonzero((F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2]))
        src = src[np.unique(np.sort(F[src], 1), axis=0, return_index=True)[1]]
        F = F[src]
        me = bpy.data.meshes.new("t")
        me.from_pydata(self.P[first].tolist(), [], F.tolist())
        me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
        me.set_sharp_from_angle(angle=np.radians(crease))
        ob = bpy.data.objects.new("t", me)
        s = Soup.of(ob)
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
        key = np.concatenate([(s.P * 1e5).round(), (s.N * 200).round()], 1)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        P, N, F = s.P[first], s.N[first], inv.ravel()[s.F]
        E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
        a, b = E.T
        for _ in range(passes):
            w = np.clip((np.einsum("ij,ij->i", N[a], N[b]) - 0.88) / 0.12, 0, 1)
            M = N * 0.5
            for k in range(3):
                M[:, k] += np.bincount(a, w * N[b, k], len(N)) + np.bincount(b, w * N[a, k], len(N))
            N = M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)
        if self.U is not None:                                   # one vertex per corner again, each with its own place in the picture
            return Soup(P[F.ravel()], N[F.ravel()], np.arange(F.size), self.U[self.F[src].ravel()])
        return Soup(P, N, F)

    def copy(self):
        return Soup(self.P.copy(), self.N.copy(), self.F.copy(), self.U)

    def mapped(self, fn):
        """Moves points; keeps normals (for gentle remaps)."""
        return Soup(fn(self.P.copy()), self.N, self.F, self.U)

    def faces(self, keep):
        """keep: function of triangle centroids (n,3) -> bool"""
        return Soup(self.P, self.N, self.F[keep(self.P[self.F].mean(1))], self.U)

    def parts(self):
        """Connected pieces, joining vertices that share a position."""
        _, inv = np.unique(self.P.round(4), axis=0, return_inverse=True)
        lab = np.arange(inv.max() + 1)
        T = inv.ravel()[self.F]
        while True:
            m = lab[T].min(1)
            new = lab.copy()
            for k in range(3):
                np.minimum.at(new, T[:, k], m)
            new = new[new]
            if (new == lab).all():
                break
            lab = new
        L = lab[T[:, 0]]
        return [Soup(self.P, self.N, self.F[L == i], self.U).compact() for i in np.unique(L)]

    def compact(self):
        u, inv = np.unique(self.F, return_inverse=True)
        return Soup(self.P[u], self.N[u], inv.reshape(-1, 3), None if self.U is None else self.U[u])

    def box(self):
        q = self.P[np.unique(self.F)]
        return q.min(0), q.max(0)

    def clip(self, f, maxlen=0.03, by_uv=False):
        """Keeps the part where f(P) > 0, or f(U) > 0 with by_uv, cutting triangles along f = 0."""
        P, N, F = self.P, self.N, self.F
        keep_u, U = self.U is not None, self.U if self.U is not None else np.zeros((len(P), 2))
        at = (lambda: f(U)) if by_uv else (lambda: f(P))
        for _ in range(6):  # refine long triangles near the cut so curved cuts stay smooth
            v = at()[F]
            e = np.stack([np.linalg.norm(P[F[:, i]] - P[F[:, (i + 1) % 3]], axis=1) for i in range(3)], 1).max(1)
            hit = (np.abs(v).min(1) < e) & (e > maxlen)
            if not hit.any():
                break
            T, base = F[hit], len(P)
            a, b, c = T.T
            mids = [(a, b), (b, c), (c, a)]
            P = np.concatenate([P] + [(P[i] + P[j]) / 2 for i, j in mids])
            N = np.concatenate([N] + [(N[i] + N[j]) / 2 for i, j in mids])
            U = np.concatenate([U] + [(U[i] + U[j]) / 2 for i, j in mids])
            m = np.arange(len(T))
            ab, bc, ca = base + m, base + len(T) + m, base + 2 * len(T) + m
            F = np.concatenate([F[~hit]] + [np.stack(q, 1) for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
        v = at()
        s = v[F] > 0
        out = [F[s.all(1)]]
        newP, newN, newU, n = [P], [N], [U], len(P)
        for cnt in (1, 2):
            sel = s.sum(1) == cnt
            T, S = F[sel], s[sel]
            if not len(T):
                continue
            k = np.argmax(S if cnt == 1 else ~S, axis=1)  # the odd vertex out
            r = np.arange(len(T))
            a, b, c = T[r, k], T[r, (k + 1) % 3], T[r, (k + 2) % 3]
            ids = []
            for q in (b, c):
                w = (v[a] / (v[a] - v[q]))[:, None]
                newP.append(P[a] + (P[q] - P[a]) * w)
                newN.append(N[a] + (N[q] - N[a]) * w)
                newU.append(U[a] + (U[q] - U[a]) * w)
                ids.append(n + r)
                n += len(T)
            p, q = ids
            out += [np.stack((a, p, q), 1)] if cnt == 1 else [np.stack((p, b, c), 1), np.stack((p, c, q), 1)]
        return Soup(np.concatenate(newP), np.concatenate(newN), np.concatenate(out), np.concatenate(newU) if keep_u else None).compact()

    def mirrored(self):
        s = np.array([-1, 1, 1])
        return Soup(self.P * s, self.N * s, self.F[:, ::-1], self.U)

    def flipped(self):
        return Soup(self.P, -self.N, self.F[:, ::-1], self.U)


def join(*soups):
    P, N, F, b = [], [], [], 0
    for s in soups:
        P.append(s.P); N.append(s.N); F.append(s.F + b); b += len(s.P)
    U = [s.U for s in soups]
    return Soup(np.concatenate(P), np.concatenate(N), np.concatenate(F), None if any(u is None for u in U) else np.concatenate(U))


def merged(s):
    """Corners that share position, normal and texture coordinate become one vertex, so baked shading matches."""
    key = [s.P.round(5), s.N.round(2)] + ([] if s.U is None else [s.U.round(5)])
    _, first, inv = np.unique(np.concatenate(key, 1), axis=0, return_index=True, return_inverse=True)
    F = inv.ravel()[s.F]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
    return Soup(s.P[first], s.N[first], F, None if s.U is None else s.U[first])


def to_object(name, soup, material):
    s = merged(soup.compact()).compact()
    n = s.N / np.maximum(np.linalg.norm(s.N, axis=1, keepdims=True), 1e-9)
    me = bpy.data.meshes.new(name)
    me.from_pydata(s.P.tolist(), [], s.F.tolist())
    me.polygons.foreach_set("use_smooth", np.ones(len(s.F), bool))
    if s.U is not None:
        me.uv_layers.new(name="UVMap").uv.foreach_set("vector", s.U[s.F.ravel()].ravel().astype(np.float32))
    # stored exactly; the older per-corner form rounds, and the exporter then splits every vertex
    me.attributes.new("custom_normal", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(n, np.float32).ravel())
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# --- curves ---------------------------------------------------------------------------------

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def curve(xs, ys):
    """Monotone cubic through the points (no overshoot, continuous slope)."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    h, d = np.diff(xs), np.diff(ys) / np.diff(xs)
    m = np.zeros(len(xs))
    m[0], m[-1] = d[0], d[-1]
    ok = d[:-1] * d[1:] > 0
    w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
    m[1:-1][ok] = ((w1 + w2)[ok] / (w1[ok] / d[:-1][ok] + w2[ok] / d[1:][ok]))

    def f(x):
        x = np.asarray(x, float)
        i = np.clip(np.searchsorted(xs, x) - 1, 0, len(h) - 1)
        t = np.clip((x - xs[i]) / h[i], 0, 1)
        return ((1 + 2 * t) * (1 - t) ** 2 * ys[i] + t * (1 - t) ** 2 * h[i] * m[i]
                + t * t * (3 - 2 * t) * ys[i + 1] + t * t * (t - 1) * h[i] * m[i + 1])
    return f


def rounded(points, radius, step=0.012):
    """Closed polygon with rounded corners, evenly sampled. radius: number or one per corner."""
    pts = [np.asarray(p, float) for p in points]
    n = len(pts)
    rad = [radius] * n if np.isscalar(radius) else radius
    out = []
    for i in range(n):
        p, a, b = pts[i], pts[i - 1], pts[(i + 1) % n]
        u, v = a - p, b - p
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        u, v = u / lu, v / lv
        half = np.arccos(np.clip(u @ v, -1, 1)) / 2
        d = min(rad[i] / np.tan(half), lu * 0.49, lv * 0.49)
        s, e = p + u * d, p + v * d
        k = max(3, int(d * 2 / step))
        for t in np.linspace(0, 1, k):  # conic arc: close to circular, no centre needed
            w = np.sin(half)
            den = (1 - t) ** 2 + 2 * w * t * (1 - t) + t * t
            out.append(((1 - t) ** 2 * s + 2 * w * t * (1 - t) * p + t * t * e) / den)
    return resample(np.array(out), step, closed=True)


def resample(poly, step, closed=False):
    q = np.concatenate([poly, poly[:1]]) if closed else np.asarray(poly, float)
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    s = np.linspace(0, l[-1], max(3, int(round(l[-1] / step))) + 1)
    r = np.stack([np.interp(s, l, q[:, k]) for k in range(q.shape[1])], 1)
    return r[:-1] if closed else r


def offset(poly, d):
    """Moves a closed polygon outwards by d (either winding)."""
    a = np.roll(poly, -1, 0) - np.roll(poly, 1, 0)
    n = np.stack([a[:, 1], -a[:, 0]], 1) / np.linalg.norm(a, axis=1, keepdims=True)
    area = np.sum(poly[:, 0] * np.roll(poly[:, 1], -1) - np.roll(poly[:, 0], -1) * poly[:, 1])
    return poly + n * d * np.sign(area)


def inside(poly, q):
    a, b = poly, np.roll(poly, -1, 0)
    r = np.zeros(len(q), bool)
    for (x0, y0), (x1, y1) in zip(a, b):
        c = (y0 > q[:, 1]) != (y1 > q[:, 1])
        r ^= c & (q[:, 0] < (x1 - x0) * (q[:, 1] - y0) / ((y1 - y0) or 1e-12) + x0)
    return r


def dist(poly, q, closed=False):
    a, b = (poly, np.roll(poly, -1, 0)) if closed else (poly[:-1], poly[1:])
    best = np.full(len(q), 1e9)
    for p0, p1 in zip(a, b):
        d = p1 - p0
        t = np.clip(((q - p0) @ d) / max(d @ d, 1e-12), 0, 1)
        best = np.minimum(best, np.linalg.norm(q - p0 - t[:, None] * d, axis=1))
    return best


# --- panels ---------------------------------------------------------------------------------

def with_normals(fn, q, out, e=1e-4):
    """Points and unit normals of the surface fn(a, b) -> (n,3); `out` is a rough outward direction."""
    a, b = q[:, 0], q[:, 1]
    P = fn(a, b)
    N = np.cross(fn(a + e, b) - fn(a - e, b), fn(a, b + e) - fn(a, b - e))
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-15)
    N *= np.where((N @ np.asarray(out, float)) < 0, -1, 1)[:, None]
    return P, N


def panel(outline, loops, fn, out, spacing=0.035, extra=None):
    """Triangulates `outline` (closed 2D polygon) with nested closed `loops` as hard edges and maps it
    through fn. Returns a list of Soups: [outside every loop, inside loops[0], ...]; a point belongs to
    the last loop that contains it."""
    pts, edges, b = [], [], 0
    for l in [outline] + list(loops):
        pts.append(l)
        edges += [(b + i, b + (i + 1) % len(l)) for i in range(len(l))]
        b += len(l)
    lo, hi = outline.min(0), outline.max(0)
    gx, gy = np.meshgrid(np.arange(lo[0], hi[0], spacing), np.arange(lo[1], hi[1], spacing * 0.87))
    gx[1::2] += spacing / 2
    g = np.stack([gx.ravel(), gy.ravel()], 1)
    if extra is not None:
        g = np.concatenate([g, extra])
    g = g[inside(outline, g)]
    fixed = np.concatenate(pts)
    for l in [outline] + list(loops):
        g = g[dist(l, g, True) > 0.004]
    allp = np.concatenate([fixed, g])
    V, _, F, *_ = delaunay_2d_cdt([Vector(p) for p in allp], edges, [], 0, 1e-6)
    V, F = np.array([v[:] for v in V]), np.array(F)
    c = V[F].mean(1)
    ok = inside(outline, c)
    F, c = F[ok], c[ok]
    zone = np.zeros(len(F), int)
    for i, l in enumerate(loops):
        zone[inside(l, c)] = i + 1
    P, N = with_normals(fn, V, out)
    A = P[F]
    flip = np.einsum("ij,ij->i", np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), N[F].mean(1)) < 0
    F[flip] = F[flip][:, ::-1]
    return [Soup(P, N, F[zone == i]).compact() for i in range(len(loops) + 1)]


def push(soup, d):
    return Soup(soup.P + soup.N * d, soup.N, soup.F)


def rim(loop, fn, out, d0, d1, closed=True):
    """The thickness of a cut edge: a band from offset d0 to d1 along the surface normal."""
    P, N = with_normals(fn, loop, out)
    n = len(P)
    side = np.cross(np.roll(P, -1, 0) - np.roll(P, 1, 0), N)
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-12)
    F = []
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        F += [(i, j, n + j), (i, n + j, n + i)]
    return Soup(np.concatenate([P + N * d0, P + N * d1]), np.concatenate([side, side]), F)


def wall_of(loop, fn, out, depth, outward=False):
    """The cut edge of a loop, facing into it (a hole) or away from it (a raised piece)."""
    s = rim(loop, fn, out, 0, depth)
    away = np.einsum("ij,ij->", s.N, s.P - s.P.mean(0)) > 0
    return faced(s if away == outward else Soup(s.P, -s.N, s.F))


def sweep(path, profile, up=(0, 0, 1), closed_profile=True, caps=True):
    """Sweeps a 2D profile (sideways, up) along a 3D path, with creases where the profile bends sharply."""
    path, profile, up = np.asarray(path, float), np.asarray(profile, float), np.asarray(up, float)
    T = np.gradient(path, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    R = np.cross(T, up)
    R /= np.linalg.norm(R, axis=1, keepdims=True)
    U = np.cross(R, T)
    k, m = len(profile), len(path)
    segs = k if closed_profile else k - 1
    e = np.array([profile[(i + 1) % k] - profile[i] for i in range(segs)])
    en = np.stack([e[:, 1], -e[:, 0]], 1) / np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-12)
    area = np.sum(profile[:, 0] * np.roll(profile[:, 1], -1) - np.roll(profile[:, 0], -1) * profile[:, 1])
    en *= np.sign(area) if closed_profile else 1
    P, N, F, b = [], [], [], 0
    for i in range(segs):
        ends = []
        for v, nb in ((i, (i - 1) % segs), (i + 1, (i + 1) % segs)):
            edge = not closed_profile and ((v == 0) or (v == k - 1))
            n = en[i] if edge or en[i] @ en[nb] < 0.6 else en[i] + en[nb]
            ends.append((profile[v % k], n / np.linalg.norm(n)))
        for q, n in ends:
            P.append(path + R * q[0] + U * q[1])
            N.append(R * n[0] + U * n[1])
        for j in range(m - 1):
            F += [(b + j, b + j + 1, b + m + j + 1), (b + j, b + m + j + 1, b + m + j)]
        b += 2 * m
    if caps and closed_profile:
        for j, s in ((0, -1), (m - 1, 1)):
            P.append(path[j] + R[j] * profile[:, :1] + U[j] * profile[:, 1:])
            N.append(np.repeat(T[j:j + 1] * s, k, 0))
            F += [(b, b + i, b + i + 1) for i in range(1, k - 1)]
            b += k
    return faced(Soup(np.concatenate(P), np.concatenate(N), F))


def lathe(profile, segs, axis_x=True, crease=0.6):
    """Spins (axial, radius) around the X axis."""
    a = np.linspace(0, 2 * np.pi, segs + 1)
    prof = np.asarray(profile, float)
    d = np.diff(prof, axis=0)
    en = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-12)
    P, N, F, b, m = [], [], [], 0, segs + 1
    for i in range(len(d)):
        for v, nb in ((i, i - 1), (i + 1, i + 1)):
            n = en[i] if not 0 <= nb < len(d) or en[i] @ en[nb] < crease else en[i] + en[nb]
            n = n / np.linalg.norm(n)
            P.append(np.stack([np.full(m, prof[v][0]), prof[v][1] * np.cos(a), prof[v][1] * np.sin(a)], 1))
            N.append(np.stack([np.full(m, n[0]), n[1] * np.cos(a), n[1] * np.sin(a)], 1))
        for j in range(segs):
            F += [(b + j, b + j + 1, b + m + j + 1), (b + j, b + m + j + 1, b + m + j)]
        b += 2 * m
    return faced(Soup(np.concatenate(P), np.concatenate(N), F))


def faced(s):
    """Winds every triangle to agree with its normals."""
    A = s.P[s.F]
    flip = np.einsum("ij,ij->i", np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), s.N[s.F].sum(1)) < 0
    s.F[flip] = s.F[flip][:, ::-1]
    return s
