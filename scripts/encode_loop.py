"""Pack rendered frames into looping light and dark images. Needs Pillow and numpy.

    python scripts/encode_loop.py frames/year year
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "assets"
SIZE, FRAME_MS, FADE = (1280, 552), 40, 32
# In the light the shadows move everywhere at once, so those frames cost far more.
QUALITY = {"light": 55, "dark": 84}


def edge_fade(w: int, h: int) -> np.ndarray:
    """Soft shadows run past the frame; let them end before it does."""
    ramp = lambda n: np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / FADE, 0, 1)
    return np.outer(ramp(h), ramp(w))


def load(path: Path, fade: np.ndarray) -> Image.Image:
    px = np.asarray(Image.open(path).convert("RGBA").resize(SIZE, Image.LANCZOS)).copy()
    alpha = px[..., 3].astype(float)
    shadow = alpha < 250                      # the model itself is never faded
    alpha[shadow] = np.clip(alpha - 5, 0, 255)[shadow] * fade[shadow]
    px[..., 3] = alpha.round()
    px[px[..., 3] == 0] = 0                   # invisible noise still costs bytes
    return Image.fromarray(px)


def mix(a: Image.Image, b: Image.Image, t: float) -> Image.Image:
    """A point between two frames, t of the way from a to b."""
    x, y = (np.asarray(i).astype(np.float32) for i in (a, b))
    wx, wy = x[..., 3:] * (1 - t), y[..., 3:] * t
    rgb = (x[..., :3] * wx + y[..., :3] * wy) / np.maximum(wx + wy, 1e-3)
    return Image.fromarray(np.dstack([rgb, wx + wy]).round().clip(0, 255).astype(np.uint8))


# Between full frames the encoder skips tiles that barely changed, and a slow fade
# drifts into visible blocks. The cube's glow needs a full frame every few.
FULL_FRAMES = {("system", "dark"): (92, 2, 4)}     # quality, kmin, kmax


def main(frames: str, name: str, *themes: str) -> None:
    fade = edge_fade(*SIZE)
    for theme in themes or ("light", "dark"):
        keys = [load(p, fade) for p in sorted(Path(frames).glob(f"{theme}-*.png"))]
        # Two frames per rendered pair, at a quarter and three quarters. Every frame is
        # then equally soft; keeping the rendered ones as they are would make it flicker.
        ims = [mix(a, b, t) for a, b in zip(keys, keys[1:] + keys[:1]) for t in (0.25, 0.75)]
        out = OUT / f"{name}-{theme}.webp"
        quality, kmin, kmax = FULL_FRAMES.get((name, theme), (QUALITY[theme], 24, 48))
        ims[0].save(out, save_all=True, append_images=ims[1:], duration=FRAME_MS, loop=0,
                    quality=quality, alpha_quality=80, method=4, kmin=kmin, kmax=kmax)
        print(f"  {out.name:<18} {len(ims)} frames  {out.stat().st_size / 1048576:.2f} MB")
        if theme == "light":                  # for visitors who ask for less motion
            keys[len(keys) // 6].save(OUT / f"{name}-still.webp", quality=82)


if __name__ == "__main__":
    main(*sys.argv[1:])
