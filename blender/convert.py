"""Helpers for turning a downloaded model into an app vehicle: loading, repainting textures, rounding off
low-polygon bodies, and road tyres."""
import os
import bpy
import numpy as np
from meshkit import Soup, faced, join, lathe, to_object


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


def road_tyre(radius, width, rim):
    """A street tyre around the X axis: rounded shoulders and four tread grooves."""
    h, side = width / 2, radius - rim
    edge = [(h * 0.80, rim), (h * 0.90, rim + side * 0.06), (h, rim + side * 0.38), (h * 0.985, rim + side * 0.62),
            (h * 0.93, radius - side * 0.12), (h * 0.84, radius - side * 0.035), (h * 0.74, radius - side * 0.008)]
    tread = []
    for x in (0.56, 0.20, -0.20, -0.56):
        x *= h
        tread += [(x + 0.0045, radius), (x + 0.0035, radius - 0.007), (x - 0.0035, radius - 0.007), (x - 0.0045, radius)]
    return lathe((edge + tread + [(-x, r) for x, r in edge[::-1]])[::-1], 80, crease=0.5)


def disc(radius, x=0.0):
    return lathe([(x - 0.011, 0.05), (x - 0.011, radius), (x + 0.011, radius), (x + 0.011, 0.05)], 48)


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


def adder(mat):
    out = []

    def add(name, material, *soups):
        soups = [s for s in soups if len(s.F)]
        if soups:
            out.append(to_object(name, join(*soups), mat[material]))
    return out, add
