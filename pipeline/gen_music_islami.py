"""Original sad 'Islamic' background: vocal-only humming (nasheed style), maqam Hijaz on D,
choir drone + solo hummed melody with ornaments, large hall reverb. No instruments / percussion."""
import sys, numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve, butter, sosfilt

SR = 48000
out, dur = sys.argv[1], float(sys.argv[2])
N = int(dur * SR)
rng = np.random.default_rng(21)

def hz(m): return 440.0 * 2 ** ((m - 69) / 12)

# formant tables (centre Hz, bandwidth Hz, gain)
VOW = {
    "oo": [(320, 80, 1.0), (800, 90, 0.35), (2300, 150, 0.06)],
    "aa": [(700, 110, 1.0), (1150, 120, 0.55), (2500, 170, 0.15)],
    "mm": [(260, 60, 1.0), (1000, 200, 0.05), (2200, 250, 0.02)],
}

def formant_gain(f, vowel):
    g = 0.0
    for c, bw, a in VOW[vowel]:
        g += a / (1 + ((f - c) / bw) ** 2)
    return g + 0.01


def voice(freq_curve, vowel, amp_env, breath=0.02, vib_rate=5.2, vib_depth=0.012, vib_delay=0.35):
    """Additive 'sung' voice. freq_curve: per-sample Hz."""
    n = len(freq_curve)
    t = np.arange(n) / SR
    vib = 1 + vib_depth * np.clip((t - vib_delay) / 0.4, 0, 1) * np.sin(2 * np.pi * (vib_rate + 0.3 * np.sin(t)) * t)
    jitter = 1 + 0.002 * np.convolve(rng.standard_normal(n), np.ones(2000) / 2000, mode="same") * 30
    f = freq_curve * vib * jitter
    ph = 2 * np.pi * np.cumsum(f) / SR
    f0 = float(np.median(freq_curve))
    sig = np.zeros(n)
    for k in range(1, int(4500 / f0)):
        a = formant_gain(k * f0, vowel) / k ** 0.6
        sig += a * np.sin(k * ph)
    # breath noise through first formant
    if breath:
        c = VOW[vowel][0][0]
        sos = butter(2, [c * 0.7, min(c * 2.5, 20000)], "band", fs=SR, output="sos")
        sig += breath * sosfilt(sos, rng.standard_normal(n)) * 0.6
    return sig * amp_env


def env_adsr(n, a=0.25, r=0.6):
    t = np.arange(n) / SR
    d = n / SR
    e = np.clip(t / a, 0, 1) * np.clip((d - t) / r, 0, 1)
    return e ** 1.4


L = np.zeros(N)
R = np.zeros(N)

def place(sig, start, pan=0.5):
    a = int(start * SR)
    if a >= N: return
    b = min(N, a + len(sig))
    L[a:b] += sig[:b - a] * np.sqrt(1 - pan)
    R[a:b] += sig[:b - a] * np.sqrt(pan)

# ---------------- choir drone: chord changes every 12 s (Hijaz harmony) ----------------
D = 62  # D4 (drone kept above the speech fundamental range)
chords = [[D - 12, D - 5, D, D + 4], [D - 14, D - 7, D - 2, D + 3], [D - 19, D - 7, D - 4, D],
          [D - 12, D - 5, D, D + 4], [D - 16, D - 9, D - 5, D - 1 + 1], [D - 12, D - 5, D, D + 4]]
clen = 12.0
for ci in range(int(dur / clen) + 1):
    ch = chords[ci % len(chords)]
    st = ci * clen - 1.5
    ln = clen + 4.0
    n = int(ln * SR)
    for vi, m in enumerate(ch):
        for det, pan in ((-0.06, 0.25), (0.07, 0.75)):
            fc = np.full(n, hz(m) * 2 ** (det / 12))
            vowel = "oo" if (ci + vi) % 3 else "aa"
            s = voice(fc, vowel, env_adsr(n, 3.0, 4.0), breath=0.0, vib_rate=4.6 + vi * 0.3, vib_depth=0.006, vib_delay=0.8)
            place(s * (0.55 if vi == 0 else 0.33), max(0, st), pan)

