"""Speech enhancement with SpeechBrain SepFormer (WHAM! noisy-speech enhancement, 16 kHz)."""
import sys, subprocess, numpy as np, torch
from speechbrain.inference.separation import SepformerSeparation
inp, out = sys.argv[1:3]
x = np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",inp,"-f","f32le","-ac","1","-ar","16000","-"],
                                 capture_output=True).stdout, np.float32)
m = SepformerSeparation.from_hparams("speechbrain/sepformer-wham16k-enhancement", savedir="models/sepformer_enh",
                                     run_opts={"device": "cpu"})
CH = 16000 * 8; OV = 16000; res = np.zeros_like(x); wsum = np.zeros_like(x)
with torch.no_grad():
    for st in range(0, len(x), CH - OV):
        seg = x[st:st + CH]
        y = m.separate_batch(torch.from_numpy(seg.copy())[None])[0, :, 0].numpy()[:len(seg)]
        y = y / (np.abs(y).max() + 1e-9) * np.abs(seg).max()
        w = np.ones(len(seg), np.float32)
        if st: w[:OV] = np.linspace(0, 1, OV)
        res[st:st + len(seg)] += y * w; wsum[st:st + len(seg)] += w
        if st + CH >= len(x): break
res /= np.maximum(wsum, 1e-6)
subprocess.run(["ffmpeg","-v","error","-y","-f","f32le","-ar","16000","-ac","1","-i","-",out], input=res.astype(np.float32).tobytes(), check=True)
print("done")
