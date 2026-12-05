"""Procedural raster art for the profile: lit metal, paper and thread, coins, painted scenes.

numpy + Pillow, used only when rendering locally (scripts/render_dossier.py). Pixels are
computed at scale `s` (pixels per SVG unit) as float RGB arrays in 0..1, baked to JPEG and
embedded under crisp SVG text. The daily workflow never imports this; it only embeds the
baked activity background.
"""
from __future__ import annotations

import base64
import functools
import io
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "anton-subset.woff")
PANEL = (0.12, 0.035, 0.028)
METALS = {
    "copper": ((0.30, 0.16, 0.08), (0.86, 0.56, 0.30)),
    "gold": ((0.36, 0.25, 0.06), (1.00, 0.80, 0.34)),
    "red": ((0.28, 0.06, 0.04), (0.82, 0.32, 0.22)),
    "steel": ((0.20, 0.22, 0.26), (0.70, 0.75, 0.82)),
}
TIERS = {  # coin metals: black -> blue -> orange, like the game's coin tiers
    "black": ((0.06, 0.06, 0.07), (0.42, 0.42, 0.46)),
    "blue": ((0.05, 0.09, 0.40), (0.42, 0.60, 1.00)),
    "sky": ((0.03, 0.20, 0.38), (0.48, 0.84, 1.00)),
    "orange": ((0.40, 0.12, 0.03), (1.00, 0.62, 0.26)),
}
GLOWS = {"black": None, "blue": (0.25, 0.4, 1.0), "sky": (0.3, 0.75, 1.0), "orange": (1.0, 0.42, 0.1)}


# --------------------------------------------------------------------------
# basics
# --------------------------------------------------------------------------
def resize(a, w, h):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w, h), Image.BICUBIC), np.float32)


def noise(h, w, cell, seed, cell_x=None):
    g = np.random.default_rng(seed).random((max(2, round(h / cell)) + 1, max(2, round(w / (cell_x or cell))) + 1))
    return resize(g, w, h)


def fbm(h, w, cell, seed, octaves=4, cell_x=None):
    out, amp, total = np.zeros((h, w), np.float32), 1.0, 0.0
    for i in range(octaves):
        k = 2 ** i
        out += amp * noise(h, w, max(cell / k, 1.5), seed + i * 101, cell_x and max(cell_x / k, 1.5))
        total += amp
        amp *= 0.5
    out /= total
    return (out - out.min()) / (out.max() - out.min() + 1e-6)


def box(a, r):
    r = int(r)
    if r < 1:
        return a
    k = 2 * r + 1
    c = np.cumsum(np.pad(a, ((r + 1, r), (0, 0)), mode="edge"), axis=0)
    a = (c[k:] - c[:-k]) / k
    c = np.cumsum(np.pad(a, ((0, 0), (r + 1, r)), mode="edge"), axis=1)
    return (c[:, k:] - c[:, :-k]) / k


def blur(a, r):
    """Three box passes ~ gaussian with sigma ~ r (pixels)."""
    for _ in range(3):
        a = box(a, max(1, r / 1.7))
    return a


def shift(a, dx, dy):
    """Move an array right/down by (dx, dy) pixels without wrapping."""
    dx, dy = int(round(dx)), int(round(dy))
    out = np.zeros_like(a)
    H, W = a.shape[:2]
    ys, yd = (slice(0, H - dy), slice(dy, H)) if dy >= 0 else (slice(-dy, H), slice(0, H + dy))
    xs, xd = (slice(0, W - dx), slice(dx, W)) if dx >= 0 else (slice(-dx, W), slice(0, W + dx))
    out[yd, xd] = a[ys, xs]
    return out


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = t[..., None] if np.ndim(t) == 2 else t
    return a * (1 - t) + np.asarray(b, np.float32) * t


def place(hw, arr, x, y):
    """Put arr (h, w, ...) at pixel (x, y) on an empty (H, W, ...) canvas, clipped."""
    H, W = hw
    out = np.zeros((H, W) + arr.shape[2:], np.float32)
    h, w = arr.shape[:2]
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 < x1 and y0 < y1:
        out[y0:y1, x0:x1] = arr[y0 - y:y1 - y, x0 - x:x1 - x]
    return out


def layer_over(img, layer, s, dx=3, dy=4, r=3, k=0.6):
    """Composite an RGBA float layer with a soft drop shadow."""
    a = blur(layer[..., 3], 0.4 * s)  # soften PIL's aliased edges
    if k:
        img = img * (1 - k * np.clip(blur(shift(a, dx * s, dy * s), r * s), 0, 1))[..., None]
    return mix(img, layer[..., :3], a)


def cham_pts(x, y, w, h, c):
    return [(x + c, y), (x + w - c, y), (x + w, y + c), (x + w, y + h - c),
            (x + w - c, y + h), (x + c, y + h), (x, y + h - c), (x, y + c)]


def poly_mask(w, h, pts, ss=3):
    im = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(im).polygon([(px * ss, py * ss) for px, py in pts], fill=255)
    return np.clip(np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255, 0, 1)


def lighting(height, strength, light=(-0.55, -0.75, 0.62), shininess=40):
    gy, gx = np.gradient(height)
    nx, ny = -gx * strength, -gy * strength
    n = np.sqrt(nx * nx + ny * ny + 1)
    nx, ny, nz = nx / n, ny / n, 1 / n
    lv = np.array(light) / np.linalg.norm(light)
    hv = lv + np.array([0, 0, 1.0])
    hv /= np.linalg.norm(hv)
    diff = np.clip(nx * lv[0] + ny * lv[1] + nz * lv[2], 0, 1)
    spec = np.clip(nx * hv[0] + ny * hv[1] + nz * hv[2], 0, 1) ** shininess
    return diff, spec


@functools.lru_cache(maxsize=None)
def font(px):
    return ImageFont.truetype(FONT, max(6, int(px)))


def to8(a):
    return (np.clip(a, 0, 1) * 255).astype(np.uint8)


def to_jpeg_uri(rgb, quality=84) -> str:
    buf = io.BytesIO()
    Image.fromarray(to8(rgb)).save(buf, "JPEG", quality=quality, optimize=True, subsampling=0)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def save_jpeg(rgb, path, quality=84):
    Image.fromarray(to8(rgb)).save(path, "JPEG", quality=quality, optimize=True, subsampling=0)


