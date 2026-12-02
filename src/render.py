"""Frame-by-frame cinematic renderer for the 9:16 dakwah edit.

Inputs : source video, AI stills dir, word timings (tr2.json), mixed audio.
Output : 1080x1920 30fps H.264 + AAC.
"""
import json, math, os, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
SCR = os.environ["SCR"]
SRC = f"{SCR}/src/src.mp4"
AI = f"{SCR}/ai"
FONTS = f"{SCR}/fonts"
TOTAL = 73.4

# ----------------------------------------------------------------------------- fonts
def mont(size, wght=900):
    f = ImageFont.truetype(f"{FONTS}/Montserrat[wght].ttf", size)
    f.set_variation_by_axes([wght]); return f
def play(size, wght=800):
    f = ImageFont.truetype(f"{FONTS}/PlayfairDisplay[wght].ttf", size)
    f.set_variation_by_axes([wght]); return f
F_SUB = mont(84); F_SUB_HOOK = mont(96)
GOLD = (255, 200, 61); WHITE = (255, 255, 255); GREEN = (46, 204, 113)

# ----------------------------------------------------------------------------- timeline
# (start, end, kind, ref, motion, transition_in)
#   kind  : 'src' (ref = source seconds) | 'img' (ref = AI still name)
#   motion: (scale0, scale1, dx0, dx1, dy0, dy1)  ken-burns in output pixels
#   trans : 'cut' | 'flash' | 'zoom' | 'xfade' | 'dream' | 'fade'
TL = [
    (0.00,  2.55, "src", 38.2, (1.40, 1.08, 0, 0, 0, 0),        "fade"),
    (2.55,  4.80, "src", 84.0, (1.06, 1.16, -30, 30, 0, 0),     "zoom"),
    (4.80,  7.75, "img", "quran_woman2@5", (1.05, 1.18, 0, -40, 0, 0), "flash"),
    (7.75, 11.90, "img", "telekung_sujud", (1.20, 1.04, 0, 0, -30, 20), "xfade"),
    (11.90, 14.25, "src", 16.0, (1.04, 1.14, 0, 0, 0, 0),       "zoom"),
    (14.25, 17.65, "img", "quran_woman@21", (1.04, 1.16, 30, -20, 0, 0), "flash"),
    (17.65, 20.65, "img", "kitab_surau", (1.16, 1.04, -40, 40, 0, 0), "xfade"),
    (20.65, 24.10, "img", "telekung_sujud@7", (1.02, 1.15, 0, 0, 20, -20), "xfade"),
    (24.10, 26.50, "src", 6.2, (1.05, 1.12, 0, 0, 0, 0),        "zoom"),
    (26.50, 28.70, "src", 24.5, (1.12, 1.04, 0, 0, 0, 0),       "cut"),
    (28.70, 30.95, "src", 38.8, (1.02, 1.12, 0, 0, 0, 0),       "flash"),
    (30.95, 33.90, "src", 80.2, (1.04, 1.14, 0, 0, 0, 0),       "zoom"),
    (33.90, 34.70, "src", 50.0, (1.10, 1.18, 0, 0, 0, 0),       "cut"),
    (34.70, 35.44, "src", 26.0, (1.12, 1.20, 0, 0, 0, 0),       "cut"),
    (35.44, 36.18, "src", 62.0, (1.10, 1.18, 0, 0, 0, 0),       "cut"),
    (36.18, 37.04, "src", 17.5, (1.08, 1.16, 0, 0, 0, 0),       "cut"),
    (37.04, 38.24, "src", 33.0, (1.06, 1.16, 0, 0, 0, 0),       "cut"),
    (38.24, 41.42, "img", "pondok_future@7", (1.20, 1.04, 0, 0, -40, 20), "dream"),
    (41.42, 43.95, "img", "quran_woman2@11", (1.04, 1.14, 0, 0, 0, 0), "xfade"),
    (43.95, 49.60, "img", "quran_light", (1.02, 1.22, 0, 0, 0, -30), "xfade"),
    (49.60, 53.00, "img", "brick_hands@7", (1.04, 1.16, -20, 20, 0, 0), "zoom"),
    (53.00, 55.90, "src", 64.5, (1.04, 1.12, 0, 0, 0, 0),       "cut"),
    (55.90, 58.85, "img", "jannah_path@7", (1.02, 1.20, 0, 0, 20, -20), "dream"),
    (58.85, 62.50, "src", 76.2, (1.04, 1.14, 0, 0, 0, 0),       "zoom"),
    (62.50, TOTAL, "src", 83.6, (1.10, 1.20, 0, 0, 0, 0),       "flash"),  # played at 0.3x
]
SPIRITUAL = [(4.8, 24.1), (38.24, 49.6), (55.9, 58.85)]

