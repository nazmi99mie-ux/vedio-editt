import json, sys, numpy as np
from scipy.io import wavfile
sr,a=wavfile.read('work/a16.wav'); a=a.astype(np.float32)/32768
rms=np.sqrt(np.convolve(a**2,np.ones(320)/320,mode='same')[::160]+1e-12); db=20*np.log10(rms)
allw=[]
for f in ['large.jsonl','large2.jsonl','large3.jsonl','full_small.jsonl']:
    for l in open('work/'+f):
        d=json.loads(l); allw+=[(w[0],w[1],w[2].strip(),f[:6]) for w in d['w']]
allw.sort()
def pauses(t0, t1, minlen=0.25):
    fl=np.percentile(db[int(t0*100)-3000:int(t1*100)+3000],10)+8
    q=db[int(t0*100):int(t1*100)]<fl
    out=[];run=0
    for j,v in enumerate(q):
        if v: run+=1
        else:
            if run>=minlen*100: out.append((t0+(j-run)/100,t0+j/100))
            run=0
    if run>=minlen*100: out.append((t0+(len(q)-run)/100,t1))
    return out
for arg in sys.argv[1:]:
    t=float(arg)
    ps=pauses(t-0.3,t+8)
    print(f"== after {t}: pauses", [(round(x,2),round(y,2)) for x,y in ps[:4]])
    if ps:
        end=ps[0][0]
        print("   words to first pause:", " ".join(f"{w[2]}({w[0]:.2f},{w[3]})" for w in allw if t-0.1<=w[0]<end+0.1 and w[3]!='full_s'))
