#!/usr/bin/env python3
"""Render the static profile SVGs: hero ID card, project cards, stack panel, section bars.

Edit PROFILE below, then run (needs Pillow, for the avatar):
    python scripts/render_dossier.py
and commit what it writes to assets/.
The live activity panel comes from generate_stats_card.py instead.
"""
from __future__ import annotations

import math
import os
import random
import sys
import textwrap
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dossier_style import (  # noqa: E402
    AMBER, BG, COPPER_LO, CREAM, MUTED, OUTLINE, PAPER, RED, RED_DIM, RED_HI,
    STEEL, STEEL_DK, SUBJECT_ID, THREAD, coin, desk, display, display_width,
    doc, e, image_data, plate, seal, small, stitched, tag,
)

PROFILE = {
    "name": "ARIF ABDURRAHMAN SIDDIQ",
    "alias": "TROMBOLON",
    "level": "013",  # public repos; bump when it changes
    "avatar": "https://github.com/TromBoloN.png?size=460",
    "quote": "Usually builds for the web. Getting into system architecture.",
    "slogan": "MOSTLY BACKEND, SOMETIMES MAPS",
    "monogram": "T",
    "ring": ["PYTHON", "DJANGO", "NEXT.JS", "SUPABASE", "POSTGRES", "FASTAPI", "LEAFLET"],
    "projects": [
        {"file": "project-01.svg", "art": "podium", "active": True,
         "title": "MIT-WEEK 2026", "sub": "COMPETITION PORTAL",
         "desc": "Submission, judging and showcase platform for the MIT-WEEK 2026 web dev competition. "
                 "Blind scoring on a weighted rubric; results sealed in the database.",
         "stack": "NEXT.JS · SUPABASE · POSTGRESQL · TAILWIND"},
        {"file": "project-02.svg", "art": "leaf", "active": False,
         "title": "FOLIUM", "sub": "CLASSES & MONEY",
         "desc": "All-in-one app for students to manage classes and finances, with decent customization.",
         "stack": "NEXT.JS · SUPABASE · TYPESCRIPT · TAILWIND"},
        {"file": "project-03.svg", "art": "qr", "active": False,
         "title": "PEMESANAN", "sub": "MAKANAN DIGITAL",
         "desc": "Order by scanning the QR code on the table. Cashier panel and an Indonesian recommendation "
                 "chatbot. I designed the database and the whole Django backend.",
         "stack": "DJANGO · PYTHON · REST API"},
        {"file": "project-04.svg", "art": "map", "active": False,
         "title": "WEBGIS KALTIM", "sub": "POWER PLANT MAP",
         "desc": "Power plants of Kalimantan on a Leaflet map with a renewable-share choropleth, "
                 "search, filters and CSV export. Team project, Universitas Mulawarman.",
         "stack": "REACT · FASTAPI · POSTGRESQL · LEAFLET"},
    ],
    "stack": [
        ("orange", "LANGUAGES", "PYTHON · TYPESCRIPT · JAVASCRIPT · PHP · C++"),
        ("sky", "FRONTEND", "NEXT.JS · REACT · TAILWIND · SHADCN/UI · VITE"),
        ("blue", "BACKEND", "DJANGO · FASTAPI · LARAVEL · REST API"),
        ("black", "DATA", "POSTGRESQL · SUPABASE · SQLITE · PANDAS"),
        ("black", "MAPS", "LEAFLET · TURF.JS · GEOPANDAS"),
        ("black", "TOOLS", "GIT · GITHUB ACTIONS · VERCEL · VS CODE"),
    ],
}

W = 860
GOLD = "url(#gold)"


