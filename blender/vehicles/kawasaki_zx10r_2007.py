"""2007 Kawasaki Ninja ZX-10R, from a photo scan of the same motorcycle. The daylight in the scan's picture is taken out:
the paint gets one even colour under clear coat, the black parts are black again, and tyres, lamps, screen and plate are new."""
import bmesh
import numpy as np
from convert import adder, colour_node, dressed, load, number_plate, picture, pixels, place, recolour, sample, textured
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from meshkit import Soup, faced, join, smooth
from skin import grid, worn
from wheels import bike_tyre

VIEW = (8.2, 0.60)
WB = 1.390
EVEN_SHADE = True
RED = np.array((0.62, 0.035, 0.040))                             # Passion Red, as the picture stores it


def circle(p, near):
    """Centre (y, z) and radius of a tyre, from the outermost points below and beside the axle."""
    c = np.array(near, float)
    for _ in range(4):
        d = p[:, 1:] - c
        r, a = np.hypot(*d.T), np.degrees(np.arctan2(d[:, 1], d[:, 0] * np.sign(c[0])))      # 0: away from the motorcycle, -90: down
        best = [q[np.argmax(np.hypot(*(q - c).T))] for lo in range(-150, 30, 4)
                if len(q := p[(a >= lo) & (a < lo + 4) & (r > 0.24) & (r < 0.34)][:, 1:])]
        A = np.column_stack([best, np.ones(len(best))])
        s = np.linalg.lstsq(A, (np.array(best) ** 2).sum(1), rcond=None)[0]
        c = s[:2] / 2
    return c, np.sqrt(s[2] + c @ c)


def cleaned(px):
    """The scan's picture without its daylight, where the paint is, and how rough and metallic the rest is."""
    c = px[..., :3]
    r, g, b = np.moveaxis(c, 2, 0)
    light = c @ (0.30, 0.59, 0.11)
    red = smooth(1.35, 1.75, r / (np.maximum(g, b * 0.9) + 0.02)) * smooth(0.10, 0.22, r)
    line = 0.35 + 0.65 * smooth(0.12, 0.35, r)                                  # gaps and edges in the paint stay dark
    paint = RED * line[..., None]
    warm = smooth(1.25, 1.7, g / (b + 0.02)) * smooth(0.25, 0.4, r)      # chain, sprocket, reflectors
    v = 0.02 + 0.32 * light + 0.45 * smooth(0.42, 0.75, light)
    rest = v[..., None] * (1 + (c / (light[..., None] + 0.02) - 1) * 0.8 * warm[..., None])
    out = rest + (paint - rest) * red[..., None]
    metal = smooth(0.42, 0.62, light) * (1 - red)
    return out, red, np.dstack([0 * light, 0.52 - 0.20 * metal, 0.8 * metal])


