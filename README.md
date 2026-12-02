# vedio-editt

Pipeline suntingan video dakwah sinematik 9:16 (1080x1920, 30fps).

| Langkah | Skrip |
|---|---|
| 1. Transkripsi (faster-whisper large-v3, cap masa perkataan) | `src/transcribe.py` |
| 2. Senarai potongan (buang ulangan + mampatkan senyap) | `src/edl.py` |
| 3. Potong & bersihkan suara | `src/voice.py` |
| 4. Jana imej AI (SDXL-Turbo, CPU) | `src/gen_images.py` |
| 5. Muzik latar + SFX + mix (ducking, -14 LUFS) | `src/audio_fx.py` + `src/sfx_cues.json` |
| 6. Render (Ken Burns, transisi, grading, subtitle perkataan demi perkataan, grafik) | `src/render.py` |

Semua laluan kerja menggunakan pemboleh ubah `SCR` (folder kerja yang mengandungi `src/src.mp4`, `ai/`, `fonts/`, `tr2.json`).
