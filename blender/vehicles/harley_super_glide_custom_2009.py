"""2009 Harley-Davidson Dyna Super Glide Custom, from a 2017 Street Bob, the same Dyna frame and engine family: red paint.
lower handlebar. The black engine and spoked wheels are still the Street Bob's."""
import numpy as np
from convert import adder, colour_node, dressed, pixels, recolour, sample, stand
from meshkit import Soup
from skin import worn

VIEW = (8.2, 0.60)
PAINT = ((0.150, 0.004, 0.005), 0.40, 0.25)
LOOK = {"bron__env_26": "own", "black1": "trim", "black_1": "trim", "dyna_mat1": "own", "diavel_disk": "steel", "dmetal": "steel", "roof": "own",
        "htire": "rubber", "hdunlop": "rubber", "bron__env_18": "chrome", "white__prim": "paint", "dyna_grey": "own", "grey__spec": "steel",
        "indian_seat": "saddle", "material": "own", "bobberflacon": "trim", "med__env": "lens_amber", "chrome2": "lens_clear", "vehiclelights": "own",
        "vehiclelights__spec_FR": "reflector", "vehiclelights__spec_RR": "lens_red", "mirorglass": "chrome", "white__spec": "dash", "dyna_details": "trim",
        "carp": None}


def build(root, mat):
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    raw = dressed(root, "harley-street-bob", mat, LOOK, turn=2)
    stand(raw, 1.630)
    for _, s, _ in raw:
        s.P[:, 2] = np.interp(s.P[:, 2], (0, 1.0, 1.2, 2.0), (0, 1.0, 1.07, 1.87))
    out, add = adder(mat)
    for kind, s, n in raw:
        if "bron__env_26" in kind:                                 # one picture holds chrome and black parts
            rgb = sample(pixels(colour_node(mat[kind]).image), s.U[s.F].mean(1))[:, :3].mean(1)
            for look, keep in (("chrome", rgb > 0.35), ("trim", rgb <= 0.35)):
                add(n + look, look, Soup(s.P, s.N, s.F[keep]).compact())
        elif kind == "lens_amber":                                 # the middle one at the back is the tail lamp
            tail = lambda c: (np.abs(c[:, 0]) < 0.06) & (c[:, 1] > 0.8)
            for look, keep in (("lens_red", tail), (kind, lambda c: ~tail(c))):
                q = s.faces(keep)
                if len(q.F):
                    add(n + look, look, q)
        else:
            add(n, kind, s)
    worn(out).plate(add, "FXDC09", "rear", (0, 0.475), (0.178, 0.102))
    return out