def vignette(rgb, k=0.55):
    h, w = rgb.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return rgb * (1 - k * np.clip(((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2) * 2, 0, 1))[..., None]


def halftone(rgb, s, cell=4.2, strength=0.45):
    """Manga screen tone: dark dots that grow in the shadows."""
    h, w, _ = rgb.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    a = np.radians(30)
    u = (xx * np.cos(a) + yy * np.sin(a)) / (cell * s)
    v = (-xx * np.sin(a) + yy * np.cos(a)) / (cell * s)
    d = np.sqrt((u - np.round(u)) ** 2 + (v - np.round(v)) ** 2)
    lum = rgb @ np.array([0.3, 0.59, 0.11], np.float32)
    radius = 0.62 * np.sqrt(np.clip(1 - lum * 1.4, 0, 1))
    return rgb * (1 - strength * smoothstep(radius + 0.06, radius - 0.06, d))[..., None]


def inner_shadow(img, M, s, r=6, k=0.7):
    return img * (1 - k * np.clip(blur(1 - M, r * s), 0, 1) * M)[..., None]


def drop_shadow(img, M, s, dx=3, dy=6, r=7, k=0.85):
    return img * (1 - k * np.clip(blur(shift(M, dx * s, dy * s), r * s), 0, 1))[..., None]


# --------------------------------------------------------------------------
# metal
# --------------------------------------------------------------------------
def plate(W, H, bx, s, seed, metal="copper", panel=PANEL, c=16, rim=9, screws=True, groove=True):
    """Chamfered metal frame around a recessed panel. Returns (rgb, outer mask, panel mask)."""
    x, y, pw, ph = (v * s for v in bx)
    c, rim = c * s, rim * s

    def inset(d):
        return poly_mask(W, H, cham_pts(x + d, y + d, pw - 2 * d, ph - 2 * d, max(c - d * 0.6, 2 * s)))

    O, I = inset(0), inset(rim)
    F = np.clip(O - I, 0, 1)
    rng = np.random.default_rng(seed)

    height = 0.65 * blur(F, 2.6 * s) + 0.35 * blur(F, 0.9 * s)
    if groove:
        height -= 0.5 * blur(np.clip(inset(rim * 0.42) - inset(rim * 0.56), 0, 1), 0.6 * s)
    height += 0.035 * fbm(H, W, 14 * s, seed + 1) + 0.012 * fbm(H, W, 3 * s, seed + 2, 2)
    scratch_im = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(scratch_im)
    for _ in range(int(pw * ph / (900 * s * s))):
        sx, sy = rng.uniform(x, x + pw), rng.uniform(y, y + ph)
        ang, ln = rng.normal(0, 0.5), rng.uniform(6, 40) * s
        draw.line([(sx, sy), (sx + np.cos(ang) * ln, sy + np.sin(ang) * ln)], fill=int(rng.uniform(70, 220)), width=1)
    scratches = np.asarray(scratch_im, np.float32) / 255 * F
    height -= 0.02 * scratches

    bolts = np.zeros((H, W), np.float32)
    if screws:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        sr = 4.6 * s
        for sx, sy in ((x + c * .55, y + c * .55), (x + pw - c * .55, y + c * .55),
                       (x + c * .55, y + ph - c * .55), (x + pw - c * .55, y + ph - c * .55)):
            d2 = ((xx - sx) ** 2 + (yy - sy) ** 2) / sr ** 2
            ang = rng.uniform(0, np.pi)
            slot = (np.abs((xx - sx) * np.sin(ang) - (yy - sy) * np.cos(ang)) < 0.9 * s) & (d2 < 0.7)
            bolts = np.maximum(bolts, np.sqrt(np.clip(1 - d2, 0, 1)) * 0.7 - slot * 0.45)
    height = height + bolts
    diff, spec = lighting(height, 8.5 * s)

    lo, hi = (np.array(v, np.float32) for v in METALS[metal])
    alb = lo + (hi - lo) * (0.3 + 0.55 * fbm(H, W, 70 * s, seed + 3))[..., None]
    alb *= (0.45 + 0.55 * np.clip(blur(F, 4 * s) * 1.6, 0, 1))[..., None]  # grime in the recesses
    rust = smoothstep(0.55, 0.78, fbm(H, W, 18 * s, seed + 4)) * smoothstep(0.35, 0.7, fbm(H, W, 80 * s, seed + 5))
    alb = mix(alb, (0.30, 0.12, 0.05), 0.75 * rust)
    edge = np.clip((height - blur(height, 3 * s)) * 9, 0, 1)  # worn, bright raised edges
    alb = alb + edge[..., None] * np.array([0.30, 0.22, 0.14]) * (1 - rust[..., None])
    alb = alb + scratches[..., None] * np.array([0.32, 0.26, 0.2])
    alb = mix(alb, (0.22, 0.2, 0.19), np.clip(bolts * 3, 0, 1) * 0.55)
    metal_rgb = alb * (0.22 + 1.0 * diff)[..., None] + spec[..., None] * np.array([1.0, 0.86, 0.62]) * 0.7

    pc = np.array(panel, np.float32)
    prgb = pc * (0.75 + 0.5 * fbm(H, W, 40 * s, seed + 6))[..., None]
    prgb *= (0.85 + 0.3 * fbm(H, W, 2.5 * s, seed + 7, 2))[..., None]
    prgb *= (1 - 0.8 * np.clip(blur(1 - I, 7 * s) * 1.8, 0, 1))[..., None]
    return metal_rgb * F[..., None] + prgb * I[..., None], O, I


def put_plate(img, bx, s, seed, **kw):
    """Composite a plate (with drop shadow) and return (img, inner panel box in SVG units)."""
    H, W = img.shape[:2]
    rgb, O, _ = plate(W, H, bx, s, seed, **kw)
    rim = kw.get("rim", 9)
    x, y, w, h = bx
    return drop_shadow(img, O, s) * (1 - O[..., None]) + rgb, (x + rim, y + rim, w - 2 * rim, h - 2 * rim)


def recess(img, bx, s, art):
    """Cut a screen window into a panel and put art in it: dark lip, inner shadow, lit bottom edge."""
    H, W = img.shape[:2]
    x, y, bw, bh = (int(v * s) for v in bx)
    M = np.zeros((H, W), np.float32)
    M[y:y + bh, x:x + bw] = 1
    img = img * (1 - np.clip((blur(M, 1.2 * s) - M) * 4, 0, 0.85))[..., None]
    img[y:y + bh, x:x + bw] = art[:bh, :bw]
    img = inner_shadow(img, M, s, 5, 0.75)
    lip = np.zeros((H, W), np.float32)
    lip[y + bh:y + bh + max(1, int(1.5 * s)), x:x + bw] = 1
    return mix(img, (0.95, 0.65, 0.3), lip * 0.55)


def punch_holes(img, rects, s):
    """Film-strip sprocket holes (rects in SVG units)."""
    H, W = img.shape[:2]
    m = Image.new("L", (W * 2, H * 2), 0)
    d = ImageDraw.Draw(m)
    for x, y, w, h in rects:
        d.rounded_rectangle([x * s * 2, y * s * 2, (x + w) * s * 2, (y + h) * s * 2], radius=3.2 * s, fill=255)
    M = np.asarray(m.resize((W, H), Image.LANCZOS), np.float32) / 255
    img = img * (1 - 0.6 * np.clip((blur(M, 1.0 * s) - M) * 3, 0, 1))[..., None]
    return mix(img, (0.025, 0.022, 0.028), M)


def rail(img, y, thick, s, seed, metal="copper"):
    """Horizontal pipe across the whole image, with flanges."""
    H, W = img.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    yc, r = (y + thick / 2) * s, thick / 2 * s
    t = (yy - yc) / r
    height = np.sqrt(np.clip(1 - t * t, 0, 1)) * r
    M = smoothstep(1.04, 0.96, np.abs(t))
    for fx in np.arange(70, W / s, 150):
        fl = smoothstep(3.4 * s, 2.6 * s, np.abs(xx - fx * s)) * smoothstep(1.42, 1.34, np.abs(t))
        height = np.maximum(height, fl * np.sqrt(np.clip(1 - (t / 1.4) ** 2, 0, 1)) * r * 1.4)
        M = np.maximum(M, fl)
    diff, spec = lighting(height, 1.0)
    lo, hi = (np.array(v, np.float32) for v in METALS[metal])
    alb = lo + (hi - lo) * (0.35 + 0.5 * fbm(H, W, 40 * s, seed))[..., None]
    rgb = alb * (0.2 + 1.0 * diff)[..., None] + spec[..., None] * 0.6
    img = img * (1 - 0.7 * np.clip(blur(shift(M, 0, 3 * s), 3 * s), 0, 1))[..., None]
    return mix(img, rgb, M)


def coin_layer(r, s, tier="orange", letter=None, ring=(), seed=0):
    """Embossed heptagon medallion: raised rim, recessed face, embossed monogram, engraved ring words.

    Returns (rgb, alpha) on a square canvas of (2r + 30) SVG units, centred on the coin."""
    R = r * s
    P = int(2 * R + 30 * s)
    c0 = P / 2

    def hept(rr):
        return [(c0 + rr * math.cos(math.radians(-90 + i * 360 / 7)),
                 c0 + rr * math.sin(math.radians(-90 + i * 360 / 7))) for i in range(7)]

    Mo, Mi = poly_mask(P, P, hept(R)), poly_mask(P, P, hept(R * 0.86))
    Ml = np.clip(poly_mask(P, P, hept(R * 0.72)) - poly_mask(P, P, hept(R * 0.69)), 0, 1)
    height = 0.55 * blur(Mo, 1.4 * s) + 0.25 * blur(Mo, 0.5 * s) - 0.3 * blur(Mi, 1.0 * s) - 0.12 * blur(Ml, 0.4 * s)

    marks = Image.new("L", (P, P), 0)
    if letter:
        d = ImageDraw.Draw(marks)
        bb = d.textbbox((0, 0), letter, font=font(R * 0.95))
        d.text((c0 - (bb[0] + bb[2]) / 2, c0 - (bb[1] + bb[3]) / 2), letter, font=font(R * 0.95), fill=255)
    L = np.asarray(marks, np.float32) / 255
    words = Image.new("L", (P, P), 0)
    rad = R * 0.86 * math.cos(math.pi / 7) - R * 0.1
    for i, word in enumerate(ring[:7]):
        a = math.radians(-90 + (i + 0.5) * 360 / 7)
        tx, ty = c0 + rad * math.cos(a), c0 + rad * math.sin(a)
        rot = math.degrees(a) + (90 if math.sin(a) < 0 else -90)  # bottom words stay upright
        f = font(R * 0.14)
        tb = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), word, font=f)
        tmp = Image.new("L", (tb[2] - tb[0] + 4, tb[3] - tb[1] + 4), 0)
        ImageDraw.Draw(tmp).text((2 - tb[0], 2 - tb[1]), word, font=f, fill=255)
        tmp = tmp.rotate(-rot, resample=Image.BICUBIC, expand=True)
        words.paste(tmp, (int(tx - tmp.width / 2), int(ty - tmp.height / 2)), tmp)
    Wm = np.asarray(words, np.float32) / 255
    height += 0.5 * blur(L, 0.7 * s) - 0.2 * blur(Wm, 0.3 * s) + 0.015 * fbm(P, P, 3 * s, seed)
    diff, spec = lighting(height, 8.5 * s)
    lo, hi = (np.array(v, np.float32) for v in TIERS[tier])
    alb = lo + (hi - lo) * (0.45 + 0.4 * fbm(P, P, 30 * s, seed + 1))[..., None]
    alb = mix(alb, (1.0, 0.78, 0.3), np.clip(L * 1.2, 0, 1) * 0.85)
    alb = mix(alb, (0.98, 0.92, 0.8), np.clip(Wm, 0, 1) * 0.55)
    rgb = alb * (0.25 + 1.0 * diff)[..., None] + spec[..., None] * np.array([1.0, 0.9, 0.75]) * 0.8
    return rgb, Mo


