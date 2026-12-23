"""Builds the two walk-through garages, bakes their light and renders their reflection maps.

blender -b --factory-startup --python blender/garage.py -- <night|warehouse> <job> [--draft]
jobs: export | wall | struct | props | ceiling | light | tile | env | preview     (export first; the rest can run side by side)

A garage is a hall section three parking bays wide that the app repeats endlessly along X. Vehicles stand at (bay, 0) and
the camera looks from -Y. The floor is a picture of one bay ("tile") times the light of the whole section ("light").
"""
import bmesh, bpy, math, os, random, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:]
STYLE, JOB, DRAFT = args[0], args[1], "--draft" in args
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, TMP = os.path.join(ROOT, "app", "public", STYLE), os.path.join(ROOT, "blender", "out")
os.makedirs(OUT, exist_ok=True)
os.makedirs(TMP, exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "blender"))
import wheels
from meshkit import to_object
random.seed(4)

NIGHT = STYLE == "night"
PITCH, YAW = 6.4, 0.72                                           # metres between bays, parking angle; must match app/src/garage.ts
M = PITCH * 3
FRONT = -10.0                                                    # where the visible floor ends, behind the camera
WALL, H = (5.4, 4.7) if NIGHT else (9.0, 5.6)
BAYS = (-PITCH, 0.0, PITCH)
EDGES = (-1.5 * PITCH, -0.5 * PITCH, 0.5 * PITCH)                # between the bays; the fourth belongs to the next section

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == "OPTIX"
scene.cycles.device = "GPU"
scene.cycles.samples = 48 if DRAFT else 256
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 7
scene.view_settings.view_transform = "Standard"


# --- materials --------------------------------------------------------------------------------

