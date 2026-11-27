import sys, json
from faster_whisper import WhisperModel
model_name, wav, out = sys.argv[1], sys.argv[2], sys.argv[3]
import numpy as np, wave
w_=wave.open(wav); audio=np.frombuffer(w_.readframes(w_.getnframes()),np.int16).astype(np.float32)/32768
off=float(sys.argv[4]) if len(sys.argv)>4 else 0.0
m = WhisperModel(model_name, device="cpu", compute_type="int8", cpu_threads=4)
segs, info = m.transcribe(audio, language="ms", word_timestamps=True, vad_filter=True, beam_size=1 if model_name=="small" else 5)
res=[]
with open(out,"w") as f:
    for s in segs:
        d={"s":s.start+off,"e":s.end+off,"t":s.text,"w":[(w.start+off,w.end+off,w.word,w.probability) for w in s.words]}
        f.write(json.dumps(d, ensure_ascii=False)+"\n"); f.flush()
