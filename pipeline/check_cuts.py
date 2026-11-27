import json, numpy as np
from scipy.io import wavfile
sr,a=wavfile.read('work/a16.wav'); a=a.astype(np.float32)/32768
rms=np.sqrt(np.convolve(a**2,np.ones(320)/320,mode='same')[::160]+1e-12); db=20*np.log10(rms)
tl=json.load(open('work/timeline.json'))
allw=[]
for f in ['large.jsonl','large2.jsonl','large3.jsonl']:
    for l in open('work/'+f):
        d=json.loads(l); allw+=[(w[0],w[1],w[2].strip()) for w in d['w']]
allw.sort()
words=tl['words']; P=tl['pieces']
for i,p in enumerate(P):
    fl=np.percentile(db[max(0,int(p['b']*100)-3000):int(p['b']*100)+3000],10)
    end_db=db[int(p['b']*100)-3:int(p['b']*100)].max()
    st_db=db[int(p['a']*100):int(p['a']*100)+3].max()
    contig_next = i+1<len(P) and abs(P[i+1]['a']-p['b'])<0.02
    contig_prev = i>0 and abs(P[i-1]['b']-p['a'])<0.02
    pw=[w for w in words if p['t']-0.01<=w['t0']<p['t']+p['b']-p['a']]
    nxt=[w[2] for w in allw if p['b']-0.05<=w[0]<p['b']+2.0][:3]
    f1='  <-- END CUT IN SPEECH' if end_db>fl+12 and not contig_next else ''
    f2='  <-- START IN SPEECH' if st_db>fl+12 and not contig_prev else ''
    print(f"#{i:2d} s{p['shot']:2d} {p['a']:.2f}-{p['b']:.2f} st{st_db-fl:+5.1f} en{end_db-fl:+5.1f} | ...{' '.join(w['w'] for w in pw[-4:])} || {' '.join(nxt)}{f1}{f2}")
