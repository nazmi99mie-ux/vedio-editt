"""Ilustrasi vektor yang dilukis sendiri (tiada isu hak cipta):
- corak geometri Islam (bintang 8 bucu)
- babak penerbangan Kuala Lumpur -> Jeddah dengan kapal terbang & awan
- siluet Masjid Nabawi (kubah hijau), bulan sabit, bintang & tanglung
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
GOLD = (247, 170, 40)


def ease_inout(x):
    x = min(max(x, 0), 1)
    return x * x * (3 - 2 * x)


def sky(top, mid, bottom, split=0.55):
    y = np.linspace(0, 1, H)[:, None, None]
    top, mid, bottom = (np.array(c, np.float32) for c in (top, mid, bottom))
    a = np.clip(y / split, 0, 1)
    b = np.clip((y - split) / (1 - split), 0, 1)
    col = np.where(y < split, top * (1 - a) + mid * a, mid * (1 - b) + bottom * b)
    return Image.fromarray(np.repeat(col, W, 1).clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")


# ------------------------------------------------------------------ corak geometri
def star8(cx, cy, r):
    pts = []
    for sq in (0, 45):
        pts.append([(cx + r * math.cos(math.radians(sq + 45 + 90 * k)),
                     cy + r * math.sin(math.radians(sq + 45 + 90 * k))) for k in range(4)])
    return pts


def pattern_layer(color=GOLD, alpha=40, cell=180, width=3):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for gy in range(-1, H // cell + 2):
        for gx in range(-1, W // cell + 2):
            cx, cy = gx * cell + (cell // 2 if gy % 2 else 0), gy * cell
            for sq in star8(cx, cy, cell * 0.42):
                d.polygon(sq, outline=color + (alpha,), width=width)
            d.ellipse((cx - cell * 0.12, cy - cell * 0.12, cx + cell * 0.12, cy + cell * 0.12),
                      outline=color + (alpha,), width=width)
    return im


# ------------------------------------------------------------------ bintang
RNG = np.random.default_rng(3)
STARS = [(RNG.uniform(0, W), RNG.uniform(0, H * 0.6), RNG.uniform(1.5, 4), RNG.uniform(0, 6.28)) for _ in range(140)]


def draw_stars(im, t, fade_y=0.6):
    d = ImageDraw.Draw(im)
    for x, y, r, ph in STARS:
        a = int(255 * (0.45 + 0.55 * math.sin(t * 3 + ph) ** 2) * max(0.0, 1 - y / (H * fade_y)) ** 0.5)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 245, 220, a))


# ------------------------------------------------------------------ awan
def cloud(w, h, alpha=200, seed=0):
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for _ in range(14):
        cx, cy = rng.uniform(0.3, 0.7) * w, rng.uniform(0.5, 0.62) * h
        r = rng.uniform(0.08, 0.15) * w
        d.ellipse((cx - r, cy - r * 0.7, cx + r, cy + r * 0.7), fill=(255, 236, 215, alpha))
    d.rounded_rectangle((0.2 * w, 0.58 * h, 0.8 * w, 0.72 * h), radius=int(0.07 * h), fill=(255, 236, 215, alpha))
    return im.filter(ImageFilter.GaussianBlur(w * 0.02))


CLOUDS = [cloud(700, 300, 170, s) for s in range(4)]


# ------------------------------------------------------------------ kapal terbang (pandangan atas)
def plane_icon(size=200):
    s = size / 100
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = lambda pts: [(x * s, y * s) for x, y in pts]
    # badan menghala ke kanan (+x)
    d.polygon(P([(8, 47), (80, 45), (94, 50), (80, 55), (8, 53)]), fill=(255, 255, 255, 255))
    d.polygon(P([(42, 46), (62, 46), (38, 8), (30, 8)]), fill=(255, 255, 255, 255))      # sayap
    d.polygon(P([(42, 54), (62, 54), (38, 92), (30, 92)]), fill=(255, 255, 255, 255))
    d.polygon(P([(10, 47), (20, 47), (10, 30), (5, 30)]), fill=(255, 255, 255, 255))     # ekor
    d.polygon(P([(10, 53), (20, 53), (10, 70), (5, 70)]), fill=(255, 255, 255, 255))
    d.polygon(P([(82, 47), (90, 50), (82, 53)]), fill=GOLD + (255,))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 90), mask=im.getchannel("A"))
    out = Image.new("RGBA", (size + 30, size + 30), (0, 0, 0, 0))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)), (22, 26))
    out.alpha_composite(im, (8, 8))
    return out


PLANE = plane_icon(210)


def makkah_skyline(color=(25, 18, 40, 255)):
    """Siluet mudah kota Makkah: menara jam & menara-menara masjid."""
    im = Image.new("RGBA", (W, 520), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    base = 520
    # bangunan rendah
    rng = np.random.default_rng(5)
    x = 0
    while x < W:
        w = rng.integers(60, 140); h = rng.integers(80, 200)
        d.rectangle((x, base - h, x + w, base), fill=color); x += w - 5
    # menara jam
    cx = 330
    d.rectangle((cx - 70, base - 330, cx + 70, base), fill=color)
    d.rectangle((cx - 50, base - 420, cx + 50, base - 330), fill=color)
    d.polygon([(cx - 40, base - 420), (cx + 40, base - 420), (cx, base - 500)], fill=color)
    d.ellipse((cx - 34, base - 410, cx + 34, base - 342), fill=(255, 230, 160, 255))
    d.ellipse((cx - 28, base - 404, cx + 28, base - 348), fill=(250, 250, 240, 255))
    d.line((cx, base - 376, cx, base - 398), fill=color, width=4)
    d.line((cx, base - 376, cx + 14, base - 370), fill=color, width=4)
    # menara masjid
    for mx in (620, 700, 860, 940):
        d.rectangle((mx - 12, base - 330, mx + 12, base), fill=color)
        d.rectangle((mx - 20, base - 250, mx + 20, base - 238), fill=color)
        d.rectangle((mx - 18, base - 320, mx + 18, base - 310), fill=color)
        d.polygon([(mx - 12, base - 330), (mx + 12, base - 330), (mx, base - 380)], fill=color)
    d.rectangle((560, base - 140, 1000, base), fill=color)
    return im


SKYLINE = makkah_skyline()
FLIGHT_BG = sky((10, 22, 60), (180, 90, 80), (250, 175, 90), split=0.62)
PATTERN_FAINT = pattern_layer(alpha=22)


def bezier(p0, p1, p2, t):
    return ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
            (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])


def flight_frame(lt, d, label_font, small_font):
    im = FLIGHT_BG.copy()
    draw_stars(im, lt, fade_y=0.55)
    im.alpha_composite(PATTERN_FAINT)
    # awan bergerak (paralaks)
    for i, c in enumerate(CLOUDS):
        sp = 60 + 40 * i
        x = int((i * 330 - lt * sp) % (W + 700)) - 700
        y = 820 + i * 170
        im.alpha_composite(c, (x, y))
    im.alpha_composite(SKYLINE, (0, H - 520 + int(30 * (1 - ease_inout(lt / d)))))
    # laluan penerbangan
    p0, p1, p2 = (250, 1300), (560, 650), (880, 1180)
    k = ease_inout((lt - 0.2) / (d - 1.0))
    dr = ImageDraw.Draw(im)
    n = 60
    for i in range(int(n * k)):
        if i % 2 == 0:
            a, b = bezier(p0, p1, p2, i / n), bezier(p0, p1, p2, (i + 1) / n)
            dr.line((a, b), fill=(255, 255, 255, 230), width=7)
    for (px, py), name in ((p0, "KUALA LUMPUR"), (p2, "JEDDAH")):
        dr.ellipse((px - 20, py - 20, px + 20, py + 20), fill=GOLD + (255,), outline=(255, 255, 255, 255), width=5)
        dr.text((px, py + 38), name, font=label_font, fill=(255, 255, 255, 255), anchor="mt",
                stroke_width=4, stroke_fill=(20, 20, 40))
    # denyut di destinasi
    if k > 0.95:
        r = 20 + ((lt * 60) % 60)
        dr.ellipse((p2[0] - r, p2[1] - r, p2[0] + r, p2[1] + r), outline=GOLD + (int(255 * (1 - (r - 20) / 60)),), width=5)
    # kapal terbang
    kp = min(k, 0.995)
    pos = bezier(p0, p1, p2, kp)
    nxt = bezier(p0, p1, p2, kp + 0.005)
    ang = -math.degrees(math.atan2(nxt[1] - pos[1], nxt[0] - pos[0]))
    sc = 1.0 - 0.45 * max(0.0, (k - 0.75) / 0.25)          # mengecil ketika mendarat
    pl = PLANE.resize((int(PLANE.width * sc), int(PLANE.height * sc)), Image.BICUBIC)
    pl = pl.rotate(ang, resample=Image.BICUBIC, expand=True)
    im.alpha_composite(pl, (int(pos[0] - pl.width / 2), int(pos[1] - pl.height / 2)))
    return im


# ------------------------------------------------------------------ Masjid Nabawi (kubah hijau)
def dome_silhouette():
    im = Image.new("RGBA", (W, 900), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    base = 900
    dark = (14, 22, 38, 255)
    # bangunan dengan gerbang
    d.rectangle((0, base - 300, W, base), fill=dark)
    for x in range(30, W, 110):
        d.rounded_rectangle((x, base - 240, x + 70, base - 60), radius=35, fill=(255, 205, 120, 255))
        d.rounded_rectangle((x + 6, base - 234, x + 64, base - 66), radius=30, fill=(255, 225, 160, 255))
    # kubah hijau
    cx, cy, r = 540, base - 330, 200
    d.rectangle((cx - 220, base - 360, cx + 220, base - 290), fill=dark)
    d.rectangle((cx - r, cy - 60, cx + r, cy + 20), fill=(20, 120, 70, 255))
    d.pieslice((cx - r, cy - r - 60, cx + r, cy + r - 60), 180, 360, fill=(30, 150, 85, 255))
    d.arc((cx - r, cy - r - 60, cx + r, cy + r - 60), 180, 360, fill=GOLD + (255,), width=6)
    d.pieslice((cx - r + 30, cy - r - 40, cx + r - 120, cy + r - 80), 200, 260, fill=(70, 190, 120, 255))
    d.rectangle((cx - 6, cy - r - 140, cx + 6, cy - r - 60), fill=GOLD + (255,))
    d.ellipse((cx - 16, cy - r - 110, cx + 16, cy - r - 78), fill=GOLD + (255,))
    d.chord((cx - 22, cy - r - 175, cx + 22, cy - r - 131), 90, 270, fill=GOLD + (255,))
    # menara
    for mx, h in ((120, 760), (300, 640), (780, 640), (960, 760)):
        d.rectangle((mx - 22, base - h, mx + 22, base - 280), fill=dark)
        for by in (h - 140, h - 330):
            d.rectangle((mx - 36, base - by - 12, mx + 36, base - by + 4), fill=dark)
            d.rectangle((mx - 30, base - by - 34, mx + 30, base - by - 12), fill=(255, 215, 140, 255))
        d.polygon([(mx - 22, base - h), (mx + 22, base - h), (mx, base - h - 90)], fill=dark)
        d.rectangle((mx - 3, base - h - 120, mx + 3, base - h - 90), fill=GOLD + (255,))
    return im


def lantern(size=150):
    im = Image.new("RGBA", (size, int(size * 2.2)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = size
    d.line((s / 2, 0, s / 2, s * 0.6), fill=GOLD + (255,), width=4)
    d.polygon([(s * 0.3, s * 0.75), (s * 0.7, s * 0.75), (s / 2, s * 0.55)], fill=GOLD + (255,))
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((0, s * 0.7, s, s * 1.8), fill=(255, 200, 90, 150))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(s * 0.18)))
    d = ImageDraw.Draw(im)
    d.polygon([(s * 0.25, s * 0.78), (s * 0.75, s * 0.78), (s * 0.82, s * 1.3), (s * 0.68, s * 1.75),
               (s * 0.32, s * 1.75), (s * 0.18, s * 1.3)], fill=(255, 225, 140, 255), outline=GOLD + (255,), width=5)
    for x in (0.4, 0.5, 0.6):
        d.line((s * x, s * 0.8, s * x, s * 1.72), fill=(200, 120, 20, 255), width=3)
    d.polygon([(s * 0.32, s * 1.75), (s * 0.68, s * 1.75), (s / 2, s * 2.05)], fill=GOLD + (255,))
    return im


DOME = dome_silhouette()
LANTERN = lantern()
NIGHT_BG = sky((6, 14, 40), (25, 50, 95), (70, 80, 120), split=0.65)
PATTERN_GREEN = pattern_layer(color=(120, 200, 140), alpha=18)


def dome_frame(lt, d):
    im = NIGHT_BG.copy()
    im.alpha_composite(PATTERN_GREEN)
    draw_stars(im, lt, fade_y=0.7)
    dr = ImageDraw.Draw(im)
    # bulan sabit bercahaya
    mx, my, mr = 850, 675, 105
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((mx - 220, my - 220, mx + 220, my + 220), fill=(255, 230, 170, 70))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(60)))
    moon = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(moon)
    md.ellipse((mx - mr, my - mr, mx + mr, my + mr), fill=(255, 238, 190, 255))
    md.ellipse((mx - mr + 50, my - mr - 25, mx + mr + 50, my + mr - 25), fill=(0, 0, 0, 0))
    im.alpha_composite(moon)
    # siluet dengan zum perlahan
    z = 1.0 + 0.06 * ease_inout(lt / d)
    dm = DOME.resize((int(W * z), int(900 * z)), Image.BICUBIC)
    lift = 400                                   # naikkan supaya kubah tidak dilindungi sari kata
    y0 = H - dm.height - lift + int(40 * (1 - ease_inout(lt / 0.8)))
    im.alpha_composite(dm, ((W - dm.width) // 2, y0))
    ImageDraw.Draw(im).rectangle((0, y0 + dm.height - 2, W, H), fill=(14, 22, 38, 255))
    # tanglung berayun
    for i, (lx, ly, sc) in enumerate(((150, -40, 1.0), (930, -80, 0.8), (360, -140, 0.6))):
        ang = 6 * math.sin(lt * 2.2 + i)
        ln = LANTERN.resize((int(LANTERN.width * sc), int(LANTERN.height * sc)), Image.BICUBIC)
        ln = ln.rotate(ang, resample=Image.BICUBIC, expand=True, center=(ln.width / 2, 0))
        im.alpha_composite(ln, (int(lx - ln.width / 2), ly + 560))
    return im
