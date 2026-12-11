"""Retrolens - permainan GURITA: tanganmu jadi gurita di dasar laut, tiap jari menggerakkan satu tentakel.

TEKUK JARI    = ujung tentakel melingkar dan mengambil harta terdekat (koin, kerang, mutiara, botol pesan, permata)
LURUSKAN JARI = harta dilepas (sambil diayun = dilempar)
Bawa harta ke cahaya emas di atas PETI lalu lepas: harta meluncur masuk. Beberapa harta berturut-turut = COMBO.
Awas UBUR-UBUR: tentakel yang menyentuhnya tersengat (lemas sebentar, hartanya jatuh, nyawa berkurang).
Satu ronde 75 detik, 3 nyawa. Dua tangan = dua gurita (warna berbeda)."""
import math
import random

import cv2
import numpy as np

import games
from games import Game, blend_rect, progress_ring, ui_scale

# ===================== PENGATURAN =====================
WAKTU = 75              # detik satu ronde
NYAWA = 3               # sengatan ubur-ubur sebelum permainan berakhir
PANJANG = (1.7, 2.5, 2.7, 2.5, 2.1)  # panjang tentakel (x ukuran tangan): jempol, telunjuk, tengah, manis, kelingking
KIPAS = 1.35            # tentakel dibuka lebih lebar dari arah jari (1 = sama persis dengan arah jari)
JARAK_AMBIL = 0.45      # x ukuran tangan: tepi harta sedekat ini ke ujung tentakel = bisa diambil (besar = mudah)
TEKUK_TUTUP = 1.0       # jari DITEKUK kalau (ujung jari ke pergelangan) / (sendi tengah ke pergelangan) < ini
TEKUK_BUKA = 1.12       # jari LURUS lagi (harta dilepas) kalau > ini
LEMPAR = 0.9            # kecepatan harta saat dilepas = kecepatan ayunannya x ini (0 = jatuh lurus)
LAMA_LEMAS = 1.5        # detik tentakel lemas setelah tersengat ubur-ubur
UBUR_MULAI = 8          # detik: ubur-ubur pertama muncul
UBUR_MAKS = 3           # ubur-ubur paling banyak sekaligus
TENGGELAM = 1.0         # pengali kecepatan harta tenggelam (kecil = lambat, lebih mudah)
LAMA_PASIR = 7          # detik harta tergeletak di pasir sebelum terkubur
JEDA_COMBO = 1.2        # detik: harta masuk PETI dalam jeda ini = COMBO (nilai x urutan combo)
WARNA_AIR = 0.38        # kekuatan warna laut di atas gambar kamera (0 = tanpa, 1 = biru penuh)
# ======================================================

A = cv2.LINE_AA
NSEG = 12                                    # titik per tentakel (termasuk pangkal)
U = np.linspace(0.0, 1.0, NSEG)
KAKU = 360.0 * (1 - U) ** 1.2 + 55.0         # kekakuan pegas tiap titik (pangkal kaku, ujung lentur = tertinggal)
PANGKAL = (2, 5, 9, 13, 17)                  # titik tangan MediaPipe: pangkal tiap jari
SENDI = (3, 6, 10, 14, 18)                   # sendi tengah
UJUNG = (4, 8, 12, 16, 20)                   # ujung jari
LEBAR_T = (0.9, 1.0, 1.05, 1.0, 0.85)        # tebal tentakel relatif
ARAH_AWAL = (0.95, 0.22, 0.0, -0.2, -0.42)   # rad, arah tentakel relatif sumbu tangan (positif = sisi jempol)
TAHAN = 0.25                                 # detik gurita tetap ada saat tangan sesaat tidak terdeteksi
WARNA_G = [  # badan, badan kedua (berganti pelan), garis, isapan  (BGR)
    ((85, 120, 255), (120, 95, 250), (40, 50, 150), (195, 215, 255)),     # koral
    ((215, 110, 165), (240, 125, 135), (105, 45, 90), (240, 205, 245)),   # ungu
]
EMAS = (40, 200, 255)

BENDA = {  # nilai, jari-jari (x tinggi layar), berat (cepat tenggelam), peluang muncul
    "KOIN":    (1, 0.026, 1.0, 0.38),
    "KERANG":  (2, 0.032, 0.8, 0.22),
    "MUTIARA": (3, 0.022, 0.9, 0.17),
    "BOTOL":   (4, 0.036, 0.55, 0.13),
    "PERMATA": (5, 0.028, 1.25, 0.10),
}


# ---------------------------------------------------------------------
# Alat bantu gambar
# ---------------------------------------------------------------------

def _gelap(c, k=0.55):
    return tuple(int(v * k) for v in c)


def _terang(c, k=0.5):
    return tuple(int(v + (255 - v) * k) for v in c)


def _campur(a, b, k):
    k = min(1.0, max(0.0, k))
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def _ip(p):
    return int(round(p[0])), int(round(p[1]))


def _pre(rgba):
    """RGBA -> (warna x alpha, 255 - alpha) supaya bisa ditempel cepat dengan _tempel."""
    a = rgba[..., 3:4].astype(np.float32) / 255.0
    pre = (rgba[..., :3].astype(np.float32) * a + 0.5).astype(np.uint8)
    inv = np.repeat(255 - rgba[..., 3:4], 3, axis=2)
    return pre, inv


def _tempel(img, spr, x, y):
    pre, inv = spr
    hh, ww = img.shape[:2]
    sh, sw = pre.shape[:2]
    x0, y0 = int(x), int(y)
    ax0, ay0, ax1, ay1 = max(0, x0), max(0, y0), min(ww, x0 + sw), min(hh, y0 + sh)
    if ax1 <= ax0 or ay1 <= ay0:
        return
    roi = img[ay0:ay1, ax0:ax1]
    roi[:] = cv2.add(cv2.multiply(roi, inv[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0], scale=1 / 255.0),
                     pre[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0])


def _halus(P):
    """Haluskan garis (Chaikin, satu kali): N titik -> 2N titik."""
    Q = 0.75 * P[:-1] + 0.25 * P[1:]
    R = 0.25 * P[:-1] + 0.75 * P[1:]
    M = np.empty((2 * len(Q), 2))
    M[0::2] = Q
    M[1::2] = R
    return np.vstack([P[:1], M, P[-1:]])


def _tirus(P, w0, w1, pangkat=0.9):
    """Garis tengah -> poligon yang menirus dari setengah-tebal w0 (pangkal) ke w1 (ujung)."""
    T = np.gradient(P, axis=0)
    L = np.hypot(T[:, 0], T[:, 1]) + 1e-6
    N = np.stack([-T[:, 1] / L, T[:, 0] / L], 1)
    u = np.linspace(0, 1, len(P))
    W = (w0 - w1) * (1 - u) ** pangkat + w1
    kiri = P + N * W[:, None]
    kanan = P - N * W[:, None]
    return np.round(np.vstack([kiri, kanan[::-1]])).astype(np.int32), N, W


def _bintang4(img, c, r, warna, tebal=1):
    x, y = _ip(c)
    r = max(2, int(r))
    cv2.line(img, (x - r, y), (x + r, y), warna, tebal, A)
    cv2.line(img, (x, y - r), (x, y + r), warna, tebal, A)
    d = max(1, int(r * 0.45))
    cv2.line(img, (x - d, y - d), (x + d, y + d), warna, max(1, tebal - 1), A)
    cv2.line(img, (x - d, y + d), (x + d, y - d), warna, max(1, tebal - 1), A)


FONT = cv2.FONT_HERSHEY_SIMPLEX
_TEKS = {}


def teks(img, s, cx, y, scale, color, thick=2):
    """Seperti games.text_center (tulisan bergaris hitam, y = garis dasar), tapi gambarnya disimpan supaya cepat."""
    key = (s, round(scale, 3), color, thick)
    spr = _TEKS.get(key)
    if spr is None:
        (tw, th), base = cv2.getTextSize(s, FONT, scale, thick)
        pad = thick + 4
        bgr = np.zeros((th + base + 2 * pad, tw + 2 * pad, 3), np.uint8)
        al = np.zeros(bgr.shape[:2], np.uint8)
        org = (pad, pad + th)
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (2, 2)):
            o = (org[0] + dx, org[1] + dy)
            cv2.putText(bgr, s, o, FONT, scale, (0, 0, 0), thick, A)
            cv2.putText(al, s, o, FONT, scale, 255, thick, A)
        cv2.putText(bgr, s, org, FONT, scale, color, thick, A)
        cv2.putText(al, s, org, FONT, scale, 255, thick, A)
        spr = (_pre(np.dstack([bgr, al])), tw, th, pad)
        if len(_TEKS) > 150:
            _TEKS.clear()
        _TEKS[key] = spr
    pi, tw, th, pad = spr
    x0 = min(max(int(cx - tw / 2) - pad, 0), img.shape[1] - tw - 2 * pad)
    _tempel(img, pi, x0, int(y) - th - pad)


def _redup(img, k):
    cv2.addWeighted(img, 1 - k, img, 0, 0, dst=img)


# ---------------------------------------------------------------------
# Harta karun (digambar langsung dengan garis & bentuk, tanpa file gambar)
# ---------------------------------------------------------------------

class Harta:
    __slots__ = ("jenis", "nilai", "x", "y", "vx", "vy", "r", "ang", "spin", "ph", "lahir", "pegang", "jatuh",
                 "darat", "hidup", "berat")

    def __init__(self, jenis, x, y, h, now):
        nilai, r, berat, _ = BENDA[jenis]
        self.jenis, self.nilai, self.berat = jenis, nilai, berat
        self.x, self.y = x, y
        self.vx, self.vy = random.uniform(-0.02, 0.02) * h, 0.02 * h
        self.r = r * h
        self.ang = random.uniform(-0.5, 0.5)
        self.spin = random.uniform(-1.2, 1.2)
        self.ph = random.uniform(0, 2 * math.pi)
        self.lahir = now
        self.pegang = None   # (gurita, nomor tentakel) yang memegang
        self.jatuh = False   # True = baru dilepas pemain (bisa meluncur masuk PETI)
        self.darat = None    # waktu mulai tergeletak di pasir
        self.hidup = True


_BENTUK = {}


