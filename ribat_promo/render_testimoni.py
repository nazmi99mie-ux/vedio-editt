"""Render video promo Ribat Travel versi TESTIMONI: suara asal jemaah dari video Madinah
(1080x1920, 30fps, < 60s). Tiada suara AI; --vo tidak digunakan.

Guna:
  python3 render_testimoni.py --src SRC_DIR --fonts FONT_DIR --out OUT.mp4   (suntingan dalam testimoni.json)

SRC_DIR  : kaabah_malam.jpg, kaabah_siang.jpg, ziarah1.jpg, ziarah2.jpg, logo.jpg, madinah.mp4
FONT_DIR : Anton-Regular.ttf, Montserrat-SemiBold.ttf, Montserrat-Black.ttf
"""
import argparse, json, os, subprocess, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import illus

W, H, FPS = 1080, 1920, 30
GOLD = (247, 170, 40)
GREEN = (60, 170, 60)
WHITE = (255, 255, 255)

ap = argparse.ArgumentParser()
ap.add_argument("--src"); ap.add_argument("--vo", default=None)
ap.add_argument("--clean", default=None, help="WAV suara asal yang telah dibersihkan (denoise.py)"); ap.add_argument("--fonts")
ap.add_argument("--out"); ap.add_argument("--work", default="/tmp/ribat_work")
A = ap.parse_args()
os.makedirs(A.work, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))
EDIT = json.load(open(os.path.join(HERE, "testimoni.json")))

def font(name, size): return ImageFont.truetype(os.path.join(A.fonts, name), size)
F_TITLE = lambda s: font("Anton-Regular.ttf", s)
F_SUB = lambda s: font("Montserrat-SemiBold.ttf", s)
F_BLACK = lambda s: font("Montserrat-Black.ttf", s)

# ---------------------------------------------------------------- timeline
# (jenis, sumber, mula, tamat, tajuk, parameter Ken Burns / klip)
INTRO_D, OUTRO_D, GAP = 2.5, 6.5, 0.12
SCENES, SEG_OUT, SUB_SRC = [("intro", None, 0.0, INTRO_D, None, None)], [], []
cur = INTRO_D
for seg in EDIT["segments"]:
    a, b = seg["src"]
    SEG_OUT.append((cur, a, b))
    shots = seg["shots"]
    for j, sh in enumerate(shots):
        s0 = sh["from"]; s1 = shots[j + 1]["from"] if j + 1 < len(shots) else b
        o0, o1 = cur + (s0 - a), cur + (s1 - a)
        kind = sh["kind"]
        if kind in ("aroll", "clip"):
            ss = s0 if kind == "aroll" else sh["ss"]
            SCENES.append((kind, "madinah.mp4", o0, o1, sh.get("title"), dict(ss=ss, lower=sh.get("lower"))))
        elif kind == "photo":
            SCENES.append(("photo", sh["img"], o0, o1, sh.get("title"), sh["kb"]))
        else:
            SCENES.append((kind, None, o0, o1, sh.get("title"), None))
    for sa, sb, txt in seg["subs"]:
        SUB_SRC.append((cur + (sa - a), cur + (sb - a), txt))
    cur += (b - a) + GAP
SCENES.append(("outro", None, cur, cur + OUTRO_D, None, None))
DUR = cur + OUTRO_D
CUTS = [o for o, _, _ in SEG_OUT] + [SCENES[-1][2]]   # kilatan hanya pada sempadan segmen


# ---------------------------------------------------------------- assets
def load_photo(name):
    im = Image.open(os.path.join(A.src, name)).convert("RGB")
    im = ImageEnhance.Color(im).enhance(1.15)
    return ImageEnhance.Contrast(im).enhance(1.06)

PHOTOS = {s[1]: load_photo(s[1]) for s in SCENES if s[0] == "photo"}
CLIP_KEYS = sorted({(s[5]["ss"], round(s[3] - s[2], 3)) for s in SCENES if s[0] in ("clip", "aroll")})

