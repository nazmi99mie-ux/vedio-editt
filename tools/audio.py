import os, wave
import numpy as np

D = os.path.dirname(os.path.abspath(__file__))
SR = 48000
TOTAL = 24.5
N = int(TOTAL * SR)
rng = np.random.default_rng(3)


def readwav(p):
    with wave.open(p) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    return a


v = readwav(os.path.join(D, "voice48.wav"))
TEASER = (24.35, 26.10, 0.15)
SEGS = [(9.15, 13.35, 3.70), (13.85, 19.60, 7.90), (19.95, 26.15, 13.65)]

voice = np.zeros(N, np.float32)
env = np.zeros(N, np.float32)  # for ducking
for (a, b, o) in [TEASER] + SEGS:
    seg = v[int(a * SR):int(b * SR)].copy()
    f = int(0.02 * SR)
    seg[:f] *= np.linspace(0, 1, f)
    seg[-f:] *= np.linspace(1, 0, f)
    i = int(o * SR)
    voice[i:i + len(seg)] += seg
    env[i:i + len(seg)] = 1
# normalise voice to speech RMS -17 dBFS
rms = np.sqrt(np.mean(voice[env > 0] ** 2))
voice *= 10 ** (-17 / 20) / rms
pk = np.max(np.abs(voice))
if pk > 0.95:
    voice = np.tanh(voice / 0.95 * 1.2) * 0.95 / np.tanh(1.2)

t = np.arange(N) / SR


def reverb(x, secs=2.2, wet=0.35):
    L = int(secs * SR)
    ir = rng.normal(0, 1, L).astype(np.float32) * np.exp(-np.arange(L) / (SR * secs / 6.5))
    ir /= np.sqrt(np.sum(ir ** 2))
    n = len(x) + L
    nf = 1 << (n - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(ir, nf), nf)[:len(x)]
    return x * (1 - wet) + y.astype(np.float32) * wet * 3


def lowpass(x, fc):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (f / fc) ** 4)
    return np.fft.irfft(X, len(x)).astype(np.float32)


# ---- ambient pad (D minor add9), no percussion
pad = np.zeros(N, np.float32)
notes = [73.42, 110.0, 146.83, 174.61, 220.0, 329.63, 440.0]
amps = [0.9, 0.6, 0.5, 0.4, 0.35, 0.22, 0.12]
for f0, am in zip(notes, amps):
    for det in (-0.6, 0.6):
        ph = rng.uniform(0, 6.28)
        lfo = 0.65 + 0.35 * np.sin(2 * np.pi * rng.uniform(0.05, 0.15) * t + ph)
        pad += am * lfo * np.sin(2 * np.pi * (f0 + det) * t + ph)
# chord shift to Bb maj7 for the second half (gentle movement)
shift = np.clip((t - 12) / 2, 0, 1) * np.clip((19.5 - t) / 1.5, 0, 1)
pad2 = np.zeros(N, np.float32)
for f0, am in zip([58.27, 116.54, 146.83, 174.61, 220.0, 349.23], [0.9, 0.6, 0.5, 0.4, 0.35, 0.18]):
    pad2 += am * np.sin(2 * np.pi * f0 * t)
pad = pad * (1 - shift) + pad2 * shift
pad = lowpass(pad, 1200)
pad = reverb(pad, 3.0, 0.4)
pad /= np.max(np.abs(pad))
# level automation: -24 dB when no voice, -34 dB under voice (smoothed duck)
k = int(0.25 * SR)
duck = np.convolve(env, np.ones(k) / k, mode="same")
lvl_db = -23 - 11 * duck
fade = np.clip(t / 1.0, 0, 1) * np.clip((TOTAL - t) / 1.2, 0, 1)
pad *= 10 ** (lvl_db / 20) * fade

# ---- SFX
sfx = np.zeros(N, np.float32)


def add(x, at, g):
    i = int(at * SR)
    j = min(N, i + len(x))
    sfx[i:j] += x[:j - i] * g


def boom(dur=2.0):
    tt = np.arange(int(dur * SR)) / SR
    f = 38 + 60 * np.exp(-tt * 9)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 2.2)
    x += lowpass(rng.normal(0, 1, len(tt)).astype(np.float32), 400) * np.exp(-tt * 18) * 0.6
    return (x / np.max(np.abs(x))).astype(np.float32)


def whoosh(dur=0.7, peak=0.5, rev=False):
    L = int(dur * SR)
    tt = np.arange(L) / SR
    n = rng.normal(0, 1, L).astype(np.float32)
    # time-varying band via chunks
    out = np.zeros(L, np.float32)
    ch = 1024
    for i in range(0, L, ch // 2):
        seg = n[i:i + ch]
        if len(seg) < 16:
            break
        p = (i / L)
        fc = 300 + 5000 * np.exp(-((p - peak) / 0.22) ** 2)
        X = np.fft.rfft(seg * np.hanning(len(seg)))
        f = np.fft.rfftfreq(len(seg), 1 / SR)
        X *= np.exp(-((np.log(f + 1) - np.log(fc)) / 0.7) ** 2)
        out[i:i + len(seg)] += np.fft.irfft(X, len(seg))
    e = np.exp(-((tt / dur - peak) / 0.2) ** 2)
    out *= e
    return out / np.max(np.abs(out))


def shimmer(dur=1.6):
    tt = np.arange(int(dur * SR)) / SR
    x = sum(np.sin(2 * np.pi * f * tt) * a for f, a in [(1760, .5), (2637, .3), (3520, .2)])
    x *= np.exp(-tt * 3) * np.clip(tt / 0.01, 0, 1)
    return reverb(x.astype(np.float32), 1.5, 0.5)


add(boom(), 0.0, 0.55)
add(whoosh(0.8, 0.7), 1.9 - 0.56, 0.35)
add(boom(1.6), 1.9, 0.45)
add(shimmer(), 2.05, 0.08)
for c in [3.7, 7.9, 10.7, 13.65, 16.7]:
    add(whoosh(0.5, 0.6), c - 0.30, 0.13)
add(whoosh(0.9, 0.7), 19.85 - 0.63, 0.3)
add(boom(2.0), 19.85, 0.4)
add(shimmer(2.0), 21.5, 0.07)
sfx = reverb(sfx, 1.2, 0.2)

mix = voice + pad + sfx
mix /= max(1.0, np.max(np.abs(mix)) / 0.97)
st = np.stack([mix, mix], 1)
# tiny stereo widening on pad/sfx
st[:, 1] = voice + np.roll(pad + sfx, 240)
st /= max(1.0, np.max(np.abs(st)) / 0.97)
with wave.open(os.path.join(D, "out/mix.wav"), "w") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype(np.int16).tobytes())
print("ok")