def mended(s, sides=14, size=0.12):
    """s with the slits closed that simplifying it has opened. A filling takes the colour next to it."""
    at, first, inv = np.unique(s.P.round(5), axis=0, return_index=True, return_inverse=True)
    T = inv.ravel()[s.F]
    corner = np.zeros(len(at), int)
    corner[T.ravel()] = np.arange(T.size)                         # one of the corners that meet at every point
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in at.tolist()]
    for a, b, c in T.tolist():
        if a != b and b != c and a != c and not bm.faces.get((vs[a], vs[b], vs[c])):
            bm.faces.new((vs[a], vs[b], vs[c]))
    bm.verts.index_update()
    new = bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=sides)["faces"]
    new = [f for f in new if max((a.co - b.co).length for a in f.verts for b in f.verts) < size]
    tri = bmesh.ops.triangulate(bm, faces=new)["faces"]
    F = np.array([[v.index for v in f.verts] for f in tri])
    bm.free()
    k = corner[F]
    mid = s.U[s.F].mean(1)
    U = np.repeat((s.U[s.F.ravel()[k[:, 0]]] * 0.3 + mid[k[:, 0] // 3] * 0.7), 3, 0)
    print("NOTE mended", len(F))
    return join(s, faced(Soup(at[F.ravel()], s.N[s.F.ravel()[k.ravel()]], np.arange(F.size), U)))


def shaded_like(s, fine):
    """s, shaded with the directions of the much finer mesh it was simplified from."""
    at, first, inv = np.unique(s.P.round(5), axis=0, return_index=True, return_inverse=True)
    tree = KDTree(len(fine.P))
    for i, p in enumerate(fine.P.tolist()):
        tree.insert(p, i)
    tree.balance()
    near = np.array([[i for _, i, _ in tree.find_n(p, 10)] for p in at.tolist()])
    A = s.P[s.F]
    flat = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0])
    flat = np.repeat(flat / np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-15), 3, 0)
    N = fine.N[near[inv.ravel()[s.F.ravel()]]]                    # corners x 10 x 3
    fits = np.einsum("ijk,ik->ij", N, flat) > 0.55
    n = (N * fits[..., None]).sum(1)
    none = ~fits.any(1)
    n[none] = s.N[s.F.ravel()][none]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    one = fine.N[near].mean(1)                                    # one shared direction per point wherever it fits: a much smaller file
    one = (one / np.maximum(np.linalg.norm(one, axis=1, keepdims=True), 1e-9))[inv.ravel()[s.F.ravel()]]
    even = (np.einsum("ij,ij->i", one, flat) > 0.30) & (np.einsum("ij,ij->i", one, n) > 0.80)
    n[even] = one[even]
    return Soup(s.P[s.F.ravel()], n, np.arange(s.F.size), s.U[s.F.ravel()])


def moulded(s, k):
    """An even screen over the triangles k of a scan, whose own surface is ragged."""
    A = np.array([(1, 0, 0), (0, 0.8, 0.6), (0, -0.6, 0.8)])      # across the screen, up along it, out of it
    P = s.P @ A.T
    tree = BVHTree.FromPolygons(P.tolist(), s.F.tolist())
    at = P[s.F[k]].reshape(-1, 3)
    us, vs = np.linspace(*np.percentile(at[:, 0], (0, 100)), 90), np.linspace(*np.percentile(at[:, 1], (0.5, 99.5)), 60)
    hits, ends = [], []
    for v in vs:
        row = [(u, v, h[0][2]) for u in us if (h := tree.ray_cast((u, v, 9), (0, 0, -1)))[0] and k[h[2]]]
        if len(row) > 8:
            hits += row
            ends.append((v, *np.percentile([r[0] for r in row], (0.5, 99.5))))
    hits, ends = np.array(hits), np.array(ends)
    q = lambda u, v: np.column_stack([u ** i * v ** j for i in range(5) for j in range(4)])
    good = np.ones(len(hits), bool)
    for _ in range(8):
        fit = np.linalg.lstsq(q(*hits[good, :2].T), hits[good, 2], rcond=None)[0]
        off = np.abs(hits[:, 2] - q(*hits[:, :2].T) @ fit)
        good = off < max(0.008, 2 * np.median(off))
    print("NOTE screen", good.mean().round(2), np.round(np.percentile(off, (50, 90, 99)), 4))
    v = np.linspace(ends[0, 0], ends[-1, 0], 40)
    lo, hi = [np.polyval(np.polyfit(ends[:, 0], ends[:, i], 5), v) for i in (1, 2)]
    t = np.linspace(0, 1, 49)
    u, w = (lo[:, None] + (hi - lo)[:, None] * t).ravel(), np.repeat(v, 49)
    return grid(np.column_stack([u, w, q(u, w) @ fit + 0.005]) @ A, 40, 49, A[2])


