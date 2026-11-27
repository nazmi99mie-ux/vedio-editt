import sys, json, wave, numpy as np
from faster_whisper import WhisperModel
wav, out = sys.argv[1], sys.argv[2]
ranges = [tuple(map(float, r.split("-"))) for r in sys.argv[3].split(",")]
w_ = wave.open(wav); sr = w_.getframerate()
audio = np.frombuffer(w_.readframes(w_.getnframes()), np.int16).astype(np.float32) / 32768
m = WhisperModel("large-v3", device="cpu", compute_type="int8", cpu_threads=4)
prompt = "Ceramah agama dalam loghat Kelantan. Alhamdulillah, Rasulullah sallallahu alaihi wasallam, Imam Syafie, timbangan, pandangan orang, Zulkarnain, hadha min fadhli rabbi."
with open(out, "a") as f:
    for a, b in ranges:
        segs, _ = m.transcribe(audio[int(a*sr):int(b*sr)], language="ms", word_timestamps=True, vad_filter=True, beam_size=5, condition_on_previous_text=False)
        for s in segs:
            d = {"s": s.start+a, "e": s.end+a, "t": s.text, "w": [(round(w.start+a,3), round(w.end+a,3), w.word, round(w.probability,2)) for w in s.words]}
            f.write(json.dumps(d, ensure_ascii=False) + "\n"); f.flush()
        print("range done", a, b, flush=True)