# ----------------------------------------------------------------------------- words
KEYWORDS = {"allah", "swt", "al-quran", "warga", "emas", "dimuliakan", "ilmu", "agama", "ibadah",
            "menghatamkan", "pondok", "gerik", "perak", "alhamdulillah", "bayangkan", "pahala", "syurga",
            "berinfak", "berwakaf", "bekalan", "harta", "pasir", "batu", "simen", "bata", "besi", "huruf"}

def load_words():
    tr = json.load(open(f"{SCR}/tr2.json"))
    raw = [w for s in tr for w in s["words"]]
    words = []
    for w in raw:
        t = w["w"].strip()
        if t.startswith("-") and words:                      # re-join 'Tuan' '-tuan', 'Al' '-Quran'
            words[-1]["w"] += t; words[-1]["e"] = w["e"]; continue
        words.append({"w": t, "s": w["s"], "e": w["e"]})
    fixes = {"binai.": "ini.", "sini.": "sini?", "tahu": "tahu,"}
    out = []
    for w in words:
        if w["s"] > 62.45: break                               # account card takes over from here
        w["w"] = fixes.get(w["w"], w["w"])
        out.append(w)
    return out

def chunks(words):
    res, cur = [], []
    for w in words:
        cur.append(w)
        txt = " ".join(x["w"] for x in cur)
        if w["w"][-1] in ",.?" or len(cur) >= 3 or len(txt) > 17:
            res.append(cur); cur = []
    if cur: res.append(cur)
    for i, c in enumerate(res):
        nxt = res[i + 1][0]["s"] if i + 1 < len(res) else c[-1]["e"] + 0.6
        c_end = min(nxt, c[-1]["e"] + 0.7)
        for w in c: w["chunk_end"] = c_end; w["fades"] = nxt - c[-1]["e"] > 0.25
    return res

def clean(w): return w.lower().strip(",.?!")

# ----------------------------------------------------------------------------- media
_still_cache = {}
def still(name):
    if name not in _still_cache:
        n, seed = (name.split("@") + ["1"])[:2]
        im = cv2.imread(f"{AI}/{n}_{seed}.png")
        im = cv2.resize(im, (W, int(im.shape[0] * W / im.shape[1])), interpolation=cv2.INTER_LANCZOS4)
        if im.shape[0] < H:
            im = cv2.resize(im, (int(im.shape[1] * H / im.shape[0]), H), interpolation=cv2.INTER_LANCZOS4)
        y0 = (im.shape[0] - H) // 2; x0 = (im.shape[1] - W) // 2
        im = im[y0:y0 + H, x0:x0 + W]
        bl = cv2.GaussianBlur(im, (0, 0), 1.2); im = cv2.addWeighted(im, 1.5, bl, -0.5, 0)  # unsharp after upscale
        _still_cache[name] = im
    return _still_cache[name]

class Reader:
    def __init__(self, t0):
        self.cap = cv2.VideoCapture(SRC); self.cap.set(cv2.CAP_PROP_POS_MSEC, t0 * 1000)
        self.idx = -1; self.frame = None
    def get(self, i):
        while self.idx < i:
            ok, f = self.cap.read()
            if ok: self.frame = f
            self.idx += 1
        return self.frame