# --------------------------------------------------------------------------
# Project art (drawn into any box, so banners and cards share it)
# --------------------------------------------------------------------------
def art_podium(x, y, w, h) -> str:
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#120d1c"/>']
    for i, dx in enumerate((-0.3, 0, 0.3)):
        bx = x + w / 2 + dx * w
        out.append(f'<polygon points="{bx - 5:.0f},{y} {bx + 5:.0f},{y} {bx + h * .5:.0f},{y + h} {bx - h * .5:.0f},{y + h}" '
                   f'fill="{AMBER}" opacity="{.22 if i == 1 else .1}"/>')
    base, s = y + h - 4, h / 100
    for dx, ph in ((-0.16, 38), (0, 60), (0.16, 26)):
        pw = w * 0.14
        px = x + w / 2 + dx * w - pw / 2
        out.append(f'<rect x="{px:.0f}" y="{base - ph * s:.0f}" width="{pw:.0f}" height="{ph * s:.0f}" fill="#2c2238" stroke="#000" stroke-width="1.5"/>')
    out.append(f'<rect x="{x}" y="{base}" width="{w}" height="4" fill="#000"/>')
    return "".join(out)


def art_leaf(x, y, w, h) -> str:
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#0f1a12"/>']
    for gx in range(int(x), int(x + w), 14):  # ledger paper
        out.append(f'<path d="M{gx} {y}V{y + h}" stroke="#1d3122" stroke-width="1"/>')
    cx, cy, r = x + w * .7, y + h * .55, h * .62
    out.append(f'<path d="M{cx - r:.0f} {cy + r * .4:.0f}Q{cx - r * .2:.0f} {cy - r * 1.1:.0f} {cx + r:.0f} {cy - r * .5:.0f}'
               f'Q{cx + r * .3:.0f} {cy + r * .9:.0f} {cx - r:.0f} {cy + r * .4:.0f}Z" fill="#3f7a3a" stroke="#000" stroke-width="2"/>')
    out.append(f'<path d="M{cx - r:.0f} {cy + r * .4:.0f}L{cx + r:.0f} {cy - r * .5:.0f}" stroke="#a9d27a" stroke-width="1.5"/>')
    for t in (0.25, 0.45, 0.65):
        vx, vy = cx - r + 2 * r * t, cy + r * .4 - r * .9 * t
        out.append(f'<path d="M{vx:.0f} {vy:.0f}l{r * .18:.0f} {-r * .35:.0f}M{vx:.0f} {vy:.0f}l{r * .3:.0f} {r * .12:.0f}" stroke="#a9d27a" stroke-width="1"/>')
    for i, bh in enumerate((0.3, 0.5, 0.42, 0.7)):  # little finance bars
        out.append(f'<rect x="{x + w * .42 + i * 12:.0f}" y="{y + h - 8 - h * bh * .6:.0f}" width="8" height="{h * bh * .6:.0f}" fill="#c9b458"/>')
    return "".join(out)


def art_qr(x, y, w, h) -> str:
    rng = random.Random(64)
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#2a0c0a"/>']
    n = 21
    cell = (h - 12) / n
    ox, oy = x + w - n * cell - 10, y + 6
    out.append(f'<rect x="{ox - 4:.1f}" y="{oy - 4:.1f}" width="{n * cell + 8:.1f}" height="{n * cell + 8:.1f}" fill="{PAPER}"/>')
    cells = []
    for r in range(n):
        for c in range(n):
            fr = [(r0, c0) for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)) if r0 <= r < r0 + 7 and c0 <= c < c0 + 7]
            if fr:
                rr, cc = r - fr[0][0], c - fr[0][1]
                on = rr in (0, 6) or cc in (0, 6) or (2 <= rr <= 4 and 2 <= cc <= 4)
            else:
                on = rng.random() < .48
            if on:
                cells.append(f'<rect x="{ox + c * cell:.1f}" y="{oy + r * cell:.1f}" width="{cell + .3:.1f}" height="{cell + .3:.1f}"/>')
    out.append(f'<g fill="#140806">{"".join(cells)}</g>')
    out.append(f'<rect class="sweep" style="--h:{n * cell:.0f}px" x="{ox - 8:.0f}" y="{oy}" width="{n * cell + 16:.0f}" height="2" fill="{RED_HI}" filter="url(#glow-soft)"/>')
    return "".join(out)


