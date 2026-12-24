"""Splits off what moves on a finished vehicle: doors, pop-up headlamps, lids and tailgates. Each moving part becomes objects of its
own with the property `swing` (hinge, axis, angle), which travels with the model; scene.ts turns them about it.
Behind a door's skin these models are hollow, so its edges, its back and the frame around the opening are made here."""
import numpy as np
from mathutils.bvhtree import BVHTree
from meshkit import Soup, dist, inside, join, resample, to_object


PAINT = ("paint", "body")  # looks a door skin can have


def plain(look, mat):
    """The colour for new surfaces, which have no place in a painted picture."""
    return mat["paint"] if look.name.startswith("body") else look


def labels(s):
    """The connected piece each triangle belongs to."""
    _, inv = np.unique(s.P.round(4), axis=0, return_inverse=True)
    f = inv.ravel()[s.F]
    lab = np.arange(f.max() + 1)
    while True:
        new, least = lab.copy(), lab[f].min(1)
        for k in range(3):
            np.minimum.at(new, f[:, k], least)
        new = new[new]
        if (new == lab).all():
            return np.unique(lab[f[:, 0]], return_inverse=True)[1].ravel()
        lab = new


def covered(p, tri):
    """Which of the 2D points lie under any of the triangles (n, 3, 2)."""
    out = np.zeros(len(p), bool)
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    side = lambda u, v, q: (v[:, 0] - u[:, 0]) * (q[1] - u[:, 1]) - (v[:, 1] - u[:, 1]) * (q[0] - u[:, 0])
    for i, q in enumerate(p):
        d = np.stack([side(a, b, q), side(b, c, q), side(c, a, q)])
        out[i] = ((d > 0).all(0) | (d < 0).all(0)).any()
    return out


def across(d):
    """Two directions square to d, as columns."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    u = np.cross(d, np.eye(3)[np.abs(d).argmin()])
    u /= np.linalg.norm(u)
    return np.stack([u, np.cross(d, u)], 1)


def outline(s, inward, share=0.6, others=None):
    """The free edges around a panel: (n, 2, 3) points and, for each, the direction out of the panel. Small holes are left out,
    and so are the joints with others, the panel's other sheets."""
    at, inv = np.unique(s.P.round(4), axis=0, return_inverse=True)
    f = inv.ravel()[s.F]
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    third = np.concatenate([f[:, 2], f[:, 0], f[:, 1]])
    _, first, n = np.unique(np.sort(e, 1), axis=0, return_index=True, return_counts=True)
    e, third = e[first[n == 1]], third[first[n == 1]]
    e, third = e[e[:, 0] != e[:, 1]], third[e[:, 0] != e[:, 1]]
    lab = np.arange(len(at))
    while True:
        new = lab.copy()
        for k in (0, 1):
            np.minimum.at(new, e[:, k], lab[e].min(1))
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    keep = np.zeros(len(e), bool)
    size = np.ptp(at, axis=0).max()
    for l in np.unique(lab[e[:, 0]]):
        k = lab[e[:, 0]] == l
        keep |= k & (np.ptp(at[e[k]].reshape(-1, 3), axis=0).max() > share * size)
    E, T = at[e[keep]], at[third[keep]]
    d = E[:, 1] - E[:, 0]
    out = np.cross(d, inward)
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
    out *= np.where(np.einsum("ij,ij->i", out, T - E[:, 0]) > 0, -1, 1)[:, None]
    flat = across(inward)
    mid, tri = E.mean(1), s.P[s.F]
    under = lambda t, by: covered((mid + out * by) @ flat, t @ flat)
    lean = sum(under(tri, by).astype(int) - under(tri, -by) for by in (0.012, 0.03, 0.06))
    out *= np.where(lean > 0, -1, 1)[:, None]          # where the rim is folded in, its triangles mislead
    if others:
        tri = np.concatenate([o.P[o.F] for o in others])
        k = ~(under(tri, 0.012) | under(tri, 0.03) | under(tri, 0.05) | under(tri, 0.08))
        E, out = E[k], out[k]
    return E, out


