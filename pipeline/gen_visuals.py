"""Procedurally generated cinematic illustrations (1296x2304, 9:16) for B-roll."""
import sys, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = sys.argv[1]
W, H = 1296, 2304
rng = np.random.default_rng(11)
AMIRI = "/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Bold.ttf"


def fbm(w, h, octaves=6, base=4, seed=0):
    r = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        n = base * 2 ** o
        g = r.random((max(2, int(n * h / w)), n)).astype(np.float32)
        acc += amp * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        tot += amp
        amp *= 0.5
    acc /= tot
    return (acc - acc.min()) / (acc.max() - acc.min() + 1e-6)


def vgrad(top, bot, h=H, w=W, gamma=1.0):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None] ** gamma
    return (np.array(top, np.float32) * (1 - t) + np.array(bot, np.float32) * t) * np.ones((1, w, 1), np.float32)


def glow(img, ksize=0, sigma=40, strength=1.0):
    b = cv2.GaussianBlur(img, (ksize, ksize), sigma)
    return img + b * strength


def stars(img, n=1400, ymax=1.0, seed=1):
    r = np.random.default_rng(seed)
    layer = np.zeros(img.shape[:2], np.float32)
    ys = (r.random(n) ** 1.3 * H * ymax).astype(int)
    xs = (r.random(n) * W).astype(int)
    br = r.random(n) ** 4
    layer[np.clip(ys, 0, H - 1), xs] = br * 255
    big = r.random(n) > 0.985
    for x, y in zip(xs[big], ys[big]):
        cv2.circle(layer, (int(x), int(y)), 2, 255, -1)
    layer = glow(layer, sigma=2, strength=1.5)
    return img + layer[..., None] * np.array([0.9, 0.95, 1.0], np.float32)


def vignette(img, s=0.65):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
    return img * np.clip(1 - s * (d / 1.4) ** 2, 0, 1)[..., None]


def rays(cx, cy, n=18, color=(255, 210, 140), spread=1.0, length=2600, seed=3):
    r = np.random.default_rng(seed)
    layer = np.zeros((H, W), np.float32)
    for i in range(n):
        a = math.pi / 2 + (r.random() - 0.5) * 2.2 * spread
        wdt = r.uniform(0.01, 0.05)
        p1 = (cx + length * math.cos(a - wdt), cy + length * math.sin(a - wdt))
        p2 = (cx + length * math.cos(a + wdt), cy + length * math.sin(a + wdt))
        tmp = np.zeros_like(layer)
        cv2.fillPoly(tmp, [np.array([(cx, cy), p1, p2], np.int32)], r.uniform(0.15, 0.5))
        layer += tmp
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    fall = np.exp(-np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / 1100)
    layer = cv2.GaussianBlur(layer * fall, (0, 0), 18)
    return layer[..., None] * np.array(color, np.float32)


def save(name, img):
    img = np.clip(img, 0, 255).astype(np.uint8)
    # film-like tone: slight teal shadows / warm highlights
    cv2.imwrite(f"{OUT}/{name}.jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])


def arabic(img, text, y, size=150, color=(255, 220, 150), glow_s=1.6):
    pil = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(pil)
    f = ImageFont.truetype(AMIRI, size)
    bb = d.textbbox((0, 0), text, font=f, direction="rtl", language="ar")
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], y), text, font=f, fill=255, direction="rtl", language="ar")
    m = np.asarray(pil, np.float32) / 255
    g = cv2.GaussianBlur(m, (0, 0), 14) * glow_s
    return img * (1 - m[..., None]) + (m + g)[..., None] * np.array(color, np.float32)


