# Retrolens - Hand Tracking Filter & Portal

Aplikasi filter kamera interaktif menggunakan gesture tangan (hand tracking) dengan MediaPipe dan OpenCV. Anda dapat membuat "portal" dengan jari Anda yang akan menerapkan berbagai filter menarik (Mono, Dual-Tone, Pixelate, Invert, Sepia, Blur, Thermal, Sketch, Glitch, Neon, Galaxy, VHS, ASCII, Kaleidoskop, Kartun, Game Boy, Monster-Dex).

## Kredit
- **Retrolens versi awal** (portal 4 jari dan 11 filter pertama) dibuat oleh [kurtubi01](https://github.com/kurtubi01/hand_tracking).
- **Dikembangkan lebih lanjut oleh [Sam](https://github.com/SamDePaull):** script on/off, dukungan kamera HP/iPhone, lensa bulat & mode 2 lensa, 4 filter baru, kekuatan filter, filter wajah, foto/video/GIF, kamera virtual, suara efek, dan lainnya.

## Persyaratan Sistem
- **macOS** atau **Windows 10/11** (Linux juga bisa, langkahnya mirip macOS)
- **Python 3.9 sampai 3.12** (disarankan **3.11**). MediaPipe belum tentu tersedia untuk versi Python yang lebih baru.
- **Git** (untuk mengunduh project)
- **Webcam** (kamera laptop, webcam USB, atau kamera HP)
- Koneksi internet saat instal pertama kali (untuk mengunduh library, sekitar 300 MB)

## Tutorial Instal

### macOS

**1. Install Git dan Python**

Buka aplikasi **Terminal** (tekan `Cmd + Spasi`, ketik `Terminal`, lalu Enter), kemudian jalankan:
```bash
xcode-select --install
```
Perintah ini memasang Git. Kalau muncul pesan "already installed", berarti Git sudah ada.

Setelah itu, unduh **Python 3.11** dari [python.org/downloads/macos](https://www.python.org/downloads/macos/) lalu install seperti aplikasi biasa. Kalau kamu memakai Homebrew, bisa juga dengan `brew install python@3.11`.

Cek hasilnya:
```bash
git --version
python3 --version    # harus 3.9 sampai 3.12
```

**2. Unduh project**
```bash
cd ~/Documents
git clone https://github.com/SamDePaull/retrolens.git
cd retrolens
```

**3. Nyalakan**
```bash
chmod +x retrolens.sh   # cukup sekali
./retrolens.sh on
```
Saat pertama kali, script ini otomatis membuat virtual environment, menginstall semua library, lalu menyalakan aplikasi. Prosesnya bisa memakan beberapa menit. Setelah itu, `./retrolens.sh on` langsung menyala.

**4. Izinkan akses kamera**

Saat pertama kali, macOS akan bertanya apakah Terminal boleh memakai kamera. Klik **Izinkan / Allow**. Kalau terlanjur ditolak atau layarnya hitam:
1. Buka **System Settings > Privacy & Security > Camera**.
2. Nyalakan **Terminal** (atau **Visual Studio Code** / **iTerm** kalau kamu menjalankannya dari sana).
3. Tutup Terminal sepenuhnya (`Cmd + Q`), buka lagi, lalu jalankan `./retrolens.sh on`.

Untuk mematikan: tekan **`q`** atau **Esc** di jendela kamera, atau jalankan `./retrolens.sh off`.

### Windows

**1. Install Python**

1. Unduh **Python 3.11** dari [python.org/downloads/windows](https://www.python.org/downloads/windows/) (pilih "Windows installer (64-bit)").
2. Jalankan installer, lalu **centang "Add python.exe to PATH"** di halaman pertama. Langkah ini penting.
3. Klik **Install Now**.

**2. Install Git**

Unduh dari [git-scm.com/download/win](https://git-scm.com/download/win) lalu install dengan pilihan bawaan (cukup klik Next sampai selesai).

**3. Cek instalasi**

Buka **Command Prompt** (tekan tombol Windows, ketik `cmd`, lalu Enter) dan jalankan:
```bat
python --version
git --version
```
Kalau `python` tidak dikenali, coba `py --version`. Kalau tetap tidak bisa, install ulang Python dan pastikan "Add python.exe to PATH" dicentang.

**4. Unduh project**
```bat
cd %USERPROFILE%\Documents
git clone https://github.com/SamDePaull/retrolens.git
cd retrolens
```

**5. Buat virtual environment dan install library**
```bat
python -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```
Setelah `activate`, di awal baris akan muncul tulisan `(venv)`.

> Kalau memakai **PowerShell** dan muncul error "running scripts is disabled", jalankan sekali `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, ketik `Y`, lalu ulangi `venv\Scripts\activate`. Atau pakai Command Prompt saja.

**6. Jalankan**
```bat
python main.py 0
```
Angka `0` adalah nomor kamera. Kalau yang terbuka bukan kamera yang kamu mau, coba `python main.py 1`, `2`, dan seterusnya.

**7. Izinkan akses kamera**

Kalau layarnya hitam atau kamera tidak terbuka:
1. Buka **Settings > Privacy & security > Camera**.
2. Nyalakan **Camera access** dan **Let desktop apps access your camera**.
3. Tutup aplikasi lain yang sedang memakai kamera (Zoom, Teams, browser), lalu jalankan lagi.

**Menjalankan lagi di lain waktu:**
```bat
cd %USERPROFILE%\Documents\retrolens
venv\Scripts\activate
python main.py 0
```

> Catatan Windows: `retrolens.sh` hanya untuk macOS/Linux. Suara efek sistem (bunyi foto, game) memakai suara bawaan macOS, jadi di Windows tidak berbunyi. Musik dan suara di mode **GITAR**, **PIANO**, dan **EFEK** tetap jalan. Kamera virtual di Windows: install `pip install pyvirtualcam` dan [OBS Studio](https://obsproject.com), lalu jalankan `python main.py 0 --virtual`.

### Instal Manual (macOS / Linux, tanpa `retrolens.sh`)
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python main.py
```

### File Model MediaPipe
Semua model sudah ikut di repository, jadi tidak perlu diunduh terpisah:
1. `hand_landmarker.task` (titik-titik tangan)
2. `selfie_segmenter.tflite` (memisahkan badan dari background, untuk filter Galaxy dan mode EFEK)
3. `face_landmarker.task` (filter wajah dan TIRU EKSPRESI)

### Memperbarui ke Versi Terbaru
```bash
cd retrolens
git pull
pip install -r requirements.txt   # macOS: cukup ./retrolens.sh on, library baru diinstall otomatis
```

### Masalah yang Sering Muncul

| Masalah | Solusi |
|---|---|
| `python` / `python3` tidak dikenali | Install ulang Python. Di Windows, centang **Add python.exe to PATH**. |
| `No matching distribution found for mediapipe` | Versi Python terlalu baru atau terlalu lama. Pakai Python **3.11**, lalu buat ulang folder `venv`. |
| `ModuleNotFoundError: No module named 'cv2'` (atau `mediapipe`, `numpy`) | Library belum terpasang di Python yang dipakai. Aktifkan venv dulu (Windows: `venv\Scripts\activate`, macOS/Linux: `source venv/bin/activate`; muncul `(venv)` di awal baris), lalu jalankan `python -m pip install -r requirements.txt`. Jangan `pip install cv2`, nama paketnya `opencv-python`. Kalau install gagal, cek versi Python (harus 3.9 sampai 3.12) lalu buat ulang folder `venv`. Di VS Code: Ctrl+Shift+P, **Python: Select Interpreter**, pilih yang ada `venv`. macOS: cukup `./retrolens.sh on`, library diinstall otomatis. |
| `permission denied: ./retrolens.sh` | Jalankan `chmod +x retrolens.sh` sekali. |
| Layar hitam / kamera tidak terbuka | Izinkan akses kamera (lihat langkah di atas), tutup aplikasi lain yang memakai kamera, atau coba nomor kamera lain (`python main.py 1`). |
| Kamera yang terbuka salah | macOS: `./retrolens.sh kamera` untuk melihat semua kamera. Windows: coba `python main.py 0`, `1`, `2`. |
| Aplikasi patah-patah / lambat | Tutup aplikasi berat lain, colokkan charger laptop, dan cukup terangi wajah serta tangan. |
| Tidak ada suara di mode GITAR / PIANO / EFEK | Pastikan `sounddevice` terinstall (`pip install sounddevice`) dan suara tidak dimatikan (tombol `v`). |
| Tangan tidak terdeteksi | Pastikan ruangan cukup terang, tangan terlihat utuh di kamera, dan jarak sekitar 0,5 sampai 1,5 meter. |

## Cara Cepat: ON / OFF (macOS / Linux)

```bash
./retrolens.sh on       # nyalakan
./retrolens.sh off      # matikan
./retrolens.sh status   # cek sedang ON atau OFF
```

`on` otomatis menyiapkan virtual environment dan menginstall library kalau belum ada, lalu menjalankan aplikasi di background. Kalau gagal menyala, pesan errornya langsung ditampilkan (log lengkap ada di `retrolens.log`).

Dari jendela kamera, tekan **`q`** atau **Esc** untuk mematikan.

### Pakai Kamera HP
```bash
./retrolens.sh on cam                              # kamera Mac (sama dengan ./retrolens.sh on)
./retrolens.sh on cam 1                            # kamera iPhone (Continuity Camera)
./retrolens.sh on 2                                # nomor kamera langsung, mis. DroidCam atau Iriun
./retrolens.sh on http://192.168.1.5:8080/video    # stream Wi-Fi dari aplikasi seperti IP Webcam (Android)
```
`cam` dan `cam 1` mencari kamera lewat **namanya**, jadi tidak tertukar walaupun nomor kamera bergeser saat iPhone tersambung. Kalau kamera iPhone tidak ditemukan, pastikan iPhone di dekat Mac dengan layar terkunci, Wi-Fi & Bluetooth menyala, login Apple ID yang sama, dan Continuity Camera aktif (iPhone: Pengaturan > Umum > AirPlay & Continuity).

Tidak tahu nomornya? Jalankan `./retrolens.sh kamera`. Perintah ini menampilkan potret dari setiap kamera yang terdeteksi beserta nomor dan namanya.

Untuk mengganti kamera bawaan secara permanen, ubah `CAMERA = "mac"` di bagian atas `main.py` (mis. jadi `"iphone"`).

### Kamera Virtual (Zoom / Google Meet)
```bash
./retrolens.sh on --virtual      # atau: ./retrolens.sh on cam 1 --virtual (iPhone)
```
Butuh [OBS Studio](https://obsproject.com) versi 30 atau lebih baru. Buka OBS sekali, klik **Start Virtual Camera**, izinkan System Extension di System Settings, lalu tutup OBS. Setelah itu pilih **OBS Virtual Camera** sebagai kamera di Zoom / Meet.

### Watermark
Di pojok kanan bawah layar ada watermark kecil (`github.com/SamDePaull | TikTok @hiddensamm_ | IG @prima_sam`) yang ikut terekam di foto, video, GIF, dan kamera virtual. Teksnya bisa diubah lewat `WATERMARK` di bagian atas `main.py`.

### Mengubah Warna & Pengaturan
Semua warna (garis lensa, glow, teks, warna filter) dan pengaturan gestur ada di bagian **PENGATURAN** di atas `main.py`. Warna memakai urutan **BGR**, bukan RGB.

## Cara Penggunaan Fitur

### Mode
Di atas layar ada tombol mode: **FILTER**, **POKE**, **JARI**, **GITAR**, **KEKUATAN**, **EFEK**, **DATE** (permainan berdua untuk kencan), dan **GAME** (membuka pilihan permainan). Untuk berganti mode, **klik tombolnya pakai mouse**, atau **arahkan jempol+telunjuk ke tombol lalu cubit** (tanpa menyentuh laptop).

| Mode | Isi |
|---|---|
| FILTER | Lensa, gestur filter, filter wajah (semua fitur di bawah) |
| POKE | Lempar bola, makhluk, tangkap, petir (lihat *Mode Poke*) |
| JARI | Kerangka tangan, status setiap jari (hijau = tegak, merah = terlipat), dan angka jumlah jari tegak (0-10) |
| GITAR | 6 senar di layar. Tangan **kiri** memilih chord dari jumlah jari tegak (kepal = Em, 1 = C, 2 = G, 3 = Am, 4 = F, 5 = D). Tangan **kanan** menggenjreng: gerakkan telunjuk naik/turun melewati senar |
| KEKUATAN | Kendalikan partikel energi seperti punya kekuatan super. Satu tangan **menunjuk**: kubus kawat 3D ikut ujung telunjuk. Tangan lain: **kepal** = partikel memadat jadi bola, **buka lebar dengan cepat** = MELEDAK dan kekuatan berganti warna & bentuk (MATAHARI, PETIR, GALAKSI, KRISTAL, PLASMA, CINTA, API). Kepal sampai lingkaran penuh lalu **hentakkan tangan** = bola energi dilempar dan meledak, lalu partikel kembali ke kubus |
| EFEK | Gestur memicu efek layar penuh, lengkap dengan suara & musik. Laser, hujan, petir langit, dan aura tampil **di belakang badanmu**. Tiap tangan diberi label jumlah jari, nama gestur, dan jari yang tegak. Lihat tabel di bawah |

Gestur di mode **EFEK** (tahan sebentar; efek memudar pelan setelah gestur dilepas):

| Gestur | Efek | Dengan DUA tangan (MAX) |
|---|---|---|
| Jempol ke bawah | Hujan deras + petir menyambar; kilatnya membuat badanmu jadi siluet; air memercik di kepala & bahu | Badai lebih deras, petir lebih sering dan bisa menyambar jempolmu |
| Love jari (jempol menyilang telunjuk) | Hati-hati lucu keluar dari jarimu lalu meletup | Hati **dua tangan**: hati besar berdetak di tanganmu, hati menyembur ke segala arah + sinar berputar |
| Metal (telunjuk & kelingking) | Disko: bola disko, laser menyapu ruangan, asap, bintik cahaya, musik 124 BPM; laser juga keluar dari ujung jarimu | Laser lebih banyak (juga dari bawah), 3 laser per jari, jaring laser di antara kedua tangan, strobo |
| Telunjuk ke atas | Petir keluar dari ujung telunjuk ke langit, listrik merayap di tangan | Busur listrik di antara kedua telunjuk + sambaran dari langit |
| Dua telapak terbuka | Aura api di sekeliling badan, makin besar selama ditahan (lingkar kuning = isi daya) | Tahan 2,5 detik: **AURA API MAX** berwarna biru dengan percikan listrik |

Pengaturan mode EFEK (label tangan, efek di belakang badan, lama tahan gestur, jumlah hujan & hati, ketajaman/beratnya efek cahaya, guncangan, volume, tempo musik) ada di bagian atas `efek.py`. Kalau terasa berat, kecilkan `LEBAR_KERJA`. Suara bisa dimatikan dengan tombol `v`.

Pengaturan gitar (chord, posisi senar, volume) ada di bagian atas `gitar.py`. Pengaturan mode KEKUATAN (jumlah partikel, ukuran kubus, kepekaan ledakan & lemparan, seberapa gelap latar kamera, panjang ekor cahaya, guncangan layar) ada di bagian atas `kekuatan.py`.

### Permainan (tombol GAME)
| Permainan | Cara main |
|---|---|
| **POTONG** | Buah dilempar dari bawah, tebas dengan **ayunan cepat telunjuk**. Jangan kena bom. Buah yang jatuh tanpa ditebas mengurangi nyawa (3 nyawa). Tebas 3+ buah dalam sekali ayun = COMBO |
| **RITME** | Pilih lagu (Twinkle Twinkle, Frere Jacques, Happy Birthday, Ode to Joy, Fur Elise). Not jatuh di 4 jalur, **masukkan telunjuk ke kotak jalur tepat saat not sampai garis**. Setiap not yang kena ikut berbunyi, jadi kamu memainkan lagunya. Nilai akhir S/A/B/C/D |
| **SUIT** | Batu-gunting-kertas melawan komputer. Kepal = BATU, telunjuk + jari tengah = GUNTING, telapak terbuka = KERTAS. Ikuti hitungan lalu tahan tanganmu. Pertama menang 3 = juara |
| **GAMBAR** | Hanya telunjuk tegak = menggambar, telunjuk + jari tengah = pindah tanpa menggambar. Sentuh kotak di kiri untuk warna, penghapus, ukuran kuas, atau hapus semua. Telapak terbuka ditahan 1,5 detik = hapus semua |
| **MAKAN** | Makanan jatuh dari atas, **buka mulut lebar-lebar** saat makanan sampai di mulutmu. Bintang emas = +3. Jangan makan CABAI atau TULANG (3 nyawa). Butuh `face_landmarker.task` (diunduh otomatis oleh `./retrolens.sh on`) |
| **PISTOL** | Bentuk pistol (telunjuk lurus, jari lain ditekuk), bidik botol di pagar, lalu **hentakkan tangan ke atas** = DOR! Botol +1, botol emas +5, kaleng yang dilempar ke udara +2 (tembak lagi sebelum jatuh = makin besar). 60 detik |
| **HITUNG** | Soal hitungan muncul, jawab dengan **jumlah jari** (dua tangan = 0-10, kepal = 0). Tahan sampai lingkaran penuh. Mulai dari tambah, lalu kurang, lalu tiga angka. Waktu per soal makin pendek. 3 nyawa |
| **KETAPEL** | Robohkan benteng robot. **Cubit** (jempol + telunjuk) peluru di ketapel, **tarik** ke samping/belakang (garis bidikan muncul), lalu **lepas cubitan** = tembak. Balok kardus, kaca, dan besi roboh dengan fisika sungguhan. Tampil 3D. Peluru BATU, BESI (berat), BOM (**cubit lagi saat terbang** = meledak), PECAH (cubit lagi = jadi 3), MAGNET (cubit lagi / setelah membentur = menarik besi & robot). 8 level dengan layar pilih level (level berikutnya terbuka setelah menang); semua robot hancur = menang, sisa peluru = bonus & bintang. Ledakan besar, BOS hancur, dan runtuhan besar = gerak lambat. Pengaturan (kekuatan tarikan, gravitasi, garis bidikan) di bagian atas `ketapel.py` |
| **MENARA** | Susun balok kayu mainan setinggi mungkin, tampil 3D (perspektif, cahaya, serat kayu, bayangan). **Cubit** balok yang melayang di kanan, **bawa** ke atas menara, **miringkan tangan** untuk memutar (otomatis lurus di 0/90 derajat), lalu **lepas cubitan**. Balok jatuh dari alas = nyawa berkurang (3 nyawa). Makin tinggi, bentuk balok makin sulit (tiang, gerbang, segitiga), muncul balok spesial (ES licin, KARET memantul, LEM menempel, EMAS +5 cm bonus) dan di atas 30 cm angin mulai bertiup. Mode BEBAS (3 nyawa, kejar rekor) atau TANTANGAN 1-5 (capai target tinggi dengan balok terbatas, bintang 1-3). Tiap 10 cm dan saat rekor tembus: kembang api, konfeti, kamera berputar. Pengaturan di bagian atas `menara.py` |
| **HOCKEY** | Air hockey di meja 3D. **Telapak tangan = pemukul**. Pilih lawan: komputer MUDAH / SEDANG / SULIT (kamu pemukul merah di kanan), atau **2 PEMAIN** (tangan di kiri layar = biru, di kanan = merah; dua tangan atau dua orang). Keping memantul di dinding dan meninggalkan ekor saat cepat. Pertama mencetak 7 gol menang |
| **TINJU** | Bertinju melawan robot 3D. **Dorong tangan cepat ke depan** = pukul kepala/badan robot. Saat robot ancang-ancang, tanda sasaran merah muncul di kepalamu: **geser kepala** untuk menghindar, atau angkat **dua tangan di depan wajah** untuk menangkis. Robot meleset = serangan balik dua kali lipat; pukulan keras saat robot ancang-ancang membatalkan serangannya. Butuh `face_landmarker.task` |
| **PIANO** | Piano 3D dua oktaf (C4-C6) di bawah layar. **Turunkan ujung jari melewati garis kuning** di atas tuts = bunyi; 10 jari bisa sekaligus (akor). BEBAS = mainkan apa saja. BELAJAR (5 lagu dari RITME) = tuts berikutnya menyala kuning, tekan untuk lanjut; DENGAR = putar contohnya. Ketepatan terbaik tiap lagu tersimpan |
| **EKSPRESI** | Tiru wajah emoji: KAGET, SENYUM LEBAR, MULUT O, MONYONG, MATA TERPEJAM, KEDIP SEBELAH, ALIS NAIK, CEMBERUT, KEPALA MIRING. Mulai dengan wajah biasa 2 detik (kalibrasi), lalu 10 ekspresi acak @ 4 detik; mirip 75% = BERHASIL, lebih cepat = bonus. Di akhir muncul kolase foto wajahmu di tiap ekspresi, tombol **SIMPAN** menyimpannya ke `hasil/`. Butuh `face_landmarker.task` |
| **PAHLAWAN** | PAHLAWAN ENERGI: lindungi wajahmu dari serbuan luar angkasa, latar di belakang badan berubah jadi angkasa. **Telapak terbuka** = tembakan energi terus-menerus (arahnya dari wajah ke telapak, dibantu bidikan otomatis). **Kepalan** = perisai gelembung di depan wajah; energinya berkurang selama ditahan dan saat menahan serangan, kalau habis perisai pecah dan harus menunggu terisi lagi. Musuh yang ditembak jatuh mengisi meteran **SUPER**: saat penuh, **satukan dua telapak lalu dorong ke arah kamera** (atau tahan 1,6 detik) = gelombang kejut yang menghancurkan semua musuh. Tiap gelombang makin ramai: meteor, batu besar, drone, dan UFO yang terbang di belakang badanmu sambil menembak. Tiap gelombang ke-5 muncul BOS dengan tembakan kipas, kiriman drone, dan laser (garis merah putus-putus = peringatan: geser kepala atau tahan dengan perisai). Musuh yang mengenai wajah = nyawa berkurang (3 nyawa; mengalahkan BOS mengembalikan 1 nyawa). Gelombang tanpa terkena = bonus. Mode 1 PEMAIN (dua tangan) atau 2 PEMAIN (satu tangan per orang, nyawa bersama). Wajah tidak terlihat = JEDA. Tanpa `face_landmarker.task` yang dilindungi adalah inti di tengah layar. Pengaturan (nyawa, tembakan per detik, bantuan bidik, lama perisai, dorongan SUPER, bos tiap berapa gelombang, kecepatan musuh, data tiap musuh) di bagian atas `pahlawan.py` |
| **LAP** | LAP KACA: kaca di depan kamera makin kotor oleh embun, cipratan lumpur, saus, jejak kucing, dan kotoran burung. **Usap layar dengan telapak tangan terbuka yang bergerak** (boleh dua tangan, kain lap biru muncul di bawah telapak); **kepalan atau telapak diam tidak mengelap**. Embun hilang sekali usap tapi merayap lagi dari pinggir, lumpur perlu 2-3 kali usap dan meninggalkan bekas tipis, kotoran burung poinnya paling besar. Tiap **BABAK** 35 detik: capai **BERSIH 90%** sebelum waktu habis, sisa waktu jadi bonus; bersih 100% = **KINCLONG**. Mengelap terus tanpa berhenti = **COMBO** sampai x2. Pengacau (burung, truk lumpur, hujan lumpur, awan iseng, kucing, botol saus) selalu diumumkan dulu dengan **AWAS!** dan panah arah datangnya. Waktu habis = nyawa berkurang (3 nyawa), babak berikutnya makin ramai. Tangan tidak terlihat = waktu berhenti dulu. Pengaturan (lama babak, target bersih, ukuran kain lap) di bagian atas `lap.py` |
| **GURITA** | Tanganmu jadi gurita di dasar laut, tiap jari = satu tentakel. **Tekuk jari** di dekat harta untuk mengambil (koin, kerang, mutiara, botol pesan, permata), **luruskan** untuk melepas/melempar. Lepas harta di cahaya emas di atas **PETI** untuk poin, beberapa berturut-turut = **COMBO**. Awas **ubur-ubur**: tentakel tersengat jadi lemas dan nyawa berkurang. 75 detik, 3 nyawa, **dua tangan = dua gurita**. Pengaturan di bagian atas `gurita.py` |
| **DRONE** | BALAP DRONE: terbangkan drone balap mungil melewati gerbang bercahaya di dunia 3D. **Miringkan telapak** ke kiri/kanan = belok, **naikkan/turunkan tangan** = naik/turun, **kepal** = rem (posisi netral tangan diukur saat SIAP: tahan telapak tegak sebentar). Lewat tengah gerbang = SEMPURNA + dorongan kecepatan; menabrak tanah, gedung, pohon, atau balon = jatuh lalu terbang lagi dari gerbang terakhir. Mode **BALAPAN** (20 gerbang lintasan tetap, kejar waktu tercepat, gerbang terlewat +3 detik, jatuh +2 detik) atau **BEBAS** (tanpa akhir, makin cepat; baterai terus berkurang, terisi di setiap gerbang, jatuh = baterai berkurang banyak). Kamera asli tampil kecil di kiri atas dengan garis kemiringan tangan, penunjuk sikap drone, dan pita ketinggian. Tangan hilang = JEDA. Pengaturan (kepekaan miring, rentang tinggi tangan) di bagian atas `drone.py` |
| **KUCING** | KUCING PENURUT: ajari kucing oranye OYEN trik dengan gerakan tangan. **Telapak terbuka digerakkan cepat ke bawah** = DUDUK, **ke atas** = LOMPAT, **putar telunjuk satu lingkaran** = GULING, **tunjuk** = titik laser KEJAR (OYEN mengintai lalu menerkam; tahan titiknya diam di bagian bawah), **tahan telapak diam di bagian bawah** = TOS, **kepalkan tangan lalu goyang kiri-kanan** = lempar camilan. OYEN punya MOOD (5 hati): camilan & tos menaikkan, perintah bertubi-tubi menurunkan, mood jelek = kadang cuek ("MEONG?"). Dibiarkan lama, OYEN berulah: menjilat kaki, menguap, menyenggol gelas, sampai tidur. Mode **SIRKUS** (75 detik, kartu perintah secepatnya, kartu ganda & COMBO) atau **BEBAS**. Tangan tidak terlihat = waktu berhenti dulu. Pengaturan (lama ronde, kepekaan usap, lama tahan TOS, mood) di bagian atas `kucing.py` |
| **BOM** | Kumbang robot merayap dari tepi layar menuju kue piknik. **Buka telapak LEBAR** (jari direnggangkan, tahan sebentar) = bom muncul di telapak, lalu **JAUHKAN tangan** sebelum meledak (2 detik). Telapak masih di dalam lingkaran merah saat meledak = TANGAN GOSONG (3 nyawa). **Tutup tangan** untuk memasang bom berikutnya (paling banyak 3 bom sekaligus). Ledakan menyulut bom lain di dekatnya (RANTAI), banyak kumbang dalam satu rantai = skor dikali. Kumbang KUNING cepat & zig-zag, BAJA butuh 2 ledakan, MERAH ikut meledak; jangan ledakkan KUPU-KUPU. Kumbang yang sampai ke kue memakan satu potong; kue habis = selesai. Pengaturan di bagian atas `bom.py` |
| **KABUR** | Escape room satu ruangan: keluar dari bengkel Kakek Penemu secepat mungkin. Ruangan menutupi layar, kamera tampil di CERMIN. Kursor = titik di antara jempol & telunjuk. **Cubit** = ambil/tekan/buka (juga tombol MULAI), **cubit + gerak** = seret (karpet, obeng dari TAS ke panel), **cubit tombol brankas + putar tangan** = putar angka (diam sebentar = angka terkunci), **tunjukkan jumlah jari di atas KEYPAD besar** = angka pintu. Surat → karpet → obeng → panel listrik → kabel → saklar (angka UV) → brankas → kartu kode → pintu. Kode diacak tiap main. **PETUNJUK** = bantuan (+30 detik). Rekor = waktu tercepat. Pengaturan di bagian atas `kabur.py` |
| **NYAMUK** | TEPUK NYAMUK: nyamuk berdengung di sekitar kepalamu. **Tepuk kedua telapak tangan tepat di nyamuk** (lingkaran bidik muncul di antara kedua tangan, kuning = ada nyamuk); sesudah menepuk **pisahkan dulu kedua tangan**. Nyamuk kadang **hinggap di wajahmu** dan menghisap: **tepuk di depan wajahmu** sebelum meterannya penuh; kalau terlambat muncul **BENTOL** merah di wajah dan nyawa berkurang (3 nyawa). Dua nyamuk sekali tepuk = **COMBO**. Nyamuk cepat terbang zig-zag, **nyamuk raja** perlu 2 kali tepuk, **kupu-kupu jangan ditepuk** (poin berkurang), **lalat emas** = bonus. Tiap **GELOMBANG** makin banyak, makin cepat, makin sering hinggap. Dengung nyamuk makin keras kalau nyamuk dekat wajah (suara aktif dengan tombol `v`). Butuh `face_landmarker.task` (tanpa model wajah, nyamuk hinggap di sembarang tempat). Tangan tidak terlihat = permainan berhenti dulu |
| **TUMPUK** | TUMPUK DI KEPALA: tangkap barang yang jatuh dengan **kepala**, ada topi dan nampan di atas kepalamu. **Geser kepala** ke bawah PENANDA (ada hitung mundur), **miringkan kepala** untuk menjaga keseimbangan menara yang bergoyang (semangka, ember, buku, bantal, kue, ikan, pot bunga, kucing yang mengeong, bata berat, balon ringan, jelly memantul). Barang sampai di bawah layar = nyawa berkurang (3 nyawa). Makin tinggi ada angin dan dua barang sekaligus. Akhirnya **FOTO MENARA** dengan penggaris; rekor = menara tertinggi (cm). Butuh `face_landmarker.task` |
| **AGEN** | AGEN RAHASIA: curi berlian dari brankas tanpa tersentuh sinar laser. Tekan **MULAI MISI**, duduk tegak di tengah sebentar (badan diukur), lalu **hindari sinar MERAH dengan badanmu**: **miring** ke kiri/kanan atau **menunduk**, duduk saja cukup. Garis putus-putus = peringatan, lalu sinar menyala: palang naik-turun, penyapu, pemindai, sinar berputar, sinar menjepit, dan **dinding laser ber-CELAH** (masukkan badan ke celah hijau). Lolos +50. **Sentuh BERLIAN dengan tangan** (+100, berturut-turut dalam 2 detik = COMBO), BRANKAS emas = +500. Kena sinar = TERDETEKSI, nyawa berkurang (3 nyawa, lalu kebal 1,5 detik). Tiap MISI makin cepat, misi tanpa ketahuan = bonus. Tidak ada orang di depan kamera = JEDA. Butuh `selfie_segmenter.tflite` (tanpa itu hanya tangan yang dihitung kena sinar) |
| **RAJA** | RAJA BILANG: raja kartun memberi perintah di balon kata. Di layar aturan, hadapkan wajah ke kamera dengan **wajah biasa dan tangan turun** sebentar (kalibrasi). Kalau perintah diawali **"RAJA BILANG:"**, **lakukan** sebelum waktunya habis (tahan sebentar sampai cincin penuh): **angkat tangan kanan / kiri / dua tangan**, **tutup mata**, **buka mulut**, **tunjukkan 2 / 3 / 5 jari**, **kepalkan tangan**, **jempol ke atas**, **sentuh hidung**, **miringkan kepala**, **tutup mulut dengan tangan**, atau **jangan bergerak**. Tanpa "RAJA BILANG" (misalnya diawali "AYO:" atau "SEKARANG:") = **jangan dilakukan**, diam saja. Salah atau kena tipu = nyawa berkurang (3 nyawa); betul beruntun = skor dikali; setiap 5 perintah makin cepat (3 sampai 1,3 detik). Strip "YANG TERDETEKSI" di bawah menunjukkan gerakan yang terbaca. Layar seperti cermin: tangan kananmu ada di kanan layar. Butuh `face_landmarker.task` |
| **BALON** | KEPALA BALON: kepalamu sendiri jadi balon! Di layar awal hadapkan wajah ke kamera (kalibrasi mulut tertutup), lalu **buka mulut lebar** untuk mulai. Bola angin dari kipas, mulut pompa dari atas, dan hembusan angin terbang ke wajahmu, masing-masing didahului tanda peringatan di tepi layar. **Geser / rundukkan kepala** untuk menghindar; tiap kena, kepalamu di gambar kamera **menggembung** (5 tingkat, mengilap, ada simpul balon di dagu) dan kena ke-5 = **DOR!** (konfeti, kulit balon kempis mengepak). **Buka mulut lebar** = tiup udara keluar, kepala kempis 1 tingkat (jeda 4 detik). Sentuh **bintang** dengan wajah = bonus. Skor = lama bertahan + hindaran + bintang; makin lama makin cepat. Butuh `face_landmarker.task` |

Tombol di dalam permainan (MAIN LAGI, pilih lagu, palet, ULANG/LANJUT level) bisa diklik mouse atau dicubit di udara. Skor tertinggi tersimpan di `skor.json`.

### Permainan berdua (tombol DATE)
Tab pink **DATE** berisi permainan untuk dimainkan berdua di depan satu kamera, misalnya saat kencan. **Masing-masing pakai SATU tangan** (kamera membaca 2 tangan sekaligus), atau satu orang memakai dua tangan. Setiap permainan punya pemandangan sendiri yang tampil **di belakang badan kalian** (memakai `selfie_segmenter.tflite`), musik dan suara efek (dibuat langsung dengan numpy, tanpa file lagu), dan **foto kenangan** yang otomatis disimpan ke `hasil/` dengan watermark.

| Permainan | Cara main |
|---|---|
| **BENANG MERAH** | Benang merah takdir menyambungkan **ujung kelingking** kalian berdua, dengan latar langit malam berbulan. Bekerja sama menggerakkan benang untuk **menangkap bintang** yang jatuh (bintang emas = +5, hati = +1 nyawa) dan **menghindari gunting**. Benang putus kalau kena gunting atau kalau kalian **terlalu berjauhan** (benang memutih dan bergetar dulu sebagai peringatan) = nyawa berkurang (3 nyawa). Menangkap berturut-turut = COMBO (poin x2, x3, x4). Makin lama makin cepat dan gunting makin banyak. Di akhir: photostrip (saat mulai, beberapa momen skor, dan saat benang putus) tersimpan otomatis |
| **KUIS KOMPAK** | Kuis ala acara TV (studio, lampu sorot, musik kuis) untuk mengukur seberapa kompak kalian. Pilih tema: **CAMPUR, SANTAI, ROMANTIS** (gombal-gombalan) atau **TENTANG KITA**. Ada 10 soal; jawab bersamaan dengan **MENUNJUK ke kiri atau ke kanan** (tahan sebentar sampai terkunci). Untuk soal "Siapa yang lebih..." tunjuk **orangnya**. Jawaban **dirahasiakan** sampai kalian berdua terkunci, lalu diungkap dengan genderang: KOMPAK! (hujan hati & konfeti) atau BEDA!. Di akhir: persentase kekompakan dengan gelar (JODOH SEJATI, SEHATI, SERASI, ...) dan **sertifikat** berisi foto reaksi kalian, tersimpan otomatis |
| **HATI BERDUA** | Bikin hati berdua dengan latar langit senja. Pilih mode: **BEBAS** = masing-masing membentuk setengah hati dengan satu tangan; **makin rapi hatinya** (ujung jempol & jari bertemu, simetris, tegak), makin heboh efeknya (persen KERAPIAN dari LUMAYAN sampai SEMPURNA!, sinar, hati beterbangan, hujan hati). Tahan sebentar = cekrek, setiap 4 foto jadi photostrip. **TANTANGAN** = 6 pose pasangan berurutan: hati, tos, janji kelingking, tinju sapa, bingkai foto (masing-masing huruf L di pojok berseberangan), dan segitiga. Setiap pose difoto saat berhasil; di akhir photostrip 6 foto + waktu (rekor = tercepat). Pose yang sulit bisa DILEWATI |

Pengaturan bersama (pemandangan di belakang badan, kepekatan latar, ketajaman efek cahaya, volume, simpan foto otomatis) ada di bagian atas `panggung.py`. Pengaturan BENANG MERAH (nyawa, panjang benang, seberapa jauh boleh berjauhan, kecepatan) ada di bagian atas `benang.py`. Jumlah soal, waktu menjawab, dan daftar soal KUIS KOMPAK ada di bagian atas `kuis.py` (soal boleh ditambah sendiri). Lama menahan pose & jumlah foto per photostrip HATI BERDUA ada di bagian atas `hati.py`.

### SIHIR (versi web, three.js)
Tangan penyihir di browser dengan GPU: ratusan ribu percikan api, lingkaran rune 3D, portal ke dunia lain, pendar (bloom) sinematik.

```bash
./retrolens.sh web        # nyalakan server web lalu pilih game: 1 SIHIR, 2 RACING TEAM, 3 MECHA RAKSASA, 4 TANGAN KOSMIK, 5 ENAM SEGEL
./retrolens.sh web sihir  # langsung buka SIHIR di http://localhost:8765/web/ (juga: racing, mecha, kosmik, ninja)
./retrolens.sh web off    # matikan
```

| Mantra | Cara |
|---|---|
| Lingkaran sihir | **Telapak terbuka** menghadap kamera: lingkaran rune berlapis berputar mengikuti tangan & kemiringannya, tepinya memercikkan api |
| Sihir waktu | **Putar telapak** searah jarum jam = waktu maju, berlawanan = waktu MUNDUR (semua percikan terbang kembali ke asalnya, dunia portal ikut mundur) |
| Perisai | **Dua telapak berdekatan** = perisai mandala besar |
| Bola energi | **Kepal** = bola plasma terisi, **hentak** = dilempar lalu meledak, **buka** tanpa hentak = meledak di tangan |
| Portal | **Telunjuk menggambar lingkaran** di udara = portal percikan api ke dunia lain (luar angkasa, pegunungan senja, kota neon bergantian). **Kepal di dalam portal** = tutup |
| Tali & cambuk | **Cubit dengan dua tangan** = tali cahaya di antaranya. **Cubit satu tangan** = cambuk, ayunkan cepat = meletup |

Di bagian atas halaman: pilih kamera (Mac/iPhone, diingat), FOTO & REKAM (video .webm + suara, tersimpan ke Unduhan), DEMO (tangan sintetis memainkan semua mantra, tanpa kamera), PENGATURAN (jumlah percikan, bloom, terang kamera, warna sihir & tali, kepekaan lempar, suara), PRESENTASI (layar penuh tanpa tombol, cocok untuk OBS). Tombol: F foto, R rekam, P presentasi, G pengaturan, D demo, H bantuan. Pertama kali butuh internet untuk mengunduh three.js & MediaPipe; kamera tetap diproses di komputer sendiri.

### RACING TEAM (game rakit kendaraan 3D, versi web)
Rakit kendaraan sendiri dari balok kayu/besi, roda, mesin, roket, balon, sayap, payung, kipas, magnet, pegas, TNT, dan lain-lain, lalu antar ROBO melewati 8 level di pulau tropis, ditambah mode PULAU BEBAS. Fisika 3D penuh (three.js + Rapier): bagian bisa patah, TNT memecahkan peti, ada gerak lambat saat tabrakan.

```bash
./retrolens.sh web racing   # atau ./retrolens.sh web lalu pilih 2; alamatnya http://localhost:8765/web/racing/
```

| Tahap | Cara |
|---|---|
| Merakit | Pilih bagian di palet, **klik** untuk menempel, **klik kanan** untuk melepas, **R** memutar arah, seret untuk memutar kamera. CONTOH memasang kendaraan siap pakai untuk level itu, DESAIN SAYA menyimpan & memuat rakitanmu |
| Kemudi dengan tangan | Nyalakan KAMERA di menu utama. **Telapak terbuka** = gas, **kepal** = rem/mundur, **miringkan tangan** = belok, **tinggi tangan** = condong (tangan naik = moncong naik), **telunjuk** = roket/soda, **cubit** = aksi (lepas balon, buka payung, magnet), **cubit dua tangan** = ledakkan TNT |
| Kemudi dengan keyboard | W/S atau panah = gas/rem, A/D = belok, Q/E = condong, Spasi = roket, X = aksi, B/P/M/T = balon/payung/magnet/TNT, Enter = ulang, Esc = ubah kendaraan |
| Setelah finis | Sampai 3 bintang (finis, ambil bintang, di bawah target waktu), PUTAR ULANG dengan kamera sinematik, rekaman terbaik tiap level tersimpan, FOTO (F) dengan watermark |

Pertama kali butuh internet untuk mengunduh three.js, Rapier & MediaPipe; kamera tetap diproses di komputer sendiri.

### MECHA RAKSASA (game robot raksasa 3D, versi web)
Jadi robot raksasa yang meniru gerak badanmu lewat kamera. Lindungi kota dari robot jahat dan monster besi di 8 level KAMPANYE (siang, senja, malam neon, badai, dengan 2 bos), atau adu tinju di mode VERSUS (2 pemain di depan satu kamera, atau lawan CPU mudah/sedang/sulit, 3 ronde). Fisika 3D penuh (three.js + Rapier): gedung runtuh per balok, mobil dan bangkai robot bisa diangkat lalu dilempar, ada gerak lambat saat gedung runtuh dan bos kalah.

```bash
./retrolens.sh web mecha    # atau ./retrolens.sh web lalu pilih 3; alamatnya http://localhost:8765/web/mecha/
```

| Tahap | Cara |
|---|---|
| Baru mulai | Tekan **LATIHAN** di menu (berlencana MULAI DI SINI). Boneka latihan mengajari gerakan satu per satu dan menunggu sampai kamu berhasil: posisi badan, tinju, geser kiri/kanan, maju/mundur, sinar, perisai, tinju roket, angkat, lempar. Bisa dengan kamera atau keyboard, dan tiap langkah boleh DILEWATI. **CARA MAIN** menampilkan semua gerakan dalam kartu bergambar (tab DENGAN KAMERA dan DENGAN KEYBOARD) |
| Gerak dengan badan | Pilih KENDALI: **KAMERA (GERAK BADAN)** di menu, lalu berdiri 2-3 langkah dari kamera sampai kepala dan pinggang terlihat (kaki ikut terbaca kalau tampak, bisa menendang). Lengan mecha meniru lenganmu, **pukul** = tinju. **Geser badan** ke kiri/kanan = melangkah ke samping, **melangkah mendekati kamera** = maju, **menjauh** = mundur. Di VERSUS 2 PEMAIN, orang yang berdiri di kiri jadi P1 |
| Petunjuk saat main | Panduan kontrol di kiri layar menyala sesuai gerakan yang sedang terbaca (roket menampilkan isi dan tanda SIAP); tekan **P** untuk menyembunyikan atau menampilkan. Kalau posisi kurang pas, muncul peringatan merah di atas kotak kamera: terlalu dekat atau jauh, kepala terpotong, tangan keluar layar, geser ke tengah, atau ruangan terlalu gelap. Tips tiap level menyesuaikan kamera atau keyboard |
| Jurus gestur | **Dua telapak terbuka didorong ke depan** = SINAR, **lengan bersilang di depan dada** = PERISAI (memantulkan peluru), **tarik kepalan ke samping dada, tahan, lalu tinju** = TINJU ROKET, **kepal di dekat mobil/robot kecil** = angkat, **buka tangan** = lempar |
| Keyboard | P1: A/D/W/S gerak, J/K tinju, L sinar, I perisai, U roket, G angkat/lempar. P2 (versus): panah, N/M, V, B, H, Y. F foto, P panduan, Enter ulang, Esc menu. Tinju dan roket dari keyboard otomatis membidik musuh terdekat |
| Kampanye | Habisi semua gelombang musuh sebelum kota tinggal di bawah 45%. Bintang 1 = menang, bintang 2 dan 3 = kota tetap utuh. Mecha diperbaiki sedikit di antara gelombang dan sebelum bos |
| Garasi & hasil | Pilih mecha (GARUDA seimbang, BANTENG berat, KILAT gesit) dan 6 warna. Setelah level: PUTAR ULANG 10 detik terakhir dengan kamera sinematik, FOTO (F) dengan watermark |

Pertama kali butuh internet untuk mengunduh three.js, Rapier & MediaPipe; kamera tetap diproses di komputer sendiri.

### TANGAN KOSMIK (game pendekar penyihir 3D, versi web)
Berdiri di padang senja, bentuk segel dengan jari di depan kamera, isi tenaganya, lalu lepaskan satu dari sepuluh jurus untuk meruntuhkan pagoda, benteng, pulau melayang, dan gedung tinggi. Bangunan pecah per potongan dengan fisika 3D (three.js + Rapier), dan pemainnya bisa berjalan, terbang menembus awan, lalu mendarat di atap gedung. Mode TANTANGAN (dua latihan + 9 babak dengan waktu dan bintang) dan BEBAS (bangunan tumbuh lagi). Babak Nusantara terbuka sejak awal: Gedung DPR/MPR, dapur SPPG Badan Gizi Nasional, dan Koperasi Merah Putih (nama hanya latar khayalan, tanpa lambang resmi). Tiap jurus diserukan dalam bahasa Jepang dengan kanji bergaya anime di layar, dan efeknya memakai rekaman yang ditumpuk dengan suara buatan browser (dibuat dengan ElevenLabs, ada di `web/kosmik/suara/` dan `web/kosmik/jurus/suara/`).

```bash
./retrolens.sh web kosmik   # atau ./retrolens.sh web lalu pilih 4; alamatnya http://localhost:8765/web/kosmik/
```

| Tombol | Segel | Jurus | Seruan |
|---|---|---|---|
| `1` | Jempol dan kelingking diacungkan (🤙), tiga jari lain dilipat, lalu buka telapaknya atau dorong | **Infinity (Mugen)**: puing berhenti dan melayang di depanmu, lalu terlempar semuanya | 無下限呪術「無限」, Mukagen Jujutsu: Mugen |
| `2` | Kepalan tangan, lalu buka genggamannya | **Blue (Ao)**: pusaran biru menarik semuanya ke satu titik, lalu meledak | 術式順転「蒼」, Jutsushiki Junten: Ao |
| `3` | Telunjuk saja, lalu dorong | **Red (Aka)**: cahaya merah yang menolak dan meledak di sasaran | 術式反転「赫」, Jutsushiki Hanten: Aka |
| `4` | Ujung jempol bertemu telunjuk, lalu jentikkan | **Hollow Purple (Murasaki)**: bola ungu raksasa menyusur tanah, menggali parit, dan melenyapkan apa pun yang dilewatinya | 虚式「茈」, Kyoshiki: Murasaki |
| `5` | Telunjuk dan jari tengah disilangkan, tahan | **Unlimited Void (Muryōkūsho)**: langit menjadi ruang tanpa batas, bintang jatuh mengikuti bidikan, lalu langitnya pecah | 領域展開「無量空処」, Ryōiki Tenkai: Muryōkūsho |
| `6` | Kedua telapak terbuka bersamaan, lalu dorong | **Falling Blossom Emotion**: kubah emas menangkis puing, lalu kelopaknya mencari bangunan terdekat | 秘伝「落花の情」, Hiden: Rakka no Jō |
| `7` | Telunjuk dan jari tengah seperti huruf V, sapukan seperti menarik garis, lalu berhenti sebentar | **Ratio**: garisnya diukur di layar, lalu semua yang dilewatinya terbelah di titik 7 : 3 | 十劃呪法, Tōkaku Juhō |
| `8` | Kedua tangan mengepal sama tinggi, hantamkan ke depan | **Black Flash (Kokusen)**: petir hitam, waktu membeku sekejap, baru hentakannya datang | 黒閃, Kokusen |
| `9` | Telunjuk, jari tengah, dan jari manis, lalu dorong | **Meteor**: batu raksasa menembus awan dan meninggalkan kawah (jeda 6 detik) | 極ノ番「隕」, Goku no Ban: In |
| `0` | Dua jari di kedua tangan sekaligus, tahan | **Malevolent Shrine (Fukuma Mizushi)**: kuil raksasa bangkit di belakang kota dan sayatannya memotong semuanya | 領域展開「伏魔御厨子」, Ryōiki Tenkai: Fukuma Mizushi |

Tahan segel sampai lingkaran bidik terisi setidaknya setengah, lalu lepaskan dengan gerakan di tabel. Blue di satu tangan dan Red di tangan lain, dekatkan = Hollow Purple yang lebih besar. Tanpa kamera: arahkan dengan tetikus, tahan tombol jurusnya, lepas untuk menembak (Ratio: tahan `7` sambil menggerakkan tetikus). Kalau laptop terasa berat, pilih grafis Sedang atau Hemat di Pengaturan.

**Menggeser pandangan:** buka satu telapak ke arah kamera, lalu geser tangan. Pandangan ikut seperti menggeser layar HP, dan terus berputar selama telapak ditahan di dekat tepi gambar kamera. Satu telapak tidak pernah memulai jurus. Bisa juga dengan `A` dan `D`, atau dekatkan tetikus ke tepi layar. **Berjalan dan terbang:** `W` maju, `S` mundur, `Spasi` naik, `Shift` turun. **Tombol lain:** `V` sudut pandang, `M` suara, `F` layar penuh, `R` ulang, `Esc` jeda.

Berjalan dan terbang hanya ada di game ini. Di ENAM SEGEL telapaknya berhenti sebentar dulu, baru digeser ke kiri atau kanan. Mesin TANGAN KOSMIK ada di `web/kosmik/jurus/`, terpisah dari `web/jurus/` yang dipakai ENAM SEGEL.

Nama dan seruan jurusnya mengikuti *Jujutsu Kaisen* karya Gege Akutami; ini game buatan penggemar, tidak resmi dan tidak terkait dengan pemegang haknya.

### ENAM SEGEL (game pendekar ninja 3D, versi web)
Padang rumput pagi, tangan berbalut kain, dan enam segel. Rangkai dua atau tiga segel di depan kamera, lalu buka telapak ke arah sasaran. Urutan yang berbeda memanggil jurus yang berbeda. Mode TANTANGAN (latihan + 8 babak) dan BEBAS, sudut pandang dari mata atau dari belakang bahu.

```bash
./retrolens.sh web ninja   # atau ./retrolens.sh web lalu pilih 5; alamatnya http://localhost:8765/web/ninja/
```

| Tombol | Segel | Bentuk tangan |
|---|---|---|
| `1` | Batu | Kepal |
| `2` | Jarum | Telunjuk saja |
| `3` | Bilah | Telunjuk + jari tengah renggang (V) |
| `4` | Tanduk | Telunjuk + kelingking |
| `5` | Simpul | Telunjuk + jari tengah disilangkan |
| `6` | Tetes | Ujung jempol bertemu telunjuk |

| Urutan | Jurus | Seruan |
|---|---|---|
| Jarum, Bilah (`2 3`) | **Lidah Bara**: semburan api mengikuti arah tangan, bisa disapukan | 紅蓮の舌, Guren no Shita |
| Bilah, Jarum (`3 2`) | **Palu Petir**: langit menghantam sasaran lalu merambat ke bangunan terdekat | 雷槌, Raitsui |
| Tanduk, Bilah (`4 3`) | **Sabit Angin**: bangunan terpotong, bagian atasnya meluncur jatuh | 烈風鎌, Reppūgama |
| Tetes, Simpul, Bilah (`6 5 3`) | **Ombak Mengamuk**: ombak setinggi rumah menyapu padang | 怒濤大波, Dotō Ōnami |
| Batu, Tanduk, Batu (`1 4 1`) | **Tinju Bumi**: tinju batu raksasa dari bawah tanah | 大地の拳, Daichi no Kobushi |
| Simpul, Batu, Simpul (`5 1 5`) | **Kembar Bayangan**: kembaranmu menirukan jurus berikutnya selama 14 detik | 双影陣, Sōeijin |

Rangkaian yang cepat langsung bertenaga penuh. Tanpa kamera: tekan angka sesuai urutan lalu klik sasaran, `X` membatalkan. Tombol lain sama dengan TANGAN KOSMIK.

### Rekam gestur (menyetel kepekaan)
Tekan **k** untuk mulai/berhenti merekam titik-titik tangan (tanpa video) ke `hasil/gestur_*.jsonl`. Sambil merekam, lakukan gerakan yang biasa kamu pakai: mencubit-membuka, mengepal-membuka, menghentak, memukul ke depan. Lalu jalankan

```bash
venv/bin/python gestur.py            # rekaman terbaru
venv/bin/python gestur.py hasil/gestur_XXXX.jsonl
```

Hasilnya laporan kepekaan (juga disimpan sebagai `_laporan.txt`): angka yang disarankan untuk `CUBIT_TUTUP`/`CUBIT_BUKA` (ketapel.py, menara.py), batas kepal, `LEMPAR_KECEPATAN` (kekuatan.py), `PUKUL_CEPAT`/`PUKUL_MEMBESAR` (tinju.py), dibandingkan dengan nilai sekarang.

### Lensa
- **Lensa Kotak:** Gunakan ujung telunjuk dan jempol dari **kedua** tangan Anda (total 4 jari). Portal persegi empat terbentuk di antara keempat jari, dan efek filter muncul di dalamnya.
- **Lensa Segitiga:** Dengan dua tangan, **pertemukan ujung kedua telunjuk** di atas dan **renggangkan kedua jempol** di bawah, seperti membentuk segitiga. Portal segitiga terbentuk di antara ketiga titik itu.
- **Lensa Bulat:** Cukup **satu** tangan: buka jempol dan telunjuk seperti huruf C.
- **Mode 2 Lensa (`m`):** Setiap tangan membuat lensa bulat sendiri dengan filter berbeda. Lensa kiri diganti dengan `n`/`p`, lensa kanan dengan `.`/`,`, atau lewat gestur di tangan masing-masing.

### Gestur
| Gestur | Fungsi |
|---|---|
| **Cubit** (ujung jempol + telunjuk ditempelkan cepat) dengan tangan **kanan** | Filter berikutnya |
| **Cubit** dengan tangan **kiri** | Filter sebelumnya |
| **Jentik jari** dengan tangan **kanan** / **kiri** | Filter berikutnya / sebelumnya |
| Ujung jempol + kelingking bersentuhan | Filter berikutnya |
| Kepal tangan, jempol ke **atas** / ke **bawah** | Kekuatan filter naik / turun (tahan untuk mengulang). Tidak aktif di mode Poke, pakai `+`/`-` |
| Tanda **V** dengan **dua tangan**, tahan 1,5 detik (ada lingkaran progres) | Foto dengan hitung mundur 3 detik |

### Keyboard
| Tombol | Fungsi |
|---|---|
| `s` / `t` | Foto langsung / foto dengan timer 3 detik |
| `r` | Mulai / berhenti merekam video |
| `g` | Rekam GIF boomerang 3 detik |
| `n` `p` / `.` `,` | Ganti filter (lensa kiri / lensa kanan) |
| `+` `-` | Kekuatan filter (1-5) |
| `m` | Mode lensa: kotak atau 2 lensa bulat |
| `w` | Filter wajah: kacamata pixel, mata laser, kumis |
| `f` | Layar penuh |
| `v` | Suara on/off |
| `e` | Mode hemat (deteksi di resolusi kecil supaya lebih lancar) |
| `b` | Pintasan ke mode POKE / kembali ke FILTER |
| `x` | Hapus semua makhluk |
| `l` | Tangan listrik |
| `d` | Debug tangan: tampilkan apa yang terbaca (KEPAL / TERBUKA / TANDA V) |
| `h` | Sembunyikan teks bantuan |
| `q` / Esc | Keluar (atau `./retrolens.sh off`) |

Foto, video, dan GIF tersimpan di folder `hasil/`, tanpa teks bantuan dan menu.

### Mode Poke
- **Pegang bola:** kepalkan tangan (minimal 3 jari terlipat, posisi jempol bebas), bola muncul di genggaman. Kalau tidak muncul, tekan `d` untuk melihat apa yang terbaca dari tanganmu.
- **Lempar:** buka tangan sambil mengayun. Bola terbang mengikuti kecepatan tanganmu, lalu saat membentur tepi layar bola terbuka dan **makhluk muncul**, tampil di belakang badanmu.
- **Tangkap:** lempar bola ke makhluk yang sedang tampil. Bola bergoyang 3 kali, lalu *Tertangkap!* (atau makhluknya lolos).
- **Petir:** makhluk bertipe LISTRIK sesekali menyambar tangan terdekat. Tombol `l` membuat jari-jarimu mengeluarkan listrik.
- **Filter lensa MONSTER-DEX:** memindai isi lensa dan menampilkan data (nama, tipe, HP, LV, jurus). Arahkan lensa ke makhluk untuk melihat datanya.
- **Filter lensa GAMEBOY:** 4 warna hijau layar Game Boy klasik.

**Gambar bola & makhluk** diambil dari folder `sprites/` (PNG/JPG). File yang namanya mengandung `ball` jadi bola, file lain jadi makhluk dengan nama dari nama file (`pikachu1.jpg` -> PIKACHU). Tipe ditebak dari warna gambar, dan latar putih dihapus otomatis. Folder ini tidak ikut ter-commit (lihat `.gitignore`). Kalau folder kosong, dipakai desain bawaan. Pengaturannya ada di bagian atas `poke.py`.

---
**Catatan:** Pastikan ruangan memiliki pencahayaan yang cukup agar deteksi tangan dari kamera dapat bekerja dengan optimal.
  