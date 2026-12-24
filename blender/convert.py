"""Helpers for turning a downloaded model into an app vehicle: loading, repainting textures, rounding off
low-polygon bodies, wheels, and cabins borrowed from another vehicle."""
import importlib
import os
import bmesh
import bpy
import numpy as np
from meshkit import Soup, faced, join, offset, panel, rounded, sweep, to_object, wall_of
from wheels import alloy, brake, car_tyre, retyred


def load(root, folder, turn=0):
    """Every mesh as a Soup in world space, by object name, plus its material. turn: quarter turns about Z."""
    for i in list(bpy.data.images):                          # so a second source can use the same image names
        i.name = "earlier_" + i.name
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(root, "assets", "original", folder, "model.glb"))
    bpy.context.view_layer.update()
    c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][turn % 4]
    R = np.array([(c, -s, 0), (s, c, 0), (0, 0, 1)], float)
    out = {}
    for o in [o for o in bpy.data.objects if o not in before and o.type == "MESH"]:
        q, M = Soup.of(o), np.array(o.matrix_world)
        q.P = (q.P @ M[:3, :3].T + M[:3, 3]) @ R.T
        q.N = q.N @ np.linalg.inv(M[:3, :3]) @ R.T
        q.N /= np.maximum(np.linalg.norm(q.N, axis=1, keepdims=True), 1e-12)
        out[o.name] = (q, o.data.materials[0])
    for o in set(bpy.data.objects) - before:
        bpy.data.objects.remove(o)
    return out


def place(soups, front, rear, ground, centre, wheelbase):
    """Scales to the real wheelbase and centres between the axles, ground at 0. Changes the soups in place."""
    k = wheelbase / (rear - front)
    for s in soups:
        s.P = (s.P - (centre, (front + rear) / 2, ground)) * k
    return k


def dressed(root, folder, mat, look, names={}, turn=0):
    """The pieces of a model as [palette look, soup, object name]. look goes by the start of the source material's name,
    names by the start of the object's name and wins; the longest match counts. None leaves a piece out, "own" keeps the
    source's material and texture. Pieces that match nothing become trim."""
    for m in mat.values():
        m.name = "palette " + m.name                         # so the source's materials keep their names on import
    raw = load(root, folder, turn)
    source = {m: m.name for _, m in raw.values()}
    for m in source:
        m.name = "own " + m.name
    for m in mat.values():
        m.name = m.name.replace("palette ", "")
    out = []
    for n, (s, m) in raw.items():
        find = lambda d, t: max((k for k in d if t.startswith(k)), key=len, default=None)
        a, b = find(names, n), find(look, source[m])
        kind = names[a] if a is not None else look[b] if b is not None else "trim"
        if kind == "own":
            for l in [l for l in m.node_tree.links if l.to_socket.name == "Alpha"]:
                m.node_tree.links.remove(l)                  # game textures keep other things than opacity there
            m.surface_render_method = "DITHERED"
            mat[m.name] = m
            out.append([m.name, s, n])
        elif kind:
            out.append([kind, Soup(s.P, s.N, s.F), n])
    return out


def stand(pieces, wheelbase, tread=None):
    """place(), with the axles, ground and middle read off the tyres (the pieces that look like rubber).
    tread: replace those tyres by new ones with this pattern."""
    P = np.concatenate([s.P for k, s, _ in pieces if k == "rubber"])
    y = P[:, 1]
    mid = (y.min() + y.max()) / 2
    front, rear = [(q.min() + q.max()) / 2 for q in (y[y < mid], y[y > mid])]
    place([s for _, s, _ in pieces], front, rear, P[:, 2].min(), (P[:, 0].min() + P[:, 0].max()) / 2, wheelbase)
    if tread:
        new = retyred([s for k, s, _ in pieces if k == "rubber"], tread)
        pieces[:] = [p for p in pieces if p[0] != "rubber"] + [["rubber", s, f"tyre{i}"] for i, s in enumerate(new)]


def ready(root, folder, mat, look, wheelbase, names={}, turn=0, fix=lambda kind, s: s, tread=None):
    """A model that only needs new materials and its real size. fix changes a piece once it stands in place. Returns what adder() does."""
    raw = dressed(root, folder, mat, look, names, turn)
    stand(raw, wheelbase, tread)
    out, add = adder(mat)
    for kind, s, n in raw:
        add(n, kind, fix(kind, s))
    return out, add


