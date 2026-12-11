import argparse
import math
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import cv2
import mediapipe as mp
import numpy as np

import agen
import balon
import benang
import bom
import drone
import efek
import ekspresi
import games
import gestur
import gitar
import gurita
import hati
import hockey
import jari
import kabur
import kekuatan
import ketapel
import kucing
import kuis
import lap
import menara
import nyamuk
import pahlawan
import panggung
import piano
import poke
import raja
import tinju
import tumpuk

# =====================================================================
# PENGATURAN - ubah nilai di sini sesuai selera
# =====================================================================

# Sumber kamera:
#   "mac"                     = kamera bawaan Mac (dicari lewat namanya, jadi tidak tertukar dengan iPhone)
#   "iphone"                  = kamera iPhone (Continuity Camera)
#   0, 1, 2, ...              = nomor kamera langsung (lihat daftarnya: ./retrolens.sh kamera)
#   "http://IP-HP:8080/video" = stream dari aplikasi kamera di HP lewat Wi-Fi
# Bisa juga dipilih tanpa edit kode: ./retrolens.sh on cam (Mac) | ./retrolens.sh on cam 1 (iPhone)
CAMERA = "mac"

# Warna memakai urutan BGR (Biru, Hijau, Merah), BUKAN RGB.
# Contoh: merah = (0, 0, 255), biru = (255, 0, 0). Hex #FF66CC -> (0xCC, 0x66, 0xFF).
WARNA = {
    "garis_lensa":     (255, 255, 255),  # garis tepi lensa
    "glow":            (0, 255, 255),    # partikel di tepi lensa
    "titik_jari":      (255, 255, 0),    # titik di ujung jempol & telunjuk
    "teks_lensa":      (255, 255, 255),  # nama filter di atas lensa
    "teks_info":       (255, 255, 255),  # tulisan bantuan di kiri atas
    "menu_aktif":      (0, 255, 255),    # filter aktif di menu bawah
    "menu_lain":       (170, 170, 170),  # filter lain di menu bawah
    "dualtone_terang": (0, 165, 255),    # DUAL-TONE bagian terang (oranye)
    "dualtone_gelap":  (147, 20, 255),   # DUAL-TONE bagian gelap (pink)
    "neon":            (255, 255, 0),    # garis NEON (cyan)
    "galaxy_bg":       (30, 10, 40),     # latar GALAXY (ungu luar angkasa)
    "ascii":           (0, 255, 0),      # huruf ASCII (hijau terminal)
    "kumis":           (25, 35, 55),     # filter wajah KUMIS (cokelat tua)
}
TEBAL_GARIS_LENSA = 2
THERMAL_COLORMAP = cv2.COLORMAP_JET  # coba juga: COLORMAP_INFERNO, COLORMAP_OCEAN, COLORMAP_HOT

# Gestur & lensa
JEDA_GANTI_FILTER = 0.6  # detik minimal antar aksi gestur (supaya tidak lompat-lompat)
GESTUR_TAHAN = 0.2       # detik gestur harus ditahan sebelum dianggap (cegah terpicu tak sengaja)
V_TAHAN = 1.5            # detik tanda V dengan DUA tangan harus ditahan sebelum timer foto mulai
JARAK_SENTUH = 0.35      # jari dianggap "menyentuh" kalau jaraknya < ini x ukuran tangan
LENSA_BULAT_MIN = 0.5    # 1 tangan: jempol & telunjuk harus terbuka minimal ini x ukuran tangan
SEGITIGA_JEMPOL_MIN = 0.8  # lensa segitiga: kedua jempol harus merenggang minimal ini x ukuran tangan
CUBIT_WAKTU = 0.5        # cubit: jempol & telunjuk harus menempel dalam waktu ini (detik) sejak masih terbuka.
                         # Perbesar kalau cubitan sering tidak terbaca, perkecil kalau sering terpicu sendiri.
JENTIK_WAKTU = 0.35      # jentikan: setelah jempol & jari tengah lepas, jari tengah harus terhentak ke telapak
                         # dalam waktu ini (detik). Perbesar kalau jentikan sering tidak terbaca.
LENSA_TAHAN = 0.4        # detik lensa tetap tampil saat jari sesaat tidak terdeteksi
KEKUATAN_AWAL = 3        # kekuatan filter 1-5 (3 = normal)

# Foto, video, GIF
FOLDER_HASIL = "hasil"
FPS_REKAM = 30
HITUNG_MUNDUR = 3        # detik timer foto (tombol t / gestur V)
GIF_DETIK = 3            # panjang rekaman GIF boomerang
GIF_FPS = 12
GIF_LEBAR = 480          # lebar GIF dalam piksel (kecil supaya mudah dikirim)

# Suara (macOS). Nama = suara di /System/Library/Sounds, atau path file audio sendiri.
SUARA_AKTIF = True
SUARA = {
    "lensa":    "Pop",
    "filter":   "Tink",
    "kekuatan": "Tink",
    "hitung":   "Morse",
    "foto":     "Shutter",
    "rekam":    "Submarine",
    "gif":      "Hero",
    "wajah":    "Bottle",
    "lempar":   "Blow",
    "buka":     "Glass",
    "goyang":   "Tink",
    "tangkap":  "Hero",
    "lepas":    "Basso",
    "petir":    "Funk",
    "potong":   "Pop",
    "bom":      "Basso",
    "lewat":    "Frog",
    "combo":    "Glass",
    "menang":   "Hero",
    "kalah":    "Basso",
    "seri":     "Purr",
    "pilih":    "Tink",
    "hapus":    "Blow",
    "makan":    "Pop",
    "ledak":    "Submarine",
    "padat":    "Purr",
    "pedas":    "Basso",
    "tembak":   "Pop",
    "pecah":    "Glass",
    "kaleng":   "Tink",
    "benar":    "Glass",
    "salah":    "Basso",
    "tarik":    "Tink",
    "rusak":    "Bottle",
    "robot":    "Funk",
    "bintang":  "Ping",
    "taruh":    "Pop",
    "pukul":    "Pop",
    "pantul":   "Tink",
    "gol":      "Glass",
}

# Watermark di pojok kanan bawah (ikut terekam di foto, video, GIF, dan kamera virtual)
WATERMARK = "github.com/SamDePaull  |  TikTok @hiddensamm_  |  IG @prima_sam"

# Performa: deteksi tangan/wajah di gambar yang diperkecil (tampilan tetap tajam).
MODE_HEMAT = True
LEBAR_DETEKSI = 640

# =====================================================================

HERE = os.path.dirname(os.path.abspath(__file__))
HASIL_DIR = os.path.join(HERE, FOLDER_HASIL)
WINDOW = "RETROLENS Pake Python"

FILTERS = ["MONO", "DUAL-TONE", "PIXELATE", "INVERT", "SEPIA", "BLUR", "THERMAL", "SKETCH",
           "GLITCH", "NEON", "GALAXY", "VHS", "ASCII", "KALEIDOSKOP", "KARTUN", "GAMEBOY", "MONSTER-DEX"]
FILTER_WAJAH = ["OFF", "KACAMATA", "LASER", "KUMIS"]

MODES = ["FILTER", "POKE", "JARI", "GITAR", "KEKUATAN", "EFEK", "DATE", "GAME"]
games.GAME_CLASSES["KETAPEL"] = ketapel.Ketapel
games.GAME_CLASSES["MENARA"] = menara.Menara
games.GAME_CLASSES["HOCKEY"] = hockey.Hockey
games.GAME_CLASSES["TINJU"] = tinju.Tinju
games.GAME_CLASSES["PIANO"] = piano.Piano
games.GAME_CLASSES["EKSPRESI"] = ekspresi.Ekspresi
games.GAME_CLASSES["PAHLAWAN"] = pahlawan.PahlawanEnergi
games.GAME_CLASSES["LAP"] = lap.Lap
games.GAME_CLASSES["GURITA"] = gurita.Gurita
games.GAME_CLASSES["DRONE"] = drone.Drone
games.GAME_CLASSES["KUCING"] = kucing.Kucing
games.GAME_CLASSES["BOM"] = bom.Bom
games.GAME_CLASSES["KABUR"] = kabur.Kabur
games.GAME_CLASSES["NYAMUK"] = nyamuk.Nyamuk
games.GAME_CLASSES["TUMPUK"] = tumpuk.Tumpuk
games.GAME_CLASSES["AGEN"] = agen.Agen
games.GAME_CLASSES["RAJA"] = raja.Raja
games.GAME_CLASSES["BALON"] = balon.Balon
GAMES = list(games.GAME_CLASSES)  # POTONG, RITME, SUIT, GAMBAR, MAKAN, PISTOL, HITUNG, KETAPEL, MENARA, HOCKEY, TINJU, PIANO, EKSPRESI, PAHLAWAN, LAP, GURITA, DRONE, KUCING, BOM, KABUR, NYAMUK, TUMPUK, AGEN, RAJA, BALON
# Tab DATE: permainan berdua untuk kencan (tampil di menu DATE, bukan di menu GAME)
DATE_CLASSES = {"BENANG": benang.BenangMerah, "KUIS": kuis.KuisKompak, "HATI": hati.HatiBerdua}
DATE_GAMES = list(DATE_CLASSES)
games.GAME_CLASSES.update(DATE_CLASSES)
SEMUA_GAME = GAMES + DATE_GAMES
LABEL_MENU = {"BENANG": "BENANG MERAH", "KUIS": "KUIS KOMPAK", "HATI": "HATI BERDUA", "LAP": "LAP KACA", "RAJA": "RAJA BILANG", "NYAMUK": "TEPUK NYAMUK", "BALON": "KEPALA BALON", "AGEN": "AGEN RAHASIA"}
PINK = (180, 105, 255)  # warna tab DATE

HELP_LENSA = [
    "Lensa: 2 tangan = kotak | telunjuk bertemu + jempol merenggang = segitiga | 1 tangan bentuk C = bulat | m = 2 lensa",
    "Gestur: CUBIT / JENTIK tangan kanan = filter maju, kiri = mundur | jempol+kelingking = maju | kepal+jempol atas/bawah = kekuatan",
    "Gestur: tanda V dengan DUA tangan, tahan 1,5 detik = foto timer",
]
HELP_MODE = {
    "FILTER": HELP_LENSA,
    "POKE": ["Kepal = pegang bola | buka tangan sambil mengayun = lempar | lempar ke makhluk = tangkap",
             "x = hapus makhluk | l = tangan listrik | +/- = kekuatan filter"] + HELP_LENSA[:1],
    "JARI": ["Tunjukkan tangan ke kamera: jari tegak = hijau, terlipat = merah",
             "Angka besar = jumlah jari tegak dari semua tangan (0-10)"],
    "GITAR": ["Tangan KIRI pilih chord: kepal = Em | 1 jari = C | 2 = G | 3 = Am | 4 = F | 5 = D",
              "Tangan KANAN: gerakkan telunjuk naik/turun melewati senar untuk menggenjreng"],
    "EFEK": ["Jempol bawah = hujan + petir | Love jari = hati | Love dua tangan = HUJAN CINTA MAX",
             "Metal = disko + laser | Telunjuk ke atas = petir jari | Dua telapak terbuka (tahan) = aura api",
             "Gestur yang sama dengan DUA tangan = versi MAX | efek latar tampil di belakang badan"],
    "KEKUATAN": ["Satu tangan MENUNJUK = kubus energi ikut ujung telunjuk",
                 "Tangan lain: KEPAL = partikel memadat jadi bola | buka lebar CEPAT = MELEDAK (kekuatan berganti)",
                 "Kepal sampai lingkaran penuh, lalu HENTAKKAN tangan = lempar bola energi"],
}
HELP_UMUM = [
    "Ganti mode: klik tombol di atas, atau cubit (jempol+telunjuk) di tombol | GAME = permainan | DATE = game berdua",
    "s foto | t timer | r rekam | g GIF | w wajah | f layar penuh | v suara | e hemat | d debug | k rekam gestur | h | q keluar",
]


