import os, sys, math, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from multiprocessing import Pool

D = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
TOTAL = 24.5
NF = int(TOTAL * FPS)
PHOTO = os.path.join(D, "ustaz_photo_v2.jpg")
SRC_FR = os.path.join(D, "frames/src/%04d.png")
OUT = os.path.join(D, "out")
os.makedirs(OUT, exist_ok=True)

# ---------------- edit decision list (source seconds -> output seconds) ----
TEASER = (24.35, 26.10, 0.15)
SEGS = [(9.15, 13.35, 3.70), (13.85, 19.60, 7.90), (19.95, 26.15, 13.65)]

WORDS = [  # (text, src_start, src_end)
    ("Dan", 9.30, 9.90), ("dijadikan", 9.90, 11.10), ("Allah", 11.30, 12.20), ("Ta'ala", 12.20, 13.20),
    ("bagi", 14.00, 14.60), ("mereka", 14.60, 15.10), ("itu", 15.10, 15.60),
    ("akan", 15.90, 16.40), ("ilmu", 16.40, 17.20), ("yang", 17.20, 17.60), ("mudah", 17.60, 18.20),
    ("difaham", 18.20, 18.90), ("akan", 18.90, 19.20), ("dia", 19.20, 19.50),
    ("dan", 20.10, 20.80), ("dapat", 20.80, 21.40), ("bagi", 21.40, 22.00),
    ("segala", 22.00, 22.70), ("orang", 22.70, 23.30), ("mengikut", 23.45, 24.30),
    ("suruhan", 24.40, 24.95), ("Allah", 24.95, 25.30), ("dan", 25.30, 25.50), ("Rasul-Nya", 25.50, 26.00),
]
GROUPS = [[0, 1], [2, 3], [4, 5, 6], [7, 8], [9, 10], [11, 12, 13], [14, 15, 16], [17, 18], [19], [20, 21], [22, 23]]
KEY = {"allah", "ta'ala", "ilmu", "mudah", "difaham", "suruhan", "rasul-nya", "segala", "orang"}


def s2o(t, segs):
    for a, b, o in segs:
        if a - 0.01 <= t <= b + 0.01:
            return t - a + o
    return None


def build_groups(word_idx_groups, segs):
    out = []
    for g in word_idx_groups:
        ws = []
        for i in g:
            txt, a, b = WORDS[i]
            ws.append((txt, s2o(a, segs), s2o(b, segs)))
        out.append(ws)
    for k, g in enumerate(out):
        start = g[0][1] - 0.06
        end = out[k + 1][0][1] - 0.06 if k + 1 < len(out) else g[-1][2] + 0.5
        end = min(end, g[-1][2] + 0.9)
        out[k] = (start, end, g)
    return out


SUB_MAIN = build_groups(GROUPS, SEGS)
SUB_TEASER = build_groups([[20, 21], [22, 23]], [TEASER])
SUB_TEASER = [(s, min(e, 1.95), g) for s, e, g in SUB_TEASER]

# visual timeline: (start, end, source, zoom0, zoom1, center0, center1)
VIS = [
    (0.0, 1.9, "U", 1.32, 1.12, (0.47, 0.38), (0.47, 0.42)),
    (1.9, 3.7, "P3", 1.00, 1.10, (0.50, 0.50), (0.48, 0.48)),
    (3.7, 7.9, "U", 1.00, 1.09, (0.47, 0.50), (0.46, 0.45)),
    (7.9, 10.7, "P1", 1.0, 1.08, (0.45, 0.5), (0.55, 0.5)),
    (10.7, 13.65, "U", 1.30, 1.45, (0.46, 0.40), (0.46, 0.42)),
    (13.65, 16.7, "P2", 1.12, 1.12, (0.38, 0.55), (0.58, 0.55)),
    (16.7, 19.85, "U", 1.06, 1.20, (0.48, 0.48), (0.47, 0.42)),
    (19.85, TOTAL, "P3", 1.04, 1.20, (0.50, 0.52), (0.50, 0.45)),
]
CUTS = [v[0] for v in VIS[1:]]

