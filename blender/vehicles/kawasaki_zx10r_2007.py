"""2007 Kawasaki Ninja ZX-10R, from a photo scan of the same motorcycle. The scanned one's number plate is painted over."""
import numpy as np
from convert import adder, blotted, dressed, place
from meshkit import join

VIEW = (8.2, 0.60)
WB = 1.390


def build(root, mat):
    raw = dressed(root, "kawasaki-zx10r-2007-thin", mat, {"bike": "own"}, turn=1)
    P = np.concatenate([s.P for _, s, _ in raw])
    k = np.ptp(P[:, 1])
    y0, z0 = P[:, 1].min(), P[:, 2].min()
    place([s for _, s, _ in raw], y0 + 0.147 * k, y0 + 0.845 * k, z0, (P[:, 0].min() + P[:, 0].max()) / 2, WB)
    out, add = adder(mat)
    s = join(*[s for _, s, _ in raw])
    # the plate: found by where it sits in the picture, then every triangle facing the rear around that place
    c, n, uv = s.P[s.F].mean(1), s.N[s.F].mean(1), s.U[s.F] % 1
    u, v = uv.mean(1).T
    seed = c[(u > 0.643) & (u < 0.675) & (v > 0.530) & (v < 0.557) & (c[:, 1] > 0.8)]
    lo, hi = np.percentile(seed, (3, 97), axis=0) + np.array([[-0.03], [0.03]])
    hit = uv[((c > lo) & (c < hi)).all(1) & (n[:, 1] > 0.3)]
    print("NOTE plate", lo.round(3), hi.round(3), len(hit))
    hit = hit[np.ptp(hit, 1).max(1) < 0.05]
    pad = 0.0008
    blotted(mat[raw[0][0]], np.concatenate([hit.min(1) - pad, hit.max(1) + pad], 1).clip(0, 1), 0.45)
    add("bike", raw[0][0], s)
    return out
