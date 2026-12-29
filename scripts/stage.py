"""What both Blender models share: engine, materials, lights, camera.

Importing this empties the scene and builds the materials for the theme named
as the last argument on the command line.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

*ARGS, THEME = sys.argv[sys.argv.index("--") + 1:]
OUT = Path(ARGS[-1]).resolve()
FONT = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "archivo-sign.ttf"
night = THEME == "dark"
WAVE = []
LENGTH = 52                  # both models are as long as a year of weeks

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == kind
        sc.cycles.device = "GPU"
        break
    except TypeError:
        continue
sc.cycles.samples = 28
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 8
sc.render.film_transparent = True
sc.render.resolution_x, sc.render.resolution_y = 1440, 621
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.view_settings.view_transform = "AgX"
try:
    sc.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass
sc.render.use_persistent_data = True


def mat(name, color, rough=0.6, metal=0.0, trans=0.0, emit=None, power=0.0, ior=1.45):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["IOR"].default_value = ior
    b.inputs["Transmission Weight"].default_value = trans
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = power
    return m


if night:
    stone = mat("stone", (0.045, 0.075, 0.13), 0.38)
    base = mat("base", (0.02, 0.035, 0.065), 0.3)
    glass = mat("glass", (0.16, 0.55, 1.0), 0.12, trans=0.35, emit=(0.06, 0.36, 1.0), power=0.75)
    letter = mat("letter", (0.86, 0.92, 1.0), 0.35, emit=(0.80, 0.90, 1.0), power=0.35)
else:
    stone = mat("stone", (0.86, 0.85, 0.83), 0.75)
    base = mat("base", (0.80, 0.79, 0.77), 0.8)
    glass = mat("glass", (0.05, 0.28, 0.85), 0.08, trans=0.65)
    # Matte: with any gloss, the noon sun glares off the tilted signs and bleaches them.
    letter = mat("letter", (0.004, 0.012, 0.04), 0.95)
    next(n for n in letter.node_tree.nodes
         if n.type == "BSDF_PRINCIPLED").inputs["Specular IOR Level"].default_value = 0.1

if night:
    next(n for n in stone.node_tree.nodes
         if n.type == "BSDF_PRINCIPLED").inputs["Emission Color"].default_value = (0.03, 0.26, 1.0, 1)


def wave(m, rest, crest, width=3.2):
    """Emission = rest + crest * exp(-((x - t) / width)^2), t set per frame."""
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    geo, sep = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    t = nt.nodes.new("ShaderNodeValue")

    def op(kind, a, c, d=None):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = kind
        for i, v in enumerate((a, c)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]

    u = op("DIVIDE", op("SUBTRACT", sep.outputs[0], t.outputs[0]), width)
    g = op("POWER", 2.718281828, op("MULTIPLY", op("MULTIPLY", u, u), -1.0))
    up = op("ADD", 0.55, op("MULTIPLY", sep.outputs[2], 0.10))
    nt.links.new(op("MULTIPLY", op("ADD", rest, op("MULTIPLY", g, crest)), up), b.inputs["Emission Strength"])
    WAVE.append(t)


def block(name, x, y, z0, sx, sy, h, m, bev=0.05):
    me = bpy.data.meshes.new(name)
    v = [(x + i * sx / 2, y + j * sy / 2, z0 + k * h) for k in (0, 1) for j in (-1, 1) for i in (-1, 1)]
    me.from_pydata(v, [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    o.data.materials.append(m)
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments = bev, 3
    return o


def letters(text, x, y, z, size):
    """A sign tilted toward the camera. Lying flat, an "e" closes up and reads as an "o"."""
    tilt = math.radians(38)
    cu = bpy.data.curves.new(text, "FONT")
    cu.body = text
    cu.font = bpy.data.fonts.load(str(FONT), check_existing=True)
    cu.size, cu.extrude, cu.bevel_depth, cu.bevel_resolution = size, 0.09, 0.02, 2
    cu.space_character = 1.02
    o = bpy.data.objects.new(text, cu)
    sc.collection.objects.link(o)
    o.rotation_euler[0] = tilt
    o.location = (x, y, z + 0.21 * size * math.sin(tilt))   # clears the descenders
    o.data.materials.append(letter)
    return o


def shoot(frame):
    sc.render.filepath = str(OUT / f"{THEME}-{frame:03d}.png")
    bpy.ops.render.render(write_still=True)


def aim(azimuth, elevation):
    """Point the sun from a compass angle and a height, both in degrees."""
    a, e = math.radians(azimuth), math.radians(elevation)
    v = Vector((math.sin(a) * math.cos(e), -0.35 * math.cos(a) * math.cos(e), math.sin(e)))
    sun.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()


def moon():
    sun.rotation_euler = (math.radians(38), math.radians(-30), 0)


# Ground only catches the shadow, so the model sits on GitHub's own page colour.
me = bpy.data.meshes.new("g")
me.from_pydata([(-200, -200, -0.46), (260, -200, -0.46), (260, 200, -0.46), (-200, 200, -0.46)], [], [(0, 1, 2, 3)])
g = bpy.data.objects.new("g", me)
sc.collection.objects.link(g)
g.is_shadow_catcher = True
if night:
    g.hide_render = True

world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (0.25, 0.42, 0.75, 1) if night else (0.80, 0.88, 1.0, 1)
bg.inputs[1].default_value = 0.16 if night else 0.55

sun_d = bpy.data.lights.new("sun", "SUN")
sun_d.energy = 1.7 if night else 4.2
sun_d.angle = math.radians(2.2)
sun_d.color = (0.62, 0.78, 1.0) if night else (1.0, 0.90, 0.76)
sun = bpy.data.objects.new("sun", sun_d)
sc.collection.objects.link(sun)

cam_d = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
cam_d.lens = 85
target = Vector((LENGTH / 2, -5.2, 0.7))
az, el, dist = math.radians(-108), math.radians(34), 139
cam.location = target + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * dist
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_d.dof.use_dof = True
cam_d.dof.focus_distance = (Vector((LENGTH * 0.75, -5, 1)) - cam.location).length
cam_d.dof.aperture_fstop = 0.09

