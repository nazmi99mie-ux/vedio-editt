# Pipeline video dakwah sinematik (9:16, 1080x1920)

Skrip yang digunakan untuk menukar ceramah penuh (1 jam, 768x432) kepada video pendek dakwah.

| Langkah | Skrip | Fungsi |
|---|---|---|
| 1 | `tx.py` | Transkripsi pantas seluruh ceramah (faster-whisper `small`) untuk mencari isi menarik |
| 2 | `tx_ranges.py` | Transkripsi tepat (faster-whisper `large-v3`, VAD) bagi bahagian terpilih, dengan masa setiap perkataan |
| 3 | `plan_alhamdulillah.py` | Jalan cerita: syot, julat masa sumber, teks subtitle yang dibetulkan, perkataan penting (`*` / `**`), visual, kad tajuk, SFX |
| 4 | `make_script.py` + `wordtool.py` | Padankan teks yang dibetulkan dengan masa perkataan → `script.json` |
| 5 | `build.py` | Buang senyap/pengulangan. Setiap potongan hujung diletakkan **di dalam jeda senyap sebenar** (dikesan daripada tenaga audio), jadi ayat tidak terpotong sebelum penceramah habis bercakap. Syot yang bersambung dalam sumber dicantum tepat tanpa tindih. Hasilkan `edit.mp4` + `voice_raw.wav` |
| 5b | `check_cuts.py`, `pauses.py` | Semak setiap titik potong (tahap suara pada titik potong) dan cari jeda sebenar selepas sesuatu masa |
| 6 | `track.py` | Jejak wajah penceramah (Haar cascade) untuk framing 9:16 |
| 7 | `gen_visuals.py`, `gen_audio.py`, `gen_music_islami.py` | Jana ilustrasi sinematik, SFX, dan muzik latar sedih gaya nasyid (vokal bersenandung, maqam Hijaz, tanpa alat muzik) |
| 8 | `render.py` | Komposit: framing penceramah + latar kabur, B-roll Ken Burns + partikel, mod split, subtitle perkataan demi perkataan dengan highlight, kad tajuk Arab/Melayu, transisi flash/zoom/dip, light leak, grain, vignette, bar progres |
| 9 | `mix.py` | Buang noise (noisereduce + afftdn), EQ, kompresor, de-esser, loudnorm −15 LUFS, muzik dengan ducking automatik, SFX |

Contoh larian (S = folder kerja yang mengandungi `src/in.mp4`):

```bash
python3 make_script.py $S plan_alhamdulillah.py
python3 build.py $S && python3 track.py $S && python3 mix.py $S
python3 render.py $S 0 999999 $S/work/v.mp4
ffmpeg -i $S/work/v.mp4 -i $S/work/mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k final.mp4
```
