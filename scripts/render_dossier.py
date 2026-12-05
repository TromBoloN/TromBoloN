#!/usr/bin/env python3
"""Render the static profile art: hero ID card, project cards, stack panel, section bars,
plus the painted background of the live activity panel.

Edit PROFILE below, then run (needs numpy + Pillow, and internet for the avatar):
    python scripts/render_dossier.py [output dir]
and commit assets/ and scripts/baked/. Metal, paper, thread, coins and the project scenes are
painted by textures.py and baked to JPEG; the text on top stays SVG. The live numbers on the
activity panel come from generate_stats_card.py (daily workflow, standard library only).
"""
from __future__ import annotations

import os
import sys
import textwrap
import urllib.request

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import textures as tx  # noqa: E402
from dossier_style import (  # noqa: E402
    AMBER, COPPER_LO, CREAM, MUTED, RED, RED_HI, SUBJECT_ID, display, display_width, doc, small, tag,
)
from generate_stats_card import ACTIVITY_PLATES, BAKED, COIN_R, HEIGHT, RIM, WIDTH  # noqa: E402

PROFILE = {
    "name": "ARIF ABDURRAHMAN SIDDIQ",
    "alias": "TROMBOLON",
    "level": "013",  # public repos; bump when it changes
    "avatar": "https://github.com/TromBoloN.png?size=460",
    "quote": "Usually builds for the web. Getting into system architecture.",
    "slogan": "MOSTLY BACKEND, SOMETIMES MAPS",
    "monogram": "T",
    "ring": ["PYTHON", "DJANGO", "NEXT.JS", "SUPABASE", "POSTGRES", "FASTAPI", "LEAFLET"],
    "projects": [  # art: stage | desk | qr | map (painted scenes in textures.py)
        {"file": "project-01.svg", "art": "stage", "active": True,
         "title": "MIT-WEEK 2026", "sub": "COMPETITION PORTAL",
         "desc": "Submission, judging and showcase platform for the MIT-WEEK 2026 web dev competition. "
                 "Blind scoring on a weighted rubric; results sealed in the database.",
         "stack": "NEXT.JS · SUPABASE · POSTGRESQL · TAILWIND"},
        {"file": "project-02.svg", "art": "desk", "active": False,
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
    "stack": [  # coin tier, group, items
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
ARTS = {"stage": tx.stage_art, "desk": tx.desk_art, "qr": tx.qr_art, "map": tx.map_art, "static": tx.static_art}


def canvas(w, h, s, seed):
    return tx.machinery(round(w * s), round(h * s), s, seed)


def background(img, w, h, quality=84) -> str:
    return (f'<image href="{tx.to_jpeg_uri(img, quality)}" x="0" y="0" width="{w}" height="{h}" '
            f'preserveAspectRatio="none"/>')


def art_into(img, kind, box, s, seed, shade=False):
    """Paint a project scene into a recessed window; shade darkens the left side under a title."""
    x, y, w, h = box
    art = ARTS[kind](int(w * s), int(h * s), s, seed)
    if shade:
        u = np.linspace(0, 1, art.shape[1], dtype=np.float32)
        art = art * (1 - 0.65 * tx.smoothstep(0.9, 0.2, u))[None, :, None]
    return tx.recess(img, box, s, art)


def lamp(kind, box) -> str:
    """Live accent over a scene: a blinking Samarinda on the map, a scan line over the QR."""
    x, y, w, h = box
    if kind == "map":
        _, fx, fy = tx.CITIES[2]
        cx, cy = x + fx * w, y + fy * h
        return (f'<rect class="lamp" x="{cx - 3.5:.1f}" y="{cy - 3.5:.1f}" width="7" height="7" fill="#ffd9b0" '
                f'transform="rotate(45 {cx:.1f} {cy:.1f})" filter="url(#glow-soft)"/>')
    if kind == "qr":  # QR placement mirrors textures.qr_art
        cw = 0.82 * 0.84 * h
        qx, qy, size = x + 0.66 * w + 0.1 * cw, y + 0.12 * h + 0.1 * cw, 0.8 * cw
        return (f'<rect class="sweep" style="--h:{size:.0f}px" x="{qx - 3:.1f}" y="{qy:.1f}" width="{size + 6:.1f}" '
                f'height="1.5" fill="{RED_HI}" filter="url(#glow-soft)"/>')
    return ""


# --------------------------------------------------------------------------
# Hero: ID card + film strip of five banners
# --------------------------------------------------------------------------
def banner(project: dict | None, box) -> str:
    x, y, w, h = box
    if project is None:
        return (display(x + w / 2, y + h / 2 + 4, "SLOT VACANT", 18, "#b4b1ba", "middle", 2)
                + small(x + w / 2, y + h / 2 + 19, "awaiting next project", 9, "#9e9ba4", "middle"))
    active = project["active"]
    title = display(x + 12, y + h / 2 + 6, project["title"], 22 if len(project["title"]) < 9 else 18,
                    GOLD if active else CREAM, spacing=1)
    return ((f'<g filter="url(#glow-soft)">{title}</g>' if active else title)
            + display(x + 13, y + h / 2 + 20, project["sub"], 9.5, AMBER if active else "#c9b9a0", spacing=1.5))


def fetch_avatar() -> bytes | None:
    try:
        req = urllib.request.Request(PROFILE["avatar"], headers={"User-Agent": "profile-renderer"})
        with urllib.request.urlopen(req, timeout=20) as response:
            return response.read()
    except OSError as err:
        print(f"avatar download failed ({err}); drawing the coin instead", file=sys.stderr)
        return None


def render_hero(face: bytes | None) -> str:
    h, s = 448, 1.6
    img = canvas(W, h, s, 21)

    # header strip, with a scrap collage behind the alias
    img, _ = tx.put_plate(img, (14, 12, 548, 46), s, 5, c=10, rim=5, panel=(0.045, 0.04, 0.05),
                          screws=False, groove=False)
    logo = tx.poly_mask(img.shape[1], img.shape[0],
                        [(px * s, py * s) for px, py in ((300, 18), (544, 18), (556, 30), (556, 52), (300, 52))])
    img = tx.collage(img, (296, 10, 270, 50), s, 3, n=9, clip=logo, sizes=(36, 90, 18, 44))
    img = img * (1 - 0.45 * logo)[..., None]

    # ID card: sewn paper frame, collage, avatar badge, personal coin
    img, inner = tx.stitched_card(img, (14, 64, 548, 370), 14, s, 2)
    img = tx.inner_shadow(tx.collage(img, (28, 78, 520, 342), s, 8, clip=inner), inner, s, 8, 0.8)
    if face:
        img = tx.avatar_badge(img, 298, 243, 132, s, tx.halftone(tx.ink_avatar(face, int(264 * s)), s, 3.2, 0.22), 4)
    else:
        img = tx.coin(img, 298, 243, 80, s, "orange", PROFILE["monogram"], PROFILE["ring"], 9)
    img = tx.coin(img, 88, 368, 52, s, "orange", PROFILE["monogram"], PROFILE["ring"], 9)

    # film strip: five banners, the empty slot shows static
    img, _ = tx.put_plate(img, (574, 8, 240, 432), s, 6, metal="steel", panel=(0.05, 0.055, 0.07),
                          c=6, rim=24, screws=False, groove=False)
    img = tx.punch_holes(img, [(hx, hy, 10, 11) for hx in (581, 797) for hy in range(20, 424, 18)], s)
    slots = (PROFILE["projects"] + [None] * 5)[:5]
    boxes = [(604, 38 + i * 76, 180, 68) for i in range(5)]
    for i, (project, box) in enumerate(zip(slots, boxes)):
        img = art_into(img, project["art"] if project else "static", box, s, 30 + i, shade=project is not None)

    out = [background(img, W, h)]
    out.append(display(26, 47, "LV", 14, CREAM, extra='font-style="italic"'))
    out.append(display(46, 49, PROFILE["level"], 30, CREAM, spacing=1))
    out.append(display(112, 47, "NO.", 13, MUTED, extra='font-style="italic"'))
    out.append(display(136, 47, SUBJECT_ID, 20, CREAM, spacing=1, extra='font-style="italic"'))
    out.append(f'<g filter="url(#glow-soft)">{display(548, 46, PROFILE["alias"], 26, GOLD, "end", 2)}</g>')

    bx, by, bw = 154, 368, 380
    out.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="44" fill="#000" opacity=".8" stroke="{COPPER_LO}"/>')
    out.append(display(bx + 12, by + 18, PROFILE["name"], 12, AMBER, spacing=1.5))
    out.append(small(bx + 12, by + 35, PROFILE["quote"], 13, CREAM))
    out.append(f'<polygon class="lamp" points="{bx + bw - 22},{by + 26} {bx + bw - 10},{by + 26} '
               f'{bx + bw - 16},{by + 36}" fill="{CREAM}"/>')

    for project, box in zip(slots, boxes):
        out.append(banner(project, box))
    out.append(f'<g transform="translate({W - 18} 20) rotate(90)">'
               f'{display(0, 0, PROFILE["slogan"], 19, CREAM, spacing=2)}</g>')
    return doc(W, h, f"ID card of {PROFILE['name'].title()} ({PROFILE['alias']}): {PROFILE['quote']} "
                     f"Projects: {', '.join(p['title'].title() for p in PROFILE['projects'])}.", "\n".join(out))


# --------------------------------------------------------------------------
# Below the card
# --------------------------------------------------------------------------
def render_section(title: str, code: str) -> str:
    h, s = 52, 1.6
    img = tx.rail(canvas(W, h, s, 80), 22, 9, s, 81)
    tab_w = 70 + display_width(title, 22) + len(title) * 1.5
    img, _ = tx.put_plate(img, (8, 5, tab_w, 42), s, 82, c=8, rim=4, panel=(0.045, 0.04, 0.05),
                          screws=False, groove=False)
    out = [background(img, W, h),
           f'<rect x="12" y="9" width="6" height="34" fill="{RED}"/>',
           display(30, 36, title, 22, CREAM, spacing=1.5),
           display(W - 12, 17, code, 11, MUTED, "end", 1.5)]
    return doc(W, h, title.title(), "\n".join(out))


def render_project(project: dict, index: int) -> str:
    w, h, s = 426, 262, 2
    active = project["active"]
    img = canvas(w, h, s, 40 + index)
    img, (ix, iy, iw, ih) = tx.put_plate(img, (6, 6, w - 14, h - 16), s, 3 + index, metal="gold" if active else "copper")
    art_box = (ix + 6, iy + 6, iw - 12, 92)
    img = art_into(img, project["art"], art_box, s, 7 + index)

    out = [background(img, w, h), lamp(project["art"], art_box), tag(ix + 12, iy + 12, f"{index:02d}", 12, RED)]
    if active:
        out.append(tag(ix + iw - 120, iy + 12, "IN PROGRESS", 12, "#a07a22", "#1a1206"))
    title = display(ix + 14, iy + 134, project["title"], 28, GOLD if active else CREAM, spacing=1)
    out.append(f'<g filter="url(#glow-soft)">{title}</g>' if active else title)
    out.append(display(ix + iw - 14, iy + 132, project["sub"], 11, AMBER if active else MUTED, "end", 1.5))
    for k, line in enumerate(textwrap.wrap(project["desc"], 58)[:3]):
        out.append(small(ix + 14, iy + 156 + k * 17, line, 12.5, CREAM, extra='opacity=".9"'))
    out.append(f'<rect x="{ix + 14}" y="{iy + ih - 30}" width="{iw - 28}" height="1.5" fill="{COPPER_LO}" opacity=".8"/>')
    out.append(display(ix + 14, iy + ih - 11, project["stack"], 11.5, MUTED, spacing=1.2))
    out.append(display(ix + iw - 14, iy + ih - 11, "OPEN ▸", 12, AMBER, "end", 1.5))
    return doc(w, h, f"{project['title'].title()}: {project['desc']} Stack: {project['stack'].title()}.", "\n".join(out))


def render_stack() -> str:
    rows = PROFILE["stack"]
    h, s = 70 + len(rows) * 40, 1.6
    img = canvas(W, h, s, 60)
    img, (ix, iy, iw, ih) = tx.put_plate(img, (14, 10, W - 28, h - 24), s, 61)
    for i, (tier, _, _) in enumerate(rows):
        img = tx.coin(img, ix + 34, iy + 28 + i * 40, 14, s, tier, seed=70 + i, glow=tier != "black")

    out = [background(img, W, h)]
    for i, (_, group, items) in enumerate(rows):
        y = iy + 34 + i * 40
        out.append(display(ix + 60, y, group, 15, AMBER, spacing=1.5))
        out.append(display(ix + 180, y, items, 17, CREAM, spacing=1))
        if i < len(rows) - 1:
            out.append(f'<rect x="{ix + 60}" y="{y + 14}" width="{iw - 84}" height="1" fill="{COPPER_LO}" opacity=".8"/>')
    return doc(W, h, "Stack: " + "; ".join(f"{g.title()}: {i.title()}" for _, g, i in rows), "\n".join(out))


def bake_activity() -> None:
    """Paint the live activity panel's plates and its three streak coins into scripts/baked/."""
    s = 1.6
    img = canvas(WIDTH, HEIGHT, s, 7)
    for i, (box, metal) in enumerate(ACTIVITY_PLATES.values()):
        panel = (0.09, 0.025, 0.02) if metal == "red" else tx.PANEL
        img, _ = tx.put_plate(img, box, s, 90 + i, metal=metal, panel=panel, rim=RIM)
    os.makedirs(BAKED, exist_ok=True)
    tx.save_jpeg(img, os.path.join(BAKED, "activity.jpg"))
    for tier in ("black", "blue", "orange"):
        rgb, a = tx.coin_layer(COIN_R, s, tier, seed=5)
        glow = tx.GLOWS[tier]
        # glow (or, for black, a drop shadow) as a translucent halo, so the PNG works on any panel
        halo = (np.clip(tx.blur(a, 6 * s), 0, 1) * 0.9 if glow
                else np.clip(tx.blur(tx.shift(a, 2 * s, 3 * s), 3 * s), 0, 1) * 0.6)
        alpha = a + (1 - a) * halo
        color = (rgb * a[..., None] + np.array(glow or (0, 0, 0)) * (halo * (1 - a))[..., None]) / np.maximum(alpha, 1e-4)[..., None]
        Image.fromarray(np.dstack([tx.to8(color), tx.to8(alpha)])).save(os.path.join(BAKED, f"coin-{tier}.png"), optimize=True)


# --------------------------------------------------------------------------
def main() -> None:
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
    out_dir = sys.argv[1] if len(sys.argv) > 1 else root
    os.makedirs(out_dir, exist_ok=True)
    files = {
        "hero.svg": render_hero(fetch_avatar()),
        "section-projects.svg": render_section("PROJECTS", f"CASE FILES · {len(PROFILE['projects']):02d} ON RECORD"),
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
    bake_activity()
    print(f"Baked {os.path.normpath(BAKED)}; generate_stats_card.py lays the live numbers over it")


if __name__ == "__main__":
    main()
