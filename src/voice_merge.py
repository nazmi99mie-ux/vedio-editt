"""Merge SepFormer-enhanced low band (<7.5 kHz) with gated high band of the RNNoise version -> 48 kHz voice."""
import sys, subprocess, numpy as np
from scipy.signal import butter, sosfiltfilt
SR = 48000
sb, rn, out = sys.argv[1:4]
def d(p, sr=SR):
    return np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",p,"-f","f32le","-ac","1","-ar",str(sr),"-"],
                                        capture_output=True).stdout, np.float32).copy()
lo = d(sb); hi = d(rn); n = min(len(lo), len(hi)); lo, hi = lo[:n], hi[:n]
lo = sosfiltfilt(butter(8, 7500, "low", fs=SR, output="sos"), lo)
hb = sosfiltfilt(butter(8, 7500, "high", fs=SR, output="sos"), hi)
# gate high band by the enhanced signal's envelope relative to the raw one
def envl(x, ms=20):
    k = int(SR * ms / 1000); return np.sqrt(np.convolve(x ** 2, np.ones(k) / k, "same")) + 1e-6
ratio = np.clip(envl(lo) / envl(sosfiltfilt(butter(8, 7500, "low", fs=SR, output="sos"), hi)), 0, 1) ** 1.5
y = lo + hb * ratio * 1.1
af = ("highpass=f=80,equalizer=f=200:t=q:w=1:g=-1.5,equalizer=f=3200:t=q:w=1.2:g=2.0,equalizer=f=9000:t=h:w=1:g=1.5,"
      "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2")
subprocess.run(["ffmpeg","-v","error","-y","-f","f32le","-ar",str(SR),"-ac","1","-i","-","-af",af,"-ac","2",out],
               input=y.astype(np.float32).tobytes(), check=True)
print("ok")
