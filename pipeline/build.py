"""Turn script.json (shots with kept words) into a timeline + edited audio/video intermediates.

script.json:
{"shots":[{"mode":"speaker|broll|split","vis":"name"|null,"zoom":1.0,
           "card":{"text":..,"sub":..,"at":sec_from_shot_start,"dur":sec}|null,
           "sfx":[["whoosh",offset_sec]...],
           "words":[[src_s,src_e,"Text",emph], ...]}]}
A word whose text starts with "|" forces a cut before it.
"""
import json, sys, subprocess, numpy as np
from scipy.io import wavfile

S = sys.argv[1]
src = f"{S}/src/in.mp4"
sc = json.load(open(f"{S}/work/script.json"))

GAP_KEEP = 0.55   # natural pauses up to this are kept untouched
PRE = 0.10        # lead-in before the first word of a piece
MAX_TAIL = 0.60   # how far past the last word's timestamp we may extend to let the sentence finish

_sr, _a = wavfile.read(f"{S}/work/a16.wav")
_a = _a.astype(np.float32) / 32768
_rms = np.sqrt(np.convolve(_a ** 2, np.ones(320) / 320, mode="same")[::160] + 1e-12)
_db = 20 * np.log10(_rms)   # 10 ms frames


def floor_at(t):
    i = int(t * 100)
    return np.percentile(_db[max(0, i - 3000):i + 3000], 10)


def tail_end(e, limit):
    """Extend past word end until the voice has actually decayed (sustained 80 ms below floor+9 dB)."""
    fl = floor_at(e) + 9
    i = int(e * 100)
    stop = min(int(limit * 100), i + int(MAX_TAIL * 100))
    run = 0
    for j in range(i, stop):
        if _db[j] < fl:
            run += 1
            if run >= 8:
                return min(limit, (j - 8) / 100 + 0.12)
        else:
            run = 0
    return min(limit, stop / 100 + 0.04)


def head_start(s, limit):
    """Move start back to the real onset (max 0.3 s), never before `limit`."""
    fl = floor_at(s) + 9
    i = int(s * 100)
    j = i
    while j > max(int(limit * 100), i - 30) and _db[j - 1] > fl:
        j -= 1
    return max(limit, j / 100 - PRE)


def squeeze_long(w):
    """Words whose timestamp spans a long silence: trim the silent side."""
    s, e = w[0], w[1]
    if e - s < 1.0:
        return
    seg = _db[int(s * 100):int(e * 100)]
    act = np.where(seg > floor_at(s) + 12)[0]
    if len(act) == 0:
        return
    ns, ne = s + act[0] / 100, s + (act[-1] + 1) / 100
    if ns - s > 0.4:
        w[0] = ns - 0.08
    if e - ne > 0.4:
        w[1] = ne + 0.15


# every word timestamp we know of in the source (never run a tail into the next spoken word,
# never start a piece inside the previous spoken word)
_spans = []
for f in ("large.jsonl", "large2.jsonl", "large3.jsonl", "full_small.jsonl"):
    try:
        for l in open(f"{S}/work/{f}"):
            for w in json.loads(l)["w"]:
                txt = w[2].strip().lower()
                if "terima kasih" in txt or "menonton" in txt:
                    continue
                _spans.append((w[0], w[1]))
    except FileNotFoundError:
        pass
_starts = np.array(sorted(x[0] for x in _spans))


def next_spoken_after(e):
    k = np.searchsorted(_starts, e - 0.03)
    return _starts[k] if k < len(_starts) else e + 5


def prev_spoken_end(s):
    ends = [e for (st, e) in _spans if st < s - 0.12 and e <= s + 0.05]
    return max(ends) if ends else 0.0


for sh in sc["shots"]:
    for w in sh["words"]:
        squeeze_long(w)

def first_pause(t0, t1, minlen=0.22):
    """First stretch of real silence (>= minlen) starting in [t0, t1]; returns (start, end) or None."""
    fl = floor_at(t0) + 8
    i0, i1 = int(t0 * 100), int(t1 * 100) + int(minlen * 100) + 300
    run = 0
    for j in range(i0, i1):
        if _db[j] < fl:
            run += 1
        else:
            if run >= minlen * 100 and (j - run) / 100 <= t1:
                return ((j - run) / 100, j / 100)
            run = 0
    return None


# ---- phase 1: groups with source in/out points
G = []
for si, sh in enumerate(sc["shots"]):
    cur = None
    for w in sh["words"]:
        s_, e_, txt, em = w[0], w[1], w[2], (w[3] if len(w) > 3 else 0)
        force = txt.startswith("|")
        txt = txt.lstrip("|")
        if cur is None or force or s_ - cur["last_e"] > GAP_KEEP:
            cur = {"shot": si, "first_s": s_, "last_e": e_, "w": []}
            G.append(cur)
        cur["last_e"] = max(cur["last_e"], e_)
        cur["w"].append((s_, e_, txt, em))

