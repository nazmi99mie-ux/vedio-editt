"""Synthesize ambient background score + cinematic SFX, then mix with the voice (ducked)."""
import json, sys, subprocess
import numpy as np
SR = 48000
rng = np.random.default_rng(3)

def env(n, a, r):
    e = np.ones(n, np.float32); a = int(a*SR); r = int(r*SR)
    if a: e[:a] = np.linspace(0, 1, a)
    if r: e[-r:] *= np.linspace(1, 0, r)
    return e

def lp(x, cut):          # one-pole lowpass (cut in Hz)
    a = np.exp(-2*np.pi*cut/SR); y = np.empty_like(x); s = 0.0
    from scipy.signal import lfilter
    return lfilter([1-a], [1, -a], x).astype(np.float32)

def reverb(x, secs=3.5, mix=0.45):
    n = int(secs*SR); t = np.arange(n)/SR
    ir = (rng.standard_normal(n)*np.exp(-t*3.0/secs*2.3)).astype(np.float32)
    ir = lp(ir, 5000); ir /= np.abs(ir).sum()**0.5 * 8
    from scipy.signal import fftconvolve
    w = fftconvolve(x, ir)[:len(x)]
    return (x*(1-mix) + w*mix*6).astype(np.float32)

def note(f, dur, amp=1.0, a=1.5, r=2.0, det=0.004):
    n = int(dur*SR); t = np.arange(n)/SR; s = np.zeros(n, np.float32)
    for d in (-det, 0, det):                       # detuned saw-ish pad via few harmonics
        for h, g in ((1,1),(2,.35),(3,.15),(4,.07)):
            s += g*np.sin(2*np.pi*f*(1+d)*h*t + rng.uniform(0,6.28))
    return (s*env(n,a,r)*amp/6).astype(np.float32)

def score(dur):
    # D minor -> Bb -> F -> C (i - VI - III - VII), slow 4s chords, swells for the emotional 2nd half
    hz = lambda m: 440*2**((m-69)/12)
    chords = [[50,57,62,65],[46,53,58,62],[53,57,60,65],[48,55,60,64]]
    out = np.zeros(int((dur+6)*SR), np.float32); cl = 4.0; i = 0; t = 0.0
    while t < dur+2:
        c = chords[i % 4]; st = int(t*SR)
        for m in c:
            nt = note(hz(m), cl+2.0, 0.22, a=1.2, r=2.2); out[st:st+len(nt)] += nt[:len(out)-st]
        b = note(hz(c[0]-12), cl+1.5, 0.30, a=0.6, r=1.8, det=0.0); out[st:st+len(b)] += b[:len(out)-st]
        # soft 'piano' arpeggio pluck in second half
        if t > 36:
            for k, m in enumerate(c[1:]+[c[1]+12]):
                ps = st + int(k*cl/4*SR); n = int(1.6*SR); tt = np.arange(n)/SR
                p = np.sin(2*np.pi*hz(m+12)*tt)*np.exp(-tt*3.2)*0.10
                out[ps:ps+n] += p[:len(out)-ps].astype(np.float32)
        i += 1; t += cl
    out = lp(out, 2600)
    out = reverb(out, 4.0, 0.5)
    return out[:int(dur*SR)]

def whoosh(d=0.7, up=True):
    n = int(d*SR); x = rng.standard_normal(n).astype(np.float32)
    from scipy.signal import butter, sosfilt
    t = np.linspace(0,1,n); y = np.zeros(n, np.float32)
    for k in range(8):                              # sweep band-pass in blocks
        a, b = k*n//8, (k+1)*n//8; f = 300*(2**(k*0.55)) if up else 300*(2**((7-k)*0.55))
        sos = butter(2, [f*0.6, min(f*1.6, 20000)], 'bandpass', fs=SR, output='sos')
        y[a:b] = sosfilt(sos, x[a:b])
    e = np.sin(np.pi*t)**2
    return (y*e*0.9).astype(np.float32)