_readers = {}
def clip_frame(ci, t):
    s, e, kind, ref, mot, _ = TL[ci]
    if kind == "img":
        base = still(ref)
    else:
        if ci not in _readers: _readers[ci] = Reader(max(ref - 0.25, 0))
        spd = 0.3 if ci == len(TL) - 1 else 1.0
        base = _readers[ci].get(int(round(((t - s) * spd + 0.25) * FPS)))
    p = min(max((t - s) / max(e - s, 1e-3), 0), 1)
    p = p * p * (3 - 2 * p) * 0.6 + p * 0.4                    # eased
    sc = mot[0] + (mot[1] - mot[0]) * p
    dx = mot[2] + (mot[3] - mot[2]) * p; dy = mot[4] + (mot[5] - mot[4]) * p
    return base, sc, dx, dy

def warp(img, sc, dx=0, dy=0, rot=0):
    M = cv2.getRotationMatrix2D((W / 2, H / 2), rot, sc); M[0, 2] += dx; M[1, 2] += dy
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

# ----------------------------------------------------------------------------- grading
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIGNETTE = (1 - 0.55 * (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.68)) ** 2)).clip(0.35, 1)[..., None]
LUT = np.clip(255 * (1 / (1 + np.exp(-((np.arange(256) / 255) - 0.5) * 5.2)) - 1 / (1 + np.exp(2.6))) /
              (1 / (1 + np.exp(-2.6)) - 1 / (1 + np.exp(2.6))), 0, 255).astype(np.uint8)   # S-curve contrast
