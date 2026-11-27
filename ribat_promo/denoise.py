"""Buang bunyi bising (angin, orang ramai) dari audio video asal guna SepFormer DNS4
(speechbrain/sepformer-dns4-16k-enhancement, dimuat turun ke MODEL_DIR).

Guna: python3 denoise.py IN_VIDEO_OR_WAV OUT.wav MODEL_DIR
Output: WAV mono 48 kHz, panjang sama dengan input (selari masa dengan video asal).
"""
import subprocess, sys, tempfile, os
import numpy as np, soundfile as sf, torch
from scipy.signal import resample_poly
from speechbrain.inference.separation import SepformerSeparation

src, dst, mdir = sys.argv[1:4]
with tempfile.TemporaryDirectory() as td:
    wav16 = os.path.join(td, "in16.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-ac", "1", "-ar", "16000", wav16], check=True)
    x, sr = sf.read(wav16)
    model = SepformerSeparation.from_hparams(source=mdir, savedir=os.path.join(td, "sv"))

# proses dalam ketulan 8s bertindih 1s, sambung dengan silang-pudar supaya tiada klik
CH, OV = 8 * sr, 1 * sr
out, wsum = np.zeros(len(x)), np.zeros(len(x))
fade = np.ones(CH + OV)
fade[:OV] = np.linspace(0, 1, OV); fade[-OV:] = np.linspace(1, 0, OV)
with torch.no_grad():
    for i in range(0, len(x), CH):
        a, b = max(0, i - OV // 2), min(len(x), i + CH + OV // 2)
        y = model.separate_batch(torch.from_numpy(x[a:b].astype(np.float32))[None])[0, :, 0].numpy()[: b - a]
        f = fade[: b - a].copy()
        if a == 0: f[:OV] = 1
        if b == len(x): f[-OV:] = 1
        out[a:b] += y * f; wsum[a:b] += f
out /= np.maximum(wsum, 1e-6)
out = resample_poly(out, 3, 1)
out = out / max(np.abs(out).max(), 1e-9) * 0.9
sf.write(dst, out.astype(np.float32), 48000)
print("ok", dst, round(len(out) / 48000, 2), "s")