# ---------- 1. Night sky over earth horizon (langit dan bumi) ----------
def sky_earth():
    img = vgrad((4, 6, 20), (20, 30, 70), gamma=1.4)
    neb = fbm(W, H, seed=5)
    neb = np.clip((neb - 0.45) * 2.2, 0, 1) ** 2
    img += neb[..., None] * np.array([70, 40, 120], np.float32) * (1 - np.linspace(0, 1, H)[:, None, None])
    img = stars(img, 2200, 0.8)
    # planet curve
    cx, cy, R = W / 2, H * 1.55, H * 0.82
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
    planet = (d < R).astype(np.float32)
    land = fbm(W, H, 7, 6, seed=9)
    surf = np.stack([10 + 30 * land, 25 + 50 * land, 50 + 60 * (1 - land)], -1)
    img = img * (1 - planet[..., None]) + surf * planet[..., None] * np.clip((R - d) / 400 + 0.2, 0, 1)[..., None]
    rim = np.exp(-np.abs(d - R) / 22) + 0.4 * np.exp(-np.abs(d - R) / 120)
    img += rim[..., None] * np.array([120, 180, 255], np.float32)
    # sunrise flare
    sx, sy = W * 0.62, cy - R + 10
    fl = np.exp(-np.sqrt((x - sx) ** 2 + ((y - sy) * 3) ** 2) / 140)
    img += fl[..., None] * np.array([255, 220, 170], np.float32) * 1.4
    img += rays(sx, sy, 22, (255, 200, 150), 1.6, seed=4) * 0.6
    save("sky_earth", vignette(img, 0.5))


# ---------- 2. Golden balance scale (mizan) ----------
def mizan():
    img = vgrad((8, 6, 4), (30, 18, 8), gamma=0.8)
    smoke = fbm(W, H, 6, 3, seed=21)
    img += (smoke ** 3)[..., None] * np.array([90, 60, 30], np.float32)
    img = stars(img, 500, 1.0, seed=8) * 0.9 + img * 0.1
    img += rays(W / 2, 380, 26, (255, 190, 110), 1.3, seed=6) * 0.9
    gold = np.zeros((H, W), np.float32)
    cx = W // 2
    top = 620
    # pillar & base
    cv2.rectangle(gold, (cx - 14, top), (cx + 14, 1700), 1, -1)
    cv2.ellipse(gold, (cx, 1720), (260, 50), 0, 0, 360, 1, -1)
    cv2.rectangle(gold, (cx - 120, 1690), (cx + 120, 1730), 1, -1)
    cv2.circle(gold, (cx, top), 34, 1, -1)
    # beam (tilted: one side heavier)
    ang = math.radians(9)
    L = 470
    lx, ly = cx - L * math.cos(ang), top + 40 - L * math.sin(ang)
    rx, ry = cx + L * math.cos(ang), top + 40 + L * math.sin(ang)
    cv2.line(gold, (int(lx), int(ly)), (int(rx), int(ry)), 1, 18, cv2.LINE_AA)
    for (px, py) in ((lx, ly), (rx, ry)):
        cv2.circle(gold, (int(px), int(py)), 16, 1, -1)
        bottom = py + 520
        for dx in (-170, 0, 170):
            cv2.line(gold, (int(px), int(py)), (int(px + dx), int(bottom)), 0.8, 4, cv2.LINE_AA)
        cv2.ellipse(gold, (int(px), int(bottom)), (190, 46), 0, 0, 180, 1, -1)
        cv2.ellipse(gold, (int(px), int(bottom)), (190, 16), 0, 0, 360, 1, -1)
    # glowing heavy side contents
    pr = np.zeros_like(gold)
    cv2.circle(pr, (int(rx), int(ry + 480)), 95, 1, -1)
    shade = 0.55 + 0.45 * fbm(W, H, 4, 8, seed=3)
    metal = gold[..., None] * shade[..., None] * np.array([255, 196, 92], np.float32)
    img = img * (1 - np.clip(gold, 0, 1)[..., None]) + metal
    img += cv2.GaussianBlur(gold, (0, 0), 30)[..., None] * np.array([255, 170, 70], np.float32) * 0.8
    img += cv2.GaussianBlur(pr, (0, 0), 50)[..., None] * np.array([255, 240, 190], np.float32) * 1.8
    img += pr[..., None] * np.array([255, 245, 210], np.float32)
    # floating particles
    r = np.random.default_rng(2)
    p = np.zeros((H, W), np.float32)
    for _ in range(260):
        cv2.circle(p, (int(r.random() * W), int(r.random() * H)), int(r.integers(1, 5)), float(r.random()), -1)
    img += cv2.GaussianBlur(p, (0, 0), 3)[..., None] * np.array([255, 200, 120], np.float32)
    save("mizan", vignette(img, 0.7))


