"""Shared text layer for every SVG on the profile.

The materials (metal plates, thread, worn print, scenes) are painted by textures.py and
embedded as images; this module draws what goes on top: a condensed display face (Anton,
OFL, embedded) with hard outlines, small sans text, slanted tags, flat game-style coins,
and the animations. Glow and the gold gradient are for accents only.

Only the Python standard library is used (the daily stats workflow imports this).
"""
from __future__ import annotations

import base64
import math
import os
from html import escape

SUBJECT_ID = "64-TRB-0217"

# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------
COPPER_LO = "#5a3519"
RED = "#b3261e"
RED_DIM = "#5e1812"
RED_HI = "#e0472f"
AMBER = "#f2b630"
CREAM = "#ecdfc6"
MUTED = "#9b8a74"
OUTLINE = "#120804"

DISPLAY = "Anton,Impact,'Arial Narrow Bold','Arial Narrow',sans-serif"
SANS = "'Segoe UI',Inter,'Helvetica Neue',Helvetica,Arial,sans-serif"

_FONT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "anton-subset.woff")


def _font_face() -> str:
    try:
        with open(_FONT_PATH, "rb") as handle:
            data = base64.b64encode(handle.read()).decode()
    except OSError:
        return ""  # falls back to Impact & co.
    return f"@font-face{{font-family:'Anton';src:url(data:font/woff;base64,{data}) format('woff')}}"


CSS = f"""{_font_face()}
.d{{font-family:{DISPLAY};text-transform:uppercase}}
.s{{font-family:{SANS}}}
.cr{{shape-rendering:crispEdges}}
.lamp{{animation:lamp 2.6s steps(1) infinite}}
@keyframes lamp{{0%,100%{{opacity:1}}44%{{opacity:.15}}50%{{opacity:1}}56%{{opacity:.15}}62%{{opacity:1}}}}
.sweep{{animation:sweep 6s steps(30) infinite}}
@keyframes sweep{{from{{transform:translateY(0)}}to{{transform:translateY(var(--h))}}}}
.roll{{animation:roll 2.6s linear infinite}}
@keyframes roll{{from{{transform:translateY(0)}}to{{transform:translateY(var(--h))}}}}
.flip{{animation:flip 6s ease-in-out infinite;transform-box:fill-box;transform-origin:center}}
@keyframes flip{{0%,84%,100%{{transform:scaleX(1)}}88%{{transform:scaleX(.04)}}92%{{transform:scaleX(1)}}}}
.gl{{opacity:0;animation:gl 5s steps(1) infinite}}
@keyframes gl{{0%,89%,100%{{opacity:0;transform:none}}90%{{opacity:1;transform:translateX(var(--dx))}}92%{{transform:translateX(calc(var(--dx) * -.6))}}94%{{transform:translateX(calc(var(--dx) * .3))}}95%{{opacity:0}}}}
.rise{{animation:rise 6s linear infinite}}
@keyframes rise{{0%{{transform:translate(0,0);opacity:0}}15%{{opacity:1}}70%{{opacity:.8}}100%{{transform:translate(var(--dx),var(--dy));opacity:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
"""

DEFS = """
<filter id="glow-soft" x="-40%" y="-40%" width="180%" height="180%">
  <feGaussianBlur in="SourceGraphic" stdDeviation="2" result="b"/>
  <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#ffe07a"/><stop offset=".55" stop-color="#f2b630"/><stop offset="1" stop-color="#e0701e"/>
</linearGradient>
"""


def e(text) -> str:
    return escape(str(text))


def doc(width: int, height: int, title: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{e(title)}">'
        f"<title>{e(title)}</title><style>{CSS}</style><defs>{DEFS}</defs>\n"
        f"{body}\n</svg>\n"
    )


def display_width(text: str, size: float) -> float:
    return len(text) * size * 0.47