PANELS = {"P1": (200, 60, 400, 300), "P2": (0, 360, 480, 360), "P3": (180, 752, 436, 327)}


def ease(x):
    x = min(max(x, 0), 1)
    return x * x * (3 - 2 * x)


def ease_out_back(x, s=1.9):
    x = min(max(x, 0), 1) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


# ---------------- assets ----------------
def load_font(path, size, wght=None):
    f = ImageFont.truetype(path, size)
    if wght:
        try:
            f.set_variation_by_axes([wght])
        except Exception:
            pass
    return f


MONT = os.path.join(D, "fonts/Montserrat.ttf")
CINZ = os.path.join(D, "fonts/Cinzel.ttf")

A = {}


def audio_features():
    import wave
    with wave.open(os.path.join(D, "voice48.wav")) as w:
        v = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    SR = 48000
    tl = np.zeros(int(TOTAL * SR) + SR, np.float32)
    for (a, b, o) in [TEASER] + SEGS:
        seg = v[int(a * SR):int(b * SR)]
        i = int(o * SR)
        tl[i:i + len(seg)] = seg
    env = np.zeros(NF, np.float32)
    bars = np.zeros((NF, 18), np.float32)
    edges = np.geomspace(120, 3800, 19)
    fr = np.fft.rfftfreq(2048, 1 / SR)
    for k in range(NF):
        c = int(k / FPS * SR)
        x = tl[max(0, c - 1024):c + 1024]
        if len(x) < 2048:
            x = np.pad(x, (0, 2048 - len(x)))
        env[k] = np.sqrt(np.mean(x ** 2))
        X = np.abs(np.fft.rfft(x * np.hanning(2048)))
        bars[k] = [X[(fr >= edges[j]) & (fr < edges[j + 1])].mean() for j in range(18)]
    env = env / (np.percentile(env, 97) + 1e-9)
    bars = np.log1p(bars / (np.percentile(bars, 97) + 1e-9) * 8) / np.log1p(8)
    sm = np.zeros_like(env); sb = np.zeros_like(bars)
    for k in range(NF):
        p = sm[k - 1] if k else 0
        sm[k] = p + (env[k] - p) * (0.6 if env[k] > p else 0.18)
        pb = sb[k - 1] if k else 0
        sb[k] = pb + (bars[k] - pb) * np.where(bars[k] > pb, 0.7, 0.25)
    A["env"] = np.clip(sm, 0, 1.2)
    A["bars"] = np.clip(sb, 0, 1.1)


def init():
    ph = Image.open(PHOTO).convert("RGB").crop((0, 20, 709, 845))
    big = ph.resize((ph.width * 3, ph.height * 3), Image.LANCZOS).filter(ImageFilter.UnsharpMask(3, 80, 2))
    A["U"] = big
    A["U_bg"] = cover(ph, W, H).filter(ImageFilter.GaussianBlur(40))
    A["fgbox"] = {"U": (0, 170, 1080, 1257), "P": (0, 470, 1080, 810)}
    A["mask"] = {k: feather_mask(w, h) for k, (x, y, w, h) in A["fgbox"].items()}
    A["P_bg"] = {}
    f0 = Image.open(SRC_FR % 200).convert("RGB")
    for k, (x, y, w, h) in PANELS.items():
        A["P_bg"][k] = cover(f0.crop((x, y, x + w, y + h)), W, H).filter(ImageFilter.GaussianBlur(45))
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H * 0.45) / (H * 0.6)) ** 2)
    A["vig"] = np.clip(1 - 0.55 * np.clip(r - 0.45, 0, 1) ** 1.6, 0.35, 1)[..., None].astype(np.float32)
    A["leak"] = np.exp(-(((xx - W * 0.9) / 600.0) ** 2 + ((yy - H * 0.15) / 700.0) ** 2)).astype(np.float32)
    rng = np.random.default_rng(7)
    A["parts"] = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(4, 14), rng.uniform(8, 40), rng.uniform(0, 6.28),
                   rng.uniform(0.15, 0.5)) for _ in range(45)]
    A["fonts"] = {}
    audio_features()
    bx, by, bw, bh = A["fgbox"]["U"]
    ring = Image.new("L", (W, H), 0)
    ImageDraw.Draw(ring).rounded_rectangle((bx + 30, by + 60, bx + bw - 30, by + bh - 60), 60, outline=255, width=40)
    ring = np.asarray(ring.filter(ImageFilter.GaussianBlur(60)), np.float32) / 255
    A["ring"] = ring[..., None]
    A["wcache"] = {}
    # tone curve LUT (s-curve, warm highlights / teal shadows)
    x = np.linspace(0, 1, 256)
    s = x + 0.12 * np.sin(2 * np.pi * x) * -1 * 0.9
    s = np.clip(0.5 + (s - 0.5) * 1.08, 0, 1)
    lr = np.clip(s + 0.035 * x ** 1.5 - 0.01, 0, 1)
    lg = np.clip(s + 0.005, 0, 1)
    lb = np.clip(s - 0.04 * x ** 1.5 + 0.035 * (1 - x) ** 2, 0, 1)
    A["lut"] = (np.stack([lr, lg, lb], 1) * 255).astype(np.uint8)