def mat(name, color, rough=0.7, noise=0.0, scale=6.0, emit=0.0, stripes=None, stretch=(1, 1, 1)):
    """stripes: (second colour, width in metres) for diagonal hazard bands."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*color, 1), rough
    if emit:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), emit
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    src = None
    if stripes:
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation, dot.inputs[1].default_value = "DOT_PRODUCT", (0.7 / stripes[1], 0.35 / stripes[1], 0.7 / stripes[1])
        nt.links.new(geo.outputs["Position"], dot.inputs[0])
        half = nt.nodes.new("ShaderNodeMath")
        half.operation, half.inputs[1].default_value = "PINGPONG", 1.0
        nt.links.new(dot.outputs["Value"], half.inputs[0])
        cut = nt.nodes.new("ShaderNodeMath")
        cut.operation, cut.inputs[1].default_value = "GREATER_THAN", 0.5
        nt.links.new(half.outputs[0], cut.inputs[0])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.inputs[6].default_value, mix.inputs[7].default_value = "RGBA", (*color, 1), (*stripes[0], 1)
        nt.links.new(cut.outputs[0], mix.inputs[0])
        src = mix.outputs[2]
        nt.links.new(src, b.inputs["Base Color"])
    if noise:
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value, nz.inputs["Roughness"].default_value = scale, 10, 0.68
        nt.links.new(geo.outputs["Position"], mp.inputs[0])
        nt.links.new(mp.outputs[0], nz.inputs["Vector"])
        r = nt.nodes.new("ShaderNodeMapRange")
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = 0.3, 0.7
        r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = 1 - noise, 1 + noise
        nt.links.new(nz.outputs[0], r.inputs["Value"])
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation, mul.inputs[0].default_value = "SCALE", color
        if src:
            nt.links.new(src, mul.inputs[0])
        nt.links.new(r.outputs[0], mul.inputs["Scale"])
        nt.links.new(mul.outputs[0], b.inputs["Base Color"])
    return m


def age(m, grime=0.6, dust=0.5, chips=0.0, scuffs=0.25, metal=0.0, under=(0.17, 0.16, 0.15), bump=0.0, vary=0.0, bricks=False):
    """Years of use on top of a plain material: dirt in the corners and running down, dust on top, scuffs, and paint chipped off the edges."""
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def node(kind, inputs=(), **attrs):
        n = nt.nodes.new("ShaderNode" + kind)
        for k, v in attrs.items():
            setattr(n, k, v)
        for k, v in dict(inputs).items():
            if isinstance(v, bpy.types.NodeSocket):
                nt.links.new(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v
        return n
    math_ = lambda op, a, b=0.0: node("Math", {0: a, 1: b}, operation=op).outputs[0]
    ramp = lambda v, lo, hi, a=0.0, z=1.0: node("MapRange", {"Value": v, "From Min": lo, "From Max": hi, "To Min": a, "To Max": z}).outputs[0]
    blend = lambda k, a, z: node("Mix", {0: k, 6: a, 7: z}, data_type="RGBA").outputs[2]
    geo = node("NewGeometry")
    at_ = node("SeparateXYZ", {0: geo.outputs["Position"]}).outputs
    turn = math_("MULTIPLY", at_[0], 2 * math.pi / M)            # wound round a circle, so the pattern meets itself at the section's joints
    ring_ = [math_("MULTIPLY", math_(op, turn), M / 2 / math.pi) for op in ("SINE", "COSINE")]

    def noise(scale, sx=1.0, sy=1.0, sz=1.0, detail=6):
        v = node("CombineXYZ", {0: math_("MULTIPLY", ring_[0], sx), 1: math_("MULTIPLY", ring_[1], sx), 2: math_("MULTIPLY", at_[2], sz)}).outputs[0]
        return node("TexNoise", {"Vector": v, "W": math_("MULTIPLY", at_[1], sy), "Scale": scale, "Detail": detail, "Roughness": 0.65}, noise_dimensions="4D").outputs[0]
    col = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].links else tuple(b.inputs["Base Color"].default_value)
    rough, metallic, normal = b.inputs["Roughness"].default_value, metal, None
    if vary:                                                     # no two boxes alike
        col = node("HueSaturation", {"Hue": ramp(geo.outputs["Random Per Island"], 0, 1, 0.5 - vary * 0.06, 0.5 + vary * 0.06),
                                     "Value": ramp(geo.outputs["Random Per Island"], 0, 1, 1 - vary, 1 + vary), "Color": col}).outputs[0]
    if bricks:                                                   # painted blocks
        wall = node("TexBrick", {"Vector": node("CombineXYZ", {0: at_[0], 1: at_[2]}).outputs[0], "Scale": 1.0, "Brick Width": 0.4, "Row Height": 0.2,
                                 "Mortar Size": 0.008, "Mortar Smooth": 0.4, "Color1": (1, 1, 1, 1), "Color2": (0.80, 0.80, 0.80, 1), "Mortar": (0.42, 0.42, 0.42, 1)})
        col = node("Mix", {0: 1.0, 6: col, 7: wall.outputs[0]}, data_type="RGBA", blend_type="MULTIPLY").outputs[2]
        normal = node("Bump", {"Strength": 0.8, "Distance": 0.012, "Height": math_("SUBTRACT", 1.0, wall.outputs[1])}).outputs[0]
    if bump:
        extra = {"Normal": normal} if normal else {}
        normal = node("Bump", {"Strength": 0.6, "Distance": bump, "Height": noise(14), **extra}).outputs[0]
    if scuffs:                                                   # fine scratches along two directions, and duller patches
        lines = math_("MAXIMUM", ramp(noise(9, 1, 1, 14, 3), 0.63, 0.70), ramp(noise(9, 12, 12, 0.8, 3), 0.65, 0.72))
        k = math_("MULTIPLY", math_("MULTIPLY", lines, ramp(noise(2.3), 0.42, 0.60)), scuffs)
        col = blend(k, col, (0.42, 0.40, 0.38, 1))
        rough = math_("ADD", ramp(noise(3.5), 0.35, 0.65, rough - 0.10, rough + 0.16), math_("MULTIPLY", k, 0.3))
    if grime:
        hollow = math_("SUBTRACT", 1.0, node("AmbientOcclusion", {"Distance": 0.16}, samples=8).outputs[1])
        runs = ramp(noise(5, 1, 1, 0.10), 0.52, 0.74, 0.0, 0.55)
        spots = ramp(noise(3.1), 0.54, 0.72, 0.0, 0.5)
        low = ramp(at_[2], 0.0, 0.30, 0.45, 0.0)
        k = math_("ADD", math_("MULTIPLY", hollow, 1.3), math_("ADD", math_("ADD", runs, spots), math_("MULTIPLY", low, ramp(noise(7), 0.35, 0.65))))
        k = math_("MINIMUM", math_("MULTIPLY", k, grime), 0.88)
        col = blend(k, col, (0.020, 0.016, 0.012, 1))
        rough = math_("ADD", rough, math_("MULTIPLY", k, 0.35))
    if chips:
        edge = node("VectorMath", {0: node("Bevel", {"Radius": 0.016}, samples=8).outputs[0], 1: geo.outputs["Normal"]}, operation="DOT_PRODUCT").outputs["Value"]
        k = math_("MAXIMUM", math_("MULTIPLY", ramp(edge, 0.998, 0.93), ramp(noise(11), 0.60 - 0.22 * chips, 0.64 - 0.20 * chips)),
                  ramp(noise(6.5, detail=10), 0.735 - 0.05 * chips, 0.75 - 0.05 * chips))
        col = blend(k, col, blend(ramp(noise(16), 0.42, 0.60), (*under, 1), (0.115, 0.045, 0.018, 1)))
        metallic, rough = math_("MAXIMUM", math_("MULTIPLY", k, 0.7), metal), math_("ADD", rough, math_("MULTIPLY", k, 0.15))
    if dust:
        up = ramp(node("SeparateXYZ", {0: geo.outputs["Normal"]}).outputs[2], 0.55, 0.95)
        k = math_("MULTIPLY", math_("MULTIPLY", up, ramp(noise(4), 0.30, 0.65, 0.35, 1.0)), dust)
        col = blend(k, col, (0.23, 0.205, 0.175, 1))
        rough = math_("ADD", rough, math_("MULTIPLY", k, 0.4))
    for name, v in (("Base Color", col), ("Roughness", rough), ("Metallic", metallic), ("Normal", normal)):
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, b.inputs[name])
        elif v is not None:
            b.inputs[name].default_value = v


STEEL = mat("steel", (0.20, 0.21, 0.22), 0.5, 0.18, 4)
DARK = mat("darksteel", (0.045, 0.047, 0.051), 0.5, 0.25, 5)
BLACK = mat("black", (0.016, 0.016, 0.017), 0.6)
WHITE = mat("white", (0.66, 0.67, 0.68), 0.5, 0.05, 2)
RED = mat("red", (0.44, 0.020, 0.016), 0.35, 0.06, 3)
YELLOW = mat("yellow", (0.62, 0.36, 0.012), 0.45, 0.10, 5)
HAZARD = mat("hazard", (0.66, 0.40, 0.010), 0.5, 0.10, 8, stripes=((0.014, 0.014, 0.014), 0.16))
RUBBER = mat("rubber", (0.022, 0.022, 0.023), 0.8, 0.2, 20)
ALLOY = mat("alloy", (0.46, 0.47, 0.48), 0.35)
BLUE = mat("blue", (0.020, 0.085, 0.26), 0.4, 0.06, 4)
WOOD = mat("wood", (0.30, 0.19, 0.10), 0.7, 0.25, 9, stretch=(0.3, 1, 4))
CARD = mat("cardboard", (0.36, 0.24, 0.13), 0.85, 0.10, 6)
CLOTH = [mat(f"cloth{i}", c, 0.95, 0.08, 7) for i, c in enumerate(((0.10, 0.11, 0.13), (0.24, 0.24, 0.23), (0.17, 0.020, 0.018)))]
CLAD = mat("cladding", (0.055, 0.057, 0.062) if NIGHT else (0.030, 0.030, 0.032), 0.7, 0.18, 1.4, stretch=(1, 1, 0.3))
BRICK = mat("wallred", (0.28, 0.016, 0.014), 0.7, 0.14, 2.2)
LABEL = mat("label", (0.58, 0.57, 0.53), 0.6)
TAPE = mat("tape", (0.50, 0.37, 0.20), 0.35)
CONE = mat("cone", (0.60, 0.10, 0.012), 0.5)
for m in (STEEL, DARK):
    age(m, 0.25 if NIGHT else 0.55, 0.55, 0.5)                   # the night garage is kept cleaner
for m in (RED, BLUE):
    age(m, 0.5, 0.5, 0.8, 0.35)
age(YELLOW, 0.6, 0.5, 0.7, 0.35)
age(HAZARD, 0.6, 0.4, 0.8, 0.5)
age(BLACK, 0.2, 0.45, 0.35, 0.10)
age(WHITE, 0.16 if NIGHT else 0.55, 0.3, 0.2, 0.15)
age(ALLOY, 0.5, 0.3, 0.0, 0.3, metal=1.0)
age(RUBBER, 0.2, 0.5, 0.0, 0.10, bump=0.002)
age(WOOD, 0.6, 0.35, 0.0, 0.3, bump=0.004)
age(CARD, 0.45, 0.30, 0.0, 0.10, bump=0.003, vary=0.28)
age(LABEL, 0.35, 0.0, 0.0, 0.1, vary=0.15)
age(TAPE, 0.3, 0.2, 0.0, 0.1)
age(CONE, 0.6, 0.4, 0.0, 0.4)
age(CLAD, 0.2 if NIGHT else 0.5, 0.0, 0.2, 0.2)
age(BRICK, 0.32, 0.0, 0.25, 0.15, bricks=True)
for m in CLOTH:
    age(m, 0.14, 0.40, 0.0, 0.0, bump=0.012)
CEIL = mat("ceiling", (0.030, 0.031, 0.034), 0.9, 0.15, 2)
FLOOR = mat("floor", (0.016, 0.016, 0.017) if NIGHT else (0.10, 0.10, 0.102), 0.35)
groups = {k: [] for k in ("wall", "struct", "props", "ceiling", "floor", "lights_white", "lights_cool", "lights_warm", "glow", "hidden")}


# --- shapes -----------------------------------------------------------------------------------

def done(group, m):
    ob = bpy.context.object
    ob.data.materials.clear()
    ob.data.materials.append(m)
    groups[group].append(ob)
    return ob


def box(group, m, c, s, rot=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()                                             # not the operator, which gets slower with every object there is
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=s, verts=bm.verts)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, profile=0.5, affect="EDGES")
    me = bpy.data.meshes.new("box")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("box", me)
    ob.location, ob.rotation_euler = c, rot
    scene.collection.objects.link(ob)
    me.materials.append(m)
    groups[group].append(ob)
    return ob


def rod(group, m, a, b, r, sides=12, dome=0.0):
    """A round bar from a to b, its ends rounded off by dome metres."""
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    ln = np.linalg.norm(d)
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=r, depth=ln, location=(a + b) / 2,
                                        rotation=(0, math.acos(d[2] / ln), math.atan2(d[1], d[0])))
    if dome:                                                     # not spheres: smart_project tears those apart
        md = bpy.context.object.modifiers.new("b", "BEVEL")
        md.width, md.segments, md.limit_method = dome, 4, "ANGLE"
        bpy.ops.object.modifier_apply(modifier="b")
    bpy.ops.object.shade_smooth_by_angle(angle=0.9)
    return done(group, m)


def ring(group, m, c, major, minor, rot=(0, 0, 0), seg=28, thick=8):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=seg, minor_segments=thick, location=c, rotation=rot)
    bpy.ops.object.shade_smooth()
    return done(group, m)


def bar(group, m, a, b, w, d):
    """A square bar from a to b."""
    a, b = np.array(a, float), np.array(b, float)
    v = b - a
    return box(group, m, (a + b) / 2, (np.linalg.norm(v), d, w), (0, -math.atan2(v[2], math.hypot(v[0], v[1])), math.atan2(v[1], v[0])))


def words(group, m, text, c, size, rot=(math.pi / 2, 0, 0)):
    cu = bpy.data.curves.new(text, "FONT")
    cu.body, cu.size, cu.extrude, cu.align_x, cu.align_y = text, size, 0.004, "CENTER", "CENTER"
    cu.font = bpy.data.fonts.load(r"C:\Windows\Fonts\bahnschrift.ttf")
    ob = bpy.data.objects.new(text, cu)
    scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = c, rot
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target="MESH")
    return done(group, m)


def shape(group, m, P, F, smooth=True):
    me = bpy.data.meshes.new("shape")
    me.from_pydata([tuple(p) for p in P], [], [tuple(f) for f in F])
    ob = bpy.data.objects.new("shape", me)
    scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    ob.data.materials.append(m)
    groups[group].append(ob)
    return ob


# --- workshop furniture ------------------------------------------------------------------------

def at(x, y, turn):
    """Local coordinates of a prop that stands at (x, y), turned about the vertical."""
    c, s = math.cos(turn), math.sin(turn)
    return lambda a, b, z: (x + a * c - b * s, y + a * s + b * c, z)


def can(x, y, z, m, r=0.045, h=0.17):
    """A spray can or bottle with a label and a cap."""
    rod("props", m, (x, y, z), (x, y, z + h), r, 14, r * 0.3)
    rod("props", LABEL, (x, y, z + h * 0.25), (x, y, z + h * 0.62), r + 0.0015, 14)
    rod("props", BLACK, (x, y, z + h), (x, y, z + h + 0.035), r * 0.55, 10)


def carton(c, s, r, m):
    """A box from the stores: taped, labelled if it is cardboard, with a lid if it is a plastic bin."""
    box("props", m, c, s, r, 0.006)
    p = at(c[0], c[1], r[2])
    if m is CARD:
        box("props", TAPE, p(0, 0, c[2]), (0.05, s[1] + 0.004, s[2] + 0.004), r)
        box("props", LABEL, p(s[0] * 0.27, -s[1] / 2, c[2] - s[2] * 0.12), (s[0] * 0.30, 0.006, s[2] * 0.30), r)
        box("props", BLACK, p(s[0] * 0.27, -s[1] / 2 - 0.002, c[2] - s[2] * 0.08), (s[0] * 0.22, 0.006, s[2] * 0.05), r)
    else:
        box("props", m, p(0, 0, c[2] + s[2] / 2 - 0.02), (s[0] + 0.02, s[1] + 0.02, 0.035), r, 0.006)
        box("props", LABEL, p(0, -s[1] / 2, c[2]), (s[0] * 0.40, 0.008, s[2] * 0.24), r)
        for a in (-0.42, 0.42):
            box("props", m, p(a * s[0], -s[1] / 2, c[2] - 0.02), (0.018, 0.014, s[2] - 0.05), r)


def chest(x, y, turn=0.0, body=RED, w=1.25, top=True):
    p, r = at(x, y, turn), (0, 0, turn)
    box("props", body, p(0, 0, 0.52), (w, 0.50, 0.76), r, 0.015)
    box("props", BLACK, p(0, 0, 0.92), (w + 0.04, 0.54, 0.04), r, 0.008)
    for i in range(5):
        h = (0.20, 0.17, 0.14, 0.12, 0.09)[i]
        z = 0.16 + sum((0.20, 0.17, 0.14, 0.12, 0.09)[:i]) + h / 2
        for c in (-w / 4, w / 4):
            box("props", body, p(c, -0.256, z), (w / 2 - 0.03, 0.02, h - 0.016), r, 0.004)
            box("props", ALLOY, p(c, -0.275, z + h / 2 - 0.022), (w / 2 - 0.08, 0.02, 0.012), r)
    for a in (-w / 2 + 0.12, w / 2 - 0.12):
        for b in (-0.16, 0.16):
            rod("props", RUBBER, p(a, b - 0.02, 0.06), p(a, b + 0.02, 0.06), 0.06, 14)
    if top:
        box("props", body, p(0, 0.03, 1.12), (w - 0.10, 0.40, 0.34), r, 0.012)
        for i in range(3):
            box("props", BLACK, p(0, -0.176, 1.02 + i * 0.10), (w - 0.16, 0.012, 0.085), r, 0.003)
            box("props", ALLOY, p(0, -0.188, 1.05 + i * 0.10), (w - 0.24, 0.014, 0.010), r)
        box("props", LABEL, p(w / 2 - 0.22, -0.189, 1.245), (0.16, 0.012, 0.05), r)
        can(*p(-w / 2 + 0.22, 0.02, 0)[:2], 1.29, BLUE); can(*p(-w / 2 + 0.34, 0.06, 0)[:2], 1.29, ALLOY, 0.038, 0.24); can(*p(-w / 2 + 0.44, 0.0, 0)[:2], 1.29, RED, 0.034, 0.20)
        box("props", CLOTH[2], p(w / 2 - 0.36, 0.0, 1.302), (0.30, 0.24, 0.026), (0.03, 0.02, turn + 0.4), 0.011)
    for s in (-1, 1):                                            # push handles, corner guards
        rod("props", ALLOY, p(s * (w / 2 + 0.05), -0.16, 0.78), p(s * (w / 2 + 0.05), 0.16, 0.78), 0.012, 10)
        for q in (-0.16, 0.16):
            rod("props", ALLOY, p(s * w / 2, q, 0.78), p(s * (w / 2 + 0.05), q, 0.78), 0.009, 8)
        box("props", BLACK, p(s * (w / 2 - 0.02), -0.25, 0.165), (0.06, 0.05, 0.07), r, 0.006)


ROWS = (("sport", None), ("sport", (0.50, 0.03, 0.02)), ("road", None), ("road", (0.55, 0.42, 0.03)), ("truck", None))


def tread_picture():
    """One full turn of each tyre, laid flat: its colour, and its height in the fourth channel. The tread is the one on the vehicles."""
    w, h = 2048, 256
    u, v = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    across, side = (v - 0.5) / 0.3 * 0.97, np.clip((np.abs(v - 0.5) - 0.3) / 0.2, 0, 1)
    rows = []
    for style, stripe in ROWS:
        pitches, _, blocks = wheels.TREAD[style]
        top = np.zeros((h, w))
        for x0, x1, gap, phase, slant in blocks:
            f = u * pitches - phase - slant * ((across - x0) / (x1 - x0) - 0.5) * (1 if x0 >= 0 else -1)
            top = np.maximum(top, (across > x0) & (across < x1) & (f % 1 < 1 - gap))
        ribs = 0.72 + 0.28 * ((side * 9) % 1 < 0.6) * ((side < 0.30) | (side > 0.72))
        letters = (np.abs(side - 0.51) < 0.09) & ((u * 88) % 1 < 0.62) & (np.sin(u * 4 * np.pi) > 0.25)
        height = np.where(side > 0, np.maximum(ribs, letters), top)
        c = np.where(side > 0, 0.050 + 0.040 * letters, 0.007 + 0.075 * top)[..., None] * (1.0, 0.98, 0.95)
        if stripe:                                               # new stock: lines on the tread and the maker's sticker
            for a in (-0.42, -0.36, 0.30):
                c[(np.abs(across - a) < 0.022) & (top > 0)] = stripe
            tag = (np.abs(across) < 0.55) & ((u * 2) % 1 < 0.13)
            c[tag] = (0.56, 0.56, 0.54)
            c[tag & (across > 0.18)] = stripe
            c[tag & (np.abs(across + 0.15) < 0.17) & ((u * 230) % 1 < 0.45)] = 0.03
            height[tag] = 1
        rows.append(np.dstack([c, height]))
    return np.concatenate(rows).astype(np.float32)


def tyre_material():
    P = tread_picture()
    m = mat("tyre", (0.03, 0.03, 0.03), 0.62)
    nt = m.node_tree
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "tread"
    out = []
    for name, a in (("colour", P[..., :3]), ("height", np.repeat(P[..., 3:], 3, 2))):
        img = bpy.data.images.new("tyre-" + name, a.shape[1], a.shape[0], float_buffer=True)
        img.colorspace_settings.name = "Non-Color"               # values are linear already
        img.pixels.foreach_set(np.dstack([a, np.ones(a.shape[:2], np.float32)]).ravel())
        img.file_format = "OPEN_EXR"
        img.pack()
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img
        nt.links.new(uv.outputs[0], n.inputs[0])
        out.append(n.outputs[0])
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    nt.links.new(out[0], b.inputs["Base Color"])
    age(m, 0.12, 0.40, 0.0, 0.10)
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 1.0, 0.008
    nt.links.new(out[1], bp.inputs["Height"])
    nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m


TYRE = tyre_material()


def tyre(c, rot, r=0.325, wide=0.215, rim=0.215, row=None, seg=30):
    """A tyre with its axle along local X. Its tread is a picture, so it costs no more than a plain ring."""
    row = random.randrange(len(ROWS)) if row is None else row
    h, side = wide / 2, r - 0.02 - rim
    half = [(0.0, r), (0.55 * h, r - 0.001), (0.85 * h, r - 0.006), (0.97 * h, r - 0.02), (h, r - 0.02 - side * 0.35), (0.98 * h, r - 0.02 - side * 0.65), (0.92 * h, rim + side * 0.10), (0.78 * h, rim)]
    outer = [(-x, q) for x, q in half[:0:-1]] + half
    v = [0.5 + 0.3 * x / (0.97 * h) if q >= r - 0.0201 else 0.5 + math.copysign(0.3 + 0.2 * (r - 0.02 - q) / side, x) for x, q in outer]
    loop = outer + [(0.80 * h, rim + 0.045), (0.72 * h, r - 0.03), (-0.72 * h, r - 0.03), (-0.80 * h, rim + 0.045)]          # and the inside
    v += [0.86] * 4
    n, spin = len(loop), random.random()
    P = [(x, q * math.cos(a), q * math.sin(a)) for a in np.arange(seg) * 2 * math.pi / seg for x, q in loop]
    F = [((i + 1) % seg * n + j, (i + 1) % seg * n + (j + 1) % n, i * n + (j + 1) % n, i * n + j) for i in range(seg) for j in range(n)]
    ob = shape("props", TYRE, P, F)
    uv = ob.data.uv_layers.new(name="tread")
    for i in range(seg):
        for j in range(n):
            k, w = (j + 1) % n, [v[j], v[(j + 1) % n]]
            for l, (a, b) in enumerate(((i + 1, w[0]), (i + 1, w[1]), (i, w[1]), (i, w[0]))):
                uv.data[(i * n + j) * 4 + l].uv = (a / seg + spin, (row + min(max(b, 0.004), 0.996)) / len(ROWS))
    ob.location, ob.rotation_euler = c, rot
    return ob


def tyres(x, y, count, r=0.325):
    for i in range(count):
        a, b = random.uniform(-0.02, 0.02), random.uniform(-0.02, 0.02)
        tyre((x + a, y + b, 0.11 + i * 0.216), (random.uniform(-0.01, 0.01), math.pi / 2, random.random()), r)


def wheel(x, y, turn, lean, style, z=None):
    """An alloy wheel with its tyre on, facing the camera at turn 0 and leaning back."""
    rot = (0, lean, turn - math.pi / 2)
    c = (x, y, 0.325 * math.cos(lean) + 0.1075 * abs(math.sin(lean)) if z is None else z)
    tyre(c, rot, row=0)
    for part, m in zip(wheels.alloy(0.222, style, 5), (ALLOY, DARK, BLACK)):
        ob = to_object("alloy", part, m)
        if ob.name not in scene.collection.all_objects:
            scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        if ob.data.has_custom_normals:                           # joining would hand every turned prop its unturned normals
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        bpy.ops.object.shade_smooth_by_angle(angle=0.6)
        if m is ALLOY:
            md = ob.modifiers.new("d", "DECIMATE")
            md.ratio = 0.35
            bpy.ops.object.modifier_apply(modifier="d")
        ob.location, ob.rotation_euler = c, rot
        groups["props"].append(ob)


def stand(x, y, turn=0.0):
    p = at(x, y, turn)
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        bar("props", RED, p(a * 0.11, b * 0.11, 0.0), p(a * 0.03, b * 0.03, 0.26), 0.022, 0.022)
    box("props", RED, p(0, 0, 0.27), (0.08, 0.08, 0.05), (0, 0, turn), 0.004)
    rod("props", ALLOY, p(0, 0, 0.25), p(0, 0, 0.42), 0.018)
    box("props", ALLOY, p(0, 0, 0.43), (0.10, 0.05, 0.02), (0, 0, turn))


def jack(x, y, turn=0.0):
    p, r = at(x, y, turn), (0, 0, turn)
    for s in (-0.12, 0.12):
        box("props", RED, p(0, s, 0.11), (0.66, 0.018, 0.12), r, 0.005)
    box("props", RED, p(-0.20, 0, 0.13), (0.24, 0.22, 0.08), r, 0.01)
    bar("props", ALLOY, p(-0.12, 0, 0.14), p(0.27, 0, 0.21), 0.05, 0.10)
    rod("props", BLACK, p(0.27, 0, 0.21), p(0.27, 0, 0.24), 0.055, 16)
    bar("props", ALLOY, p(-0.27, 0, 0.18), p(-0.70, 0, 0.92), 0.028, 0.028)
    rod("props", BLACK, p(-0.70, -0.10, 0.92), p(-0.70, 0.10, 0.92), 0.018)
    for a, s in ((0.28, 0.15), (0.28, -0.15), (-0.28, 0.15), (-0.28, -0.15)):
        rod("props", ALLOY, p(a, s - 0.018, 0.055), p(a, s + 0.018, 0.055), 0.055, 16)


def tank(x, y, turn=0.0):
    p, r = at(x, y, turn), (0, 0, turn)
    rod("props", RED, p(-0.52, 0, 0.42), p(0.52, 0, 0.42), 0.22, 24, 0.11)
    for s in (-1, 1):
        rod("props", RUBBER, p(s * 0.38 - 0.03, -0.24, 0.10), p(s * 0.38 + 0.03, -0.24, 0.10), 0.10, 16)
        bar("props", BLACK, p(s * 0.38, -0.20, 0.10), p(s * 0.38, -0.05, 0.30), 0.03, 0.03)
        bar("props", BLACK, p(s * 0.38, 0.20, 0.0), p(s * 0.38, 0.05, 0.28), 0.03, 0.03)
    box("props", LABEL, p(0.10, -0.222, 0.42), (0.26, 0.008, 0.09), r)
    box("props", BLACK, p(-0.12, 0, 0.72), (0.40, 0.24, 0.16), r, 0.02)
    rod("props", DARK, p(0.24, -0.02, 0.62), p(0.24, -0.02, 0.86), 0.09, 18)
    rod("props", ALLOY, p(0.05, 0, 0.64), p(0.05, 0, 0.74), 0.02)


def crate(x, y, z, turn=0.0, m=YELLOW, s=(0.62, 0.42, 0.34)):
    p, r = at(x, y, turn), (0, 0, turn)
    box("props", m, p(0, 0, z + s[2] / 2), s, r, 0.015)
    for k in (0.28, 0.72):
        box("props", m, p(0, 0, z + s[2] * k), (s[0] + 0.02, s[1] + 0.02, 0.025), r, 0.005)
    box("props", BLACK, p(0, -s[1] / 2 - 0.006, z + s[2] * 0.52), (0.16, 0.02, 0.04), r)
    for a in (-0.32, 0.32):                                      # catches, and ribs down the front
        box("props", ALLOY, p(a * s[0], -s[1] / 2 - 0.014, z + s[2] * 0.72), (0.04, 0.012, 0.07), r, 0.003)
    for a in (-0.44, -0.20, 0.20, 0.44):
        box("props", m, p(a * s[0], -s[1] / 2 - 0.003, z + s[2] * 0.42), (0.022, 0.014, s[2] * 0.72), r, 0.004)
    box("props", LABEL, p(0, -s[1] / 2 - 0.004, z + s[2] * 0.38), (0.13, 0.008, 0.045), r)


def case(x, y, turn=0.0):
    """A flight case on castors."""
    p, r = at(x, y, turn), (0, 0, turn)
    box("props", BLACK, p(0, 0, 0.50), (0.90, 0.56, 0.74), r, 0.004)
    for a in (-0.45, 0.45):
        for b in (-0.28, 0.28):
            box("props", ALLOY, p(a, b, 0.50), (0.035, 0.035, 0.75), r, 0.004)
            rod("props", RUBBER, p(a * 0.85, b * 0.8 - 0.02, 0.06), p(a * 0.85, b * 0.8 + 0.02, 0.06), 0.06, 12)
    for z in (0.13, 0.64, 0.87):
        for b in (-0.28, 0.28):
            box("props", ALLOY, p(0, b, z), (0.90, 0.030, 0.025), r)
    for a in (-0.25, 0.25):
        box("props", ALLOY, p(a, -0.29, 0.64), (0.09, 0.015, 0.10), r, 0.003)


def shelf(x, y, turn=0.0, w=2.3, z0=0.0, fill="tyres"):
    p, r = at(x, y, turn), (0, 0, turn)
    for a in (-w / 2, w / 2):
        for b in (-0.27, 0.27):
            box("props", BLUE, p(a, b, z0 + 1.0), (0.05, 0.05, 2.0), r)
            if b < 0:                                            # slots for the beams
                for i in range(19):
                    box("props", BLACK, p(a, b - 0.026, z0 + 0.1 + i * 0.1), (0.018, 0.002, 0.045), r)
    for k, z in enumerate((0.12, 0.82, 1.52)):
        for b in (-0.27, 0.27):
            box("props", YELLOW, p(0, b, z0 + z), (w, 0.035, 0.09), r)
            for a in (-w / 2 + 0.05, w / 2 - 0.05):
                box("props", STEEL, p(a, b * 1.09, z0 + z), (0.05, 0.02, 0.13), r, 0.003)
        box("props", WOOD, p(0, 0, z0 + z + 0.05), (w, 0.52, 0.02), r)
        u = -w / 2 + 0.16
        while u < w / 2 - 0.16:
            if fill == "tyres" and k < 2:
                c = p(u, 0, z0 + z + 0.06 + 0.31)
                tyre(c, (random.random() * 6, 0, turn + random.uniform(-0.05, 0.05)), 0.31, 0.198, 0.205, seg=20)
                u += 0.207
            else:
                s = random.uniform(0.26, 0.42)
                h = random.uniform(0.20, 0.40)
                carton(p(u + s / 2 - 0.12, random.uniform(-0.05, 0.05), z0 + z + 0.06 + h / 2), (s - 0.03, 0.38, h), (0, 0, turn + random.uniform(-0.06, 0.06)), random.choice((CARD, CARD, CARD, BLACK, RED, BLUE)))
                u += s


def cone(x, y):
    box("props", BLACK, (x, y, 0.015), (0.34, 0.34, 0.03), bevel=0.01)
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=0.12, radius2=0.025, depth=0.46, location=(x, y, 0.26))
    bpy.ops.object.shade_smooth()
    done("props", CONE)
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=0.088, radius2=0.068, depth=0.10, location=(x, y, 0.32))
    bpy.ops.object.shade_smooth()
    done("props", WHITE)


def bench(x, y, turn=0.0, w=2.2):
    p, r = at(x, y, turn), (0, 0, turn)
    box("props", WOOD, p(0, 0, 0.90), (w, 0.66, 0.05), r, 0.006)
    for a in (-w / 2 + 0.06, w / 2 - 0.06):
        for b in (-0.27, 0.27):
            box("props", DARK, p(a, b, 0.44), (0.06, 0.06, 0.88), r)
    box("props", DARK, p(0, 0, 0.22), (w - 0.1, 0.56, 0.03), r)
    box("props", BLUE, p(-0.55, -0.10, 1.02), (0.14, 0.30, 0.14), r, 0.02)
    box("props", ALLOY, p(-0.55, -0.27, 1.05), (0.20, 0.06, 0.12), r, 0.01)
    crate(*p(0.55, 0.02, 0)[:2], 0.925, turn, RED, (0.46, 0.24, 0.20))
    crate(*p(0.10, 0.10, 0)[:2], 0.925, turn, BLACK, (0.30, 0.22, 0.24))
    crate(*p(-0.4, 0, 0)[:2], 0.235, turn, YELLOW, (0.60, 0.42, 0.32))
    carton(p(0.45, 0, 0.415), (0.50, 0.42, 0.36), r, CARD)
    rod("props", ALLOY, p(-0.66, -0.36, 1.02), p(-0.44, -0.36, 1.02), 0.009, 8)                # the vice's bar and screw
    rod("props", ALLOY, p(-0.55, -0.36, 1.02), p(-0.55, -0.20, 1.02), 0.016, 10)
    for i, m in enumerate((RED, ALLOY, BLUE, BLACK)):
        can(*p(0.86 + 0.02 * (i % 2), 0.20 - i * 0.11, 0)[:2], 0.925, m, 0.040, 0.15 + 0.03 * (i % 3))
    box("props", DARK, p(0, 0.31, 1.42), (w, 0.03, 0.80), r, 0.004)                            # tools on a board
    for i in range(9):
        a, l = -w / 2 + 0.16 + i * 0.13, 0.36 - i * 0.026
        bar("props", ALLOY, p(a, 0.285, 1.72 - l), p(a, 0.285, 1.72), 0.012, 0.022)
        for z in (1.72, 1.72 - l):
            ring("props", ALLOY, p(a, 0.285, z), 0.018, 0.007, (math.pi / 2, 0, turn), 12, 5)
    for i, m in enumerate((RED, YELLOW, RED, BLUE)):                                            # screwdrivers and a hammer
        a = 0.36 + i * 0.12
        rod("props", m, p(a, 0.28, 1.62), p(a, 0.28, 1.73), 0.017, 10, 0.004)
        rod("props", ALLOY, p(a, 0.28, 1.44), p(a, 0.28, 1.62), 0.005, 6)
    rod("props", WOOD, p(0.90, 0.28, 1.36), p(0.90, 0.28, 1.70), 0.014, 10)
    box("props", DARK, p(0.90, 0.27, 1.70), (0.15, 0.04, 0.045), r, 0.008)


def drape():
    """A sheet dropped over the shape of a car. Simulated once and kept; delete blender/out/sheet.npz to drop it again."""
    kept = os.path.join(TMP, "sheet.npz")
    if os.path.exists(kept):
        s = np.load(kept)
        return s["P"], s["F"]
    n, k = 48, 24
    u = np.linspace(-1, 1, n)
    roof = np.interp(u, (-1, -0.95, -0.60, -0.36, -0.10, 0.36, 0.66, 0.95, 1), (0.40, 0.58, 0.70, 0.76, 1.0, 0.985, 0.74, 0.68, 0.45)) * 1.36
    half = 0.86 * (1 - 0.22 * np.abs(u) ** 6)
    P, F = [], []
    for i in range(n):
        for j in range(k):
            a = (j / (k - 1) * 2 - 1) * math.pi / 2
            s, c = math.sin(a), math.cos(a)
            z = roof[i] * abs(c) ** 0.40
            tuck = 1 - 0.20 * max(0.0, (z / 1.36 - 0.60) / 0.40)
            P.append((u[i] * 2.25, half[i] * tuck * math.copysign(abs(s) ** 0.45, s), max(0.0, z)))
    F = [(i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1) for i in range(n - 1) for j in range(k - 1)]
    F += [tuple(range(k)), tuple((n - 1) * k + j for j in range(k - 1, -1, -1))]
    made = [shape("hidden", CEIL, P, F)]
    for s in (-1, 1):                                            # mirrors poke at the sheet
        made.append(box("hidden", CEIL, (-0.55, s * 0.93, 0.95), (0.12, 0.22, 0.13), bevel=0.03))
    bpy.ops.mesh.primitive_plane_add(size=20)
    made.append(done("hidden", CEIL))
    for ob in made:
        bpy.context.view_layer.objects.active = ob
        ob.modifiers.new("c", "COLLISION")
        ob.collision.thickness_outer, ob.collision.cloth_friction = 0.012, 12
    nx, ny, lx, ly = 108, 74, 5.75, 3.9
    X, Y = np.meshgrid(np.linspace(-lx / 2, lx / 2, nx), np.linspace(-ly / 2, ly / 2, ny), indexing="ij")
    X, Y = X * (1 - 0.13 * (2 * Y / ly) ** 4), Y * (1 - 0.13 * (2 * X / lx) ** 4)          # rounded corners, so they do not trail on the floor
    lift = 1.42 + 0.012 * np.sin(X * 5.1 + Y * 3) * np.cos(Y * 6.3)
    S = np.stack([X * math.cos(0.03) - Y * math.sin(0.03), X * math.sin(0.03) + Y * math.cos(0.03), lift], 2).reshape(-1, 3)
    Q = [(i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1) for i in range(nx - 1) for j in range(ny - 1)]
    sheet = shape("hidden", CEIL, S, Q)
    made.append(sheet)
    cloth = sheet.modifiers.new("cloth", "CLOTH")
    cs = cloth.settings
    cs.quality, cs.mass, cs.air_damping = 8, 0.35, 2.0
    cs.tension_stiffness = cs.compression_stiffness = 25
    cs.shear_stiffness, cs.bending_stiffness = 8, 0.6
    cloth.collision_settings.collision_quality, cloth.collision_settings.distance_min = 4, 0.010
    cloth.point_cache.frame_end = 90
    for f in range(1, 91):
        scene.frame_set(f)
    ev = sheet.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = bpy.data.meshes.new_from_object(ev)
    scene.frame_set(1)
    final = bpy.data.objects.new("sheet", me)
    scene.collection.objects.link(final)
    bpy.context.view_layer.objects.active = final
    for kind, name, values in (("SMOOTH", "s", {"iterations": 2, "factor": 0.4}), ("DECIMATE", "d", {"ratio": 0.22})):
        md = final.modifiers.new(name, kind)
        for a, v in values.items():
            setattr(md, a, v)
        bpy.ops.object.modifier_apply(modifier=name)
    me = final.data
    me.calc_loop_triangles()
    P, F = np.array([v.co for v in me.vertices]), np.array([q.vertices[:] for q in me.loop_triangles])
    print("DONE sheet", len(F), P.min(0).round(2), P.max(0).round(2))
    assert 1.2 < P[:, 2].max() < 1.6 and P[:, 2].min() > -0.05, "the sheet fell through"
    groups["hidden"].clear()
    for ob in (*made, final):
        bpy.data.objects.remove(ob)
    N = np.zeros_like(P)
    for q in range(3):
        np.add.at(N, F[:, q], np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]))
    P, F = np.concatenate([P, P - 0.004 * N / np.linalg.norm(N, axis=1, keepdims=True)]), np.concatenate([F, F[:, ::-1] + len(P)])       # and its inner side
    np.savez(kept, P=P, F=F)
    return P, F


def covered_car(x, y, turn, m, length=4.5, height=1.36, flip=1):
    """A car under a dust sheet."""
    global SHEET
    SHEET = SHEET or drape()
    P, F = SHEET
    ob = shape("props", m, P * (length / 4.5, flip, height / 1.36), F[:, ::flip])
    ob.location, ob.rotation_euler = (x, y, 0), (0, 0, turn)


SHEET = None


def fan(x, y, turn=0.0):
    p = at(x, y, turn)
    for r in (0.40, 0.30, 0.20, 0.10):
        for b in (-0.09, 0.09):
            ring("props", BLACK, p(0, b, 1.0), r, 0.006, (math.pi / 2, 0, turn), 32, 5)
    ring("props", YELLOW, p(0, 0, 1.0), 0.42, 0.035, (math.pi / 2, 0, turn), 36, 8)
    for i in range(12):
        a = i * math.pi / 6
        bar("props", BLACK, p(0.06 * math.cos(a), -0.10, 1.0 + 0.06 * math.sin(a)), p(0.41 * math.cos(a), -0.09, 1.0 + 0.41 * math.sin(a)), 0.006, 0.006)
    for i in range(3):
        a = i * 2 * math.pi / 3 + 0.4
        box("props", ALLOY, p(0.19 * math.cos(a), 0, 1.0 + 0.19 * math.sin(a)), (0.32, 0.03, 0.17), (0.5, -a, turn), 0.02)
    rod("props", DARK, p(0, -0.06, 1.0), p(0, 0.14, 1.0), 0.08, 18)
    rod("props", BLACK, p(0, 0.08, 0.03), p(0, 0.08, 0.62), 0.03)
    for a in (0.5, 2.6, 4.7):
        bar("props", BLACK, p(0, 0.08, 0.10), p(0.38 * math.cos(a), 0.08 + 0.38 * math.sin(a), 0.02), 0.03, 0.03)


def bottle(x, y):
    """Fire extinguisher on its stand."""
    rod("props", RED, (x, y, 0.06), (x, y, 0.56), 0.075, 18, 0.05)
    rod("props", LABEL, (x, y, 0.24), (x, y, 0.42), 0.0765, 18)
    rod("props", BLACK, (x, y, 0.55), (x, y, 0.64), 0.022)
    ring("props", RUBBER, (x + 0.07, y - 0.02, 0.50), 0.11, 0.011, (math.pi / 2, 0, 0.3), 20, 6)
    box("props", BLACK, (x + 0.05, y, 0.64), (0.14, 0.03, 0.03))


def lamp(group, c, s, rot=(0, 0, 0)):
    strength, color = {"lights_white": (13, (1.0, 0.985, 0.96)), "lights_cool": (9, (0.62, 0.90, 1.0)), "lights_warm": (16, (1.0, 0.90, 0.74))}[group]
    if group not in bpy.data.materials:
        mat(group, color, emit=strength)
    return box(group, bpy.data.materials[group], c, s, rot)


def halo(c, w, h):
    """A quad facing the camera that the app fills with soft light."""
    x, y, z = c
    shape("glow", BLACK, [(x - w / 2, y, z - h / 2), (x + w / 2, y, z - h / 2), (x + w / 2, y, z + h / 2), (x - w / 2, y, z + h / 2)], [(0, 1, 2, 3)], False)


# --- night: black mirror floor, steel columns with light strips, white shutters -----------------

def night():
    for x in BAYS:                                               # roller shutters in grey frames
        w, h, n = 5.0, 3.55, 30
        for i in range(n):
            box("wall", WHITE, (x, WALL - 0.02, (i + 0.5) * h / n), (w, 0.05, h / n - 0.010), (0.16, 0, 0), 0.012)
        box("wall", BLACK, (x, WALL + 0.03, h / 2), (w, 0.02, h))
        for s in (-1, 1):
            box("wall", STEEL, (x + s * (w / 2 + 0.11), WALL - 0.05, h / 2 + 0.1), (0.22, 0.14, h + 0.2), bevel=0.01)
        box("wall", STEEL, (x, WALL - 0.08, h + 0.22), (w + 0.44, 0.20, 0.44), bevel=0.02)
        box("wall", RUBBER, (x, WALL - 0.05, 0.03), (w, 0.08, 0.06))
        for s in (-1.2, 1.2):
            box("wall", DARK, (x + s, WALL - 0.06, 0.16), (0.26, 0.05, 0.05), bevel=0.01)
    box("wall", CLAD, (0, WALL + 0.10, H / 2), (M, 0.06, H))
    for z in (4.05, 4.35, 4.62):
        box("wall", DARK, (0, WALL - 0.02, z), (M, 0.06, 0.05), bevel=0.01)
    for x in EDGES:
        X = x + 0.0
        y = 4.15                                                 # the column, an H-section with a light strip in it
        for dy in (-0.15, 0.15):
            box("struct", STEEL, (X, y + dy, H / 2), (0.36, 0.035, H), bevel=0.004)
        box("struct", STEEL, (X, y, H / 2), (0.05, 0.28, H))
        box("struct", STEEL, (X, y, 0.02), (0.56, 0.52, 0.04), bevel=0.006)
        for a in (-0.22, 0.22):
            for b in (-0.20, 0.20):
                rod("struct", DARK, (X + a, y + b, 0.03), (X + a, y + b, 0.075), 0.02, 8)
        box("struct", BLACK, (X, y - 0.185, 2.30), (0.10, 0.04, 3.90), bevel=0.004)
        lamp("lights_cool", (X, y - 0.209, 2.30), (0.045, 0.012, 3.80))
        halo((X, y - 0.24, 2.30), 1.15, 5.0)
        for a, r, m in ((-0.34, 0.075, HAZARD), (0.33, 0.055, BLACK), (0.45, 0.035, RUBBER), (0.53, 0.028, RED)):
            rod("struct", m, (X + a, y + 0.02, 0.0), (X + a, y + 0.02, 2.55 if m is HAZARD else H), r, 16)
        rod("struct", ALLOY, (X - 0.34, y + 0.02, 2.55), (X - 0.34, y + 0.02, 3.45), 0.042, 16)
        for z in (0.55, 1.6, 2.9, 3.9):
            box("struct", DARK, (X + 0.12, y + 0.02, z), (1.02, 0.07, 0.06), bevel=0.006)
        box("struct", WHITE, (X + 0.02, y - 0.225, 1.62), (0.30, 0.05, 0.30), bevel=0.01)
        words("struct", BLACK, "P", (X + 0.02, y - 0.254, 1.62), 0.24)
        box("struct", RED, (X - 0.40, y - 0.10, 1.28), (0.16, 0.10, 0.22), bevel=0.015)
        ring("struct", RUBBER, (X + 0.42, y - 0.12, 1.30), 0.19, 0.028, (math.pi / 2, 0, 0), 24, 8)
        ring("struct", RUBBER, (X + 0.42, y - 0.16, 1.27), 0.16, 0.028, (math.pi / 2, 0, 0), 24, 8)
    for x in EDGES:                                              # roof trusses towards the camera
        for side in (-1.0, 1.0):
            X = x + side * 1.6 + 1.6
            for z in (H - 0.12, H - 0.62):
                box("struct", STEEL, (X, (WALL - 6) / 2, z), (0.10, WALL + 6, 0.07))
            ys = np.arange(-6, WALL, 0.9)
            for i, y0 in enumerate(ys):
                a, b = (H - 0.6, H - 0.14) if i % 2 else (H - 0.14, H - 0.6)
                bar("struct", STEEL, (X, y0, a), (X, min(y0 + 0.9, WALL), b), 0.04, 0.04)
    box("struct", STEEL, (0, 4.15, H - 0.40), (M, 0.16, 0.26))
    for z, r, m in ((H - 0.75, 0.05, RED), (H - 0.90, 0.035, STEEL)):
        rod("struct", m, (-M / 2, 4.45, z), (M / 2, 4.45, z), r, 10)
    for x in BAYS:                                               # thin tubes across the ceiling, hoist chains
        for y in (-3.4, -0.9, 1.6, 3.5):
            lamp("lights_white", (x, y, H - 0.72), (4.6, 0.055, 0.04))
            box("struct", BLACK, (x, y, H - 0.68), (4.7, 0.10, 0.05))
        for s in (-1.9, 2.1):
            rod("struct", DARK, (x + s, WALL - 0.22, 1.05), (x + s, WALL - 0.22, 3.9), 0.012, 6)
            ring("struct", DARK, (x + s, WALL - 0.22, 1.0), 0.05, 0.010, (math.pi / 2, 0, 0), 14, 6)
    # what stands between the bays
    a, b, c = EDGES
    chest(a + 0.95, 4.55, 0.0, RED, 1.35)
    stand(a - 0.75, 3.35, 0.3); stand(a - 1.15, 3.55, 0.9); stand(a - 0.88, 3.80, 0.1)
    tyres(a - 1.55, 4.55, 4)
    case(b - 0.95, 4.45, 0.05)
    tank(b + 1.10, 4.45, 0.12)
    jack(b + 1.0, 3.35, 2.7)
    chest(c + 1.0, 4.55, -0.04, BLACK, 1.35)
    tyres(c - 0.98, 4.50, 3); tyres(c - 1.68, 4.62, 5)
    wheel(a - 1.05, 4.32, 0.2, -0.22, "five"); wheel(c - 1.38, 4.02, 0.15, -0.24, "twin")
    crate(c + 2.15, 4.75, 0.0, 0.1); crate(c + 2.13, 4.73, 0.34, 0.0, RED)
    bottle(b - 1.72, 4.75); cone(a + 0.55, 3.0); cone(c - 0.55, 2.85)
    # softboxes over the vehicles: they shape the paint but are out of the picture
    for x in BAYS:
        lamp("lights_white", (x, -1.2, H - 0.30), (1.7, 5.0, 0.03))
        groups["hidden"].append(groups["lights_white"].pop())


# --- warehouse: matte floor with yellow lanes, a loft with shelves, round lamps, red mural --------

def warehouse():
    box("wall", CLAD, (0, WALL + 0.10, H / 2), (M, 0.06, H))
    for i in range(48):                                          # corrugated sheet
        box("wall", CLAD, (-M / 2 + (i + 0.5) * M / 48, WALL + 0.02, H / 2), (0.20, 0.09, H), bevel=0.03)
    box("wall", BRICK, (0, WALL - 0.03, 1.45), (M, 0.05, 2.9))
    for i in range(9):                                           # mural: a rev counter and speed lines
        t = math.radians(215 - i * 31)
        box("wall", WHITE, (0.4 + 0.98 * math.cos(t), WALL - 0.07, 1.42 + 0.98 * math.sin(t)), (0.24, 0.02, 0.06), (0, -t, 0))
    box("wall", WHITE, (0.4 + 0.36, WALL - 0.07, 1.42 + 0.30), (0.95, 0.02, 0.05), (0, -0.70, 0))
    ring("wall", WHITE, (0.4, WALL - 0.06, 1.42), 1.24, 0.03, (math.pi / 2, 0, 0), 64, 6)
    for i, (z, w) in enumerate(((0.55, 3.4), (0.95, 5.0), (1.35, 4.1), (1.75, 2.9))):
        box("wall", WHITE if i % 2 else BLACK, (2.4 + w / 2, WALL - 0.06, z), (w, 0.02, 0.16), (0, 0, 0))
        box("wall", BLACK if i % 2 else WHITE, (-1.6 - w / 2, WALL - 0.06, z + 0.2), (w, 0.02, 0.10), (0, 0, 0))
    for x in EDGES:                                              # hazard-striped pillars at the front of the loft
        y = 4.75
        box("struct", DARK, (x, y, H / 2), (0.34, 0.34, H), bevel=0.01)
        box("struct", HAZARD, (x, y, 0.72), (0.44, 0.44, 1.44), bevel=0.02)
        box("struct", STEEL, (x, y, 0.02), (0.62, 0.62, 0.04), bevel=0.006)
        box("struct", DARK, (x, WALL - 0.3, 1.4), (0.24, 0.24, 2.8), bevel=0.01)
        box("struct", RED, (x + 0.02, y - 0.22, 1.72), (0.18, 0.08, 0.26), bevel=0.01)
        rod("struct", RED, (x + 0.27, y - 0.05, 0), (x + 0.27, y - 0.05, H), 0.045, 12)
        bar("struct", DARK, (x + 0.12, y, 2.05), (x + 0.75, y, 2.72), 0.08, 0.08)
        bar("struct", DARK, (x - 0.12, y, 2.05), (x - 0.75, y, 2.72), 0.08, 0.08)
    # the loft
    box("struct", DARK, (0, 4.78, 2.80), (M, 0.14, 0.26), bevel=0.01)
    box("struct", YELLOW, (0, 4.70, 2.80), (M, 0.02, 0.10))
    box("struct", DARK, (0, (4.7 + WALL) / 2, 2.95), (M, WALL - 4.7, 0.05))
    for i in range(24):
        box("struct", DARK, (-M / 2 + (i + 0.5) * M / 24, (4.7 + WALL) / 2, 2.86), (0.06, WALL - 4.7, 0.12))
    for z in (3.45, 3.95):
        rod("struct", YELLOW, (-M / 2, 4.78, z), (M / 2, 4.78, z), 0.024, 10)
    box("struct", YELLOW, (0, 4.78, 3.02), (M, 0.02, 0.12))
    for i in range(15):
        rod("struct", YELLOW, (-M / 2 + (i + 0.5) * M / 15, 4.78, 2.95), (-M / 2 + (i + 0.5) * M / 15, 4.78, 3.95), 0.020, 10)
    # pipes and ducts under the roof
    for y, z, r, m in ((3.9, 4.75, 0.20, STEEL), (3.35, 4.95, 0.07, RED), (3.15, 4.95, 0.07, RED), (2.2, 5.1, 0.05, YELLOW)):
        rod("struct", m, (-M / 2, y, z), (M / 2, y, z), r, 20)
        for i in range(8):
            ring("struct", DARK, (-M / 2 + (i + 0.5) * M / 8, y, z), r + 0.012, 0.014, (0, math.pi / 2, 0), 20, 5)
    for x in (*EDGES, *BAYS):
        box("struct", DARK, (x, -0.6, H - 0.16), (0.16, 11.0, 0.32))
    for x in BAYS:                                               # round lamps on their cables
        for dx, y, z in ((-1.6, 3.6, 2.72), (1.6, 3.6, 2.72), (0.0, -0.6, 4.6)):
            rod("struct", BLACK, (x + dx, y, z + 0.18), (x + dx, y, H), 0.010, 6)
            bpy.ops.mesh.primitive_cone_add(vertices=28, radius1=0.27, radius2=0.07, depth=0.20, location=(x + dx, y, z + 0.10))
            bpy.ops.object.shade_smooth_by_angle(angle=0.9)
            done("struct", BLACK)
            if "lights_warm" not in bpy.data.materials:
                mat("lights_warm", (1.0, 0.90, 0.74), emit=26)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=9, radius=0.20, location=(x + dx, y, z + 0.02))
            bpy.context.object.scale.z = 0.45
            bpy.ops.object.shade_smooth()
            done("lights_warm", bpy.data.materials["lights_warm"])
            if y > 0:
                halo((x + dx, y - 0.28, z), 1.9, 1.9)
        for i in range(2):                                       # strips under the loft light the back row
            lamp("lights_white", (x - 1.6 + 3.2 * i, 6.6, 2.72), (1.5, 0.10, 0.04))
    a, b, c = EDGES
    covered_car(a + 2.1, 7.0, math.pi / 2 - 0.25, CLOTH[0]); covered_car(b + 0.4, 7.0, math.pi / 2 - 0.25, CLOTH[1], 4.8, 1.46, -1)
    covered_car(b + 4.2, 7.0, math.pi / 2 - 0.25, CLOTH[2], 4.3, 1.22); covered_car(c + 1.9, 7.0, math.pi / 2 - 0.25, CLOTH[1], 4.6, 1.36, -1)
    covered_car(c + 4.6, 7.0, math.pi / 2 - 0.25, CLOTH[0], 4.9, 1.75)
    for x, f in ((a + 1.7, "tyres"), (a + 4.6, "boxes"), (b + 1.6, "tyres"), (b + 4.7, "tyres"), (c + 1.5, "boxes"), (c + 4.6, "tyres")):
        shelf(x, 6.2, 0.0, 2.6, 2.97, f)
    chest(a + 1.15, 4.35, 0.05, RED, 1.35)
    bench(b - 1.75, 4.40, 0.0, 2.1)
    tyres(b + 0.85, 4.35, 5); tyres(b + 1.55, 4.45, 3)
    wheel(b + 1.62, 3.98, 0.25, -0.24, "five"); wheel(c - 1.75, 4.40, -0.2, -0.20, "twin")
    chest(c + 1.15, 4.35, -0.05, RED, 1.35); crate(c + 2.25, 4.40, 0.0, 0.15); crate(c + 2.27, 4.42, 0.34, 0.05); crate(c + 2.95, 4.45, 0.0, -0.1)
    fan(c - 0.95, 4.15, 0.35); jack(a - 1.3, 3.55, 0.4); stand(a - 0.7, 3.5, 0.2); stand(a - 0.72, 3.95, 0.6)
    crate(a - 1.75, 4.45, 0.0, 0.0, BLACK); crate(a - 1.75, 4.45, 0.34, 0.1, YELLOW)
    cone(b + 0.45, 3.35); cone(c - 0.35, 3.25); bottle(a + 0.45, 4.35)
    for x in BAYS:                                               # softboxes over the vehicles, and light on the loft's shelves
        for y, z, size in ((-1.2, H - 0.35, (2.0, 5.0, 0.03)), (4.95, H - 0.22, (5.4, 0.42, 0.03))):
            lamp("lights_white", (x, y, z), size)
            groups["hidden"].append(groups["lights_white"].pop())


def join(name):
    obs = groups[name]
    if not obs:
        return None
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.name = ob.data.name = name
    return ob


def seen(ob, *others):
    """Which faces the camera can see from anywhere along the row, or in the floor from below."""
    V, F = [], []
    for o in (ob, *others):
        F += [tuple(len(V) + i for i in q.vertices) for q in o.data.polygons]
        V += [v.co.copy() for v in o.data.vertices]
    tree = BVHTree.FromPolygons(V, F)
    eyes = [Vector((dx, -8.0, z)) for z in (1.4, 2.3, 3.3) for dx in (0, -5, 5, -10, 10, -15, 15)] + [Vector((dx, -8.0, z)) for z in (-1.4, -2.8) for dx in (0, -6, 6, -12, 12)]
    keep = np.zeros(len(ob.data.polygons), bool)
    for q in ob.data.polygons:
        c, corners = q.center, [ob.data.vertices[i].co for i in q.vertices]
        looks = [e + Vector((c.x, 0, 0)) for e in eyes if q.normal.dot(e + Vector((c.x, 0, 0)) - c) > 0]
        n = min(12, 2 + int(max((p - c).length for p in corners) / 0.05))                 # test points no more than some 5 cm apart
        spots = (c.lerp(a.lerp(b, j / n), i / (n + 0.4)) for i in range(n + 1) for a, b in zip(corners, corners[1:] + corners[:1]) for j in range(n))
        for s in spots if looks else ():
            if any(tree.ray_cast(s + q.normal * 0.0015, (e - s).normalized(), 14)[0] is None for e in looks):
                keep[q.index] = True
                break
    return keep


def planar(ob, ux, uy, x0, x1, y0, y1):
    uv = ob.data.uv_layers.active or ob.data.uv_layers.new(name="UVMap")
    for l in ob.data.loops:
        v = ob.data.vertices[l.vertex_index].co
        uv.data[l.index].uv = ((v[ux] - x0) / (x1 - x0), (v[uy] - y0) / (y1 - y0))


def wall_quad():
    """One quad is all the phone needs; it receives the bake of the detailed wall."""
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, WALL - 0.09, H / 2), rotation=(math.pi / 2, 0, 0))
    q = bpy.context.object
    q.name, q.scale = "quad", (M, H, 1)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    planar(q, 0, 2, -M / 2, M / 2, 0, H)
    return q


KEPT = os.path.join(TMP, f"{STYLE}-hall.blend")
if JOB == "export":                                              # builds and unwraps the hall; the other jobs open what it kept
    night() if NIGHT else warehouse()
    mat("fill", (1.0, 0.97, 0.93), emit=1.1 if NIGHT else 0.8)        # soft light from behind the camera, so nothing facing it goes black
    box("hidden", bpy.data.materials["fill"], (0, -8.5, 2.9), (M, 0.03, 2.2))

    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, (WALL + FRONT) / 2, 0))
    bpy.context.object.scale = (M, WALL - FRONT, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    done("floor", FLOOR)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, (WALL + FRONT) / 2, H), rotation=(math.pi, 0, 0))
    bpy.context.object.scale = (M, WALL - FRONT, 1)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    done("ceiling", CEIL)
    obj = {k: o for k in groups if (o := join(k))}
    assert not obj["props"].data.has_custom_normals
    for name in ("struct", "props"):
        keep, me = seen(obj[name], obj["struct" if name == "props" else "props"]), obj[name].data
        print("DONE", name, "faces seen", int(keep.sum()), "of", len(keep))
        rest = obj[name + "_unseen"] = obj[name].copy()          # still casts its shadow
        rest.data = me.copy()
        scene.collection.objects.link(rest)
        for ob, drop in ((obj[name], ~keep), (rest, keep)):
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            bmesh.ops.delete(bm, geom=[q for q, gone in zip(bm.faces, drop) if gone], context="FACES")
            bm.to_mesh(ob.data)
            bm.free()
    print("TRIANGLES", {k: sum(len(p.vertices) - 2 for p in o.data.polygons) for k, o in obj.items()})
    for name in ("floor", "ceiling"):
        planar(obj[name], 0, 1, -M / 2, M / 2, FRONT, WALL)
    for name in ("struct", "props"):
        me = obj[name].data
        me.uv_layers.active = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
        bpy.ops.object.select_all(action="DESELECT")
        obj[name].select_set(True)
        bpy.context.view_layer.objects.active = obj[name]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.0008)
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = np.zeros(len(me.loops) * 2, np.float32)
        me.uv_layers["UVMap"].data.foreach_get("uv", uv)
        for q in me.polygons:                                        # sharper near the floor, coarser far away and on plain cloth
            m = me.materials[q.material_index]
            k = 0.5 if m in CLOTH else 1.8 if m == HAZARD else 0.55 if q.center.z > 4.5 else 0.8 if q.center.z > 2.6 else 1.6
            uv[q.loop_start * 2:(q.loop_start + q.loop_total) * 2] *= k
        me.uv_layers["UVMap"].data.foreach_set("uv", uv)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(shape_method="CONCAVE", rotate=True, margin_method="FRACTION", margin=0.0008)
        bpy.ops.object.mode_set(mode="OBJECT")
        me.uv_layers["UVMap"].data.foreach_get("uv", uv)
        P = uv.reshape(-1, 2)
        size = lambda a: np.linalg.norm(np.ptp(a, axis=0))
        scale = np.array([size(P[list(q.loop_indices)]) / size(np.array([me.vertices[v].co for v in q.vertices])) for q in me.polygons])
        low = np.array([q.center.z < 2 and me.materials[q.material_index] not in CLOTH for q in me.polygons])
        print("DONE unwrap", name, "largest stretch %.1f" % (scale.max() / np.median(scale)), "pixels a metre: low %.0f, all %.0f" % (2048 * np.median(scale[low]), 2048 * np.median(scale)))
        assert scale.max() < 4.5 * np.median(scale), "torn unwrap"
    for l in obj["glow"].data.polygons:
        uv = obj["glow"].data.uv_layers.active or obj["glow"].data.uv_layers.new(name="UVMap")
        for i, c in zip(l.loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))):
            uv.data[i].uv = c
    bpy.ops.wm.save_as_mainfile(filepath=KEPT)
elif JOB != "tile":
    bpy.ops.wm.open_mainfile(filepath=KEPT)
    scene = bpy.context.scene
    scene.cycles.samples = 48 if DRAFT else 256
    obj = {o.name: o for o in scene.objects}

if JOB != "tile":
    obj["glow"].hide_render = True
if JOB not in ("export", "tile"):                                # neighbours on both sides, so light runs on across the joints
    for name, ob in list(obj.items()):
        if name != "glow":
            for k in (-1, 1):
                o = bpy.data.objects.new(f"{name}{k}", ob.data)
                o.location.x = k * M
                scene.collection.objects.link(o)
    for c, s in (((0, FRONT - 3.0, H / 2), (3 * M, 0.1, H)), ((-1.5 * M, 0, H / 2), (0.1, 30, H)), ((1.5 * M, 0, H / 2), (0.1, 30, H)),
                 ((0, FRONT - 1.5, H + 0.05), (3 * M, 3, 0.1)), ((0, FRONT - 1.5, -0.05), (3 * M, 3, 0.1))):
        box("hidden", bpy.data.materials["ceiling"], c, s)

SIZES = {"wall": (2048, 1024), "struct": (2048, 2048), "props": (2048, 2048), "ceiling": (512, 416), "light": (1024, 832)}


def save(img, name, quality=90):
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.quality = quality
    img.save_render(os.path.join(OUT, name + ".webp"), scene=scene)


def bake(name):
    target, source = obj.get("floor" if name == "light" else name), None
    if name == "wall":
        source, target = target, wall_quad()
        target.data.materials.append(mat("quad", (0.5, 0.5, 0.5)))
        target.visible_camera = target.visible_diffuse = target.visible_glossy = target.visible_shadow = False
    img = bpy.data.images.new(name, *SIZES[name], float_buffer=True)
    for m in target.data.materials:
        node = m.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = img
        m.node_tree.nodes.active = node
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    if source:
        source.select_set(True)
    bpy.context.view_layer.objects.active = target
    bk = scene.render.bake
    bk.use_selected_to_active, bk.cage_extrusion, bk.max_ray_distance, bk.margin = bool(source), 0.14, 0.5, 4
    if name == "light":
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"})
    else:                                                        # with its shine: the app's camera only ever looks this way
        cam = bpy.data.objects.new("view", bpy.data.cameras.new("view"))
        scene.collection.objects.link(cam)
        cam.location, scene.camera, bk.view_from = (-60 * math.sin(0.22), -60 * math.cos(0.22), 7.0), cam, "ACTIVE_CAMERA"
        bpy.ops.object.bake(type="COMBINED", pass_filter={"DIRECT", "INDIRECT", "DIFFUSE", "GLOSSY"})
    a = np.array(img.pixels[:], np.float32).reshape(-1, 4)
    print("BAKED", name, "median %.3f p99 %.3f" % tuple(np.percentile(a[:, :3].max(1), (50, 99))))
    if name == "light":                                          # brightness 1 in the picture stands for LIGHT_MAX in the app
        a[:, :3] /= 4.0
        img.pixels.foreach_set(a.ravel())
    save(img, name, 92)


def tile():
    """The floor of one bay, seamless from bay to bay: surface, parking lines, wear."""
    w, h = 1024, 2464                                            # 160 pixels a metre; 6.4 by 15.4 m (night), 19 m deep (warehouse)
    depth = WALL - FRONT
    rng = np.random.default_rng(3)
    fy, fx = np.meshgrid(np.fft.fftfreq(h, depth / h), np.fft.fftfreq(w, PITCH / w), indexing="ij")
    f = np.hypot(fx, fy)

    def noise(power, low=0.15, high=1e9):
        s = np.where((f > low) & (f < high), 1 / np.maximum(f, 1e-6) ** power, 0) * np.exp(2j * np.pi * rng.random((h, w)))
        v = np.fft.ifft2(s).real
        return v / v.std()
    y, x = np.meshgrid(FRONT + (np.arange(h) + 0.5) * depth / h, (np.arange(w) + 0.5) * PITCH / w - PITCH / 2, indexing="ij")
    soft = lambda d, half: np.clip((half - np.abs(d)) * w / PITCH + 0.5, 0, 1)
    broad, fine, grit = noise(1.5), noise(1.0, 1.5), noise(0.2, 8)
    c, s = math.cos(YAW), math.sin(YAW)
    along, across = x * s - y * c, x * c + y * s                 # in the vehicle's own directions; its nose points to +along
    line = np.zeros((h, w))
    wear = np.clip(0.93 - 0.10 * np.clip(fine - 0.7, 0, 9) - 0.05 * np.abs(broad), 0, 1)
    if NIGHT:
        col = np.stack([0.0125 * (1 + 0.16 * broad + 0.10 * fine + 0.05 * grit)] * 3, 2) * (1.0, 1.02, 1.08)
        hw, hl = 1.42, 2.98
        frame = np.maximum(soft(np.abs(across) - hw, 0.045) * (np.abs(along) < hl + 0.045), soft(np.abs(along) - hl, 0.045) * (np.abs(across) < hw + 0.045))
        inner = np.clip((np.minimum(hw - 0.12 - np.abs(across), hl - 0.12 - np.abs(along))) * w / PITCH, 0, 1)
        ends = np.clip((np.abs(along) - 2.10) * w / PITCH, 0, 1)
        slant = np.abs((along * np.sign(along) + np.abs(across) * 0.8) % 0.46 - 0.23)
        line = np.maximum(frame, inner * ends * np.clip((slant - 0.155) * w / PITCH + 0.5, 0, 1))
        paint = np.array((0.60, 0.61, 0.62))
        col *= (1 - 0.35 * soft(np.hypot(x, y) - 1.9, 0.006))[..., None]                # the turntable's edge
    else:
        col = np.stack([0.115 * (1 + 0.17 * broad + 0.10 * fine + 0.08 * grit)] * 3, 2) * (1.0, 0.99, 0.965)
        for off in (-1, 0, 1):                                    # slanted lines between the bays
            q = (x - (off + 0.5) * PITCH) * c + y * s
            line = np.maximum(line, soft(q, 0.055) * (np.abs(y) < 2.75))
        line = np.maximum(line, soft(y + 3.25, 0.06))
        line = np.maximum(line, soft(y + 6.9, 0.06))
        paint = np.array((0.58, 0.36, 0.020))
        for j in (0.0,):
            col *= (1 - 0.6 * soft(((x + PITCH / 2 + j) % 3.2) - 1.6, 0.006))[..., None]
        col *= (1 - 0.6 * soft(((y + 20) % 3.2) - 1.6, 0.006))[..., None]
        stain = np.clip(noise(1.8, 0.25) - 1.1, 0, 1.5)
        col *= (1 - 0.35 * stain)[..., None]
        col *= (1 - 0.45 * soft(np.hypot(x, y) - 1.9, 0.006))[..., None]
    k = (line * wear)[..., None]
    col = np.clip(col * (1 - k) + paint * k, 0, 1)
    img = bpy.data.images.new("tile", w, h, float_buffer=True)
    img.pixels.foreach_set(np.dstack([col, np.ones((h, w))]).astype(np.float32).ravel())
    save(img, "tile", 90)


if JOB in SIZES:
    bake(JOB)
elif JOB == "tile":
    tile()
elif JOB == "env":
    cam = bpy.data.objects.new("env", bpy.data.cameras.new("env"))
    scene.collection.objects.link(cam)
    cam.location, cam.rotation_euler = (0, 0, 1.1), (math.pi / 2, 0, 0)
    cam.data.type, cam.data.panorama_type, scene.camera = "PANO", "EQUIRECTANGULAR", cam
    scene.render.resolution_x, scene.render.resolution_y = 1024, 512
    scene.render.image_settings.file_format = "HDR"
    scene.render.filepath = os.path.join(OUT, "env.hdr")
    bpy.ops.render.render(write_still=True)
elif JOB == "preview":
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    az, d, p = -0.22, 8.7, 0.10
    cam.location = (d * math.sin(az) * math.cos(p), -d * math.cos(az) * math.cos(p), 0.95 + d * math.sin(p))
    cam.rotation_euler = (math.pi / 2 - p, 0, az)
    cam.data.sensor_fit, cam.data.angle = "VERTICAL", math.radians(38)
    scene.camera = cam
    b = next(n for n in bpy.data.materials["floor"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.08 if NIGHT else 0.4
    scene.cycles.samples = 64
    scene.view_settings.view_transform = "AgX"
    scene.render.resolution_x, scene.render.resolution_y = 1500, 700
    scene.render.filepath = os.path.join(TMP, f"garage-{STYLE}.png")
    bpy.ops.render.render(write_still=True)
elif JOB == "export":
    bpy.data.objects.remove(obj.pop("wall"))
    q = wall_quad()
    q.name = "wall"
    if "hidden" in obj:
        bpy.data.objects.remove(obj.pop("hidden"))
    for name in ("struct_unseen", "props_unseen"):
        bpy.data.objects.remove(obj.pop(name))
    for ob in list(scene.objects):
        ob.data.materials.clear()
        if ob.data.uv_layers.get("tread"):
            ob.data.uv_layers.remove(ob.data.uv_layers["tread"])
    bpy.ops.export_scene.gltf(filepath=os.path.join(TMP, f"{STYLE}.glb"), export_format="GLB", export_materials="NONE", export_normals=False)
print("DONE", STYLE, JOB)
