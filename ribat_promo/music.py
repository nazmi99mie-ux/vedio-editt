"""Gubahan muzik latar asli bernuansa Timur Tengah (maqam Hijaz) — tiada isu hak cipta.

Instrumen (semuanya disintesis):
  - oud      : petikan Karplus-Strong bertali + resonans badan, tremolo (risha) pada nota panjang
  - qanun    : arpeggio/glissando terang
  - daf      : rentak maqsum (DUM tak-tak DUM tak) — dum rendah, tak terang + gemerincing
  - string   : pad lembut mengikut kord Hijaz (D - Eb - Cm - D)
  - bes      : dron D/A

compose(dur, intro, outro, speech, sr) -> numpy float array (mono)
  intro  : saat muzik "masuk" penuh (selepas logo)
  outro  : saat mula babak penutup (muzik naik semula)
  speech : senarai (mula, tamat) suara bercakap — melodi diperlahankan di sini supaya suara jelas
"""
import numpy as np
from scipy.signal import lfilter, butter, sosfilt

BPM = 92
NOTE = {"C3": 130.81, "D3": 146.83, "Eb3": 155.56, "F#3": 185.00, "G3": 196.00, "A3": 220.00,
        "Bb3": 233.08, "C4": 261.63, "D4": 293.66, "Eb4": 311.13, "F#4": 369.99, "G4": 392.00,
        "A4": 440.00, "Bb4": 466.16, "C5": 523.25, "D5": 587.33, "D2": 73.42, "A2": 110.0,
        "Eb2": 77.78, "C2": 65.41, "Bb1": 58.27, "G2": 98.0}
HIJAZ_UP = ["D3", "Eb3", "F#3", "G3", "A3", "Bb3", "C4", "D4", "Eb4", "F#4", "G4", "A4", "Bb4", "C5", "D5"]

# frasa oud: (rentak mula, nota, panjang rentak)
PHRASE_A = [(0, "A3", 1), (1, "Bb3", .5), (1.5, "A3", .5), (2, "G3", .5), (2.5, "F#3", .5), (3, "G3", 1),
            (4, "A3", 1.5), (5.5, "Bb3", .5), (6, "A3", .5), (6.5, "G3", .5), (7, "F#3", .5), (7.5, "Eb3", .5)]
PHRASE_B = [(0, "D3", 1), (1, "Eb3", .5), (1.5, "F#3", .5), (2, "G3", 1), (3, "A3", 1),
            (4, "Bb3", .5), (4.5, "A3", .5), (5, "G3", .5), (5.5, "F#3", .5), (6, "Eb3", 1), (7, "D3", 1)]
PHRASE_C = [(0, "D4", 1.5), (1.5, "C4", .5), (2, "Bb3", .5), (2.5, "A3", .5), (3, "Bb3", 1),
            (4, "A3", .5), (4.5, "G3", .5), (5, "F#3", .5), (5.5, "G3", .5), (6, "A3", 2)]
CHORDS = [("D3", "F#3", "A3", "D2"), ("Eb3", "G3", "Bb3", "Eb2"), ("C3", "Eb3", "G3", "C2"), ("D3", "F#3", "A3", "D2")]


def _rng(seed):
    return np.random.default_rng(seed)


def pluck(f, dur, sr, bright=0.5, decay=0.996, seed=0):
    """Karplus-Strong melalui lfilter (pantas)."""
    n = int(dur * sr)
    N = max(2, int(round(sr / f)))
    rng = _rng(seed)
    exc = rng.uniform(-1, 1, N)
    # pengujaan lebih lembut = kurang terang
    exc = lfilter([bright], [1, -(1 - bright)], exc)
    x = np.zeros(n); x[:N] = exc
    a = np.zeros(N + 2); a[0] = 1; a[N] = -decay / 2; a[N + 1] = -decay / 2
    y = lfilter([1.0], a, x)
    env = np.minimum(1, np.arange(n) / (0.002 * sr))
    return y * env / (np.abs(y).max() + 1e-9)


def oud_note(f, dur, sr, seed=0):
    y = pluck(f, dur + 0.6, sr, bright=0.55, decay=0.994, seed=seed)
    # resonans badan oud (~ 250 Hz & 1.1 kHz)
    body = sosfilt(butter(2, [180, 420], "band", fs=sr, output="sos"), y) * 1.2
    body2 = sosfilt(butter(2, [900, 1500], "band", fs=sr, output="sos"), y) * 0.5
    y = 0.6 * y + body + body2
    return y / (np.abs(y).max() + 1e-9)