def cover(img, w, h):
    s = max(w / img.width, h / img.height)
    im = img.resize((int(img.width * s + 1), int(img.height * s + 1)), Image.LANCZOS)
    x = (im.width - w) // 2
    y = (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def feather_mask(w, h, f=140):
    m = np.ones((h, w), np.float32)
    ramp = np.linspace(0, 1, f) ** 1.5
    m[:f] *= ramp[:, None]
    m[-f:] *= ramp[::-1][:, None]
    side = 40
    r2 = np.linspace(0, 1, side)
    m[:, :side] *= r2[None]
    m[:, -side:] *= r2[::-1][None]
    return Image.fromarray((m * 255).astype(np.uint8))


def font(path, size, wght):
    k = (path, size, wght)
    if k not in A["fonts"]:
        A["fonts"][k] = load_font(path, size, wght)
    return A["fonts"][k]


def word_img(txt, size, color, stroke=9, glow=None, path=MONT, wght=900):
    k = (txt, size, color, stroke, glow, path, wght)
    if k in A["wcache"]:
        return A["wcache"][k]
    f = font(path, size, wght)
    bb = f.getbbox(txt, stroke_width=stroke)
    pad = 40
    w, h = bb[2] - bb[0] + pad * 2, bb[3] - bb[1] + pad * 2
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((pad - bb[0] + 4, pad - bb[1] + 8), txt, font=f, fill=(0, 0, 0, 200),
                            stroke_width=stroke, stroke_fill=(0, 0, 0, 200))
    sh = sh.filter(ImageFilter.GaussianBlur(8))
    if glow:
        g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((pad - bb[0], pad - bb[1]), txt, font=f, fill=glow + (255,), stroke_width=stroke + 6,
                               stroke_fill=glow + (255,))
        g = g.filter(ImageFilter.GaussianBlur(16))
        sh = Image.alpha_composite(sh, g)
    d.text((pad - bb[0], pad - bb[1]), txt, font=f, fill=color + (255,), stroke_width=stroke,
           stroke_fill=(10, 10, 10, 255))
    out = Image.alpha_composite(sh, base)
    A["wcache"][k] = (out, pad, bb[2] - bb[0])
    return A["wcache"][k]


def paste_scaled(canvas, img, cx, cy, scale, alpha):
    if alpha <= 0.01 or scale <= 0.02:
        return
    w, h = max(1, int(img.width * scale)), max(1, int(img.height * scale))
    im = img.resize((w, h), Image.BILINEAR)
    if alpha < 0.999:
        a = np.asarray(im).copy()
        a[..., 3] = (a[..., 3] * alpha).astype(np.uint8)
        im = Image.fromarray(a)
    canvas.alpha_composite(im, (int(cx - w / 2), int(cy - h / 2)))


# ---------------- layers ----------------
def src_frame(t_src):
    i = min(400, max(1, int(t_src * 12.5) + 1))
    return Image.open(SRC_FR % i).convert("RGB")


def visual(t):
    for (a, b, src, z0, z1, c0, c1) in VIS:
        if a <= t < b or (t >= b and b == TOTAL):
            p = (t - a) / (b - a)
            break
    pe = ease(p) * 0.6 + p * 0.4
    z = z0 + (z1 - z0) * pe
    cx = c0[0] + (c1[0] - c0[0]) * pe
    cy = c0[1] + (c1[1] - c0[1]) * pe
    # punch-in on cut
    since = t - a
    if a > 0 and since < 0.35:
        z *= 1 + 0.07 * (1 - ease(since / 0.35))
    if src == "U":
        z *= 1 + 0.035 * A["env"][min(NF - 1, int(t * FPS))]
    if src == "U":
        bg = A["U_bg"].copy()
        img = A["U"]
        bx, by, bw, bh = A["fgbox"]["U"]
        mask = A["mask"]["U"]
    else:
        bg = A["P_bg"][src].copy()
        # map output time -> source time for CCTV motion (keep real time if in speech)
        ts = (t * 1.0 + 6.0) % 31.5
        fr = src_frame(ts)
        x, y, w0, h0 = PANELS[src]
        img = fr.crop((x, y, x + w0, y + h0))
        img = img.resize((img.width * 3, img.height * 3), Image.BICUBIC)
        bx, by, bw, bh = A["fgbox"]["P"]
        mask = A["mask"]["P"]
    iw, ih = img.size
    ar = bw / bh
    cw = iw / z
    ch = cw / ar
    if ch > ih / z:
        ch = ih / z
        cw = ch * ar
    x0 = min(max(cx * iw - cw / 2, 0), iw - cw)
    y0 = min(max(cy * ih - ch / 2, 0), ih - ch)
    fg = img.resize((bw, bh), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))
    if src != "U":
        fg = fg.filter(ImageFilter.UnsharpMask(2, 60, 3))
    bg = Image.blend(bg, Image.new("RGB", (W, H), (8, 8, 10)), 0.45)
    bg.paste(fg, (bx, by), mask)
    return bg, src