# ---------------------------------------------------------------------
# Filter
# ---------------------------------------------------------------------

ASCII_CHARS = " .:-=+*#%@"
ASCII_CELL = 10

# Filter yang kekuatannya mengubah parameter; filter lain dicampur dengan gambar asli.
PARAM_FILTERS = {"BLUR", "PIXELATE", "GLITCH", "VHS", "KALEIDOSKOP", "GAMEBOY"}

# 4 warna hijau layar Game Boy klasik (BGR), dari paling gelap ke paling terang
GAMEBOY_PALETTE = np.array([(15, 56, 15), (48, 98, 48), (15, 172, 139), (15, 188, 155)], np.uint8)


def _make_ascii_glyphs():
    glyphs = []
    for ch in ASCII_CHARS:
        g = np.zeros((ASCII_CELL, ASCII_CELL), np.uint8)
        cv2.putText(g, ch, (1, ASCII_CELL - 2), cv2.FONT_HERSHEY_PLAIN, 0.75, 255, 1)
        glyphs.append(g)
    return np.stack(glyphs)


ASCII_GLYPHS = _make_ascii_glyphs()


def filter_vhs(roi, level=3):
    h, w = roi.shape[:2]
    if h < 4 or w < 8:
        return roi
    out = roi.copy()
    shift = max(1, w * level // 240)
    out[:, shift:, 2] = roi[:, :-shift, 2]  # warna merah "luber" ke samping
    hsv = cv2.cvtColor(out, cv2.COLOR_BGR2HSV)
    hsv[..., 1] = (hsv[..., 1] * 0.7).astype(np.uint8)  # warna sedikit luntur
    out = cv2.blur(cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR), (3, 1))
    out[::3] = (out[::3] * 0.6).astype(np.uint8)  # garis scan
    amp = 8 * level + 1
    noise = np.random.randint(-amp, amp, (h, w, 1), dtype=np.int16)
    out = np.clip(out.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    if np.random.random() < 0.1 * level:  # pita "tracking" yang bergeser
        y0, band = np.random.randint(0, h), max(2, h // 30)
        out[y0:y0 + band] = np.roll(out[y0:y0 + band], np.random.randint(-(w // 10) - 1, w // 10 + 1), axis=1)
    return out


def filter_ascii(roi):
    h, w = roi.shape[:2]
    c = ASCII_CELL
    rows, cols = h // c, w // c
    if rows == 0 or cols == 0:
        return roi
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, (cols, rows), interpolation=cv2.INTER_AREA)
    idx = small.astype(np.int32) * (len(ASCII_CHARS) - 1) // 255
    text = ASCII_GLYPHS[idx].transpose(0, 2, 1, 3).reshape(rows * c, cols * c)
    out = np.zeros_like(roi)
    color = np.array(WARNA["ascii"], np.float32) / 255
    out[:rows * c, :cols * c] = (text[..., None] * color).astype(np.uint8)
    return out


def filter_kaleidoskop(roi, t, level=3):
    h, w = roi.shape[:2]
    if h < 4 or w < 4:
        return roi
    rot = cv2.getRotationMatrix2D((w / 2, h / 2), (t * 10 * level) % 360, 1.3)
    src = cv2.warpAffine(roi, rot, (w, h), borderMode=cv2.BORDER_REFLECT)
    q = src[:(h + 1) // 2, :(w + 1) // 2]
    top = np.hstack([q, cv2.flip(q, 1)])
    return np.vstack([top, cv2.flip(top, 0)])[:h, :w]


def filter_kartun(roi):
    h, w = roi.shape[:2]
    if h < 16 or w < 16:
        return roi
    small = cv2.resize(roi, (w // 2, h // 2))
    for _ in range(2):
        small = cv2.bilateralFilter(small, 7, 60, 60)
    smooth = cv2.resize(small, (w, h))
    flat = np.clip((smooth.astype(np.int16) // 40) * 40 + 20, 0, 255).astype(np.uint8)
    gray = cv2.medianBlur(cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY), 7)
    edges = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 9, 4)
    return cv2.bitwise_and(flat, flat, mask=edges)


def filter_gameboy(roi, level=3):
    h, w = roi.shape[:2]
    block = 1 + level  # piksel besar khas layar kecil
    small = cv2.resize(roi, (max(1, w // block), max(1, h // block)), interpolation=cv2.INTER_AREA)
    gray = cv2.equalizeHist(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))
    gb = GAMEBOY_PALETTE[np.clip(gray.astype(np.int32) * 4 // 256, 0, 3)]
    return cv2.resize(gb, (w, h), interpolation=cv2.INTER_NEAREST)


def _raw_filter(roi, filter_name, x, y, mask_person, frame_galaxy, t, level, extra=None):
    if filter_name == "MONO":
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    elif filter_name == "INVERT":
        return cv2.bitwise_not(roi)
    elif filter_name == "BLUR":
        k = 8 * level + 1
        return cv2.GaussianBlur(roi, (k, k), 0)
    elif filter_name == "SEPIA":
        kernel = np.array([[0.272, 0.534, 0.131],
                           [0.349, 0.686, 0.168],
                           [0.393, 0.769, 0.189]])
        filtered = cv2.transform(roi, kernel)
        return np.clip(filtered, 0, 255).astype(np.uint8)
    elif filter_name == "DUAL-TONE":
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        _, mask_c = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
        filtered = np.zeros_like(roi)
        filtered[mask_c == 255] = WARNA["dualtone_terang"]
        filtered[mask_c == 0] = WARNA["dualtone_gelap"]
        return filtered
    elif filter_name == "PIXELATE":
        h_r, w_r = roi.shape[:2]
        block = 3 * level + 1
        if h_r > block and w_r > block:
            small = cv2.resize(roi, (w_r // block, h_r // block), interpolation=cv2.INTER_LINEAR)
            return cv2.resize(small, (w_r, h_r), interpolation=cv2.INTER_NEAREST)
    elif filter_name == "THERMAL":
        return cv2.applyColorMap(roi, THERMAL_COLORMAP)
    elif filter_name == "SKETCH":
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        inv = cv2.bitwise_not(gray)
        blur = cv2.GaussianBlur(inv, (21, 21), 0)
        sketch = cv2.divide(gray, 255 - blur, scale=256)
        return cv2.cvtColor(sketch, cv2.COLOR_GRAY2BGR)
    elif filter_name == "GLITCH":
        h_r, w_r = roi.shape[:2]
        shift = max(2, w_r * level // 60)
        glitch_roi = roi.copy()
        if w_r > shift:
            glitch_roi[:, :-shift, 2] = roi[:, shift:, 2]
            glitch_roi[:, shift:, 0] = roi[:, :-shift, 0]
        return glitch_roi
    elif filter_name == "NEON":
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 50, 150)
        neon = np.zeros_like(roi)
        neon[edges > 0] = WARNA["neon"]
        return cv2.dilate(neon, np.ones((3, 3), np.uint8), iterations=max(1, level - 2))
    elif filter_name == "GALAXY" and mask_person is not None and frame_galaxy is not None:
        bh, bw = roi.shape[:2]
        roi_mask = mask_person[y:y + bh, x:x + bw]
        roi_galaxy = frame_galaxy[y:y + bh, x:x + bw]
        bg_condition = (roi_mask == 0)
        filtered = roi.copy()
        filtered[bg_condition] = roi_galaxy[bg_condition]
        return filtered
    elif filter_name == "VHS":
        return filter_vhs(roi, level)
    elif filter_name == "ASCII":
        return filter_ascii(roi)
    elif filter_name == "KALEIDOSKOP":
        return filter_kaleidoskop(roi, t, level)
    elif filter_name == "KARTUN":
        return filter_kartun(roi)
    elif filter_name == "GAMEBOY":
        return filter_gameboy(roi, level)
    elif filter_name == "MONSTER-DEX":
        return poke.render_dex(roi, extra, t)  # extra = makhluk di dalam lensa (atau None = manusia)
    return roi


def apply_filter(roi, filter_name, x=0, y=0, mask_person=None, frame_galaxy=None, t=0.0, level=3, extra=None):
    """level 1-5: kekuatan filter. 3 = tampilan normal."""
    out = _raw_filter(roi, filter_name, x, y, mask_person, frame_galaxy, t, level, extra)
    if out.shape != roi.shape:
        out = cv2.resize(out, (roi.shape[1], roi.shape[0]))
    if filter_name not in PARAM_FILTERS and level < 3:
        a = level / 3  # kekuatan rendah: efek dicampur dengan gambar asli
        out = cv2.addWeighted(out, a, roi, 1 - a, 0)
    return out


def make_galaxy_bg(w=1920, h=1080):
    bg = np.zeros((h, w, 3), dtype=np.uint8)
    bg[:] = WARNA["galaxy_bg"]
    for _ in range(800):
        bg[np.random.randint(0, h), np.random.randint(0, w)] = (255, 255, 255)
    for _ in range(100):
        cv2.circle(bg, (np.random.randint(0, w), np.random.randint(0, h)), np.random.randint(2, 6),
                   (np.random.randint(150, 255), np.random.randint(100, 255), 255), -1)
    return bg


# ---------------------------------------------------------------------
# Gestur & lensa
# ---------------------------------------------------------------------
# Nomor titik tangan MediaPipe: 0 = pergelangan, 4 = ujung jempol, 5 = pangkal telunjuk,
# 8 = ujung telunjuk, 9 = pangkal jari tengah, 12 = ujung jari tengah, 16 = ujung jari manis,
# 20 = ujung kelingking.

def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def hand_size(p):
    # Jarak pergelangan -> pangkal jari tengah: patokan supaya gestur tidak bergantung resolusi kamera.
    return max(1.0, dist(p[0], p[9]))


def finger_out(p, tip, s):
    return dist(p[tip], p[0]) > 1.4 * s


def finger_in(p, tip, s):
    return dist(p[tip], p[0]) < 1.25 * s


FINGERS = ((8, 6), (12, 10), (16, 14), (20, 18))  # (ujung jari, sendi tengah): telunjuk..kelingking


def folded_count(p):
    """Jumlah jari (telunjuk-kelingking) yang terlipat. Tidak bergantung jarak/arah tangan ke kamera."""
    return sum(dist(p[tip], p[0]) < dist(p[pip], p[0]) for tip, pip in FINGERS)


def is_peace(p):
    """Tanda V: telunjuk & jari tengah tegak dan merenggang, jari manis & kelingking menekuk."""
    s = hand_size(p)
    return (finger_out(p, 8, s) and finger_out(p, 12, s) and finger_in(p, 16, s) and finger_in(p, 20, s)
            and dist(p[8], p[12]) > 0.45 * s)


def is_thumb_gesture(p, s):
    return dist(p[4], p[5]) > 0.8 * s and abs(p[4][1] - p[5][1]) > 0.5 * s


def is_fist(p, allow_thumb=False):
    """Kepalan: minimal 3 dari 4 jari terlipat. allow_thumb=True: posisi jempol bebas (dipakai di mode Poke)."""
    if folded_count(p) < 3:
        return False
    return allow_thumb or not is_thumb_gesture(p, hand_size(p))


def palm_center(p):
    pts = [p[i] for i in (0, 5, 9, 13, 17)]
    return (sum(q[0] for q in pts) / 5, sum(q[1] for q in pts) / 5)


def detect_gesture(hands, thumbs=True):
    """Kembalikan (gestur, nomor tangan). Gestur: 'maju', 'naik', 'turun', 'foto', atau None.
    'foto' hanya kalau DUA tangan sama-sama membentuk tanda V. Filter mundur lewat jentikan tangan kiri
    (lihat SnapDetector); jempol + jari tengah tidak dipakai di sini karena itu awal gerakan jentik.
    thumbs=False: kepalan + jempol tidak dipakai untuk kekuatan (mode Poke: kepalan = pegang bola)."""
    peace = [is_peace(p) for p in hands]
    if len(hands) >= 2 and peace[0] and peace[1]:
        return ("foto", 0)
    for i, p in enumerate(hands):
        s = hand_size(p)
        if peace[i]:
            continue  # tanda V satu tangan: abaikan (supaya tidak tertukar dengan gestur lain)
        if folded_count(p) >= 3:
            # Kepalan tangan: cek jempol ke atas / ke bawah
            if thumbs and dist(p[4], p[5]) > 0.8 * s:
                if p[4][1] < p[5][1] - 0.5 * s:
                    return ("naik", i)
                if p[4][1] > p[5][1] + 0.5 * s:
                    return ("turun", i)
            continue
        if not finger_out(p, 8, s):
            continue  # telunjuk menekuk: abaikan supaya tidak terpicu tak sengaja
        if dist(p[4], p[20]) < JARAK_SENTUH * s:
            return ("maju", i)
    return (None, None)


def hand_keys(hands, labels, frame_w):
    """'Left'/'Right' untuk tiap tangan. Pakai label MediaPipe; kalau kosong/kembar, pakai posisi di layar."""
    if len(set(labels)) == len(labels) and all(lab in ("Left", "Right") for lab in labels):
        return list(labels)
    return ["Right" if p[0][0] > frame_w / 2 else "Left" for p in hands]


class SnapDetector:
    """Jentikan jari: ujung jempol & jari tengah menempel, lalu dalam sekejap jari tengah terhentak ke telapak
    (terlipat) dan menjauh dari jempol. Tangan kanan = filter maju, tangan kiri = mundur."""

    def __init__(self):
        self.armed = {}  # 'Left'/'Right' -> (waktu terakhir jempol & jari tengah menempel, posisi ujung jari tengah)

    def update(self, hands, labels, now, frame_w):
        """Kembalikan daftar jentikan baru: (langkah +1/-1, nomor tangan, titik jentik)."""
        out = []
        keys = hand_keys(hands, labels, frame_w)
        for i, (p, key) in enumerate(zip(hands, keys)):
            s = hand_size(p)
            if dist(p[4], p[12]) < JARAK_SENTUH * s:
                self.armed[key] = (now, p[12])
                continue
            armed = self.armed.get(key)
            if armed is None:
                continue
            t0, tip0 = armed
            if now - t0 > JENTIK_WAKTU:
                del self.armed[key]
                continue
            middle_folded = dist(p[12], p[0]) < dist(p[10], p[0])
            moved = dist(p[12], tip0)
            fast = moved / max(now - t0, 1 / 60) > 3.0 * s  # terhentak cepat, bukan dilipat pelan
            if middle_folded and fast and dist(p[4], p[12]) > 0.5 * s and moved > 0.35 * s:
                out.append((1 if key == "Right" else -1, i, ((p[4][0] + tip0[0]) / 2, (p[4][1] + tip0[1]) / 2)))
                del self.armed[key]
        for key in list(self.armed):
            if key not in keys:
                del self.armed[key]
        return out


class PinchDetector:
    """Cubit cepat: ujung jempol & telunjuk yang tadinya terbuka menempel dalam sekejap.
    Tangan kanan = filter maju, tangan kiri = mundur. Satu cubitan = satu langkah: jari harus dibuka lagi dulu."""

    def __init__(self):
        self.open_at = {}   # 'Left'/'Right' -> waktu terakhir jempol & telunjuk jelas terbuka
        self.closed = set()  # tangan yang sedang mencubit (sudah dihitung)

    def update(self, hands, labels, now, frame_w, skip=()):
        """Kembalikan daftar cubitan baru: (langkah +1/-1, nomor tangan, titik cubit).
        skip = nomor tangan yang sedang menunjuk tombol (cubitan itu untuk klik tombol)."""
        out = []
        keys = hand_keys(hands, labels, frame_w)
        for i, (p, key) in enumerate(zip(hands, keys)):
            s = hand_size(p)
            d = dist(p[4], p[8])
            if d > LENSA_BULAT_MIN * s:
                self.open_at[key] = now
                self.closed.discard(key)
                continue
            if d > 0.3 * s or key in self.closed:
                continue
            self.closed.add(key)
            if i in skip or now - self.open_at.get(key, -1e9) > CUBIT_WAKTU:
                continue  # sedang klik tombol, atau jari menutup pelan-pelan
            if dist(p[4], p[12]) < JARAK_SENTUH * s:
                continue  # jempol juga menempel jari tengah: itu awal jentikan
            if folded_count(p) >= 4 or dist(p[8], p[0]) < 1.15 * dist(p[5], p[0]):
                continue  # kepalan (ujung telunjuk masuk ke telapak), bukan cubitan
            out.append((1 if key == "Right" else -1, i, ((p[4][0] + p[8][0]) / 2, (p[4][1] + p[8][1]) / 2)))
        for key in list(self.open_at):
            if key not in keys:
                del self.open_at[key]
                self.closed.discard(key)
        return out


def detect_lens(hands):
    """2 tangan -> ('kotak', 4 sudut), atau ('segitiga', 3 sudut) kalau kedua telunjuk bertemu dan kedua jempol
    merenggang; 1 tangan dengan jempol & telunjuk terbuka -> ('bulat', [cx, cy, r])."""
    if len(hands) >= 2:
        a, b = hands[0], hands[1]
        s = (hand_size(a) + hand_size(b)) / 2
        if dist(a[8], b[8]) < JARAK_SENTUH * 1.3 * s and dist(a[4], b[4]) > SEGITIGA_JEMPOL_MIN * s:
            apex = ((a[8][0] + b[8][0]) / 2, (a[8][1] + b[8][1]) / 2)
            base = sorted([a[4], b[4]])
            tri = np.array([apex, base[0], base[1]], np.float32)
            if abs(cv2.contourArea(tri)) > 0.3 * s * s:  # bukan segitiga gepeng
                return ("segitiga", tri)
        pts = sorted([hands[0][4], hands[0][8], hands[1][4], hands[1][8]], key=lambda q: q[1])
        top, bottom = sorted(pts[:2]), sorted(pts[2:])
        return ("kotak", np.array([top[0], top[1], bottom[1], bottom[0]], np.float32))
    if len(hands) == 1:
        p = hands[0]
        d = dist(p[4], p[8])
        if d > LENSA_BULAT_MIN * hand_size(p):
            center = ((p[4][0] + p[8][0]) / 2, (p[4][1] + p[8][1]) / 2)
            return ("bulat", np.array([center[0], center[1], d / 2], np.float32))
    return None


def assign_slots(hands, frame_w):
    """Mode 2 lensa: tangan paling kiri di layar = lensa 'A', paling kanan = 'B'."""
    if len(hands) >= 2:
        order = sorted(range(len(hands)), key=lambda i: hands[i][0][0])
        slots = [None] * len(hands)
        slots[order[0]], slots[order[-1]] = "A", "B"
        return slots
    if len(hands) == 1:
        return ["A" if hands[0][0][0] < frame_w / 2 else "B"]
    return []


def detect_lenses(hands, dual, frame_w):
    """Kembalikan {slot: lensa}. Mode biasa hanya memakai slot 'A'."""
    if not dual:
        lens = detect_lens(hands)
        return {"A": lens} if lens is not None else {}
    found = {}
    for p, slot in zip(hands, assign_slots(hands, frame_w)):
        lens = detect_lens([p])
        if slot is not None and lens is not None:
            found[slot] = lens
    return found


def smooth_lens(prev, new, frame_w):
    """Redam getaran kecil, tapi tetap ikut cepat kalau tangan bergerak jauh."""
    if prev is None or prev[0] != new[0]:
        return new
    move = float(np.abs(new[1] - prev[1]).mean())
    a = min(1.0, 0.3 + move / (0.02 * frame_w))
    return (new[0], prev[1] * (1 - a) + new[1] * a)


def lens_bbox(lens):
    kind, data = lens
    if kind != "bulat":
        return (float(data[:, 0].min()), float(data[:, 1].min()), float(data[:, 0].max()), float(data[:, 1].max()))
    return (data[0] - data[2], data[1] - data[2], data[0] + data[2], data[1] + data[2])


def draw_lens(img, lens, filter_name, mask_person=None, frame_galaxy=None, t=0.0, level=3, extra=None):
    h, w = img.shape[:2]
    kind, data = lens
    if kind != "bulat":  # kotak / segitiga
        poly = data.astype(np.int32)
        x, y, bw, bh = cv2.boundingRect(poly)
    else:
        cx, cy, r = int(data[0]), int(data[1]), max(5, int(data[2]))
        x, y, bw, bh = cx - r, cy - r, 2 * r + 1, 2 * r + 1
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + bw), min(h, y + bh)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return

    roi = img[y0:y1, x0:x1].copy()
    filtered = apply_filter(roi, filter_name, x0, y0, mask_person, frame_galaxy, t, level, extra)

    mask = np.zeros(roi.shape[:2], np.uint8)
    if kind != "bulat":
        cv2.fillPoly(mask, [(poly - [x0, y0]).astype(np.int32)], 255)
    else:
        cv2.circle(mask, (cx - x0, cy - y0), r, 255, -1)
    img[y0:y1, x0:x1] = np.where(mask[..., None] == 255, filtered, roi)

    # Garis tepi + partikel glow
    if kind != "bulat":
        cv2.polylines(img, [poly], True, WARNA["garis_lensa"], TEBAL_GARIS_LENSA)
        for i in range(len(poly)):
            p1, p2 = poly[i], poly[(i + 1) % len(poly)]
            for _ in range(5):
                a = np.random.random()
                px = int(p1[0] * a + p2[0] * (1 - a)) + np.random.randint(-15, 15)
                py = int(p1[1] * a + p2[1] * (1 - a)) + np.random.randint(-15, 15)
                cv2.circle(img, (px, py), np.random.randint(1, 4), WARNA["glow"], -1)
        label_at = (x, y - 10)
    else:
        cv2.circle(img, (cx, cy), r, WARNA["garis_lensa"], TEBAL_GARIS_LENSA)
        for _ in range(20):
            ang = np.random.random() * 2 * math.pi
            rr = r + np.random.randint(-15, 15)
            cv2.circle(img, (int(cx + rr * math.cos(ang)), int(cy + rr * math.sin(ang))),
                       np.random.randint(1, 4), WARNA["glow"], -1)
        label_at = (cx - r, cy - r - 10)

    label_at = (max(0, label_at[0]), max(20, label_at[1]))
    put_text(img, f"PORTAL: {filter_name}", label_at, 1.5, WARNA["teks_lensa"], 2, cv2.FONT_HERSHEY_PLAIN)


# ---------------------------------------------------------------------
# Filter wajah
# ---------------------------------------------------------------------
# Nomor titik wajah MediaPipe: 33/133 & 362/263 = sudut mata, 0 = bibir atas,
# 2 = bawah hidung, 61/291 = sudut mulut.

def _make_glasses_sprite():
    # Kacamata pixel-art. 1 = hitam, 2 = kilau putih.
    m = np.zeros((6, 28), np.uint8)
    m[0, :] = 1
    m[1, 1:27] = 1
    for x0 in (2, 15):
        m[2:4, x0:x0 + 11] = 1
        m[4, x0 + 1:x0 + 10] = 1
        m[5, x0 + 2:x0 + 9] = 1
        m[2, x0 + 2] = m[2, x0 + 3] = m[3, x0 + 3] = m[3, x0 + 4] = 2
    sprite = np.zeros((6, 28, 4), np.uint8)
    sprite[m == 1] = (15, 15, 15, 255)
    sprite[m == 2] = (255, 255, 255, 255)
    return sprite


def _make_mustache_sprite():
    s = np.zeros((70, 200, 4), np.uint8)
    col = tuple(WARNA["kumis"]) + (255,)
    cv2.ellipse(s, (68, 32), (46, 17), 12, 0, 360, col, -1, cv2.LINE_AA)
    cv2.ellipse(s, (132, 32), (46, 17), -12, 0, 360, col, -1, cv2.LINE_AA)
    cv2.ellipse(s, (24, 22), (17, 14), 0, 60, 330, col, 9, cv2.LINE_AA)
    cv2.ellipse(s, (176, 22), (17, 14), 0, -150, 120, col, 9, cv2.LINE_AA)
    return s


GLASSES_SPRITE = _make_glasses_sprite()
MUSTACHE_SPRITE = _make_mustache_sprite()


def _affine(scale, angle, anchor, target):
    c, s = math.cos(angle) * scale, math.sin(angle) * scale
    return np.array([[c, -s, target[0] - (c * anchor[0] - s * anchor[1])],
                     [s, c, target[1] - (s * anchor[0] + c * anchor[1])]], np.float32)


def paste_sprite(img, sprite, M, interp=cv2.INTER_NEAREST):
    """Tempel gambar RGBA ke img dengan transformasi M (geser, putar, perbesar)."""
    h, w = img.shape[:2]
    sh, sw = sprite.shape[:2]
    corners = np.array([[0, 0, 1], [sw, 0, 1], [0, sh, 1], [sw, sh, 1]], np.float32) @ M.T
    x0, y0 = np.floor(corners.min(0)).astype(int)
    x1, y1 = np.ceil(corners.max(0)).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    M2 = M.copy()
    M2[0, 2] -= x0
    M2[1, 2] -= y0
    warped = cv2.warpAffine(sprite, M2, (x1 - x0, y1 - y0), flags=interp,
                            borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    roi = img[y0:y1, x0:x1]
    roi[:] = np.where(warped[..., 3:4] > 100, warped[..., :3], roi)


def _mid(a, b, wa=0.5):
    return (a[0] * wa + b[0] * (1 - wa), a[1] * wa + b[1] * (1 - wa))


def eyes_of(f):
    return tuple(sorted([_mid(f[33], f[133]), _mid(f[362], f[263])]))


def draw_glasses(img, f):
    left, right = eyes_of(f)
    d = dist(left, right)
    angle = math.atan2(right[1] - left[1], right[0] - left[0])
    paste_sprite(img, GLASSES_SPRITE, _affine(d / 13, angle, (13.5, 3), _mid(left, right)))


def draw_mustache(img, f):
    a, b = sorted([f[61], f[291]])
    mouth_w = dist(a, b)
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    target = _mid(f[2], f[0], 0.45)
    paste_sprite(img, MUSTACHE_SPRITE, _affine(mouth_w * 1.6 / 200, angle, (100, 30), target), cv2.INTER_LINEAR)


def draw_laser(img, f, t):
    h, w = img.shape[:2]
    left, right = eyes_of(f)
    d = max(4.0, dist(left, right))
    pulse = 1 + 0.15 * math.sin(t * 25)
    k = 0.5  # glow digambar di resolusi setengah supaya ringan

    def sc(p):
        return (int(p[0] * k), int(p[1] * k))

    def ip(p):
        return (int(p[0]), int(p[1]))

    beams = [(left, (left[0] - w, left[1] + 0.4 * w)), (right, (right[0] + w, right[1] + 0.4 * w))]
    glow = np.zeros((int(h * k), int(w * k), 3), np.uint8)
    for eye, end in beams:
        cv2.line(glow, sc(eye), sc(end), (0, 0, 255), max(2, int(d * 0.4 * pulse * k)))
        cv2.circle(glow, sc(eye), max(2, int(d * 0.35 * pulse * k)), (40, 40, 255), -1)
    glow = cv2.GaussianBlur(glow, (0, 0), max(2.0, d * 0.2 * k))
    glow = (glow * 0.7).astype(np.uint8)  # redupkan sedikit supaya wajah tidak pucat
    cv2.add(img, cv2.resize(glow, (w, h)), dst=img)
    for eye, end in beams:
        cv2.line(img, ip(eye), ip(end), (220, 220, 255), max(1, int(d * 0.1)), cv2.LINE_AA)
        cv2.circle(img, ip(eye), max(2, int(d * 0.12)), (255, 255, 255), -1, cv2.LINE_AA)


def draw_face(img, f, kind, t):
    if kind == "KACAMATA":
        draw_glasses(img, f)
    elif kind == "LASER":
        draw_laser(img, f, t)
    elif kind == "KUMIS":
        draw_mustache(img, f)


# ---------------------------------------------------------------------
# Tampilan (bantuan, menu, indikator) - hanya di layar, tidak ikut foto/video
# ---------------------------------------------------------------------

def ui_scale(w):
    return max(0.5, w / 1280)


def put_text(img, text, org, scale, color, thick=1, font=cv2.FONT_HERSHEY_SIMPLEX):
    # Bayangan hitam di sekeliling huruf (ketebalan sama supaya lebar teks tidak berubah)
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (2, 2)):
        cv2.putText(img, text, (org[0] + dx, org[1] + dy), font, scale, (0, 0, 0), thick, cv2.LINE_AA)
    cv2.putText(img, text, org, font, scale, color, thick, cv2.LINE_AA)


def text_w(text, scale, thick=1):
    return cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)[0][0]


_WM_TEKS = efek.Teks()


def draw_watermark(img):
    """Tulisan kecil semi-transparan di pojok kanan bawah, di atas bilah menu filter."""
    if not WATERMARK:
        return
    h, w = img.shape[:2]
    s = ui_scale(w)
    px = max(12, int(19 * s))
    spr = _WM_TEKS.sprite(WATERMARK, px, (255, 255, 255))
    tw = spr[1].shape[1] if spr else text_w(WATERMARK, px / 30, 2)
    th = spr[1].shape[0] if spr else px
    _WM_TEKS.draw(img, WATERMARK, w - tw - int(10 * s), h - int(46 * s) - th - int(4 * s), px, (255, 255, 255), op=0.8)


panggung.WATERMARK_FN = draw_watermark  # photostrip game DATE juga diberi watermark


def draw_menu(img, current, level=3, dual=False):
    h, w = img.shape[:2]
    s = ui_scale(w)
    font = cv2.FONT_HERSHEY_SIMPLEX
    bar = int(46 * s)
    img[h - bar:] = (img[h - bar:] * 0.4).astype(np.uint8)
    y = h - bar // 2 + int(8 * s)
    n = len(FILTERS)

    if dual:
        text = f"KIRI: {FILTERS[current['A']]}    KANAN: {FILTERS[current['B']]}"
        cv2.putText(img, text, ((w - text_w(text, 0.65 * s, 2)) // 2, y), font, 0.65 * s,
                    WARNA["menu_aktif"], 2, cv2.LINE_AA)
    else:
        cur = current["A"]
        items = []
        for k in range(-2, 3):
            active = k == 0
            sc, th = (0.75 * s, 2) if active else (0.5 * s, 1)
            name = FILTERS[(cur + k) % n]
            items.append((name, active, sc, th, text_w(name, sc, th)))
        gap = int(28 * s)
        x = (w - sum(it[4] for it in items) - gap * (len(items) - 1)) // 2
        put_text(img, "<", (x - gap, y), 0.6 * s, WARNA["menu_lain"])
        for name, active, sc, th, tw in items:
            color = WARNA["menu_aktif"] if active else WARNA["menu_lain"]
            cv2.putText(img, name, (x, y), font, sc, color, th, cv2.LINE_AA)
            if active:
                cv2.line(img, (x, y + int(8 * s)), (x + tw, y + int(8 * s)), color, 2)
            x += tw + gap
        put_text(img, ">", (x - gap + int(10 * s), y), 0.6 * s, WARNA["menu_lain"])
        put_text(img, f"{cur + 1}/{n}", (w - int(70 * s), y), 0.5 * s, WARNA["menu_lain"])

    # Kekuatan filter: 5 kotak di kiri bawah
    x = int(12 * s)
    put_text(img, "KEKUATAN", (x, y), 0.45 * s, WARNA["menu_lain"])
    x += text_w("KEKUATAN", 0.45 * s) + int(8 * s)
    box = int(11 * s)
    for i in range(5):
        p1, p2 = (x + i * (box + int(4 * s)), y - box), (x + i * (box + int(4 * s)) + box, y)
        cv2.rectangle(img, p1, p2, WARNA["menu_aktif"], -1 if i < level else 1)


def mode_buttons(w):
    """Posisi tombol mode di atas tengah layar: [(nama, x0, y0, x1, y1)]."""
    s = ui_scale(w)
    bw, bh, gap, top = int(120 * s), int(38 * s), int(8 * s), int(8 * s)
    x = (w - (bw * len(MODES) + gap * (len(MODES) - 1))) // 2
    return [(m, x + i * (bw + gap), top, x + i * (bw + gap) + bw, top + bh) for i, m in enumerate(MODES)]


def menu_buttons(w, menu):
    """Kotak pilihan permainan (ikon + nama), muncul di bawah bilah mode saat GAME / DATE diklik.
    GAME = grid 2 baris; DATE = satu baris kotak yang lebih besar."""
    items = DATE_GAMES if menu == "DATE" else GAMES
    s = ui_scale(w)
    n = len(items)
    rows = 1 if n <= 6 else (2 if n <= 18 else 3)
    cols = -(-n // rows)
    bw, bh, gap = (int(170 * s), int(96 * s), int(10 * s)) if menu == "DATE" else (int(128 * s), int(80 * s), int(8 * s))
    if rows == 3:
        bh = int(70 * s)
    bw = min(bw, (w - 20 - gap * (cols - 1)) // cols)
    top = mode_buttons(w)[0][4] + int(10 * s)
    x = (w - (bw * cols + gap * (cols - 1))) // 2
    out = []
    for i, g in enumerate(items):
        r, c = divmod(i, cols)
        in_row = min(cols, n - r * cols)  # baris terakhir yang tidak penuh: taruh di tengah
        x0 = x + c * (bw + gap) + (cols - in_row) * (bw + gap) // 2
        y0 = top + r * (bh + gap)
        out.append((g, x0, y0, x0 + bw, y0 + bh))
    return out


def ui_bottom(w, menu):
    return max(b[4] for b in (menu_buttons(w, menu) if menu else mode_buttons(w)))


def ui_targets(w, h, menu, game=None):
    """Semua yang bisa diklik / dicubit: [(nama, (x0, y0, x1, y1))]."""
    targets = [(n, (x0, y0, x1, y1)) for n, x0, y0, x1, y1 in mode_buttons(w)]
    if menu:
        targets += [(n, (x0, y0, x1, y1)) for n, x0, y0, x1, y1 in menu_buttons(w, menu)]
    if game is not None:
        targets += game.buttons(w, h)
    return targets


def target_at(targets, pt, margin=0):
    for name, (x0, y0, x1, y1) in targets:
        if x0 - margin <= pt[0] <= x1 + margin and y0 - margin <= pt[1] <= y1 + margin:
            return name
    return None


def draw_mode_bar(img, mode, hover=None, cursors=(), menu=None):
    s = ui_scale(img.shape[1])
    tiles = menu_buttons(img.shape[1], menu) if menu else []
    if tiles:  # panel gelap di belakang grid permainan
        pad = int(8 * s)
        x0p, y0p = min(t[1] for t in tiles) - pad, min(t[2] for t in tiles) - pad
        x1p, y1p = max(t[3] for t in tiles) + pad, max(t[4] for t in tiles) + pad
        roi = img[max(0, y0p):y1p, max(0, x0p):x1p]
        cv2.addWeighted(roi, 0.35, np.zeros_like(roi), 0.65, 0, dst=roi)
    for name, x0, y0, x1, y1 in mode_buttons(img.shape[1]) + tiles:
        active = (name == mode or (name == "GAME" and (mode in GAMES or menu == "GAME"))
                  or (name == "DATE" and (mode in DATE_GAMES or menu == "DATE")))
        hovered = name == hover
        roi = img[y0:y1, x0:x1]
        pink = name == "DATE" or name in DATE_GAMES
        fill = np.full_like(roi, (PINK if pink else (0, 200, 255)) if active else ((90, 50, 100) if pink else (60, 60, 60)))
        cv2.addWeighted(roi, 0.25 if active else 0.45, fill, 0.75 if active else 0.55, 0, dst=roi)
        cv2.rectangle(img, (x0, y0), (x1, y1), (255, 255, 255) if hovered else (30, 30, 30), 3 if hovered else 1)
        label = LABEL_MENU.get(name, name) if menu else name
        sc = 0.6 * s
        while text_w(label, sc, 2) > x1 - x0 - int(10 * s) and sc > 0.3 * s:  # nama panjang: perkecil huruf
            sc -= 0.05 * s
        tw = text_w(label, sc, 2)
        if name in SEMUA_GAME and menu:  # kotak permainan: ikon di atas, nama di bawah
            games.draw_icon(img, name, ((x0 + x1) / 2, y0 + (y1 - y0) * 0.4), (y1 - y0) * 0.26)
            ty = y1 - int(9 * s)
        else:
            ty = (y0 + y1) // 2 + int(7 * s)
        cv2.putText(img, label, ((x0 + x1 - tw) // 2, ty), cv2.FONT_HERSHEY_SIMPLEX,
                    sc, (20, 20, 20) if active else (235, 235, 235), 2, cv2.LINE_AA)
    for (cx, cy), pinching in cursors:  # kursor jari di dekat bilah mode
        cv2.circle(img, (int(cx), int(cy)), int(12 * s), (0, 255, 0) if pinching else (255, 255, 255), 2, cv2.LINE_AA)


def draw_hud(img, help_lines, rec_start, virtual_on, toast, now, status="", gif_progress=None, countdown=None,
             top_y=None, help_bottom=False):
    h, w = img.shape[:2]
    s = ui_scale(w)
    if top_y is None:
        top_y = mode_buttons(w)[0][4]
    if help_lines:
        if help_bottom:  # di permainan, bantuan ditaruh di bawah supaya tidak menutupi skor
            x, top = int(70 * s), h - int((24 * len(help_lines) + 6) * s)
        else:
            x, top = 10, top_y + int(22 * s)
        for i, line in enumerate(help_lines):
            put_text(img, line, (x, top + int(24 * i * s)), 0.5 * s, WARNA["teks_info"])

    # Kolom kanan atas: indikator (di bawah bilah mode)
    x_right = w - int(10 * s)
    y = top_y + int(30 * s)
    if rec_start is not None:
        secs = int(now - rec_start)
        label = f"REC {secs // 60:02d}:{secs % 60:02d}"
        tw = text_w(label, 0.7 * s, 2)
        if int(now * 2) % 2 == 0:  # titik merah berkedip
            cv2.circle(img, (x_right - tw - int(16 * s), y - int(8 * s)), int(8 * s), (0, 0, 255), -1)
        put_text(img, label, (x_right - tw, y), 0.7 * s, (0, 0, 255), 2)
        y += int(26 * s)
    lines = []
    if gif_progress is not None:
        lines.append((gif_progress, (255, 150, 255)))
    if virtual_on:
        lines.append(("KAMERA VIRTUAL", (0, 255, 0)))
    if status:
        lines.append((status, (200, 200, 200)))
    for text, color in lines:
        put_text(img, text, (x_right - text_w(text, 0.5 * s), y), 0.5 * s, color)
        y += int(24 * s)

    if countdown is not None:
        num = str(countdown)
        sc = 6 * s
        (tw, th), _ = cv2.getTextSize(num, cv2.FONT_HERSHEY_SIMPLEX, sc, int(12 * s))
        put_text(img, num, ((w - tw) // 2, (h + th) // 2), sc, (255, 255, 255), int(12 * s))

    if toast and now < toast[1]:
        msg = toast[0]
        put_text(img, msg, ((w - text_w(msg, 0.7 * s, 2)) // 2, h - int(70 * s)), 0.7 * s, (255, 255, 255), 2)


def draw_hand_debug(img, hands, poke_on):
    """Tampilkan apa yang dibaca dari setiap tangan (tombol d)."""
    s = ui_scale(img.shape[1])
    for p in hands:
        n = folded_count(p)
        if is_peace(p):
            label, color = "TANDA V", (0, 255, 255)
        elif is_fist(p, allow_thumb=poke_on):
            label, color = ("KEPAL -> BOLA" if poke_on else "KEPAL (tekan b)"), (0, 255, 0)
        elif n >= 3:
            label, color = "JEMPOL ATAS/BAWAH", (255, 200, 0)
        else:
            label, color = "TERBUKA", (200, 200, 200)
        x, y = int(p[0][0]) - int(60 * s), int(p[0][1]) + int(30 * s)
        put_text(img, label, (x, y), 0.6 * s, color, 2)
        put_text(img, f"jari terlipat: {n}/4", (x, y + int(24 * s)), 0.5 * s, (255, 255, 255), 1)
        for tip, pip in FINGERS:
            folded = dist(p[tip], p[0]) < dist(p[pip], p[0])
            cv2.circle(img, (int(p[tip][0]), int(p[tip][1])), int(7 * s), (0, 255, 0) if folded else (0, 0, 255), 2)


def draw_v_progress(img, hands, frac):
    """Lingkaran progres di atas setiap tangan yang membentuk tanda V."""
    for p in hands:
        if not is_peace(p):
            continue
        s = hand_size(p)
        cx, cy = int((p[8][0] + p[12][0]) / 2), int(min(p[8][1], p[12][1]) - 0.6 * s)
        r = max(12, int(0.35 * s))
        cv2.circle(img, (cx, cy), r, (60, 60, 60), max(3, r // 5), cv2.LINE_AA)
        cv2.ellipse(img, (cx, cy), (r, r), -90, 0, 360 * frac, (0, 255, 255), max(3, r // 5), cv2.LINE_AA)
        put_text(img, "V", (cx - int(r * 0.35), cy + int(r * 0.4)), r / 22, (255, 255, 255), 2)


# ---------------------------------------------------------------------
# Foto, video, GIF, suara, kamera virtual
# ---------------------------------------------------------------------

def output_path(prefix, ext):
    os.makedirs(HASIL_DIR, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"
    return os.path.join(HASIL_DIR, f"{prefix}_{stamp}{ext}")


def save_photo(frame):
    path = output_path("foto", ".jpg")
    cv2.imwrite(path, frame)
    return path


def start_recording(frame_size):
    path = output_path("video", ".mp4")
    for fourcc in ("avc1", "mp4v"):  # H.264 kalau bisa (diputar di mana saja), cadangan MPEG-4
        writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*fourcc), FPS_REKAM, frame_size)
        if writer.isOpened():
            return writer, path
        writer.release()
    return None, None


def save_boomerang_gif(frames, times, path):
    from PIL import Image
    n = len(frames)
    # Durasi tiap frame mengikuti waktu asli, supaya kecepatan GIF tetap wajar walau FPS turun
    gaps = [max(20, int((b - a) * 1000)) for a, b in zip(times, times[1:])] + [int(1000 / GIF_FPS)]
    seq = frames + frames[-2:0:-1]                      # maju lalu mundur = boomerang
    durations = gaps + list(reversed(gaps[:max(0, n - 2)]))
    images = [Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)) for f in seq]
    images[0].save(path, save_all=True, append_images=images[1:], duration=durations, loop=0)


class GifRecorder:
    """Rekam beberapa detik, lalu simpan sebagai GIF boomerang (di thread terpisah supaya tidak macet)."""

    def __init__(self):
        self.frames = None
        self.times = []
        self.start = 0.0
        self.next_t = 0.0
        self.done = []  # diisi thread: path GIF, atau None kalau gagal
        self.threads = []

    @property
    def capturing(self):
        return self.frames is not None

    @property
    def busy(self):
        return any(t.is_alive() for t in self.threads)

    def begin(self, now):
        self.frames, self.times, self.start, self.next_t = [], [], now, now

    def add(self, frame, now):
        """Kembalikan True saat rekaman selesai dan mulai disimpan."""
        if self.frames is None or now < self.next_t:
            return False
        h, w = frame.shape[:2]
        scale = min(1.0, GIF_LEBAR / w)
        self.frames.append(cv2.resize(frame, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA))
        self.times.append(now)
        self.next_t = max(self.next_t + 1 / GIF_FPS, now)
        if now - self.start < GIF_DETIK:
            return False
        frames, times, self.frames = self.frames, self.times, None
        t = threading.Thread(target=self._save, args=(frames, times, output_path("gif", ".gif")))
        t.start()
        self.threads.append(t)
        return True

    def _save(self, frames, times, path):
        try:
            save_boomerang_gif(frames, times, path)
            self.done.append(path)
        except Exception as e:
            print("Gagal menyimpan GIF:", e)
            self.done.append(None)

    def wait(self):
        for t in self.threads:
            t.join(timeout=20)


SOUND_DIRS = ["/System/Library/Sounds",
              "/System/Library/Components/CoreAudio.component/Contents/SharedSupport/SystemSounds/system"]


def resolve_sound(name):
    if os.path.isfile(name):
        return name
    for d in SOUND_DIRS:
        for ext in (".aiff", ".aif"):
            p = os.path.join(d, name + ext)
            if os.path.isfile(p):
                return p
    return None


class Suara:
    def __init__(self, on):
        self.available = shutil.which("afplay") is not None  # suara sistem macOS (afplay)
        self.on = on  # musik GITAR / PIANO / EFEK / DATE (sounddevice) tetap jalan di Windows
        self.paths = {k: resolve_sound(v) for k, v in SUARA.items()}

    def play(self, event):
        path = self.paths.get(event)
        if self.on and self.available and path:
            subprocess.Popen(["afplay", "-v", "0.5", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class VirtualCam:
    """Kirim hasil ke kamera virtual OBS supaya bisa dipilih di Zoom / Google Meet."""

    def __init__(self):
        self.cam = None
        self.failed = False
        try:
            import pyvirtualcam
            self.lib = pyvirtualcam
        except ImportError:
            self.lib = None
            self.failed = True
            print("pyvirtualcam belum terinstall. Nyalakan lewat './retrolens.sh on --virtual' "
                  "supaya terinstall otomatis.")

    @property
    def active(self):
        return self.cam is not None

    def send(self, frame):
        if self.failed:
            return
        h, w = frame.shape[:2]
        if self.cam is None:
            try:
                self.cam = self.lib.Camera(width=w, height=h, fps=FPS_REKAM, fmt=self.lib.PixelFormat.RGB)
                print(f"Kamera virtual aktif ({self.cam.device}). Pilih kamera ini di Zoom / Meet.")
            except Exception as e:
                self.failed = True
                print("Kamera virtual gagal dinyalakan:", e)
                print("Pastikan OBS Studio sudah terinstall dan 'Start Virtual Camera' pernah "
                      "diklik sekali di OBS. Retrolens tetap jalan tanpa kamera virtual.")
                return
        if (h, w) != (self.cam.height, self.cam.width):
            frame = cv2.resize(frame, (self.cam.width, self.cam.height))
        self.cam.send(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

    def close(self):
        if self.cam is not None:
            self.cam.close()


# ---------------------------------------------------------------------
# Program utama
# ---------------------------------------------------------------------

KATA_IPHONE = ("iphone", "ipad", "continuity")
KATA_MAC = ("macbook", "imac", "mac mini", "mac studio", "facetime", "built-in", "bawaan")
KATA_VIRTUAL = ("obs", "virtual", "snap camera", "camo", "zoom", "teams")
# Kamera iPhone sering dinamai sesuai nama iPhone-nya (mis. "Kamera SamDePaul"), jadi iPhone = kamera yang
# bukan kamera Mac dan bukan kamera virtual, kalau tidak ada yang namanya jelas mengandung "iPhone".


def list_cameras():
    """[(nomor, nama)] kamera yang bisa dibuka cv2.VideoCapture(nomor). None kalau OpenCV ini tidak bisa mendaftar."""
    try:
        backend = cv2.CAP_AVFOUNDATION if sys.platform == "darwin" else cv2.CAP_ANY
        return [(d.cam_idx, d.cam_name) for d in cv2.videoio_registry.enumerateDevices(backend)]
    except (AttributeError, cv2.error):
        return None


def pick_camera(camera):
    """'mac' / 'iphone' -> (nomor, nama) dicari lewat nama kamera. Nomor & URL dikembalikan apa adanya.
    Nomor kamera di macOS bisa bergeser saat iPhone tersambung, jadi nama lebih bisa diandalkan."""
    want = str(camera).strip().lower()
    if want not in ("mac", "iphone"):
        return (int(camera) if str(camera).isdigit() else camera), None
    is_phone = lambda name: any(k in name.lower() for k in KATA_IPHONE)
    deadline = time.time() + (8 if want == "iphone" else 0)  # iPhone kadang baru muncul beberapa detik kemudian
    searching = False
    while True:
        cams = list_cameras()
        if cams is None:  # OpenCV lama tidak bisa membaca nama kamera: pakai nomor biasa
            return (1 if want == "iphone" else 0), None
        is_mac = lambda name: any(k in name.lower() for k in KATA_MAC) and not is_phone(name)
        is_virtual = lambda name: any(k in name.lower() for k in KATA_VIRTUAL)
        if want == "iphone":
            hit = ([c for c in cams if is_phone(c[1])]
                   or [c for c in cams if not is_mac(c[1]) and not is_virtual(c[1])])
            # Desk View (kamera yang menyorot meja) hanya dipakai kalau tidak ada kamera iPhone biasa
            hit.sort(key=lambda c: any(k in c[1].lower() for k in ("desk", "meja")))
        else:
            hit = [c for c in cams if is_mac(c[1])] or [c for c in cams if not is_phone(c[1]) and not is_virtual(c[1])]
        if hit:
            return hit[0]
        if time.time() >= deadline:
            break
        if not searching:
            searching = True
            print("Mencari kamera iPhone...", flush=True)
        time.sleep(1)
    names = ", ".join(f"{i} = {n}" for i, n in cams) or "tidak ada"
    if want == "iphone":
        print("Kamera iPhone tidak ditemukan. Pastikan iPhone di dekat Mac, layarnya terkunci, Wi-Fi & Bluetooth\n"
              "menyala di keduanya, login Apple ID yang sama, dan Continuity Camera aktif di iPhone\n"
              "(Pengaturan > Umum > AirPlay & Continuity).")
    else:
        print("Kamera Mac tidak ditemukan.")
    print(f"Kamera yang terdeteksi: {names}")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Retrolens - filter kamera dengan gestur tangan")
    parser.add_argument("kamera", nargs="?", help="mac, iphone, nomor kamera (0, 1, ...), atau URL stream HP")
    parser.add_argument("--virtual", action="store_true",
                        help="kirim hasil ke kamera virtual OBS (untuk Zoom / Google Meet)")
    args = parser.parse_args()

    camera = CAMERA if args.kamera is None else args.kamera
    camera_source, camera_name = pick_camera(camera)
    if camera_name:
        print(f"Kamera dipakai: {camera_name} (nomor {camera_source})", flush=True)

    BaseOptions = mp.tasks.BaseOptions
    VisionRunningMode = mp.tasks.vision.RunningMode
    landmarker = mp.tasks.vision.HandLandmarker.create_from_options(
        mp.tasks.vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=os.path.join(HERE, 'hand_landmarker.task')),
            running_mode=VisionRunningMode.VIDEO,
            num_hands=2,
            min_hand_detection_confidence=0.6,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        ))

    segmenter = None
    try:
        segmenter = mp.tasks.vision.ImageSegmenter.create_from_options(
            mp.tasks.vision.ImageSegmenterOptions(
                base_options=BaseOptions(model_asset_path=os.path.join(HERE, 'selfie_segmenter.tflite')),
                running_mode=VisionRunningMode.VIDEO,
                output_category_mask=True,
            ))
    except Exception as e:
        print("Segmenter tidak tersedia (pastikan file selfie_segmenter.tflite ada)", e)

    face_model = os.path.join(HERE, 'face_landmarker.task')
    face_landmarker = None

    def ensure_face_landmarker():
        nonlocal face_landmarker
        if face_landmarker is None and os.path.isfile(face_model):
            face_landmarker = mp.tasks.vision.FaceLandmarker.create_from_options(
                mp.tasks.vision.FaceLandmarkerOptions(
                    base_options=BaseOptions(model_asset_path=face_model),
                    running_mode=VisionRunningMode.VIDEO,
                    num_faces=2,
                ))
        return face_landmarker is not None

    if isinstance(camera_source, int) and sys.platform == "darwin":
        cap = cv2.VideoCapture(camera_source, cv2.CAP_AVFOUNDATION)  # sama dengan urutan di list_cameras()
    else:
        cap = cv2.VideoCapture(camera_source)
    if not cap.isOpened():
        print(f"Kamera '{camera}' tidak bisa dibuka. Cek nomor kamera / URL HP, "
              "pastikan HP & Mac di Wi-Fi yang sama, dan izin kamera sudah diberikan.")
        sys.exit(1)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # kurangi delay untuk stream dari HP

    galaxy_bg = make_galaxy_bg()
    virtual = VirtualCam() if args.virtual else None
    sound = Suara(SUARA_AKTIF)
    gif = GifRecorder()
    bank = poke.SpriteBank()

    print("Membuka Kamera... Tekan 'q' atau Esc di keyboard untuk keluar.")

    # Berhenti dengan rapi saat dimatikan dari luar (./retrolens.sh off atau Ctrl+C)
    running = True

    def stop(*_):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    st = SimpleNamespace(
        current={"A": 0, "B": 1}, level=KEKUATAN_AWAL, dual=False, face=0, eco=MODE_HEMAT,
        lenses={}, show_help=True, fullscreen=False, fullscreen_pending=False,
        writer=None, rec_path=None, rec_start=None, rec_frames=0, rec_size=None,
        toast=None, flash_until=0.0, countdown_end=None, last_tick=None,
        g_cur=None, g_slot="A", g_since=0.0, g_fired=None, g_last=0.0, last_action=0.0,
        fps=0.0, prev_time=None, last_ts=0, poke=False, zap_hands=False, poke_hint=0.0, debug=False,
        mode="FILTER", click=None, was_pinch=False, last_click=0.0, menu=None,
    )

    def say(msg, dur=2.5):
        st.toast = (msg, time.time() + dur)

    world = poke.PokeWorld(bank, sound.play, say)
    snapper = SnapDetector()
    pincher = PinchDetector()
    recorder = gestur.Recorder()
    snaps = []  # (titik, waktu) untuk efek kilat jentikan / cubitan
    power = kekuatan.Kekuatan(sound.play, say)
    guitar = gitar.Guitar()  # suara gitar baru disiapkan saat mode GITAR pertama kali dibuka
    fx = efek.Efek(lambda: sound.on, say)  # mode EFEK; suaranya disiapkan saat mode pertama kali dibuka
    scores = games.Scores()
    game_objs = {}

    def get_synth():
        if guitar.synth is None:
            guitar.synth = gitar.GuitarSynth()
        return guitar.synth

    def get_game(name):
        if name not in game_objs:
            cls = games.GAME_CLASSES[name]
            if name == "RITME":
                game_objs[name] = cls(sound.play, scores, get_synth, lambda: sound.on)
            elif name in ("PIANO", "PAHLAWAN") or name in DATE_GAMES or getattr(cls, "PAKAI_SUARA", False):
                game_objs[name] = cls(sound.play, scores, lambda: sound.on)
            else:
                game_objs[name] = cls(sound.play, scores)
        return game_objs[name]

    def set_mode(mode):
        if mode == st.mode:
            return
        if st.mode == "POKE":  # keluar dari mode Poke: hapus makhluk, bola, petir
            world.clear(time.time())
            st.zap_hands = False
        if st.mode == "EFEK":
            fx.leave()
        if st.mode in SEMUA_GAME:
            get_game(st.mode).leave()
        st.mode = mode
        st.poke = mode == "POKE"
        st.lenses.clear()
        st.g_cur = None
        if mode == "GITAR":
            get_synth()
        if mode == "EFEK":
            fx.enter(time.time())
        if mode in SEMUA_GAME:
            game = get_game(mode)
            if game.NEEDS_FACE:
                game.face_ok = ensure_face_landmarker()
            game.enter(time.time())
        say({"FILTER": "Mode FILTER: buat lensa dengan jari",
             "POKE": "Mode POKE: kepalkan tangan untuk memegang bola",
             "JARI": "Mode JARI: tunjukkan jari-jarimu",
             "GITAR": "Mode GITAR: kiri pilih chord, kanan genjreng",
             "KEKUATAN": "Mode KEKUATAN: tunjuk = kubus, kepal = bola energi",
             "EFEK": "Mode EFEK: jempol bawah, love, metal, telunjuk atas, dua telapak",
             "POTONG": "POTONG BUAH: ayunkan telunjuk untuk menebas!",
             "RITME": "RITME: pilih lagu dulu",
             "SUIT": "SUIT: angkat tanganmu untuk mulai",
             "GAMBAR": "GAMBAR: telunjuk tegak untuk menggambar",
             "MAKAN": "MAKAN: buka mulut untuk menangkap makanan!",
             "PISTOL": "PISTOL JARI: bidik, lalu hentakkan tangan ke atas",
             "HITUNG": "HITUNG CEPAT: jawab dengan jumlah jari",
             "KETAPEL": "KETAPEL: cubit peluru, tarik ke belakang, lepas!",
             "MENARA": "MENARA: cubit balok, bawa, putar, lepas!",
             "HOCKEY": "AIR HOCKEY: pilih lawan, telapak tangan = pemukul",
             "TINJU": "TINJU: pukul robot, geser kepala untuk menghindar!",
             "PIANO": "PIANO UDARA: turunkan ujung jari ke tuts",
             "EKSPRESI": "TIRU EKSPRESI: wajah biasa dulu untuk kalibrasi",
             "PAHLAWAN": "PAHLAWAN ENERGI: telapak = tembak, kepal = perisai, dua telapak + dorong = SUPER",
             "BENANG": "BENANG MERAH: masing-masing angkat SATU tangan, kelingking jadi ujung benang",
             "KUIS": "KUIS KOMPAK: pilih tema, lalu jawab dengan MENUNJUK kiri / kanan",
             "HATI": "HATI BERDUA: pilih BEBAS atau TANTANGAN, masing-masing pakai SATU tangan"}.get(
                 mode) or getattr(games.GAME_CLASSES.get(mode), "TOAST", mode), 2.5)

    def handle_click(name, now):
        sound.play("filter")
        if name in ("GAME", "DATE"):
            st.menu = None if st.menu == name else name
        elif name in MODES or name in SEMUA_GAME:
            st.menu = None
            set_mode(name)
        elif st.mode in SEMUA_GAME:
            get_game(st.mode).click(name, now)

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            st.click = (x, y)

    cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(WINDOW, on_mouse)

    def change_filter(slot, step):
        st.current[slot] = (st.current[slot] + step) % len(FILTERS)
        sound.play("filter")

    def change_level(step):
        st.level = min(5, max(1, st.level + step))
        say(f"Kekuatan filter: {st.level}/5", 1.5)
        sound.play("kekuatan")

    def start_countdown():
        if st.countdown_end is None:
            st.countdown_end = time.time() + HITUNG_MUNDUR
            st.last_tick = None

    def take_photo(frame):
        path = save_photo(frame)
        st.flash_until = time.time() + 0.15
        say(f"Foto disimpan: {FOLDER_HASIL}/{os.path.basename(path)}")
        sound.play("foto")
        print("Foto disimpan:", path)

    def toggle_record(frame_size):
        if st.writer is None:
            st.rec_size = frame_size
            st.writer, st.rec_path = start_recording(frame_size)
            if st.writer is None:
                say("Gagal mulai merekam")
                return
            st.rec_start, st.rec_frames = time.time(), 0
            say("Merekam... tekan r lagi untuk berhenti", 2.0)
        else:
            st.writer.release()
            st.writer = None
            say(f"Video disimpan: {FOLDER_HASIL}/{os.path.basename(st.rec_path)}", 3.0)
            print("Video disimpan:", st.rec_path)
        sound.play("rekam")

    failed_reads = 0
    while running:
        success, img = cap.read()
        if not success:
            # Kamera macOS butuh pemanasan: frame awal sering gagal.
            failed_reads += 1
            if failed_reads > 50:
                print("Kamera tidak mengirim frame. Keluar.")
                break
            time.sleep(0.05)
            continue
        failed_reads = 0

        now = time.time()
        frame_dt = now - st.prev_time if st.prev_time is not None else 0.0
        if st.prev_time is not None and now > st.prev_time:
            inst = 1 / (now - st.prev_time)
            st.fps = inst if st.fps == 0 else st.fps * 0.9 + inst * 0.1
        st.prev_time = now

        img = cv2.flip(img, 1)
        h, w = img.shape[:2]

        if galaxy_bg.shape[0] < h or galaxy_bg.shape[1] < w:
            # Kamera HP bisa lebih besar / potret: perbesar latar galaxy supaya muat
            galaxy_bg = cv2.resize(galaxy_bg, (max(w, galaxy_bg.shape[1]), max(h, galaxy_bg.shape[0])),
                                   interpolation=cv2.INTER_NEAREST)
        frame_galaxy = galaxy_bg[:h, :w]

        # Mode hemat: AI membaca gambar kecil; hasilnya (koordinat 0-1) tetap dipakai di gambar asli
        det = img
        if st.eco and w > LEBAR_DETEKSI:
            det = cv2.resize(img, (LEBAR_DETEKSI, int(h * LEBAR_DETEKSI / w)), interpolation=cv2.INTER_AREA)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(det, cv2.COLOR_BGR2RGB))
        timestamp_ms = max(time.monotonic_ns() // 1_000_000, st.last_ts + 1)
        st.last_ts = timestamp_ms
        results = landmarker.detect_for_video(mp_image, timestamp_ms)
        hands = [[(lm.x * w, lm.y * h) for lm in lms] for lms in (results.hand_landmarks or [])]
        labels = [hd[0].category_name if hd else "" for hd in (results.handedness or [])]
        recorder.add(now, st.mode, hands, labels, w, h)
        labels += [""] * (len(hands) - len(labels))
        slots = assign_slots(hands, w)
        lens_mode = st.mode in ("FILTER", "POKE")  # lensa & gestur filter hanya di mode FILTER/POKE

        # --- Klik tombol: mouse, atau cubit jempol+telunjuk di atas tombol ---
        game = get_game(st.mode) if st.mode in SEMUA_GAME else None
        top_y = ui_bottom(w, st.menu)
        if game is not None:
            game.top = top_y
        targets = ui_targets(w, h, st.menu, game)
        hover, cursors, pinch_now, ui_hands = None, [], False, set()
        for hi, p in enumerate(hands):
            cur = ((p[4][0] + p[8][0]) / 2, (p[4][1] + p[8][1]) / 2)
            pinching = dist(p[4], p[8]) < 0.3 * hand_size(p)
            over = target_at(targets, cur)
            if over or target_at(targets, cur, margin=60 * ui_scale(w)):
                cursors.append((cur, pinching))
                ui_hands.add(hi)  # cubitan tangan ini untuk tombol, bukan ganti filter
            if over:
                hover = hover or over
                pinch_now = pinch_now or pinching
        clicked = None
        if pinch_now and not st.was_pinch and hover and now - st.last_click > 0.8:
            clicked = hover
        st.was_pinch = pinch_now
        if st.click is not None:
            clicked = clicked or target_at(targets, st.click)
            st.click = None
        if clicked:
            st.last_click = now
            handle_click(clicked, now)
            game = get_game(st.mode) if st.mode in SEMUA_GAME else None
            top_y = ui_bottom(w, st.menu)
            if game is not None:
                game.top = top_y

        # --- Gestur: harus ditahan sebentar, lalu ada jeda sebelum aksi berikutnya ---
        g, gi = detect_gesture(hands, thumbs=not st.poke) if lens_mode else (None, None)
        if g is not None:
            st.g_last = now
        if g != st.g_cur and (g is not None or now - st.g_last > 0.2):
            st.g_cur, st.g_since, st.g_fired = g, now, None
            st.g_slot = slots[gi] if st.dual and gi is not None and gi < len(slots) and slots[gi] else "A"
        hold = V_TAHAN if st.g_cur == "foto" else GESTUR_TAHAN
        if st.g_cur and now - st.g_since >= hold and not (st.g_cur == "foto" and st.countdown_end is not None):
            first = st.g_fired is None and now - st.last_action >= JEDA_GANTI_FILTER
            repeat = (st.g_cur in ("naik", "turun") and st.g_fired is not None
                      and now - st.g_fired >= JEDA_GANTI_FILTER)
            if first or repeat:
                st.g_fired = st.last_action = now
                if st.g_cur == "maju":
                    change_filter(st.g_slot, 1)
                elif st.g_cur == "naik":
                    change_level(1)
                elif st.g_cur == "turun":
                    change_level(-1)
                elif st.g_cur == "foto":
                    start_countdown()

        # --- Cubit & jentik jari: tangan kanan = filter maju, tangan kiri = mundur ---
        quick = []
        if lens_mode:
            quick = ([("JENTIK", *ev) for ev in snapper.update(hands, labels, now, w)]
                     + [("CUBIT", *ev) for ev in pincher.update(hands, labels, now, w, skip=ui_hands)])
        for what, step, gi, at in quick:
            slot = slots[gi] if st.dual and gi < len(slots) and slots[gi] else "A"
            change_filter(slot, step)
            st.last_action = now
            snaps.append((at, now))
            say(f"{what}! {'>>' if step > 0 else '<<'} {FILTERS[st.current[slot]]}", 1.2)
        snaps[:] = [sn for sn in snaps if now - sn[1] < 0.3]

        # --- Lensa: dihaluskan, dan tetap tampil sebentar kalau jari sesaat hilang ---
        lens_hands = [p for p in hands if not is_peace(p)]  # tangan bertanda V tidak membuat lensa
        found = detect_lenses(lens_hands, st.dual, w) if lens_mode else {}
        for slot in ("A", "B"):
            new, old = found.get(slot), st.lenses.get(slot)
            if new is not None:
                prev = old[0] if old is not None and now - old[1] < LENSA_TAHAN else None
                if prev is None:
                    sound.play("lensa")
                st.lenses[slot] = (smooth_lens(prev, new, w), now)
            elif old is not None and now - old[1] > LENSA_TAHAN:
                del st.lenses[slot]

        # --- Mode Poke: bola di tangan, lempar, makhluk, tangkap ---
        fists = [(palm_center(p), hand_size(p)) for p in hands if st.poke and is_fist(p, allow_thumb=True)]
        # Kepalan terdeteksi tapi mode Poke belum aktif: beri tahu (paling sering tiap 8 detik)
        snap_ready = lambda p: dist(p[4], p[12]) < JARAK_SENTUH * hand_size(p)  # siap menjentik, bukan kepalan
        if (st.mode == "FILTER" and any(is_fist(p) and not snap_ready(p) for p in hands) and now - st.poke_hint > 8
                and now - st.last_action > 1.5):  # tangan sesudah menjentik juga mirip kepalan
            st.poke_hint = now
            say("Mau pegang bola? Klik mode POKE di atas", 3.0)
        world.update_hands(fists, now, w)
        world.step(now, frame_dt, w, h, [palm_center(p) for p in hands])

        # Mask badan orang (untuk GALAXY & makhluk di belakang badan) - dihitung sekali per frame
        mask_person = None
        mask_small = None  # masker ukuran deteksi (mode EFEK & game DATE memakainya langsung, lebih ringan)
        need_galaxy = any(FILTERS[st.current[sl]] == "GALAXY" for sl in st.lenses)
        game_mask = game is not None and game.NEEDS_MASK
        if segmenter is not None and (need_galaxy or world.needs_mask or st.mode == "EFEK" or game_mask):
            seg_result = segmenter.segment_for_video(mp_image, timestamp_ms)
            if seg_result.category_mask is not None:
                mask_small = seg_result.category_mask.numpy_view()
                if need_galaxy or world.needs_mask:
                    mask_person = mask_small
                    if mask_person.shape != (h, w):
                        mask_person = cv2.resize(mask_person, (w, h), interpolation=cv2.INTER_NEAREST)
        if game_mask:
            game.mask = mask_small

        # --- Filter wajah (digambar sebelum lensa, supaya ikut kena efek lensa) ---
        face_name = FILTER_WAJAH[st.face]
        game_face = game is not None and game.NEEDS_FACE
        faces = []
        if (face_name != "OFF" or game_face) and face_landmarker is not None:
            face_res = face_landmarker.detect_for_video(mp_image, timestamp_ms)
            faces = [[(lm.x * w, lm.y * h) for lm in lms] for lms in face_res.face_landmarks or []]
            if face_name != "OFF":
                for f in faces:
                    draw_face(img, f, face_name, now)
        if game_face:
            game.faces = faces

        hide = (mask_person != 0) if (mask_person is not None and poke.MAKHLUK_DI_BELAKANG) else None
        world.draw(img, now, hide, hands if st.zap_hands else None)
        for (sx, sy), t0 in snaps:  # kilat kecil di titik jentikan
            k = (now - t0) / 0.3
            for i in range(8):
                a = i * math.pi / 4
                r0, r1 = 12 + 30 * k, 24 + 50 * k
                cv2.line(img, (int(sx + r0 * math.cos(a)), int(sy + r0 * math.sin(a))),
                         (int(sx + r1 * math.cos(a)), int(sy + r1 * math.sin(a))), WARNA["glow"], max(1, int(4 * (1 - k))),
                         cv2.LINE_AA)

        if game is not None:
            game.update(hands, labels, now, frame_dt, w, h)
            game.draw(img, now)
        elif st.mode == "KEKUATAN":
            power.update(hands, labels, now, frame_dt, w, h, top_y)
            power.draw(img, now)
        elif st.mode == "JARI":
            jari.draw_fingers(img, hands, labels, top=top_y)
        elif st.mode == "EFEK":
            fx.update(hands, labels, now, frame_dt, w, h)
            fx.draw(img, now, mask_small, top_y)
        elif st.mode == "GITAR":
            guitar.update(hands, labels, now, w, h, sound.on)
            guitar.draw(img, now)
            for p in hands:
                cv2.circle(img, (int(p[8][0]), int(p[8][1])), 10, WARNA["titik_jari"], cv2.FILLED)
        else:
            for p in hands:
                for i in (4, 8):
                    cv2.circle(img, (int(p[i][0]), int(p[i][1])), 8, WARNA["titik_jari"], cv2.FILLED)

        for slot, (lens, _) in sorted(st.lenses.items()):
            name = FILTERS[st.current[slot]]
            extra = world.creature_in(lens_bbox(lens)) if name == "MONSTER-DEX" else None
            draw_lens(img, lens, name, mask_person, frame_galaxy, now, st.level, extra)

        draw_watermark(img)

        # --- Timer foto ---
        countdown = None
        if st.countdown_end is not None:
            remaining = st.countdown_end - now
            if remaining <= 0:
                st.countdown_end = None
                take_photo(img)
            else:
                countdown = math.ceil(remaining)
                if countdown != st.last_tick:
                    st.last_tick = countdown
                    sound.play("hitung")

        # img sekarang = hasil bersih (tanpa tulisan bantuan) untuk foto, video, GIF & kamera virtual
        if st.writer is not None:
            frame_out = img if (w, h) == st.rec_size else cv2.resize(img, st.rec_size)
            target = int((now - st.rec_start) * FPS_REKAM) + 1  # jaga kecepatan video sesuai waktu asli
            while st.rec_frames < target:
                st.writer.write(frame_out)
                st.rec_frames += 1
        if gif.add(img, now):
            say("Membuat GIF...", 1.5)
        while gif.done:
            path = gif.done.pop(0)
            if path:
                say(f"GIF disimpan: {FOLDER_HASIL}/{os.path.basename(path)}", 3.0)
                sound.play("gif")
                print("GIF disimpan:", path)
            else:
                say("Gagal menyimpan GIF")
        if virtual is not None:
            virtual.send(img)

        # --- Tampilan di layar ---
        display = img.copy()
        if now < st.flash_until:
            display = cv2.addWeighted(display, 0.4, np.full_like(display, 255), 0.6, 0)
        if lens_mode:
            draw_menu(display, st.current, st.level, st.dual)
        status = [f"FPS {st.fps:.0f}"]
        if st.eco:
            status.append("HEMAT")
        if face_name != "OFF":
            status.append(f"WAJAH: {face_name}")
        if not sound.on:
            status.append("SUARA OFF")
        if st.poke and world.captured:
            status.append(f"TANGKAP {world.captured}")
        if st.zap_hands:
            status.append("LISTRIK")
        gif_progress = None
        if gif.capturing:
            gif_progress = f"GIF {now - gif.start:.1f}/{GIF_DETIK}s"
        elif gif.busy:
            gif_progress = "Membuat GIF..."
        if game is not None:
            game.draw_ui(display, now, hover)
        draw_mode_bar(display, st.mode, hover, cursors, st.menu)
        help_lines = (game.HELP if game is not None else HELP_MODE[st.mode]) + HELP_UMUM
        draw_hud(display, help_lines if st.show_help else None,
                 st.rec_start if st.writer is not None else None,
                 virtual is not None and virtual.active, st.toast, now, " | ".join(status),
                 gif_progress, countdown, top_y, game is not None)
        if st.g_cur == "foto" and st.countdown_end is None:
            draw_v_progress(display, hands, min(1.0, (now - st.g_since) / V_TAHAN))
        if st.debug:
            draw_hand_debug(display, hands, st.poke)
        recorder.draw(display, now, ui_scale(w))
        cv2.imshow(WINDOW, display)
        if st.fullscreen_pending:
            st.fullscreen_pending = False
            cv2.setWindowProperty(WINDOW, cv2.WND_PROP_FULLSCREEN,
                                  cv2.WINDOW_FULLSCREEN if st.fullscreen else cv2.WINDOW_NORMAL)

        # --- Keyboard ---
        key = cv2.waitKey(1) & 0xFF
        if key in (ord('q'), ord('Q'), 27):  # q atau Esc
            break
        elif key in (ord('s'), ord('S')):
            take_photo(img)
        elif key in (ord('t'), ord('T')):
            start_countdown()
        elif key in (ord('r'), ord('R')):
            toggle_record((w, h))
        elif key in (ord('g'), ord('G')):
            if not gif.capturing:
                gif.begin(now)
                say(f"Merekam GIF {GIF_DETIK} detik...", 1.5)
        elif key in (ord('n'), ord('N')):
            change_filter("A", 1)
        elif key in (ord('p'), ord('P')):
            change_filter("A", -1)
        elif key == ord('.'):
            change_filter("B", 1)
        elif key == ord(','):
            change_filter("B", -1)
        elif key in (ord('+'), ord('=')):
            change_level(1)
        elif key in (ord('-'), ord('_')):
            change_level(-1)
        elif key in (ord('m'), ord('M')):
            st.dual = not st.dual
            st.lenses.clear()
            say("Mode: 2 lensa bulat (n/p = kiri, ./, = kanan)" if st.dual else "Mode: lensa kotak")
        elif key in (ord('w'), ord('W')):
            st.face = (st.face + 1) % len(FILTER_WAJAH)
            if st.face and not ensure_face_landmarker():
                st.face = 0
                say("Model wajah (face_landmarker.task) tidak ditemukan")
            else:
                say(f"Filter wajah: {FILTER_WAJAH[st.face]}", 1.5)
                sound.play("wajah")
        elif key in (ord('f'), ord('F')):
            st.fullscreen = not st.fullscreen
            cv2.destroyWindow(WINDOW)
            cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL if st.fullscreen else cv2.WINDOW_AUTOSIZE)
            cv2.setMouseCallback(WINDOW, on_mouse)
            st.fullscreen_pending = st.fullscreen
        elif key in (ord('v'), ord('V')):
            sound.on = not sound.on
            say("Suara: ON" if sound.on else "Suara: OFF", 1.5)
        elif key in (ord('e'), ord('E')):
            st.eco = not st.eco
            say("Mode hemat: ON" if st.eco else "Mode hemat: OFF (deteksi resolusi penuh)", 1.5)
        elif key in (ord('h'), ord('H')):
            st.show_help = not st.show_help
        elif key in (ord('b'), ord('B')):  # pintasan: POKE <-> FILTER
            set_mode("FILTER" if st.mode == "POKE" else "POKE")
        elif key in (ord('d'), ord('D')):
            st.debug = not st.debug
            say("Debug tangan: ON (hijau = jari terlipat)" if st.debug else "Debug tangan: OFF", 2.0)
        elif key in (ord('k'), ord('K')):
            say(recorder.toggle(now), 3.0)
        elif key in (ord('x'), ord('X')):
            world.clear(now)
            say("Semua makhluk dihapus", 1.5)
        elif key in (ord('l'), ord('L')):
            if not st.poke:
                say("Tangan listrik bagian dari mode POKE - klik POKE di atas", 2.0)
            else:
                st.zap_hands = not st.zap_hands
                say("Tangan listrik: ON" if st.zap_hands else "Tangan listrik: OFF", 1.5)

    if st.writer is not None:
        st.writer.release()
        print("Video disimpan:", st.rec_path)
    if recorder.on:
        recorder.stop()
        print("Gestur disimpan:", recorder.path, "- analisis: venv/bin/python gestur.py", recorder.path)
    gif.wait()
    if guitar.synth is not None:
        guitar.synth.close()
    fx.close()
    panggung.tutup()
    if virtual is not None:
        virtual.close()
    cap.release()
    landmarker.close()
    if segmenter is not None:
        segmenter.close()
    if face_landmarker is not None:
        face_landmarker.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