def evened(E, out, inward, bend=0.75):
    """One smooth normal per point of the outline, where it does not turn a corner: (n, 2, 3)."""
    at, inv = np.unique(E.reshape(-1, 3).round(4), axis=0, return_inverse=True)
    e = inv.reshape(-1, 2)
    i = np.asarray(inward, float) / np.linalg.norm(inward)
    n = out - (out @ i)[:, None] * i
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    long = np.linalg.norm(E[:, 1] - E[:, 0], axis=1)
    beside = [[] for _ in at]
    for k, (a, b) in enumerate(e):
        beside[a].append(k)
        beside[b].append(k)
    near = [sorted({q for v in pair for k in beside[v] for w in e[k] for q in beside[w]}) for pair in e]
    for _ in range(3):                                 # an edge that faces against its neighbours has its direction wrong
        lean = np.array([sum(np.sign(n[q] @ n[k]) * long[q] for q in ks if q != k and abs(n[q] @ n[k]) > 0.5) for k, ks in enumerate(near)])
        n[lean < 0] *= -1
    N = np.repeat(n[:, None], 2, 1)
    for k, pair in enumerate(e):
        for j, v in enumerate(pair):
            q = [w for w in beside[v] if n[w] @ n[k] > bend]
            N[k, j] = (n[q] * long[q][:, None]).sum(0)
    return N / np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)


def band(sheets, inward, start, depth, facing, where=None, more=()):
    """A strip along the panel's outline, going inward. facing 1: away from the panel (its own edge), -1: towards it (the frame)."""
    found = [outline(s, inward, others=[o for o in [*sheets, *more] if o is not s]) for s in sheets]
    E, out = (np.concatenate(v) for v in zip(*found))
    return strip(E, out, inward, start, depth, facing, where)


def strip(E, out, inward, start, depth, facing, where=None):
    """The same along given edges."""
    if where:                                # by the direction out of the panel, and the place
        k = where(out, E.mean(1))
        E, out = E[k], out[k]
    if not len(E):
        return Soup(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3), int))
    N = evened(E, out, inward) * facing
    a, b = E[:, 0], E[:, 1]
    i = np.asarray(inward, float)
    far = lambda p: i * (depth(p)[:, None] if callable(depth) else depth)
    P = np.stack([a + i * start, b + i * start, b + far(b), a + far(a)], 1).reshape(-1, 3)
    F = (np.arange(len(E))[:, None, None] * 4 + np.array([(0, 1, 2), (0, 2, 3)])).reshape(-1, 3)
    q = P[F]
    wrong = np.einsum("ij,ij->i", np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), np.repeat(N.sum(1), 2, 0)) < 0
    F[wrong] = F[wrong][:, ::-1]
    return Soup(P, N[:, [0, 1, 1, 0]].reshape(-1, 3), F)


def shifted(s, by, flip=False):
    return Soup(s.P + np.asarray(by), -s.N if flip else s.N, s.F[:, ::-1] if flip else s.F)


