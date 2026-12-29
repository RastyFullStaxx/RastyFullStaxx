"""Shared SVG helpers. Standard library only.

generate_stats.py imports this and runs in CI, so nothing here may pull a
dependency.
"""
import base64
import math
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
OUT = ROOT / "assets"

# One file per theme, chosen by <picture> in the README. GitHub rewrites those
# sources to follow the visitor's GitHub theme; a prefers-color-scheme query
# inside the SVG would follow their operating system instead, and put dark text
# on a dark page whenever the two disagree.
THEMES = {
    "light": {"card": "#f4f3f1", "fg": "#0b1730", "dim": "#5a6270",
              "accent": "#1c5fc4", "track": "#dedbd5", "on": "#ffffff"},
    "dark": {"card": "#111d30", "fg": "#eaf2ff", "dim": "#93a7c4",
             "accent": "#6cb0ff", "track": "#22344f", "on": "#06152b"},
}

# Two cards and a space fit the README column, which is 831 px in a 1280 px window
# with a scrollbar; anything narrower stacks them. GAP is transparent space inside
# each file, so the gutters stay even.
CARD_W, GAP = 412, 4
PAD = 24
COL2 = 222

# Advance widths of the display figures, in em. They are proportional, and the
# rolling digits have to be placed one column at a time.
DIGITS = {"0": .779, "1": .695, "2": .776, "3": .782, "4": .770,
          "5": .782, "6": .784, "7": .717, "8": .796, "9": .784, ",": .340}

MOTION = (
    "@keyframes r{from{transform:translateY(var(--y))}}"
    "@keyframes u{from{transform:scaleY(0)}}@keyframes w{from{transform:scaleX(0)}}"
    ".r{animation:r 1.1s cubic-bezier(.32,.72,0,1) backwards}"
    ".u{transform-box:fill-box;transform-origin:50% 100%;animation:u .7s cubic-bezier(.32,.72,0,1) backwards}"
    ".w{transform-box:fill-box;transform-origin:0 50%;animation:w .8s cubic-bezier(.32,.72,0,1) backwards}"
    "@media(prefers-reduced-motion:reduce){.r,.u,.w{animation:none}}"
)


def font_face(name: str, family: str) -> str:
    """Inline a woff2 subset. An SVG in an <img> may not fetch anything."""
    b64 = base64.b64encode((FONTS / f"{name}.woff2").read_bytes()).decode()
    return (f"@font-face{{font-family:'{family}';"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")


def base_style(theme: str, display: bool = False) -> str:
    c = THEMES[theme]
    return (
        font_face("archivo-text", "T") + font_face("archivo-bold", "B")
        + (font_face("archivo-display", "D") if display else "")
        + f"text{{font-family:T,sans-serif;fill:{c['fg']}}}"
        + ".b{font-family:B,sans-serif}.n{font-family:D,sans-serif}"
        + f".d{{fill:{c['dim']}}}.e{{text-anchor:end}}"
        + f".a{{fill:{c['accent']}}}.t{{fill:{c['track']}}}"
    )


def smooth_rect(x: float, y: float, w: float, h: float, r: float, s: float = 0.6) -> str:
    """A rounded rectangle whose corners ease into the edge instead of kinking.

    Figma's corner-smoothing model; s = 0.6 is its iOS preset.
    """
    r = min(r, min(w, h) / 2)
    p = min((1 + s) * r, min(w, h) / 2)
    s = p / r - 1
    arc = math.radians(90 * (1 - s))
    k = math.sin(arc / 2) * r * math.sqrt(2)
    c = r * math.tan((math.pi / 2 - arc) / 4) * math.cos(math.radians(45 * s))
    d = c * math.tan(math.radians(45 * s))
    b = (p - k - c - d) / 3
    a = 2 * b

    def corner(u, v) -> str:
        at = lambda m, n: f"{u[0] * m + v[0] * n:.2f} {u[1] * m + v[1] * n:.2f}"
        return (f"c{at(a, 0)} {at(a + b, 0)} {at(a + b + c, d)}"
                f"a{r:.2f} {r:.2f} 0 0 1 {at(k, k)}"
                f"c{at(d, c)} {at(d, b + c)} {at(d, a + b + c)}")

    east, south, west, north = (1, 0), (0, 1), (-1, 0), (0, -1)
    return (f"M{x + w - p:.2f} {y:.2f}{corner(east, south)}V{y + h - p:.2f}{corner(south, west)}"
            f"H{x + p:.2f}{corner(west, north)}V{y + p:.2f}{corner(north, east)}Z")


def number(x: float, y: float, size: float, value: str, delay: float = 0) -> str:
    """Figures that roll up from zero, one reel per digit.

    Each reel is drawn already resting on its digit and only animates *from*
    zero, so a renderer that ignores animation still shows the right number.
    """
    out, step, top = [], size * 1.1, size * .86
    for i, ch in enumerate(value):
        w = DIGITS[ch] * size
        if ch in ",0":
            out.append(f'<text class="n" font-size="{size}" x="{x:.1f}" y="{y}">{ch}</text>')
        else:
            d = int(ch)
            reel = "".join(f'<text class="n" font-size="{size}" y="{(k - d) * step:.1f}">{k}</text>'
                           for k in range(d + 1))
            out.append(
                f'<svg x="{x:.1f}" y="{y - top:.1f}" width="{w + 1:.1f}" height="{size * 1.02:.1f}">'
                f'<g transform="translate(0 {top:.1f})"><g class="r" '
                f'style="--y:{d * step:.0f}px;animation-delay:{delay + i * .07:.2f}s">{reel}</g></g></svg>')
        x += w
    return "".join(out)


def document(w: float, h: float, style: str, body: str, label: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}">'
            f"<style>{style}</style>{body}</svg>")


def card(theme: str, h: float, body: str, label: str, extra: str = "",
         display: bool = False) -> str:
    """One of the live figures, on its own panel."""
    box = smooth_rect(GAP, GAP, CARD_W - 2 * GAP, h - 2 * GAP, 14)
    return document(CARD_W, h, base_style(theme, display) + extra,
                    f'<path d="{box}" fill="{THEMES[theme]["card"]}"/>'
                    f'<g transform="translate({GAP} {GAP})">{body}</g>', label)


def write(path: Path, content: str) -> None:
    """Parse before writing, then write LF.

    An unescaped '&' fails the whole document, and a browser shows that as an
    empty image rather than an error. LF always, so a Windows checkout and the
    Linux runner produce the same bytes.
    """
    # Entity-expansion attacks need a DTD, and nothing here ever writes one.
    if "<!" in content:
        raise SystemExit(f"{path.name}: unexpected DTD in generated output")
    try:
        ElementTree.fromstring(content)
    except ElementTree.ParseError as e:
        raise SystemExit(f"{path.name}: invalid XML at {e.position}: {e}") from e
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    print(f"  {path.name:<28} {len(content) / 1024:6.1f} KB")
