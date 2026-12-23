"""2021 Aprilia RSV4 Factory, from an Aprilia RS660, which has the same face, in its own black and red. RS660 lettering
painted over. The engine is still the smaller twin and the swingarm the RS660's."""
from convert import adder, blotted, dressed, glossy, stand

VIEW = (8.2, 0.60)
LOOK = {"mat_": "own", "dummy_material_0": "own", "dummy_material_0.001": "steel", "Rubber_Black": "rubber", "mat_glass": "screen", "BASE_glass": "trim"}
LETTERS = ((640, 203, 744, 222), (1310, 203, 1338, 362), (1302, 413, 1328, 570), (428, 1114, 534, 1133))      # on a 1400 grid, from the top


def build(root, mat):
    raw = dressed(root, "aprilia-rs660", mat, LOOK, {"exmanifold": "steel"}, turn=1)
    stand(raw, 1.436, "sport")
    livery = next(m for k, m in mat.items() if "livery" in k)
    blotted(livery, [(a / 1400, 1 - d / 1400, c / 1400, 1 - b / 1400) for a, b, c, d in LETTERS], 0.145)
    glossy(livery, 0.35)
    for m in mat.values():                                         # surface detail at half size: the file was 7 MB
        for n in m.node_tree.nodes:
            if n.type == "NORMAL_MAP" and n.inputs["Color"].links:
                img = n.inputs["Color"].links[0].from_node.image
                if img.size[0] > 1024:
                    img.scale(1024, 1024)
    out, add = adder(mat)
    for kind, s, n in raw:
        add(n, kind, s)
    return out