warn = []
for gi, g in enumerate(G):
    nxt_g = G[gi + 1] if gi + 1 < len(G) else None
    # ---- OUT point: inside the first real pause after the last word
    p_ = first_pause(g["last_e"] - 0.15, g["last_e"] + 0.7)
    if nxt_g and 0 <= nxt_g["first_s"] - g["last_e"] < 0.9 and (p_ is None or p_[0] > nxt_g["first_s"]):
        b = None  # contiguous with the next group in the source: joined below
    elif p_:
        b = p_[0] + min(0.2, 0.5 * (p_[1] - p_[0]))
    else:
        nxt = next_spoken_after(g["last_e"])
        b = g["last_e"] + max(0.02, min(0.12, nxt - g["last_e"] - 0.03))
        warn.append(f"no pause after '{g['w'][-1][2]}' @ {g['last_e']:.2f} (shot {g['shot']})")
    g["b"] = b
    # ---- IN point
    lim = max(prev_spoken_end(g["first_s"]) + 0.02, g["first_s"] - 0.6)
    pp = None
    for st in np.arange(g["first_s"] - 0.05, g["first_s"] - 0.9, -0.01):
        if _db[int(st * 100)] < floor_at(st) + 8:
            pp = st
            break
    g["a"] = max(lim, (pp - 0.08) if pp is not None else g["first_s"] - PRE)
    g["a"] = min(g["a"], g["first_s"] - 0.02)

# join contiguous groups exactly (same audio continues across a visual change or a kept pause)
for gi, g in enumerate(G):
    if g["b"] is None:
        nx = G[gi + 1]
        cut = max(g["last_e"] + 0.02, nx["first_s"] - 0.04)
        g["b"] = cut
        nx["a"] = cut
        nx["joined"] = True
    if gi > 0 and g["a"] < G[gi - 1]["b"] and g["a"] > G[gi - 1]["a"]:
        g["a"] = G[gi - 1]["b"]

# ---- phase 2: emit pieces on the output timeline
pieces, words_out, shots_out = [], [], []
t = 0.0
shot_t0 = {}
for g in G:
    si = g["shot"]
    shot_t0.setdefault(si, t)
    a_ = pieces[-1]["b"] if (g.get("joined") and pieces) else g["a"]
    b_ = a_ + round((g["b"] - a_) * 30) / 30.0   # frame-exact durations keep A/V in sync
    off = t - a_
    for (s_, e_, txt, em) in g["w"]:
        if txt:
            words_out.append({"t0": round(s_ + off, 3), "t1": round(min(e_, b_) + off, 3), "w": txt, "emph": em, "shot": si})
    pieces.append({"a": round(a_, 3), "b": round(b_, 3), "t": round(t, 3), "shot": si})
    t += b_ - a_
for si, sh in enumerate(sc["shots"]):
    shot = {k: v for k, v in sh.items() if k != "words"}
    t0_ = shot_t0[si]
    t1_ = shot_t0.get(si + 1, t)
    shot.update({"t0": round(t0_, 3), "t1": round(t1_, 3)})
    shots_out.append(shot)
for w_ in warn:
    print("WARN", w_)

total = t
json.dump({"pieces": pieces, "words": words_out, "shots": shots_out, "total": total},
          open(f"{S}/work/timeline.json", "w"), ensure_ascii=False, indent=1)
print(f"total {total:.2f}s  pieces {len(pieces)}  words {len(words_out)}")

# ---- edited video (source res, 30 fps): each piece extracted separately, exact frame counts
import os
os.makedirs(f"{S}/work/pcs", exist_ok=True)
lst = []
for i, p in enumerate(pieces):
    nfr = int(round((p["b"] - p["a"]) * 30))
    fn = f"{S}/work/pcs/p{i:03d}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0, p['a'] - 1):.3f}", "-i", src, "-ss", f"{p['a'] - max(0, p['a'] - 1):.3f}",
                    "-an", "-vf", "fps=30,tpad=stop_mode=clone:stop_duration=1", "-frames:v", str(nfr),
                    "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-g", "30", fn], check=True)
    lst.append(f"file '{fn}'")
open(f"{S}/work/pcs/list.txt", "w").write("\n".join(lst))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{S}/work/pcs/list.txt",
                "-c", "copy", f"{S}/work/edit.mp4"], check=True)

sr, a = wavfile.read(f"{S}/work/a48.wav")
a = a.astype(np.float32) / 32768
out = []
for p in pieces:
    n = int(round((p["b"] - p["a"]) * sr))
    i0 = int(round(p["a"] * sr))
    seg = a[i0:i0 + n].copy()
    f = int(0.012 * sr)
    if len(seg) > 2 * f:
        seg[:f] *= np.linspace(0, 1, f)
        seg[-f:] *= np.linspace(1, 0, f)
    # exact length to match the timeline
    seg = np.pad(seg, (0, max(0, n - len(seg))))[:n]
    out.append(seg)
o = np.concatenate(out)
wavfile.write(f"{S}/work/voice_raw.wav", sr, (np.clip(o, -1, 1) * 32767).astype(np.int16))
print("built")