def coin(img, cx, cy, r, s, tier="orange", letter=None, ring=(), seed=0, glow=True):
    """Composite a coin (centre and radius in SVG units) with its shadow and tier glow."""
    rgb, Mo = coin_layer(r, s, tier, letter, ring, seed)
    c0 = Mo.shape[0] / 2
    H, W = img.shape[:2]
    X, Y = cx * s - c0, cy * s - c0
    A = place((H, W), Mo, X, Y)
    img = drop_shadow(img, A, s, 2, 3, 3, 0.6)
    if glow and GLOWS[tier]:
        img = img + np.clip(blur(A, 6 * s), 0, 1)[..., None] * np.array(GLOWS[tier]) * 0.9
    return mix(img, place((H, W), rgb, X, Y), A)


# --------------------------------------------------------------------------
# paper, thread, collage, avatar
# --------------------------------------------------------------------------
def paper(h, w, s, seed, base=(0.90, 0.86, 0.78)):
    rgb = np.ones((h, w, 3), np.float32) * np.array(base, np.float32)
    rgb *= (0.92 + 0.12 * fbm(h, w, 30 * s, seed))[..., None]
    rgb *= (0.96 + 0.06 * noise(h, w, 0.8 * s, seed + 1, cell_x=14 * s))[..., None]  # fibres
    stain = smoothstep(0.62, 0.85, fbm(h, w, 40 * s, seed + 2))
    return mix(rgb, np.array(base) * np.array([0.82, 0.72, 0.58]), stain * 0.5)


