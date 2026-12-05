#!/usr/bin/env python3
"""Render the static profile art: hero ID card, project cards, stack panel, section bars,
plus the painted background of the live activity panel.

Edit PROFILE below, then run (needs numpy + Pillow, and internet for the avatar):
    python scripts/render_dossier.py [output dir]
and commit assets/ and scripts/baked/. Metal, thread, worn print, the avatar and the project
scenes are painted by textures.py and baked to JPEG; text, coins and animations stay SVG.
The live numbers on the activity panel come from generate_stats_card.py (daily workflow,
standard library only).
"""
from __future__ import annotations

import os
import random
import sys
import textwrap
import urllib.request

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import textures as tx  # noqa: E402
from dossier_style import (  # noqa: E402
    AMBER, COPPER_LO, CREAM, MUTED, OUTLINE, RED, RED_HI, SUBJECT_ID, coin, display, display_width, doc,
    e, small, tag,
)
from generate_stats_card import ACTIVITY_PLATES, BAKED, HEIGHT, RIM, WIDTH  # noqa: E402

PROFILE = {
    "name": "ARIF ABDURRAHMAN SIDDIQ",
    "alias": "TROMBOLON",
    "level": "013",  # public repos; bump when it changes
    "avatar": "https://github.com/TromBoloN.png?size=920",  # GitHub sends the largest it has
    "quote": "Usually builds for the web. Getting into system architecture.",
    "slogan": "MOSTLY BACKEND, SOMETIMES MAPS",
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
# Enggang (rhinoceros hornbill) head facing right, in a -1..1 box: upturned casque, long
# down-curved bill; the eye, the casque seam and the gape are cut out.
HORNBILL = (
    "M-.72 .82C-.78 .4-.78 .02-.68-.2C-.6-.38-.45-.5-.28-.48"
    "C-.05-.5 .25-.56 .48-.66C.56-.74 .6-.86 .64-.92C.71-.9 .74-.78 .7-.64"
    "C.66-.52 .62-.46 .6-.4C.76-.26 .9-.02 1 .32C.88 .14 .6 .05 .3 .07"
    "C.1 .08-.08 .1-.2 .12C-.3 .3-.33 .56-.3 .82Z"
    "M-.345-.22A.075 .075 0 1 0-.495-.22A.075 .075 0 1 0-.345-.22Z"
    "M-.22-.34C.05-.38 .32-.44 .58-.48C.32-.4 .05-.34-.22-.3Z"
    "M-.18 .02C.15-.02 .52-.01 .9 .2C.5 .03 .15 .03-.18 .05Z"
)


def canvas(w, h, s, seed):
    return tx.machinery(round(w * s), round(h * s), s, seed)


def background(img, w, h, quality=84, ident="") -> str:
    ref = f' id="{ident}"' if ident else ""
    return (f'<image{ref} href="{tx.to_jpeg_uri(img, quality)}" x="0" y="0" width="{w}" height="{h}" '
            f'preserveAspectRatio="none"/>')


def art_into(img, kind, box, s, seed, shade=False):
    """Paint a project scene into a recessed window; shade darkens the left side under a title."""
    x, y, w, h = box
    art = ARTS[kind](int(w * s), int(h * s), s, seed)
    if shade:
        u = np.linspace(0, 1, art.shape[1], dtype=np.float32)
        art = art * (1 - 0.7 * tx.smoothstep(0.6, 0.05, u))[None, :, None]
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
# Hero: portrait ID card + film strip of five wide banners
# --------------------------------------------------------------------------
CARD = (14, 12, 300, 424)   # ID card plate
ART = (24, 22, 280, 404)    # its art window (CARD inside the rim)
STRIP = (326, 8, 520, 432)  # film strip plate


def gold(x, y, text, size, rot=0) -> str:
    """Small plain gold Anton; rot=-90 reads up a card edge, 90 reads down."""
    return (f'<text class="d" transform="translate({x} {y}) rotate({rot})" font-size="{size}" '
            f'fill="{AMBER}" stroke="{OUTLINE}" stroke-width="2.2" paint-order="stroke" letter-spacing="1.5">{e(text)}</text>')


def glitch(box, seed) -> str:
    """Every few seconds, slices of the card (the #bg image) jump sideways with a red/cyan tint."""
    rng = random.Random(seed)
    x, y, w, h = box
    out = []
    for i in range(4):
        sy, sh = y + rng.uniform(0.15, 0.9) * h, rng.uniform(4, 14)
        dx = rng.choice((-1, 1)) * rng.uniform(3, 8)
        out.append(
            f'<clipPath id="gl{i}"><rect x="{x}" y="{sy:.0f}" width="{w}" height="{sh:.0f}"/></clipPath>'
            f'<g class="gl" style="--dx:{dx:.0f}px;animation-delay:{0.06 * i:.2f}s" clip-path="url(#gl{i})">'
            f'<use href="#bg"/><rect x="{x}" y="{sy:.0f}" width="{w}" height="{sh:.0f}" '
            f'fill="{("#ff2030", "#20e0ff")[i % 2]}" opacity=".35" style="mix-blend-mode:screen"/></g>')
    return "".join(out)


def embers(origin, box, seed, n=22) -> str:
    """Glowing embers drifting up from `origin` (and a few from low in the card), clipped to `box`."""
    rng = random.Random(seed)
    x, y, w, h = box
    out = []
    for i in range(n):
        if i % 3:
            px, py = origin[0] + rng.uniform(-30, 30), origin[1] + rng.uniform(-15, 40)
        else:
            px, py = x + rng.uniform(0.1, 0.9) * w, y + rng.uniform(0.6, 0.95) * h
        t = rng.uniform(4, 8)
        out.append(f'<circle class="rise" cx="{px:.1f}" cy="{py:.1f}" r="{rng.uniform(4.5, 8):.1f}" fill="url(#ember)" '
                   f'style="--dx:{rng.uniform(5, 40):.0f}px;--dy:{-rng.uniform(90, 220):.0f}px;'
                   f'animation-duration:{t:.1f}s;animation-delay:{-rng.uniform(0, t):.1f}s"/>')
    # hot core with a soft halo, screened so they glow over the fire instead of blending into it
    return (f'<radialGradient id="ember"><stop offset="0" stop-color="#fffbe6"/><stop offset=".18" stop-color="#ffd36a"/>'
            f'<stop offset=".4" stop-color="#ff7a1a" stop-opacity=".55"/><stop offset="1" stop-color="#ff3d0a" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="art"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>'
            f'<g clip-path="url(#art)" style="mix-blend-mode:screen">{"".join(out)}</g>')


def live_static(box) -> str:
    """Dead-channel noise over a banner (turbulence with a stepping seed) and a rolling band."""
    x, y, w, h = box
    k = int(y)  # unique ids per slot
    return (f'<filter id="tv{k}" x="0" y="0" width="100%" height="100%">'
            f'<feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="1" seed="1">'
            f'<animate attributeName="seed" values="1;7;3;9;5;2" dur=".6s" calcMode="discrete" repeatCount="indefinite"/>'
            f'</feTurbulence><feColorMatrix type="saturate" values="0"/></filter>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" filter="url(#tv{k})" opacity=".5"/>'
            f'<clipPath id="tc{k}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>'
            f'<g clip-path="url(#tc{k})"><rect class="roll" style="--h:{h + 24}px" x="{x}" y="{y - 12}" '
            f'width="{w}" height="12" fill="#fff" opacity=".1"/></g>')


def banner(project: dict | None, box) -> str:
    x, y, w, h = box
    if project is None:
        return (live_static(box) + display(x + w / 2, y + h / 2 + 5, "SLOT VACANT", 22, "#b4b1ba", "middle", 2)
                + small(x + w / 2, y + h / 2 + 21, "awaiting next project", 10, "#9e9ba4", "middle"))
    active = project["active"]
    title = display(x + 14, y + h / 2 + 8, project["title"], 26, GOLD if active else CREAM, spacing=1)
    return ((f'<g filter="url(#glow-soft)">{title}</g>' if active else title)
            + display(x + 15, y + h / 2 + 24, project["sub"], 11, AMBER if active else "#c9b9a0", spacing=1.5)
            + lamp(project["art"], box))


def fetch_avatar() -> bytes | None:
    try:
        req = urllib.request.Request(PROFILE["avatar"], headers={"User-Agent": "profile-renderer"})
        with urllib.request.urlopen(req, timeout=20) as response:
            return response.read()
    except OSError as err:
        print(f"avatar download failed ({err}); the card shows static instead", file=sys.stderr)
        return None


def render_hero(face: bytes | None) -> str:
    h, s = 448, 1.6
    x, y, w, ah = ART
    img = canvas(W, h, s, 21)

    # ID card: gunmetal frame, full-bleed red-duotone avatar, worn title, red thread
    img, _ = tx.put_plate(img, CARD, s, 5, metal="gunmetal", panel=(0.03, 0.02, 0.02), c=8, rim=10,
                          screws=False, groove=False)
    pw, ph = int(w * s), int(ah * s)
    art = tx.halftone(tx.ink_avatar(face, pw, ph), s, 3.2, 0.25) if face else tx.static_art(pw, ph, s, 9)
    v = np.linspace(0, 1, ph, dtype=np.float32)[:, None, None]
    art = tx.vignette(art * (1 - 0.8 * tx.smoothstep(0.3, 0.0, v) - 0.75 * tx.smoothstep(0.75, 1.0, v)), 0.5)
    fire = (art[..., 0] > 0.7) & (art[..., 1] > 0.3) & (art[..., 2] < 0.35)  # the orange burn
    fy, fx = np.argwhere(fire).mean(0) / s if fire.any() else (ah * 0.45, w * 0.6)
    img = tx.recess(img, ART, s, art)
    size = (w - 20) * 100 / tx.font(100).getlength(PROFILE["alias"])  # title fills the card width
    img = tx.distressed_text(img, PROFILE["alias"], x + 10, y + 10, size, (0.80, 0.12, 0.09), s, 13, anchor="lt")
    under = y + 10 + tx.font(round(size * s)).getbbox(PROFILE["alias"], anchor="lt")[3] / s  # title bottom
    img = tx.stitch_border(img, CARD, 5, s, 2)

    # film strip: five wide banners, the empty slot shows static
    sx, sy, sw, sh = STRIP
    img, _ = tx.put_plate(img, STRIP, s, 6, metal="gunmetal", panel=(0.04, 0.035, 0.04), c=6, rim=24,
                          screws=False, groove=False)
    img = tx.punch_holes(img, [(hx, hy, 10, 11) for hx in (sx + 7, sx + sw - 17)
                               for hy in range(sy + 12, sy + sh - 14, 18)], s)
    slots = (PROFILE["projects"] + [None] * 5)[:5]
    boxes = [(sx + 30, sy + 30 + i * 76, sw - 60, 68) for i in range(5)]
    for i, (project, box) in enumerate(zip(slots, boxes)):
        img = art_into(img, project["art"] if project else "static", box, s, 30 + i, shade=project is not None)

    out = [background(img, W, h, ident="bg"), glitch(ART, 4), embers((x + fx, y + fy), ART, 7)]
    out.append(f'<rect x="{x + 10}" y="{under + 8:.0f}" width="24" height="2" fill="{RED}"/>')
    out.append(gold(x + 40, f"{under + 13:.0f}", f"LV {PROFILE['level']} · NO. {SUBJECT_ID}", 11))
    out.append(gold(x + 22, y + 262, PROFILE["name"], 11, -90))
    out.append(f'<rect x="{x + 17}" y="{y + 272}" width="2" height="56" fill="{RED}"/>')
    out.append(gold(x + w - 22, y + 80, PROFILE["slogan"], 10, 90))
    out.append(f'<rect x="{x + w - 19}" y="{y + 282}" width="2" height="56" fill="{RED}"/>')
    for k, line in enumerate(textwrap.wrap(PROFILE["quote"], 34)[:2]):
        out.append(small(x + 14, y + 378 + k * 16, line, 11.5, CREAM))
    out.append(f'<polygon class="lamp" points="{x + 216},{y + 386} {x + 226},{y + 386} {x + 221},{y + 394}" fill="{CREAM}"/>')
    out.append(coin(CARD[0] + CARD[2] - 22, CARD[1] + CARD[3] - 26, 30, "orange", HORNBILL, flip=True))
    for project, box in zip(slots, boxes):
        out.append(banner(project, box))
    return doc(W, h, f"ID card of {PROFILE['name'].title()} ({PROFILE['alias']}), level {int(PROFILE['level'])}: "
                     f"{PROFILE['quote']} Projects: {', '.join(p['title'].title() for p in PROFILE['projects'])}.",
               "\n".join(out))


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

    out = [background(img, W, h)]
    for i, (tier, group, items) in enumerate(rows):
        y = iy + 34 + i * 40
        out.append(coin(ix + 34, y - 6, 14, tier, glow=tier != "black"))
        out.append(display(ix + 60, y, group, 15, AMBER, spacing=1.5))
        out.append(display(ix + 180, y, items, 17, CREAM, spacing=1))
        if i < len(rows) - 1:
            out.append(f'<rect x="{ix + 60}" y="{y + 14}" width="{iw - 84}" height="1" fill="{COPPER_LO}" opacity=".8"/>')
    return doc(W, h, "Stack: " + "; ".join(f"{g.title()}: {i.title()}" for _, g, i in rows), "\n".join(out))


def bake_activity() -> None:
    """Paint the live activity panel's plates into scripts/baked/activity.jpg."""
    s = 1.6
    img = canvas(WIDTH, HEIGHT, s, 7)
    for i, (box, metal) in enumerate(ACTIVITY_PLATES.values()):
        panel = (0.09, 0.025, 0.02) if metal == "red" else tx.PANEL
        img, _ = tx.put_plate(img, box, s, 90 + i, metal=metal, panel=panel, rim=RIM)
    os.makedirs(BAKED, exist_ok=True)
    tx.save_jpeg(img, os.path.join(BAKED, "activity.jpg"))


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
