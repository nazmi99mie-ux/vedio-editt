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

GAP_KEEP = 0.28   # natural pause kept as-is up to this
PRE, POST = 0.07, 0.12

# --- energy-based refinement of word boundaries (removes silence hidden inside long words)
_sr, _a = wavfile.read(f"{S}/work/a16.wav")
_a = _a.astype(np.float32) / 32768
HOP = 160  # 10 ms
_rms = np.sqrt(np.convolve(_a ** 2, np.ones(320) / 320, mode="same")[::HOP] + 1e-12)
_db = 20 * np.log10(_rms)


def refine(s, e):
    i0, i1 = int(s * 100), int(e * 100) + 1
    seg = _db[i0:i1]
    if len(seg) < 3:
        return s, e
    floor = np.percentile(_db[max(0, i0 - 3000):i1 + 3000], 15)
    act = np.where(seg > max(floor + 12, seg.max() - 30))[0]
    if len(act) == 0:
        return s, e
    ns, ne = s + act[0] / 100, s + (act[-1] + 1) / 100
    # only tighten words that obviously contain silence
    if (e - s) - (ne - ns) > 0.25:
        return max(s, ns - 0.03), min(e, ne + 0.05)
    return s, e


for sh in sc["shots"]:
    for w in sh["words"]:
        w[0], w[1] = refine(w[0], w[1])

pieces, words_out, shots_out = [], [], []
t = 0.0
for si, sh in enumerate(sc["shots"]):
    ws = sh["words"]
    groups = []
    cur = None
    for w in ws:
        s, e, txt, em = w[0], w[1], w[2], (w[3] if len(w) > 3 else 0)
        force = txt.startswith("|")
        txt = txt.lstrip("|")
        if cur is None or force or s - cur["last_e"] > GAP_KEEP:
            cur = {"a": s - PRE, "last_e": e, "w": []}
            groups.append(cur)
        cur["last_e"] = e
        cur["w"].append((s, e, txt, em))
    shot_start = t
    for g in groups:
        a = max(0.0, g["a"])
        b = g["last_e"] + POST
        # avoid overlapping the previous piece in source when consecutive
        if pieces and pieces[-1]["shot"] == si and a < pieces[-1]["b"]:
            a = pieces[-1]["b"]
        b = a + round((b - a) * 30) / 30.0   # frame-exact durations keep A/V in sync
        off = t - a
        for (s, e, txt, em) in g["w"]:
            if txt:
                words_out.append({"t0": round(s + off, 3), "t1": round(e + off, 3), "w": txt, "emph": em, "shot": si})
        pieces.append({"a": round(a, 3), "b": round(b, 3), "t": round(t, 3), "shot": si})
        t += b - a
    shot = {k: v for k, v in sh.items() if k != "words"}
    shot.update({"t0": round(shot_start, 3), "t1": round(t, 3)})
    shots_out.append(shot)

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
