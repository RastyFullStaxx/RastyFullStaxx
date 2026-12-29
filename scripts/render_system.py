"""Render what a system is made of: requests run from the app, through the API and
the AI, into the data, and all of it stands on the cloud.

    blender -b --python scripts/render_system.py -- frames/system light
    blender -b --python scripts/render_system.py -- frames/system dark
    python scripts/encode_loop.py frames/system system
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from stage import LENGTH, aim, base, block, glass, letters, mat, moon, night, sc, shoot, stone

N = 64
PITCH, FIRST, TRACK = 13.4, 5.6, -2.4       # module spacing, first module, the line's y
FLOOR = 0.75                                # top of the upper slab
app, api, ai, data = (FIRST + PITCH * i for i in range(4))

if night:
    live = mat("live", (0.5, 0.75, 1.0), 0.3, emit=(0.35, 0.68, 1.0), power=6.0)
    line = mat("line", (0.05, 0.2, 0.5), 0.3, emit=(0.05, 0.33, 1.0), power=0.55)
else:
    live = mat("live", (0.02, 0.16, 0.72), 0.25)
    line = mat("line", (0.10, 0.30, 0.78), 0.35)
core = glass.copy()
core_power = next(n for n in core.node_tree.nodes
                  if n.type == "BSDF_PRINCIPLED").inputs["Emission Strength"]

# The cloud is the ground everything else stands on.
block("cloud", LENGTH / 2, -6.4, -0.9, LENGTH + 3, 15.6, 0.9, base, 0.1)
block("floor", LENGTH / 2, -4.0, 0, LENGTH + 0.6, 10.4, FLOOR, base, 0.1)
letters("Cloud", -0.4, -13.5, 0.1, 4.2)
for text, x in (("App", app), ("API", api), ("AI", ai), ("Data", data)):
    o = letters(text, 0, -8.8, FLOOR + 0.1, 3.8)
    bpy.context.view_layer.update()
    o.location.x = x - o.dimensions.x / 2
block("line", (app + data) / 2, TRACK, FLOOR, data - app, 0.42, 0.07, line, 0.02)

# App: a window with a title bar and three cards.
block("window", app, 0, FLOOR, 8.4, 0.5, 5.8, stone, 0.12)
block("bar", app, -0.32, FLOOR + 4.7, 7.6, 0.24, 0.55, glass)
for i, h in enumerate((3.4, 2.3, 2.9)):
    block(f"card{i}", app - 2.6 + 2.6 * i, -0.32, FLOOR + 0.55, 2.2, 0.24, h, stone)

# API: three gates the line runs through.
for i in range(3):
    x = api - 2.5 + 2.5 * i
    for side in (-1.75, 1.75):
        block("post", x, TRACK + side, FLOOR, 1.05, 0.95, 3.6, stone)
    block("lintel", x, TRACK, FLOOR + 3.6, 1.05, 4.45, 0.95, stone)

# AI: a lattice, lit from inside as each request arrives.
for i in range(27):
    a, b, c = i % 3 - 1, i // 3 % 3 - 1, i // 9
    block("cell", ai + 1.85 * a, TRACK + 1.85 * b, FLOOR + 1.85 * c, 1.5, 1.5, 1.5, core, 0.09)

# Data: three discs.
for i in range(3):
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=3.1, depth=1.5,
                                        location=(data, TRACK, FLOOR + 0.75 + 1.8 * i))
    disc = bpy.context.object
    disc.data.materials.append(glass if i == 1 else stone)
    bevel = disc.modifiers.new("b", "BEVEL")
    bevel.width, bevel.segments, bevel.limit_method = 0.12, 3, "ANGLE"
    disc.data.shade_smooth() if hasattr(disc.data, "shade_smooth") else None

beads = [block(f"bead{i}", 0, 0, -0.45, 0.9, 0.9, 0.9, live, 0.16) for i in range(3)]

moon() if night else aim(-46, 34)
for f in range(N):
    p = f / N
    for i, bead in enumerate(beads):
        bead.location = (app + PITCH * (i + p), TRACK, FLOOR + 0.6)
        bead.scale = [min(1, p / 0.12) if i == 0 else 1] * 3
    if night:                   # a bead reaches the lattice as p comes round to 0
        near = min(p, 1 - p) / 0.16
        core_power.default_value = 0.30 + 0.65 * math.exp(-near * near)
    shoot(f)
