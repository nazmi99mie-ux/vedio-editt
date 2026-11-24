# Video Dakwah Sinematik: Rayuan Wakaf Pondok Zawiyah An-Nur

Renderer berasaskan Python yang menukar rakaman ceramah asal (720×1280, 3:20)
kepada video menegak sinematik **1080×1920, 30 FPS, 1:49**.

## Isi kandungan

| Fail | Fungsi |
|---|---|
| `plan.py` | Pelan pengarah: hook, julat rakaman yang digunakan, babak, transisi, overlay, no. akaun dan QR |
| `render.py` | Enjin render: latar procedural, parallax, gambar Ken Burns, kinetic typography, muzik dan bunyi |
| `data/words.json` | Transkrip perkataan demi perkataan berserta masa (Whisper large-v3, disemak) |
| `assets/` | Gambar majlis (ketibaan, banner pelancaran, tanam pokok) dan QR DuitNow |
| `fonts/` | Montserrat dan Playfair Display (lesen SIL OFL) |

## Struktur video (v2)

| Masa | Babak | Visual |
|---|---|---|
| 0:00–0:05 | **Hook** | *"sedekah jariah kita yang berkekalan sampai kita di alam kubur nanti"* |
| 0:05–0:24 | Lokasi dan majlis | Gambar ketibaan dengan lower-third lokasi, banner *Majlis Pelancaran*, gambar tanam pokok dengan **1 EKAR** |
| 0:24–0:54 | Isi | Kiraan **30 PINTU**, siluet musolla (Warga Emas, Pondok, Tahfiz), **WAKAF RM50 sekaki** |
| 0:54–1:06 | Cara menyumbang | **QR DuitNow + Maybank 558079530303 (An Nur Resources)** (dipapar besar dan tidak bergerak supaya mudah diimbas) |
| 1:06–1:18 | Emotional peak | Close-up penceramah |
| 1:18–1:42 | Rayuan | Penceramah, banner majlis, cahaya bokeh |
| 1:42–1:49 | Kad akhir | WAKAF SEKAKI RM50, QR dan no. akaun |

Mukadimah (salam dan selawat) tidak dimasukkan. Tiga ayat yang berulang juga
dibuang supaya video tidak melebihi 2 minit. Ayat-ayat yang digunakan tetap
dimainkan mengikut susunan asal.

- **Muzik:** lagu yang dibekalkan pengguna (`source/music.m4a`, tidak dimasukkan ke git).
  Hanya 0–52 s digunakan kerana hujung klip ada bunyi penutup platform. Lagu diulang
  dengan crossfade pada jeda frasa, dimainkan perlahan, dan direndahkan ketika
  penceramah bercakap. Jika fail itu tiada, enjin akan guna muzik instrumental
  maqam Hijaz yang dijana sendiri.
- **Kesan bunyi:** whoosh sahaja, iaitu pada transisi, tajuk penting dan
  perkataan yang di-highlight (penanda emas). Tiada bunyi "ting".
- **v4 (lebih menarik):**
  - Hook dimulakan dengan montaj gambar majlis yang kabur di belakang kad penceramah,
    bersama tajuk "WAKAF SEKAKI RM50".
  - Kolaj tiga gambar bergaya polaroid untuk bahagian majlis pelancaran.
  - Zoom-bump pada setiap perkataan penting, dan gerakan kamera "handheld" yang halus.
  - Bar kemajuan emas di atas skrin.
  - QR dengan cahaya berdenyut dan anak panah. QR sendiri tetap statik supaya mudah diimbas.
- **Wajah:** setiap gambar mempunyai `face_band`. Semua teks diletakkan di luar
  kawasan wajah.

## Amanah kandungan

- Hanya suara asal penceramah yang digunakan. Jeda yang panjang dipendekkan, dan
  ayat yang digunakan tidak disusun semula atau dipotong di tengah.
- Hook ialah petikan sebenar dari minit 2:36. Petikan itu didengar semula dalam
  konteks penuhnya pada babak emosi.
- Sari kata diambil terus daripada transkrip rakaman.
- Wajah dan suara penceramah tidak diubah. Hanya gred warna dan pembingkaian digunakan.
- Visual terdiri daripada gambar sebenar majlis dan grafik procedural. Tiada klip
  pihak ketiga digunakan dan tiada gambaran perkara ghaib atau suci.

## Perlu disemak / diisi

1. Butiran akaun (`BANK`, `ACCOUNT_NO`, `ACCOUNT_NAME`) ada dalam `plan.py`.
2. **Nama kampung.** Transkrip mendengar "Padang Stang". Sila sahkan ejaannya
   dalam `data/words.json`.
3. Perkataan *"lima..."* (sebelum "30 pintu") ialah tafsiran transkripsi. Sila
   semak dengan audio.

## Cara render

```bash
pip install opencv-python-headless numpy pillow scipy
# letak rakaman asal di editor/source/src.mov
python3 render.py --stills          # satu gambar setiap babak  -> out/stills/
python3 render.py --preview 30      # pratonton 30 s separuh resolusi
python3 render.py                   # render penuh -> out/final.mp4
```