def qanun_note(f, dur, sr, seed=0):
    y = pluck(f, dur + 0.8, sr, bright=0.85, decay=0.997, seed=seed)
    y = y + 0.4 * sosfilt(butter(2, 2500, "high", fs=sr, output="sos"), y)
    return y / (np.abs(y).max() + 1e-9)


def dum(sr, seed=0):
    t = np.arange(int(0.55 * sr)) / sr
    f = 62 + 55 * np.exp(-t * 28)
    body = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 7.5)
    skin = sosfilt(butter(2, 400, "low", fs=sr, output="sos"), _rng(seed).standard_normal(len(t))) * np.exp(-t * 30) * 0.6
    return body + skin


def tak(sr, seed=0, ring=True):
    t = np.arange(int(0.25 * sr)) / sr
    nz = _rng(seed).standard_normal(len(t))
    snap = sosfilt(butter(2, [1500, 6000], "band", fs=sr, output="sos"), nz) * np.exp(-t * 60)
    tone = np.sin(2 * np.pi * 820 * t) * np.exp(-t * 40) * 0.5
    y = snap * 1.4 + tone
    if ring:  # gemerincing cincin daf
        jing = sosfilt(butter(2, 7000, "high", fs=sr, output="sos"), _rng(seed + 9).standard_normal(len(t)))
        y += jing * np.exp(-t * 14) * 0.35
    return y


def string_pad(freqs, dur, sr, seed=0):
    n = int(dur * sr); t = np.arange(n) / sr
    y = np.zeros(n)
    rng = _rng(seed)
    for f in freqs:
        for det in (-0.25, 0.0, 0.25):
            ph = rng.uniform(0, 1)
            y += 2 * (((f * (1 + det / 100 * 4)) * t + ph) % 1) - 1
    y = sosfilt(butter(2, 1400, "low", fs=sr, output="sos"), y)
    vib = 1 + 0.04 * np.sin(2 * np.pi * 5 * t)
    att, rel = min(1.2, dur / 3), min(1.0, dur / 3)
    env = np.minimum(1, t / att) * np.minimum(1, (dur - t) / rel).clip(0)
    return y * env * vib / (len(freqs) * 3)


def reverb(x, sr, mix=0.25):
    """Gema dewan ringkas: gabungan comb + allpass (Schroeder)."""
    out = np.zeros_like(x)
    for d, g in ((0.0297, .80), (0.0371, .78), (0.0411, .76), (0.0437, .74)):
        N = int(d * sr); a = np.zeros(N + 1); a[0] = 1; a[N] = -g
        out += lfilter([1], a, x)
    for d, g in ((0.005, .7), (0.0017, .7)):
        N = int(d * sr); b = np.zeros(N + 1); b[0] = -g; b[N] = 1; a = np.zeros(N + 1); a[0] = 1; a[N] = -g
        out = lfilter(b, a, out)
    out = sosfilt(butter(1, 4000, "low", fs=sr, output="sos"), out)
    return (1 - mix) * x + mix * out / 4


