"""2006 Chevrolet Corvette Z06 (C6), from a model of the same car."""
import numpy as np
from convert import adder, dressed, stand

PAINT = ((0.460, 0.075, 0.004), 0.35, 0.28)
D, C, B = "Doorpsidefl", "Chassisl", "Bodyshelll"
LOOK = {D + "00091": "paint", D + "00081": "dash", D + "01Mtl": "trim", D + "00041": "dash", D + "00071": "trim", D + "00021": "dash",
        D + "00031": "chrome", "Z06": "alloy", "Z060021": "steel", "Hubrr": "steel", "Window": "glass", "Windscreen": "trim", C: "dark",
        C + "00211": "chrome", C + "00151": "trim", B + "00091": "lens_clear", "Bonnetl00011": "dark", "Wheelmesh": "rubber",
        "Suspension": "lens_red", "Roof": "headliner"}
LOOK |= dict.fromkeys((B + "00031", C + "00031", "Brakelight", "Indicator", "Taillight", "Reversing", "Headlightrl00021", B + "00081",
                       B + "00061", C + "00111"), "own")                # lamps and badges


def build(root, mat):
    raw = dressed(root, "chevrolet-corvette-z06", mat, LOOK, turn=1)
    stand(raw, 2.685, "sport")
    out, add = adder(mat)
    tips = lambda c: (c[:, 1] > 1.75) & (np.abs(c[:, 0]) < 0.45) & (c[:, 2] < 0.36)      # painted like the body in the source
    for kind, s, n in raw:
        if kind == "paint":
            add(n + "tips", "chrome", s.faces(tips))
            s = s.faces(lambda c: ~tips(c))
        add(n, kind, s)
    return out
