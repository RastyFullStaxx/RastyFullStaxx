"""Cut the three Archivo weights the page uses down to small woff2 files.

Every SVG carries its own copy of its fonts, because an SVG shown in an <img>
cannot load anything. Needs fonttools and brotli. Run once, with the variable
font from https://github.com/google/fonts/tree/main/ofl/archivo :

    python scripts/subset_fonts.py Archivo[wdth,wght].ttf
"""
import sys

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

from svgkit import FONTS

LATIN = "".join(map(chr, range(0x20, 0x7F)))
CUTS = {                    # name: (width, weight, characters)
    "archivo-text": (100, 500, LATIN),
    "archivo-bold": (108, 680, LATIN),
    "archivo-display": (125, 760, "0123456789,"),
}


def main(source: str) -> None:
    for name, (width, weight, chars) in CUTS.items():
        font = instantiateVariableFont(TTFont(source), {"wdth": width, "wght": weight})
        options = Options(flavor="woff2", hinting=False, layout_features=["kern"])
        sub = Subsetter(options)
        sub.populate(text=chars)
        sub.subset(font)
        font.flavor = "woff2"
        font.save(FONTS / f"{name}.woff2")
        print(f"  {name}  {(FONTS / f'{name}.woff2').stat().st_size / 1024:.1f} KB")
    # The lettering on the Blender models.
    instantiateVariableFont(TTFont(source), {"wdth": 106, "wght": 620}).save(FONTS / "archivo-sign.ttf")


if __name__ == "__main__":
    main(sys.argv[1])