def compose(dur, intro, outro, speech, sr=48000):
    n = int(dur * sr)
    beat = 60 / BPM
    tr = {k: np.zeros(n) for k in ("oud", "qanun", "daf", "pad", "bass")}

    def add(name, sig, at, gain=1.0):
        i = int(at * sr)
        if i >= n or i + len(sig) <= 0: return
        if i < 0: sig, i = sig[-i:], 0
        j = min(n, i + len(sig)); tr[name][i:j] += sig[: j - i] * gain

    def in_speech(t):
        return any(a - 0.3 <= t <= b + 0.3 for a, b in speech)

    # ---- intro: glissando qanun naik + nada dron
    steps = HIJAZ_UP
    for k, nm in enumerate(steps):
        add("qanun", qanun_note(NOTE[nm], 1.2, sr, seed=k), 0.15 + k * 0.075, 0.55)
    add("pad", string_pad([NOTE["D3"], NOTE["A3"], NOTE["D4"]], intro + 0.8, sr), 0.0, 0.8)

    # ---- badan: grid rentak bermula pada intro
    bar = 4 * beat
    t, bar_i, phrase_i = intro, 0, 0
    phrases = [PHRASE_A, PHRASE_B, PHRASE_A, PHRASE_C]
    end_groove = dur - 1.2
    while t < end_groove:
        # kord (setiap 2 bar)
        if bar_i % 2 == 0:
            ch = CHORDS[(bar_i // 2) % len(CHORDS)]
            add("pad", string_pad([NOTE[c] for c in ch[:3]], 2 * bar + 0.6, sr, seed=bar_i), t, 1.0)
            bass = pluck(NOTE[ch[3]], 2 * bar, sr, bright=0.3, decay=0.999, seed=bar_i)
            add("bass", bass, t, 0.9)
        # daf maqsum: DUM(0) tak(1) tak(1.5) DUM(2) tak(3) + hiasan
        for off, kind, g in ((0, "D", 1.0), (1, "T", 0.6), (1.5, "T", 0.45), (2, "D", 0.85), (3, "T", 0.6), (3.5, "t", 0.3)):
            tt = t + off * beat
            if tt >= end_groove: break
            if kind == "D": add("daf", dum(sr, seed=bar_i), tt, g)
            else: add("daf", tak(sr, seed=int(tt * 10), ring=kind == "T"), tt, g)
        # melodi oud: frasa 2 bar
        if bar_i % 2 == 0:
            ph = phrases[phrase_i % len(phrases)]; phrase_i += 1
            for bt, nm, ln in ph:
                tt = t + bt * beat
                if tt >= end_groove: break
                g = 0.35 if in_speech(tt) else 0.9
                if ln >= 1.5:  # tremolo (risha) pada nota panjang
                    reps = int(ln * 4)
                    for r in range(reps):
                        add("oud", oud_note(NOTE[nm], beat / 4, sr, seed=r), tt + r * beat / 4, g * (0.75 if r else 1))
                else:
                    add("oud", oud_note(NOTE[nm], ln * beat, sr, seed=int(tt * 7)), tt, g)
        # qanun isian pada bar ganjil bila tiada suara
        if bar_i % 2 == 1 and not in_speech(t + 3 * beat):
            for k, nm in enumerate(["D4", "Eb4", "F#4", "G4", "A4", "G4", "F#4", "Eb4"]):
                add("qanun", qanun_note(NOTE[nm], 0.4, sr, seed=k), t + 3 * beat + k * beat / 8, 0.35)
        t += bar; bar_i += 1

    # ---- penutup: hentakan akhir + glissando + kord panjang
    hit = dur - 1.2
    add("daf", dum(sr, 99), hit, 1.3)
    add("daf", dum(sr, 98), hit + 0.02, 0.8)
    for k, nm in enumerate(HIJAZ_UP[::2] + ["D5"]):
        add("qanun", qanun_note(NOTE[nm], 1.5, sr, seed=k + 50), hit + k * 0.05, 0.45)
    add("oud", oud_note(NOTE["D3"], 1.2, sr, seed=7), hit, 1.0)
    add("pad", string_pad([NOTE["D3"], NOTE["F#3"], NOTE["A3"], NOTE["D4"]], 1.3, sr, seed=5), hit - 0.1, 1.2)

    # ---- campuran
    mix = (tr["oud"] * 0.55 + tr["qanun"] * 0.35 + tr["daf"] * 0.55 + tr["pad"] * 0.45 + tr["bass"] * 0.35)
    # naikkan tenaga sedikit di babak penutup
    tt = np.arange(n) / sr
    mix *= 1 + 0.35 * np.clip((tt - outro) / 0.5, 0, 1)
    mix = reverb(mix, sr, mix=0.28)
    mix = sosfilt(butter(2, 45, "high", fs=sr, output="sos"), mix)          # buang dengung sub-bes
    mix = sosfilt(butter(1, 9000, "low", fs=sr, output="sos"), mix) * 0.85 + mix * 0.15
    mix = np.tanh(mix / (np.percentile(np.abs(mix), 99.7) + 1e-9) * 1.1)   # pengehad lembut
    mix *= np.clip(tt / 0.05, 0, 1) * np.clip((dur - tt) / 0.6, 0, 1)
    return mix / (np.abs(mix).max() + 1e-9) * 0.9


if __name__ == "__main__":
    import sys, soundfile as sf
    d = float(sys.argv[2]) if len(sys.argv) > 2 else 30
    sf.write(sys.argv[1], compose(d, 2.5, d - 6.5, [], 48000).astype(np.float32), 48000)
    print("ok", sys.argv[1])