# ---------- 3. Water / wudhu droplets ----------
def water():
    img = vgrad((4, 30, 40), (2, 10, 18), gamma=0.9)
    caust = fbm(W, H, 6, 10, seed=31)
    caust = np.abs(np.sin(caust * 28)) ** 12
    img += caust[..., None] * np.array([60, 200, 210], np.float32) * 0.6 * np.linspace(1, 0.2, H)[:, None, None]
    # ripples on surface (lower half)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2, H * 0.68
    d = np.sqrt((x - cx) ** 2 + ((y - cy) * 3.2) ** 2)
    rip = (np.sin(d / 18) * 0.5 + 0.5) ** 6 * np.exp(-d / 520) * (y > H * 0.45)
    img += rip[..., None] * np.array([150, 240, 255], np.float32)
    img += rays(W / 2, -200, 20, (150, 230, 255), 0.5, seed=12) * 0.7
    # falling droplet
    drop = np.zeros((H, W), np.float32)
    cv2.ellipse(drop, (W // 2, int(H * 0.40)), (42, 60), 0, 0, 360, 1, -1)
    cv2.fillPoly(drop, [np.array([(W // 2 - 40, int(H * 0.40) - 20), (W // 2 + 40, int(H * 0.40) - 20), (W // 2, int(H * 0.40) - 140)], np.int32)], 1)
    drop = cv2.GaussianBlur(drop, (0, 0), 2)
    img += drop[..., None] * np.array([170, 240, 255], np.float32) * 0.8
    img += cv2.GaussianBlur(drop, (0, 0), 40)[..., None] * np.array([90, 220, 255], np.float32) * 1.5
    # splash crown
    r = np.random.default_rng(5)
    for i in range(40):
        a = math.pi + r.random() * math.pi
        rr = r.uniform(60, 260)
        px, py = cx + rr * math.cos(a) * 1.6, cy + rr * math.sin(a) * 0.9
        cv2.circle(img, (int(px), int(py)), int(r.integers(3, 12)), (190, 245, 255), -1, cv2.LINE_AA)
    img = glow(img, sigma=6, strength=0.25)
    save("water", vignette(img, 0.6))


# ---------- 4. Mosque silhouette with crescent at dusk ----------
def mosque():
    img = vgrad((14, 10, 40), (220, 120, 60), gamma=1.6)
    clouds = fbm(W, H, 6, 3, seed=41)
    img += (np.clip(clouds - 0.5, 0, 1) * 2)[..., None] * np.array([120, 60, 80], np.float32) * np.linspace(0.3, 1, H)[:, None, None]
    img = stars(img, 900, 0.45, seed=3)
    # crescent
    m = np.zeros((H, W), np.float32)
    cv2.circle(m, (int(W * 0.7), 520), 120, 1, -1, cv2.LINE_AA)
    cv2.circle(m, (int(W * 0.7) + 55, 490), 112, 0, -1, cv2.LINE_AA)
    img += cv2.GaussianBlur(m, (0, 0), 40)[..., None] * np.array([255, 230, 170], np.float32)
    img = img * (1 - m[..., None]) + m[..., None] * np.array([255, 245, 210], np.float32)
    # sun glow at horizon
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    hz = H * 0.74
    img += (np.exp(-np.sqrt((x - W / 2) ** 2 + ((y - hz) * 2) ** 2) / 380))[..., None] * np.array([255, 160, 80], np.float32)
    # silhouette
    s = np.zeros((H, W), np.uint8)
    base = int(hz)
    cv2.rectangle(s, (0, base), (W, H), 255, -1)
    cx = W // 2
    cv2.rectangle(s, (cx - 330, base - 260), (cx + 330, base), 255, -1)
    cv2.ellipse(s, (cx, base - 260), (230, 260), 0, 180, 360, 255, -1)
    cv2.rectangle(s, (cx - 8, base - 600), (cx + 8, base - 500), 255, -1)
    for sx in (cx - 380, cx + 380):
        cv2.rectangle(s, (sx - 40, base - 760), (sx + 40, base), 255, -1)
        cv2.fillPoly(s, [np.array([(sx - 48, base - 760), (sx + 48, base - 760), (sx, base - 900)], np.int32)], 255)
        cv2.rectangle(s, (sx - 55, base - 560), (sx + 55, base - 540), 255, -1)
    for sx in (cx - 200, cx + 200):
        cv2.ellipse(s, (sx, base - 260), (80, 90), 0, 180, 360, 255, -1)
    for i in range(-2, 3):
        cv2.ellipse(s, (cx + i * 110, base - 90), (36, 60), 0, 180, 360, 0, -1)
        cv2.rectangle(s, (cx + i * 110 - 36, base - 90), (cx + i * 110 + 36, base - 10), 0, -1)
    sil = s.astype(np.float32)[..., None] / 255
    win = (1 - sil) * (np.asarray(s[..., None]) == 0) * 0
    img = img * (1 - sil) + sil * np.array([12, 8, 18], np.float32)
    # lit windows
    lw = np.zeros((H, W), np.float32)
    for i in range(-2, 3):
        cv2.ellipse(lw, (cx + i * 110, base - 90), (30, 54), 0, 180, 360, 1, -1)
        cv2.rectangle(lw, (cx + i * 110 - 30, base - 90), (cx + i * 110 + 30, base - 16), 1, -1)
    img += lw[..., None] * np.array([255, 190, 90], np.float32) * 0.9 + cv2.GaussianBlur(lw, (0, 0), 25)[..., None] * np.array([255, 170, 70], np.float32)
    save("mosque", vignette(img, 0.55))


# ---------- 5. Divine light through clouds ----------
def light():
    img = vgrad((30, 40, 60), (6, 8, 16), gamma=0.8)
    c = fbm(W, H, 7, 3, seed=51)
    img += (c ** 2.2)[..., None] * np.array([150, 160, 190], np.float32)
    img += rays(W / 2, 250, 30, (255, 230, 180), 1.0, seed=17) * 1.3
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    img += np.exp(-np.sqrt((x - W / 2) ** 2 + (y - 250) ** 2) / 170)[..., None] * np.array([255, 240, 210], np.float32) * 1.6
    save("light", vignette(img, 0.6))


# ---------- 6. Calligraphy cards ----------
def callig(name, lines, sub_seed=61):
    img = vgrad((10, 18, 22), (2, 4, 6), gamma=0.9)
    # geometric islamic pattern (8-point stars) faint
    pat = np.zeros((H, W), np.float32)
    step = 216
    for yy in range(0, H + step, step):
        for xx in range(0, W + step, step):
            for k in range(2):
                pts = []
                for j in range(4):
                    a = math.pi / 4 * k + j * math.pi / 2
                    pts.append((xx + 80 * math.cos(a), yy + 80 * math.sin(a)))
                cv2.polylines(pat, [np.array(pts, np.int32)], True, 1, 2, cv2.LINE_AA)
    img += pat[..., None] * np.array([40, 90, 80], np.float32) * 0.5
    img += rays(W / 2, H * 0.45, 20, (255, 200, 130), 1.6, seed=sub_seed) * 0.35
    y0 = H * 0.5 - len(lines) * 130
    for i, (t, sz) in enumerate(lines):
        img = arabic(img, t, int(y0 + i * 270), sz)
    save(name, vignette(img, 0.7))


sky_earth(); mizan(); water(); mosque(); light()
callig("callig_hadith", [("الطُّهُورُ شَطْرُ الْإِيمَانِ", 120), ("وَالْحَمْدُ لِلَّهِ تَمْلَأُ الْمِيزَانَ", 110)])
callig("callig_hamdalah", [("الْحَمْدُ لِلَّهِ", 230)], 62)
print("ok")