def art_map(x, y, w, h) -> str:
    rng = random.Random(14)
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#2a0806"/>']
    cx, cy = x + w * .6, y + h / 2
    for ring in (0.2, 0.42, 0.66, 0.92, 1.25):
        pts = []
        for k in range(9):
            a = k * 2 * math.pi / 9 + ring
            rad = ring * h * rng.uniform(.85, 1.15)
            pts.append(f"{cx + rad * math.cos(a) * 1.5:.0f},{cy + rad * math.sin(a):.0f}")
        out.append(f'<polygon points="{" ".join(pts)}" fill="none" stroke="{RED}" stroke-width="1.2" opacity=".8"/>')
    for k, (px, py) in enumerate(((-.25, -.2), (.15, -.28), (.02, .1), (.3, .22), (-.12, .3))):
        mx, my = cx + px * w, cy + py * h
        cls = ' class="lamp"' if k == 2 else ""
        out.append(f'<rect{cls} x="{mx - 4:.0f}" y="{my - 4:.0f}" width="8" height="8" fill="{RED_HI}" stroke="#000" '
                   f'stroke-width="1.5" transform="rotate(45 {mx:.0f} {my:.0f})" filter="url(#glow-soft)"/>')
    return "".join(out)


def art_empty(x, y, w, h) -> str:
    rng = random.Random(5)
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#0d0d10"/>']
    for _ in range(26):  # static
        sy = y + rng.uniform(0, h)
        out.append(f'<rect x="{x + rng.uniform(0, w * .6):.0f}" y="{sy:.0f}" width="{rng.uniform(10, w * .5):.0f}" height="{rng.choice((1, 1, 2))}" fill="#fff" opacity="{rng.uniform(.04, .16):.2f}"/>')
    out.append(f'<polygon points="{x},{y + h - 10} {x + w},{y + h - 22} {x + w},{y + h - 14} {x},{y + h - 2}" fill="#7d6230" opacity=".35"/>')
    return "".join(out)


ARTS = {"podium": art_podium, "leaf": art_leaf, "qr": art_qr, "map": art_map, "empty": art_empty}
_uid = iter(range(1, 999))