def _bentuk_harta():
    """Bentuk tiap harta dalam satuan jari-jari (dihitung sekali)."""
    if _BENTUK:
        return _BENTUK
    eng = (0.0, 0.7)
    tepi = []
    for k in range(15):
        a = math.radians(-165 + k * 150 / 14)
        rr = 1.38 if k % 2 == 0 else 1.28
        tepi.append((eng[0] + rr * math.cos(a), eng[1] + rr * math.sin(a)))
    rusuk = []
    for k in range(1, 14, 2):
        e = tepi[k]
        rusuk += [eng, (eng[0] + (e[0] - eng[0]) * 0.92, eng[1] + (e[1] - eng[1]) * 0.92)]
    B = _BENTUK
    B["kerang"] = np.array([eng] + tepi)
    B["rusuk"] = np.array(rusuk)
    B["engsel"] = np.array([(-0.42, 0.55), (0.42, 0.55), (0.3, 0.9), (-0.3, 0.9)])
    B["kilau_k"] = np.array([(-0.35, -0.2)])
    B["botol"] = np.array([(-0.5, -0.3), (-0.2, -0.72), (-0.2, -1.05), (0.2, -1.05), (0.2, -0.72), (0.5, -0.3),
                           (0.5, 0.95), (0.35, 1.08), (-0.35, 1.08), (-0.5, 0.95)])
    B["kertas"] = np.array([(-0.28, -0.12), (0.28, -0.12), (0.28, 0.82), (-0.28, 0.82)])
    B["pita"] = np.array([(-0.28, 0.35), (0.28, 0.35)])
    B["kilap"] = np.array([(-0.33, -0.2), (-0.33, 0.85)])
    B["gabus"] = np.array([(-0.17, -1.04), (0.17, -1.04), (0.15, -1.32), (-0.15, -1.32)])
    B["mahkota"] = np.array([(-1.0, -0.2), (-0.55, -0.75), (0.55, -0.75), (1.0, -0.2)])
    B["bawah"] = np.array([(-1.0, -0.2), (1.0, -0.2), (0.0, 1.0)])
    B["tengah"] = np.array([(-0.35, -0.2), (0.35, -0.2), (0.0, 1.0)])
    B["sisi"] = np.array([(-0.55, -0.75), (0.0, -0.75), (-0.35, -0.2), (-1.0, -0.2)])
    B["faset"] = np.array([(-0.35, -0.2), (0.0, -0.75), (0.35, -0.2), (0.0, -0.75), (0.35, -0.2), (0.55, -0.75)])
    B["tepi_p"] = np.array([(-1.0, -0.2), (-0.55, -0.75), (0.55, -0.75), (1.0, -0.2), (0.0, 1.0)])
    B["kilau_p"] = np.array([(0.55, -0.8)])
    return B


def _putar(P, x, y, r, ca, sa):
    X = x + (P[:, 0] * ca - P[:, 1] * sa) * r
    Y = y + (P[:, 0] * sa + P[:, 1] * ca) * r
    return np.round(np.stack([X, Y], 1)).astype(np.int32)


_PENDAR = {}


def _pendar(r):
    """Sprite cahaya lembut di sekitar mutiara (sekali per ukuran)."""
    r = int(r)
    if r not in _PENDAR:
        R = max(2, int(r * 1.9))
        yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
        a = np.clip(1 - np.sqrt(xx ** 2 + yy ** 2) / R, 0, 1) ** 1.6 * 0.5
        rgba = np.zeros((2 * R + 1, 2 * R + 1, 4), np.uint8)
        rgba[..., 0], rgba[..., 1], rgba[..., 2] = 255, 240, 255
        rgba[..., 3] = (a * 255).astype(np.uint8)
        _PENDAR[r] = (_pre(rgba), R)
    return _PENDAR[r]


