"""Cut the voice track according to the EDL, then remove noise and background voices.

Cleanup chain:
  1. RNNoise (ffmpeg arnndn) – neural speech denoiser, removes site noise / machinery / wind
  2. noisereduce spectral gating with a noise profile taken from the pauses
  3. speech gate from word timestamps – everything between phrases (where background
     people talk) is pulled down to silence with short fades
  4. EQ + compression for a clean broadcast voice
"""
import json, subprocess, sys, os
import numpy as np
SR = 48000
src, edl, out = sys.argv[1:4]
words_json = sys.argv[4] if len(sys.argv) > 4 else None
model = os.environ.get("RNN_MODEL")

def dec(path, extra=()):
    return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", path, *extra, "-vn", "-f", "f32le", "-ac", "1",
                                         "-ar", str(SR), "-"], capture_output=True).stdout, np.float32)

a = dec(src)
segs = json.load(open(edl))["segments"]
XF = int(0.012 * SR)
res = np.zeros(0, np.float32)
for s in segs:
    c = a[int(s["src_s"] * SR):int(s["src_e"] * SR)].copy()
    if len(res) >= XF and len(c) >= XF:
        r = np.linspace(0, 1, XF, dtype=np.float32)
        res[-XF:] = res[-XF:] * (1 - r) + c[:XF] * r; c = c[XF:]
    res = np.concatenate([res, c])
raw = out.replace(".wav", "_raw.wav")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", raw],
               input=res.tobytes(), check=True)

if words_json:
    # 1. RNNoise
    x = dec(raw, ["-af", f"highpass=f=80,arnndn=m={model}:mix=1"]) if model else res
    # speech mask from word timings
    tr = json.load(open(words_json)); ws = [w for s in tr for w in s["words"] if w["e"] - w["s"] > 0.02]
    spans = []
    for w in ws:
        s0, e0 = w["s"] - 0.07, w["e"] + 0.10
        if spans and s0 - spans[-1][1] < 0.22: spans[-1][1] = max(spans[-1][1], e0)
        else: spans.append([s0, e0])
    mask = np.full(len(x), 0.01, np.float32)            # -40 dB outside speech
    F = int(0.03 * SR)
    for s0, e0 in spans:
        i0, i1 = max(int(s0 * SR), 0), min(int(e0 * SR), len(x))
        mask[i0:i1] = 1.0
    k = np.ones(F, np.float32) / F                        # smooth edges (30 ms fades)
    mask = np.convolve(mask, k, "same")
    # 2. spectral gating, noise profile = audio outside speech
    import noisereduce as nr
    noise = x[mask < 0.05]
    if len(noise) > SR // 2:
        x = nr.reduce_noise(y=x, sr=SR, y_noise=noise[:SR * 20], stationary=True, prop_decrease=0.85,
                            n_fft=2048).astype(np.float32)
    # 3. gate
    x = x * mask[:len(x)]
else:
    x = res
fo = int(0.25 * SR); x[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
af = ("highpass=f=80,equalizer=f=200:t=q:w=1:g=-1.5,equalizer=f=3200:t=q:w=1.2:g=2.5,"
      "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", af,
                "-ac", "2", out], input=x.astype(np.float32).tobytes(), check=True)
print("voice", len(x) / SR)