class Car:
    """The vehicle's objects cut into pieces, each still on the body (None) or on a moving part."""

    def __init__(self, obs):
        self.all = []
        for o in obs:
            s = Soup.of(o)
            lab = labels(s)
            for l in range(lab.max() + 1):
                k = lab == l
                q = s.P[s.F[k]].reshape(-1, 3)
                self.all.append(dict(o=o, look=o.data.materials[0], s=s, k=k, lo=q.min(0), hi=q.max(0), part=None))
        self.parts, self.extra = {}, []

    def soup(self, pieces):
        return join(*[Soup(p["s"].P, p["s"].N, p["s"].F[p["k"]], p["s"].U).compact() for p in pieces])

    def cut(self, piece, f):
        """Divides a piece along f = 0; the new one, where f > 0, is returned: the piece itself if all of it is there, None if nothing is."""
        s = self.soup([piece])
        a, b = s.clip(lambda P: -f(P)), s.clip(f)
        if not (len(a.F) and len(b.F)):
            return piece if len(b.F) else None
        piece.update(s=a, k=np.ones(len(a.F), bool), lo=a.box()[0], hi=a.box()[1])
        new = dict(piece, s=b, k=np.ones(len(b.F), bool), lo=b.box()[0], hi=b.box()[1])
        self.all.append(new)
        return new

    def split(self, piece, k):
        """Makes the triangles k (a mask over the whole object) of a piece into one of their own."""
        new = dict(piece, k=piece["k"] & k)
        piece["k"] = piece["k"] & ~k
        for p in (piece, new):
            q = p["s"].P[p["s"].F[p["k"]]].reshape(-1, 3)
            p["lo"], p["hi"] = q.min(0), q.max(0)
        self.all.append(new)
        return new

    def smooth(self, at, bend=25):
        """The triangles around a point up to where the surface folds, as a piece of their own."""
        best = min((p for p in self.all if p["look"].name.startswith(PAINT)), key=lambda p: np.linalg.norm(p["s"].P[p["s"].F[p["k"]]].mean(1) - at, axis=1).min())
        s, ids = best["s"], np.flatnonzero(best["k"])
        q = s.P[s.F[ids]]
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        inv = np.unique(s.P.round(4), axis=0, return_inverse=True)[1].ravel()[s.F[ids]]
        by = {}
        for t, f in enumerate(inv.tolist()):
            for i in range(3):
                by.setdefault(tuple(sorted((f[i], f[i - 1]))), []).append(t)
        todo, got = [int(np.linalg.norm(q.mean(1) - at, axis=1).argmin())], set()
        while todo:
            t = todo.pop()
            if t in got:
                continue
            got.add(t)
            f = inv[t].tolist()
            for i in range(3):
                todo += [o for o in by[tuple(sorted((f[i], f[i - 1])))] if n[o] @ n[t] > np.cos(np.radians(bend))]
        k = np.zeros(len(s.F), bool)
        k[ids[list(got)]] = True
        return self.split(best, k)

    def twin(self, piece):
        """The mirror image of a piece, where the model has it joined to something else."""
        want = piece["s"].P[piece["s"].F[piece["k"]]].mean(1) * (-1, 1, 1)
        best = max((p for p in self.all if p["o"] is piece["o"] and p is not piece), key=lambda p: p["k"].sum())
        c = best["s"].P[best["s"].F].mean(1)
        near = np.array([np.linalg.norm(want - q, axis=1).min() < 0.009 if best["k"][i] else False for i, q in enumerate(c)])
        return self.split(best, near)

    def take(self, name, pieces, at, axis, turn):
        for p in pieces:
            p["part"] = name
        self.parts[name] = dict(at=[float(v) for v in at], axis=axis, turn=float(turn))

    def done(self):
        """Replaces the objects that lost pieces; returns the new list."""
        import bpy
        out = []
        for o in dict.fromkeys(p["o"] for p in self.all):
            mine = [p for p in self.all if p["o"] is o]
            if all(p["part"] is None for p in mine):
                out.append(o)
                continue
            for part in dict.fromkeys(p["part"] for p in mine):
                n = to_object(f"{part or 'body'}_{o.name}", self.soup([p for p in mine if p["part"] == part]), o.data.materials[0])
                if part:
                    n["swing"] = part
                out.append(n)
            bpy.data.objects.remove(o)
        for part, name, look, s in self.extra:
            n = to_object(name, s, look)
            n["added"] = True
            if part:
                n["swing"] = part
            out.append(n)
        return out


class Outline:
    """What a door covers, seen from the side: a grid over y and z that knows how far each place is inside it, and where its surface is."""
    STEP = 0.005

    def __init__(self, soups, sx):
        q = np.concatenate([s.P[s.F] for s in soups])
        self.sx, self.lo = sx, q.reshape(-1, 3).min(0)[1:] - 0.15
        n, m = np.ceil((q.reshape(-1, 3).max(0)[1:] + 0.15 - self.lo) / self.STEP).astype(int)
        self.x = np.full((n, m), -1.0)
        for t in q:
            (y0, z0), (y1, z1) = np.floor((t[:, 1:].min(0) - self.lo) / self.STEP).astype(int), np.ceil((t[:, 1:].max(0) - self.lo) / self.STEP).astype(int) + 1
            y, z = np.mgrid[y0:y1, z0:z1]
            p = np.stack([y, z], -1) * self.STEP + self.lo
            (ay, az), (by, bz), (cy, cz) = t[:, 1:]
            d = (bz - cz) * (ay - cy) + (cy - by) * (az - cz)
            if abs(d) < 1e-12:
                continue
            u = ((bz - cz) * (p[..., 0] - cy) + (cy - by) * (p[..., 1] - cz)) / d
            v = ((cz - az) * (p[..., 0] - cy) + (ay - cy) * (p[..., 1] - cz)) / d
            x = np.where((u > -0.05) & (v > -0.05) & (u + v < 1.05), np.abs(u * t[0, 0] + v * t[1, 0] + (1 - u - v) * t[2, 0]), -1)
            self.x[y0:y1, z0:z1] = np.maximum(self.x[y0:y1, z0:z1], x)
        has = self.filled(self.closed(self.x > 0, 5))
        for _ in range(90):                            # the surface goes on past its edge and over its windows
            grown = np.max([np.roll(self.x, d, a) for a in (0, 1) for d in (1, -1)], 0)
            self.x = np.where(self.x > 0, self.x, grown)
        self.deep = self.distance(has) - self.distance(~has)

    @staticmethod
    def distance(m):
        """Steps from each place to the nearest one outside m."""
        d = np.where(m, 1e3, 0)
        for _ in range(60):
            d = np.minimum(d, np.min([np.roll(d, (i, j), (0, 1)) + np.hypot(i, j) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))], 0))
        return d

    @staticmethod
    def filled(m):
        """m with its holes, such as windows and handle recesses."""
        out = np.zeros_like(m)
        out[[0, -1]] = out[:, [0, -1]] = True
        while True:
            new = out.copy()
            for a in (0, 1):
                for d in (1, -1):
                    new |= np.roll(new, d, a)
            new &= ~m
            if (new == out).all():
                return ~out
            out = new

    def closed(self, m, n):
        return self.distance(self.distance(~m) <= n) > n

    def read(self, grid, P):
        f = np.clip((P[:, 1:] - self.lo) / self.STEP, 0, np.array(grid.shape) - 1.001)
        i = f.astype(int)
        (u, v), (y, z) = (f - i).T, i.T
        return grid[y, z] * (1 - u) * (1 - v) + grid[y + 1, z] * u * (1 - v) + grid[y, z + 1] * (1 - u) * v + grid[y + 1, z + 1] * u * v

    def inside(self, P):
        """Metres from the edge, positive within the door."""
        return self.read(self.deep, P) * self.STEP

    def behind(self, P):
        """Metres behind the door's surface."""
        return self.read(self.x, P) - P[:, 0] * self.sx


