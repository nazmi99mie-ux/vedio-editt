"""Per-frame horizontal speaker position for edit.mp4 (smoothed, held steady within each cut)."""
import sys, json, subprocess, numpy as np, cv2
S = sys.argv[1]
TL = json.load(open(f"{S}/work/timeline.json"))
NF = int(round(TL["total"] * 30))
w, h = 768, 432
p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", f"{S}/work/edit.mp4", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
fr = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
pr = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_profileface.xml")
xs = np.full(NF, np.nan)
for i in range(NF):
    buf = p.stdout.read(w * h)
    if len(buf) < w * h:
        break
    if i % 3:
        continue
    g = np.frombuffer(buf, np.uint8).reshape(h, w)
    g = cv2.equalizeHist(g)
    cands = []
    for det, flip in ((fr, False), (pr, False), (pr, True)):
        im = cv2.flip(g, 1) if flip else g
        for (x, y, fw, fh) in det.detectMultiScale(im, 1.1, 5, minSize=(50, 50)):
            if flip:
                x = w - x - fw
            if y < h * 0.6:
                cands.append((fw * fh, x + fw / 2))
    if cands:
        xs[i] = max(cands)[1] / w
idx = np.arange(NF)
ok = ~np.isnan(xs)
print("detections", ok.sum(), "of", NF // 3)
xs = np.where((xs < 0.36) | (xs > 0.68), np.nan, xs)
ok = ~np.isnan(xs)
if ok.sum() == 0:
    xs[:] = 0.55
else:
    xs = np.interp(idx, idx[ok], xs[ok])
# hold one stable position per piece (median), avoids wobble; jump cuts reframe naturally
out = xs.copy()
for pc in TL["pieces"]:
    a, b = int(round(pc["t"] * 30)), int(round((pc["t"] + pc["b"] - pc["a"]) * 30))
    if b > a:
        out[a:b] = np.median(xs[a:b])
json.dump([round(float(v), 4) for v in out], open(f"{S}/work/track.json", "w"))
print("track ok", float(np.min(out)), float(np.max(out)))
