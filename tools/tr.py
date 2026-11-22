import sys
from faster_whisper import WhisperModel
m=WhisperModel(sys.argv[2],device="cpu",compute_type="int8")
segs,info=m.transcribe(__import__("numpy").frombuffer(open(sys.argv[1],"rb").read()[44:],dtype="int16").astype("float32")/32768,language="ms",word_timestamps=True,vad_filter=False,beam_size=5)
print(info.language,info.language_probability)
for s in segs:
    print(f"[{s.start:.2f}-{s.end:.2f}] {s.text}")
    print("   ", " ".join(f"{w.word.strip()}@{w.start+9.1:.2f}-{w.end+9.1:.2f}" for w in s.words))
