"""2022 Honda Fury, from an unbranded chopper of the same shape: long raked fork, high neck, fat rear tyre. Its backrest is
left out. The engine is not Honda's and it has chain drive where the Fury has a shaft."""
import numpy as np
from convert import adder, dressed, recolour, retyred, stand

VIEW = (8.2, 0.60)
PAINT = ((0.110, 0.003, 0.004), 0.45, 0.25)
A = "New_Game_Object_mat0__Instance__0"
NAMES = {"New_Game_Object_MaterialStandart": "chrome", **{f"{A}.{i:03}": "trim" for i in range(1, 39)}, A: "rubber", A + ".014": "rubber",
         A + ".001": "paint", A + ".002": "paint", A + ".008": "paint", A + ".003": "saddle"}
OTHER = {"006": "trim", "139": "reflector", "190": None}           # frame, headlamp, backrest


def build(root, mat):
    recolour(mat, "saddle", "seat", (0.012, 0.012, 0.013))
    raw = dressed(root, "chopper", mat, {}, NAMES, turn=2)
    stand(raw, 1.804)
    front = next(s for k, s, _ in raw if k == "rubber" and s.box()[0][1] < 0)
    lift = front.box()[0][2]
    for _, s, _ in raw:                                            # the source's front wheel hangs in the air
        s.P[:, 2] -= lift * np.clip(0.5 - s.P[:, 1] / 1.804, 0, 1)
    tyres = retyred([s for k, s, _ in raw if k == "rubber"], "cruiser")
    raw = [p for p in raw if p[0] != "rubber"]
    out, add = adder(mat)
    add("tyres", "rubber", *tyres)
    for kind, s, n in raw:
        kind = OTHER.get(n[-3:], kind) if "Standart" in n else kind
        if kind:
            add(n, kind, s)
    return out