def impact(d=2.2):
    n = int(d*SR); t = np.arange(n)/SR
    f = 55*np.exp(-t*1.5)+30
    boom = np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*2.2)
    hit = lp(rng.standard_normal(n).astype(np.float32), 1200)*np.exp(-t*14)*2
    return reverb((boom*0.9+hit).astype(np.float32), 2.5, 0.35)

def riser(d=2.0):
    n = int(d*SR); t = np.arange(n)/SR
    x = rng.standard_normal(n).astype(np.float32)
    from scipy.signal import butter, sosfilt
    y = np.zeros(n, np.float32)
    for k in range(16):
        a, b = k*n//16, (k+1)*n//16; f = 200*2**(k*0.35)
        y[a:b] = sosfilt(butter(2, [f, f*2.2], 'bandpass', fs=SR, output='sos'), x[a:b])
    tone = np.sin(2*np.pi*np.cumsum(220+660*(t/d)**2)/SR)*0.15
    return ((y*0.8+tone)*(t/d)**2).astype(np.float32)

def pop():
    n = int(0.12*SR); t = np.arange(n)/SR
    return (np.sin(2*np.pi*(900-3000*t)*t)*np.exp(-t*45)*0.6).astype(np.float32)

def shimmer(d=2.5):
    n = int(d*SR); t = np.arange(n)/SR; s = np.zeros(n, np.float32)
    for f in (1760, 2217, 2637, 3520, 4434):
        s += np.sin(2*np.pi*f*t + rng.uniform(0,6))*np.exp(-t*1.6)*(0.5+0.5*np.sin(2*np.pi*rng.uniform(3,7)*t))
    return reverb((s*0.08*env(n,0.15,0.5)).astype(np.float32), 3, 0.6)

def stereo(m, pan=0.0):
    return np.stack([m*(1-max(pan,0)), m*(1+min(pan,0))], 1)

if __name__ == "__main__":
    voice_path, cues_path, total, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
    v = np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",voice_path,"-f","f32le","-ac","2","-ar",str(SR),"-"],
                      capture_output=True).stdout, np.float32).reshape(-1,2)
    N = int(total*SR); voice = np.zeros((N,2), np.float32); voice[:len(v)] = v[:N]
    # --- music, ducked by voice envelope (sidechain)
    mus = score(total); mus = stereo(mus)
    mus[:, 1] = np.roll(mus[:, 1], int(0.011*SR))            # widen
    venv = np.abs(voice).mean(1); venv = lp(lp(venv, 4), 4)
    duck = 1.0 - 0.62*np.clip(venv/0.03, 0, 1)
    mfade = env(N, 1.2, 2.5)
    mus = mus/np.abs(mus).max()*0.30*(duck*mfade)[:,None]
    # --- sfx from cue sheet
    fx = np.zeros((N,2), np.float32)
    lib = {"whoosh": lambda: whoosh(0.6), "whoosh_dn": lambda: whoosh(0.6, False), "impact": impact,
           "riser": riser, "pop": pop, "shimmer": shimmer}
    gains = {"whoosh":0.30,"whoosh_dn":0.25,"impact":0.55,"riser":0.22,"pop":0.20,"shimmer":0.5}
    for c in json.load(open(cues_path)):
        s = lib[c["fx"]](); g = gains[c["fx"]]*c.get("gain",1.0)
        st = int(c["t"]*SR) - (len(s) if c["fx"]=="riser" else 0)
        if c["fx"].startswith("whoosh"): st -= len(s)//2
        st = max(st, 0); e = min(st+len(s), N)
        fx[st:e] += stereo(s[:e-st]*g, c.get("pan",0.0))
    mix = voice*1.0 + mus + fx
    mix.astype(np.float32).tofile(out+".f32")
    subprocess.run(["ffmpeg","-v","error","-y","-f","f32le","-ar",str(SR),"-ac","2","-i",out+".f32",
                    "-af","loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.89",
                    "-ar",str(SR),out], check=True)
    print("mixed", out)
