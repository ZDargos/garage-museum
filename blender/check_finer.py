"""Checks that convert.finer leaves no gaps between triangles: blender -b --python blender/check_finer.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from meshkit import Soup
from convert import finer
rng = np.random.default_rng(1)
g = np.stack(np.meshgrid(np.sort(rng.random(12)), np.sort(rng.random(12)), indexing="ij"), 2).reshape(-1, 2)
P = np.column_stack([g, 0 * g[:, 0]])
F = np.array([f for i in range(11) for j in range(11) for a in [i * 12 + j] for f in ((a, a + 12, a + 13), (a, a + 13, a + 1))])
s = finer(Soup(P, np.tile((0, 0, 1.0), (144, 1)), F, P[:, :2]), 0.05)
q = s.P[s.F]
area = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])[:, 2] / 2
w = np.prod(g.max(0) - g.min(0))
e, n = np.unique(np.sort(np.stack([s.F, np.roll(s.F, -1, 1)], 2).reshape(-1, 2), 1), axis=0, return_counts=True)
one = s.P[e[n == 1]]
rim = [(np.abs(one[:, :, k] - v) < 1e-9).all(1) for k in (0, 1) for v in (g[:, k].min(), g[:, k].max())]
assert (area > 0).all() and abs(area.sum() - w) < 1e-9 and n.max() == 2 and np.any(rim, 0).all(), "torn"
assert np.linalg.norm(q - np.roll(q, 1, 1), axis=2).max() <= 0.05 and np.allclose(s.U, s.P[:, :2])
print("NOTE finer ok", len(F), "->", len(s.F))