def boxed_art(kind, x, y, w, h) -> str:
    cid = f"a{next(_uid)}"
    return (f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>'
            f'<g clip-path="url(#{cid})">{ARTS[kind](x, y, w, h)}'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#tone)" opacity=".5"/></g>')


# --------------------------------------------------------------------------
# Hero: ID card + film strip of five banners
# --------------------------------------------------------------------------
def banner(project: dict | None, x, y, w, h, index: int) -> str:
    out = [boxed_art(project["art"] if project else "empty", x, y, w, h)]
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{OUTLINE}" stroke-width="2"/>')
    if project is None:
        out.append(display(x + w / 2, y + h / 2 + 3, "SLOT VACANT", 18, "#6d6a72", "middle", 2))
        out.append(small(x + w / 2, y + h / 2 + 18, "awaiting next project", 9, "#55525a", "middle"))
        return "".join(out)
    active = project["active"]
    fill = GOLD if active else CREAM
    glow = ' filter="url(#glow-soft)"' if active else ""
    out.append(f'<g{glow}>{display(x + 12, y + h / 2 + 6, project["title"], 22 if len(project["title"]) < 12 else 18, fill, spacing=1)}</g>')
    out.append(display(x + 13, y + h / 2 + 20, project["sub"], 9.5, AMBER if active else MUTED, spacing=1.5))
    out.append(tag(x + w - 34, y + 5, f"{index:02d}", 10, RED))
    return "".join(out)


def collage(x0, y0, w, h, seed=8) -> str:
    rng = random.Random(seed)
    kinds = ("red", "paper", "slash", "steel", "red", "paper", "slash", "film")
    out = []
    for i in range(16):
        kind = kinds[i % len(kinds)]
        pw, ph = rng.uniform(70, 150), rng.uniform(50, 120)
        edge = i % 4
        px = x0 + (rng.uniform(-30, 60) if edge == 0 else rng.uniform(w - 140, w - 40) if edge == 1 else rng.uniform(0, w - 100))
        py = y0 + (rng.uniform(-30, 40) if edge == 2 else rng.uniform(h - 110, h - 20) if edge == 3 else rng.uniform(0, h - 80))
        rot = rng.uniform(-14, 14)
        inner = {
            "red": f'<rect width="{pw:.0f}" height="{ph:.0f}" fill="{RED}"/><rect width="{pw:.0f}" height="{ph:.0f}" fill="url(#tone)"/>',
            "paper": f'<rect width="{pw:.0f}" height="{ph:.0f}" fill="{PAPER}"/>' + "".join(
                f'<rect x="8" y="{10 + k * 9}" width="{rng.uniform(20, pw - 16):.0f}" height="3" fill="#9a8f7c"/>' for k in range(int(ph / 9) - 1)),
            "slash": f'<rect width="{pw:.0f}" height="{ph:.0f}" fill="#141218"/>' + "".join(
                f'<path d="M{k * 18} {ph:.0f}L{k * 18 + 40} 0" stroke="{CREAM}" stroke-width="{rng.choice((1, 2, 4))}" opacity=".5"/>' for k in range(int(pw / 18))),
            "steel": f'<rect width="{pw:.0f}" height="{ph:.0f}" fill="#2b3a8c"/><rect width="{pw:.0f}" height="{ph:.0f}" fill="url(#tone)" opacity=".8"/>',
            "film": f'<rect width="{pw:.0f}" height="{ph:.0f}" fill="#1b1b1f"/>' + "".join(
                f'<rect x="{6 + k * 12}" y="4" width="6" height="5" fill="#55535c"/><rect x="{6 + k * 12}" y="{ph - 9:.0f}" width="6" height="5" fill="#55535c"/>' for k in range(int(pw / 12) - 1)),
        }[kind]
        out.append(f'<g transform="translate({px:.0f} {py:.0f}) rotate({rot:.1f})" stroke="#000" stroke-width="1.5">'
                   f'{inner}<rect width="{pw:.0f}" height="{ph:.0f}" fill="none" stroke="#000" stroke-width="2"/></g>')
    return "".join(out)


def fetch_avatar() -> bytes | None:
    try:
        req = urllib.request.Request(PROFILE["avatar"], headers={"User-Agent": "profile-renderer"})
        with urllib.request.urlopen(req, timeout=20) as response:
            return response.read()
    except OSError as err:
        print(f"avatar download failed ({err}); drawing without it", file=sys.stderr)
        return None


def render_hero() -> str:
    h = 448
    out = [desk(W, h, seed=21)]

    # ---- header strip
    out.append(f'<polygon points="14,14 548,14 562,28 562,56 14,56" fill="#0e0d11" stroke="#000" stroke-width="2"/>')
    out.append(f'<rect x="14" y="54" width="548" height="3" fill="{COPPER_LO}"/>')
    out.append(display(26, 48, "LV", 14, CREAM, extra='font-style="italic"'))
    out.append(display(46, 50, PROFILE["level"], 30, CREAM, spacing=1))
    out.append(display(112, 48, "NO.", 13, MUTED, extra='font-style="italic"'))
    out.append(display(136, 48, SUBJECT_ID, 20, CREAM, spacing=1, extra='font-style="italic"'))
    out.append(f'<clipPath id="logo"><polygon points="300,18 544,18 556,30 556,52 300,52"/></clipPath>'
               f'<g clip-path="url(#logo)">{collage(296, 10, 270, 50, seed=3)}'
               f'<rect x="300" y="18" width="260" height="36" fill="#000" opacity=".45"/></g>')
    out.append(f'<g filter="url(#glow-soft)">{display(548, 47, PROFILE["alias"], 26, GOLD, "end", 2)}</g>')

    # ---- ID card with stitched border
    cx0, cy0, cw, ch = 14, 64, 548, 370
    out.append(stitched(cx0, cy0, cw, ch, band=14, seed=2))
    ix, iy, iw, ih = cx0 + 14, cy0 + 14, cw - 28, ch - 28
    out.append(f'<clipPath id="card"><rect x="{ix}" y="{iy}" width="{iw}" height="{ih}"/></clipPath>'
               f'<g clip-path="url(#card)">{collage(ix, iy, iw, ih)}</g>')
    ccx, ccy, r = cx0 + cw / 2 + 10, cy0 + ch / 2 - 6, 132
    out.append(f'<circle cx="{ccx}" cy="{ccy}" r="{r + 14}" fill="none" stroke="{RED_HI}" stroke-width="5" opacity=".6" filter="url(#glow)"/>')
    out.append(f'<circle cx="{ccx}" cy="{ccy}" r="{r + 9}" fill="{PAPER}" stroke="#000" stroke-width="2"/>')
    out.append(f'<circle cx="{ccx}" cy="{ccy}" r="{r + 4}" fill="none" stroke="{THREAD}" stroke-width="2.2" stroke-dasharray="9 5"/>')
    out.append(f'<circle cx="{ccx}" cy="{ccy}" r="{r}" fill="#0b0a0c" stroke="#000" stroke-width="3"/>')
    avatar = fetch_avatar()
    if avatar:
        out.append(f'<clipPath id="face"><circle cx="{ccx}" cy="{ccy}" r="{r - 2}"/></clipPath>'
                   f'<g clip-path="url(#face)"><image href="{image_data(avatar, (2 * r, 2 * r), ink=True)}" '
                   f'x="{ccx - r}" y="{ccy - r}" width="{2 * r}" height="{2 * r}"/>'
                   f'<rect x="{ccx - r}" y="{ccy - r}" width="{2 * r}" height="{2 * r}" fill="url(#tone)" opacity=".35"/></g>')
    else:
        out.append(seal(ccx, ccy, 80, PROFILE["monogram"], PROFILE["ring"]))

    # seal coin and caption bar
    out.append(seal(cx0 + 74, cy0 + ch - 66, 52, PROFILE["monogram"], PROFILE["ring"]))
    bx, by, bw = cx0 + 140, cy0 + ch - 66, cw - 168
    out.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="44" fill="#000" opacity=".8" stroke="{COPPER_LO}"/>')
    out.append(display(bx + 12, by + 18, PROFILE["name"], 12, AMBER, spacing=1.5))
    out.append(small(bx + 12, by + 35, PROFILE["quote"], 13, CREAM))
    out.append(f'<polygon class="lamp" points="{bx + bw - 22},{by + 26} {bx + bw - 10},{by + 26} {bx + bw - 16},{by + 36}" fill="{CREAM}"/>')

    # ---- film strip
    sx, sy, sw, sh = 574, 14, 240, 420
    out.append(f'<rect x="{sx + 3}" y="{sy + 5}" width="{sw}" height="{sh}" fill="#000" opacity=".5"/>')
    out.append(f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" fill="{STEEL}" stroke="#000" stroke-width="2"/>')
    out.append(f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" fill="url(#tone)" opacity=".45"/>')
    for hx in (sx + 6, sx + sw - 16):
        for hy in range(sy + 10, sy + sh - 14, 18):
            out.append(f'<rect x="{hx}" y="{hy}" width="10" height="11" rx="1.5" fill="{STEEL_DK}" stroke="#000"/>')
    bx0, bw0, bh0, gap = sx + 26, sw - 52, 70, 12
    out.append(f'<rect x="{bx0 - 4}" y="{sy + 16}" width="{bw0 + 8}" height="{5 * bh0 + 4 * gap + 8}" fill="#15171c"/>')
    slots = PROFILE["projects"][:5] + [None] * (5 - len(PROFILE["projects"][:5]))
    for i, project in enumerate(slots):
        out.append(banner(project, bx0, sy + 20 + i * (bh0 + gap), bw0, bh0, i + 1))
    # slogan, vertical
    out.append(f'<g transform="translate({W - 18} {sy + 12}) rotate(90)">'
               f'{display(0, 0, PROFILE["slogan"], 19, CREAM, spacing=2)}</g>')
    return doc(W, h, f"ID card of {PROFILE['name'].title()} ({PROFILE['alias']}): {PROFILE['quote']} "
                     f"Projects: {', '.join(p['title'].title() for p in PROFILE['projects'])}.", "\n".join(out))


# --------------------------------------------------------------------------
# Below the card
# --------------------------------------------------------------------------
def render_section(title: str, code: str) -> str:
    h = 52
    out = [f'<rect width="{W}" height="{h}" fill="{BG}"/>',
           f'<rect x="0" y="24" width="{W}" height="6" fill="{COPPER_LO}"/><rect x="0" y="24" width="{W}" height="1.5" fill="#d39a5c" opacity=".6"/>',
           f'<polygon points="10,8 {30 + display_width(title, 22) + 40},8 {50 + display_width(title, 22) + 40},44 10,44" fill="#0e0d11" stroke="#000" stroke-width="2"/>',
           f'<rect x="10" y="8" width="6" height="36" fill="{RED}"/>',
           display(30, 36, title, 22, CREAM, spacing=1.5),
           display(W - 12, 20, code, 11, MUTED, "end", 1.5)]
    return doc(W, h, title.title(), "\n".join(out))


def render_project(project: dict, index: int) -> str:
    w, h = 426, 262
    out = [desk(w, h, seed=40 + index)]
    accent = dict(metal="#a07a22", hi="#f2c45a", lo="#5a4310") if project["active"] else {}
    svg, (ix, iy, iw, ih), _ = plate(6, 6, w - 14, h - 16, **accent)
    out.append(svg)
    out.append(boxed_art(project["art"], ix + 6, iy + 6, iw - 12, 92))
    out.append(f'<rect x="{ix + 6}" y="{iy + 97}" width="{iw - 12}" height="2" fill="{AMBER if project["active"] else "#d39a5c"}"/>')
    out.append(tag(ix + 12, iy + 12, f"{index:02d}", 12, RED))
    if project["active"]:
        out.append(tag(ix + iw - 120, iy + 12, "IN PROGRESS", 12, "#a07a22", "#1a1206"))
    fill = GOLD if project["active"] else CREAM
    glow = ' filter="url(#glow-soft)"' if project["active"] else ""
    out.append(f'<g{glow}>{display(ix + 14, iy + 134, project["title"], 28, fill, spacing=1)}</g>')
    out.append(display(ix + iw - 14, iy + 132, project["sub"], 11, AMBER if project["active"] else MUTED, "end", 1.5))
    for k, line in enumerate(textwrap.wrap(project["desc"], 58)[:3]):
        out.append(small(ix + 14, iy + 156 + k * 17, line, 12.5, CREAM, extra='opacity=".88"'))
    out.append(f'<rect x="{ix + 14}" y="{iy + ih - 30}" width="{iw - 28}" height="1.5" fill="{COPPER_LO}"/>')
    out.append(display(ix + 14, iy + ih - 11, project["stack"], 11.5, MUTED, spacing=1.2))
    out.append(display(ix + iw - 14, iy + ih - 11, "OPEN ▸", 12, AMBER, "end", 1.5))
    return doc(w, h, f"{project['title'].title()}: {project['desc']} Stack: {project['stack'].title()}.", "\n".join(out))


def render_stack() -> str:
    rows = PROFILE["stack"]
    h = 70 + len(rows) * 40
    out = [desk(W, h, seed=60)]
    svg, (ix, iy, iw, ih), _ = plate(14, 10, W - 28, h - 24)
    out.append(svg)
    for i, (tier, group, items) in enumerate(rows):
        y = iy + 34 + i * 40
        out.append(coin(ix + 34, y - 6, 14, tier, glow=tier != "black"))
        out.append(display(ix + 60, y, group, 15, AMBER, spacing=1.5))
        out.append(display(ix + 180, y, items, 17, CREAM, spacing=1))
        if i < len(rows) - 1:
            out.append(f'<rect x="{ix + 60}" y="{y + 14}" width="{iw - 84}" height="1" fill="{COPPER_LO}" opacity=".8"/>')
    return doc(W, h, "Stack: " + "; ".join(f"{g.title()}: {i.title()}" for _, g, i in rows), "\n".join(out))


# --------------------------------------------------------------------------
def main() -> None:
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
    out_dir = sys.argv[1] if len(sys.argv) > 1 else root
    os.makedirs(out_dir, exist_ok=True)
    files = {
        "hero.svg": render_hero(),
        "section-projects.svg": render_section("PROJECTS", "CASE FILES · 04 ACTIVE RECORDS"),
        "section-records.svg": render_section("RECORDS", "ACTIVITY · STACK"),
        "stack.svg": render_stack(),
    }
    for i, project in enumerate(PROFILE["projects"], 1):
        files[project["file"]] = render_project(project, i)
    for name, content in files.items():
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        print(f"Wrote {os.path.normpath(path)} ({len(content) // 1024} KB)")


if __name__ == "__main__":
    main()
