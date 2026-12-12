"""Logo neon como SVG vectorial real: glifos de Neonderthaw/Sacramento
convertidos a paths (fontTools) + glow con filtros SVG. Sin raster."""

import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

BASE = Path(__file__).resolve().parent
REPO = BASE.parents[1]
FONT_NEON = str(BASE / "fonts" / "Neonderthaw-Regular.ttf")
FONT_SCRIPT = str(BASE / "fonts" / "Sacramento-Regular.ttf")
W, H = 1200, 960
OUT = (
    sys.argv[1] if len(sys.argv) > 1 else str(REPO / "frontend" / "public" / "logo.svg")
)


def text_paths(
    font_path: str, text: str, size_px: float, cx: float, baseline: float
) -> str:
    data = Path(font_path).read_bytes()
    face = hb.Face(data)
    hbfont = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hbfont, buf)
    infos = buf.glyph_infos
    poss = buf.glyph_positions
    scale = size_px / face.upem
    total = sum(p.x_advance for p in poss) * scale
    x = cx - total / 2
    tt = TTFont(font_path)
    glyphs = tt.getGlyphSet()
    order = tt.getGlyphOrder()
    parts = []
    for info, pos in zip(infos, poss):
        name = order[info.codepoint]
        pen = SVGPathPen(glyphs)
        tpen = TransformPen(
            pen,
            (
                scale,
                0,
                0,
                -scale,
                x + pos.x_offset * scale,
                baseline - pos.y_offset * scale,
            ),
        )
        glyphs[name].draw(tpen)
        d = pen.getCommands()
        if d:
            parts.append(f'<path d="{d}"/>')
        x += pos.x_advance * scale
    return "".join(parts)


def swoosh(d: str, color: str, width: float = 7) -> str:
    return (
        f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
        f'stroke-linecap="round" filter="url(#{color})"/>'
    )


def main():
    filters = ""
    for name, blur, slope in (
        ("cyan", 5, 0.6),
        ("pink", 5, 0.6),
        ("yellow", 4, 0.7),
        ("yellow-sm", 2.2, 0.8),
    ):
        filters += (
            f'<filter id="{name}" x="-60%" y="-60%" width="220%" height="220%">'
            f'<feGaussianBlur stdDeviation="{blur}" result="b"/>'
            f'<feComponentTransfer in="b" result="b2">'
            f'<feFuncA type="linear" slope="{slope}"/></feComponentTransfer>'
            f'<feMerge><feMergeNode in="b2"/><feMergeNode in="b2"/>'
            f'<feMergeNode in="SourceGraphic"/></feMerge></filter>'
        )
    crown = (
        '<path d="M470,185 L470,98 L538,152 L600,72 L662,152 L730,98 L730,185 Z" '
        'fill="#3f1d02" fill-opacity="0.9" stroke="#facc15" stroke-width="6" stroke-linejoin="round" filter="url(#yellow)"/>'
        '<path d="M470,198 Q600,238 730,198" fill="none" stroke="#facc15" stroke-width="6" '
        'stroke-linecap="round" filter="url(#yellow)"/>'
        '<circle cx="470" cy="90" r="10" fill="#fef9c3" stroke="#facc15" stroke-width="4" filter="url(#yellow)"/>'
        '<circle cx="600" cy="64" r="11" fill="#fef9c3" stroke="#facc15" stroke-width="4" filter="url(#yellow)"/>'
        '<circle cx="730" cy="90" r="10" fill="#fef9c3" stroke="#facc15" stroke-width="4" filter="url(#yellow)"/>'
    )
    bolirana = text_paths(FONT_NEON, "Bolirana", 235, 590, 445)
    losbros = text_paths(FONT_NEON, "Los Bros", 235, 590, 665)
    tagline = text_paths(FONT_SCRIPT, "Buenas Bebidas · Mejores Amigos", 68, 600, 795)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<title>Bolirana Los Bros — logo neón reconstruido</title>
<defs>{filters}</defs>
<rect x="6" y="6" width="{W - 12}" height="{H - 12}" rx="52" fill="#0a0a0c"/>
{crown}
<g fill="#0ea5e9" fill-opacity="0.9" stroke="#bae6fd" stroke-width="1.2" filter="url(#cyan)">{bolirana}</g>
<g fill="#ec4899" fill-opacity="0.9" stroke="#fbcfe8" stroke-width="1.2" filter="url(#pink)">{losbros}</g>
<g fill="#fde047" filter="url(#yellow-sm)">{tagline}</g>
{swoosh("M880,122 Q1030,92 1145,132", "#38bdf8")}
{swoosh("M890,158 Q1035,128 1150,168", "#f472b6")}
{swoosh("M900,194 Q1040,164 1155,204", "#facc15")}
{swoosh("M430,482 Q600,512 775,482", "#facc15")}
{swoosh("M835,482 Q975,508 1105,478", "#facc15")}
{swoosh("M175,700 Q315,726 455,698", "#f472b6")}
{swoosh("M715,700 Q875,728 1035,698", "#facc15")}
{swoosh("M250,872 Q600,932 950,872", "#facc15", 8)}
</svg>'''
    # Las primeras 3 swooshes usan el color como id de filtro: normalizar nombres.
    svg = (
        svg.replace("url(#38bdf8)", "url(#cyan)")
        .replace("url(#f472b6)", "url(#pink)")
        .replace("url(#facc15)", "url(#yellow)")
    )
    Path(OUT).write_text(svg)
    print("saved", OUT, len(svg))


if __name__ == "__main__":
    main()
