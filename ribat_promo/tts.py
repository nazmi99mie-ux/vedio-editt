"""Jana suara latar Bahasa Melayu dengan facebook/mms-tts-zlm.
Guna: python3 tts.py voiceover.json OUT_DIR MODEL_DIR [speaking_rate]"""
import sys, json, torch, soundfile as sf
from transformers import VitsModel, AutoTokenizer

lines, out, model_dir = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
rate = float(sys.argv[4]) if len(sys.argv) > 4 else 1.05
tok = AutoTokenizer.from_pretrained(model_dir)
model = VitsModel.from_pretrained(model_dir)
model.config.speaking_rate, model.config.noise_scale = rate, 0.6
for i, ln in enumerate(lines):
    torch.manual_seed(ln["seed"])
    with torch.no_grad():
        wav = model(**tok(ln["text"].lower(), return_tensors="pt")).waveform[0].numpy()
    sf.write(f"{out}/line{i:02d}.wav", wav, model.config.sampling_rate)
    print(i, round(len(wav) / model.config.sampling_rate, 2), ln["text"])
