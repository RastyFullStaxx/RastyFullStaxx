"""Draw the stack groups and the link buttons. Run by hand after editing either.

    python scripts/make_cards.py

Logo paths come from Simple Icons (CC0), stored in icons.json by slug.
"""
import json
from pathlib import Path

from svgkit import CARD_W, COL2, GAP, OUT, THEMES, base_style, document, escape, smooth_rect, write

ICONS = json.loads((Path(__file__).parent / "icons.json").read_text(encoding="utf-8"))

STACK = {
    "ai": ("AI", [("Claude API", "claude"), ("LangGraph", "langgraph"),
            ("PyTorch", "pytorch"), ("Transformers", "huggingface"),
            ("scikit-learn", "scikitlearn"), ("Qdrant", "qdrant")]),
    "cloud": ("Cloud", [("Google Cloud", "googlecloud"), ("Docker", "docker"),
            ("GitHub Actions", "githubactions"), ("Linux", "linux"),
            ("AWS", "amazonwebservices"), ("Vercel", "vercel")]),
    "backend": ("Backend", [("Node.js", "nodedotjs"), ("Laravel", "laravel"),
            ("FastAPI", "fastapi"), ("Hono", "hono"),
            ("Express", "express"), ("Prisma", "prisma")]),
    "data": ("Data", [("PostgreSQL", "postgresql"), ("MySQL", "mysql"),
            ("SQLite", "sqlite"), ("MongoDB", "mongodb"),
            ("Redis", "redis"), ("NumPy", "numpy")]),
    "frontend": ("Frontend", [("React", "react"), ("Next.js", "nextdotjs"),
            ("Svelte", "svelte"), ("Vue", "vuedotjs"),
            ("Tailwind CSS", "tailwindcss"), ("Vite", "vite")]),
    "languages": ("Code", [("TypeScript", "typescript"), ("Python", "python"),
            ("JavaScript", "javascript"), ("PHP", "php"),
            ("C# and .NET", "csharp"), ("Java", "openjdk")]),
}

LINKS = [("email", "Email me", True), ("portfolio", "Portfolio", False),
         ("linkedin", "LinkedIn", False), ("reallife", "Real LIFE", False)]


def draw_stack(theme: str, title: str, items: list[tuple[str, str]]) -> str:
    c = THEMES[theme]
    body = [f'<text class="b" x="{GAP}" y="20" font-size="15">{escape(title)}</text>']
    for i, (name, slug) in enumerate(items):
        x, y = (GAP, COL2 - 20)[i % 2], 52 + i // 2 * 30
        body.append(f'<path transform="translate({x} {y - 14.5}) scale(.75)" fill="{c["dim"]}" d="{ICONS[slug]}"/>'
                    f'<text x="{x + 28}" y="{y}" font-size="15">{escape(name)}</text>')
    rows = (len(items) + 1) // 2
    return document(CARD_W, 44 + rows * 30, base_style(theme), "".join(body),
                f"{title}: " + ", ".join(n for n, _ in items) + ".")


def draw_link(theme: str, label: str, primary: bool) -> str:
    c = THEMES[theme]
    fill, ink = (c["accent"], c["on"]) if primary else (c["card"], c["fg"])
    return document(136, 52, base_style(theme) + f".i{{fill:{ink};text-anchor:middle}}",
                    f'<path d="{smooth_rect(4, 4, 128, 44, 12)}" fill="{fill}"/>'
                    f'<text class="b i" x="68" y="31" font-size="15">{escape(label)}</text>', label)


def main() -> None:
    for theme in THEMES:
        for key, (title, items) in STACK.items():
            write(OUT / f"stack-{key}-{theme}.svg", draw_stack(theme, title, items))
        for key, label, primary in LINKS:
            write(OUT / f"link-{key}-{theme}.svg", draw_link(theme, label, primary))


if __name__ == "__main__":
    main()