def draw_thread(img, lines, s, width=2.4, color=(0.80, 0.11, 0.08)):
    """Shaded thread (polylines in pixels): soft shadow, lit top-left edge, dark lower edge."""
    H, W = img.shape[:2]
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for pts in lines:
        d.line(pts, fill=255, width=max(1, int(width * s)), joint="curve")
    M = blur(np.asarray(m, np.float32) / 255, 0.35 * s)
    img = img * (1 - 0.6 * np.clip(blur(shift(M, 1.0 * s, 1.4 * s), 0.9 * s), 0, 1))[..., None]
    hl = np.clip(M - shift(M, 0.8 * s, 0.8 * s), 0, 1)
    lo = np.clip(M - shift(M, -0.8 * s, -0.8 * s), 0, 1)
    return mix(img, np.array(color) * (0.85 + 0.6 * hl - 0.45 * lo)[..., None], M)


def running_stitch(x0, y0, x1, y1, s, dash=8, gap=5):
    segs = []
    for (ax, ay), (bx, by) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        length = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / length, (by - ay) / length
        t = gap * s
        while t + dash * s < length - gap * s:
            segs.append([(ax + ux * t, ay + uy * t), (ax + ux * (t + dash * s), ay + uy * (t + dash * s))])
            t += (dash + gap) * s
    return segs


