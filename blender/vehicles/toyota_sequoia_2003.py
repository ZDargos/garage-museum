"""2003 Toyota Sequoia, converted from a first-generation Tundra Double Cab.

The Tundra Double Cab shared the Sequoia's front end and doors. This script removes the pickup bed,
cab back wall, bull bar and aerial, shortens the wheelbase to the Sequoia's 118.1 in, and models the
closed rear body, glass, tailgate, bumper, lamps, roof rack, wheels, tyres and badges from scratch.
The 17 in split-spoke wheels are the ones the Limited got for 2003.

Frame while building: metres, front axle at y = 0, +y towards the rear, ground at z = 0.
"""
import os
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from meshkit import (Soup, join, to_object, smooth, curve, rounded, resample, offset, dist, with_normals,
                     panel, push, rim, sweep, lathe, faced)

SRC = "assets/original/toyota-tundra-sketchfab/unzipped/source/toyota_tundra.glb"
WB_TUNDRA, WB = 3.5687, 3.000          # 140.5 in and 118.1 in
SHIFT = WB_TUNDRA - WB
AXLE_Z, TYRE_R = 0.403, 0.388          # the body keeps the pickup's axle height until the end; 265/65 R17
CENTRE = 0.016                         # the source body sits this far off centre
WIDTH = 0.965                          # to the Sequoia's 78 in
BELT, ROOF0 = 1.24, 2.0                # new body starts above BELT and behind ROOF0
GAP = 0.005
OUT_SIDE, OUT_REAR, UP = (1, 0, 0.3), (0, 1, 0.2), (0, 0, 1)


def load(root):
    bpy.ops.import_scene.gltf(filepath=os.path.join(root, SRC))
    bpy.context.view_layer.update()
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    raw = {}
    for o in obs:
        s = Soup.of(o)
        M = np.array(o.matrix_world)
        s.P = s.P @ M[:3, :3].T + M[:3, 3]
        s.N = s.N @ np.linalg.inv(M[:3, :3])
        s.N /= np.maximum(np.linalg.norm(s.N, axis=1, keepdims=True), 1e-12)
        raw[int(o.name.split("_")[1])] = s
    c = {k: sum(raw[k].box()) / 2 for k in (50, 51, 52, 53)}
    front, rear = c[50][1], c[51][1]
    k = WB_TUNDRA / (rear - front)
    z0 = raw[45].box()[0][2]
    cx = (c[50][0] + c[52][0]) / 2
    for s in raw.values():
        s.P = (s.P - (cx, front, z0)) * k - (CENTRE, 0, 0)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for i in (33, 39, 44):  # the source's right-hand lamps are inside out: mirror the good side
        good = join(*[p for p in raw[i].parts() if p.box()[0][0] > 0.5])
        raw[i] = join(good, good.mirrored())
    for i in (27, 28, 29, 30, 31, 32, 38, 49, 54, 55, 16, 17, 34):
        raw[i] = raw[i].reshaded()
    raw[35] = join(*[p.reshaded() if p.box()[1][2] > 1.2 else p.reshaded(25, 2) for p in raw[35].parts()])
    for i in (18, 19, 37, 39, 40, 44, 50, 51, 52, 53):
        raw[i] = raw[i].reshaded(35, 5)
    return raw


def rear_y(y):
    """Where the pickup's rear body goes: moved forward, tail slightly shortened."""
    y = y - SHIFT
    return np.where(y > 3.68, 3.68 + (y - 3.68) * 0.91, y)


def under_y(y):
    return np.where(y < 1.6, y, np.where(y > 2.9, y - SHIFT, 1.6 + (y - 1.6) * (1.3 - SHIFT) / 1.3))


def shifted(s, fn):
    def go(P):
        P[:, 1] = fn(P[:, 1])
        return P
    return s.mapped(go)