def load_clip(ss, dur):
    n = int(round(dur * FPS)) + 2
    cmd = ["ffmpeg", "-v", "error", "-ss", str(ss), "-i", os.path.join(A.src, "madinah.mp4"),
           "-frames:v", str(n), "-vf",
           f"fps={FPS},scale={W}:-2:flags=lanczos,crop={W}:{H},eq=saturation=1.25:contrast=1.06,unsharp=5:5:0.6",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)

CLIPS = {k[0]: load_clip(k[0], k[1]) for k in CLIP_KEYS}

def logo_rgba(size):
    im = Image.open(os.path.join(A.src, "logo.jpg")).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    # buang latar putih -> alfa
    alpha = np.clip((255 - a.min(axis=2)) * 3.0, 0, 255).astype(np.uint8)
    rgba = np.dstack([np.asarray(im), alpha])
    lg = Image.fromarray(rgba, "RGBA")
    return lg.resize((size, size), Image.LANCZOS)

def vgradient(top_alpha, bottom_alpha, h, color=(0, 0, 0)):
    g = np.linspace(top_alpha, bottom_alpha, h)[:, None].repeat(W, 1)
    arr = np.zeros((h, W, 4), np.uint8); arr[..., :3] = color; arr[..., 3] = g
    return Image.fromarray(arr, "RGBA")

SHADE = Image.new("RGBA", (W, H), (0, 0, 0, 0))
SHADE.alpha_composite(vgradient(170, 0, 700), (0, 0))
SHADE.alpha_composite(vgradient(0, 200, 750), (0, H - 750))

def text_layer(lines, fnt, fill, stroke=6, shadow=True, spacing=10, align="center"):
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    box = tmp.multiline_textbbox((0, 0), lines, font=fnt, spacing=spacing, align=align, stroke_width=stroke)
    w, h = int(box[2] - box[0] + 40), int(box[3] - box[1] + 40)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).multiline_text((20 - box[0] + 6, 20 - box[1] + 8), lines, font=fnt, fill=(0, 0, 0, 200),
                                          spacing=spacing, align=align, stroke_width=stroke, stroke_fill=(0, 0, 0, 200))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    ImageDraw.Draw(im).multiline_text((20 - box[0], 20 - box[1]), lines, font=fnt, fill=fill, spacing=spacing,
                                      align=align, stroke_width=stroke, stroke_fill=(20, 20, 20))
    return im

def wrap(text, fnt, maxw):
    words, lines, cur = text.split(), [], ""
    d = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for w_ in words:
        t = (cur + " " + w_).strip()
        if d.textlength(t, font=fnt) <= maxw: cur = t
        else: lines.append(cur); cur = w_
    lines.append(cur)
    return "\n".join(lines)

def subtitle_layer(text):
    fnt = F_SUB(54)
    lines = wrap(text, fnt, W - 160)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    b = d.multiline_textbbox((0, 0), lines, font=fnt, spacing=14, align="center")
    w, h = int(b[2] - b[0] + 70), int(b[3] - b[1] + 50)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((0, 0, w - 1, h - 1), radius=26, fill=(10, 30, 15, 175))
    dr.rounded_rectangle((0, 0, 10, h - 1), radius=5, fill=GOLD + (255,))
    dr.multiline_text((35 - b[0], 25 - b[1]), lines, font=fnt, fill=WHITE, spacing=14, align="center")
    return im

SUBS = [(a, b, subtitle_layer(t)) for a, b, t in SUB_SRC]
LOWER = {}
TITLES = {}
for s in SCENES:
    if s[4] and s[4] not in TITLES:
        TITLES[s[4]] = text_layer(s[4], F_TITLE(150), GOLD, stroke=5, spacing=4)
