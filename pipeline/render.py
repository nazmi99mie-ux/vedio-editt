"""Compositor: renders frames [f0, f1) of the 1080x1920 output to an mp4 (video only)."""
import json, sys, math, subprocess, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

S, f0, f1, outp = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
FPS, W, H = 30, 1080, 1920
TL = json.load(open(f"{S}/work/timeline.json"))
TRACK = json.load(open(f"{S}/work/track.json"))  # per-frame speaker centre x (0..1)
shots, words, total = TL["shots"], TL["words"], TL["total"]
NF = int(round(total * FPS))
f1 = min(f1, NF)

F_BLACK = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
F_XB = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
F_SB = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
F_AR = "/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Bold.ttf"

GOLD = (255, 196, 64)
WHITE = (255, 255, 255)

# ---------------------------------------------------------------- helpers
def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def back_out(x, s=1.7):
    x = min(max(x, 0.0), 1.0) - 1
    return x * x * ((s + 1) * x + s) + 1


vis_cache = {}


def vis(name):
    if name not in vis_cache:
        im = cv2.imread(f"{S}/vis/{name}.jpg")[:, :, ::-1].astype(np.float32)
        vis_cache[name] = im
    return vis_cache[name]


yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = np.clip(1 - 0.55 * ((((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 1.6) ** 1.3, 0, 1)[..., None]
rng = np.random.default_rng(3)
GRAIN = [(rng.standard_normal((H // 2, W // 2)).astype(np.float32)) for _ in range(6)]
GRAIN = [cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)[..., None] for g in GRAIN]
# vertical feather mask for the speaker window
FG_Y, FG_H = 250, 1350
fm = np.ones((FG_H, W), np.float32)
ramp = 140
fm[:ramp] *= np.linspace(0, 1, ramp)[:, None]
fm[-ramp:] *= np.linspace(1, 0, ramp)[:, None]
FG_MASK = fm[..., None]


def grade(img):
    """Cinematic grade for source footage: tame greens, warm skin, contrast, teal shadows."""
    f = img.astype(np.float32) / 255
    lum = f.mean(axis=2, keepdims=True)
    f = lum + (f - lum) * 0.82                      # desaturate a bit
    f = np.clip((f - 0.5) * 1.12 + 0.5, 0, 1)       # contrast
    f = f ** np.array([0.97, 1.0, 1.04], np.float32)  # warm mids
    sh = np.clip(1 - lum * 2.2, 0, 1)
    f += sh * np.array([-0.015, 0.01, 0.03], np.float32)  # teal shadows
    return np.clip(f * 255, 0, 255)


def sharpen(img):
    b = cv2.GaussianBlur(img, (0, 0), 2.0)
    return cv2.addWeighted(img, 1.6, b, -0.6, 0)


# ---------------------------------------------------------------- source reader
class Reader:
    def __init__(self, start_frame):
        self.w, self.h = 768, 432
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{start_frame / FPS:.4f}", "-i", f"{S}/work/edit.mp4",
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.last = None

    def next(self):
        buf = self.p.stdout.read(self.w * self.h * 3)
        if len(buf) == self.w * self.h * 3:
            self.last = np.frombuffer(buf, np.uint8).reshape(self.h, self.w, 3)
        return self.last


# ---------------------------------------------------------------- shot renderers
def shot_at(t):
    for i, s in enumerate(shots):
        if s["t0"] <= t < s["t1"]:
            return i, s
    return len(shots) - 1, shots[-1]


def punch_for(t, shot):
    """Alternate zoom levels on jump cuts (pieces) inside a speaker shot."""
    idx = 0
    for p in TL["pieces"]:
        if p["t"] <= t + 1e-6:
            idx += 1
    return idx


def speaker_frame(src, t, sh, fi):
    lt = t - sh["t0"]
    dur = sh["t1"] - sh["t0"]
    z = sh.get("zoom", 1.0) * (1.0 + 0.06 * lt / max(dur, 1))          # slow push in
    pi = punch_for(t, sh)
    if sh.get("punch", True) and pi % 2 == 0:
        z *= 1.12
    # emphasis punch on emphasised words
    for w in words:
        if w["emph"] >= 2 and w["t0"] - 0.05 <= t < w["t1"] + 0.35:
            k = ease_out((t - w["t0"] + 0.05) / 0.18)
            z *= 1 + 0.07 * k
            break
    cx = TRACK[min(fi, len(TRACK) - 1)] * 768
    # foreground window aspect 1080:1350 = 0.8
    ch = 432 / z
    cw = ch * 0.8
    x0 = min(max(cx - cw / 2, 0), 768 - cw)
    y0 = min(max(432 * 0.02 * (z - 1) * 4, 0), 432 - ch)  # bias slightly to top when zoomed
    M = np.array([[W / cw, 0, -x0 * W / cw], [0, FG_H / ch, -y0 * FG_H / ch]], np.float32)
    fg = cv2.warpAffine(src, M, (W, FG_H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
    fg = grade(sharpen(fg))
    # background: blurred, darkened cover crop
    bh = 432
    bw = bh * W / H
    bx = min(max(cx - bw / 2, 0), 768 - bw)
    small = cv2.resize(src[:, int(bx):int(bx + bw)], (54, 96), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small.astype(np.float32), (0, 0), 3)
    bg = cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC) * 0.38
    bg[..., 2] *= 1.05
    out = bg
    seg = out[FG_Y:FG_Y + FG_H]
    out[FG_Y:FG_Y + FG_H] = seg * (1 - FG_MASK) + fg * FG_MASK
    return out


def kenburns(name, lt, dur, sh):
    im = vis(name)
    ih, iw = im.shape[:2]
    p = lt / max(dur, 0.1)
    z0, z1 = sh.get("kb", (1.0, 1.12))
    z = z0 + (z1 - z0) * ease(p) if sh.get("kb_ease", True) else z0 + (z1 - z0) * p
    pan = sh.get("pan", (0, -0.03))
    cw, ch = iw / z, ih / z
    cx = iw / 2 + pan[0] * iw * p
    cy = ih / 2 + pan[1] * ih * p
    x0 = min(max(cx - cw / 2, 0), iw - cw)
    y0 = min(max(cy - ch / 2, 0), ih - ch)
    M = np.array([[W / cw, 0, -x0 * W / cw], [0, H / ch, -y0 * H / ch]], np.float32)
    return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


PART = np.random.default_rng(9)
PARTS = [(PART.random(), PART.random(), PART.uniform(1, 4), PART.uniform(0.2, 1), PART.uniform(-0.02, 0.02), PART.uniform(0.01, 0.04)) for _ in range(70)]


def particles(img, t, color=(255, 214, 150), alpha=1.0):
    layer = np.zeros((H // 2, W // 2), np.float32)
    for (x, y, r, b, vx, vy) in PARTS:
        px = ((x + vx * t) % 1) * W / 2
        py = ((y - vy * t) % 1) * H / 2
        cv2.circle(layer, (int(px), int(py)), int(r), b * (0.6 + 0.4 * math.sin(t * 2 + x * 10)), -1, cv2.LINE_AA)
    layer = cv2.GaussianBlur(layer, (0, 0), 1.5)
    layer = cv2.resize(layer, (W, H))[..., None]
    return img + layer * np.array(color, np.float32) * alpha


def broll_frame(src, t, sh, fi):
    lt = t - sh["t0"]
    dur = sh["t1"] - sh["t0"]
    img = kenburns(sh["vis"], lt, dur, sh)
    img = particles(img, t, alpha=0.7)
    if sh["mode"] == "split":
        # speaker in a rounded inset at the lower part
        inset_w, inset_h = 600, 600
        cx = TRACK[min(fi, len(TRACK) - 1)] * 768
        ch = 432 / 1.15
        cw = ch
        x0 = min(max(cx - cw / 2, 0), 768 - cw)
        M = np.array([[inset_w / cw, 0, -x0 * inset_w / cw], [0, inset_h / ch, 0]], np.float32)
        fg = grade(sharpen(cv2.warpAffine(src, M, (inset_w, inset_h), flags=cv2.INTER_LANCZOS4)))
        m = np.zeros((inset_h, inset_w), np.float32)
        cv2.circle(m, (inset_w // 2, inset_h // 2), inset_w // 2 - 6, 1, -1, cv2.LINE_AA)
        ring = np.zeros_like(m)
        cv2.circle(ring, (inset_w // 2, inset_h // 2), inset_w // 2 - 4, 1, 8, cv2.LINE_AA)
        m = m[..., None]
        k = ease_out(lt / 0.5)
        y = int(560 + (1 - k) * 200)
        x = (W - inset_w) // 2
        reg = img[y:y + inset_h, x:x + inset_w]
        sh_ = cv2.GaussianBlur(m, (0, 0), 20)[..., None] if m.ndim == 2 else cv2.GaussianBlur(m[..., 0], (0, 0), 20)[..., None]
        reg = reg * (1 - 0.6 * sh_ * k)
        reg = reg * (1 - m * k) + fg * m * k
        reg = reg + ring[..., None] * np.array(GOLD, np.float32) * k
        img[y:y + inset_h, x:x + inset_w] = reg
    return img


# ---------------------------------------------------------------- text
font_cache = {}


def font(path, size):
    k = (path, size)
    if k not in font_cache:
        font_cache[k] = ImageFont.truetype(path, size)
    return font_cache[k]


def build_groups():
    """Group words into subtitle lines of max ~3 words / 18 chars, breaking at pauses/shot changes."""
    gs, cur = [], []
    for w in words:
        if cur and (len(cur) >= 3 or sum(len(x["w"]) + 1 for x in cur) + len(w["w"]) > 18
                    or w["t0"] - cur[-1]["t1"] > 0.45 or w["shot"] != cur[-1]["shot"]
                    or cur[-1]["w"].endswith((".", ",", "?", "!"))):
            gs.append(cur)
            cur = []
        cur.append(w)
    if cur:
        gs.append(cur)
    out = []
    for i, g in enumerate(gs):
        t0 = g[0]["t0"] - 0.05
        t1 = g[-1]["t1"] + 0.25
        if i + 1 < len(gs):
            t1 = min(t1, gs[i + 1][0]["t0"] - 0.05)
        out.append({"t0": t0, "t1": max(t1, g[-1]["t1"]), "w": g})
    return out


GROUPS = build_groups()


def draw_subs(img, t, sh):
    g = None
    for gg in GROUPS:
        if gg["t0"] <= t < gg["t1"]:
            g = gg
            break
    if g is None or sh.get("nosub"):
        return img
    canvas = Image.new("RGBA", (W, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    base = 84
    items = []
    act_i = None
    for k_, w in enumerate(g["w"]):
        if w["t0"] - 0.03 <= t:
            act_i = k_
    if act_i is not None and t > g["w"][act_i]["t1"] + 0.25:
        act_i = None
    for k_, w in enumerate(g["w"]):
        txt = w["w"].upper().strip(",.")
        em = w["emph"]
        size = int(base * (1.1 if em else 1.0))
        active = (k_ == act_i)
        spoken = t >= w["t0"] - 0.03
        pop = 1.0
        if active:
            pop = 1.0 + 0.14 * (1 - ease_out((t - w["t0"] + 0.03) / 0.18))
        f = font(F_BLACK, int(size * pop))
        bb = d.textbbox((0, 0), txt, font=f, stroke_width=0)
        items.append((txt, f, bb, em, active, spoken, size))
    gap = 34
    # wrap into lines that fit 960px
    lines, cur, cw = [], [], 0
    for it in items:
        wdt = it[2][2] - it[2][0]
        if cur and cw + gap + wdt > 940:
            lines.append(cur)
            cur, cw = [], 0
        cur.append(it)
        cw += (gap if cw else 0) + wdt
    lines.append(cur)
    # entrance animation of the whole group
    ge = ease_out((t - g["t0"]) / 0.14)
    y = 40 + (1 - ge) * 30
    for ln in lines:
        lw = sum(i[2][2] - i[2][0] for i in ln) + gap * (len(ln) - 1)
        x = (W - lw) / 2
        lh = max(i[6] for i in ln)
        for (txt, f, bb, em, active, spoken, size) in ln:
            wdt = bb[2] - bb[0]
            yoff = y + (lh - size) * 0.6 - bb[1] - (f.size - size) * 0.5
            col = WHITE
            if em:
                col = GOLD
            if active and not em:
                # highlight box behind active word
                tb = d.textbbox((x - bb[0], yoff), txt, font=f)
                d.rounded_rectangle((tb[0] - 12, tb[1] - 14, tb[2] + 12, tb[3] + 14), radius=16,
                                    fill=(255, 196, 64, 255))
                col = (20, 14, 8)
            elif active and em:
                col = (255, 226, 120)
            fill = col + (255 if (spoken or active) else 150,)
            sw = 0 if (active and not em) else 7
            d.text((x - bb[0], yoff), txt, font=f, fill=fill, stroke_width=sw, stroke_fill=(0, 0, 0, 255))
            x += wdt + gap
        y += lh * 1.25
    arr = np.asarray(canvas).astype(np.float32)
    a = arr[..., 3:4] / 255 * ge
    # soft drop shadow
    sh_a = cv2.GaussianBlur(arr[..., 3], (0, 0), 10)[..., None] / 255 * 0.55 * ge
    Y0 = 1430
    reg = img[Y0:Y0 + 420]
    reg = reg * (1 - sh_a)
    # glow for emphasised gold words
    gold_mask = ((arr[..., 0] > 200) & (arr[..., 2] < 140)).astype(np.float32) * arr[..., 3] / 255
    if gold_mask.any():
        reg = reg + cv2.GaussianBlur(gold_mask, (0, 0), 16)[..., None] * np.array([255, 170, 40], np.float32) * 0.9 * ge
    reg = reg * (1 - a) + arr[..., :3] * a
    img[Y0:Y0 + 420] = reg
    return img


def text_layer(lines, t_in, t_out, t):
    """lines: [(text, fontpath, size, color, tracking)] -> centred block, animated."""
    canvas = Image.new("RGBA", (W, 700), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    y = 40
    for i, (txt, fp, size, col, track, ar) in enumerate(lines):
        k = ease_out((t - t_in - i * 0.12) / 0.45)
        tr = track + (1 - k) * 30
        f = font(fp, size)
        if ar:
            bb = d.textbbox((0, 0), txt, font=f, direction="rtl", language="ar")
            d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], y - bb[1]), txt, font=f, fill=col + (int(255 * k),),
                   direction="rtl", language="ar")
            y += (bb[3] - bb[1]) + 30
            continue
        widths = [d.textbbox((0, 0), c, font=f)[2] for c in txt]
        tw = sum(widths) + tr * (len(txt) - 1)
        while tw > 980 and size > 20:
            tr = max(0, tr * 0.5) if tr > 1 else 0
            if tr == 0:
                size = int(size * 0.94)
                f = font(fp, size)
            widths = [d.textbbox((0, 0), c, font=f)[2] for c in txt]
            tw = sum(widths) + tr * (len(txt) - 1)
        x = (W - tw) / 2
        for c, cwid in zip(txt, widths):
            d.text((x, y), c, font=f, fill=col + (int(255 * k),), stroke_width=3, stroke_fill=(0, 0, 0, int(160 * k)))
            x += cwid + tr
        y += int(size * 1.2)
    canvas.info["y_end"] = y
    return canvas


def draw_card(img, t, sh):
    c = sh.get("card")
    if not c:
        return img
    t_in = sh["t0"] + c.get("at", 0)
    t_out = t_in + c.get("dur", 2.5)
    if not (t_in <= t < t_out + 0.4):
        return img
    fade = 1 - ease((t - t_out) / 0.4)
    lines = []
    if c.get("ar"):
        lines.append((c["ar"], F_AR, c.get("ar_size", 110), (255, 226, 150), 0, True))
    lines.append((c["text"], F_BLACK, c.get("size", 96), GOLD, 4, False))
    if c.get("sub"):
        lines.append((c["sub"], F_SB, 46, (235, 235, 235), 8, False))
    tl_ = text_layer(lines, t_in, t_out, t)
    y_end = tl_.info.get("y_end", 560)
    layer = np.asarray(tl_).astype(np.float32)
    a = layer[..., 3:4] / 255 * fade
    Y0 = c.get("y", 300)
    reg = img[Y0:Y0 + 700]
    # dark band behind text for legibility
    band = cv2.GaussianBlur(layer[..., 3], (0, 0), 40)[..., None] / 255
    reg = reg * (1 - 0.55 * np.clip(band * 2.5, 0, 1) * fade)
    glow = cv2.GaussianBlur(layer[..., 3], (0, 0), 18)[..., None] / 255
    reg = reg + glow * np.array([255, 160, 40], np.float32) * 0.5 * fade
    reg = reg * (1 - a) + layer[..., :3] * a
    img[Y0:Y0 + 700] = reg
    # thin animated gold rule under the title
    k = ease_out((t - t_in - 0.2) / 0.6) * fade
    if k > 0:
        half = int(220 * k)
        yline = Y0 + y_end + 26
        img[yline:yline + 4, W // 2 - half:W // 2 + half] = np.array(GOLD, np.float32)
    return img


def transition(img, t):
    """Flash + zoom blur on shot changes that request it."""
    for s in shots:
        if s.get("tr") and abs(t - s["t0"]) < 0.25:
            d = abs(t - s["t0"]) / 0.25
            k = 1 - d
            if s["tr"] == "flash":
                img = img + (255 - img) * (k ** 2) * 0.85
            elif s["tr"] == "zoom":
                z = 1 + 0.25 * k
                M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, z)
                zoomed = cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REFLECT)
                blur = cv2.blur(zoomed, (1, int(1 + 60 * k)))
                img = blur + 80 * k ** 2
            elif s["tr"] == "dip":
                img = img * (1 - k ** 1.5)
    return img


def progress(img, t):
    w = int(W * t / total)
    img[0:10, :w] = img[0:10, :w] * 0.2 + np.array(GOLD, np.float32) * 0.8
    img[0:10, w:] *= 0.6
    return img


def light_leak(img, t, sh):
    if sh["mode"] != "speaker":
        return img
    k = 0.5 + 0.5 * math.sin(t * 0.6 + sh["t0"])
    gx = W * (0.15 + 0.7 * (0.5 + 0.5 * math.sin(t * 0.21)))
    leak = np.exp(-(((xx[::8, ::8] - gx) / 500) ** 2 + ((yy[::8, ::8] - 150) / 500) ** 2))
    leak = cv2.resize(leak, (W, H))[..., None]
    return img + leak * np.array([255, 150, 60], np.float32) * 0.18 * k


# ---------------------------------------------------------------- main loop
rd = Reader(f0)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                        "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-maxrate", "14M", "-bufsize", "28M", "-profile:v", "high", "-pix_fmt", "yuv420p", outp],
                       stdin=subprocess.PIPE)
for fi in range(f0, f1):
    t = fi / FPS
    src = rd.next()
    si, sh = shot_at(t)
    if sh["mode"] == "speaker":
        img = speaker_frame(src, t, sh, fi)
    else:
        img = broll_frame(src, t, sh, fi)
    img = light_leak(img, t, sh)
    img = img * VIG
    img = draw_card(img, t, sh)
    img = draw_subs(img, t, sh)
    img = transition(img, t)
    img = img + GRAIN[fi % len(GRAIN)] * 3.5
    # fade in/out of the whole film
    img *= min(1.0, ease(t / 0.4)) * min(1.0, ease((total - t) / 1.0))
    img = progress(img, t)
    enc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
enc.stdin.close()
enc.wait()
print("done", f0, f1)
