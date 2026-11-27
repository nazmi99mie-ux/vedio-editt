# Every shot starts at the beginning of a sentence and ends where the speaker finishes it.
# Only whole sentences or exact repetitions are removed.
SHOTS = [
 # 0 HOOK
 {"mode": "speaker", "zoom": 1.05, "sfx": [["impact", 0.0]], "r": [(829.3, 835.0)],
  "txt": "Kita semua ni **kadang-kadang ~ dijangkiti *penyakit **gila dengan *pandangan orang."},
 # 1-2 hadith meaning (one continuous sentence over two visuals)
 {"mode": "broll", "vis": "callig_hadith", "tr": "flash", "sfx": [["whoosh", -0.35], ["impact", 0.0]],
  "card": {"text": "HADIS RIWAYAT MUSLIM", "size": 64, "sub": "SABDA RASULULLAH SAW", "at": 0.1, "dur": 2.0, "y": 260},
  "kb": (1.0, 1.1), "r": [(296, 298.55)], "txt": "Ucapan segala *puji bagi *Allah,"},
 {"mode": "broll", "vis": "mizan", "tr": "zoom", "sfx": [["whoosh", -0.3]],
  "card": {"ar": "وَالْحَمْدُ لِلَّهِ تَمْلَأُ الْمِيزَانَ", "ar_size": 92, "text": "TAMLA'UL MIZAN", "sub": "MEMENUHI TIMBANGAN AMAL", "at": 0.2, "dur": 4.0, "y": 180},
  "r": [(298.6, 303.3)], "txt": "yakni **Alhamdulillah *memenuhi **timbangan amal pada hari *kiamat."},
 # 3 why
 {"mode": "split", "vis": "light", "tr": "flash", "sfx": [["riser", -1.8], ["whoosh", -0.3]], "kb": (1.15, 1.0),
  "r": [(444, 457.3)],
  "txt": "Beratnya pahala menyebut kalimah tahmid kerana Allah **sangat *menyukainya. Kerana layak bagi zat yang *Maha+Sempurna ~ dipuji."},
 # 4
 {"mode": "speaker", "tr": "zoom", "sfx": [["whoosh", -0.3]], "r": [(514.8, 533.6)],
  "txt": "Kita ni *tak+layak ~ dipuji dah. Kerana kita *makhluk yang penuh dengan *kekurangan. Yang layak dipuji adalah **Khaliq, yang mencipta, yang bersifat dengan, yang bersifat dengan segala sifat *kesempurnaan."},
 # 5 car analogy
 {"mode": "speaker", "zoom": 1.1, "sfx": [["pop", 0.0]], "src": "large.jsonl", "r": [(533.7, 546.7)],
  "txt": "Contoh, A ada *kereta besar, B ada kereta besar. A kereta **sendiri, B kereta **sewa. Hok mana *layak dipuji? Faham?"},
 # 6 milik mutlak
 {"mode": "broll", "vis": "sky_earth", "tr": "flash", "sfx": [["whoosh", -0.3], ["impact", 0.0]], "kb": (1.0, 1.15), "pan": (0, 0.03),
  "card": {"text": "MILIK MUTLAK", "sub": "APA YANG BENAR-BENAR MILIK KITA?", "at": 0.3, "dur": 3.5, "y": 260},
  "r": [(565.8, 575.6), (575.9, 579.5)],
  "txt": "Mana hok ada dengan kita **milik+mutlak? ~ Yang ada di sisi kita hari ni, mana **milik+mutlak? ~ "
         "Semua **pinjam. Tak layak orang *puji."},
 # 7
 {"mode": "speaker", "tr": "zoom", "sfx": [["whoosh", -0.3]], "r": [(770.5, 783.26)],
  "txt": "Segala puji hanya *layak bagi **Allah. Kita *tak+layak. ~ Kaya *macam+mana ~ pun, **Allah+bagi. ~ *Bukan+milik+kita. ~ ~"},
 # 8
 {"mode": "speaker", "r": [(814.4, 824.3)],
  "txt": "Hidup **gila dengan *pandangan orang. Orang puji, baru *semangat. Tak puji, tak *semangat. ~"},
 # 9
 {"mode": "broll", "vis": "mosque", "tr": "flash", "sfx": [["whoosh", -0.3], ["impact", 0.0]],
  "card": {"text": "JANGAN OBSES", "sub": "DENGAN PANDANGAN MANUSIA", "at": 0.2, "dur": 3.0, "y": 260},
  "r": [(867.8, 872.9)], "txt": "Jangan *terlalu **obses dengan **pandangan orang."},
 # 10
 {"mode": "speaker", "r": [(875.5, 884.1)],
  "txt": "Kita hidup, nisbah kita atas dunia pun, jadi **rosak hidup kalau hidup berdasarkan *pandangan orang. **Rosak+kita, ~ bukan rosak orang."},
 # 11 aim of life
 {"mode": "split", "vis": "light", "tr": "zoom", "sfx": [["riser", -1.8], ["whoosh", -0.3]],
  "card": {"text": "TEPAT TUJUAN", "sub": "HIDUP UNTUK REDHA ALLAH", "at": 0.3, "dur": 3.0, "y": 180},
  "r": [(1058, 1067.05), (1070, 1083.8)],
  "txt": "Allahu+Rabbi, ~ maka hidup, biar *tepat kita letak **tujuan, gharad, hadaf. "
         "|Allah kata **benar, *go+on. ~ Allah kata **berhenti, walau *satu+dunia ~ suruh, intaha, *berhenti. Stop+it. ~"},
 {"mode": "broll", "vis": "callig_hamdalah", "tr": "flash", "sfx": [["impact", 0.0]], "kb": (1.0, 1.12),
  "r": [(1085, 1090.7)], "txt": "Itu maksud **Alhamdulillah. Segala puji hanya **milik-Mu ya **Allah."},
 # 13 Imam Syafii
 {"mode": "broll", "vis": "mosque", "tr": "dip", "sfx": [["riser", -1.6], ["impact", 0.0]], "kb": (1.12, 1.0), "pan": (0, 0.02),
  "card": {"text": "IMAM ASY-SYAFI'I", "sub": "HAFAZ AL-QURAN SEJAK KECIL", "at": 0.3, "dur": 3.6, "y": 260},
  "r": [(1172, 1177.4), (1264, 1273.8)],
  "manual": [[1177.45, 1177.94, "Atas,"], [1177.98, 1179.2, "bawah,"], [1179.26, 1180.02, "tujuh tahun,", 1], [1180.04, 1181.6, "Imam Syafi'i.", 2]],
  "txt": "*7+tahun ~ **hafaz+Al-Quran, ~ ~ ~ ~ ~ *harfan+bi+harfin. ~ ~ Surat mana? "
         "_ _ |*15+tahun, ~ capailah ia *darjat **mujtahid **mustaqil."},
 {"mode": "speaker", "tr": "zoom", "sfx": [["whoosh", -0.3]], "r": [(1374, 1377.76)],
  "txt": "Tapi bila orang **puji Imam+Syafi'i, ~ ~ Imam+Syafi'i ~ ~ jawab *apa?"},
 {"mode": "split", "vis": "light", "tr": "flash", "sfx": [["impact", 0.0]], "kb": (1.0, 1.1),
  "card": {"ar": "هَٰذَا مِن فَضْلِ رَبِّي", "ar_size": 120, "text": "HAZA MIN FADHLI RABBI", "size": 72, "sub": "INI SEMUA KURNIAAN TUHANKU", "at": 0.1, "dur": 4.0, "y": 150},
  "r": [(1377.76, 1384.35), (1390.3, 1393.79)],
  "txt": "**Haza+min ~ **Fadhli+Rabbi. ~ "
         "|Ini semua *kurnia **Allah. Aku tak ada **apa-apa. ~"},
 # closing (one continuous thought over two visuals)
 {"mode": "broll", "vis": "water", "tr": "dip", "kb": (1.12, 1.0), "sfx": [["whoosh", -0.3]], "r": [(2549.4, 2557.95)],
  "manual": [[2558.05, 2559.72, "tamla'ul mizan,", 2], [2559.82, 2560.45, "baru dapat..."], [2562.1, 2562.45, "baru dapat."]],
  "txt": "**Alhamdulillah. Mudah-mudahan ~ faham. Lepas ni sebut dengan **mulut, disertai dengan **hati, baru dapat"},
 {"mode": "broll", "vis": "mizan", "tr": "flash", "sfx": [["riser", -1.8], ["impact", 0.0]], "kb": (1.0, 1.15),
  "card": {"ar": "الْحَمْدُ لِلَّهِ", "ar_size": 150, "text": "ALHAMDULILLAH", "sub": "SEBUT DENGAN LIDAH, HAYATI DENGAN HATI", "at": 0.2, "dur": 5.6, "y": 180},
  "r": [(2562.4, 2569.1)], "txt": "|Sekali sebut **Alhamdulillah, pahala **memenuhi **timbangan amalan."},
]