def stitched_card(img, bx, band, s, seed):
    """Paper frame sewn with red thread (running stitch, corner crosses, loose ends).

    Returns (img, mask of the inner area)."""
    H, W = img.shape[:2]
    rng = np.random.default_rng(seed)
    x, y, w, h = (v * s for v in bx)
    b = band * s
    O = poly_mask(W, H, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
    I = poly_mask(W, H, [(x + b, y + b), (x + w - b, y + b), (x + w - b, y + h - b), (x + b, y + h - b)])
    img = drop_shadow(img, O, s, 3, 5, 6, 0.8)
    pap = paper(H, W, s, seed) * (1 - 0.35 * np.clip(blur(1 - O + I, 2.5 * s), 0, 1))[..., None]
    img = mix(img, halftone(pap, s, cell=3.5, strength=0.12), O - I)
    img = mix(img, (0.035, 0.03, 0.04), I)
    m, k = b / 2, 6 * s
    segs = running_stitch(x + m, y + m, x + w - m, y + h - m, s)
    for cx, cy in ((x + m, y + m), (x + w - m, y + m), (x + m, y + h - m), (x + w - m, y + h - m)):
        segs += [[(cx - k, cy - k), (cx + k, cy + k)], [(cx + k, cy - k), (cx - k, cy + k)]]
    img = draw_thread(img, segs, s)
    loose = []
    for _ in range(3):
        top = rng.random() < 0.5
        tx = x + rng.uniform(0.15, 0.85) * w
        ty, d = (y + m, -1) if top else (y + h - m, 1)
        ctrl = [(tx, ty), (tx + rng.uniform(-14, 14) * s, ty + d * 10 * s),
                (tx + rng.uniform(-20, 20) * s, ty + d * 16 * s), (tx + rng.uniform(-10, 10) * s, ty + d * rng.uniform(20, 34) * s)]
        pts = []
        for i in range(13):
            t = i / 12
            pts.append(tuple(sum(math.comb(3, j) * (1 - t) ** (3 - j) * t ** j * ctrl[j][q] for j in range(4)) for q in (0, 1)))
        loose.append(pts)
    return draw_thread(img, loose, s, 1.6), I


KINDS = ("red", "paper", "slash", "steel", "red", "paper", "slash", "film")


def scrap(kind, pw, ph, s, rng) -> Image.Image:
    W_, H_ = max(2, int(pw * s)), max(2, int(ph * s))
    seed = int(rng.integers(1_000_000))
    if kind == "red":
        rgb = halftone(paper(H_, W_, s, seed, (0.72, 0.12, 0.09)), s, cell=3.2, strength=0.55)
    elif kind == "steel":
        rgb = halftone(paper(H_, W_, s, seed, (0.18, 0.24, 0.58)), s, cell=3.0, strength=0.6)
    elif kind == "paper":
        rgb = paper(H_, W_, s, seed)
    else:
        rgb = np.ones((H_, W_, 3), np.float32) * np.array([0.08, 0.075, 0.09]) * (0.8 + 0.4 * fbm(H_, W_, 10 * s, seed))[..., None]
    im = Image.fromarray(to8(rgb))
    d = ImageDraw.Draw(im)
    if kind == "paper":
        for k in range(int(ph / 9) - 1):
            d.rectangle([8 * s, (10 + 9 * k) * s, (8 + rng.uniform(20, pw - 16)) * s, (10 + 9 * k) * s + 2.4 * s], fill=(128, 116, 102))
    elif kind == "slash":
        for k in range(int(pw / 18) + 2):
            d.line([((k * 18 - 10) * s, H_), ((k * 18 + 30) * s, 0)], fill=(222, 206, 180), width=max(1, int(rng.choice((1, 2, 4)) * s)))
    elif kind == "film":
        for k in range(int(pw / 12)):
            for yy in (4 * s, ph * s - 9 * s):
                d.rectangle([(6 + k * 12) * s, yy, (12 + k * 12) * s, yy + 5 * s], fill=(92, 88, 100))
    return im.convert("RGBA")


def collage(img, box, s, seed, n=16, clip=None, sizes=(70, 150, 50, 120)):
    """Rotated scraps of paper, tone and film with soft shadows, scattered toward the box edges."""
    H, W = img.shape[:2]
    rng = np.random.default_rng(seed)
    x0, y0, w, h = box
    for i in range(n):
        pw, ph = rng.uniform(*sizes[:2]), rng.uniform(*sizes[2:])
        edge = i % 4
        px = x0 + (rng.uniform(-0.06, 0.12) * w if edge == 0 else rng.uniform(0.72, 0.92) * w if edge == 1 else rng.uniform(0, 0.8) * w)
        py = y0 + (rng.uniform(-0.1, 0.1) * h if edge == 2 else rng.uniform(0.7, 0.95) * h if edge == 3 else rng.uniform(0, 0.75) * h)
        im = scrap(KINDS[i % len(KINDS)], pw, ph, s, rng).rotate(rng.uniform(-14, 14), resample=Image.BICUBIC, expand=True)
        layer = place((H, W), np.asarray(im, np.float32) / 255, px * s, py * s)
        if clip is not None:
            layer[..., 3] *= clip
        img = layer_over(img, layer, s, 2, 3, 2.5, 0.55)
    return img


def ink_avatar(data: bytes, size: int):
    """Greyscale manga treatment that keeps strong colour accents (the orange burn)."""
    src = ImageOps.fit(Image.open(io.BytesIO(data)).convert("RGB"), (size, size), Image.LANCZOS)
    grey = ImageEnhance.Contrast(ImageOps.grayscale(src)).enhance(1.35)
    toned = ImageOps.colorize(grey, black="#0a090b", white="#ece4d4", mid="#77706a")
    sat = src.convert("HSV").split()[1].point(lambda v: 255 if v > 110 else int(v * 1.6) if v > 60 else 0)
    return np.asarray(Image.composite(ImageEnhance.Color(src).enhance(1.3), toned, sat), np.float32) / 255


def avatar_badge(img, cx, cy, r, s, face, seed=0):
    """Face in a sewn, rounded paper ring with a red glow. cx, cy, r in SVG units."""
    H, W = img.shape[:2]
    cx, cy, r = cx * s, cy * s, r * s
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    outer = r + 10 * s
    disc = smoothstep(outer + 0.8, outer - 0.8, d)
    img = img + (np.exp(-((d - outer - 3 * s) / (6 * s)) ** 2) * 0.85)[..., None] * np.array([0.95, 0.18, 0.08])
    img = drop_shadow(img, disc, s, 2, 3, 4, 0.6)
    band = disc * smoothstep(r + 1.2 * s, r + 2.2 * s, d)
    t = np.clip((d - r - 2 * s) / (outer - r - 2 * s), 0, 1)
    diff, spec = lighting(np.sin(np.pi * t) * band * 6 * s, 1.0)
    ring = paper(H, W, s, seed) * (0.45 + 0.75 * diff)[..., None] + spec[..., None] * 0.15
    img = mix(img, ring, band)
    img = mix(img, (0.03, 0.025, 0.03), disc * (1 - band))
    fd = smoothstep(r + 0.5, r - 0.5, d)
    img = mix(img, place((H, W), face, cx - face.shape[1] / 2, cy - face.shape[0] / 2), fd)
    img = inner_shadow(img, fd, s, 5, 0.65)
    rr, segs = r + 6 * s, []
    n = int(2 * math.pi * rr / (13 * s))
    for i in range(n):
        a0 = 2 * math.pi * i / n
        segs.append([(cx + rr * math.cos(a), cy + rr * math.sin(a)) for a in np.linspace(a0, a0 + 2 * math.pi / n * 8 / 13, 4)])
    return draw_thread(img, segs, s, 2.0)


def machinery(w, h, s, seed):
    """Dark machine wall: pipes and a heavy vignette."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rgb = np.ones((h, w, 3), np.float32) * np.array([0.065, 0.045, 0.035])
    rgb *= (0.7 + 0.6 * fbm(h, w, 50 * s, seed))[..., None]
    for _ in range(3):
        px, pr = rng.uniform(0, w), rng.uniform(6, 14) * s
        dd = np.clip(1 - ((xx - px) / pr) ** 2, 0, 1)
        pipe = (dd > 0) * (0.10 + 0.16 * np.sqrt(dd) * (0.6 + 0.4 * np.clip((px - xx) / pr + 0.6, 0, 1)))
        rgb = np.where((dd > 0)[..., None], np.stack([pipe * 1.2, pipe * 0.8, pipe * 0.6], -1), rgb)
    return vignette(rgb, 0.75)


# --------------------------------------------------------------------------
# painted scenes, one per project (w, h in pixels)
# --------------------------------------------------------------------------
def stage_art(w, h, s, seed, accent=(1.0, 0.72, 0.28)):
    """Competition stage: toned backdrop, spotlight beams, numbered podiums, crowd in front."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    acc = np.array(accent, np.float32)
    floor_y = h * 0.76
    rgb = mix(np.zeros((h, w, 3), np.float32) + np.array([0.16, 0.08, 0.22]), (0.03, 0.02, 0.05), yy / h)
    rgb += np.exp(-((xx - w / 2) / (w * 0.32)) ** 2 - ((yy - h * 0.35) / (h * 0.55)) ** 2)[..., None] * np.array([0.16, 0.07, 0.10])
    rgb = halftone(rgb, s, cell=3.4, strength=0.55)
    haze = 0.35 + 0.65 * fbm(h, w, 22 * s, seed)
    for cx, spread, power in ((w * 0.5, 0.36, 1.0), (w * 0.17, 0.26, 0.5), (w * 0.83, 0.26, 0.5)):
        off = np.abs(xx - cx) / (spread * (yy + 12 * s) + 2 * s)
        beam = (0.5 * smoothstep(1.0, 0.0, off) + 0.6 * smoothstep(0.35, 0.0, off))
        beam *= haze * np.clip(1.15 - yy / h, 0.2, 1) * (yy < floor_y)
        rgb += beam[..., None] * acc * 0.95 * power
        pool = np.exp(-(((xx - cx) / (spread * h * 0.9)) ** 2 + ((yy - floor_y - 3 * s) / (4 * s)) ** 2))
        rgb += pool[..., None] * acc * 0.9 * power
    floor = yy >= floor_y
    rgb[floor] = rgb[floor] * 0.5 + np.array([0.06, 0.04, 0.035])

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    bw, d = w * 0.15, 7 * s
    fronts = np.zeros((h, w), np.float32)
    for dx, ph, num in ((-0.18, 0.30, "2"), (0.0, 0.46, "1"), (0.18, 0.21, "3")):
        x0, y0 = w / 2 + dx * w - bw / 2, floor_y - ph * h
        dr.polygon([(x0, y0), (x0 + bw, y0), (x0 + bw + d, y0 - d), (x0 + d, y0 - d)], fill=(250, 214, 140, 255))
        dr.polygon([(x0 + bw, y0), (x0 + bw + d, y0 - d), (x0 + bw + d, floor_y - d), (x0 + bw, floor_y)], fill=(40, 24, 34, 255))
        dr.rectangle([x0, y0, x0 + bw, floor_y], fill=(92, 58, 70, 255))
        fronts[int(y0):int(floor_y), int(x0):int(x0 + bw)] = (yy[int(y0):int(floor_y), 0:1] - y0) / max(floor_y - y0, 1)
        dr.text((x0 + bw / 2, (y0 + floor_y) / 2), num, font=font(min(bw * 0.62, (floor_y - y0) * 0.8)), anchor="mm",
                fill=(255, 226, 150, 255) if num == "1" else (226, 200, 170, 255),
                stroke_width=max(1, int(1.2 * s)), stroke_fill=(20, 10, 14, 255))
        dr.line([(x0, y0), (x0 + bw, y0)], fill=(255, 244, 200, 255), width=max(1, int(1.4 * s)))
    pod = np.asarray(layer, np.float32) / 255
    refl = np.zeros_like(pod)
    fy = int(floor_y)
    n = min(fy, h - fy)
    refl[fy:fy + n] = pod[fy - n:fy][::-1]
    rgb = mix(rgb, refl[..., :3] * 0.5, refl[..., 3] * 0.35 * np.clip(1 - (yy - fy) / (n + 1), 0, 1))
    rgb = mix(rgb, pod[..., :3] * np.clip(1.25 - 0.75 * fronts, 0.45, 1.25)[..., None], pod[..., 3])

    motes = np.zeros((h, w), np.float32)
    for _ in range(int(90 * s)):
        mx, my = int(rng.normal(w / 2, w * 0.08)), int(rng.uniform(0, floor_y))
        if 0 <= mx < w and 0 <= my < h:
            motes[my, mx] = rng.uniform(0.5, 1)
    rgb += blur(motes, 0.5 * s)[..., None] * acc * 3.5

    crowd = Image.new("L", (w, h), 0)
    cd = ImageDraw.Draw(crowd)
    x = -rng.uniform(0, 10 * s)
    while x < w:
        r = rng.uniform(4.2, 6.0) * s
        cy = h - rng.uniform(5.5, 8.5) * s
        cd.ellipse([x - r, cy - r, x + r, cy + r], fill=255)
        cd.ellipse([x - r * 2.1, cy + r * 0.9, x + r * 2.1, cy + r * 4.5], fill=255)
        x += r * rng.uniform(2.6, 3.4)
    cm = np.asarray(crowd, np.float32) / 255
    rgb = mix(rgb, (0.02, 0.015, 0.025), cm)
    rgb += np.clip(cm - np.roll(cm, int(1.2 * s), 0), 0, 1)[..., None] * acc * 0.5
    return np.clip(rgb, 0, 1)


def desk_art(w, h, s, seed):
    """Student's desk under a lamp: ruled notebook with a little budget chart, a leaf, coins, a pen."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rgb = np.array([0.26, 0.15, 0.08]) * (0.7 + 0.5 * fbm(h, w, 2.2 * s, seed, 3, cell_x=48 * s))[..., None]
    for py in np.arange(rng.uniform(0, 30 * s), h, 30 * s):  # plank seams
        rgb[int(py):int(py + max(1, s))] *= 0.45
    light = np.exp(-(((xx - w * 0.25) / (w * 0.6)) ** 2 + ((yy + h * 0.2) / (h * 1.1)) ** 2))
    rgb *= (0.35 + 0.95 * light)[..., None]

    nw, nh = int(w * 0.38), int(h * 1.05)
    nb = Image.new("RGBA", (nw, nh), (0, 0, 0, 0))
    d = ImageDraw.Draw(nb)
    d.rectangle([0, 0, nw - 1, nh - 1], fill=(232, 224, 205, 255))
    for ly in range(int(14 * s), nh, max(2, int(7 * s))):
        d.line([(4 * s, ly), (nw - 4 * s, ly)], fill=(150, 170, 190, 255), width=1)
    d.line([(16 * s, 0), (16 * s, nh)], fill=(200, 70, 60, 255), width=max(1, int(s)))
    for i, bh in enumerate((0.25, 0.4, 0.33, 0.55, 0.48)):
        bx0 = 24 * s + i * 9 * s
        d.rectangle([bx0, nh * 0.62 - bh * nh * 0.45, bx0 + 6 * s, nh * 0.62], fill=(70, 140, 80, 255))
    for k in range(4):
        pts = [(22 * s + j * 3 * s, 16 * s + k * 7 * s - rng.uniform(1, 4) * s) for j in range(int(rng.uniform(8, 18)))]
        d.line(pts, fill=(60, 60, 80, 255), width=1)
    for rx in range(int(10 * s), nw - int(6 * s), max(3, int(9 * s))):
        d.ellipse([rx - 2 * s, -2 * s, rx + 2 * s, 3 * s], outline=(40, 40, 45, 255), width=max(1, int(s)))
    nb = nb.rotate(-7, resample=Image.BICUBIC, expand=True)
    layer = place((h, w), np.asarray(nb, np.float32) / 255, w * 0.06, -h * 0.06)
    layer[..., :3] *= (0.9 + 0.12 * fbm(h, w, 6 * s, seed + 3))[..., None]
    rgb = layer_over(rgb, layer, s, 3, 4, 3, 0.6)

    for fx, fy, rr in ((0.50, 0.80, 9), (0.56, 0.70, 8)):  # coins
        R = rr * s
        dd = np.sqrt((xx - w * fx) ** 2 + (yy - h * fy) ** 2) / R
        disc = smoothstep(1.03, 0.95, dd)
        diff, spec = lighting((np.sqrt(np.clip(1 - dd ** 2, 0, 1)) * 0.25 + smoothstep(0.88, 0.76, dd) * 0.12) * R, 1.0)
        rgb = drop_shadow(rgb, disc, s, 2, 3, 2, 0.6)
        rgb = mix(rgb, np.array([0.85, 0.62, 0.25]) * (0.3 + 0.9 * diff)[..., None] + spec[..., None] * 0.6, disc)

    lf = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lf)
    cx, cy, L, ang = w * 0.72, h * 0.5, h * 0.95, math.radians(-24)

    def pt(t, side):
        width = max(math.sin(math.pi * t), 0) ** 0.8 * L * 0.28  # t < 0 is the stem
        px, py = (t - 0.5) * L, side * width
        return (cx + px * math.cos(ang) - py * math.sin(ang), cy + px * math.sin(ang) + py * math.cos(ang))

    d.line([pt(-0.12, 0), pt(0.02, 0)], fill=(90, 70, 40, 255), width=max(1, int(1.6 * s)))
    d.polygon([pt(t / 30, 1) for t in range(31)] + [pt(1 - t / 30, -1) for t in range(31)], fill=(70, 128, 58, 255))
    leaf = np.asarray(lf, np.float32) / 255
    leaf[..., :3] *= (0.55 + 0.6 * np.clip(blur(leaf[..., 3], 4 * s), 0, 1))[..., None]
    veins = Image.new("L", (w, h), 0)
    dv = ImageDraw.Draw(veins)
    dv.line([pt(0.0, 0), pt(0.98, 0)], fill=255, width=max(1, int(1.3 * s)))
    for t in (0.2, 0.35, 0.5, 0.65, 0.8):
        for side in (1, -1):
            dv.line([pt(t, 0), pt(min(t + 0.12, 0.98), side * 0.75)], fill=200, width=1)
    leaf[..., :3] = mix(leaf[..., :3], (0.75, 0.88, 0.5), np.asarray(veins, np.float32) / 255 * leaf[..., 3] * 0.8)
    rgb = layer_over(rgb, leaf, s, 4, 6, 4, 0.55)

    pen = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(pen)
    d.line([(w * 0.47, h * 0.12), (w * 0.60, h * 0.42)], fill=(30, 40, 80, 255), width=max(2, int(3 * s)))
    d.line([(w * 0.47, h * 0.12), (w * 0.485, h * 0.155)], fill=(220, 180, 90, 255), width=max(2, int(3 * s)))
    rgb = layer_over(rgb, np.asarray(pen, np.float32) / 255, s, 3, 4, 2, 0.6)
    return np.clip(vignette(halftone(np.clip(rgb, 0, 1), s, cell=3.4, strength=0.28), 0.55), 0, 1)


def qr_art(w, h, s, seed):
    """Restaurant table: steaming bowl, chopsticks, and a QR tent card to order from."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rgb = np.array([0.24, 0.085, 0.05]) * (0.7 + 0.5 * fbm(h, w, 2 * s, seed, 3, cell_x=40 * s))[..., None]
    light = np.exp(-(((xx - w * 0.42) / (w * 0.45)) ** 2 + ((yy - h * 0.15) / (h * 0.9)) ** 2))
    rgb *= (0.28 + 1.05 * light)[..., None]

    ch = int(h * 0.84)
    cw = int(ch * 0.82)
    x0, y0 = int(w * 0.66), int(h * 0.12)
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.polygon([(x0 + 4 * s, y0 - 6 * s), (x0 + cw - 4 * s, y0 - 6 * s), (x0 + cw, y0), (x0, y0)], fill=(150, 138, 118, 255))
    d.rectangle([x0, y0, x0 + cw, y0 + ch], fill=(238, 230, 212, 255))
    n, m = 21, cw * 0.1
    cell = (cw - 2 * m) / n
    for r in range(n):
        for c in range(n):
            fr = [(r0, c0) for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)) if r0 <= r < r0 + 7 and c0 <= c < c0 + 7]
            if fr:
                rr, cc = r - fr[0][0], c - fr[0][1]
                on = rr in (0, 6) or cc in (0, 6) or (2 <= rr <= 4 and 2 <= cc <= 4)
            else:
                on = rng.random() < 0.48
            if on:
                d.rectangle([x0 + m + c * cell, y0 + m + r * cell, x0 + m + (c + 1) * cell - 0.5, y0 + m + (r + 1) * cell - 0.5], fill=(26, 14, 10, 255))
    band_y = y0 + m * 1.6 + n * cell
    d.rectangle([x0, band_y, x0 + cw, y0 + ch], fill=(178, 38, 30, 255))
    d.text((x0 + cw / 2, (band_y + y0 + ch) / 2), "SCAN & ORDER", font=font((y0 + ch - band_y) * 0.55), anchor="mm", fill=(240, 228, 205, 255))
    arr = np.asarray(card, np.float32) / 255
    arr[..., :3] *= (0.9 + 0.12 * fbm(h, w, 8 * s, seed + 3))[..., None]
    rgb = layer_over(rgb, arr, s, 6, 3, 3, 0.65)

    bowl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(bowl)
    bx, by, rx = w * 0.30, h * 0.60, h * 0.62
    ry = rx * 0.28
    d.pieslice([bx - rx, by - rx * 0.78, bx + rx, by + rx * 0.78], 0, 180, fill=(150, 34, 26, 255))
    d.ellipse([bx - rx, by - ry, bx + rx, by + ry], fill=(196, 70, 52, 255))
    d.ellipse([bx - rx * 0.88, by - ry * 0.78, bx + rx * 0.88, by + ry * 0.78], fill=(214, 118, 42, 255))
    for _ in range(7):
        yk = by + rng.uniform(-0.5, 0.5) * ry
        d.arc([bx - rx * 0.7, yk - ry * 0.4, bx + rx * 0.6, yk + ry * 0.4], rng.uniform(180, 220), rng.uniform(300, 350), fill=(244, 218, 150, 255), width=max(1, int(s)))
    for _ in range(9):
        gx, gy = bx + rng.uniform(-0.6, 0.6) * rx, by + rng.uniform(-0.5, 0.5) * ry
        d.ellipse([gx - 1.6 * s, gy - 1.2 * s, gx + 1.6 * s, gy + 1.2 * s], fill=(90, 160, 70, 255))
    arr = np.asarray(bowl, np.float32) / 255
    arr[..., :3] *= np.clip(1.15 - 0.6 * (xx - (bx - rx)) / (2 * rx) - 0.4 * np.clip((yy - by) / (rx * 0.78), 0, 1), 0.45, 1.2)[..., None]
    rgb = layer_over(rgb, arr, s, 5, 4, 4, 0.6)
    rgb += (np.exp(-(((xx - (bx - rx * 0.55)) / (rx * 0.12)) ** 2 + ((yy - (by + rx * 0.3)) / (rx * 0.18)) ** 2)) * arr[..., 3] * 0.35)[..., None]
    for k in range(3):  # steam
        t = np.clip((by - ry * 0.3 - yy) / (h * 0.6), 0, 1)
        xc = bx + (k - 1) * rx * 0.35 + np.sin(yy / (7 * s) + k * 2.1) * 3 * s * (1 + 2 * t)
        a = np.exp(-((xx - xc) / ((2.5 + 5 * t) * s)) ** 2) * np.sin(np.pi * t) ** 1.3 * (yy < by - ry * 0.3)
        rgb += (a * (0.5 + 0.5 * fbm(h, w, 6 * s, seed + 10 + k)))[..., None] * np.array([0.9, 0.85, 0.8]) * 0.45

    sticks = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(sticks)
    for off in (0, 4 * s):
        d.line([(w * 0.02, h * 0.97 - off), (w * 0.50, h * 0.80 - off)], fill=(205, 160, 100, 255), width=max(1, int(2.2 * s)))
    rgb = layer_over(rgb, np.asarray(sticks, np.float32) / 255, s, 2, 3, 1.5, 0.5)
    return np.clip(vignette(halftone(np.clip(rgb, 0, 1), s, cell=3.4, strength=0.28), 0.55), 0, 1)