def lower_third(text):
    fnt = F_BLACK(40)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    w = int(d.textlength(text, font=fnt)) + 70
    im = Image.new("RGBA", (w, 84), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((0, 0, w - 1, 83), radius=16, fill=GREEN + (235,))
    dr.rectangle((0, 0, 12, 83), fill=GOLD + (255,))
    dr.text((40, 42), text, font=fnt, fill=WHITE, anchor="lm")
    return im
for s_ in SCENES:
    if s_[5] and isinstance(s_[5], dict) and s_[5].get("lower"): LOWER[s_[5]["lower"]] = lower_third(s_[5]["lower"])
PATTERN = illus.pattern_layer(alpha=30)
LOGO_BIG = logo_rgba(560)

# ---------------------------------------------------------------- helpers
def ease_out(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
def ease_inout(x): x = min(max(x, 0), 1); return x * x * (3 - 2 * x)

def cover_crop(img, cx, cy, zoom):
    iw, ih = img.size
    base = min(iw / W, ih / H)          # skala minimum untuk penuhi 9:16
    cw, ch = W * base / zoom, H * base / zoom
    x0 = min(max(cx * iw - cw / 2, 0), iw - cw)
    y0 = min(max(cy * ih - ch / 2, 0), ih - ch)
    return img.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))

def bg_brand(t):
    # latar gelap hijau-emas beranimasi untuk intro/outro
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    r = np.sqrt((x - 0.5) ** 2 + ((y - 0.42) * 1.6) ** 2)
    glow = np.exp(-(r ** 2) / (0.10 + 0.02 * math.sin(t * 2)))
    base = np.stack([8 + 0 * r, 38 + 10 * (1 - y) + 0 * r, 22 + 0 * r], -1)
    img = base + glow[..., None] * np.array([110, 75, 10]) * 0.9
    # sinar cahaya berputar
    ang = np.arctan2(y - 0.42, x - 0.5)
    rays = (np.sin(ang * 12 + t * 0.6) > 0.6) * np.exp(-r * 2.2) * 28
    img = img + rays[..., None] * np.array([1.0, 0.8, 0.3])
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")

BG_CACHE = {}
def brand_bg(t):
    k = round(t * 10) / 10                     # cache 10 fps cukup untuk latar perlahan
    if k not in BG_CACHE: BG_CACHE[k] = bg_brand(k)
    return BG_CACHE[k]