def build(root, mat):
    raw = dressed(root, "kawasaki-zx10r-2007-thin", mat, {"bike": "own"}, turn=1)
    P = np.concatenate([s.P for _, s, _ in raw])
    k = np.ptp(P[:, 1])
    y0, z0 = P[:, 1].min(), P[:, 2].min()
    fine = join(*[Soup(q.P, q.N, q.F) for q, _ in load(root, "kawasaki-zx10r-2007", 1).values()])
    print("NOTE same frame", np.round([fine.P.min(0), P.min(0), fine.P.max(0), P.max(0)], 3).tolist())
    place([s for _, s, _ in raw] + [fine], y0 + 0.147 * k, y0 + 0.845 * k, z0, (P[:, 0].min() + P[:, 0].max()) / 2, WB)
    out, add = adder(mat)
    s = mended(join(*[s for _, s, _ in raw]))

    # each wheel's own plane, x = a y + b z + c, from the outer skin of its old tyre; then the motorcycle in line with both
    def wheel(end):
        P = s.P
        n, mid = np.array((1.0, 0, 0)), None
        for _ in range(8):
            flat = P - (0, 0, 0) if mid is None else np.column_stack([(P - mid) @ n, P[:, 1:]])
            (cy, cz), r = circle(P[np.abs(flat[:, 0]) < (0.25 if mid is None else 0.08)], (end * WB / 2, 0.31))
            d = np.hypot(P[:, 1] - cy, P[:, 2] - cz)
            skin = P[(d > r - 0.022) & (d < r + 0.006) & ((P[:, 2] < 0.20) | ((P[:, 1] - cy) * end > 0.12))]
            for w in (0.20, 0.12, 0.10, 0.10, 0.10):
                x = skin[:, 0] - (np.median(skin[:, 0]) if mid is None else (np.column_stack([skin[:, 1:], np.ones(len(skin))]) @ fit))
                near = skin[np.abs(x) < w]
                lo, hi = np.column_stack([near[:, 1:], np.ones(len(near))]), near[:, 0]
                fit = np.linalg.lstsq(lo, hi, rcond=None)[0]
                mid = np.array((fit @ (cy, cz, 1), cy, cz))
            n = np.array((1, -fit[0], -fit[1])) / np.linalg.norm((1, *fit[:2]))
        side = (near - mid) @ n
        return mid, n, r, np.percentile(side, (1, 99))

    front, rear = wheel(-1), wheel(1)
    a = np.arctan2(rear[0][0] - front[0][0], rear[0][1] - front[0][1])
    R = np.array([(np.cos(a), -np.sin(a), 0), (np.sin(a), np.cos(a), 0), (0, 0, 1)])
    s, fine = Soup(s.P @ R.T, s.N @ R.T, s.F, s.U), Soup(fine.P @ R.T, fine.N @ R.T, fine.F)
    front, rear = wheel(-1), wheel(1)
    shift = np.array((rear[0][0] - 0.02, 0, 0))
    s.P -= shift
    fine.P -= shift
    # its middle plane, from the mirror symmetry of bodywork and rims: it leans 8.65 degrees on its side stand
    LEAN = np.radians(8.65)
    n, up = np.array((np.cos(LEAN), 0, -np.sin(LEAN))), np.array((np.sin(LEAN), 0, np.cos(LEAN)))
    middle = rear[0] - shift + 0.002 * n
    front, rear = [(m - shift - ((m - shift - middle) @ n) * n, n, r) for m, _, r, _ in (front, rear)]
    for q in (s, fine):                                           # the front wheel, turned 1.6 degrees to one side, straight ahead
        d = q.P - front[0]
        x = d @ n
        a = -np.radians(1.6) * (1 - smooth(0.06, 0.12, np.abs(x))) * (1 - smooth(0.228, 0.30, np.linalg.norm(d - x[:, None] * n, axis=1)))
        flat = d - (d @ up)[:, None] * up
        q.P = q.P - flat + flat * np.cos(a)[:, None] + np.cross(up, flat) * np.sin(a)[:, None]

    base, red, surface = cleaned(pixels(colour_node(mat[raw[0][0]]).image))

    def painted():
        """How much of every triangle shows paint in the picture."""
        uv = s.U[s.F]
        return np.mean([sample(red[..., None], (uv * np.reshape(w, (1, 3, 1))).sum(1))[:, 0]
                        for w in ((0.8, 0.1, 0.1), (0.1, 0.8, 0.1), (0.1, 0.1, 0.8), (1 / 3, 1 / 3, 1 / 3))], 0)

    # new tyres in place of the scanned ones; the mudguards close to them stay
    gone = np.zeros(len(s.F), bool)
    c, share = s.P[s.F].mean(1), painted()
    for (mid, n, r), half in ((front, 0.066), (rear, 0.100)):
        d = c - mid
        x = d @ n
        q = np.linalg.norm(d - x[:, None] * n, axis=1)
        gone |= (np.abs(x) < half) & (q > 0.228) & (q < r + 0.010) & (share < 0.15)
        up = np.cross(n, (0, 1, 0))
        t = bike_tyre(r - 0.003, 2 * half - 0.010, 0.222)
        B = np.stack([n, np.cross(up, n), up])
        add(f"tyre{half}", "rubber", Soup(t.P @ B + mid, t.N @ B, t.F))
    s.F = s.F[~gone]

    clean = picture("zx10r", base)
    mat["zx10r"] = textured("zx10r", clean, picture("zx10r surface", surface, True))
    mat["zx10r paint"] = textured("zx10r paint", clean, coat=1.0, rough=0.25)
    mat["zx10r lamp"] = textured("zx10r lamp", clean, coat=1.0, rough=0.12, metal=0.5)
    for m in ("zx10r", "zx10r paint", "zx10r lamp"):
        mat[m].use_backface_culling = True

    s = shaded_like(s, fine.reshaded(35, 60))
    c, n, share = s.P[s.F].mean(1), s.N[s.F].mean(1), painted()
    x, y, z = c.T
    x = x - 0.02 - 0.155 * (z - 0.31)                             # from the middle of the leaning motorcycle
    paint = share > 0.4
    plain = np.zeros(len(paint), bool)
    mat["plain"] = textured("plain", clean, coat=1.0, rough=0.25)
    b = next(n for n in mat["plain"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    mat["plain"].node_tree.links.remove(b.inputs["Base Color"].links[0])
    b.inputs["Base Color"].default_value = (*(((RED + 0.055) / 1.055) ** 2.4), 1)
    mat["plain"].use_backface_culling = True

    def repaint(k):
        """These triangles become plain paint: scratches of the scan, and a sticker on the tank."""
        paint[k] = plain[k] = True
    _, near = np.unique(s.P.round(4), axis=0, return_inverse=True)
    T = near.ravel()[s.F]

    def specks(k, size):
        """Which of the triangles k lie in patches smaller than size metres."""
        i = np.flatnonzero(k)
        lab = np.arange(T.max() + 1)
        for _ in range(60):
            np.minimum.at(lab, T[i].ravel(), np.repeat(lab[T[i]].min(1), 3))
        g = lab[T[i]].min(1)
        lo, hi = np.full((len(lab), 3), 9.0), np.full((len(lab), 3), -9.0)
        np.minimum.at(lo, g, s.P[s.F[i]].min(1))
        np.maximum.at(hi, g, s.P[s.F[i]].max(1))
        out = np.zeros(len(k), bool)
        out[i] = (hi - lo)[g].max(1) < size
        return out
    dark = np.mean([sample(base.mean(2)[..., None], s.U[s.F[:, k]])[:, 0] for k in range(3)], 0) < 0.22
    repaint(specks(~paint & dark, 0.045) & (z > 0.40))
    repaint((np.abs(x) < 0.10) & (y > 0.055) & (y < 0.215) & (z > 0.80) & (n[:, 2] > 0.2) & (share < 0.98))

    beside = np.abs(n[:, 0]) > 0.35                               # the scan's smeared lettering makes way for crisp letters
    for side, tank, (a, b) in ((1, 0.865, (-0.575, 0.595)), (-1, 0.935, (-0.540, 0.655))):      # it leans: the right side is higher
        repaint(beside & (np.abs(y + 0.085) < 0.120) & (np.abs(z - tank) < 0.045) & (x * side > 0.06) & (share > 0.05))
        repaint(beside & (np.abs(y - a) < 0.170 - 0.030 * (1 + side)) & (np.abs(z - b) < 0.055) & (x * side > 0.10) & (share > 0.15) & (z > b - 0.045 + 0.2 * (y - a)))

    kind = np.where(plain, "plain", np.where(paint, "zx10r paint", "zx10r"))
    face = n @ (0, -0.6, 0.8)
    screen = (np.abs(x) < 0.17) & (y > -0.80) & (y < -0.33) & (face > 0.3)
    kind[screen & ~paint & (z > 0.868)] = "tint"
    kind[screen & (z > 0.985) & (np.abs(x) < 0.13)] = "tint"
    k = kind == "tint"
    near_it = specks(~k & (np.abs(x) < 0.15) & (y > -0.76) & (y < -0.33) & (z > 0.88) & (n[:, 2] > 0), 0.06)
    kind[near_it] = "tint"
    add("screen", "tint", moulded(s, kind == "tint"))
    kind[kind == "tint"] = "dark"                                # its ragged rim
    kind[~paint & (y < -0.66) & (n[:, 1] < -0.25) & (z > 0.66) & (z < 0.84) & (np.abs(x) > 0.05) & (np.abs(x) < 0.26)] = "zx10r lamp"
    tail = (~paint | specks(paint & (y > 0.84), 0.03)) & (y > 0.84) & (z > 0.885) & (n[:, 1] > 0.1) & (np.abs(x) < 0.26)
    kind[tail] = "zx10r lamp"
    kind[tail & (np.abs(x) < 0.115)] = "lens_red"
    old = (y > 0.80) & (z > 0.745) & (z < 0.885) & (np.abs(x) < 0.095) & (n[:, 1] > 0.3)
    for m in np.unique(kind):
        k = (kind == m) & ~old
        add(m, m, Soup(s.P, s.N, s.F[k], s.U if m.startswith("zx10r") else None).compact())
    print("NOTE old plate", *[np.round(np.percentile(c[old], q, axis=0), 3) for q in (3, 50, 97)])
    lean = np.array((np.sin(0.154), 0, np.cos(0.154)))
    number_plate(add, "ZX10R", (0.02 + 0.155 * 0.505, 0.918, 0.815), (0, 1, -0.12), (0.178, 0.102), up=lean)
    recolour(mat, "white", "paint", (0.75, 0.75, 0.75))
    skin = worn(out)
    for view, side in (("left", 1), ("right", -1)):
        add(f"name{side}", "white", skin.text(view, "Kawasaki", (-0.070 - side * 0.015, 0.8825 - side * 0.0175), 0.185, 0.0, lift=0.004))
        add(f"model{side}", "white", skin.text(view, "Ninja", (-0.525 - side * 0.035, 0.640 - side * 0.035), 0.120, 0.15, lift=0.004))

    # it was scanned leaning on its side stand: now upright, with its wheels in the middle
    R = np.array([(np.cos(LEAN), 0, -np.sin(LEAN)), (0, 1, 0), (np.sin(LEAN), 0, np.cos(LEAN))])
    shift = np.array((-(R @ rear[0])[0], 0, rear[2] - (R @ rear[0])[2]))
    for o in out:
        for data, field, move in ((o.data.vertices, "co", shift), (o.data.attributes["custom_normal"].data, "vector", 0)):
            v = np.empty(len(data) * 3, np.float32)
            data.foreach_get(field, v)
            data.foreach_set(field, (v.reshape(-1, 3) @ R.T + move).astype(np.float32).ravel())
        o.data.update()
    return out