def cabin(root, mat, donor, skip=("paint", "glass", "privacy", "lens_clear"), within=((-0.80, -1.00, 0.14), (0.80, 1.50, 1.42)), named=""):
    """The seats, dashboard and trim of another vehicle in this folder, as (palette look, soup): every part that lies
    inside the box `within` and whose name starts with `named`."""
    out = []
    for o in importlib.import_module(donor).build(root, dict(mat)):
        look, s = o.data.materials[0].name, Soup.of(o)
        s.U = None
        lo, hi = s.box()
        if look in mat and look not in skip and o.name.startswith(named) and (lo > within[0]).all() and (hi < within[1]).all():
            out.append((look, s))
        bpy.data.objects.remove(o)
    return out


def moved(s, scale, shift):
    return Soup(s.P * scale + shift, s.N / scale, s.F)


def lining(body, front, rear, low=0.30, inset=0.022):
    """The inside of the body shell between two lengths, so a hollow model has doors and a roof seen from within."""
    s = body.faces(lambda c: (c[:, 1] > front) & (c[:, 1] < rear)).clip(lambda P: P[:, 2] - low)
    return Soup(s.P - s.N * inset, -s.N, s.F[:, ::-1]).compact()


def cabin_floor(front, rear, half, z=0.24):
    P = np.array([(-half, front, z), (half, front, z), (half, rear, z), (-half, rear, z)], float)
    return Soup(P, np.tile((0, 0, 1.0), (4, 1)), [(0, 1, 2), (0, 2, 3)])


# --- textures -------------------------------------------------------------------------------

def pixels(img):
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)     # rows from the bottom, like texture coordinates


def picture(name, rgb, data=False):
    """An image from a (height, width, 3) array."""
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(name, w, h)
    if data:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.dstack([np.clip(rgb, 0, 1), np.ones((h, w))]).astype(np.float32).ravel())
    img.update()
    img.pack()
    return img


def textured(name, base, surface=None, coat=0.0, rough=0.5, metal=0.0, normal=None):
    """surface: image with roughness in green and metallic in blue."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def tex(img):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        return t
    nt.links.new(tex(base).outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    b.inputs["Coat Weight"].default_value, b.inputs["Coat Roughness"].default_value = coat, 0.03
    if surface:
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex(surface).outputs[0], sep.inputs[0])
        nt.links.new(sep.outputs[1], b.inputs["Roughness"])
        nt.links.new(sep.outputs[2], b.inputs["Metallic"])
    if normal:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tex(normal).outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    return m


def sample(px, uv):
    h, w = px.shape[:2]
    return px[(uv[:, 1] % 1 * h).astype(int) % h, (uv[:, 0] % 1 * w).astype(int) % w]


def recolour(mat, name, base, rgb):
    """mat[name] = a copy of mat[base] in another colour (linear)."""
    mat[name] = mat[base].copy()
    mat[name].name = name
    next(n for n in mat[name].node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*rgb, 1)


def letters(text, font="arialbi", cuts=2):
    """Flat lettering as points (n, 2) around the middle, in units of its own length, and triangles."""
    c = bpy.data.curves.new(text, "FONT")
    c.body, c.font = text, bpy.data.fonts.load(rf"C:\Windows\Fonts\{font}.ttf")
    c.resolution_u = 4
    o = bpy.data.objects.new(text, c)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    bm = bmesh.new()
    bm.from_mesh(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
    bmesh.ops.triangulate(bm, faces=bm.faces)
    if cuts:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=cuts, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.index_update()
    V, F = np.array([v.co[:2] for v in bm.verts]), np.array([[v.index for v in f.verts] for f in bm.faces])
    bm.free()
    bpy.data.objects.remove(o)
    lo, hi = V.min(0), V.max(0)
    return (V - (lo + hi) / 2) / (hi[0] - lo[0]), F


def number_plate(add, text, centre, out, size=(0.305, 0.152), name="plate", up=(0, 0, 1)):
    """An American plate with raised edge and dark characters, facing `out`. size: width and height in metres."""
    n = np.asarray(out, float) / np.linalg.norm(out)
    r = np.cross(up, n)
    r /= np.linalg.norm(r)
    B = np.array([r, np.cross(n, r), n])
    w, h = np.array(size) / 2
    at = lambda d: lambda a, b: np.asarray(centre) + np.column_stack([a, b, 0 * a + d]) @ B
    edge = rounded([(-w, -h), (w, -h), (w, h), (-w, h)], 0.009, 0.004)
    lip = offset(edge, -0.004)
    face = panel(edge, [lip], at(0.003), n, 0.2)
    add(name, "plate", face[1], wall_of(edge, at(0.003), n, -0.006, outward=True))
    add(name + "lip", "steel", face[0])
    V, F = letters(text, "arialbd", 0)
    k = min(size[0] * 0.80, size[1] * 0.46 / np.ptp(V[:, 1]))
    P = at(0.0042)(*(V * k).T)
    add(name + "text", "trim", faced(Soup(P, np.tile(n, (len(P), 1)), F)))


def decal(text, y, z, length, slope, tree, side):
    """Lettering laid on the left (side 1) or right (-1) of the body in tree, centred at (y, z)."""
    V, F = letters(text)
    u, v = (V * length).T
    P, N, ok = np.zeros((len(V), 3)), np.zeros((len(V), 3)), np.zeros(len(V), bool)
    for i, (a, b) in enumerate(zip(y + u * side, z + v + u * slope)):
        p, n, *_ = tree.ray_cast((side, a, b), (-side, 0, 0))
        if p:
            n = np.array(n) * (1 if n[0] * side > 0 else -1)
            P[i], N[i], ok[i] = np.array(p) + n * 0.0035, n, True
    return faced(Soup(P, N, F[ok[F].all(1) & (np.ptp(P[F][..., 0], axis=1) < 0.02)])).compact()


def colour_node(m):
    return next(n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")


def blotted(m, boxes, rgb):
    """Paints over parts of a material's colour picture. boxes: (left, bottom, right, top) as fractions of its size."""
    t = colour_node(m)
    a = pixels(t.image)
    h, w = a.shape[:2]
    for x0, y0, x1, y1 in boxes:
        a[int(y0 * h):int(y1 * h) + 1, int(x0 * w):int(x1 * w) + 1, :3] = rgb
    t.image = picture(t.image.name + " edited", a[..., :3])