# ---------------------------------------------------------------- scene renderers
def render_intro(lt, d):
    im = brand_bg(lt).convert("RGBA")
    im.alpha_composite(PATTERN)
    s = 0.6 + 0.4 * ease_out(lt / 0.9) + 0.03 * lt
    lg = LOGO_BIG.resize((int(560 * s), int(560 * s)), Image.LANCZOS)
    a = ease_out(lt / 0.6)
    lg.putalpha(lg.getchannel("A").point(lambda v: int(v * a)))
    im.alpha_composite(lg, ((W - lg.width) // 2, int(H * 0.40 - lg.height / 2)))
    t1 = text_layer("TESTIMONI JEMAAH", F_TITLE(120), WHITE, stroke=4)
    slide = 1 - ease_out((lt - 0.8) / 0.5)
    if lt > 0.8:
        im.alpha_composite(t1, (int((W - t1.width) / 2 - slide * W), 1180))
    if lt > 1.3:
        t2 = text_layer("UMRAH BERSAMA RIBAT TRAVEL", F_BLACK(56), GOLD, stroke=3)
        slide2 = 1 - ease_out((lt - 1.3) / 0.5)
        im.alpha_composite(t2, (int((W - t2.width) / 2 + slide2 * W), 1340))
    return im

def render_photo(sc, lt, d):
    p = sc[5]; k = ease_inout(lt / d)
    cx = p["cx"][0] + (p["cx"][1] - p["cx"][0]) * k
    cy = p["cy"][0] + (p["cy"][1] - p["cy"][0]) * k
    z = p["z"][0] + (p["z"][1] - p["z"][0]) * k
    z *= 1 + 0.07 * (1 - ease_out(lt / 0.35))   # hentakan zum pada potongan
    return cover_crop(PHOTOS[sc[1]], cx, cy, z).convert("RGBA")

def render_clip(sc, lt, d):
    fr = CLIPS[sc[5]["ss"]]
    i = min(int(lt * FPS), len(fr) - 1)
    im = Image.fromarray(fr[i])
    z = 1 + 0.06 * (1 - ease_out(lt / 0.35)) + 0.03 * lt / d
    if z > 1.001:
        cw, ch = W / z, H / z
        im = im.resize((W, H), Image.BICUBIC, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
    return im.convert("RGBA")

def render_outro(lt, d):
    im = brand_bg(lt + 5).convert("RGBA")
    im.alpha_composite(PATTERN)
    s = 0.7 + 0.3 * ease_out(lt / 0.8)
    lg = LOGO_BIG.resize((int(500 * s), int(500 * s)), Image.LANCZOS)
    im.alpha_composite(lg, ((W - lg.width) // 2, int(520 - lg.height / 2)))
    items = [
        (0.5, text_layer("RIBAT TRAVEL", F_TITLE(150), GOLD, stroke=4), 830),
        (0.8, text_layer("AND TOURS SDN BHD", F_BLACK(52), WHITE, stroke=0), 1010),
        (1.4, text_layer("Sahabat Ibadah Anda", F_SUB(64), (230, 240, 225), stroke=0), 1110),
    ]
    for t0, layer, y in items:
        if lt > t0:
            a = ease_out((lt - t0) / 0.4)
            l2 = layer.copy(); l2.putalpha(l2.getchannel("A").point(lambda v: int(v * a)))
            im.alpha_composite(l2, ((W - l2.width) // 2, int(y + 60 * (1 - a))))
    if lt > 2.0:  # butang CTA berdenyut
        a = ease_out((lt - 2.0) / 0.3)
        pulse = 1 + 0.05 * math.sin((lt - 2.0) * 7)
        bw, bh = int(760 * pulse * (0.6 + 0.4 * a)), int(170 * pulse * (0.6 + 0.4 * a))
        btn = Image.new("RGBA", (bw + 40, bh + 40), (0, 0, 0, 0))
        dr = ImageDraw.Draw(btn)
        dr.rounded_rectangle((20, 26, bw + 20, bh + 26), radius=bh // 2, fill=(0, 0, 0, 120))
        dr.rounded_rectangle((20, 20, bw + 20, bh + 20), radius=bh // 2, fill=GREEN + (255,), outline=GOLD + (255,), width=8)
        fnt = F_TITLE(int(100 * pulse * (0.6 + 0.4 * a)))
        dr.text((20 + bw / 2, 20 + bh / 2), "TEMPAH SEKARANG!", font=fnt, fill=WHITE, anchor="mm")
        im.alpha_composite(btn, ((W - btn.width) // 2, 1300))
    if lt > 2.6:
        a = ease_out((lt - 2.6) / 0.4)
        l2 = text_layer("Umrah  •  Ziarah", F_SUB(44), WHITE, stroke=0)
        l2.putalpha(l2.getchannel("A").point(lambda v: int(v * a)))
        im.alpha_composite(l2, ((W - l2.width) // 2, 1560))
    return im

def scene_at(t):
    for i, s in enumerate(SCENES):
        if s[2] <= t < s[3] or i == len(SCENES) - 1: return i, s
    return len(SCENES) - 1, SCENES[-1]

def render_scene(i, t):
    s = SCENES[i]; lt, d = t - s[2], s[3] - s[2]
    if s[0] == "intro": return render_intro(lt, d)
    if s[0] == "outro": return render_outro(lt, d)
    if s[0] == "photo": im = render_photo(s, lt, d)
    elif s[0] in ("clip", "aroll"): im = render_clip(s, lt, d)
    elif s[0] == "flight": im = illus.flight_frame(lt, d, F_BLACK(46), F_SUB(40))
    else: im = illus.dome_frame(lt, d)
    im.alpha_composite(SHADE)
    if s[0] == "aroll":
        low = s[5].get("lower")
        if low and lt < 4.0:
            a = min(ease_out(lt / 0.4), ease_out((4.0 - lt) / 0.3))
            l2 = LOWER[low].copy(); l2.putalpha(l2.getchannel("A").point(lambda v: int(v * a)))
            im.alpha_composite(l2, (int(60 - 400 * (1 - a)), 1300))
        return im
    # tajuk besar: muncul sekali bagi tajuk yang sama berturut-turut
    title = s[4]
    first = i == 0 or SCENES[i - 1][4] != title
    t_in = lt if first else lt + (SCENES[i - 1][3] - SCENES[i - 1][2])
    lay = TITLES[title]
    a = ease_out(t_in / 0.45)
    sc = 1.25 - 0.25 * a
    tl = lay.resize((int(lay.width * sc), int(lay.height * sc)), Image.BICUBIC)
    tl.putalpha(tl.getchannel("A").point(lambda v: int(v * a)))
    im.alpha_composite(tl, ((W - tl.width) // 2, int(190 - (tl.height - lay.height) / 2)))
    # garis emas bawah tajuk
    bar_w = int(300 * ease_out((t_in - 0.2) / 0.4))
    if bar_w > 0:
        ImageDraw.Draw(im).rectangle(((W - bar_w) // 2, 190 + lay.height + 5, (W + bar_w) // 2, 190 + lay.height + 15), fill=GREEN + (255,))
    return im

def frame(t):
    i, s = scene_at(t)
    im = render_scene(i, t)
    # silang-pudar pendek dari babak sebelum
    if i > 0 and t - s[2] < 0.18:
        prev = render_scene(i - 1, min(t, SCENES[i - 1][3] - 1e-3))
        im = Image.blend(prev, im, (t - s[2]) / 0.18)
    # sari kata
    for a0, a1, lay in SUBS:
        if a0 <= t < a1:
            a = min(1, (t - a0) / 0.15, (a1 - t) / 0.15)
            l2 = lay.copy(); l2.putalpha(l2.getchannel("A").point(lambda v: int(v * a)))
            y = H - 330 - l2.height // 2 if s[0] not in ("outro",) else H - 200 - l2.height // 2
            im.alpha_composite(l2, ((W - l2.width) // 2, y))
    # kilatan putih pada setiap potongan (gempak)
    for c in CUTS:
        if 0 <= t - c < 0.12:
            fl = int(150 * (1 - (t - c) / 0.12))
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, fl)))
    # pudar hitam di hujung
    if t > DUR - 0.6:
        im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * (t - (DUR - 0.6)) / 0.6))))
    return im.convert("RGB")

# ---------------------------------------------------------------- audio
SR = 48000
def music():
    n = int(DUR * SR); t = np.arange(n) / SR
    out = np.zeros(n)
    rng = np.random.default_rng(1)
    def lp(x, a):  # penapis laluan-rendah satu kutub
        from scipy.signal import lfilter
        return lfilter([1 - a], [1, -a], x)
    # pad sinematik D minor
    pad = np.zeros(n)
    for f, g in [(73.42, .5), (110.0, .35), (146.83, .3), (174.61, .22), (220.0, .18), (293.66, .08)]:
        for det in (-0.4, 0.4):
            ph = 2 * np.pi * (f + det) * t
            pad += g * (2 * ((ph / (2 * np.pi)) % 1) - 1)  # gergaji
    pad = lp(pad, 0.985) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.15 * t))
    pad *= np.clip(t / 2.5, 0, 1) * np.clip((DUR - t) / 1.5, 0, 1)
    out += pad * 0.25
    def add(sig, at, gain=1.0):
        i = int(at * SR); j = min(n, i + len(sig)); out[i:j] += sig[: j - i] * gain
    def kick(dur=0.45, f0=110, f1=42):
        tt = np.arange(int(dur * SR)) / SR
        f = f1 + (f0 - f1) * np.exp(-tt * 30)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 7)
    def boom():
        tt = np.arange(int(2.2 * SR)) / SR
        f = 32 + 60 * np.exp(-tt * 12)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 2.2)
        nz = lp(rng.standard_normal(len(tt)), 0.9) * np.exp(-tt * 5) * 0.6
        return s + nz
    def tak():
        tt = np.arange(int(0.12 * SR)) / SR
        nz = rng.standard_normal(len(tt))
        nz = nz - lp(nz, 0.7)
        return nz * np.exp(-tt * 45) + 0.5 * np.sin(2 * np.pi * 420 * tt) * np.exp(-tt * 35)
    def whoosh(d=0.5):
        tt = np.arange(int(d * SR)) / SR
        nz = rng.standard_normal(len(tt))
        env = (tt / d) ** 2
        return (nz - lp(nz, 0.95)) * env * 0.5
    def riser(d):
        tt = np.arange(int(d * SR)) / SR
        nz = rng.standard_normal(len(tt)); env = (tt / d) ** 3
        tone = np.sin(2 * np.pi * np.cumsum(200 + 900 * (tt / d) ** 2) / SR) * 0.2
        return ((nz - lp(nz, 0.9)) * 0.5 + tone) * env
    beat = 60 / 100
    add(riser(INTRO_D - 0.2), 0.2, 0.7)
    for c in CUTS:
        add(boom(), c, 0.9); add(whoosh(), c - 0.5, 0.8)
    b, outro, end_hit = INTRO_D, SCENES[-1][2], SCENES[-1][2] + 2.0
    while b < end_hit:
        if not (outro - 0.6 < b < outro + 0.2):
            add(kick(), b, 0.75)
            add(tak(), b + beat / 2, 0.22)
            add(tak(), b + beat * 0.75, 0.12)
        b += beat
    add(boom(), end_hit, 1.0)
    return out

def build_audio():
    import soundfile as sf
    m = music(); m = m / np.abs(m).max() * 0.6
    sf.write(f"{A.work}/music.wav", m.astype(np.float32), SR)
    src = A.clean or os.path.join(A.src, "madinah.mp4")
    filt = []
    for i, (o, a, b) in enumerate(SEG_OUT):
        ms = int(o * 1000)
        filt.append(f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,aresample={SR},afade=t=in:d=0.04,"
                    f"afade=t=out:st={b - a - 0.06:.3f}:d=0.06,adelay={ms}|{ms}[s{i}]")
    k = len(SEG_OUT)
    # bersihkan suara asal: buang dengung angin/orang ramai, tonjolkan kejelasan
    filt.append("".join(f"[s{i}]" for i in range(k)) + f"amix=inputs={k}:normalize=0,pan=mono|c0=c0,"
                "highpass=f=95," + ("" if A.clean else "afftdn=nf=-28:nr=14,") + "equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3000:t=q:w=1.2:g=4,"
                "acompressor=threshold=-24dB:ratio=3.5:attack=8:release=120:makeup=6,alimiter=limit=0.95,asplit=2[voice][sc]")
    filt.append("[1:a]volume=0.40[mus]")
    filt.append("[mus][sc]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=400[duck]")
    filt.append(f"[voice][duck]amix=inputs=2:normalize=0,apad,atrim=0:{DUR},loudnorm=I=-14:TP=-1.0:LRA=9[out]")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", src, "-i", f"{A.work}/music.wav", "-filter_complex", ";".join(filt),
           "-map", "[out]", "-ar", str(SR), "-ac", "2", f"{A.work}/mix.wav"]
    subprocess.run(cmd, check=True)

# ---------------------------------------------------------------- main
if __name__ == "__main__":
    build_audio()
    nfr = int(DUR * FPS)
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-i", f"{A.work}/mix.wav", "-c:v", "libx264", "-preset", "medium",
                            "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                            "-shortest", A.out], stdin=subprocess.PIPE)
    for f in range(nfr):
        enc.stdin.write(frame(f / FPS).tobytes())
        if f % 150 == 0: print(f"frame {f}/{nfr}", flush=True)
    enc.stdin.close(); enc.wait()
    print("done", A.out)