_rng = np.random.default_rng(1)
GRAIN = [(_rng.standard_normal((H // 2, W // 2)) * 6).astype(np.float32) for _ in range(6)]

def grade(f, t, spiritual):
    f = cv2.LUT(f, LUT).astype(np.float32)
    # teal shadows / warm highlights
    lum = f.mean(2, keepdims=True) / 255
    warm = np.array([-10, 4, 14], np.float32) if not spiritual else np.array([-18, 6, 26], np.float32)  # BGR
    teal = np.array([10, 4, -6], np.float32)
    f += warm * lum + teal * (1 - lum)
    # saturation tweak
    g = f.mean(2, keepdims=True); f = g + (f - g) * (1.12 if not spiritual else 1.0)
    if spiritual:                                            # bloom / dreamy glow
        hi = np.clip(f - 150, 0, 255); bl = cv2.GaussianBlur(hi, (0, 0), 28)
        f = f + bl * 0.55
    f *= VIGNETTE
    gr = cv2.resize(GRAIN[int(t * FPS) % 6], (W, H), interpolation=cv2.INTER_NEAREST)
    f += gr[..., None]
    return np.clip(f, 0, 255).astype(np.uint8)

# ----------------------------------------------------------------------------- overlay helpers (RGBA PIL layer)
def ease_out(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
def ease_back(x):
    x = min(max(x, 0), 1); c1 = 1.9; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2

def text_img(txt, font, fill, stroke=7, shadow=True, glow=None):
    bb = font.getbbox(txt, stroke_width=stroke)
    w, h = bb[2] - bb[0] + 40, bb[3] - bb[1] + 40
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((20 - bb[0] + 4, 20 - bb[1] + 7), txt, font=font, fill=(0, 0, 0, 170),
                                stroke_width=stroke, stroke_fill=(0, 0, 0, 170))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(6))); d = ImageDraw.Draw(im)
    if glow:
        gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(gl).text((20 - bb[0], 20 - bb[1]), txt, font=font, fill=glow + (255,))
        im = Image.alpha_composite(gl.filter(ImageFilter.GaussianBlur(14)), im); d = ImageDraw.Draw(im)
    d.text((20 - bb[0], 20 - bb[1]), txt, font=font, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))
    return im

_tcache = {}
def ctext(txt, font, fill, **kw):
    k = (txt, id(font), fill, tuple(sorted(kw.items())))
    if k not in _tcache: _tcache[k] = text_img(txt, font, fill, **kw)
    return _tcache[k]

def paste_scaled(layer, im, cx, cy, sc=1.0, alpha=1.0):
    if sc <= 0.01 or alpha <= 0.01: return
    if abs(sc - 1) > 0.01:
        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BICUBIC)
    if alpha < 0.999:
        a = im.getchannel("A").point(lambda v: int(v * alpha)); im = im.copy(); im.putalpha(a)
    layer.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

# ----------------------------------------------------------------------------- subtitles
def draw_subs(layer, t, words):
    cur = [w for w in words if w["s"] - 0.02 <= t < w["chunk_end"]]
    if not cur: return
    chunk_end = cur[0]["chunk_end"]
    # all words in that chunk (incl. not yet spoken ones are hidden -> word-by-word reveal)
    chunk = [w for w in words if w["chunk_end"] == chunk_end]
    hook = t < 2.6
    font = F_SUB_HOOK if hook else F_SUB
    cy = 1180 if hook else 1290
    imgs = []
    for w in chunk:
        txt = w["w"].upper().rstrip(",.")
        key = clean(w["w"]) in KEYWORDS
        active = w["s"] - 0.02 <= t < w["e"] + 0.05
        col = GOLD if key else WHITE
        if active and not key: col = (255, 236, 150)
        imgs.append((w, ctext(txt, font, col, glow=(255, 170, 30) if key else None), key, active))
    # line wrap at ~ 960 px
    lines, line, lw = [], [], 0
    for it in imgs:
        iw = it[1].width - 22
        if line and lw + iw > 960: lines.append((line, lw)); line, lw = [], 0
        line.append(it); lw += iw
    if line: lines.append((line, lw))
    lh = font.size * 1.22
    y = cy - (len(lines) - 1) * lh / 2
    fade = min(1, (chunk_end - t) / 0.12) if chunk[-1]["fades"] else 1.0
    for ln, lw in lines:
        x = W / 2 - lw / 2
        for w, im, key, active in ln:
            iw = im.width - 22
            if t >= w["s"] - 0.02:
                age = t - w["s"]
                sc = 0.6 + 0.4 * ease_back(age / 0.18)
                if key: sc *= 1 + 0.10 * math.exp(-max(age, 0) * 4) * (1 if active else 0) + 0.06
                if key and active:                           # highlight pill behind keyword
                    pw, ph = (iw + 18) * sc, im.height * 0.78 * sc
                    pill = Image.new("RGBA", (int(pw), int(ph)), (0, 0, 0, 0))
                    ImageDraw.Draw(pill).rounded_rectangle((0, 0, pw - 1, ph - 1), radius=int(ph * 0.3),
                                                           fill=(196, 30, 58, 225))
                    paste_scaled(layer, pill, x + iw / 2, y + 4, ease_back(age / 0.15), fade)
                paste_scaled(layer, im, x + iw / 2, y, sc, fade)
            x += iw
        y += lh

# ----------------------------------------------------------------------------- motion graphics
def draw_location(layer, t):
    t0, t1 = 28.68, 31.4
    if not (t0 <= t < t1): return
    a = min(1, (t1 - t) / 0.3); p = ease_out((t - t0) / 0.45)
    cy = 560
    # gold lines expanding
    d = ImageDraw.Draw(layer)
    half = 360 * p
    d.line((W / 2 - half, cy - 95, W / 2 + half, cy - 95), fill=GOLD + (int(255 * a),), width=4)
    d.line((W / 2 - half, cy + 95, W / 2 + half, cy + 95), fill=GOLD + (int(255 * a),), width=4)
    t1im = ctext("PONDOK WARGA EMAS", play(70, 900), WHITE, stroke=3, glow=(255, 190, 60))
    paste_scaled(layer, t1im, W / 2, cy - 30, 0.85 + 0.15 * ease_back((t - t0) / 0.4), a * p)
    if t > t0 + 0.9:                                         # "Gerik, Perak" pin
        q = ease_back((t - t0 - 0.9) / 0.35)
        pin = Image.new("RGBA", (60, 80), (0, 0, 0, 0)); pd = ImageDraw.Draw(pin)
        pd.ellipse((6, 2, 54, 50), fill=(220, 40, 60, 255)); pd.polygon([(10, 36), (50, 36), (30, 78)], fill=(220, 40, 60, 255))
        pd.ellipse((20, 16, 40, 36), fill=(255, 255, 255, 255))
        loc = ctext("GERIK, PERAK", mont(50, 800), GOLD, stroke=4)
        paste_scaled(layer, pin, W / 2 - loc.width / 2 - 10, cy + 50, q, a)
        paste_scaled(layer, loc, W / 2 + 25, cy + 52, q, a)

MATERIALS = [("PASIR", 33.90), ("BATU", 34.72), ("SIMEN", 35.44), ("BATU BATA", 36.18), ("BESI", 37.04)]
def draw_materials(layer, t):
    t0, t1 = 32.66, 38.35
    if not (t0 <= t < t1): return
    a = min(1, (t1 - t) / 0.25)
    hdr = ctext("BAHAN BINAAN DIPERLUKAN", mont(46, 900), WHITE, stroke=0, shadow=False)
    p = ease_out((t - t0) / 0.35)
    bar = Image.new("RGBA", (hdr.width + 30, hdr.height - 6), (196, 30, 58, 235))
    paste_scaled(layer, bar, 120 + bar.width / 2 * p, 430, 1, a * p)
    paste_scaled(layer, hdr, 120 + bar.width / 2, 430, 1, a * p if p > 0.7 else 0)
    for i, (name, ts) in enumerate(MATERIALS):
        if t < ts: continue
        q = ease_back((t - ts) / 0.3); y = 540 + i * 108
        chip = Image.new("RGBA", (520, 88), (0, 0, 0, 0)); cd = ImageDraw.Draw(chip)
        cd.rounded_rectangle((0, 0, 519, 87), radius=22, fill=(10, 14, 22, 200), outline=GOLD + (255,), width=3)
        cd.ellipse((16, 16, 72, 72), fill=GREEN + (255,))
        cd.line((30, 44, 41, 56), fill=WHITE, width=7); cd.line((41, 56, 60, 30), fill=WHITE, width=7)
        cd.text((92, 44), name, font=mont(48, 900), fill=WHITE, anchor="lm")
        paste_scaled(layer, chip, 110 + 260 - (1 - ease_out((t - ts) / 0.3)) * 300, y, 0.8 + 0.2 * q, a)

def draw_particles(layer, t):
    on = any(s <= t < e for s, e in SPIRITUAL) or 43.95 <= t < 49.6
    if not on: return
    d = ImageDraw.Draw(layer); rng = np.random.default_rng(42)
    dense = 43.95 <= t < 49.6                                  # "mengalirnya pahala": rising gold
    n = 70 if dense else 32
    for i in range(n):
        x0, sp, ph, sz = rng.uniform(0, W), rng.uniform(40, 140), rng.uniform(0, 30), rng.uniform(2, 6)
        y = (rng.uniform(0, H) - (t + ph) * sp * (1.6 if dense else 0.6)) % H
        x = x0 + 25 * math.sin(t * 0.8 + ph)
        tw = 0.5 + 0.5 * math.sin(t * 3 + ph * 2)
        c = (255, 214, 120, int(120 + 120 * tw))
        d.ellipse((x - sz, y - sz, x + sz, y + sz), fill=c)

def draw_arabic(layer, t):
    t0, t1 = 44.3, 49.5
    if not (t0 <= t < t1): return
    a = min(ease_out((t - t0) / 0.8), min(1, (t1 - t) / 0.5))
    f = ImageFont.truetype(f"{FONTS}/Amiri-Bold.ttf", 150, layout_engine=ImageFont.Layout.RAQM)
    im = ctext("\u0627\u0644\u0642\u0631\u0622\u0646 \u0627\u0644\u0643\u0631\u064a\u0645", f, (255, 222, 150), stroke=0, shadow=False, glow=(255, 170, 40))
    paste_scaled(layer, im, W / 2, 560 - 30 * ((t - t0) / (t1 - t0)), 0.95 + 0.08 * ((t - t0) / (t1 - t0)), a * 0.92)

def draw_cta(layer, t):
    t0 = 62.5
    if t < t0: return
    p = ease_out((t - t0) / 0.5)
    d = ImageDraw.Draw(layer)
    # panel
    pw, ph = 940, 860; px, py = (W - pw) / 2, 470 + (1 - p) * 80
    panel = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); pd = ImageDraw.Draw(panel)
    pd.rounded_rectangle((0, 0, pw - 1, ph - 1), radius=40, fill=(8, 12, 20, 205), outline=GOLD + (255,), width=4)
    paste_scaled(layer, panel, W / 2, py + ph / 2, 0.92 + 0.08 * p, p)
    if p < 0.3: return
    hd = ctext("JOM INFAQ & WAKAF", mont(64, 900), GOLD, stroke=0, shadow=False, glow=(255, 160, 30))
    paste_scaled(layer, hd, W / 2, py + 95, ease_back((t - t0 - 0.15) / 0.4), 1)
    sub = ctext("Bantu bina Pondok Warga Emas", mont(40, 600), WHITE, stroke=0, shadow=False)
    paste_scaled(layer, sub, W / 2, py + 170, 1, ease_out((t - t0 - 0.4) / 0.4))
    # bank chip
    if t > 63.24:
        q = ease_back((t - 63.24) / 0.35)
        chip = Image.new("RGBA", (360, 90), (0, 0, 0, 0))
        ImageDraw.Draw(chip).rounded_rectangle((0, 0, 359, 89), radius=20, fill=(255, 197, 0, 255))
        ImageDraw.Draw(chip).text((180, 46), "MAYBANK", font=mont(50, 900), fill=(20, 20, 20), anchor="mm")
        paste_scaled(layer, chip, W / 2, py + 290, q, 1)
    # account number typed digit by digit along with the voice
    acc = "558079530303"; ts, te = 63.62, 69.4
    if t > ts:
        k = min(len(acc), int((t - ts) / (te - ts) * len(acc)) + 1)
        shown = acc[:k]; grp = " ".join(shown[i:i + 4] for i in range(0, len(shown), 4))
        full = ctext("5580 7953 0303", mont(96, 900), WHITE, stroke=0, shadow=False)
        num = ctext(grp, mont(96, 900), WHITE, stroke=0, shadow=False, glow=(255, 200, 80))
        layer.alpha_composite(num, (int(W / 2 - full.width / 2), int(py + 430 - num.height / 2)))
        if k < len(acc) and int(t * 4) % 2 == 0:
            d.rectangle((W / 2 - full.width / 2 + num.width - 22, py + 395, W / 2 - full.width / 2 + num.width - 14, py + 470), fill=GOLD)
    if t > 69.55:
        nm = ctext("AN-NUR RESOURCES", mont(56, 800), GOLD, stroke=0, shadow=False)
        paste_scaled(layer, nm, W / 2, py + 560, ease_back((t - 69.55) / 0.35), 1)
        d.line((W / 2 - 300, py + 640, W / 2 + 300, py + 640), fill=(255, 255, 255, 90), width=2)
    if t > 70.85:
        ty = ctext("Terima kasih semua", play(70, 700), WHITE, stroke=0, shadow=False, glow=(255, 190, 60))
        paste_scaled(layer, ty, W / 2, py + 740, 0.9 + 0.1 * ease_out((t - 70.85) / 0.6), ease_out((t - 70.85) / 0.6))

