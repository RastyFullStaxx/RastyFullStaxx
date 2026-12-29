"""Render the year as a model: one block per day, as tall as that day was busy.

Light theme: the sun crosses the model. Dark theme: a pulse of light runs through
the year and the busiest days stay lit. Both loops are seamless.

    python scripts/generate_stats.py --year 2026 > days.json
    blender -b --python scripts/render_year.py -- days.json frames/year light
    blender -b --python scripts/render_year.py -- days.json frames/year dark
    python scripts/encode_loop.py frames/year year

About five minutes per theme on an RTX 3070.
"""
import datetime as dt
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage import ARGS, LENGTH, WAVE, aim, base, block, glass, letters, moon, night, shoot, stone, wave

N = 72
counts = json.loads(Path(ARGS[0]).read_text())
start = dt.date.fromisoformat(min(counts))
length = (start.replace(year=start.year + 1) - start).days
dates = [start + dt.timedelta(i) for i in range(length)]
days = {d: counts.get(str(d), 0) for d in dates}
lead = (start.weekday() + 1) % 7
peak = max(days.values())
busy = sorted(days.values())[-18]

for i, (d, n) in enumerate(days.items()):
    week, weekday = divmod(i + lead, 7)
    height = 0.10 if n == 0 else 0.20 + 7.5 * (n / peak) ** 0.5
    block(str(d), week, -weekday, 0, 0.86, 0.86, height, glass if n >= busy else stone)
block("plinth", LENGTH / 2, -5.9, -0.45, LENGTH + 3, 14.6, 0.45, base, 0.08)
letters("Rasty Espartero", -0.4, -12.2, 0.1, 6.5)

if night:
    wave(stone, 0.035, 0.9)
    wave(glass, 0.42, 0.75)
    moon()

for f in range(N):
    if night:
        for w in WAVE:
            w.outputs[0].default_value = -10 + (LENGTH + 20) * f / N
    else:                       # there and back, so the loop has no seam
        p = 0.5 - 0.5 * math.cos(2 * math.pi * f / N)
        aim(-52 + 104 * p, 33 + 12 * math.sin(math.pi * p))
    shoot(f)
