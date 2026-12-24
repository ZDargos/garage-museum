"""Splits off what moves on a finished vehicle: doors, pop-up headlamps, lids and tailgates. Each moving part becomes objects of its
own with the property `swing` (hinge, axis, angle), which travels with the model; scene.ts turns them about it.
Behind a door's skin these models are hollow, so its edges, its back and the frame around the opening are made here."""
import numpy as np
from mathutils.bvhtree import BVHTree
from meshkit import Soup, join, to_object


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


def band(sheets, inward, start, depth, facing, where=None, more=()):
    """A strip along the panel's outline, going inward. facing 1: away from the panel (its own edge), -1: towards it (the frame)."""
    found = [outline(s, inward, others=[o for o in [*sheets, *more] if o is not s]) for s in sheets]
    E, out = (np.concatenate(v) for v in zip(*found))
    if where:                                # by the direction out of the panel, and the place
        k = where(out, E.mean(1))
        E, out = E[k], out[k]
    n = out * facing
    a, b = E[:, 0], E[:, 1]
    i = np.asarray(inward, float)
    P = np.stack([a + i * start, b + i * start, b + i * depth, a + i * depth], 1).reshape(-1, 3)
    F = (np.arange(len(E))[:, None, None] * 4 + np.array([(0, 1, 2), (0, 2, 3)])).reshape(-1, 3)
    q = P[F]
    wrong = np.einsum("ij,ij->i", np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), np.repeat(n, 2, 0)) < 0
    F[wrong] = F[wrong][:, ::-1]
    return Soup(P, np.repeat(n, 4, 0), F)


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
        """Divides a piece along f = 0; the new one, where f > 0, is returned."""
        s = self.soup([piece])
        a, b = s.clip(lambda P: -f(P)), s.clip(f)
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


def doors(car, mat, turn=1.05, low=9.0):
    """Finds the doors by their painted skins and frees each with all that sits on it.
    low: height down to which the front doors go where a trim strip of their own continues the skin."""
    for sx, side in ((1, "left"), (-1, "right")):
        x = lambda p: (p["lo"][0], p["hi"][0]) if sx > 0 else (-p["hi"][0], -p["lo"][0])
        skins = [p for p in car.all if p["part"] is None and p["look"].name.startswith(PAINT) and x(p)[0] > 0.40 and x(p)[1] > 0.8 and p["hi"][2] - p["lo"][2] > 0.28
                 and 0.75 < p["hi"][1] - p["lo"][1] < 1.75 and p["lo"][1] > -1.35 and p["hi"][1] < 1.6]
        skins.sort(key=lambda p: -np.prod((p["hi"] - p["lo"])[1:]))
        chosen = []
        for p in skins:
            if all(min(p["hi"][1], q["hi"][1]) - max(p["lo"][1], q["lo"][1]) < 0.3 for q in chosen):
                chosen.append(p)
        for i, d in enumerate(sorted(chosen, key=lambda p: p["lo"][1])):
            (x0, x1), (_, y0, z0), (_, y1, z1) = x(d), d["lo"], d["hi"]
            deep = min(z0, low) if i == 0 else z0
            q = d["s"].P[d["s"].F[d["k"]]]
            edge = np.concatenate([q + (np.roll(q, 1, 1) - q) * t for t in np.linspace(0, 1, 9)]).reshape(-1, 3)

            def on(p):
                a, b = x(p)
                if p["part"] or p["look"].name in ("rubber", "alloy") or a < 0.42 or b < x1 - 0.26 or p["lo"][2] < deep - 0.02:
                    return False
                y, z = (p["lo"][1] + p["hi"][1]) / 2, (p["lo"][2] + p["hi"][2]) / 2
                edge_z = edge[np.abs(edge[:, 1] - y) < 0.06, 2]
                if not len(edge_z) or z < edge_z.min() - (z0 - deep) - 0.02:       # wheels and sills
                    return False
                mirror = b > x1 + 0.02 and p["lo"][1] > y0 - 0.25 and p["hi"][1] < y0 + 0.5 and p["lo"][2] > 0.6
                return mirror or p["lo"][1] > y0 - 0.06 and p["hi"][1] < y1 + 0.06
            mine = [p for p in car.all if p is d or on(p)]
            painted = [p for p in mine if p["look"] is d["look"] and p["hi"][1] - p["lo"][1] > 0.6 * (y1 - y0) and p["hi"][2] - p["lo"][2] > 0.2 * (z1 - z0)]
            sheets, name = [car.soup([p]) for p in (painted if any(p is d for p in painted) else [d])], f"door_{side}{i or ''}"
            skin = join(*sheets)
            inward = (-sx, 0, 0)
            front = skin.P[skin.P[:, 1] < y0 + 0.04]
            car.take(name, mine, (sx * (np.abs(front[:, 0]).max() - 0.012), y0 + 0.012, 0), "z", -sx * turn)
            car.extra += [(name, name + "_edge", plain(d["look"], mat), band(sheets, inward, 0.004, 0.07, 1)),
                          (name, name + "_back", mat["dash"], shifted(skin, (-sx * 0.07, 0, 0), True)),
                          # above the skin is the window, not the frame
                          (None, name + "_frame", plain(d["look"], mat), band(sheets, inward, 0.004, 0.13, -1, lambda out, at: (np.abs(out[:, 2]) < 0.6) | (at[:, 2] < (z0 + z1) / 2)))]
            print("NOTE", name, len(mine), "pieces, skin", np.round([y0, y1, z0, z1], 2), "x", round(float(x0), 2), round(float(x1), 2))