# ---------------- solo hummed melody, maqam Hijaz on D ----------------
# scale degrees (semitones from D4=62): D Eb F# G A Bb C D
SC = {1: 0, 2: 1, 3: 4, 4: 5, 5: 7, 6: 8, 7: 10, 8: 12, 0: -2, -1: -5}
beat = 60 / 58
phrases = [
    [(1, 2), (2, .5), (3, 1.5), (2, .5), (1, 3.5)],
    [(3, 1), (4, 1), (5, 2), (4, .5), (3, .5), (2, 1), (1, 3.5)],
    [(5, 1.5), (6, .5), (5, 1), (4, 1), (3, 1.5), (2, .5), (3, 3)],
    [(5, 1), (6, 1), (8, 2.5), (7, .5), (6, 1), (5, 1), (4, .5), (3, .5), (2, 1), (1, 4)],
    [(1, 1), (0, 1), (1, 1.5), (2, .5), (3, 2), (2, 1), (1, 4)],
    [(4, 1.5), (3, .5), (2, 1), (3, 1), (5, 2), (4, .5), (3, .5), (2, 1.5), (1, 4)],
]
t = 7.0
pi = 0
while t < dur - 8:
    ph = phrases[pi % len(phrases)]
    octave = 0 if (pi // len(phrases)) % 2 == 0 else -12
    notes = [(62 + SC[d] + octave, b * beat) for d, b in ph]
    total = sum(d for _, d in notes)
    n = int(total * SR)
    fc = np.zeros(n)
    pos = 0
    prev = notes[0][0]
    for m, d in notes:
        k = int(d * SR)
        seg = np.full(k, hz(m))
        g = min(int(0.09 * SR), k // 3)  # portamento from previous note
        seg[:g] = np.geomspace(hz(prev), hz(m), g)
        # small ornament (grace turn) on long notes
        if d > 1.6:
            o = int(0.12 * SR)
            seg[g:g + o] *= 2 ** (np.sin(np.linspace(0, np.pi, o)) * 0.9 / 12)
        fc[pos:pos + k] = seg[:n - pos]
        pos += k
        prev = m
    amp = env_adsr(n, 0.5, 1.8)
    # gentle swell inside the phrase
    amp *= 0.75 + 0.25 * np.sin(np.linspace(0, np.pi, n))
    vowel = ["mm", "oo", "aa", "oo"][pi % 4]
    s = voice(fc, vowel, amp, breath=0.03, vib_rate=5.4, vib_depth=0.018, vib_delay=0.3)
    place(s * 0.9, t, 0.5 + 0.08 * np.sin(pi))
    t += total + 2.5 * beat  # breath between phrases
    pi += 1

# ---------------- hall reverb ----------------
irn = int(3.2 * SR)
ti = np.arange(irn) / SR
ir = rng.standard_normal((irn, 2)) * np.exp(-ti / 0.9)[:, None]
ir[:, 0] = sosfilt(butter(1, 5000, "low", fs=SR, output="sos"), ir[:, 0])
ir[:, 1] = sosfilt(butter(1, 5000, "low", fs=SR, output="sos"), ir[:, 1])
ir /= np.abs(ir).sum(0) ** 0.5 * 6
wetL = fftconvolve(L, ir[:, 0])[:N]
wetR = fftconvolve(R, ir[:, 1])[:N]
mixL = L * 0.55 + wetL * 0.9
mixR = R * 0.55 + wetR * 0.9
hp = butter(2, 130, "high", fs=SR, output="sos")
lp = butter(2, 7000, "low", fs=SR, output="sos")
mixL = sosfilt(lp, sosfilt(hp, mixL))
mixR = sosfilt(lp, sosfilt(hp, mixR))
tt = np.arange(N) / SR
fade = np.clip(tt / 3.0, 0, 1) * np.clip((dur - tt) / 5.0, 0, 1)
x = np.stack([mixL, mixR], 1) * fade[:, None]
x = x / np.abs(x).max() * 0.89
wavfile.write(f"{out}/music_islami.wav", SR, (x * 32767).astype(np.int16))
print("ok")