def gambar_harta(img, it, now, skala=1.0):
    x, y = it.x, it.y
    r = max(3.0, it.r * skala)
    ri = int(r)
    xi, yi = int(round(x)), int(round(y))
    B = _bentuk_harta()
    j = it.jenis
    ca, sa = math.cos(it.ang), math.sin(it.ang)
    lt = max(1, ri // 9)
    if j == "KOIN":
        sx = abs(math.cos(now * 2.4 + it.ph))
        ax = max(2, int(r * (0.22 + 0.78 * sx)))
        cv2.ellipse(img, (xi, yi + max(1, ri // 7)), (ax, ri), 0, 0, 360, (15, 75, 115), -1, A)
        cv2.ellipse(img, (xi, yi), (ax, ri), 0, 0, 360, (25, 140, 205), -1, A)
        cv2.ellipse(img, (xi, yi), (max(1, int(ax * 0.8)), int(r * 0.8)), 0, 0, 360, EMAS, -1, A)
        if sx > 0.35:
            cv2.ellipse(img, (xi, yi), (max(1, int(ax * 0.48)), int(r * 0.48)), 0, 0, 360, (30, 160, 230),
                        max(1, ri // 8), A)
        cv2.ellipse(img, (xi - ax // 3, yi - ri // 3), (max(1, ax // 5), max(1, ri // 5)), -30, 0, 360,
                    (190, 245, 255), -1, A)
        cv2.ellipse(img, (xi, yi), (ax, ri), 0, 0, 360, (10, 60, 95), max(1, ri // 10), A)
    elif j == "KERANG":
        poly = _putar(B["kerang"], x, y, r, ca, sa)
        cv2.fillPoly(img, [poly], (185, 160, 250), A)
        cv2.polylines(img, list(_putar(B["rusuk"], x, y, r, ca, sa).reshape(-1, 2, 2)), False, (140, 105, 220), lt, A)
        cv2.fillPoly(img, [_putar(B["engsel"], x, y, r, ca, sa)], (160, 130, 235), A)
        kx, ky = _putar(B["kilau_k"], x, y, r, ca, sa)[0]
        cv2.ellipse(img, (int(kx), int(ky)), (max(1, ri // 5), max(1, ri // 9)), math.degrees(it.ang) - 40, 0, 360,
                    (230, 220, 255), -1, A)
        cv2.polylines(img, [poly], True, (110, 75, 185), lt, A)
    elif j == "MUTIARA":
        if skala >= 0.99:
            spr, R = _pendar(r)
            _tempel(img, spr, xi - R, yi - R)
        cv2.circle(img, (xi, yi), ri, (150, 135, 165), -1, A)
        cv2.circle(img, (xi - ri // 10, yi - ri // 10), int(r * 0.86), (238, 232, 248), -1, A)
        cv2.circle(img, (xi - ri // 3, yi - ri // 3), max(1, ri // 3), (255, 255, 255), -1, A)
        cv2.circle(img, (xi, yi), ri, (120, 105, 135), max(1, ri // 10), A)
    elif j == "BOTOL":
        badan = _putar(B["botol"], x, y, r, ca, sa)
        cv2.fillPoly(img, [badan], (110, 175, 105), A)
        cv2.fillPoly(img, [_putar(B["kertas"], x, y, r, ca, sa)], (185, 230, 245), A)
        cv2.polylines(img, [_putar(B["pita"], x, y, r, ca, sa)], False, (70, 70, 210), max(1, ri // 8), A)
        cv2.polylines(img, [_putar(B["kilap"], x, y, r, ca, sa)], False, (200, 245, 210), max(1, ri // 7), A)
        cv2.polylines(img, [badan], True, (55, 105, 50), lt, A)
        cv2.fillPoly(img, [_putar(B["gabus"], x, y, r, ca, sa)], (55, 105, 160), A)
    elif j == "PERMATA":
        cv2.fillPoly(img, [_putar(B["bawah"], x, y, r, ca, sa)], (225, 140, 35), A)
        cv2.fillPoly(img, [_putar(B["tengah"], x, y, r, ca, sa)], (250, 185, 60), A)
        cv2.fillPoly(img, [_putar(B["mahkota"], x, y, r, ca, sa)], (255, 215, 95), A)
        cv2.fillPoly(img, [_putar(B["sisi"], x, y, r, ca, sa)], (255, 240, 175), A)
        cv2.polylines(img, list(_putar(B["faset"], x, y, r, ca, sa).reshape(-1, 2, 2)), False, (200, 120, 30), 1, A)
        cv2.polylines(img, [_putar(B["tepi_p"], x, y, r, ca, sa)], True, (130, 70, 15), lt, A)
        tw = 0.5 + 0.5 * math.sin(now * 5 + it.ph)
        if tw > 0.55:
            _bintang4(img, _putar(B["kilau_p"], x, y, r, ca, sa)[0], r * 0.55 * tw, (255, 255, 255), max(1, ri // 10))


# ---------------------------------------------------------------------
# Ubur-ubur (bahaya)
# ---------------------------------------------------------------------

class Ubur:
    __slots__ = ("x", "y", "vx", "vy", "r", "ph", "t_pulse", "t_next", "dingin", "umur", "batas", "tx", "pergi")

    def __init__(self, x, y, r, tx, now):
        self.x, self.y, self.r = x, y, r
        self.vx, self.vy = 0.0, 0.0
        self.ph = random.uniform(0, 2 * math.pi)
        self.t_pulse, self.t_next = now - 1, now + random.uniform(0.2, 0.8)
        self.dingin = 0.0       # tidak menyengat sampai waktu ini
        self.umur = 0.0
        self.batas = random.uniform(16, 24)
        self.tx = tx
        self.pergi = False


_KUBAH = {}


def _kubah(r, putih):
    key = (int(r), putih)
    if key not in _KUBAH:
        R = max(4, int(r))
        rgba = np.zeros((R + int(R * 0.12) + 6, 2 * R + 6, 4), np.uint8)
        cx, cy = R + 3, R + 3
        luar = (255, 255, 255) if putih else (235, 155, 255)
        cv2.ellipse(rgba, (cx, cy), (R, int(R * 0.82)), 0, 180, 360, luar + (165,), -1, A)
        cv2.rectangle(rgba, (cx - R, cy - 1), (cx + R, cy + int(R * 0.08)), luar + (165,), -1)
        cv2.ellipse(rgba, (cx, cy - int(R * 0.2)), (int(R * 0.62), int(R * 0.45)), 0, 180, 360, (255, 228, 255, 210),
                    -1, A)
        _KUBAH[key] = (_pre(rgba), cx, cy)
    return _KUBAH[key]


def gambar_ubur(img, j, now):
    x, y, r = j.x, j.y, j.r
    k = now - j.t_pulse
    kerut = 0.16 * max(0.0, 1 - k / 0.45) if k >= 0 else 0.0
    sx = 1 + 0.06 * math.sin(now * 3 + j.ph) - kerut
    sy = 1 - 0.06 * math.sin(now * 3 + j.ph) + kerut * 0.8
    rx, ry = r * sx, r * 0.82 * sy
    sengat = now < j.dingin
    q = np.arange(9)[None, :]
    i = np.arange(6)[:, None]
    X = x + (i - 2.5) * 0.32 * rx + np.sin(now * 4 + i * 1.3 + q * 0.7 + j.ph) * 0.14 * r * (q / 8 + 0.3)
    Y = y + q * 0.24 * r + 0 * i
    cv2.polylines(img, list(np.round(np.stack([X, Y], -1)).astype(np.int32)), False,
                  (255, 255, 255) if sengat else (235, 175, 255), max(1, int(r * 0.06)), A)
    q8 = np.arange(8)
    lengan = [np.round(np.stack([x + s_ * 0.18 * r + np.sin(now * 3 + q8 * 0.9 + s_) * 0.12 * r, y + q8 * 0.17 * r],
                                -1)).astype(np.int32) for s_ in (-1, 1)]
    cv2.polylines(img, lengan, False, (215, 140, 250), max(2, int(r * 0.16)), A)
    (pre, inv), cx0, cy0 = _kubah(r, sengat)
    ww, hh = max(2, int(pre.shape[1] * sx)), max(2, int(pre.shape[0] * sy))
    _tempel(img, (cv2.resize(pre, (ww, hh), interpolation=cv2.INTER_LINEAR),
                  cv2.resize(inv, (ww, hh), interpolation=cv2.INTER_LINEAR)), x - cx0 * sx, y - cy0 * sy)
    rr = max(2, int(r * 0.11))
    for n in range(8):
        cv2.circle(img, (int(x - rx * 0.92 + n * rx * 1.84 / 7), int(y + r * 0.06)), rr, (220, 120, 245), -1, A)
    cv2.ellipse(img, (int(x), int(y)), (int(rx), int(ry)), 0, 180, 360, (190, 80, 225), max(1, int(r * 0.06)), A)
    for n, (dx, dy) in enumerate(((-0.35, -0.45), (0.1, -0.6), (0.4, -0.35))):
        cv2.circle(img, (int(x + dx * rx), int(y + dy * ry)), max(1, int(r * (0.07 if n != 1 else 0.05))),
                   (255, 245, 255), -1, A)


# ---------------------------------------------------------------------
# Satu gurita = satu tangan
# ---------------------------------------------------------------------

def _sudut(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


class GuritaTangan:
    def __init__(self, slot, pts, now):
        self.slot = slot
        self.pts = np.array(pts, np.float64)
        self.last = now
        self.alpha = 0.0
        self.curl = [False] * 5
        self.rel = None
        self.hold = [None] * 5
        self.limp = np.zeros(5)
        self.ikal = np.zeros(5)
        self.phase = np.random.uniform(0, 2 * math.pi, 5)
        self.P = None
        self.V = None
        self.vtip = np.zeros((5, 2))
        self.kedip = now + random.uniform(1.5, 4.0)
        self.kilau_emas = -9.0
        self.kilau_sengat = -9.0
        self.s = self.se = 60.0
        self.C = (0.0, 0.0)
        self.Rh = 0.0
        self.ax = (0.0, -1.0)
        self.sisi = 1
        self.arah_ikal = [1] * 5

    def lihat(self, pts, now, dt, h):
        new = np.array(pts, np.float64)
        lompat = float(np.abs(new - self.pts).max())
        a = 1.0 if dt <= 0 or lompat > 0.25 * h else 1.0 - math.exp(-dt / 0.045)
        self.pts += (new - self.pts) * a
        self.last = now

    def tampak(self, now):
        return now - self.last <= TAHAN

    def langkah(self, now, dt, h):
        p = self.pts
        vis = self.tampak(now)
        self.alpha = min(1.0, self.alpha + dt * 5) if vis else max(0.0, self.alpha - dt * 4)
        s = max(1.0, math.hypot(p[9][0] - p[0][0], p[9][1] - p[0][1]))
        se = max(s, 0.075 * h)
        self.s, self.se = s, se
        axv = (p[9] - p[0]) / s
        self.ax = (float(axv[0]), float(axv[1]))
        axa = math.atan2(axv[1], axv[0])
        cr = axv[0] * (p[2][1] - p[0][1]) - axv[1] * (p[2][0] - p[0][0])
        self.sisi = 1 if cr > 0 else -1
        C = p[[0, 5, 9, 13, 17]].mean(0)
        self.C = (float(C[0]), float(C[1]))
        self.Rh = 0.82 * se * self.alpha
        if self.rel is None:
            self.rel = np.array([a * self.sisi for a in ARAH_AWAL], np.float64)

        # --- jari ditekuk / lurus (dengan histeresis) & arah tentakel ---
        k_rel = 1.0 if dt <= 0 else 1.0 - math.exp(-dt / 0.08)
        for f in range(5):
            if f == 0:
                q = math.hypot(*(p[4] - p[9])) / s
                lurus = q > 0.9
                tekuk = q < (0.75 if self.curl[0] else 0.55)
            else:
                dp = max(1e-6, math.hypot(*(p[SENDI[f]] - p[0])))
                r = math.hypot(*(p[UJUNG[f]] - p[0])) / dp
                lurus = r > 1.24
                tekuk = r < (TEKUK_BUKA if self.curl[f] else TEKUK_TUTUP)
            self.curl[f] = bool(tekuk and vis)
            if lurus and vis:  # arah hanya diukur saat jari jelas lurus (saat menekuk arah tentakel tetap)
                d = p[UJUNG[f]] - p[PANGKAL[f]]
                ukur = _sudut(math.atan2(d[1], d[0]) - axa)
                self.rel[f] += _sudut(ukur - self.rel[f]) * k_rel

        # --- target tiap titik tentakel ---
        T = np.empty((5, NSEG, 2))
        K = np.empty((5, NSEG))
        G = np.zeros((5, NSEG, 2))
        seg = np.empty(5)
        base = np.empty((5, 2))
        for f in range(5):
            b = p[PANGKAL[f]]
            base[f] = b
            L = PANJANG[f] * se * (0.35 + 0.65 * self.alpha)
            seg[f] = L / (NSEG - 1)
            lemas = now < self.limp[f]
            mau = 1.0 if (self.curl[f] or self.hold[f] is not None) and not lemas else 0.0
            self.ikal[f] += (mau - self.ikal[f]) * min(1.0, dt * 9)
            a_dir = axa + self.rel[f] * KIPAS
            self.arah_ikal[f] = -1 if self.rel[f] > 0.05 else 1
            if lemas:  # tersengat: tentakel terkulai ke bawah
                dx, dy = 0.3 * math.cos(a_dir), 0.3 * math.sin(a_dir) + 1.0
                a_dir = math.atan2(dy, dx)
                K[f] = KAKU * 0.06
                G[f, :, 1] = 0.9 * h
            else:
                K[f] = KAKU
            d = np.array([math.cos(a_dir), math.sin(a_dir)])
            n = np.array([-d[1], d[0]])
            gel = np.sin(self.phase[f] + now * 2.6 - U * 3.4) * (U ** 1.4) * 0.09 * L * (0.4 if lemas else 1.0)
            T[f] = b + np.outer(U * L, d) + np.outer(gel, n)
            if self.ikal[f] > 0.02 and not lemas:  # ujung melingkar
                k0 = NSEG - 5
                ang = a_dir
                q = T[f, k0].copy()
                sg = self.arah_ikal[f]
                for i in range(k0 + 1, NSEG):
                    fr = (i - k0) / (NSEG - 1 - k0)
                    ang += sg * self.ikal[f] * (0.45 + 0.75 * fr)
                    q = q + seg[f] * np.array([math.cos(ang), math.sin(ang)])
                    T[f, i] = q
            if self.hold[f] is not None:
                G[f, -2:, 1] = 0.25 * h * self.hold[f].berat

        if self.P is None:
            self.P = T.copy()
            self.V = np.zeros_like(T)
        self._simulasi(T, K, G, seg, base, dt, h)
        if not vis and self.alpha <= 0:
            return False
        return True

    def _simulasi(self, T, K, G, seg, base, dt, h):
        if dt <= 0:
            self.P[:, 0] = base
            return
        n = max(1, int(math.ceil(dt * 90)))
        hs = dt / n
        Cd = np.sqrt(K) * 0.9
        P, V = self.P, self.V
        vmax = 4.0 * h
        for _ in range(n):
            acc = (T - P) * K[..., None] - V * Cd[..., None] + G
            V = V + acc * hs
            Pn = P + V * hs
            Pn[:, 0] = base
            for _ in range(3):
                D = Pn[:, 1:] - Pn[:, :-1]
                L = np.sqrt((D * D).sum(-1)) + 1e-6
                corr = ((L - seg[:, None]) / L * 0.5)[..., None] * D
                Pn[:, :-1] += corr
                Pn[:, 1:] -= corr
                Pn[:, 0] = base
            V = (Pn - P) / hs
            sp = np.sqrt((V * V).sum(-1, keepdims=True))
            V = np.where(sp > vmax, V * (vmax / np.maximum(sp, 1e-6)), V)
            P = Pn
        self.P, self.V = P, V
        self.vtip = V[:, -1].copy()

    def warna(self, now):
        badan, badan2, garis, isap = WARNA_G[self.slot]
        c = _campur(badan, badan2, 0.5 + 0.5 * math.sin(now * 0.9 + self.slot * 2))
        ke = now - self.kilau_emas
        if 0 <= ke < 0.45:
            c = _campur(c, (255, 255, 255), 0.4 * (1 - ke / 0.45))
        ks = now - self.kilau_sengat
        if 0 <= ks < 0.6:
            c = _campur(c, (255, 200, 255) if int(ks * 20) % 2 == 0 else (150, 90, 140), 1 - ks / 0.6)
        return c, garis, isap


def gambar_tentakel(img, P, se, f, warna, garis, isap, alpha, sisi_isap, lemas):
    if alpha <= 0.02:
        return
    Q = _halus(P)
    w0 = 0.27 * se * LEBAR_T[f] * alpha
    w1 = 0.045 * se * alpha
    poly, N, W = _tirus(Q, w0, w1)
    col = _campur(warna, (165, 135, 160), 0.55) if lemas else warna
    cv2.fillPoly(img, [poly], col, A)
    cv2.polylines(img, [poly], True, garis, max(2, int(se * 0.045)), A)
    m = int(len(Q) * 0.7)
    sorot = np.round(Q[:m] - N[:m] * (W[:m, None] * 0.42 * sisi_isap)).astype(np.int32)
    cv2.polylines(img, [sorot], False, _terang(col, 0.45), max(1, int(w0 * 0.3)), A)
    idx = np.arange(3, len(Q) - 2, 2)
    C = np.round(Q[idx] + N[idx] * (W[idx, None] * 0.52 * sisi_isap)).astype(int).tolist()
    for c, rr in zip(C, np.maximum(1, (W[idx] * 0.36).astype(int)).tolist()):
        cv2.circle(img, (c[0], c[1]), rr, isap, -1, A)
        cv2.circle(img, (c[0], c[1]), rr, garis, 1, A)
    cv2.circle(img, _ip(Q[-1]), max(1, int(w1 * 1.2)), col, -1, A)


# ---------------------------------------------------------------------
# Latar: pasir, peti, sinar di atas peti
# ---------------------------------------------------------------------

def _buat_pasir(w, sh, seed=5):
    rng = np.random.default_rng(seed)
    amp = max(4, int(sh * 0.3))
    hh = sh + amp
    ys = np.linspace(0, 1, hh, dtype=np.float32)[:, None, None]
    atas = np.array([150, 205, 238], np.float32)
    bawah = np.array([92, 148, 196], np.float32)
    rgba = np.zeros((hh, w, 4), np.uint8)
    rgba[..., :3] = np.broadcast_to(atas + (bawah - atas) * ys, (hh, w, 3)).astype(np.uint8)
    xs = np.arange(0, w + 8, 8)
    tepi = amp * (0.55 + 0.25 * np.sin(xs * 0.011) + 0.2 * np.sin(xs * 0.031 + 1.3))
    poly = np.array([(int(x), int(t)) for x, t in zip(xs, tepi)] + [(w, hh), (0, hh)], np.int32)
    alpha = np.zeros((hh, w), np.uint8)
    cv2.fillPoly(alpha, [poly], 255, A)
    garis = np.array([(int(x), int(t)) for x, t in zip(xs, tepi)], np.int32)
    cv2.polylines(rgba, [garis], False, (120, 175, 215, 255), max(2, sh // 14), A)
    for _ in range(int(w / 7)):
        x = int(rng.uniform(0, w))
        y = int(rng.uniform(amp * 1.1, hh - 2))
        c = (rng.uniform(0.7, 1.15) * np.array([120, 175, 215])).clip(0, 255).astype(int).tolist()
        cv2.ellipse(rgba, (x, y), (int(rng.integers(1, 4)), int(rng.integers(1, 3))), 0, 0, 360, c + [255], -1, A)
    for _ in range(3):  # bintang laut kecil
        x, y = int(rng.uniform(0.25, 0.75) * w), int(rng.uniform(amp * 1.4, hh - sh * 0.25))
        rr = sh * 0.22
        pts = [(x + rr * (1 if i % 2 == 0 else 0.45) * math.cos(-math.pi / 2 + i * math.pi / 5),
                y + rr * (1 if i % 2 == 0 else 0.45) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]
        cv2.fillPoly(rgba, [np.array(pts, np.int32)], (70, 120, 245, 255), A)
        cv2.polylines(rgba, [np.array(pts, np.int32)], True, (40, 70, 170, 255), 1, A)
    rgba[..., 3] = alpha
    return _pre(rgba), amp


def _buat_peti(cw, ch, buka):
    """Peti harta (RGBA). Kotak di bagian bawah kanvas; tutup tertutup (kubah) atau terbuka ke belakang."""
    W_, H_ = int(cw * 1.25), int(ch * 2.4)
    img = np.zeros((H_, W_, 4), np.uint8)
    x0 = (W_ - cw) // 2
    x1 = x0 + cw
    y1 = H_ - 2
    y0 = y1 - ch
    cx = (x0 + x1) // 2
    kayu, kayu_g, garis = (35, 78, 140, 255), (22, 48, 92, 255), (14, 24, 40, 255)
    emas, emas_g = (40, 180, 230, 255), (20, 110, 160, 255)
    th = max(2, cw // 45)
    lh = int(ch * 0.5)
    if buka:
        # tutup terbuka: bagian dalam tutup (beludru merah) menghadap ke depan
        cv2.ellipse(img, (cx, y0 - int(ch * 0.1)), (cw // 2, int(ch * 0.66)), 0, 180, 360, kayu_g, -1, A)
        cv2.ellipse(img, (cx, y0 - int(ch * 0.1)), (int(cw * 0.42), int(ch * 0.55)), 0, 180, 360, (45, 35, 150, 255),
                    -1, A)
        cv2.ellipse(img, (cx, y0 - int(ch * 0.1)), (cw // 2, int(ch * 0.66)), 0, 180, 360, emas, th + 1, A)
        cv2.ellipse(img, (cx, y0 - int(ch * 0.1)), (cw // 2, int(ch * 0.66)), 0, 180, 360, garis, 1, A)
        cv2.rectangle(img, (x0, y0 - int(ch * 0.1)), (x1, y0 + 2), kayu_g, -1)
    # kotak
    cv2.rectangle(img, (x0, y0), (x1, y1), kayu, -1)
    for yy in (y0 + ch // 3, y0 + 2 * ch // 3):
        cv2.line(img, (x0, yy), (x1, yy), kayu_g, max(1, th // 2 + 1), A)
    for k in range(7):
        gx = x0 + int(cw * (0.08 + 0.13 * k))
        gy = y0 + int(ch * (0.15 + 0.11 * (k % 3)))
        cv2.line(img, (gx, gy), (gx + cw // 12, gy), (28, 62, 115, 255), 1, A)
    for bx in (x0 + int(cw * 0.17), x1 - int(cw * 0.17)):  # pita logam
        cv2.rectangle(img, (bx - cw // 30, y0), (bx + cw // 30, y1), emas, -1)
        cv2.rectangle(img, (bx - cw // 30, y0), (bx + cw // 30, y1), emas_g, 1)
    for sx in (x0, x1):  # sudut logam
        d = int(cw * 0.1) * (1 if sx == x0 else -1)
        cv2.fillPoly(img, [np.array([(sx, y1), (sx + d, y1), (sx, y1 - abs(d))], np.int32)], emas, A)
    if buka:
        cv2.ellipse(img, (cx, y0), (int(cw * 0.48), int(ch * 0.16)), 0, 0, 360, (25, 22, 30, 255), -1, A)
        cv2.ellipse(img, (cx, y0), (int(cw * 0.48), int(ch * 0.16)), 0, 0, 360, emas_g, th, A)
    else:
        dome = np.zeros((H_, W_), np.uint8)
        cv2.ellipse(dome, (cx, y0), (cw // 2, lh), 0, 180, 360, 255, -1, A)
        cv2.ellipse(img, (cx, y0), (cw // 2, lh), 0, 180, 360, kayu, -1, A)
        cv2.ellipse(img, (cx, y0 - lh // 3), (int(cw * 0.4), int(lh * 0.45)), 0, 200, 340, (60, 110, 175, 255),
                    max(2, th), A)
        pita = np.zeros_like(img)
        for bx in (x0 + int(cw * 0.17), x1 - int(cw * 0.17)):
            cv2.rectangle(pita, (bx - cw // 30, y0 - lh), (bx + cw // 30, y0), emas, -1)
        m = (dome > 0) & (pita[..., 3] > 0)
        img[m] = pita[m]
        cv2.ellipse(img, (cx, y0), (cw // 2, lh), 0, 180, 360, garis, th, A)
        cv2.line(img, (x0, y0), (x1, y0), garis, th, A)
    cv2.rectangle(img, (x0, y0), (x1, y1), garis, th)
    # gembok
    gw, gh = int(cw * 0.15), int(ch * 0.3)
    gy = y0 - (int(ch * 0.08) if not buka else -int(ch * 0.06))
    cv2.rectangle(img, (cx - gw // 2, gy), (cx + gw // 2, gy + gh), emas, -1)
    cv2.rectangle(img, (cx - gw // 2, gy), (cx + gw // 2, gy + gh), emas_g, max(1, th // 2 + 1))
    cv2.circle(img, (cx, gy + gh // 2 - 1), max(2, gw // 6), garis, -1, A)
    cv2.line(img, (cx, gy + gh // 2), (cx, gy + int(gh * 0.8)), garis, max(1, gw // 8), A)
    return _pre(img), (x0, y0, x1, y1)


def _buat_sinar(zw, zh):
    """Kolom cahaya emas di atas peti (tempat melepas harta)."""
    xs = np.linspace(-1, 1, zw, dtype=np.float32)[None, :]
    ys = np.linspace(0, 1, zh, dtype=np.float32)[:, None]
    a = np.clip(1 - xs ** 2, 0, 1) ** 1.5 * (0.25 + 0.75 * ys ** 1.3)
    rgba = np.zeros((zh, zw, 4), np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = 120, 225, 255
    out = []
    for kuat in (0.22, 0.45):
        rgba[..., 3] = (a * 255 * kuat).astype(np.uint8)
        out.append(_pre(rgba))
    return out


# ---------------------------------------------------------------------
# Ikon menu
# ---------------------------------------------------------------------

def ikon(img, c, r):
    x, y = int(c[0]), int(c[1])
    P = lambda dx, dy: (int(x + dx * r), int(y + dy * r))  # noqa: E731
    badan, garis = (85, 120, 255), (40, 50, 150)
    t = max(2, r // 5)
    for k, dx in enumerate((-0.62, -0.22, 0.22, 0.62)):
        pts = np.array([P(dx * (1 + i * 0.12) + 0.13 * math.sin(i * 1.4 + k * 1.7), 0.05 + i * 0.22) for i in range(5)],
                       np.int32)
        cv2.polylines(img, [pts], False, garis, t + 2, A)
        cv2.polylines(img, [pts], False, badan, t, A)
    cv2.circle(img, P(0.86, 0.9), max(3, int(r * 0.2)), (25, 140, 205), -1, A)
    cv2.circle(img, P(0.86, 0.9), max(2, int(r * 0.15)), EMAS, -1, A)
    cv2.ellipse(img, P(0, -0.3), (int(r * 0.66), int(r * 0.6)), 0, 0, 360, garis, -1, A)
    cv2.ellipse(img, P(0, -0.3), (int(r * 0.6), int(r * 0.54)), 0, 0, 360, badan, -1, A)
    for sx in (-1, 1):
        cv2.circle(img, P(sx * 0.24, -0.32), max(2, int(r * 0.17)), (255, 255, 255), -1, A)
        cv2.circle(img, P(sx * 0.24 + 0.04, -0.3), max(1, int(r * 0.08)), (30, 30, 30), -1, A)
        cv2.ellipse(img, P(sx * 0.4, -0.08), (max(1, int(r * 0.1)), max(1, int(r * 0.05))), 0, 0, 360,
                    (170, 150, 255), -1, A)
    cv2.ellipse(img, P(-0.15, -0.62), (max(1, int(r * 0.16)), max(1, int(r * 0.08))), -20, 0, 360,
                (170, 200, 255), -1, A)


games.IKON["GURITA"] = ikon


# ---------------------------------------------------------------------
# Gambar petunjuk: jari ditekuk -> tentakel mengambil
# ---------------------------------------------------------------------

def gambar_petunjuk(img, cx, cy, s, t, judul="TANGANMU JADI GURITA!"):
    k = 0.5 + 0.5 * math.sin(t * 2.4)
    tekuk = k > 0.55
    bw, bh = int(600 * s), int(285 * s)
    x0, y0 = int(cx - bw / 2), int(cy - bh / 2)
    blend_rect(img, x0, y0, x0 + bw, y0 + bh, (60, 35, 10), 0.62)
    cv2.rectangle(img, (x0, y0), (x0 + bw, y0 + bh), (230, 200, 120), 2, A)
    if judul:
        teks(img, judul, cx, y0 + 34 * s, 0.75 * s, (255, 255, 255), 2)
    # tangan (telapak menghadap kamera), telunjuk & jari tengah menekuk
    hx, hy = cx - 170 * s, cy + 50 * s
    kulit, gk = (170, 200, 238), (60, 80, 110)
    jari_ = [(-0.95, -0.15, -150, 0.55), (-0.5, -0.75, -100, 0.95), (-0.05, -0.85, -90, 1.05), (0.4, -0.78, -80, 0.95),
             (0.8, -0.55, -65, 0.75)]
    for i, (bx, by, ang, ln) in enumerate(jari_):
        c_ = k if i in (1, 2) else 0.05
        L = ln * 62 * s * (1 - 0.68 * c_)
        b = (hx + bx * 40 * s, hy + by * 40 * s)
        e = (b[0] + L * math.cos(math.radians(ang)), b[1] + L * math.sin(math.radians(ang)))
        cv2.line(img, _ip(b), _ip(e), gk, int(26 * s), A)
        cv2.line(img, _ip(b), _ip(e), kulit, int(19 * s), A)
        if c_ > 0.5:
            cv2.circle(img, _ip(e), int(9 * s), (140, 170, 215), -1, A)
    cv2.ellipse(img, _ip((hx, hy)), (int(46 * s), int(50 * s)), 0, 0, 360, gk, -1, A)
    cv2.ellipse(img, _ip((hx, hy)), (int(42 * s), int(46 * s)), 0, 0, 360, kulit, -1, A)
    cv2.arrowedLine(img, _ip((cx - 75 * s, cy + 5 * s)), _ip((cx + 15 * s, cy + 5 * s)), (0, 230, 255),
                    max(2, int(5 * s)), A, tipLength=0.35)
    # gurita kecil: satu tentakel mengambil koin
    ox, oy = cx + 175 * s, cy + 62 * s
    badan, garis, isap = WARNA_G[0][0], WARNA_G[0][2], WARNA_G[0][3]
    P = np.array([(ox - 10 * s + math.sin(t * 2 + u * 3) * 8 * s * u, oy - 30 * s - u * 112 * s)
                  for u in np.linspace(0, 1, 12)], np.float64)
    if tekuk:
        ang = -math.pi / 2
        q = P[7].copy()
        for i in range(8, 12):
            ang += 0.9 * (0.5 + (i - 7) * 0.25)
            q = q + 11 * s * np.array([math.cos(ang), math.sin(ang)])
            P[i] = q
    for j_, dx in enumerate((-40, 40, -22, 22)):
        bb = np.array([(ox + dx * s * (1 + u * 0.3), oy + 10 * s + u * 28 * s + math.sin(t * 3 + j_) * 3 * s)
                       for u in np.linspace(0, 1, 6)], np.float64)
        gambar_tentakel(img, bb, 60 * s, 2, badan, garis, isap, 1.0, 1, False)
    gambar_tentakel(img, P, 60 * s, 1, badan, garis, isap, 1.0, 1, False)
    koin = Harta("KOIN", 0, 0, 720 * s, t)
    koin.ph, koin.r = 0, 15 * s
    if tekuk:
        koin.x, koin.y = P[-1][0] + 4 * s, P[-1][1] + 14 * s
    else:
        koin.x, koin.y = P[-1][0] + 26 * s, P[-1][1] + 40 * s + 20 * s * ((t * 2.4) % 1)
    gambar_harta(img, koin, t)
    cv2.circle(img, _ip((ox, oy)), int(36 * s), garis, -1, A)
    cv2.circle(img, _ip((ox, oy)), int(33 * s), badan, -1, A)
    for sx in (-1, 1):
        cv2.circle(img, _ip((ox + sx * 13 * s, oy - 4 * s)), int(10 * s), (255, 255, 255), -1, A)
        cv2.circle(img, _ip((ox + sx * 13 * s + 2 * s, oy - 6 * s)), int(5 * s), (30, 30, 30), -1, A)
    warna = (0, 230, 255) if tekuk else (255, 255, 255)
    teks(img, "TEKUK JARI" if tekuk else "LURUSKAN JARI", hx, y0 + bh - 14 * s, 0.7 * s, warna, 2)
    teks(img, "= AMBIL!" if tekuk else "= LEPAS", ox, y0 + bh - 14 * s, 0.7 * s, warna, 2)


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class Gurita(Game):
    NAME = "GURITA"
    HELP = ["GURITA: tiap jari = satu tentakel | TEKUK jari = ambil harta, LURUSKAN = lepas / lempar",
            "Lepas harta di cahaya emas di atas PETI (berturut-turut = COMBO) | jangan sentuh UBUR-UBUR"]
    TOAST = "GURITA: tanganmu jadi gurita! Tekuk jari untuk mengambil harta, luruskan untuk melepas"

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.size = None
        self.w, self.h = 1280, 720
        self.layer = None
        self.layer_t = -9.0
        self.reset(0.0)

    # ----------------------------------------------------------------- status
    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state, self.t0 = "siap", now
        self.score, self.lives = 0, NYAWA
        self.elapsed = 0.0
        self.items, self.jellies, self.parts, self.popups = [], [], [], []
        self.okto = []
        self.next_spawn, self.next_jelly = 0.6, UBUR_MULAI
        self.combo, self.last_setor, self.best_combo, self.count, self.grabs = 0, -9.0, 0, 0, 0
        self.kebal = -9.0
        self.flash_t, self.flash_c = -9.0, (255, 255, 255)
        self.shake_t = -9.0
        self.paused = False
        self.no_hand = now
        self.chest_side = random.choice((-1, 1))
        self.lid = 0.0
        self.lid_bump = -9.0
        self.new_best = False
        self.title = ""
        self.first_jelly = None
        self.sfx_last = {}
        self.hitung = 3
        self.now = now
        if self.size is not None:
            self._siapkan(self.size[0], self.size[1])

    def buttons(self, w, h):
        return self.center_buttons(["GURITA:MAIN LAGI"], w, h, 0.7) if self.state == "selesai" else []

    def click(self, label, now):
        if label == "GURITA:MAIN LAGI":
            self.reset(now)

    def _bunyi(self, key, jeda=0.08):
        if self.now - self.sfx_last.get(key, -9) >= jeda:
            self.sfx_last[key] = self.now
            self.sfx(key)

    def _selesai(self, now, judul):
        self.state, self.t0, self.title = "selesai", now, judul
        self.new_best = self.scores.submit("gurita", self.score)
        self._bunyi("kalah" if self.lives <= 0 else "menang", 0)

    # ----------------------------------------------------------------- ukuran layar
    def _siapkan(self, w, h):
        key = (w, h, self.chest_side, int(self.top))
        if self.size == key:
            return
        baru = self.size is None or self.size[:2] != (w, h)
        self.size = key
        self.sand_h = max(12, int(0.075 * h))
        self.floor_y = h - int(self.sand_h * 0.55)
        self.cw, self.ch = int(0.2 * h), int(0.13 * h)
        self.chest_x = int(w * (0.12 if self.chest_side < 0 else 0.88))
        if baru:
            self.pasir, amp = _buat_pasir(w, self.sand_h)
            self.peti = [_buat_peti(self.cw, self.ch, False), _buat_peti(self.cw, self.ch, True)]
            lw = 256
            lh = max(8, int(round(lw * h / w)))
            ys, xs = np.mgrid[0:lh, 0:lw].astype(np.float32)
            self.lx, self.ly = xs * (1280.0 / lw), ys * (1280.0 / lw)
            ky = (ys / lh)[..., None]
            atas, bawah = np.array([215, 185, 70], np.float32), np.array([120, 60, 15], np.float32)
            self.ltint = (atas + (bawah - atas) * ky) * WARNA_AIR
            self.ldepth = np.clip(1.0 - ys / lh, 0, 1) ** 1.3
            self.layer = None
            self.bubbles = []
        spr, (bx0, by0, bx1, by1) = self.peti[0]
        sh_, sw_ = spr[0].shape[:2]
        self.peti_xy = (self.chest_x - sw_ // 2, self.floor_y + int(self.ch * 0.12) - sh_)
        self.chest_top = self.peti_xy[1] + by0
        zw = int(self.cw * 1.25)
        self.zone = (self.chest_x - zw / 2, self.chest_x + zw / 2)
        zh = max(10, int(self.chest_top - self.top))
        self.sinar = _buat_sinar(zw, zh)
        self.sinar_xy = (int(self.zone[0]), int(self.top))
        rng = random.Random(w * 7 + h + self.chest_side)
        self.rumput = []
        x = rng.uniform(0.01, 0.05) * w
        while x < w:
            if abs(x - self.chest_x) > self.cw * 0.85:
                self.rumput.append((x, rng.uniform(0.1, 0.24) * h, rng.uniform(0, 6.3), rng.uniform(0.012, 0.02) * h,
                                    rng.choice(((40, 140, 60), (60, 160, 90), (50, 120, 110)))))
            x += rng.uniform(0.07, 0.13) * w
        self.r_x = np.array([r_[0] for r_ in self.rumput])
        self.r_h = np.array([r_[1] for r_ in self.rumput])
        self.r_ph = np.array([r_[2] for r_ in self.rumput])
        self.r_tb = np.array([r_[3] for r_ in self.rumput])

    # ----------------------------------------------------------------- update
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self.now = now
        dt = min(max(dt, 0.0), 0.05)
        self._siapkan(w, h)
        self._tangan(hands, now, dt)
        if any(o.tampak(now) for o in self.okto):
            self.no_hand = now
        if self.state == "siap":
            sisa = 3 - int((now - self.t0) / 1.0)
            if sisa != self.hitung and sisa > 0:
                self.hitung = sisa
                self._bunyi("hitung", 0)
            if now - self.t0 >= 3.2:
                self.state = "main"
                self.no_hand = max(self.no_hand, now - 1.0)
        elif self.state == "main":
            self.paused = now - self.no_hand > 1.5
            if not self.paused:
                self.elapsed += dt
                self._spawn(now)
                self._ubur(dt, now)
                self._harta(dt, now)
                self._sengat(now)
                if self.lives <= 0:
                    self._selesai(now, "KEHABISAN NYAWA!")
                elif self.elapsed >= WAKTU:
                    self._selesai(now, "WAKTU HABIS!")
        self._pegang(now)
        self._efek(dt, now)
        dekat = any(it.pegang is not None and abs(it.x - self.chest_x) < 0.35 * h for it in self.items)
        dekat = dekat or any(it.jatuh and self.zone[0] <= it.x <= self.zone[1] for it in self.items)
        target = 1.0 if (dekat or now - self.lid_bump < 0.6) else 0.0
        self.lid += (target - self.lid) * min(1.0, dt * 10)

    def _tangan(self, hands, now, dt):
        h, w = self.h, self.w
        obs = [list(p[:21]) for p in hands[:2] if len(p) >= 21]
        palms = [((p[0][0] + p[5][0] + p[9][0] + p[13][0] + p[17][0]) / 5,
                  (p[0][1] + p[5][1] + p[9][1] + p[13][1] + p[17][1]) / 5) for p in obs]
        cand = [o for o in self.okto]
        pakai_o, pasang = set(), {}
        pairs = sorted(((math.hypot(palms[i][0] - o.C[0], palms[i][1] - o.C[1]), i, oi)
                        for i in range(len(obs)) for oi, o in enumerate(cand)))
        for d, i, oi in pairs:
            if i in pasang or oi in pakai_o or d > 0.3 * w:
                continue
            pasang[i] = oi
            pakai_o.add(oi)
        for i, p in enumerate(obs):
            if i in pasang:
                cand[pasang[i]].lihat(p, now, dt, h)
            else:
                used = {o.slot for o in self.okto}
                pref = 0 if palms[i][0] < w / 2 else 1
                slot = pref if pref not in used else (1 - pref if (1 - pref) not in used else pref)
                o = GuritaTangan(slot, p, now)
                self.okto.append(o)
        hidup = []
        for o in self.okto:
            if o.langkah(now, dt, h):
                hidup.append(o)
            else:
                for f in range(5):
                    if o.hold[f] is not None:
                        self._lepas(o, f, now, False)
        self.okto = hidup

    def _pegang(self, now):
        main = self.state == "main" and not self.paused
        for o in self.okto:
            vis = o.tampak(now)
            for f in range(5):
                it = o.hold[f]
                lemas = now < o.limp[f]
                if it is not None:
                    if not o.curl[f] or lemas or not vis or self.state != "main":
                        self._lepas(o, f, now, not lemas and self.state == "main")
                elif o.curl[f] and not lemas and main and vis:
                    tip = o.P[f, -4:]
                    best, bd = None, 1e9
                    for h_ in self.items:
                        if h_.pegang is not None or not h_.hidup:
                            continue
                        d = float(np.min(np.hypot(tip[:, 0] - h_.x, tip[:, 1] - h_.y))) - h_.r
                        if d < bd:
                            best, bd = h_, d
                    if best is not None and bd < JARAK_AMBIL * o.se:
                        o.hold[f] = best
                        best.pegang = (o, f)
                        best.jatuh = False
                        best.darat = None
                        self.grabs += 1
                        self._bunyi("pilih", 0.1)
                        for _ in range(6):
                            a = random.uniform(0, 2 * math.pi)
                            self.parts.append([best.x, best.y, math.cos(a) * 0.12 * self.h, math.sin(a) * 0.12 * self.h,
                                               now, 0.6, (255, 250, 230), random.uniform(0.004, 0.008) * self.h, "b"])

    def _lepas(self, o, f, now, lempar):
        it = o.hold[f]
        o.hold[f] = None
        if it is None:
            return
        it.pegang = None
        it.jatuh = bool(lempar)
        k = LEMPAR if lempar else 0.2
        it.vx, it.vy = it.vx * k, it.vy * k
        sp = math.hypot(it.vx, it.vy)
        if sp > 2.0 * self.h:
            it.vx, it.vy = it.vx * 2.0 * self.h / sp, it.vy * 2.0 * self.h / sp
        if lempar:
            self._bunyi("lempar" if sp > 0.7 * self.h else "taruh", 0.1)

    def _spawn(self, now):
        if self.elapsed < self.next_spawn:
            return
        h, w = self.h, self.w
        prog = min(1.0, self.elapsed / WAKTU)
        self.next_spawn = self.elapsed + (1.7 - 0.9 * prog) * random.uniform(0.8, 1.2)
        if sum(1 for it in self.items if it.hidup) >= 14:
            return
        n = 2 if random.random() < 0.12 + 0.3 * prog else 1
        jenis = list(BENDA)
        bobot = [BENDA[j][3] * (1 + prog * (0.8 if BENDA[j][0] >= 4 else 0)) for j in jenis]
        x0 = random.uniform(0.06 * w, 0.94 * w)
        for k in range(n):
            for _ in range(10):
                x = x0 + k * random.uniform(-0.08, 0.08) * w
                if 0.05 * w < x < 0.95 * w and not (self.zone[0] - 0.04 * w < x < self.zone[1] + 0.04 * w):
                    break
                x0 = random.uniform(0.06 * w, 0.94 * w)
            else:
                continue
            j = random.choices(jenis, bobot)[0]
            it = Harta(j, x, self.top + 0.05 * h + k * 0.04 * h, h, now)
            self.items.append(it)
            for _ in range(5):
                self.parts.append([x + random.uniform(-1, 1) * it.r, it.y, random.uniform(-0.03, 0.03) * h,
                                   -random.uniform(0.05, 0.15) * h, now, 0.7, (255, 250, 230),
                                   random.uniform(0.003, 0.007) * h, "b"])

    def _harta(self, dt, now):
        h, w = self.h, self.w
        zx0, zx1 = self.zone
        keep = []
        vmax = 2.2 * h
        for it in self.items:
            if not it.hidup:
                continue
            if it.pegang is not None:
                o, f = it.pegang
                tip = o.P[f, -1]
                it.vy += 0.5 * h * it.berat * dt
                damp = math.exp(-2.2 * dt)
                it.vx *= damp
                it.vy *= damp
                nx, ny = it.x + it.vx * dt, it.y + it.vy * dt
                L = it.r * 0.95
                dx, dy = nx - tip[0], ny - tip[1]
                d = math.hypot(dx, dy)
                if d > L:
                    nx, ny = tip[0] + dx / d * L, tip[1] + dy / d * L
                if dt > 0:
                    it.vx, it.vy = (nx - it.x) / dt, (ny - it.y) / dt
                it.x, it.y = nx, ny
                it.ang += (math.atan2(-(nx - tip[0]), max(1e-3, ny - tip[1])) * 0.8 - it.ang) * min(1.0, dt * 8)
            else:
                g, drag = 0.11 * h * it.berat * TENGGELAM, 1.1
                if it.jatuh:
                    if zx0 <= it.x <= zx1 and it.y < self.chest_top + it.r:
                        it.vx += ((self.chest_x - it.x) * 7.0 - it.vx * 2.5) * dt
                        g, drag = 1.3 * h, 2.2
                    else:
                        g, drag = 0.55 * h, 1.5
                elif it.darat is None:
                    it.vx += math.sin(now * 0.9 + it.ph) * 0.02 * h * dt
                it.vy += g * dt
                e = math.exp(-drag * dt)
                it.vx *= e
                it.vy *= e if it.vy > 0 or not it.jatuh else math.exp(-0.8 * dt)
                it.x += it.vx * dt
                it.y += it.vy * dt
                it.ang += it.spin * dt
                it.spin *= math.exp(-0.5 * dt)
                if it.x < it.r:
                    it.x, it.vx = it.r, abs(it.vx) * 0.5
                elif it.x > w - it.r:
                    it.x, it.vx = w - it.r, -abs(it.vx) * 0.5
                if it.y < self.top + it.r:
                    it.y, it.vy = self.top + it.r, abs(it.vy) * 0.3
                if (abs(it.x - self.chest_x) < self.cw * 0.5 and it.y > self.chest_top - it.r * 0.4
                        and now - it.lahir > 0.3):
                    self._setor(it, now)
                    continue
                lantai = self.floor_y - it.r * 0.4
                if it.y >= lantai:
                    it.y, it.vy = lantai, 0.0
                    it.vx *= math.exp(-6 * dt)
                    it.jatuh = False
                    if it.darat is None:
                        it.darat = now
                    elif now - it.darat > LAMA_PASIR + 0.8:
                        it.hidup = False
                        continue
            sp = math.hypot(it.vx, it.vy)
            if sp > vmax:
                it.vx, it.vy = it.vx * vmax / sp, it.vy * vmax / sp
            keep.append(it)
        self.items = keep

    def _setor(self, it, now):
        it.hidup = False
        self.combo = self.combo + 1 if now - self.last_setor < JEDA_COMBO else 1
        self.last_setor = now
        poin = it.nilai * self.combo
        self.score += poin
        self.count += 1
        self.best_combo = max(self.best_combo, self.combo)
        self.lid_bump = now
        h = self.h
        self.popups.append((f"+{poin}", self.chest_x + random.uniform(-0.03, 0.03) * h, self.chest_top - 0.06 * h, now,
                            EMAS, 1.0))
        if self.combo >= 2:
            self.popups.append((f"COMBO x{self.combo}!", self.chest_x, self.chest_top - 0.16 * h, now,
                                (80, 235, 255), 1.25))
            self._bunyi("combo", 0.05)
        else:
            self._bunyi("benar", 0.05)
        for _ in range(16):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(0.15, 0.45) * h
            self.parts.append([it.x, self.chest_top, math.cos(a) * sp, -abs(math.sin(a)) * sp, now,
                               random.uniform(0.5, 0.9), random.choice((EMAS, (255, 255, 255), (120, 240, 255))),
                               random.uniform(0.008, 0.016) * h, "k"])
        for o in self.okto:
            o.kilau_emas = now

    def _ubur(self, dt, now):
        h, w = self.h, self.w
        el = self.elapsed
        mau = 0 if el < UBUR_MULAI else min(UBUR_MAKS, 1 + int((el - UBUR_MULAI) / 22))
        if sum(1 for j in self.jellies if not j.pergi) < mau and el >= self.next_jelly:
            kiri = random.random() < 0.5
            x = -0.06 * w if kiri else 1.06 * w
            y = random.uniform(0.3, 0.62) * h
            j = Ubur(x, y, 0.055 * h, random.uniform(0.25, 0.75) * w, now)
            self.jellies.append(j)
            self.next_jelly = el + random.uniform(3, 6)
            if self.first_jelly is None:
                self.first_jelly = now
        keep = []
        for j in self.jellies:
            j.umur += dt
            if j.umur > j.batas and not j.pergi:
                j.pergi = True
                j.tx = -0.3 * w if j.x < w / 2 else 1.3 * w
            if now >= j.t_next:
                j.vy -= random.uniform(0.09, 0.14) * h
                j.vx += max(-0.12 * h, min(0.12 * h, (j.tx - j.x) * 0.35)) + random.uniform(-0.03, 0.03) * h
                j.t_pulse = now
                j.t_next = now + random.uniform(1.2, 2.0)
                if not j.pergi and random.random() < 0.35:
                    j.tx = random.uniform(0.2, 0.8) * w
            j.vy += 0.035 * h * dt
            if j.y < self.top + 0.16 * h:
                j.vy += 0.3 * h * dt
            if j.y > self.floor_y - 0.26 * h:
                j.vy -= 0.4 * h * dt
            e = math.exp(-1.3 * dt)
            j.vx *= e
            j.vy *= e
            j.x += j.vx * dt
            j.y += j.vy * dt
            if j.pergi and (j.x < -0.15 * w or j.x > 1.15 * w):
                continue
            keep.append(j)
        self.jellies = keep

    def _sengat(self, now):
        if now < self.kebal:
            return
        for j in self.jellies:
            if now < j.dingin:
                continue
            jx, jy, rr = j.x, j.y + j.r * 0.2, j.r * 0.8  # kubah + pangkal tentakelnya
            for o in self.okto:
                if not o.tampak(now) or o.alpha < 0.5:
                    continue
                for f in range(5):
                    if now < o.limp[f]:
                        continue
                    P = o.P[f]
                    d = float(np.min(np.hypot(P[:, 0] - jx, P[:, 1] - jy)))
                    if d < rr + 0.06 * o.se:
                        self._kena(o, f, j, now)
                        return

    def _kena(self, o, f, j, now):
        h = self.h
        o.limp[f] = now + LAMA_LEMAS
        o.kilau_sengat = now
        if o.hold[f] is not None:
            self._lepas(o, f, now, False)
        self.lives -= 1
        self.kebal = now + 1.2
        j.dingin = now + 1.5
        dx, dy = j.x - o.C[0], j.y - o.C[1]
        d = math.hypot(dx, dy) or 1.0
        j.vx += dx / d * 0.35 * h
        j.vy += dy / d * 0.35 * h
        self.flash_t, self.flash_c = now, (255, 190, 255)
        self.shake_t = now
        self.popups.append(("SENGAT! -1 NYAWA", j.x, j.y - j.r * 1.4, now, (255, 150, 255), 1.1))
        self._bunyi("petir", 0)
        for _ in range(14):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(0.2, 0.5) * h
            self.parts.append([j.x, j.y, math.cos(a) * sp, math.sin(a) * sp, now, random.uniform(0.3, 0.55),
                               random.choice(((255, 255, 255), (120, 255, 255), (255, 170, 255))), 0.02 * h, "z"])

    def _efek(self, dt, now):
        h, w = self.h, self.w
        keep = []
        for p in self.parts:
            if now - p[4] > p[5]:
                continue
            e = math.exp(-2.2 * dt)
            p[2] *= e
            p[3] *= e
            if p[8] == "b":
                p[3] -= 0.25 * h * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            keep.append(p)
        self.parts = keep[-160:]
        mau = int(18 * w / 1280)
        awal = not self.bubbles
        while len(self.bubbles) < mau:
            if random.random() < 0.6 and self.rumput:
                rx = random.choice(self.rumput)[0]
            else:
                rx = random.uniform(0, w)
            y = random.uniform(self.top, self.floor_y) if awal else self.floor_y - random.uniform(0, 0.05) * h
            self.bubbles.append([rx, y, random.uniform(0.004, 0.011) * h, random.uniform(0, 6.3),
                                 random.uniform(0.07, 0.15) * h])
        keep = []
        for b in self.bubbles:
            b[1] -= b[4] * dt
            b[0] += math.sin(now * 3 + b[3]) * 0.03 * h * dt
            if b[1] > self.top + b[2]:
                keep.append(b)
        self.bubbles = keep
        self.popups = [pp for pp in self.popups if now - pp[3] < 1.2]
        if self.state == "main" and any(it.pegang is not None for it in self.items) and random.random() < dt * 12:
            self.parts.append([random.uniform(*self.zone), random.uniform(self.top + 0.1 * h, self.chest_top), 0.0,
                               -0.08 * h, now, 0.9, random.choice((EMAS, (200, 250, 255))), 0.007 * h, "k"])

    # ----------------------------------------------------------------- gambar
    def _air(self, img, now):
        h, w = img.shape[:2]
        if self.layer is None or self.layer.shape[:2] != (h, w) or now - self.layer_t > 1 / 10 or now < self.layer_t:
            self.layer_t = now
            t = now % 1000.0
            X, Y = self.lx, self.ly
            u = X * 0.045 + 0.9 * np.sin(Y * 0.03 + t * 0.6)
            v = Y * 0.05 + 0.9 * np.sin(X * 0.034 - t * 0.5)
            c = 1.0 - np.abs(np.sin(u + t * 0.7) + np.sin(v - t * 0.55)) * 0.5
            c = (c ** 7) * self.ldepth
            sinar = np.zeros_like(X)
            for k, (x0, lw_) in enumerate(((180, 60), (520, 90), (860, 55), (1150, 80))):
                xx = X - Y * 0.32 - x0 - 40 * math.sin(t * 0.25 + k * 1.7)
                sinar += np.exp(-(xx / lw_) ** 2)
            sinar *= self.ldepth ** 1.5 * 0.55
            L = self.ltint + (c * 70 + sinar * 38)[..., None] * np.array([1.0, 1.0, 0.82], np.float32)
            self.layer = cv2.resize(np.clip(L, 0, 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_LINEAR)
        cv2.addWeighted(img, 1 - WARNA_AIR, self.layer, 1.0, 0, dst=img)

    def _gambar_rumput(self, img, now):
        if not self.rumput:
            return
        h, n = self.h, 9
        u = np.linspace(0, 1, n)[None, :]
        X = self.r_x[:, None] + np.sin(now * 1.1 + self.r_ph[:, None] + np.arange(n)[None, :] * 0.45) * 0.035 * h * u ** 1.3
        Y = np.broadcast_to(self.floor_y - self.r_h[:, None] * u, X.shape)
        Wd = self.r_tb[:, None] * (1 - 0.75 * u)
        kiri = np.stack([X - Wd, Y], -1)
        kanan = np.stack([X + Wd, Y], -1)[:, ::-1]
        polys = np.round(np.concatenate([kiri, kanan], 1)).astype(np.int32)
        daun = np.round(np.stack([X[:, [3, 5, 7]] + Wd[:, [3, 5, 7]] * np.array([1.6, -1.6, 1.6]),
                                  Y[:, [3, 5, 7]]], -1)).astype(int).tolist()
        for k, (x_, tinggi, ph, tebal, col) in enumerate(self.rumput):
            cv2.fillPoly(img, [polys[k]], col, A)
            cv2.polylines(img, [polys[k]], True, _gelap(col, 0.5), max(1, int(tebal * 0.18)), A)
            ax = (max(2, int(tebal * 1.3)), max(1, int(tebal * 0.5)))
            for q, (cx_, cy_) in enumerate(daun[k]):
                cv2.ellipse(img, (cx_, cy_), ax, -25 if q % 2 == 0 else -155, 0, 360, _terang(col, 0.25), -1, A)

    def _gambar_peti(self, img, now):
        h = self.h
        ada = any(it.pegang is not None for it in self.items)
        _tempel(img, self.sinar[1 if ada else 0], *self.sinar_xy)
        buka = self.lid > 0.5
        spr, (bx0, by0, bx1, by1) = self.peti[1 if buka else 0]
        bump = now - self.lid_bump
        dy = int(-0.012 * h * math.sin(bump * 18) * math.exp(-bump * 6)) if 0 <= bump < 0.8 else 0
        x0, y0 = self.peti_xy
        _tempel(img, spr, x0, y0 + dy)
        if buka:
            isi = min(1.0, self.count / 30.0)
            cx, cy = self.chest_x, self.chest_top + dy
            ew = int(self.cw * 0.44)
            for i in range(int(4 + isi * 10)):
                gx = cx + int(math.sin(i * 2.4) * ew * 0.8)
                gy = cy - int(isi * self.ch * 0.12 * (1 - abs(gx - cx) / max(1, ew))) + int(self.ch * 0.03)
                cv2.ellipse(img, (gx, gy), (max(2, int(self.ch * 0.07)), max(1, int(self.ch * 0.035))), 0, 0, 360,
                            EMAS, -1, A)
                cv2.ellipse(img, (gx, gy), (max(2, int(self.ch * 0.07)), max(1, int(self.ch * 0.035))), 0, 0, 360,
                            (20, 120, 170), 1, A)
            if int(now * 6) % 3 == 0:
                _bintang4(img, (cx + random.uniform(-ew, ew), cy - random.uniform(0, 0.05) * h), 0.012 * h,
                          (255, 255, 255), 1)
        s = ui_scale(self.w)
        lab_y = self.chest_top - 0.05 * h if not buka else self.chest_top - 0.13 * h
        teks(img, "PETI", self.chest_x, lab_y + dy, 0.7 * s, EMAS, 2)
        if ada and self.state == "main":
            k = abs(math.sin(now * 5))
            ay = lab_y - 0.05 * h - k * 0.025 * h
            cv2.arrowedLine(img, (self.chest_x, int(ay - 0.06 * h)), (self.chest_x, int(ay)), (0, 240, 255),
                            max(2, int(4 * s)), A, tipLength=0.45)

    def _gambar_okto(self, img, o, now):
        col, garis, isap = o.warna(now)
        for f in range(5):  # harta yang dipegang dulu, supaya ujung tentakel tampak melilitnya
            it = o.hold[f]
            if it is not None:
                gambar_harta(img, it, now)
        for f in (0, 4, 3, 1, 2):
            gambar_tentakel(img, o.P[f], o.se, f, col, garis, isap, o.alpha, o.arah_ikal[f], now < o.limp[f])
            if now < o.limp[f] and now - (o.limp[f] - LAMA_LEMAS) < 0.7:  # kilat listrik di tentakel tersengat
                P = o.P[f]
                pts = [_ip(P[i] + np.random.uniform(-1, 1, 2) * 0.03 * self.h) for i in range(0, NSEG, 2)]
                cv2.polylines(img, [np.array(pts, np.int32)], False, (255, 255, 200), 2, A)
        self._gambar_kepala(img, o, now, col, garis)

    def _gambar_kepala(self, img, o, now, col, garis):
        R = o.Rh
        if R < 4:
            return
        cx, cy = o.C
        ax = o.ax
        mc = (cx - ax[0] * R * 0.22, cy - ax[1] * R * 0.22)
        ang = math.degrees(math.atan2(ax[1], ax[0]))
        th = max(2, int(R * 0.08))
        ke = now - o.kilau_emas
        if 0 <= ke < 0.5:
            k = ke / 0.5
            cv2.ellipse(img, _ip(mc), (int(R * (1.25 + 0.7 * k)), int(R * (1.12 + 0.7 * k))), ang, 0, 360, EMAS,
                        max(1, int(R * 0.14 * (1 - k))), A)
        cv2.ellipse(img, _ip(mc), (int(R * 1.12) + th, int(R) + th), ang, 0, 360, garis, -1, A)
        cv2.ellipse(img, _ip(mc), (int(R * 1.12), int(R)), ang, 0, 360, col, -1, A)
        for dx, dy, rr in ((-0.5, -0.62, 0.1), (0.12, -0.78, 0.08), (0.58, -0.5, 0.09), (-0.78, 0.15, 0.07)):
            cv2.circle(img, _ip((cx + dx * R, cy + dy * R)), max(1, int(R * rr)), _gelap(col, 0.8), -1, A)
        cv2.ellipse(img, _ip((cx - R * 0.35, cy - R * 0.55)), (max(2, int(R * 0.32)), max(1, int(R * 0.16))), -25, 0,
                    360, _terang(col, 0.45), -1, A)
        # wajah (selalu tegak di layar)
        target = None
        bd = 1e9
        for it in self.items:
            if it.pegang is None and it.hidup:
                d = math.hypot(it.x - cx, it.y - cy)
                if d < bd:
                    target, bd = (it.x, it.y), d
        if target is None:
            target = (cx + ax[0] * 100, cy + ax[1] * 100)
        lemas = any(now < o.limp[f] for f in range(5))
        senang = now - o.kilau_emas < 0.8
        if now > o.kedip + 0.13:
            o.kedip = now + random.uniform(2.0, 4.5)
        kedip = o.kedip <= now <= o.kedip + 0.13
        er = max(3, int(R * 0.3))
        for sx in (-1, 1):
            ex, ey = cx + sx * R * 0.36, cy - R * 0.02
            if lemas:  # > <
                d_ = er * 0.7
                pts = [(ex - sx * d_, ey - d_), (ex + sx * d_ * 0.6, ey), (ex - sx * d_, ey + d_)]
                cv2.polylines(img, [np.array([_ip(q) for q in pts], np.int32)], False, (30, 30, 40),
                              max(2, int(R * 0.09)), A)
                continue
            if senang or kedip:
                a0, a1 = (200, 340) if senang else (20, 160)
                cv2.ellipse(img, _ip((ex, ey + (er * 0.3 if senang else 0))), (er, int(er * 0.7)), 0, a0, a1,
                            (30, 30, 40), max(2, int(R * 0.09)), A)
                continue
            cv2.circle(img, _ip((ex, ey)), er + max(1, th // 2), garis, -1, A)
            cv2.circle(img, _ip((ex, ey)), er, (255, 255, 255), -1, A)
            dx, dy = target[0] - ex, target[1] - ey
            d = math.hypot(dx, dy) or 1.0
            px, py = ex + dx / d * er * 0.42, ey + dy / d * er * 0.42
            cv2.circle(img, _ip((px, py)), max(2, int(er * 0.52)), (35, 30, 45), -1, A)
            cv2.circle(img, _ip((px - er * 0.18, py - er * 0.2)), max(1, int(er * 0.18)), (255, 255, 255), -1, A)
        for sx in (-1, 1):
            cv2.ellipse(img, _ip((cx + sx * R * 0.62, cy + R * 0.3)), (max(2, int(R * 0.15)), max(1, int(R * 0.08))),
                        0, 0, 360, _campur(col, (150, 130, 255), 0.6), -1, A)
        my = cy + R * 0.36
        banyak = sum(1 for f in range(5) if o.hold[f] is not None)
        if lemas:
            pts = [(cx - R * 0.18 + i * R * 0.06, my + math.sin(i * 1.6) * R * 0.04) for i in range(7)]
            cv2.polylines(img, [np.array([_ip(q) for q in pts], np.int32)], False, (30, 30, 40),
                          max(2, int(R * 0.06)), A)
        elif banyak >= 2 or senang:
            cv2.ellipse(img, _ip((cx, my)), (max(2, int(R * 0.12)), max(2, int(R * 0.14))), 0, 0, 360, (40, 30, 70),
                        -1, A)
        else:
            cv2.ellipse(img, _ip((cx, my - R * 0.06)), (max(2, int(R * 0.16)), max(1, int(R * 0.1))), 0, 20, 160,
                        (30, 30, 40), max(2, int(R * 0.07)), A)

    def draw(self, img, now):
        h, w = img.shape[:2]
        if self.size is None or self.size[:2] != (w, h):
            self.w, self.h = w, h
            self._siapkan(w, h)
        s = ui_scale(w)
        self._air(img, now)
        self._gambar_rumput(img, now)
        _tempel(img, self.pasir, 0, h - self.pasir[0].shape[0])
        self._gambar_peti(img, now)
        for it in self.items:
            if it.pegang is None and it.hidup:
                sk = min(1.0, (now - it.lahir) / 0.25) if now >= it.lahir else 1.0
                if it.darat is not None and now - it.darat > LAMA_PASIR:
                    sk *= max(0.0, 1 - (now - it.darat - LAMA_PASIR) / 0.8)
                if sk > 0.05:
                    gambar_harta(img, it, now, sk)
        for j in self.jellies:
            gambar_ubur(img, j, now)
        for o in sorted(self.okto, key=lambda o: o.slot):
            self._gambar_okto(img, o, now)
        for p in self.parts:
            k = 1 - (now - p[4]) / p[5]
            if k <= 0:
                continue
            sz = max(1, int(p[7] * (0.4 + 0.6 * k)))
            if p[8] == "k":
                _bintang4(img, (p[0], p[1]), sz, p[6], max(1, sz // 4))
            elif p[8] == "z":
                a = random.uniform(0, 2 * math.pi)
                q0 = (p[0], p[1])
                q1 = (p[0] + math.cos(a) * sz, p[1] + math.sin(a) * sz)
                q2 = (q1[0] + math.cos(a + 1.2) * sz * 0.6, q1[1] + math.sin(a + 1.2) * sz * 0.6)
                cv2.polylines(img, [np.array([_ip(q0), _ip(q1), _ip(q2)], np.int32)], False, p[6], 2, A)
            else:
                cv2.circle(img, _ip((p[0], p[1])), sz, p[6], 1, A)
        for b in self.bubbles:
            r = max(2, int(b[2]))
            cv2.circle(img, _ip((b[0], b[1])), r, (235, 250, 255), 1, A)
            cv2.circle(img, _ip((b[0] - r * 0.35, b[1] - r * 0.35)), max(1, r // 3), (255, 255, 255), -1, A)
        for msg, x, y, t0, color, sc in self.popups:
            k = (now - t0) / 1.2
            pop = round((0.9 + 0.25 * max(0.0, 0.2 - k) * 5) * sc * s * 20) / 20
            teks(img, msg, x, y - 0.06 * h * k, pop, color, 3)
        if now - self.shake_t < 0.35:
            k = 1 - (now - self.shake_t) / 0.35
            dx, dy = int(random.uniform(-1, 1) * 0.012 * h * k), int(random.uniform(-1, 1) * 0.012 * h * k)
            img[:] = np.roll(img, (dy, dx), axis=(0, 1))
        if now - self.flash_t < 0.3:
            k = 1 - (now - self.flash_t) / 0.3
            cv2.addWeighted(img, 1 - 0.3 * k, np.full_like(img, self.flash_c), 0.3 * k, 0, dst=img)
        self._hud(img, now, s)

    def _skor_nyawa(self, img, s):
        w = img.shape[1]
        y = self.top + int(46 * s)
        teks(img, f"SKOR {self.score}", w / 2, y, 1.2 * s, (255, 255, 255), 3)
        for i in range(NYAWA):
            cx, cy = int(w / 2 + (150 + i * 36) * s), int(y - 12 * s)
            if i < self.lives:
                cv2.circle(img, (cx, cy), int(12 * s), (80, 230, 80), -1, A)
            else:
                d = int(11 * s)
                cv2.line(img, (cx - d, cy - d), (cx + d, cy + d), (60, 60, 255), 4)
                cv2.line(img, (cx - d, cy + d), (cx + d, cy - d), (60, 60, 255), 4)
        return y

    def _hud(self, img, now, s):
        h, w = img.shape[:2]
        if self.state in ("main", "selesai"):
            y = self._skor_nyawa(img, s)
            sisa = max(0.0, WAKTU - self.elapsed)
            cx, cy = w / 2 - 205 * s, y - 12 * s
            progress_ring(img, (cx, cy), 21 * s, sisa / WAKTU, (0, 255, 255) if sisa > 10 else (60, 60, 255))
            teks(img, str(int(math.ceil(sisa))), cx, cy + 7 * s, 0.6 * s, (255, 255, 255), 2)
        hint_y = self.top + 0.115 * h
        if self.state == "siap":
            k = now - self.t0
            teks(img, "SIAP?" if k < 2.2 else "MULAI!", w / 2, self.top + 0.14 * h, 1.9 * s, (0, 255, 255), 5)
            gambar_petunjuk(img, w / 2, h * 0.5, s, now)
            teks(img, "Ambil harta, bawa ke cahaya di atas PETI, lalu lepas!", w / 2, h * 0.5 + 170 * s, 0.75 * s,
                 (255, 255, 255), 2)
        elif self.state == "main":
            if self.paused:
                _redup(img, 0.35)
                teks(img, "ANGKAT TANGANMU KE DEPAN KAMERA", w / 2, self.top + 0.16 * h, 1.1 * s, (0, 255, 255), 3)
                teks(img, "permainan dijeda", w / 2, self.top + 0.16 * h + 40 * s, 0.7 * s, (230, 230, 230), 2)
                gambar_petunjuk(img, w / 2, h * 0.56, s, now, judul=None)
                return
            msg = None
            ada = any(it.pegang is not None for it in self.items)
            if self.first_jelly is not None and now - self.first_jelly < 3.5:
                msg = ("AWAS UBUR-UBUR! Tentakel yang menyentuhnya tersengat", (255, 160, 255))
            elif ada:
                arah = "KIRI" if self.chest_side < 0 else "KANAN"
                msg = (f"Bawa ke cahaya PETI di {arah}, lalu LURUSKAN jari", (0, 240, 255))
            elif self.grabs == 0:
                msg = ("TEKUK JARI di dekat harta untuk MENGAMBIL", (255, 255, 255))
            elif self.elapsed < 25 and self.count == 0:
                msg = ("Lepas harta di cahaya emas: meluncur masuk PETI", (255, 255, 255))
            if msg:
                teks(img, msg[0], w / 2, hint_y, 0.75 * s, msg[1], 2)
        elif self.state == "selesai":
            _redup(img, 0.5)
            teks(img, self.title, w / 2, h * 0.34, 1.4 * s, (255, 255, 255), 3)
            teks(img, f"SKOR: {self.score}", w / 2, h * 0.46, 1.6 * s, (0, 255, 255), 4)
            teks(img, f"HARTA DI PETI: {self.count}   |   COMBO TERBAIK: x{self.best_combo}", w / 2, h * 0.54,
                 0.9 * s, (255, 255, 255), 2)
            best = "REKOR BARU!" if self.new_best else f"TERBAIK: {self.scores.best('gurita')}"
            teks(img, best, w / 2, h * 0.62, 0.9 * s, (80, 230, 80) if self.new_best else (220, 220, 220), 2)