def glossy(m, rough=0.28):
    """Clear coat for a painted, textured source material."""
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for l in list(b.inputs["Roughness"].links):
        m.node_tree.links.remove(l)
    b.inputs["Roughness"].default_value, b.inputs["Coat Weight"].default_value, b.inputs["Coat Roughness"].default_value = rough, 1.0, 0.03


# --- shapes ---------------------------------------------------------------------------------

def rounder(s, times=1, bulge=0.7):
    """Phong tessellation: each triangle becomes four, bent towards the curve its normals describe."""
    for _ in range(times):
        P, N, F, n = s.P, s.N, s.F, len(s.P)
        U = s.U if s.U is not None else np.zeros((n, 2))
        a = np.concatenate([F[:, 0], F[:, 1], F[:, 2]])
        b = np.concatenate([F[:, 1], F[:, 2], F[:, 0]])
        mid = (P[a] + P[b]) / 2
        on = lambda i: mid - np.einsum("ij,ij->i", mid - P[i], N[i])[:, None] * N[i]
        bent = mid * (1 - bulge) + (on(a) + on(b)) / 2 * bulge
        # both sides of an edge must agree on its midpoint, or the surface cracks
        _, inv = np.unique(mid.round(5), axis=0, return_inverse=True)
        inv = inv.ravel()
        bent = np.stack([np.bincount(inv, bent[:, k]) / np.bincount(inv) for k in range(3)], 1)[inv]
        nn = N[a] + N[b]
        nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
        m = len(F)
        ab, bc, ca = n + np.arange(m), n + m + np.arange(m), n + 2 * m + np.arange(m)
        T = np.concatenate([np.stack(q, 1) for q in ((F[:, 0], ab, ca), (ab, F[:, 1], bc), (ca, bc, F[:, 2]), (ab, bc, ca))])
        s = Soup(np.concatenate([P, bent]), np.concatenate([N, nn]), T, np.concatenate([U, (U[a] + U[b]) / 2]) if s.U is not None else None)
    return s


def finer(s, size=0.10):
    """Splits large flat triangles, so the baked shading of a door gap does not smear across the whole door."""
    for _ in range(6):
        F = s.F
        q = s.P[F]
        far = np.linalg.norm(q - np.roll(q, -1, 1), axis=2) > size     # edge k runs from corner k to k + 1
        if not far.any():
            break
        # both neighbours of an edge halve it alike; a point on one side only would show as dotted hairlines
        pairs, at = np.unique(np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2)[far.ravel()], 1), axis=0, return_inverse=True)
        mid = np.zeros(far.size, int)
        mid[far.ravel()] = len(s.P) + at.ravel()
        mid = mid.reshape(-1, 3)
        half = lambda a: np.concatenate([a, a[pairs].mean(1)])
        N = half(s.N)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        n, out = far.sum(1), [F[~far.any(1)]]
        turn = np.where(n == 1, far.argmax(1), (~far).argmax(1))        # the odd edge first
        k = (turn[:, None] + np.arange(3)) % 3
        (a, b, c), (ab, bc, ca) = np.take_along_axis(F, k, 1).T, np.take_along_axis(mid, k, 1).T
        for count, tris in ((1, [(a, ab, c), (ab, b, c)]), (2, [(a, b, bc), (a, bc, ca), (ca, bc, c)]),
                            (3, [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)])):
            out += [np.column_stack(t)[n == count] for t in tris]
        s = Soup(half(s.P), N, np.concatenate(out), None if s.U is None else half(s.U))
    return s