def grade(img, t, src):
    a = np.asarray(img)
    lut = A["lut"]
    g = np.empty_like(a)
    for c in range(3):
        g[..., c] = lut[a[..., c], c]
    f = g.astype(np.float32)
    lum = f.mean(axis=2, keepdims=True)
    f = lum + (f - lum) * (1.12 if src == "U" else 1.05)
    f *= A["vig"]
    if src == "U":
        f = 235 * (1 - np.exp(-f / 205)) / (1 - np.exp(-255 / 205)) * 0.93
        e = float(A["env"][min(NF - 1, int(t * FPS))])
        f += A["ring"] * np.array([255, 190, 90], np.float32) * (0.05 + 0.28 * e)
    if (1.9 <= t < 3.7) or t >= 19.85:
        f *= 0.55
    elif src != "U":
        f *= 0.9
    # light leak (warm) on title / outro / intro
    lk = 0.0
    if t < 3.7:
        lk = 0.18 + 0.08 * math.sin(t * 3)
    elif t > 19.85:
        lk = 0.16 + 0.06 * math.sin(t * 2)
    else:
        lk = 0.05
    if lk > 0:
        f += A["leak"][..., None] * np.array([255, 150, 60], np.float32) * lk
    # transition flash
    fl = 0.0
    if t < 0.3:
        fl = 1 - t / 0.3
    for c in CUTS:
        d = t - c
        if -0.04 <= d < 0.22:
            fl = max(fl, 0.55 * (1 - max(d, 0) / 0.22))
    if fl > 0:
        f = f + (255 - f) * fl
    # grain
    rng = np.random.default_rng(int(t * 1000))
    n = rng.normal(0, 5.0, (H // 2, W // 2, 1)).astype(np.float32)
    n = n.repeat(2, 0).repeat(2, 1)
    f += n
    # fade out at end
    if t > TOTAL - 0.7:
        f *= max(0, (TOTAL - t) / 0.7)
    return Image.fromarray(np.clip(f, 0, 255).astype(np.uint8)).convert("RGBA")


def particles(canvas, t):
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    for (x, y, r, sp, ph, al) in A["parts"]:
        yy = (y - sp * t * 2.2) % H
        xx = x + 25 * math.sin(t * 0.6 + ph)
        a = int(255 * al * (0.6 + 0.4 * math.sin(t * 1.7 + ph)))
        d.ellipse((xx - r, yy - r, xx + r, yy + r), fill=(255, 215, 150, a))
    over = over.filter(ImageFilter.GaussianBlur(5))
    canvas.alpha_composite(over)


def draw_words(canvas, t, groups, cy, size, max_w=960):
    for (gs, ge, ws) in groups:
        if not (gs <= t < ge + 0.15):
            continue
        out_a = 1.0 if t < ge else max(0, 1 - (t - ge) / 0.15)
        items = []
        for (txt, ws_, we_) in ws:
            k = txt.lower() in KEY
            sz = int(size * (1.14 if k else 1.0))
            col = (255, 206, 84) if k else (255, 255, 255)
            img, pad, tw = word_img(txt.upper(), sz, col, glow=(255, 160, 40) if k else None)
            items.append((img, pad, tw, ws_, we_, k))
        gap = int(size * 0.28)
        # line wrap
        lines, cur, cw = [], [], 0
        for it in items:
            if cur and cw + gap + it[2] > max_w:
                lines.append((cur, cw)); cur, cw = [], 0
            cw += (gap if cur else 0) + it[2]
            cur.append(it)
        lines.append((cur, cw))
        lh = int(size * 1.25)
        y = cy - (len(lines) - 1) * lh / 2
        for (line, lw) in lines:
            x = W / 2 - lw / 2
            for (img, pad, tw, a, b, k) in line:
                if t >= a - 0.04:
                    p = (t - a + 0.04) / 0.22
                    sc = 0.55 + 0.45 * ease_out_back(p, 2.6 if k else 1.7)
                    al = min(1, p * 2.5) * out_a
                    active = a - 0.04 <= t < b
                    if active and not k:
                        sc *= 1.06
                    if not active and not k:
                        al *= 0.92
                    yoff = -14 * (1 - ease(p)) if k else 0
                    # keyword shake on entry
                    xo = 4 * math.sin(t * 60) * max(0, 1 - p) if k else 0
                    paste_scaled(canvas, img, x + tw / 2 + xo, y + yoff, sc, al)
                x += tw + gap
            y += lh


def text_center(canvas, txt, y, size, color, path, wght, alpha, scale=1.0, stroke=0, glow=None, track=0):
    if track:
        txt = (" " * track).join(txt)
    img, pad, tw = word_img(txt, size, color, stroke=stroke, glow=glow, path=path, wght=wght)
    paste_scaled(canvas, img, W / 2, y, scale, alpha)


def overlays(canvas, t):
    # teaser
    draw_words(canvas, t, SUB_TEASER, 1580, 104)
    # title card
    if 1.9 <= t < 3.75:
        p = (t - 1.9)
        a = min(1, p / 0.3) * (1 if t < 3.5 else max(0, (3.75 - t) / 0.25))
        text_center(canvas, "PETIKAN KULIAH", 720, 40, (255, 230, 190), MONT, 700, a, stroke=3, track=1)
        text_center(canvas, "ILMU", 900, 230, (255, 206, 84), CINZ, 900, a, 0.85 + 0.15 * ease_out_back(p / 0.45),
                    stroke=3, glow=(255, 150, 40))
        text_center(canvas, "YANG DIMUDAHKAN", 1080, 74, (255, 255, 255), CINZ, 800, min(1, max(0, (p - 0.25) / 0.3)) * a,
                    stroke=2)
        # gold line
        lw = int(520 * ease(min(1, (p - 0.2) / 0.5)))
        if lw > 2:
            d = ImageDraw.Draw(canvas)
            d.rectangle((W / 2 - lw / 2, 1160, W / 2 + lw / 2, 1165), fill=(255, 206, 84, int(255 * a)))
    # main label + progress
    if 3.7 <= t < 19.85:
        a = min(1, (t - 3.7) / 0.4) * min(1, (19.85 - t) / 0.3)
        text_center(canvas, "PETIKAN KULIAH", 108, 34, (255, 225, 170), MONT, 700, a * 0.9, stroke=3, track=1)
        draw_words(canvas, t, SUB_MAIN, 1590, 96)
    # outro
    if t >= 19.85:
        p = t - 19.85
        lines = [
            (0.15, "Ilmu dimudahkan Allah", 980, 66, (255, 255, 255), MONT, 800),
            (0.9, "supaya semua orang dapat mengikut", 1070, 50, (235, 235, 235), MONT, 600),
            (1.6, "SURUHAN ALLAH", 1200, 104, (255, 206, 84), CINZ, 900),
            (1.9, "& RASUL-NYA", 1320, 104, (255, 206, 84), CINZ, 900),
            (3.0, "Kongsikan ilmu ini.", 1500, 46, (255, 240, 220), MONT, 600),
        ]
        for (st, txt, y, sz, col, fp, wg) in lines:
            q = p - st
            if q > 0:
                al = min(1, q / 0.35)
                sc = 0.9 + 0.1 * ease_out_back(q / 0.4)
                gl = (255, 150, 40) if fp == CINZ else None
                text_center(canvas, txt, y + 20 * (1 - ease(q / 0.4)), sz, col, fp, wg, al, sc, stroke=4, glow=gl)
    # voice-reactive waveform + label (only while the ustaz's photo is on screen)
    k = min(NF - 1, int(t * FPS))
    vis_u = any(a <= t < b and s == "U" for (a, b, s, *_r) in VIS)
    if vis_u:
        d = ImageDraw.Draw(canvas)
        nb = 36
        bw_, gap_ = 12, 9
        x0 = W / 2 - (nb * bw_ + (nb - 1) * gap_) / 2
        cyw = 1790
        for j in range(nb):
            v = A["bars"][k][abs(j - nb // 2) % 18 if j >= nb // 2 else (nb // 2 - 1 - j) % 18]
            h = 6 + 70 * float(v) * (0.55 + 0.45 * math.sin(j * 0.9 + t * 7) ** 2)
            x = x0 + j * (bw_ + gap_)
            d.rounded_rectangle((x, cyw - h, x + bw_, cyw + h), 6, fill=(255, 206, 84, 215))
        e = float(A["env"][k])
        rr = 9 + 5 * e
        d.ellipse((W / 2 - 165 - rr, 1872 - rr, W / 2 - 165 + rr, 1872 + rr), fill=(255, 90, 70, int(150 + 100 * min(1, e))))
        text_center(canvas, "AUDIO ASAL KULIAH", 1872, 30, (255, 235, 200), MONT, 700, 0.9, stroke=3, track=1)
    # progress bar
    pw = int(W * t / TOTAL)
    ImageDraw.Draw(canvas).rectangle((0, H - 10, pw, H), fill=(255, 206, 84, 230))


def render(i):
    if not A:
        init()
    t = i / FPS
    img, src = visual(t)
    c = grade(img, t, src)
    particles(c, t)
    overlays(c, t)
    if t > TOTAL - 0.7:
        k = max(0, (TOTAL - t) / 0.7)
        c = Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), c, k)
    return c.convert("RGB").tobytes()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "still":
        init()
        for ts in sys.argv[2:]:
            t = float(ts)
            Image.frombytes("RGB", (W, H), render(int(t * FPS))).save(f"{OUT}/still_{ts}.jpg", quality=88)
        sys.exit()
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                           "-pix_fmt", "yuv420p", f"{OUT}/video_noaudio.mp4"], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for k, b in enumerate(pool.imap(render, range(NF), chunksize=4)):
            ff.stdin.write(b)
            if k % 60 == 0:
                print("frame", k, flush=True)
    ff.stdin.close()
    ff.wait()
    print("done")
