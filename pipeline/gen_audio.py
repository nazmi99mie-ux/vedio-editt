"""Generate original cinematic background music and sound effects (48 kHz stereo WAV)."""
import sys, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

SR = 48000
out = sys.argv[1]
dur = float(sys.argv[2]) if len(sys.argv) > 2 else 200.0
rng = np.random.default_rng(7)


def write(name, x):
    x = np.asarray(x, np.float32)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    x = x / (np.abs(x).max() + 1e-9) * 0.89
    wavfile.write(f"{out}/{name}.wav", SR, (x * 32767).astype(np.int16))


def lp(x, f, o=2):
    return sosfilt(butter(o, f, "low", fs=SR, output="sos"), x)


def hp(x, f, o=2):
    return sosfilt(butter(o, f, "high", fs=SR, output="sos"), x)


def bp(x, lo, hi, o=2):
    return sosfilt(butter(o, [lo, hi], "band", fs=SR, output="sos"), x)


def note(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# ---------------- Background music: slow, warm, reflective pad ----------------
# Progression in D minor: Dm - Bb - F - C  (each chord 8 s), soft swells
n = int(dur * SR)
t = np.arange(n) / SR
chords = [[50, 57, 62, 65, 69], [46, 53, 58, 62, 65], [41, 53, 57, 60, 65], [48, 55, 60, 64, 67]]
clen = 8.0
L = np.zeros(n)
R = np.zeros(n)
for ci in range(int(dur / clen) + 1):
    ch = chords[ci % 4]
    s0 = int(ci * clen * SR)
    seg_n = int((clen + 4) * SR)  # overlap tails
    if s0 >= n:
        break
    e0 = min(n, s0 + seg_n)
    tt = np.arange(e0 - s0) / SR
    env = np.clip(tt / 3.0, 0, 1) * np.clip((clen + 4 - tt) / 4.0, 0, 1)
    env = env ** 1.5
    for k, m in enumerate(ch):
        f = note(m)
        for det, pan in ((-0.12, 0.25), (0.12, 0.75)):
            ff = f * 2 ** (det / 12 * 0.1)
            ph = rng.uniform(0, 6.28)
            w = (np.sin(2 * np.pi * ff * tt + ph) + 0.35 * np.sin(4 * np.pi * ff * tt + ph)
                 + 0.12 * np.sin(6 * np.pi * ff * tt + ph))
            w *= (1 + 0.25 * np.sin(2 * np.pi * 0.15 * tt + k))  # slow movement
            amp = 0.9 if k == 0 else 0.55
            L[s0:e0] += w * env * amp * (1 - pan)
            R[s0:e0] += w * env * amp * pan
# sub drone
drone = 0.6 * np.sin(2 * np.pi * note(38) * t) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.05 * t))
L += drone
R += drone
L = lp(L, 2200)
R = lp(R, 2200)
# soft "piano-like" plucks on chord tones every 2 s
for i in range(int(dur / 2)):
    ch = chords[int(i * 2 / clen) % 4]
    m = ch[[2, 3, 4, 3][i % 4]] + 12
    s0 = int(i * 2 * SR + 0.05 * SR)
    ln = int(3.5 * SR)
    if s0 + ln > n:
        break
    tt = np.arange(ln) / SR
    f = note(m)
    p = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt * 1.6) * np.clip(tt / 0.01, 0, 1)
    pan = 0.35 + 0.3 * ((i % 3) / 2)
    L[s0:s0 + ln] += p * 0.35 * (1 - pan)
    R[s0:s0 + ln] += p * 0.35 * pan
# simple reverb via multi-tap feedback delays
def verb(x):
    y = x.copy()
    for d, g in ((0.031, 0.5), (0.047, 0.45), (0.071, 0.4), (0.113, 0.35), (0.167, 0.3), (0.229, 0.25)):
        k = int(d * SR)
        z = np.zeros_like(x)
        z[k:] = x[:-k] * g
        y += z
    return lp(y, 5000)
L, R = verb(L), verb(R)
fade = np.clip(t / 2.0, 0, 1) * np.clip((dur - t) / 4.0, 0, 1)
write("music", np.stack([L * fade, R * fade], 1))

# ---------------- SFX ----------------
# whoosh: band-passed noise with rising/falling sweep
ln = int(0.9 * SR)
tt = np.arange(ln) / SR
noise = rng.standard_normal(ln)
env = np.sin(np.pi * np.clip(tt / 0.9, 0, 1)) ** 2
out_w = np.zeros(ln)
for i in range(0, ln, 1024):
    c = 300 + 3500 * (i / ln) ** 1.2
    seg = noise[max(0, i - 2048):i + 1024]
    f = bp(seg, c * 0.6, min(c * 1.6, 20000))
    out_w[i:i + 1024] = f[-min(1024, ln - i):]
w = out_w * env
pan = np.linspace(0.1, 0.9, ln)
write("whoosh", np.stack([w * (1 - pan), w * pan], 1))

# impact / boom: pitch-dropping sine + noise click
ln = int(2.5 * SR)
tt = np.arange(ln) / SR
f = 55 * np.exp(-tt * 1.2) + 30
ph = 2 * np.pi * np.cumsum(f) / SR
boom = np.sin(ph) * np.exp(-tt * 2.2)
click = lp(rng.standard_normal(ln), 3000) * np.exp(-tt * 30) * 0.5
tail = lp(rng.standard_normal(ln), 400) * np.exp(-tt * 1.5) * 0.25
write("impact", boom + click + tail)

# riser: noise + rising tone, 2 s
ln = int(2.0 * SR)
tt = np.arange(ln) / SR
f = 200 * 2 ** (tt * 2)
r = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.4 + hp(rng.standard_normal(ln), 2000) * 0.5
r *= (tt / 2.0) ** 2
write("riser", r)

# shimmer / ding: bell partials for word highlights
ln = int(1.8 * SR)
tt = np.arange(ln) / SR
b = np.zeros(ln)
for p_, a in ((1, 1), (2.76, 0.5), (5.4, 0.25), (8.93, 0.12)):
    b += a * np.sin(2 * np.pi * 1320 * p_ * tt) * np.exp(-tt * (2.5 + p_))
write("ding", b * np.clip(tt / 0.003, 0, 1))

# soft pop/tick for subtitle accent
ln = int(0.12 * SR)
tt = np.arange(ln) / SR
write("pop", np.sin(2 * np.pi * (900 - 3000 * tt) * tt) * np.exp(-tt * 45))
print("ok")
