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

def piano(f, dur, vel=0.5):
    n = int(dur * SR); t = np.arange(n) / SR; s = np.zeros(n, np.float32)
    B = 0.0004                                              # string inharmonicity
    for h in range(1, 9):
        fh = f * h * np.sqrt(1 + B * h * h)
        if fh > 12000: break
        dec = np.exp(-t * (0.9 + 0.55 * h) * (f / 440) ** 0.3)
        s += (vel ** (1 + h * 0.15)) / h ** 1.1 * np.sin(2 * np.pi * fh * t + rng.uniform(0, 6.28)) * dec
    s *= np.minimum(1, t / 0.004)                            # hammer attack
    s[-int(0.08 * SR):] *= np.linspace(1, 0, int(0.08 * SR))
    return s.astype(np.float32)

def strings(f, dur, amp=1.0):
    n = int(dur * SR); t = np.arange(n) / SR; s = np.zeros(n, np.float32)
    for k, det in enumerate((-0.006, -0.002, 0.003, 0.007)):
        vib = 1 + 0.003 * np.sin(2 * np.pi * (4.8 + k * 0.3) * t + k)
        ph = 2 * np.pi * np.cumsum(f * (1 + det) * vib) / SR
        for h in range(1, 7):
            s += np.sin(h * ph + k) / h * (0.8 ** h)
    return (lp(s, 2200) * env(n, 1.6, 1.8) * amp / 8).astype(np.float32)

def score(dur):
    """Sad instrumental: piano + strings, A minor, ~66 bpm."""
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    beat = 60 / 66; bar = beat * 4
    # Am  F  C  G | Am  Dm  F  E
    prog = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62],
            [57, 60, 64], [50, 53, 57], [53, 57, 60], [52, 56, 59]]
    # sad melody (midi, beat offset, length in beats) per bar, 8-bar phrase
    mel = [[(76, 0, 1.5), (74, 1.5, .5), (72, 2, 2)], [(72, 0, 1), (71, 1, 1), (69, 2, 2)],
           [(67, 0, 1.5), (69, 1.5, .5), (72, 2, 2)], [(71, 0, 3), (67, 3, 1)],
           [(76, 0, 1.5), (77, 1.5, .5), (76, 2, 2)], [(74, 0, 1), (72, 1, 1), (74, 2, 2)],
           [(72, 0, 1.5), (71, 1.5, .5), (69, 2, 2)], [(68, 0, 2), (71, 2, 2)]]
    N = int((dur + 8) * SR); pno = np.zeros(N, np.float32); strg = np.zeros(N, np.float32)
    def add(buf, x, st):
        e = min(st + len(x), N); buf[st:e] += x[:e - st]
    t = 0.0; b = 0
    while t < dur + 1:
        c = prog[b % 8]; st = int(t * SR)
        # left hand: bass + broken-chord arpeggio in 8ths
        add(pno, piano(hz(c[0] - 12), bar + 1.5, 0.55) * 0.55, st)
        arp = [c[0], c[1], c[2], c[1] + 12, c[2], c[1], c[2], c[1]]
        for k, m in enumerate(arp):
            add(pno, piano(hz(m), beat * 2.5, 0.35) * 0.45, st + int(k * beat / 2 * SR))
        # right hand melody from 2nd pass on (after the hook), sparse in first pass
        if t > bar * 2:
            for m, off, ln in mel[b % 8]:
                add(pno, piano(hz(m), ln * beat + 1.2, 0.6) * 0.75, st + int(off * beat * SR))
        # strings swell in from ~ "Bayangkan" (emotional 2nd half), soft pad before
        samp = 0.35 if t < 36 else 0.8
        for m in c:
            add(strg, strings(hz(m), bar + 1.2, samp), st)
        add(strg, strings(hz(c[0] - 12), bar + 1.2, samp * 0.45), st)
        t += bar; b += 1
    out = pno * 0.8 + strg * 0.9
    from scipy.signal import butter, sosfilt
    out = sosfilt(butter(2, 90, 'high', fs=SR, output='sos'), out).astype(np.float32)
    out = reverb(out, 3.2, 0.42)
    return out[:int(dur * SR)]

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
    duck = 1.0 - 0.55*np.clip(venv/0.03, 0, 1)
    mfade = env(N, 1.2, 2.5)
    mus = mus/np.abs(mus).max()*0.36*(duck*mfade)[:,None]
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