def build(root, mat):
    raw = load(root)
    out = []
    add = lambda name, material, *s: out.append(to_object(name, join(*s), mat[material]))
    both = lambda s: join(s, s.mirrored())

    # ---- lines the new body has to meet ----
    doors = raw[28].parts()
    door = next(p for p in doors if p.box()[1][1] > 2.5 and p.box()[0][0] > 0)
    h = door.P[door.P[:, 1] > 1.9][:, 1:]
    hull = convex_hull(h)
    lo = hull[np.argmin(hull[:, 1] - 0.4 * hull[:, 0])]
    hull = np.roll(hull, -int(np.argmin(np.linalg.norm(hull - lo, axis=1))), axis=0)
    edge = hull[: int(np.argmax((hull[:, 0] < 2.0) & (hull[:, 1] > 1.6))) + 1]  # up the rear edge, forward along the top
    corner = int(np.argmax(edge[:, 0] * 0.6 + edge[:, 1]))
    up = edge[: corner + 1]
    keep = np.concatenate([[True], np.diff(up[:, 1]) > 1e-4])
    door_y = lambda z: np.interp(z, up[keep][:, 1], up[keep][:, 0])

    flares = [shifted(p, rear_y) for p in raw[30].parts() if p.box()[0][1] > 2.5 and p.box()[1][2] < 1.1]
    fl = flares[0].P[:, 1:] - (WB, AXLE_Z)
    ang, rad = np.degrees(np.arctan2(fl[:, 1], fl[:, 0])), np.hypot(fl[:, 0], fl[:, 1])
    bins = np.arange(-6, 187, 4)
    reach = np.array([rad[np.abs(ang - b) < 3].max() if (np.abs(ang - b) < 3).any() else 0.66 for b in bins])

    def outside_arch(P, inset=0.03):
        d = P[:, 1:] - (WB, AXLE_Z)
        a = np.degrees(np.arctan2(d[:, 1], d[:, 0]))
        a = np.where(a < -90, a + 360, a)
        return np.hypot(d[:, 0], d[:, 1]) - np.interp(a, bins, reach) + inset

    # ---- carried over from the pickup ----
    trim_cab = lambda s: s.clip(lambda P: np.where(np.abs(P[:, 0]) > 0.7, outside_arch(P), 1.0))
    shell = raw[29]
    shell = shell.clip(lambda P: np.where(P[:, 2] > 1.5, ROOF0 - P[:, 1], 2.42 - P[:, 1]))
    front_flares = [p for p in raw[30].parts() if p.box()[1][1] < 2.0]
    add("body_cab", "paint", trim_cab(shell), *[trim_cab(p) for p in doors])
    add("body_front", "paint", raw[31], raw[32], *front_flares)
    add("flares", "paint", *flares)

    bed = shifted(raw[27], rear_y)
    bed = bed.faces(lambda c: (np.abs(c[:, 0]) > 0.84) | (c[:, 1] > 4.10))
    bed = bed.clip(lambda P: BELT - P[:, 2])
    bed = bed.clip(lambda P: P[:, 1] - door_y(np.clip(P[:, 2], 0.5, 1.8)) - GAP)
    blend = lambda y: 1 - smooth(2.62, 3.3, y)

    def meet_door(P):  # the bed is about a centimetre wider than the cab just below the windows
        P[:, 0] -= np.sign(P[:, 0]) * 0.013 * smooth(1.05, BELT, P[:, 2]) * blend(P[:, 1])
        return P
    bed = bed.mapped(meet_door)
    gate = shifted(next(p for p in raw[30].parts() if p.box()[0][1] > 4), rear_y).clip(lambda P: BELT - P[:, 2])

    # ---- new upper body: a cross-section carried back, closed by a raked tail ----
    sec = np.array([(0.903, 1.24), (0.892, 1.26), (0.881, 1.28), (0.868, 1.305), (0.847, 1.35), (0.812, 1.45), (0.771, 1.55),
                    (0.727, 1.65), (0.705, 1.70), (0.689, 1.74), (0.677, 1.768), (0.660, 1.792), (0.640, 1.809), (0.600, 1.821),
                    (0.55, 1.829), (0.5, 1.833), (0.4, 1.838), (0.3, 1.8405), (0.2, 1.842), (0.1, 1.8425), (0.0, 1.843)])
    tt = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(sec, axis=0), axis=1))])
    T = tt[-1]
    # smooth the corners of the section a little so reflections flow over the shoulder
    ft = np.linspace(0, T, 400)
    raws = np.stack([np.interp(ft, tt, sec[:, k]) for k in (0, 1)], 1)
    ker = np.hanning(23); ker /= ker.sum()
    pad = np.concatenate([2 * raws[0] - raws[11:0:-1], raws, (raws[-1] * (0, 2) - raws[-2:-13:-1] * (1, 0) - raws[-2:-13:-1] * (0, 1)) * 1.0])
    sm = np.stack([np.convolve(pad[:, k], ker, "valid") for k in (0, 1)], 1)
    fx, fz = curve(ft, sm[:, 0]), curve(ft, sm[:, 1])
    t_of_z = lambda z: np.interp(z, sm[:220, 1], ft[:220])
    height = lambda z: np.clip((z - BELT) / 0.6, 0, 1.2)

    def base(y, t):
        x, z = fx(t), fz(t)
        hz = height(z)
        lean = np.clip(y - 2.5, 0, 9)
        x = x * (1 - 0.022 * lean ** 1.5 * hz) - 0.013 * blend(y) * (1 - smooth(0, 0.6, hz))
        z = z - 0.009 * np.clip(y - 1.75, 0, 9) ** 2 * hz
        return x, z

    tail = curve([1.0, 1.24, 1.32, 1.45, 1.60, 1.72, 1.80, 1.95], [4.205, 4.172, 4.150, 4.092, 4.008, 3.930, 3.872, 3.75])
    tail_y = lambda x, z: tail(z) - 0.055 * np.clip((z - BELT) / 0.5, 0, 1.3) * (x / 0.7) ** 2
    R, IN = 0.105, 1 - 2 ** -0.5
    fillet = lambda s: np.where(s < R, R - np.sqrt(np.clip(R * R - (R - np.clip(s, 0, R)) ** 2, 0, None)), 0)

    def side(y, t):
        x, z = base(y, t)
        t0 = np.minimum(t, T - 1e-3)
        (ax, az), (bx, bz) = base(y, t0), base(y, t0 + 1e-3)
        nx, nz = bz - az, ax - bx
        l = np.hypot(nx, nz) + 1e-12
        d = fillet(tail_y(x, z) - y)
        return np.stack([x - nx / l * d, y, z - nz / l * d], 1)

    te = np.concatenate([np.linspace(0, T * 0.98, 110), [T]])
    ye = np.full(len(te), 4.0)
    for _ in range(12):
        ye = tail_y(*base(ye, te)) - IN * R
    last = np.stack([ye, te], 1)                       # where the side sheet hands over to the tail
    ex, ez = base(tail_y(*base(ye, te)), te)
    rim_xz = np.stack([ex, ez], 1)                     # outline of the tail before rounding
    E = side(ye, te)

    def rear(x, z):
        full = np.concatenate([rim_xz, rim_xz[::-1] * (-1, 1)])
        s = dist(full, np.stack([x, z], 1))
        return np.stack([x, tail_y(x, z) - fillet(s), z], 1)

    # -- side and roof sheet --
    e = offset_line(edge, GAP)
    e = e[(e[:, 1] >= BELT) & (e[:, 0] >= ROOF0)]
    start = np.array([[np.interp(BELT, e[: 30 if len(e) > 30 else len(e), 1], e[: 30 if len(e) > 30 else len(e), 0]), BELT]])
    e = resample(np.concatenate([start, e, [[ROOF0, e[-1][1]]]]), 0.02)
    e_t = np.stack([e[:, 0], t_of_z(e[:, 1])], 1)
    roof_front = resample(np.array([[ROOF0, e_t[-1][1]], [ROOF0, T]]), 0.02)
    centre = resample(np.array([[ROOF0, T], [ye[-1], T]]), 0.04)
    bottom = resample(np.array([[ye[0], 0], [e_t[0][0], 0]]), 0.03)
    outline = np.concatenate([e_t[:-1], roof_front[:-1], centre[:-1], last[::-1][:-1], bottom[:-1]])
    yz = lambda pts: np.array([(y, z) for y, z in pts])
    quarter = rounded(yz([(2.835, 1.292), (4.005, 1.292), (3.735, 1.690), (2.655, 1.702)]), [0.09, 0.05, 0.07, 0.10])
    q_out = np.stack([quarter[:, 0], t_of_z(quarter[:, 1])], 1)
    q_in = offset(q_out, -0.013)
    near = np.concatenate([np.stack([ye + (IN - f) * R, te], 1) for f in (0.42, 0.58, 0.78, 1.0, 1.3)])
    body, seal, glass = panel(outline, [q_out, q_in], side, OUT_SIDE, extra=near)
    # normals just below the join follow the new panel, so reflections run straight across it
    seam_y = np.linspace(2.5, ye[0], 60)
    seam_n = with_normals(side, np.stack([seam_y, np.full(60, 0.002)], 1), OUT_SIDE)[1]
    n = np.stack([np.interp(bed.P[:, 1], seam_y, seam_n[:, k]) for k in range(3)], 1)
    n[:, 0] *= np.sign(bed.P[:, 0])
    w = smooth(1.12, BELT, bed.P[:, 2]) * (np.einsum("ij,ij->i", n, bed.N) > 0.5) * (bed.P[:, 1] < ye[0])
    bed.N = bed.N * (1 - w[:, None]) + n * w[:, None]
    add("body_rear", "paint", bed, gate)
    add("body_upper", "paint", both(body), both(rim(q_out, side, OUT_SIDE, 0, -0.012)),
        both(rim(e_t, side, OUT_SIDE, 0, -0.02, closed=False)))
    add("quarter_seal", "trim", both(push(seal, -0.004)))
    add("quarter_glass", "privacy", both(push(glass, -0.006)))

    # -- tail --
    o = np.concatenate([E[:, [0, 2]], (E[:, [0, 2]] * (-1, 1))[::-1][1:]])
    o = np.concatenate([o, resample(np.array([o[-1], o[0]]), 0.03)[1:-1]])
    win = rounded([(-0.735, 1.285), (0.735, 1.285), (0.600, 1.685), (-0.600, 1.685)], [0.05, 0.05, 0.07, 0.07])
    w_in = offset(win, -0.016)
    lid = rounded([(-0.775, 1.12), (0.775, 1.12), (0.632, 1.732), (-0.632, 1.732)], [0.01, 0.01, 0.085, 0.085])
    lid = clip_below(lid, BELT)
    ring = np.concatenate([np.stack([rim_xz[:, 0], rim_xz[:, 1]], 1)])
    inner = []
    for f in (0.42, 0.58, 0.78, 1.0, 1.3):
        d = np.gradient(ring, axis=0); n = np.stack([-d[:, 1], d[:, 0]], 1) / np.linalg.norm(d, axis=1, keepdims=True)
        q = ring + n * f * R
        inner += [q, q * (-1, 1)]
    zones = panel(o, [offset(lid, 0.003), offset(lid, -0.003), win, w_in], rear, OUT_REAR, extra=np.concatenate(inner))
    add("tail", "paint", zones[0], zones[2], rim(win, rear, OUT_REAR, 0, -0.012))
    add("tail_seam", "dark", push(zones[1], -0.008))
    add("tail_seal", "trim", push(zones[3], -0.004))
    add("tail_glass", "privacy", push(zones[4], -0.006))

    # belt strip that hides the glass slot across the tailgate
    bx = np.linspace(-0.755, 0.755, 40)
    strip = np.stack([bx, tail_y(bx, np.full(40, 1.252)) + 0.004, np.full(40, 1.252)], 1)
    add("belt_strip", "trim", sweep(strip, [(-0.01, -0.016), (0.004, -0.016), (0.006, 0.0), (0.003, 0.014), (-0.01, 0.014)]))
    # rear wiper
    wy = lambda x, z, o: (x, float(tail_y(np.array([x]), np.array([z]))[0]) + o, z)
    add("wiper", "trim", sweep([wy(0.02, 1.27, .02), wy(0.12, 1.292, .022), wy(0.30, 1.325, .018)], box(0.012, 0.012), OUT_REAR),
        sweep([wy(0.06, 1.303, .008), wy(0.25, 1.327, .010), wy(0.46, 1.345, .008)], box(0.008, 0.014), OUT_REAR))
    # high-mounted brake light on the roof's trailing edge
    lx = np.linspace(-0.16, 0.16, 14)
    lz = np.full(14, 1.742)
    add("brake_light", "lens_red", sweep(np.stack([lx, tail_y(lx, lz) + 0.002, lz], 1), box(0.02, 0.018)))

    # -- headliner, cargo area --
    liner = panel(outline, [offset(q_out, 0.012)], side, OUT_SIDE, spacing=0.09)[0]
    tail_liner = panel(o, [offset(win, 0.012)], rear, OUT_REAR, spacing=0.09)[0]
    add("headliner", "headliner", both(push(liner, -0.03).flipped()), push(tail_liner, -0.03).flipped())
    add("cargo", "carpet", plate([(-0.80, 2.45), (0.80, 2.45), (0.80, 4.08), (-0.80, 4.08)], 0.80),
        wall([(0.83, 2.5), (0.83, 4.08)], 0.45, 1.24), wall([(-0.83, 4.08), (-0.83, 2.5)], 0.45, 1.24),
        wall([(0.83, 4.10), (-0.83, 4.10)], 0.45, 1.24))

    # ---- rear bumper ----
    zb = 0.60
    half = [(0.955, 3.60), (0.965, 3.80), (0.955, 4.02)] + [(0.955 - 0.17 * (1 - np.cos(a)), 4.02 + 0.215 * np.sin(a)) for a in np.linspace(0.2, 1.35, 7)] + [(0.62, 4.262), (0.3, 4.274), (0, 4.277)]
    path = np.array([(x, y) for x, y in half] + [(-x, y) for x, y in half[::-1][1:]])
    path = resample(path, 0.03)
    ker2 = np.array([1, 2, 3, 2, 1]) / 9
    path = np.stack([np.convolve(np.pad(path[:, k], 2, "edge"), ker2, "valid") for k in (0, 1)], 1)
    path = np.column_stack([path, np.full(len(path), zb)])
    prof = rounded([(-0.09, -0.155), (-0.02, -0.155), (0.004, -0.02), (0.0, 0.085), (-0.018, 0.108), (-0.13, 0.112)], [0.005, 0.03, 0.05, 0.02, 0.015, 0.005], 0.015)
    prof = prof * (-1, 1) if np.cross(path[1] - path[0], (0, 0, 1))[0] < 0 else prof
    bumper = sweep(path, prof)
    add("rear_bumper", "paint", bumper)
    pad_x = np.linspace(-0.62, 0.62, 30)
    pad = np.stack([pad_x, np.interp(np.abs(pad_x), path[::-1][len(path) // 2:, 0] if path[-1][0] > 0 else path[:len(path) // 2 + 1][::-1][:, 0], path[:len(path) // 2 + 1][::-1][:, 1]) - 0.062, np.full(30, 0.713)], 1)
    add("step_pad", "trim", sweep(pad, box(0.085, 0.008)))
    add("reflectors", "lens_red", *[sweep(on_path(path, a, b, 0.004, 0.545), box(0.008, 0.036)) for a, b in ((0.20, 0.27), (0.73, 0.80))])

    # ---- tailgate details ----
    gate_bvh = BVHTree.FromPolygons(join(gate, bed).P.tolist(), join(gate, bed).F.tolist())

    def on_gate(x, z, o=0.0):
        hit = gate_bvh.ray_cast(Vector((x, 9, z)), Vector((0, -1, 0)))[0]
        return (x, hit.y + o if hit else 4.18 + o, z)
    py = on_gate(0, 0.90)[1]
    frame = rounded([(-0.185, 0.815), (0.185, 0.815), (0.185, 0.995), (-0.185, 0.995)], 0.02)
    flat = lambda d: (lambda x, z: np.stack([x, np.full(len(x), py + d), z], 1))
    fr, pl = panel(frame, [offset(frame, -0.014)], flat(0.008), OUT_REAR, spacing=0.1)
    add("plate_frame", "trim", fr, rim(frame, flat(0.008), OUT_REAR, 0, -0.03))
    add("plate", "plate", pl)
    def on_plate(x0, z0, w, h):                        # lettering stays flat where the tailgate has creases
        low, high = (max(on_gate(x0 - w * a, z)[1] for a in (0, 0.25, 0.5, 0.75, 1)) for z in (z0, z0 + h))
        return lambda x, z: (x + x0, low + (high - low) * z / h + 0.002, z + z0)
    add("badge_rear", "chrome", emblem(0.048, (0, 0, 0), lambda x, z: on_gate(x, z + 1.135, 0.006)),
        *lettering("TOYOTA", 0.030, on_plate(0.70, 0.842, 0.12, 0.02)), *lettering("SEQUOIA", 0.056, on_plate(0.70, 0.785, 0.26, 0.04)),
        *lettering("V8 4WD", 0.056, on_plate(-0.44, 0.785, 0.24, 0.04)))
    add("badge_front", "chrome", emblem(0.058, (0, 0, 0), lambda x, z: (x, -0.822 + 0.12 * x * x, z + 0.918)),
        *[Soup(q.P * (-1, -1, 1), q.N * (-1, -1, 1), q.F) for q in lettering("V8", 0.048, lambda x, z: (x - 0.30, 0.803, z + 0.900))])

    # ---- roof rack ----
    def roof_pt(x, y, o):
        if y >= ROOF0:
            t = np.interp(-x, -fx(ft)[::1], ft)
            return (x, y, float(base(np.array([y]), np.array([t]))[1][0]) + o)
        hit = roof_bvh.ray_cast(Vector((x + 1e-4, y + 1e-4, 4)), Vector((0, 0, -1)))[0] or Vector((x, y, 1.82))
        return (x, y, hit.z + o)
    roof_bvh = BVHTree.FromPolygons(raw[29].P.tolist(), raw[29].F.tolist())
    ry = np.linspace(1.28, 3.62, 60)
    lift = 0.052 * np.clip(np.minimum((ry - 1.28) / 0.16, (3.62 - ry) / 0.16), 0, 1) ** 0.6 + 0.008
    prof_r = rounded([(-0.015, -0.011), (0.015, -0.011), (0.012, 0.013), (-0.012, 0.013)], 0.008, 0.007)
    roof_z = np.polyval(np.polyfit(ry, [roof_pt(0.605, y, 0)[2] for y in ry], 3), ry)
    rail = sweep(np.stack([np.full(60, 0.605), ry, roof_z + lift], 1), prof_r)
    feet = [sweep([roof_pt(0.605, y, -0.005), roof_pt(0.605, y, 0.03), roof_pt(0.605, y, 0.055)], rounded([(-.013, -.05), (.013, -.05), (.013, .05), (-.013, .05)], .012, .01), up=(0, 1, 0)) for y in (1.42, 2.45, 3.47)]
    bars = []
    for y in (1.85, 3.0):
        z = roof_pt(0.605, y, 0.066)[2]
        bars.append(sweep([(x, y, z) for x in np.linspace(-0.605, 0.605, 12)], rounded([(-0.024, -0.008), (0.024, -0.008), (0.024, 0.008), (-0.024, 0.008)], 0.007, 0.006)))
    add("roof_rack", "trim", both(rail), *[both(f) for f in feet], *bars)

    # ---- the rest of the pickup, sorted by material ----
    mould = [trim_cab(p) for p in raw[35].parts() if p.box()[1][2] < 0.85]
    mirrors = [p for p in raw[35].parts() if p.box()[1][2] > 1.2]
    add("mouldings", "paint", *mould)
    add("mirrors", "paint", *mirrors)
    cab_seal = raw[34]
    add("window_trim", "trim", cab_seal, raw[13])
    door_glass = [raw[55]]
    rear_glass = raw[54].faces(lambda c: np.abs(c[:, 0]) > 0.62 + 0 * c[:, 1])
    rear_glass = rear_glass.faces(lambda c: c[:, 1] < 2.56)
    add("glass_front", "glass", *door_glass)
    add("glass_rear_doors", "privacy", rear_glass)

    under = [p for p in raw[14].parts()]
    steps, frame_parts = [], []
    for p in under:
        lo_, hi_ = p.box()
        if hi_[1] < 1.6:
            frame_parts.append(p)
        elif lo_[1] > 4.3:
            continue                                   # pickup bumper brackets
        else:
            frame_parts.append(shifted(p, under_y))
    tidy = lambda s: s.clip(lambda P: np.where(np.abs(P[:, 0]) > 0.70, outside_arch(P, 0.10), 1.0)).clip(lambda P: np.where((P[:, 1] > 1.9), 1.12 - P[:, 2], 1.0)).clip(lambda P: 4.12 - P[:, 1])
    add("underbody", "dark", *[tidy(p) for p in frame_parts if len(p.F)], *[p for p in raw[36].parts() if p.box()[1][1] < 1],
        *[tidy(shifted(p, under_y)) for p in raw[36].parts() if 1 < p.box()[1][1] < 3],
        plate([(-0.72, -0.62), (0.72, -0.62), (0.72, 3.95), (-0.72, 3.95)], 0.46).flipped())
    # wheel housings
    for y in (0.0, WB):
        a = np.linspace(-0.05, np.pi + 0.05, 26)
        arc = np.stack([np.full(26, 0.77), y + 0.50 * np.cos(a), AXLE_Z + 0.49 * np.sin(a)], 1)
        add(f"housing_{y:.0f}", "dark", both(ribbon(arc, 0.34)), both(wall_disc(0.60, y, AXLE_Z, 0.50)))

    step_y = lambda y: np.where(y > 0.6, 0.6 + (y - 0.6) * (2.235 - 0.6) / (2.905 - 0.6), y)
    boards = [shifted(p, step_y) for p in raw[37].parts() if p.box()[1][2] < 0.40]
    add("running_boards", "trim", *boards)
    grille = [p for p in raw[37].parts() if p.box()[1][1] < -0.7 and p.box()[1][2] > 1.0]
    add("grille_surround", "paint", *grille)
    add("grille_chrome", "chrome", raw[18], raw[19])
    add("grille_mesh", "dark", raw[11])
    add("lamp_reflectors", "reflector", *[p for p in raw[39].parts() if p.box()[1][2] > 1.0], raw[44],
        *[p for p in raw[37].parts() if p.box()[1][2] < 0.62 and p.box()[1][1] < 0], raw[0], raw[7], raw[8], raw[9])
    add("lens_front", "lens_clear", raw[23], raw[25], raw[21], raw[22])
    add("lens_corner", "lens_clear", raw[24], raw[26])
    # two amber turn signals behind each corner lens
    along, out_f = np.array([0.39, 0.92]), np.array([0.92, -0.39])
    corner_at = lambda u: (np.array([0.78, -0.69]) + out_f * 0.15 + np.outer(u, along), np.tile(-out_f, (len(u), 1)))
    corner = skin(raw[26], corner_at, (0.05, 0.28), (0.88, 1.07), -0.007)
    add("lamp_amber", "lens_amber", both(join(*[panel(oval(0.175, z, w, 0.036), [], corner, (1, -0.4, 0), 0.02)[0] for z, w in ((1.020, 0.078), (0.930, 0.068))])))
    # The Sequoia's tail lamps wrap from the tailgate round the corner. `round_corner` runs from the
    # tailgate (u = 0 at x = 0.50) past the shut line (u = 0.255) onto the side of the body.
    def round_corner(u):
        t = np.clip((u - 0.35) / 0.20, 0, np.pi / 2)
        n = np.stack([np.sin(t), np.cos(t)], 1)
        c = np.stack([np.minimum(0.50 + u, 0.85), 4.10 - np.maximum(u - 0.35 - 0.1 * np.pi, 0)], 1)
        return c + 0.20 * n, -n
    old = join(*[shifted(raw[k], rear_y) for k in (16, 17)])
    rear_skin = join(bed, gate, old)
    # three rounded ribs, as on the real lamp
    lamp = skin(rear_skin, round_corner, (0.02, 0.80), (0.88, 1.18), lambda u, z: 0.010 + 0.007 * np.abs(np.sin(np.pi * (z - 0.905) / 0.0817)) ** 0.7)
    backing = skin(rear_skin, round_corner, (0.02, 0.80), (0.88, 1.18), 0.0095)
    OUT_CORNER = (0.6, 0.8, 0)
    add("lamp_filler", "paint", old)                   # the pickup's lamp shape closes its own opening
    edge_l = rounded([(0.055, 0.905), (0.600, 0.905), (0.745, 1.150), (0.030, 1.150)], [0.035, 0.06, 0.03, 0.03])
    slot = np.array([(u, z) for u, zs in ((0.252, np.linspace(0.908, 1.147, 20)), (0.258, np.linspace(1.147, 0.908, 20))) for z in zs])
    red, gap, clear, amber = panel(edge_l, [slot, oval(0.345, 1.028, 0.062, 0.024), oval(0.350, 0.950, 0.068, 0.031)], lamp, OUT_CORNER, 0.012)
    add("taillights", "lens_red", both(red), both(wall_of(edge_l, lamp, OUT_CORNER, -0.02, outward=True)))
    add("taillight_reflector", "reflector", both(panel(offset(edge_l, -0.003), [], backing, OUT_CORNER)[0]))
    add("taillight_gap", "dark", both(gap))
    add("reverse_lights", "lens_clear", both(clear))
    add("rear_signals", "lens_amber", both(amber))
    add("handles", "paint", raw[38], raw[49])

    add("seats", "seat", raw[10], raw[47], shifted(raw[47].faces(lambda c: c[:, 2] > 0.6), lambda y: y + 0.80))
    add("cabin", "interior", raw[15], raw[48].faces(lambda c: c[:, 1] < 2.5))
    add("dashboard", "dash", raw[3], raw[1], raw[6])

    # ---- wheels ----
    tyre, disc = make_tyre(), lathe([(-0.012, 0.09), (-0.012, 0.165), (0.012, 0.165), (0.012, 0.09)], 48)
    wheel, nuts, pockets = make_wheel()
    for i, (sx, y) in enumerate(((1, 0.0), (-1, 0.0), (1, WB), (-1, WB))):
        name = f"wheel_{'FR'[i // 2]}{'LR'[i % 2]}"
        place = lambda s, x: Soup(s.P + (x, y, AXLE_Z), s.N, s.F)
        items = [("rim", "alloy", wheel), ("nuts", "steel", nuts), ("pockets", "dark", pockets), ("tyre", "rubber", tyre), ("disc", "steel", Soup(disc.P - (0.03, 0, 0), disc.N, disc.F))]
        for part, m, s in items:
            q = s if sx > 0 else s.mirrored()
            out.append(to_object(f"{name}_{part}", place(q, sx * 0.838), mat[m]))

    # centre the vehicle on the turntable and match the Sequoia's width
    M = Matrix.Diagonal((WIDTH, 1, 1, 1)) @ Matrix.Translation((0, -(4.277 - 0.906) / 2, TYRE_R - AXLE_Z))
    for ob in out:
        ob.data.transform(M)
    return out


# --- helpers specific to this build ---------------------------------------------------------

def oval(u, z, a, b):
    t = np.linspace(0, 2 * np.pi, 33)[:-1]
    return np.stack([u + a * np.cos(t), z + b * np.sin(t)], 1)


def skin(soup, guide, us, zs, lift):
    """A smooth surface (u, z) over `soup`, `lift` above it. guide(u) gives points outside it and the way in."""
    tree = BVHTree.FromPolygons(soup.P.tolist(), soup.F.tolist())
    U, Z = [g.ravel() for g in np.meshgrid(np.linspace(*us, 60), np.linspace(*zs, 24))]
    at, way = guide(U)
    d = [tree.ray_cast(Vector((*p, z)), Vector((*w, 0)))[3] for p, w, z in zip(at, way, Z)]
    d = np.array([np.nan if v is None else v for v in d])
    basis = lambda u, z: np.polynomial.chebyshev.chebvander2d((2 * u - sum(us)) / (us[1] - us[0]), (2 * z - sum(zs)) / (zs[1] - zs[0]), [8, 3])
    A, ok = basis(U, Z), ~np.isnan(d)
    for _ in range(4):                                 # gaps between panels are dropped as outliers
        k = np.linalg.lstsq(A[ok], d[ok], rcond=None)[0]
        ok = ~np.isnan(d) & (np.abs(np.nan_to_num(d) - A @ k) < 0.008)
    print("NOTE skin", len(d), "rays,", ok.sum(), "used, worst", np.abs(d[ok] - A[ok] @ k).max().round(4))

    def fn(u, z):
        at, way = guide(u)
        return np.column_stack([at + way * (basis(u, z) @ k - (lift(u, z) if callable(lift) else lift))[:, None], z])
    return fn


def wall_of(loop, fn, out, depth, outward=False):
    """The cut edge of a loop, facing into it (a hole) or away from it (a raised piece)."""
    s = rim(loop, fn, out, 0, depth)
    away = np.einsum("ij,ij->", s.N, s.P - s.P.mean(0)) > 0
    return faced(s if away == outward else Soup(s.P, -s.N, s.F))


def make_wheel():
    """17 in alloy with five split spokes and six nuts, facing +X: (metal, nuts, nut pockets)."""
    at = lambda r, a: (r * np.cos(np.radians(a)), r * np.sin(np.radians(a)))
    holes = []
    for k in range(5):
        c = 90 + 72 * k
        turn = lambda r, t: at(np.hypot(r, t), c + np.degrees(np.arctan2(t, r)))
        holes.append(rounded([turn(0.102, -0.006), turn(0.198, -0.014), turn(0.198, 0.014), turn(0.102, 0.006)], [0.005, 0.006, 0.006, 0.005], 0.006))
        m = c + 36
        holes.append(rounded([at(0.090, m - 10), *[at(0.200, m + a) for a in (-24, -12, 0, 12, 24)], at(0.090, m + 10)], [0.010, 0.014, 0.05, 0.05, 0.05, 0.014, 0.010], 0.008))
    depth = curve([0, 0.05, 0.075, 0.105, 0.150, 0.209], [0.074, 0.074, 0.072, 0.068, 0.072, 0.086])

    def face(y, z):
        q = np.stack([y, z], 1)
        d = np.min([dist(h, q, True) for h in holes], 0)
        return np.stack([depth(np.hypot(y, z)) - 0.006 * np.clip(1 - d / 0.010, 0, 1) ** 2, y, z], 1)
    a = np.linspace(0, 2 * np.pi, 97)[:-1]
    ring = 0.209 * np.stack([np.cos(a), np.sin(a)], 1)
    near = np.concatenate([offset(h, o) for h in holes for o in (0.0045, 0.0095)])
    metal = [panel(ring, holes, face, (1, 0, 0), 0.016, near)[0]] + [wall_of(h, face, (1, 0, 0), -0.028) for h in holes]
    metal.append(lathe([(0.102, 0.2290), (0.109, 0.2265), (0.110, 0.2220), (0.107, 0.2160), (0.086, 0.2088), (0.02, 0.200), (-0.10, 0.196)], 72))
    metal.append(lathe([(0.0745, 0.036), (0.081, 0.034), (0.083, 0.026), (0.0835, 0.0005)], 32))
    turned = lambda s, k: Soup(s.P + (0, *at(0.0698, 60 * k + 30)), s.N, s.F)
    nut = lathe([(0.070, 0.0105), (0.083, 0.0105), (0.086, 0.007), (0.086, 0.0005)], 12)
    pocket = lathe([(0.0745, 0.0155), (0.0745, 0.0005)], 24)
    return join(*[faced(m) for m in metal]), join(*[turned(nut, k) for k in range(6)]), join(*[turned(pocket, k) for k in range(6)])


def convex_hull(p):
    p = p[np.lexsort((p[:, 1], p[:, 0]))]

    def half(q):
        h = []
        for a in q:
            while len(h) > 1 and np.cross(h[-1] - h[-2], a - h[-2]) <= 0:
                h.pop()
            h.append(a)
        return h[:-1]
    return np.array(half(p) + half(p[::-1]))           # counter-clockwise


def offset_line(line, d):
    g = np.gradient(line, axis=0)
    g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
    return line + np.stack([g[:, 1], -g[:, 0]], 1) * d


def clip_below(poly, z):
    q = poly.copy()
    q[:, 1] = np.maximum(q[:, 1], z + 0.004)
    keep = np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > 1e-4
    return q[keep]


def box(w, h, r=0.3):
    return rounded([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], min(w, h) * r, 0.006)


def on_path(path, a, b, out, z):
    n = len(path)
    q = path[int(a * n): int(b * n)].copy()
    T = np.gradient(q, axis=0)
    N = np.stack([T[:, 1], -T[:, 0], 0 * T[:, 0]], 1)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    N *= np.sign(np.sum(N * (q - (0, 3.5, 0.6)), axis=1, keepdims=True))
    q = q + N * out
    q[:, 2] = z
    return q


def plate(pts, z):
    P = np.array([(x, y, z) for x, y in pts], float)
    return Soup(P, np.tile((0, 0, 1.0), (4, 1)), [(0, 1, 2), (0, 2, 3)])


def wall(line, z0, z1):
    (x0, y0), (x1, y1) = line
    P = np.array([(x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)], float)
    n = np.cross(P[1] - P[0], P[3] - P[0])
    n = n / np.linalg.norm(n) * np.sign(-(n[0] * (x0 + x1) + n[1] * (y0 + y1 - 6.4)) or 1)
    s = Soup(P, np.tile(n, (4, 1)), [(0, 1, 2), (0, 2, 3)])
    from meshkit import faced
    return faced(s)


def ribbon(arc, w):
    a = arc - (w / 2, 0, 0)
    b = arc + (w / 2, 0, 0)
    n = np.array([0, arc[:, 1].mean(), AXLE_Z]) - arc
    n[:, 0] = 0
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    m = len(arc)
    from meshkit import faced
    return faced(Soup(np.concatenate([a, b]), np.concatenate([n, n]), [f for i in range(m - 1) for f in ((i, i + 1, m + i + 1), (i, m + i + 1, m + i))]))


def wall_disc(x, y, z, r):
    a = np.linspace(0, 2 * np.pi, 33)[:-1]
    P = np.stack([np.full(32, x), y + r * np.cos(a), z + r * np.sin(a)], 1)
    from meshkit import faced
    return faced(Soup(P, np.tile((1.0, 0, 0), (32, 1)), [(0, i, i + 1) for i in range(1, 31)])).clip(lambda P: P[:, 2] - 0.38)


def emblem(r, _, place):
    """Three overlapping ovals, as swept tubes laid onto the surface given by place(x, z)."""
    a = np.linspace(0, 2 * np.pi, 41)
    tube = lambda w: rounded([(-w, -w * .6), (w, -w * .6), (w * .7, w * .8), (-w * .7, w * .8)], w * .5, w * .8)
    rings = [(r * 1.45, r, 0, 0, 0.0060), (r * 0.50, r * 0.93, 0, 0, 0.0050), (r * 1.10, r * 0.42, 0, r * 0.50, 0.0050)]
    return join(*[sweep([place(rx * np.cos(t) + cx, rz * np.sin(t) + cz) for t in a], tube(w), up=(0, 1 if place(0, 0)[1] > 0 else -1, 0), caps=False)
                  for rx, rz, cx, cz, w in rings])


def lettering(text, size, place):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.extrude, cu.space_character, cu.resolution_u = text, size, 0.0025, 1.25, 3
    cu.offset = 0.0008
    ob = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    tmp = bpy.data.objects.new("tm", me)
    s = Soup.of(tmp)
    bpy.data.objects.remove(ob)
    bpy.data.objects.remove(tmp)
    P = np.array([place(-x, z) for x, z, _ in s.P])     # read from behind the car
    P[:, 1] += s.P[:, 2]
    return [Soup(P, np.stack([-s.N[:, 0], s.N[:, 2], s.N[:, 1]], 1), s.F)]


def make_tyre():
    """265/65 R17 all-season: lathed carcass with raised tread blocks."""
    half, r0, r1 = 0.132, 0.228, TYRE_R
    wallp = [(0.100, r0), (0.112, r0 + 0.012), (0.126, r0 + 0.045), (half, r0 + 0.080), (0.128, r1 - 0.045), (0.121, r1 - 0.020), (0.108, r1 - 0.009)]
    prof = wallp + [(-x, r) for x, r in wallp[::-1]]
    carcass = lathe(prof[::-1], 72, crease=0.5)        # this direction faces outwards; the app does not draw backs
    blocks = []
    n = 56
    rows = [(-0.106, 0.034, 0.0), (-0.062, 0.036, 0.5), (-0.0165, 0.029, 0.0), (0.0165, 0.029, 0.5), (0.062, 0.036, 0.0), (0.106, 0.034, 0.5)]
    for x, w, ph in rows:
        for i in range(n):
            a0 = (i + ph) / n * 2 * np.pi
            a1 = a0 + 0.86 / n * 2 * np.pi
            sk = 0.10 / n * 2 * np.pi * np.sign(x)
            top = r1 if abs(x) < 0.1 else r1 - 0.002
            q = []
            for r, k in ((r1 - 0.012, 1.0), (top, 0.94)):
                for dx, a in ((-w / 2 * k, a0), (w / 2 * k, a0 + sk), (w / 2 * k, a1 + sk), (-w / 2 * k, a1)):
                    rr = r - (0.004 if abs(x + dx) > 0.115 else 0)
                    q.append((x + dx, rr * np.cos(a), rr * np.sin(a)))
            q = np.array(q)
            am = (a0 + a1) / 2
            for f in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                v = q[list(f)]
                nn = np.cross(v[1] - v[0], v[3] - v[0])
                nn /= np.linalg.norm(nn)
                if nn @ (v.mean(0) - np.array([x, (r1 - 0.012) * np.cos(am), (r1 - 0.012) * np.sin(am)])) < 0:
                    nn = -nn
                blocks.append(Soup(v, np.tile(nn, (4, 1)), [(0, 1, 2), (0, 2, 3)]))
    from meshkit import faced
    return join(carcass, faced(join(*blocks)))