def within(shape):
    """The distance in from a closed outline over (y, z), negative outside it, for points in space."""
    return lambda P: np.where(inside(shape, P[:, 1:]), 1, -1) * dist(shape, P[:, 1:], True)


def carve(car, shape, sx):
    """Cuts a door out of a body made in one piece, along its outline over (y, z). Returns its painted skin."""
    f = within(shape)
    lo, hi = shape.min(0), shape.max(0)
    side = lambda P: np.where(P[:, 0] * sx > 0.35, f(P), -1)
    got = []
    for p in [p for p in car.all if p["part"] is None and p["look"].name.startswith((*PAINT, "glass", "privacy", "tint")) and max(sx * p["lo"][0], sx * p["hi"][0]) > 0.5
              and p["hi"][1] > lo[0] and p["lo"][1] < hi[0] and p["hi"][2] > lo[1] and p["lo"][2] < hi[1]]:
        P = car.soup([p]).P
        v = side(P)
        if (v > 0).all():
            q = p
        elif p["look"].name.startswith(PAINT) or (v > 0.02).any() and (v < -0.02).any():
            q = car.cut(p, side)
            if q is None:
                continue
        else:
            continue
        if q["look"].name.startswith(PAINT) and np.ptp(q["s"].P[q["s"].F[q["k"]]].reshape(-1, 3), axis=0)[1:].max() > 0.5 * np.ptp(shape[:, 1]):
            got.append(q)
    skin = max(got, key=lambda p: len(p["k"]))
    s = car.soup([p for p in got if p["look"] is skin["look"]])
    car.all = [p for p in car.all if p["look"] is not skin["look"] or not any(p is q for q in got)]
    q = s.P[s.F].reshape(-1, 3)
    d = dict(skin, s=s, k=np.ones(len(s.F), bool), lo=q.min(0), hi=q.max(0), shape=shape)
    car.all.append(d)
    return d


INNER = ("dash", "interior", "seat", "cloth", "headliner", "carpet")


