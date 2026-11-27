"""Denoise voice, duck music under speech, place SFX, produce final 48k stereo mix."""
import sys, json, subprocess, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt
import noisereduce as nr

S = sys.argv[1]
W = f"{S}/work"
TL = json.load(open(f"{W}/timeline.json"))
SR = 48000

# 1) spectral denoise (noise profile from the quietest parts of the raw voice)
sr, v = wavfile.read(f"{W}/voice_raw.wav")
v = v.astype(np.float32) / 32768
full_sr, full = wavfile.read(f"{W}/a48.wav")
full = full.astype(np.float32) / 32768
# noise clip: lowest-energy 0.5 s windows from the original lecture
win = SR // 2
step = SR * 5
cands = []
for i in range(0, min(len(full), SR * 1200) - win, step):
    seg = full[i:i + win]
    cands.append((float(np.sqrt((seg ** 2).mean())), i))
cands.sort()
noise = np.concatenate([full[i:i + win] for _, i in cands[:12]])
v = nr.reduce_noise(y=v, sr=SR, y_noise=noise, stationary=True, prop_decrease=0.85, n_fft=2048)
v = nr.reduce_noise(y=v, sr=SR, stationary=False, prop_decrease=0.5, n_fft=2048)
wavfile.write(f"{W}/voice_dn.wav", SR, (np.clip(v, -1, 1) * 32767).astype(np.int16))

# 2) ffmpeg polish: HPF, de-mud EQ, presence, gentle compression, de-ess, loudness
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{W}/voice_dn.wav", "-af",
                "highpass=f=85,lowpass=f=13000,afftdn=nr=8:nf=-40,equalizer=f=250:t=q:w=1.2:g=-3,"
                "equalizer=f=3200:t=q:w=1.0:g=2.5,equalizer=f=120:t=q:w=1:g=1.5,"
                "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=3,"
                "deesser=i=0.3,loudnorm=I=-15:TP=-1.5:LRA=9", "-ar", "48000", "-ac", "1", f"{W}/voice.wav"], check=True)
sr, v = wavfile.read(f"{W}/voice.wav")
v = v.astype(np.float32) / 32768
n = int(round(TL["total"] * SR))
v = np.pad(v, (0, max(0, n - len(v))))[:n]

# 3) speech envelope for ducking (from word timings + energy)
speech = np.zeros(n, np.float32)
for w in TL["words"]:
    speech[int(w["t0"] * SR):int(w["t1"] * SR)] = 1
# smooth: fast attack, slow release
k = int(0.35 * SR)
env = np.convolve(speech[::480], np.ones(int(k / 480)) / int(k / 480), mode="same")
env = np.clip(env * 3, 0, 1)
env = np.interp(np.arange(n) / 480, np.arange(len(env)), env).astype(np.float32)

sr, m = wavfile.read(f"{S}/assets/music_islami.wav")
m = m.astype(np.float32) / 32768
if len(m) < n:
    m = np.concatenate([m, m])
m = m[:n]
g_speech, g_gap = 10 ** (-23 / 20), 10 ** (-13 / 20)
gain = g_gap + (g_speech - g_gap) * env
# boost music on b-roll intros and the last seconds
t = np.arange(n) / SR
gain *= np.where(t > TL["total"] - 4, 1.4, 1.0)
m = m * gain[:, None]
fade = np.clip(t / 1.5, 0, 1) * np.clip((TL["total"] - t) / 3.0, 0, 1)
m *= fade[:, None]

mix = np.stack([v, v], 1) * 0.95 + m


def add(name, at, gain_db):
    sr_, s = wavfile.read(f"{S}/assets/{name}.wav")
    s = s.astype(np.float32) / 32768
    a = int(at * SR)
    if a < 0 or a >= n:
        return
    b = min(n, a + len(s))
    mix[a:b] += s[:b - a] * 10 ** (gain_db / 20)


levels = {"whoosh": -20, "impact": -16, "riser": -24, "ding": -27, "pop": -30}
for sh in TL["shots"]:
    for name, off in sh.get("sfx", []):
        add(name, sh["t0"] + off, levels.get(name, -20))
# tiny shimmer on strongly emphasised words
last = -10
for w in TL["words"]:
    if w["emph"] >= 2 and w["t0"] - last > 4:
        add("ding", w["t0"] - 0.02, -30)
        last = w["t0"]

peak = np.abs(mix).max()
if peak > 0.98:
    mix *= 0.98 / peak
wavfile.write(f"{W}/mix.wav", SR, (mix * 32767).astype(np.int16))
print("mix ok", n / SR)