def housings(axles, x, radius, height, width=0.30):
    """Dark wheel wells, so nothing shows through behind the wheels."""
    out = []
    for y in axles:
        a = np.linspace(-0.1, np.pi + 0.1, 28)
        q = np.stack([np.zeros(28), y + radius * np.cos(a), height + radius * np.sin(a)], 1)
        n = np.stack([0 * a, -np.cos(a), -np.sin(a)], 1)
        for sx in (1, -1):
            outer, inner = q + (sx * x, 0, 0), q + (sx * (x - width), 0, 0)
            strip = [f for i in range(27) for f in ((i, i + 1, 29 + i), (i, 29 + i, 28 + i))]
            out.append(faced(Soup(np.concatenate([outer, inner]), np.concatenate([n, n]), strip)))
            hub = np.concatenate([[[sx * (x - width), y, height]], inner])
            out.append(faced(Soup(hub, np.tile((sx, 0.0, 0.0), (29, 1)), [(0, i, i + 1) for i in range(1, 28)])))
    return join(*out)


def wing(half, y, z, chord, foot, legs):
    """A slightly bowed rear wing at height z, on two legs that stand on height `foot`, `legs` from the middle."""
    x = np.linspace(-half, half, 41)
    bow = (x / half) ** 2
    blade = np.array([(0.50, 0.0), (0.38, 0.10), (0.10, 0.15), (-0.50, 0.13), (-0.50, 0.08), (0.05, 0.0), (0.38, -0.05)]) * chord
    out = [sweep(np.stack([x, y - 0.05 * bow, z - 0.015 * bow], 1), blade)]
    side = np.array([(0.012, 0.36), (0.012, -0.36), (-0.012, -0.36), (-0.012, 0.36)]) * (1, chord)
    for sx in (1, -1):
        up = np.linspace(foot, z + 0.02 * chord, 6)
        out.append(sweep(np.stack([0 * up + sx * legs, 0 * up + y - 0.03, up], 1), side, up=(0, 1, 0)))
    return join(*out)


def lip(half, y, z, chord, drop, legs=0.0, deck=0.0):
    """A low spoiler whose ends come down to the boot lid; with legs, it also stands on two blocks that reach down to deck."""
    x = np.linspace(-half, half, 61)
    end = np.abs(x / half) ** 5
    blade = np.array([(0.50, -0.02), (0.50, 0.03), (0.30, 0.10), (0.0, 0.14), (-0.35, 0.20), (-0.50, 0.20), (-0.50, 0.12), (-0.30, 0.06), (0.10, -0.02)]) * chord
    out = [sweep(np.stack([x, y - 0.06 * (x / half) ** 2, z - drop * end], 1), blade)]
    for sx in (1, -1) if legs else ():
        up = np.linspace(deck, z + 0.05 * chord, 5)
        out.append(sweep(np.stack([0 * up + sx * legs, 0 * up + y, up], 1), np.array([(0.030, 0.30), (0.030, -0.26), (-0.030, -0.26), (-0.030, 0.30)]) * (1, chord), up=(0, 1, 0)))
    return join(*out)


def wheels(add, axles, height, *pieces):
    """pieces: (material, soup centred on the axle and facing left, distance from the middle of the car)."""
    for i, (material, s, x) in enumerate(pieces):
        for sx in (1, -1):
            q = s if sx > 0 else s.mirrored()
            for j, y in enumerate(axles):
                add(f"wheel{i}{sx}{j}", material, Soup(q.P + (sx * x, y, height), q.N, q.F, q.U))


def rims(radius, style, lugs, x):
    """A cast wheel as pieces for wheels(), x from the middle of the car."""
    return [(m, s, x) for m, s in zip(("alloy", "steel", "dark"), alloy(radius, style, lugs))]


def front_clear(add, name, s, pillar):
    """Tinted windows behind the middle pillar, ordinary glass in front of it."""
    add(name + "front", "glass", s.clip(lambda P: pillar - P[:, 1]))
    add(name, "privacy", s.clip(lambda P: P[:, 1] - pillar))


def adder(mat):
    out = []

    def add(name, material, *soups):
        soups = [finer(s) if material == "paint" else s for s in soups if len(s.F)]
        if soups:
            out.append(to_object(name, join(*soups), mat[material]))
    return out, add