def draw_light_leak(f, t, cuts):
    # warm light leak sweeping across on 'dream'/'flash' transitions
    best = None
    for c in cuts:
        if -0.15 <= t - c < 0.7: best = t - c
    if best is None: return f
    k = math.sin(math.pi * min(max((best + 0.15) / 0.85, 0), 1))
    cx = W * (-0.2 + 1.4 * (best + 0.15) / 0.85); cy = H * 0.3
    g = np.exp(-(((xx - cx) / 520) ** 2 + ((yy - cy) / 900) ** 2))[..., None]
    leak = np.array([60, 150, 255], np.float32) * g * k * 0.9    # BGR orange
    return np.clip(f.astype(np.float32) + leak, 0, 255).astype(np.uint8)

# ----------------------------------------------------------------------------- frame composer
def base_frame(t):
    ci = max(i for i, c in enumerate(TL) if c[0] <= t + 1e-6)
    s, e, kind, ref, mot, trans = TL[ci]
    img, sc, dx, dy = clip_frame(ci, t)
    lt = t - s
    rot = 0.0
    if trans == "zoom" and lt < 0.28 and ci > 0:             # whip-zoom in: incoming starts big & blurred
        k = 1 - ease_out(lt / 0.28); sc *= 1 + 0.35 * k; rot = 2.5 * k
    if ci + 1 < len(TL) and TL[ci + 1][5] == "zoom" and e - t < 0.2:   # outgoing punches in
        k = ease_out(1 - (e - t) / 0.2); sc *= 1 + 0.30 * k; rot = -2.5 * k
    f = warp(img, sc, dx, dy, rot)
    if trans == "zoom" and lt < 0.28 and ci > 0:
        k = 1 - lt / 0.28; f = cv2.GaussianBlur(f, (0, 0), 1 + 14 * k)
    if ci + 1 < len(TL) and TL[ci + 1][5] == "zoom" and e - t < 0.2:
        k = 1 - (e - t) / 0.2; f = cv2.GaussianBlur(f, (0, 0), 1 + 12 * k)
    if trans in ("xfade", "dream") and lt < (0.5 if trans == "xfade" else 0.8) and ci > 0:
        dur = 0.5 if trans == "xfade" else 0.8
        pimg, psc, pdx, pdy = clip_frame(ci - 1, t)
        prev = warp(pimg, psc, pdx, pdy)
        a = ease_out(lt / dur)
        if trans == "dream":
            prev = cv2.GaussianBlur(prev, (0, 0), 2 + 20 * a); f = cv2.GaussianBlur(f, (0, 0), 0.1 + 18 * (1 - a))
        f = cv2.addWeighted(prev, 1 - a, f, a, 0)
    spiritual = any(a <= t < b for a, b in SPIRITUAL) or kind == "img"
    f = grade(f, t, spiritual)
    if trans == "flash" and lt < 0.25 and ci > 0:
        k = 1 - lt / 0.25; f = cv2.addWeighted(f, 1 - k * 0.85, np.full_like(f, 255), k * 0.85, 0)
    if trans == "fade" and lt < 0.5:
        f = (f * ease_out(lt / 0.5)).astype(np.uint8)
    # CTA: darken + blur background footage
    if t >= 62.5:
        k = ease_out((t - 62.5) / 0.6); bl = cv2.GaussianBlur(f, (0, 0), 1 + 10 * k)
        f = (bl * (1 - 0.45 * k)).astype(np.uint8)
    if t > TOTAL - 0.8:
        f = (f * max(0, (TOTAL - t) / 0.8)).astype(np.uint8)
    return f

