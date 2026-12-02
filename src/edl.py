"""Build the audio edit decision list: keep ranges minus compressed silences."""
import json, subprocess, sys
import numpy as np

KEEP = [(0.0, 41.47), (49.95, 85.62), (86.32, 87.36)]   # drop "Kami ingin mengajak..." block (CTA repeats it) + dead air before thanks
MAX_GAP = 0.14       # silences longer than this are squeezed down to this
SENT_GAP = 0.22      # gap kept between sentences

def silences(wav):
    a = np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",wav,"-f","f32le","-ac","1","-ar","16000","-"],
                                     capture_output=True).stdout, np.float32)
    hop = 160; n = len(a)//hop
    db = 20*np.log10(np.sqrt((a[:n*hop].reshape(n,hop)**2).mean(1)+1e-12))
    thr = np.percentile(db,10)+8
    low = db < thr; runs=[]; i=0
    while i < n:
        if low[i]:
            j=i
            while j<n and low[j]: j+=1
            if (j-i)*0.01 >= 0.15: runs.append((i*0.01, j*0.01))
            i=j
        else: i+=1
    return runs

def build(wav, words):
    sent_ends = {round(w['e'],2) for w in words if w['w'].strip()[-1:] in '.?,'}
    segs=[]
    for ks,ke in KEEP:
        cur=ks
        for s,e in silences(wav):
            s2,e2=max(s,ks),min(e,ke)
            if e2-s2 <= MAX_GAP: continue
            near_sent = any(abs(x-s2)<0.35 for x in sent_ends)
            keep = SENT_GAP if near_sent else MAX_GAP
            if e2-s2 <= keep: continue
            # keep half of 'keep' on each side of the silence
            a=s2+keep/2; b=e2-keep/2
            if s2<=ks+0.01: a=ks; b=e2-0.06   # leading silence of a range
            if e2>=ke-0.01: a=s2+0.08; b=ke   # trailing
            if a>cur: segs.append((cur,a))
            cur=max(cur,b)
        if cur<ke: segs.append((cur,ke))
    return segs

if __name__=="__main__":
    tr=json.load(open(sys.argv[2])); words=[w for s in tr for w in s['words']]
    segs=build(sys.argv[1], words)
    # map words onto output timeline
    out=[]; t=0; mapped=[]
    for s,e in segs:
        out.append({"src_s":s,"src_e":e,"out_s":t}); t+=e-s
    def m(x):
        for o in out:
            if o["src_s"]-0.02<=x<=o["src_e"]+0.02: return o["out_s"]+min(max(x-o["src_s"],0),o["src_e"]-o["src_s"])
        return None
    for w in words:
        a,b=m(w['s']),m(w['e'])
        if a is None and b is None: continue
        a = a if a is not None else b; b = b if b is not None else a
        mapped.append({"w":w['w'].strip(),"s":a,"e":max(b,a+0.08),"src":w['s']})
    json.dump({"segments":out,"duration":t,"words":mapped},open(sys.argv[3],"w"),indent=1,ensure_ascii=False)
    print("segments",len(out),"duration %.2f"%t)