def doors(car, mat, turn=1.05, low=9.0, also=None, never=None, frame=0.0, framed=True, thick=0.20, cut={}, back=True, edge_look=None, shapes=()):
    """Finds the doors by their painted skins and frees each with all that sits on it.
    low: height down to which the front doors go where a trim strip of their own continues the skin.
    also, never: tests for pieces that do or do not belong to a door against the rule (piece, name of the door). frame: how far a window's
    frame reaches past the glass. thick: how deep a door may be. cut: objects to be divided along the door's edge, and how deep.
    framed: whether the strips around the window belong to the door (without a frame they stay on the body). edge_look: the edge's colour, if not the paint.
    shapes: the doors' outlines over (y, z), where the body is made in one piece."""
    for sx, side in ((1, "left"), (-1, "right")):
        x = lambda p: (p["lo"][0], p["hi"][0]) if sx > 0 else (-p["hi"][0], -p["lo"][0])
        found = [carve(car, np.asarray(s, float), sx) for s in shapes] or [p for p in car.all if p["part"] is None and p["look"].name.startswith(PAINT) and x(p)[0] > 0.40 and x(p)[1] > 0.8 and p["hi"][2] - p["lo"][2] > 0.28
                                           and 0.75 < p["hi"][1] - p["lo"][1] < 1.75 and p["lo"][1] > -1.35 and p["hi"][1] < 1.6]
        found.sort(key=lambda p: -np.prod((p["hi"] - p["lo"])[1:]))
        chosen = []
        for p in found:
            if all(min(p["hi"][1], q["hi"][1]) - max(p["lo"][1], q["lo"][1]) < 0.3 for q in chosen) or shapes:
                chosen.append(p)
        for i, d in enumerate(sorted(chosen, key=lambda p: p["lo"][1])):
            (x0, x1), (_, y0, z0), (_, y1, z1) = x(d), d["lo"], d["hi"]
            deep, name = min(z0, low) if i == 0 else z0, f"door_{side}{i or ''}"
            free = lambda p: p["part"] is None and p is not d and (p["look"].name not in ("rubber", "alloy") or also and also(p, name))
            panes = [p for p in car.all if free(p) and p["look"].name in ("glass", "privacy", "tint") and x(p)[0] > 0.35 and p["lo"][1] > y0 - 0.06 and p["hi"][1] < y1 + 0.06 and p["hi"][2] > z1 - 0.1]
            painted = [p for p in car.all if free(p) and p["look"] is d["look"] and not (never and never(p, name)) and p["hi"][1] - p["lo"][1] > 0.6 * (y1 - y0) and p["hi"][2] - p["lo"][2] > 0.2 * (z1 - z0)
                       and not shapes and x(p)[1] > x1 - 0.26 and x(p)[0] > 0.42 and p["lo"][1] > y0 - 0.06 and p["hi"][1] < y1 + 0.06 and p["lo"][2] > deep - 0.02]
            area = Outline([car.soup([p]) for p in [d, *painted, *panes]], sx)
            if shapes:
                area.deep = np.stack(np.meshgrid(*[np.arange(n) * area.STEP + l for n, l in zip(area.x.shape, area.lo)], indexing="ij"), -1).reshape(-1, 2)
                area.deep = (within(d["shape"])(np.insert(area.deep, 0, 0, 1)) / area.STEP).reshape(area.x.shape)
            below = z0 - deep
            panel = Outline([car.soup([p]) for p in [d, *painted]], sx)
            window = d["hi"][2] if panes and max(p["hi"][2] for p in panes) > z1 + 0.05 else 9
            edge = lambda P: area.inside(P + np.array([0, 0, 1]) * np.clip(z0 + 0.03 - P[:, 2:], 0, below)) + np.where(P[:, 2] > window, frame, 0) + 0.008

            def share(p):
                """How much of a piece lies in the door, and how far behind its surface the deepest of it is."""
                q = p["s"].P[p["s"].F[p["k"]]]
                size = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) + 1e-12
                many = np.concatenate([(q * np.array(w)[None, :, None]).sum(1) for w in ((1/3, 1/3, 1/3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8))])
                back_ = area.behind(many)
                most = 0.045 if p["look"].name.startswith(PAINT) else thick + 0.06 if p["look"].name in INNER else thick
                ok = (edge(many) > 0) & (back_ < most) & (back_ > -0.12)
                return (ok.reshape(4, -1).mean(0) * size).sum() / size.sum(), back_.max()

            def on(p):
                if any(p is q for q in (*panes, *painted)):
                    return True
                if never and never(p, name):
                    return False
                if also and also(p, name):
                    return True
                a, b = x(p)
                mirror = a > 0.42 and b > x1 + 0.02 and p["lo"][1] > y0 - 0.25 and p["hi"][1] < y0 + 0.5 and p["lo"][2] > 0.65
                if mirror or b < x1 - 0.30 or p["hi"][1] < y0 or p["lo"][1] > y1 or a < 0.05:
                    return mirror
                n = share(p)[0]
                if 0.12 < n < 0.8:
                    print("SHARE", name, n >= 0.6, p["o"].name, p["look"].name, round(float(n), 2), np.round([*p["lo"], *p["hi"]], 2).tolist())
                return n >= (0.6 if framed or p["hi"][2] < belt + 0.1 or p["look"].name in INNER else 0.95)
            belt = min([p["lo"][2] for p in panes], default=9)
            for p in [p for p in car.all if free(p) and x(p)[1] > 0.3 and p["hi"][1] > y0 and p["lo"][1] < y1]:
                if p["o"].name in cut and never and never(p, name):
                    continue
                if not p["o"].name in cut:             # strips along the windows run past several doors
                    if p["look"].name.startswith(PAINT) or p["look"].name in INNER or never and never(p, name) or also and also(p, name):
                        continue
                    n, most = share(p)
                    if not (0.05 < n < 0.95 and most < (0.2 if shapes else 0.09) and p["hi"][1] - p["lo"][1] > 0.3):
                        continue
                how = cut.get(p["o"].name, thick)
                f = lambda P: np.minimum(np.minimum(edge(P) - (0.005 if shapes else 0), np.where(P[:, 0] * sx > 0.3, (how(P) if callable(how) else how) - area.behind(P), -1)),
                                         belt + (0.09 if shapes else 0.04) - P[:, 2] if p["look"].name in INNER else 9 if framed else panel.inside(P) + (0.05 if shapes else 0.03))
                v = f(car.soup([p]).P)
                if (v > 0.01).any() and (v < (-0.002 if shapes else -0.01)).any():
                    car.cut(p, f)
                    print("NOTE cut", name, p["o"].name)
            mine = [d] + [p for p in car.all if free(p) and on(p)]
            sheets = [car.soup([p]) for p in [d, *painted]]
            skin = join(*sheets)
            inward = (-sx, 0, 0)
            front = skin.P[skin.P[:, 1] < y0 + 0.04]
            car.take(name, mine, (sx * (np.abs(front[:, 0]).max() - 0.012), y0 + 0.012, 0), "z", -sx * turn)
            slim = lambda P: np.where(P[:, 2] > belt + 0.03, 0.03, 0.07)   # a window's frame is thinner than the door
            around = lambda out, at: (area.inside(at) < 0.025) & ((np.abs(out[:, 2]) < 0.6) | (at[:, 2] < (z0 + z1) / 2))
            edging = lambda *a: band(sheets, *a)
            if shapes:                                 # its drawn outline is cleaner than the cut through the body
                q = resample(d["shape"], 0.015, True)
                q = np.insert(q, 0, area.read(area.x, np.insert(q, 0, 0, 1)), 1)
                for _ in range(4):
                    q[:, 0] = (np.roll(q[:, 0], 1) + q[:, 0] * 2 + np.roll(q[:, 0], -1)) / 4
                q[:, 0] *= sx
                E = np.stack([q, np.roll(q, -1, 0)], 1)
                out = np.cross(E[:, 1] - E[:, 0], (1, 0, 0))
                out /= np.linalg.norm(out, axis=1, keepdims=True)
                out *= 1 if (within(d["shape"])(E.mean(1) + out * 0.004) < 0).mean() > 0.5 else -1
                edging = lambda *a: strip(E + (out[:, None] * 0.004 if a[3] > 0 else 0), out, *a)  # its own edge covers what was cut there
                if framed:
                    around = None
                if i:                                  # two doors share one post: a second frame in the same place would flicker through the first
                    before, own = within(np.asarray(shapes[i - 1], float)), around
                    around = lambda out, at: (np.abs(before(at)) > 0.012) & (own(out, at) if own else True)
            car.extra += [(name, name + "_edge", mat[edge_look] if edge_look else plain(d["look"], mat), edging(inward, 0.003, slim, 1)),
                          # around the door only: not along its window
                          (None, name + "_frame", plain(d["look"], mat), edging(inward, 0.003, 0.13, -1, around))]
            if back:                                   # without the skin's folded rim, which would show through the edge
                b = shifted(skin, (-sx * 0.07, 0, 0), True)
                q = b.P[b.F]
                n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
                b.F = b.F[(np.abs(n[:, 0]) > 0.4 * np.linalg.norm(n, axis=1)) & (q[:, :, 2].max(1) < belt + 0.03)]
                car.extra.append((name, name + "_back", mat["dash"], b))
            print("NOTE", name, len(mine), "pieces, skin", np.round([y0, y1, z0, z1], 2), "x", round(float(x0), 2), round(float(x1), 2))