def main(out_path, audio_path, t_from=0.0, t_to=TOTAL):
    words = load_words(); chunks(words)
    leaks = [c[0] for c in TL if c[5] in ("dream", "flash")]
    shake_at = [0.0, 38.24, 62.5]
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-"]
    if audio_path: cmd += ["-ss", str(t_from), "-t", str(t_to - t_from), "-i", audio_path]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high",
            "-movflags", "+faststart", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    if audio_path: cmd += ["-c:a", "aac", "-b:a", "256k", "-shortest"]
    cmd += [out_path]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n0, n1 = int(t_from * FPS), int(t_to * FPS)
    for n in range(n0, n1):
        t = n / FPS
        f = base_frame(t)
        f = draw_light_leak(f, t, leaks)
        # camera shake on impacts
        for s0 in shake_at:
            if 0 <= t - s0 < 0.35:
                k = 1 - (t - s0) / 0.35
                f = warp(f, 1.02, 14 * k * math.sin(t * 90), 10 * k * math.cos(t * 70))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw_particles(layer, t)
        draw_location(layer, t)
        draw_arabic(layer, t)
        draw_materials(layer, t)
        draw_cta(layer, t)
        draw_subs(layer, t, words)
        ov = np.asarray(layer, np.float32)
        a = ov[..., 3:4] / 255
        f = (f.astype(np.float32) * (1 - a) + ov[..., 2::-1] * a).astype(np.uint8)
        enc.stdin.write(f.tobytes())
        if n % 150 == 0: print(f"frame {n}/{n1}", flush=True)
    enc.stdin.close(); enc.wait()

if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1] if len(a) > 1 and a[1] != "-" else None,
         float(a[2]) if len(a) > 2 else 0.0, float(a[3]) if len(a) > 3 else TOTAL)