# --------------------------------------------------------------------------
# Text
# --------------------------------------------------------------------------
def display(x, y, text, size, fill=CREAM, anchor="start", spacing=0.5, extra="") -> str:
    """Condensed display text with a hard outline and a hard drop shadow."""
    common = (
        f'x="{x}" y="{y}" class="d" font-size="{size}" text-anchor="{anchor}" '
        f'letter-spacing="{spacing}" {extra}'
    )
    stroke = max(size * 0.1, 2)
    return (
        f'<text {common} transform="translate(2 3)" fill="#000" opacity=".6" '
        f'stroke="#000" stroke-width="{stroke:.1f}">{e(text)}</text>'
        f'<text {common} fill="{fill}" stroke="{OUTLINE}" stroke-width="{stroke:.1f}" '
        f'stroke-linejoin="miter" paint-order="stroke">{e(text)}</text>'
    )


def small(x, y, text, size=12, fill=MUTED, anchor="start", extra="") -> str:
    return (
        f'<text x="{x}" y="{y}" class="s" font-size="{size}" fill="{fill}" '
        f'text-anchor="{anchor}" {extra}>{e(text)}</text>'
    )


# --------------------------------------------------------------------------
# Coins: flat and cel-shaded like the game's coin sprites (octagon, nested bevelled rings)
# --------------------------------------------------------------------------
TIERS = {  # dark, face, light
    "black": ("#141317", "#34333a", "#6e6c76"),
    "blue": ("#121c5c", "#2b46c4", "#7a95ff"),
    "sky": ("#0b4170", "#1c8ad0", "#86d4ff"),
    "orange": ("#5c1d05", "#d0561a", "#ffa257"),
}


def octagon(cx, cy, r) -> str:
    """Points of a flat-topped octagon."""
    return " ".join(f"{cx + r * math.cos(math.radians(22.5 + 45 * i)):.1f},"
                    f"{cy + r * math.sin(math.radians(22.5 + 45 * i)):.1f}" for i in range(8))


def coin(cx, cy, r, tier="orange", emblem="", glow=True, flip=False) -> str:
    """Flat coin: outer rim bevel (lit top-left), a sunken inner ring, and an optional emblem
    path (drawn in a -1..1 box) engraved in the dark tone. flip=True tosses it every few seconds."""
    dark, face, light = TIERS[tier]
    o = r * 0.035  # bevel offset
    parts = [
        f'<polygon points="{octagon(cx + r * .06, cy + r * .1, r)}" fill="#000" opacity=".5"/>',
        f'<polygon points="{octagon(cx, cy, r)}" fill="{light}" opacity=".75" filter="url(#glow-soft)"/>' if glow else "",
        f'<polygon points="{octagon(cx, cy, r)}" fill="{dark}" stroke="{OUTLINE}" stroke-width="{max(r * .05, 1):.1f}"/>',
        f'<polygon points="{octagon(cx - o, cy - o, r * .93)}" fill="{light}"/>',
        f'<polygon points="{octagon(cx + o * .4, cy + o * .4, r * .89)}" fill="{face}"/>',
        f'<polygon points="{octagon(cx, cy, r * .72)}" fill="{dark}"/>',
        f'<polygon points="{octagon(cx + o, cy + o, r * .68)}" fill="{light}" opacity=".8"/>',
        f'<polygon points="{octagon(cx, cy, r * .65)}" fill="{face}"/>',
    ]
    if emblem:
        parts.append(f'<path d="{emblem}" fill="{dark}" fill-rule="evenodd" '
                     f'transform="translate({cx:.1f} {cy:.1f}) scale({r * .56:.2f})"/>')
    cls = ' class="flip"' if flip else ""
    return f'<g{cls}>{"".join(parts)}</g>'


def tag(x, y, text, size=13, fill=RED, color=CREAM) -> str:
    """Slanted red label tag."""
    w = display_width(text, size) + 22
    h = size + 10
    k = h * 0.35
    return (
        f'<polygon points="{x + k:.1f},{y} {x + w + k:.1f},{y} {x + w:.1f},{y + h} {x},{y + h}" '
        f'fill="{fill}" stroke="{OUTLINE}" stroke-width="1.5"/>'
        + f'<text x="{x + w / 2 + k / 2:.1f}" y="{y + h - 6:.1f}" class="d" font-size="{size}" '
        f'fill="{color}" text-anchor="middle" letter-spacing=".6">{e(text)}</text>'
    )
