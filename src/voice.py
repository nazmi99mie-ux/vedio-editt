"""Cut the voice track according to the EDL with short crossfades, then clean it up."""
import json, subprocess, sys
import numpy as np
SR=48000
src, edl, out = sys.argv[1:4]
a=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",src,"-vn","-f","f32le","-ac","2","-ar",str(SR),"-"],
                               capture_output=True).stdout,np.float32).reshape(-1,2)
segs=json.load(open(edl))["segments"]
XF=int(0.012*SR)
res=np.zeros((0,2),np.float32)
for s in segs:
    c=a[int(s["src_s"]*SR):int(s["src_e"]*SR)].copy()
    if len(res)>=XF and len(c)>=XF:
        r=np.linspace(0,1,XF,dtype=np.float32)[:,None]
        res[-XF:]=res[-XF:]*(1-r)+c[:XF]*r
        c=c[XF:]
    res=np.concatenate([res,c])
fo=int(0.25*SR); res[-fo:]*=np.linspace(1,0,fo,dtype=np.float32)[:,None]
raw=out.replace(".wav","_raw.f32")
res.tofile(raw)
# cleanup: highpass, gentle denoise, presence EQ, compression
af=("highpass=f=75,afftdn=nr=10:nf=-42,equalizer=f=200:t=q:w=1:g=-1.5,equalizer=f=3200:t=q:w=1.2:g=2.5,"
    "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2")
subprocess.run(["ffmpeg","-v","error","-y","-f","f32le","-ar",str(SR),"-ac","2","-i",raw,"-af",af,out],check=True)
print("voice", len(res)/SR)