def floor(car, mat, front, rear, half, z=0.25, top=0.62):
    """A floor and front wall for a cabin whose model has none, which an open door would show."""
    P = np.array([(-half, front, z), (half, front, z), (half, rear, z), (-half, rear, z), (-half, front, z), (half, front, z), (half, front, top), (-half, front, top)], float)
    N = np.repeat([(0, 0, 1.0), (0, 1.0, 0)], 4, 0)
    car.extra.append((None, "cabin_floor", mat["carpet"], Soup(P, N, [(0, 1, 2), (0, 2, 3), (5, 4, 7), (5, 7, 6)])))


def lid(car, mat, name, lo, hi, at, turn, inward=(0, -0.5, -0.87), back="dash", floor=None, thick=0.06, only=PAINT, sill=0.05):
    """Frees a lid: everything within the box lo..hi that lies on its painted skin. at: height and distance of its hinge.
    floor: height of a luggage space to be made below it, where the model has none. thick: how deep the lid goes.
    only: how the names of its outer skins, or of their looks, begin. sill: how deep the frame around the opening is."""
    lo, hi = np.array(lo), np.array(hi)
    mine = [p for p in car.all if p["part"] is None and (p["lo"] >= lo).all() and (p["hi"] <= hi).all()]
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
    mine = [p for p in mine if on(p)]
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
        q = skin.P[skin.P[:, 1] < lo[1] + 0.35 * (hi[1] - lo[1])]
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
        at = np.mean(front, 0) + down * (0.010 + half[1]) + ahead * 0.002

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
        outer = np.array([(hi[0] - lo[0]) / 2 - 0.006, half[1] + 0.03])
        edge = ring(outer, 0)
        edge += np.maximum(-(edge - at) @ down - half[1] - 0.004, 0)[:, None] * down      # not above the lid, where it would show when closed
        bowl = [ring(size * k, -0.045 * (1 - k ** 2)) for k in (1, 0.85, 0.7, 0.5, 0.3, 0.12)]
        glass = [ring(size * k, 0.006 * (1 - k ** 2)) for k in (1, 0.8, 0.5, 0.2, 0.001)]
        bulb = [ring(np.array([0.016, 0.016]) * k, -0.03 + 0.012 * (1 - k ** 2)) for k in (1, 0.7, 0.3, 0.001)]
        n = "lamp_" + ("left" if mid > 0 else "right")
        car.extra += [("lamps", n + "_side", mat["trim"], band([skin], down, 0.003, deep, 1, lambda out, at: out[:, 1] > -0.75)),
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
