"""2017 Chevrolet Camaro SS 1LE, from a 2019 Camaro: white with the 1LE's black bonnet, mirrors, wing and wheels. The 2019
front and tail lamps differ. The heaviest parts come from a thinned copy, see docs/ASSETS.md."""
from convert import adder, dressed, front_clear, stand

PAINT = ((0.74, 0.74, 0.73), 0.0, 0.28)
LOOK = {"chrome": "reflector", "Brushed": "steel", "tire": "rubber", "Material_2147474750": "dash", "color": "paint", "glass": "lens_clear",
        "material": "lens_red", "grey_matt": "dark", "Glass_red": "lens_red", "chrome_gloss": "trim", "glass_black": "trim",
        "glass.001": "privacy", "mirror": "chrome", "red_color": "lens_red", "Glass_orange": "lens_amber", "light": "reflector",
        "white": "chrome", "blue": "chrome", "Material_2147475496": "reflector"}
NAMES = {"hood_color": "trim", "spoiler": "trim", "Plane002_chrome": "chrome", "left front rim_chrome": "wheel", "left rear rim_chrome": "wheel",
         "right front rim_chrome": "wheel", "right rear rim_chrome": "wheel"}


def build(root, mat):
    mat["wheel"] = mat["trim"].copy()
    light = [p for p in dressed(root, "chevrolet-camaro-2019", mat, LOOK, NAMES, turn=1) if len(p[1].F) < 30000]
    done = {n for _, _, n in light}
    raw = light + [p for p in dressed(root, "chevrolet-camaro-2019-thin", mat, LOOK, NAMES, turn=1) if p[2] not in done]
    stand(raw, 2.812)
    out, add = adder(mat)
    for kind, s, n in raw:
        if kind == "privacy":
            front_clear(add, n, s, 0.62)
        else:
            add(n, kind, s)
    return out