def floor(car, mat, front, rear, half, z=0.25, top=0.62):
    """A floor and front wall for a cabin whose model has none, which an open door would show."""
    P = np.array([(-half, front, z), (half, front, z), (half, rear, z), (-half, rear, z), (-half, front, z), (half, front, z), (half, front, top), (-half, front, top)], float)
    N = np.repeat([(0, 0, 1.0), (0, 1.0, 0)], 4, 0)
    car.extra.append((None, "cabin_floor", mat["carpet"], Soup(P, N, [(0, 1, 2), (0, 2, 3), (5, 4, 7), (5, 7, 6)])))


def lid(car, mat, name, lo, hi, at, turn, inward=(0, -0.5, -0.87), back="dash", floor=None, thick=0.06, only=PAINT, sill=0.05, never=None, also=None):
    """Frees a lid: everything within the box lo..hi that lies on its painted skin. at: height and distance of its hinge.
    floor: height of a luggage space to be made below it, where the model has none. thick: how deep the lid goes.
    never, also: tests for pieces that stay on the body, or go along however deep they lie. only: how the names of its outer skins, or of their looks, begin. sill: how deep the frame around the opening is."""
    lo, hi = np.array(lo), np.array(hi)
    mine = [p for p in car.all if p["part"] is None and (p["lo"] >= lo).all() and (p["hi"] <= hi).all() and not (never and never(p))]
    sheets = [car.soup([p]) for p in mine if (p["look"].name.startswith(only) or p["o"].name.startswith(only)) and p["hi"][0] - p["lo"][0] > 0.65 * (hi - lo)[0]]
    d = np.asarray(inward, float) / np.linalg.norm(inward)
    for i, s in enumerate(sheets):                     # a closed shell has no edges: its outside alone does
        if not len(outline(s, d)[0]):
            q = s.P[s.F]
            n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
            sheets[i] = Soup(s.P, s.N, s.F[n @ d < -0.3 * np.linalg.norm(n, axis=1)]).compact()
            sheets[i] = max(sheets[i].parts(), key=lambda c: np.prod(np.sort(c.box()[1] - c.box()[0])[1:]))
    skin = join(*sheets)
    tree = BVHTree.FromPolygons(skin.P.tolist(), skin.F.tolist())

    def on(p):
        q = p["s"].P[p["s"].F[p["k"]]].reshape(-1, 3)
        for v in q[:: max(1, len(q) // 60)]:
            near = tree.find_nearest(v.tolist())[0]
            deep = (v - np.array(near)) @ d
            if deep > thick or np.linalg.norm(v - np.array(near)) > 0.25:
                return p["look"].name in ("glass", "privacy")
        return True
    mine = [p for p in mine if on(p) or also and also(p)]
    look = plain(next(p["look"] for p in mine if p["look"].name.startswith(PAINT)), mat)
    car.take(name, mine, (0, at[1], at[0]), "x", turn)
    more = [car.soup([p]) for p in mine if p["look"].name in ("glass", "privacy") or p["look"].name.startswith(PAINT)]
    if back:
        car.extra += [(name, name + "_edge", look, band(sheets, d, 0.003, 0.035, 1, more=more)), (name, name + "_back", mat[back], shifted(skin, d * 0.035, True)),
                      (None, name + "_frame", look, band(sheets, d, 0.003, sill, -1, more=more))]
    if floor:
        walls = band(sheets, (0, 0, -1), 0.03, 1.0, -1, more=more)
        walls.P[:, 2] = np.where(walls.P[:, 2] < skin.P[:, 2].min() - 0.2, floor, walls.P[:, 2])
        ground = Soup(skin.P * (1, 1, 0) + (0, 0, floor), np.tile((0, 0, 1.0), (len(skin.P), 1)), skin.F)
        car.extra.append((None, name + "_space", mat["carpet"], join(walls, ground)))
    print("NOTE", name, len(mine), "pieces,", len(sheets), "sheets")


def lamps(car, mat, lids, turn, half=(0.105, 0.052)):
    """Pop-up headlamps for a model that has only their lids: under each a housing with a lamp, and a well in the body.
    half: half the lamp's width and height."""
    c, s = np.cos(turn), np.sin(turn)
    boxes = [car.soup([p]).box() for p in lids]
    hinge = (0, max(b[1][1] for b in boxes) - 0.01, max(b[1][2] for b in boxes) - 0.012)
    t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    rim = np.stack([np.sign(np.cos(t)) * np.abs(np.cos(t)) ** 0.4, np.sign(np.sin(t)) * np.abs(np.sin(t)) ** 0.4], 1)
    for p, (lo, hi) in zip(lids, boxes):
        skin, deep = car.soup([p]), (hi[1] - lo[1]) * s + 0.02
        q = skin.P[skin.F]
        q = np.concatenate([q + (np.roll(q, 1, 1) - q) * k for k in np.linspace(0, 0.95, 20)]).reshape(-1, 3)
        q = q[q[:, 1] < lo[1] + 0.35 * (hi[1] - lo[1])]
        mid = (lo[0] + hi[0]) / 2
        w = min(half[0], (hi[0] - lo[0]) / 2 - 0.02)
        front = [q[np.abs(q[:, 0] - mid - x) < 0.03] for x in (-w, 0, w)]
        front = [f[f[:, 1].argmin()] for f in front if len(f)]
        along = front[-1] - front[0]                   # the lamp keeps to the front edge of its lid
        along /= np.linalg.norm(along)
        down = np.array([0, s, -c])                    # in the housing, which leans back until it is raised
        down = down - along * (down @ along)
        down /= np.linalg.norm(down)
        ahead = np.cross(along, down)
        ahead *= -np.sign(ahead[1])
        a = q @ along                                  # its front edge, column by column: the plate stays behind all of it
        tips = np.array([(q[np.abs(a - x) < 0.02] @ ahead).max() for x in np.linspace(a.min() + 0.03, a.max() - 0.03, 9)])
        at = np.mean(front, 0) + down * (0.010 + half[1])
        at += ahead * (max(tips.min(), tips.max() - 0.03) - 0.002 - at @ ahead)
        near = a[q @ ahead > at @ ahead - 0.004]
        at += along * ((near.min() + near.max()) / 2 - at @ along)
        w = min(w, (near.max() - near.min()) / 2 - 0.018)

        def ring(size, forward):
            k = rim * size
            return at + k[:, :1] * along - k[:, 1:] * down + forward * ahead

        def rings(rows):
            n = len(t)
            P = np.concatenate(rows)
            a = np.arange(n)
            b = (a + 1) % n
            F = np.concatenate([np.concatenate([np.stack([a + i * n, b + i * n, b + i * n + n], 1), np.stack([a + i * n, b + i * n + n, a + i * n + n], 1)]) for i in range(len(rows) - 1)])
            v = P[F]
            f = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
            F[(f @ ahead) < 0] = F[(f @ ahead) < 0][:, ::-1]
            v = P[F]
            N = np.zeros_like(P)
            for i in range(3):
                np.add.at(N, F[:, i], np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]))
            return Soup(P, N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12), F)
        size = np.array([w, half[1]])
        outer = np.array([(near.max() - near.min()) / 2 - 0.003, half[1] + 0.03])
        k = np.sign(rim) * np.abs(rim) ** 0.15 * outer
        edge = at + k[:, :1] * along - k[:, 1:] * down
        low = (edge - at) @ down                       # down to the end of the housing's sides
        edge += np.where(low > 0, low * ((deep - 0.012 - half[1]) / (half[1] + 0.03) - 1), 0)[:, None] * down
        edge += np.maximum(-(edge - at) @ down - half[1] - 0.004, 0)[:, None] * down      # not above the lid, where it would show when closed
        bowl = [ring(size * k, -0.045 * (1 - k ** 2)) for k in (1, 0.85, 0.7, 0.5, 0.3, 0.12)]
        glass = [ring(size * k, 0.006 * (1 - k ** 2)) for k in (1, 0.8, 0.5, 0.2, 0.001)]
        bulb = [ring(np.array([0.016, 0.016]) * k, -0.03 + 0.012 * (1 - k ** 2)) for k in (1, 0.7, 0.3, 0.001)]
        n = "lamp_" + ("left" if mid > 0 else "right")
        car.extra += [("lamps", n + "_side", mat["trim"], band([skin], down, 0.003, deep, 1, lambda out, at: out[:, 1] > -0.75).clip(lambda P: (at - P) @ ahead)),
                      ("lamps", n + "_face", mat["trim"], rings([edge, ring(size, 0)])),
                      ("lamps", n + "_bowl", mat["reflector"], rings(bowl)), ("lamps", n + "_bulb", mat["chrome"], rings(bulb)),
                      ("lamps", n + "_glass", mat["lens_clear"], rings(glass)),
                      ("lamps", n + "_under", mat["trim"], shifted(skin, (0, 0, -0.006), True)),
                      (None, n + "_well", mat["dark"], band([skin], (0, 0, -1), 0.003, 0.14, -1)),
                      (None, n + "_floor", mat["dark"], shifted(skin, (0, 0, -0.13)))]
    car.take("lamps", lids, hinge, "x", -turn)
    print("NOTE lamps", np.round(hinge, 3), [np.round(b, 2).tolist() for b in boxes])


def split(recipe, obs, mat):
    """Applies a recipe's MOVES(car, mat): the objects again, and each moving part's hinge, axis and angle."""
    if not hasattr(recipe, "MOVES"):
        return obs, {}
    car = Car(obs)
    recipe.MOVES(car, mat)
    return car.done(), car.parts