CITIES = (("BERAU", 0.64, 0.17), ("BONTANG", 0.75, 0.40), ("SAMARINDA", 0.63, 0.58),
          ("TENGGARONG", 0.46, 0.52), ("BALIKPAPAN", 0.55, 0.85))


def map_art(w, h, s, seed):
    """Glowing red map of East Kalimantan: coast, the Mahakam river, districts, cities."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    red = np.array([0.92, 0.14, 0.09])
    rgb = np.array([0.12, 0.02, 0.018]) * (0.7 + 0.6 * fbm(h, w, 16 * s, seed))[..., None]
    sea = xx > w * (0.83 + 0.05 * np.sin(yy / h * 6 + 1))
    rgb[sea] *= 0.35
    grid = ((xx % (12 * s)) < max(1, 0.8 * s)) | ((yy % (12 * s)) < max(1, 0.8 * s))
    rgb += grid[..., None] * red * 0.05

    lines = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(lines)
    d.line([(w * (0.83 + 0.05 * math.sin(v / h * 6 + 1)), v) for v in np.linspace(0, h, 40)], fill=255, width=max(1, int(1.4 * s)))
    (_, tgx, tgy), (_, smx, smy) = CITIES[3], CITIES[2]
    d.line([(0, h * 0.42), (w * 0.15, h * 0.50), (w * 0.30, h * 0.44), (tgx * w, tgy * h), (smx * w, smy * h),
            (w * 0.72, h * 0.62), (w * 0.84, h * 0.66)], fill=230, width=max(1, int(2.2 * s)), joint="curve")
    cx, cy = smx * w, smy * h
    for k, ring in enumerate((0.12, 0.26, 0.44, 0.66)):
        pts = []
        for j in range(10):
            a = j * 2 * math.pi / 10 + k
            rr = ring * h * rng.uniform(0.8, 1.2)
            pts.append((cx + rr * math.cos(a) * 1.9, cy + rr * math.sin(a)))
        d.polygon(pts, outline=150)
    for j in range(8):
        a = j * 2 * math.pi / 8 + 0.3
        d.line([(cx, cy), (cx + math.cos(a) * w, cy + math.sin(a) * w)], fill=90, width=1)
    Lm = np.asarray(lines, np.float32) / 255 * (1 - 0.7 * sea)
    rgb = mix(rgb, red * 0.85, Lm * 0.9)
    rgb += blur(Lm, 2.5 * s)[..., None] * red * 0.55

    marks, labels = Image.new("L", (w, h), 0), Image.new("L", (w, h), 0)
    dm, dl = ImageDraw.Draw(marks), ImageDraw.Draw(labels)
    for name, fx, fy in CITIES:
        mx, my, r = fx * w, fy * h, 3.4 * s
        dm.polygon([(mx, my - r), (mx + r, my), (mx, my + r), (mx - r, my)], fill=255)
        dl.text((mx + 5 * s, my), name, font=font(6.5 * s), fill=255, anchor="lm")
    Mk = np.asarray(marks, np.float32) / 255
    rgb += blur(Mk, 3 * s)[..., None] * np.array([1.0, 0.35, 0.2]) * 1.2
    rgb = mix(rgb, (1.0, 0.55, 0.4), Mk)
    rgb = mix(rgb, (0.95, 0.35, 0.25), np.asarray(labels, np.float32) / 255 * 0.9)
    rgb *= (1 - 0.18 * ((yy // max(1, int(1.5 * s))) % 2))[..., None]  # scanlines
    return np.clip(vignette(rgb, 0.6), 0, 1)


def static_art(w, h, s, seed):
    """Dead channel: grey static, a rolling bright band, scanlines."""
    rng = np.random.default_rng(seed)
    yy = np.mgrid[0:h, 0:w][0].astype(np.float32)
    n = 0.6 * rng.random((h, w)) + 0.4 * noise(h, w, 1.5 * s, seed)
    rgb = (0.08 + 0.38 * n)[..., None] * np.array([0.9, 0.92, 1.0])
    rgb += np.exp(-((yy - h * 0.35) / (5 * s)) ** 2)[..., None] * 0.22
    rgb *= (1 - 0.3 * ((yy // max(1, int(s))) % 2))[..., None]
    return np.clip(vignette(rgb, 0.7), 0, 1)
