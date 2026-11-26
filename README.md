# Retrolens - Hand Tracking Filter & Portal

Aplikasi filter kamera interaktif menggunakan gesture tangan (hand tracking) dengan MediaPipe dan OpenCV. Anda dapat membuat "portal" dengan jari Anda yang akan menerapkan berbagai filter menarik (Mono, Dual-Tone, Pixelate, Invert, Sepia, Blur, Thermal, Sketch, Glitch, Neon, Galaxy, VHS, ASCII, Kaleidoskop, Kartun).

## Kredit
- **Retrolens versi awal** (portal 4 jari dan 11 filter pertama) dibuat oleh [kurtubi01](https://github.com/kurtubi01/hand_tracking).
- **Dikembangkan lebih lanjut oleh [Sam](https://github.com/SamDePaull):** script on/off, dukungan kamera HP/iPhone, lensa bulat & mode 2 lensa, 4 filter baru, kekuatan filter, filter wajah, foto/video/GIF, kamera virtual, suara efek, dan lainnya.

## Persyaratan Sistem
- Python 3.7 atau lebih baru
- Webcam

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
./retrolens.sh on 1                                # iPhone (Continuity Camera), DroidCam, atau Iriun; coba 1, 2, 3
./retrolens.sh on http://192.168.1.5:8080/video    # stream Wi-Fi dari aplikasi seperti IP Webcam (Android)
```
Tidak tahu nomornya? Jalankan `./retrolens.sh kamera`. Perintah ini menampilkan potret dari setiap kamera yang terdeteksi beserta nomornya.

Untuk mengganti kamera bawaan secara permanen, ubah `CAMERA = 0` di bagian atas `main.py`.

### Kamera Virtual (Zoom / Google Meet)
```bash
./retrolens.sh on --virtual      # atau: ./retrolens.sh on 1 --virtual
```
Butuh [OBS Studio](https://obsproject.com) versi 30 atau lebih baru. Buka OBS sekali, klik **Start Virtual Camera**, izinkan System Extension di System Settings, lalu tutup OBS. Setelah itu pilih **OBS Virtual Camera** sebagai kamera di Zoom / Meet.

### Mengubah Warna & Pengaturan
Semua warna (garis lensa, glow, teks, warna filter) dan pengaturan gestur ada di bagian **PENGATURAN** di atas `main.py`. Warna memakai urutan **BGR**, bukan RGB.

## Cara Install dan Menjalankan (Manual)

### 1. Clone Repository
Pertama, clone repository ini ke komputer Anda dan masuk ke foldernya (ganti URL dengan link repository GitHub Anda):
```bash
git clone <URL_GITHUB_ANDA>
cd <NAMA_FOLDER_REPO>
```

### 2. Buat Virtual Environment (Opsional tapi Sangat Disarankan)
Gunakan virtual environment agar dependencies (library) tidak bentrok dengan project Python lainnya di komputer Anda.
```bash
# Untuk Windows
python -m venv venv
venv\Scripts\activate

# Untuk macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
Install semua library Python yang dibutuhkan dengan menjalankan perintah berikut:
```bash
pip install -r requirements.txt
```

Atau jika Anda ingin menginstallnya secara manual satu per satu:
```bash
pip install opencv-python mediapipe numpy pillow
```

### 4. Pastikan Model MediaPipe Tersedia
Aplikasi ini membutuhkan file model dari MediaPipe:
1. `hand_landmarker.task` (Untuk mendeteksi titik pada tangan)
2. `selfie_segmenter.tflite` (Untuk filter Galaxy / memisahkan background)
3. `face_landmarker.task` (Untuk filter wajah; diunduh otomatis oleh `./retrolens.sh on` kalau belum ada)

Jika file tersebut belum ada, pastikan untuk meletakkannya di dalam folder yang sama dengan file `main.py`.

### 5. Jalankan Aplikasi
Jalankan script utamanya dengan mengetik:
```bash
python main.py
```
*(Gunakan `python3 main.py` jika Anda menggunakan macOS/Linux dan tidak menggunakan virtual environment)*

## Cara Penggunaan Fitur

### Lensa
- **Lensa Kotak:** Gunakan ujung telunjuk dan jempol dari **kedua** tangan Anda (total 4 jari). Portal persegi empat terbentuk di antara keempat jari, dan efek filter muncul di dalamnya.
- **Lensa Bulat:** Cukup **satu** tangan: buka jempol dan telunjuk seperti huruf C.
- **Mode 2 Lensa (`m`):** Setiap tangan membuat lensa bulat sendiri dengan filter berbeda. Lensa kiri diganti dengan `n`/`p`, lensa kanan dengan `.`/`,`, atau lewat gestur di tangan masing-masing.

### Gestur
| Gestur | Fungsi |
|---|---|
| Ujung jempol + kelingking bersentuhan (atau kedua ujung telunjuk) | Filter berikutnya |
| Ujung jempol + jari tengah bersentuhan (telunjuk tetap terbuka) | Filter sebelumnya |
| Kepal tangan, jempol ke **atas** / ke **bawah** | Kekuatan filter naik / turun (tahan untuk mengulang) |
| Tanda **V** (peace) | Foto dengan hitung mundur 3 detik |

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
| `h` | Sembunyikan teks bantuan |
| `q` / Esc | Keluar (atau `./retrolens.sh off`) |

Foto, video, dan GIF tersimpan di folder `hasil/`, tanpa teks bantuan dan menu.

---
**Catatan:** Pastikan ruangan memiliki pencahayaan yang cukup agar deteksi tangan dari kamera dapat bekerja dengan optimal.
  