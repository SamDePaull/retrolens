"""Retrolens - perlengkapan bersama game DATE (BENANG MERAH, KUIS KOMPAK, HATI BERDUA) dan PAHLAWAN ENERGI.

Panggung : pemandangan (langit malam, studio kuis, senja, luar angkasa) di BELAKANG badan memakai segmentasi,
           plus lapisan cahaya resolusi kecil yang diberi pendar (bloom) lalu ditambahkan ke gambar
Partikel : kilau, konfeti, hati, titik cahaya
Musik    : satu pencampur suara (sounddevice) untuk musik latar & suara efek; semua suara dibuat dengan numpy
Kenangan : photostrip / foto hasil, otomatis disimpan ke folder hasil/ dengan watermark
"""
import math
import os
import threading
import time

import cv2
import numpy as np

import efek
import jari
from efek import SR, TONE, Teks, _filt, _noise, _norm, _osc, _place, _t, blit, make_heart, to_sprite
from games import HERE

# ===================== PENGATURAN =====================
LATAR = True          # pemandangan di belakang badan (butuh selfie_segmenter.tflite). False = latar kamera asli
LATAR_KUAT = 1.0      # 1 = latar asli tertutup penuh, 0.5 = setengah tembus
LEBAR_KERJA = 640     # lebar lapisan cahaya. Kecilkan (mis. 480) kalau terasa berat
VOLUME = 0.7          # volume musik & suara game DATE dan PAHLAWAN (0 - 1)
FOTO_OTOMATIS = True  # simpan photostrip / foto kenangan ke folder hasil/ secara otomatis
# ======================================================

BADAN = efek.BADAN
WATERMARK_FN = None  # diisi main.py: fungsi yang menggambar watermark di pojok kanan bawah
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober",
         "November", "Desember"]
PINK = (180, 105, 255)
BIRU = (255, 170, 60)

d, hsize, palm = efek.d, efek.hsize, efek.palm


# ---------------------------------------------------------------------
# Tangan
# ---------------------------------------------------------------------

def tegak(p):
    """[jempol, telunjuk, tengah, manis, kelingking] -> True kalau tegak."""
    return jari.fingers_up(p)


def terbuka(u):
    """Telapak terbuka: keempat jari tegak (jempol bebas)."""
    return sum(u[1:]) >= 4


def kepal(p, u):
    """Kepalan: keempat jari terlipat dan ujungnya dekat telapak."""
    if any(u[1:]):
        return False
    c, s = palm(p), hsize(p)
    return all(d(p[i], c) < 1.0 * s for i in (8, 12, 16, 20))


def bagi_pemain(hands, faces, w):
    """[tangan orang kiri, tangan orang kanan]. Dua tangan = urut dari kiri; satu tangan = dilihat sisi layarnya
    (garis tengah di antara dua wajah kalau ada, kalau tidak di tengah layar)."""
    if len(hands) >= 2:
        a, b = sorted(hands[:2], key=lambda p: palm(p)[0])
        return [a, b]
    if not hands:
        return [None, None]
    mid = w / 2
    if len(faces) >= 2:
        xs = sorted(f[1][0] for f in faces[:2])
        mid = (xs[0] + xs[1]) / 2
    return [hands[0], None] if palm(hands[0])[0] < mid else [None, hands[0]]


def wajah_info(f):
    """(pusat, jari-jari) wajah dari titik-titik MediaPipe."""
    fw = d(f[234], f[454])
    c = ((f[234][0] + f[454][0]) / 2, (f[10][1] + f[152][1]) / 2)
    return c, max(20.0, 0.62 * max(fw, d(f[10], f[152])))


# ---------------------------------------------------------------------
# Latar (dibuat sekali per ukuran layar)
# ---------------------------------------------------------------------

def _gradasi(h, w, stops):
    ys = np.linspace(0, 1, h, dtype=np.float32)
    pos = [p for p, _ in stops]
    col = np.stack([np.interp(ys, pos, [c[i] for _, c in stops]) for i in range(3)], 1).astype(np.float32)
    return np.repeat(col[:, None, :], w, axis=1)


def _radial(h, w, c, r, inner, outer):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    k = np.clip(np.sqrt((xx - c[0]) ** 2 + (yy - c[1]) ** 2) / r, 0, 1)[..., None]
    return np.array(inner, np.float32) * (1 - k) + np.array(outer, np.float32) * k


def _bintang(F, rng, jumlah, warna=(255, 255, 255), kuat=1.0, kilau=10):
    """Taburan bintang: titik tajam + pendar tipis, beberapa bintang besar berkilau (silang)."""
    h, w = F.shape[:2]
    s = w / 1280
    L = np.zeros((h, w), np.float32)
    xs, ys = rng.integers(0, w, jumlah), rng.integers(0, h, jumlah)
    v = rng.random(jumlah).astype(np.float32) ** 2.5
    L[ys, xs] = 0.25 + 0.75 * v
    core = cv2.GaussianBlur(L, (0, 0), 0.6 * s + 0.2) * 2.6
    halo = cv2.GaussianBlur(L * (L > 0.6), (0, 0), 2.5 * s) * 4.0
    for _ in range(kilau):
        x, y = int(rng.integers(0, w)), int(rng.integers(0, int(h * 0.75)))
        r = int(rng.uniform(8, 22) * s)
        cv2.line(L, (x - r, y), (x + r, y), 0.7, max(1, int(s)), cv2.LINE_AA)
        cv2.line(L, (x, y - r), (x, y + r), 0.7, max(1, int(s)), cv2.LINE_AA)
        cv2.circle(L, (x, y), max(1, int(2 * s)), 1.0, -1, cv2.LINE_AA)
    flare = cv2.GaussianBlur(L, (0, 0), 1.0 * s)
    F += ((core + halo + flare) * kuat)[..., None] * (np.array(warna, np.float32)[None, None, :] / 255 * 255)


def _bulan(F, c, r):
    h, w = F.shape[:2]
    glow = np.zeros((h, w), np.float32)
    cv2.circle(glow, (int(c[0]), int(c[1])), int(r), 1.0, -1, cv2.LINE_AA)
    F += cv2.GaussianBlur(glow, (0, 0), r * 1.2)[..., None] * np.array((120, 110, 110), np.float32) * 1.6
    F += cv2.GaussianBlur(glow, (0, 0), r * 0.25)[..., None] * np.array((60, 60, 70), np.float32)
    x0, y0, x1, y1 = int(c[0] - r - 2), int(c[1] - r - 2), int(c[0] + r + 3), int(c[1] + r + 3)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    k = np.sqrt((xx - c[0]) ** 2 + (yy - c[1]) ** 2) / r
    disk = np.clip((1 - k) * r * 0.7, 0, 1)
    shade = 0.82 + 0.18 * np.sqrt(np.clip(1 - k ** 2, 0, 1))
    rng = np.random.default_rng(5)
    crater = np.zeros_like(disk)
    for _ in range(9):
        a, rr = rng.uniform(0, 2 * np.pi), rng.uniform(0, 0.7)
        cx, cy, cr = c[0] + math.cos(a) * rr * r - x0, c[1] + math.sin(a) * rr * r - y0, rng.uniform(0.08, 0.22) * r
        cv2.circle(crater, (int(cx), int(cy)), int(cr), rng.uniform(0.08, 0.16), -1, cv2.LINE_AA)
    crater = cv2.GaussianBlur(crater, (0, 0), max(1.0, r * 0.03))
    col = np.array((228, 238, 248), np.float32) * (shade - crater)[..., None]
    roi = F[y0:y1, x0:x1]
    roi[:] = roi * (1 - disk[..., None]) + col * disk[..., None]


def _bukit(F, rng, y_frac, warna, amp=0.05):
    h, w = F.shape[:2]
    xs = np.linspace(0, 1, w, dtype=np.float32)
    curve = np.zeros(w, np.float32)
    for k in range(1, 5):
        curve += np.sin(xs * (2 + k * 2.3) * np.pi + rng.uniform(0, 6.28)) / k
    ys = (h * (y_frac - amp * curve / 2)).astype(np.int32)
    pts = np.concatenate([np.stack([np.arange(w), ys], 1), [[w - 1, h - 1], [0, h - 1]]]).astype(np.int32)
    m = np.zeros((h, w), np.uint8)
    cv2.fillPoly(m, [pts], 255, cv2.LINE_AA)
    a = m.astype(np.float32)[..., None] / 255
    F[:] = F * (1 - a) + np.array(warna, np.float32) * a


def langit_malam(w, h, rng):
    """BENANG MERAH: langit malam ungu-pink, bima sakti, bulan, bukit."""
    F = _gradasi(h, w, [(0, (42, 14, 10)), (0.42, (84, 28, 44)), (0.78, (126, 56, 122)), (1, (150, 92, 196))])
    sh, sw = max(8, h // 4), max(8, w // 4)
    n = efek.fbm(rng, sh, sw, 5, 3)
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    band = np.exp(-(((yy / sh) - (0.62 - 0.5 * xx / sw)) / 0.17) ** 2) * n ** 2.2
    band = cv2.resize(band, (w, h), interpolation=cv2.INTER_CUBIC)
    F += band[..., None] * np.array((150, 105, 135), np.float32)
    _bintang(F, rng, int(w * h / 1700), (255, 245, 240), 1.0, 12)
    _bulan(F, (w * 0.83, h * 0.22), h * 0.065)
    _bukit(F, rng, 0.9, (40, 14, 22), 0.05)
    _bukit(F, rng, 0.95, (26, 8, 14), 0.035)
    return np.clip(F, 0, 255).astype(np.uint8)


def studio(w, h, rng):
    """KUIS KOMPAK: studio kuis ungu-magenta dengan sinar matahari & bokeh."""
    F = _radial(h, w, (w * 0.5, h * 0.55), w * 0.75, (120, 28, 118), (24, 6, 18))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ang = np.arctan2(yy - h * 1.05, xx - w * 0.5)
    rays = 0.86 + 0.14 * (np.sin(ang * 16) > 0)
    F *= rays[..., None]
    L = np.zeros((h, w, 3), np.float32)
    cols = [(200, 120, 255), (90, 200, 255), (255, 200, 120), (220, 140, 255)]
    for _ in range(46):
        c = (int(rng.uniform(0, w)), int(rng.uniform(0, h)))
        r = int(rng.uniform(0.012, 0.05) * h)
        cv2.circle(L, c, r, [v * rng.uniform(0.15, 0.4) for v in cols[int(rng.integers(len(cols)))]], -1, cv2.LINE_AA)
    F += cv2.GaussianBlur(L, (0, 0), h * 0.006)
    # deretan lampu bohlam di tepi kiri & kanan (redup; yang menyala digambar di lapisan cahaya)
    for x in (int(w * 0.03), int(w * 0.97)):
        for i in range(9):
            cv2.circle(F, (x, int(h * (0.12 + i * 0.1))), max(3, int(h * 0.011)), (60, 90, 120), -1, cv2.LINE_AA)
    floor = np.clip((yy / h - 0.82) / 0.18, 0, 1)[..., None]
    F = F * (1 - 0.5 * floor) + np.array((70, 20, 60), np.float32) * 0.5 * floor
    return np.clip(F, 0, 255).astype(np.uint8)


def senja(w, h, rng):
    """HATI BERDUA: langit senja pink-jingga, matahari, awan tipis, bokeh hati."""
    F = _gradasi(h, w, [(0, (112, 40, 72)), (0.35, (150, 82, 200)), (0.68, (150, 160, 255)), (1, (120, 175, 250))])
    sun = np.zeros((h, w), np.float32)
    cv2.circle(sun, (int(w * 0.5), int(h * 0.74)), int(h * 0.09), 1.0, -1, cv2.LINE_AA)
    F += cv2.GaussianBlur(sun, (0, 0), h * 0.12)[..., None] * np.array((120, 190, 255), np.float32) * 1.6
    F += cv2.GaussianBlur(sun, (0, 0), h * 0.01)[..., None] * np.array((150, 230, 255), np.float32) * 0.8
    sh, sw = max(8, h // 6), max(8, w // 3)
    n = efek.fbm(rng, sh, sw, 4, 3)
    n = cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    cloud = np.clip((n - 0.55) * 3, 0, 1) * np.exp(-((yy - 0.42) / 0.2) ** 2)
    F = F * (1 - 0.35 * cloud[..., None]) + np.array((200, 170, 255), np.float32) * 0.35 * cloud[..., None]
    L = np.zeros((h, w, 3), np.float32)
    for _ in range(26):
        S = int(rng.uniform(0.03, 0.09) * h)
        P, A = make_heart(max(8, S), (205, 170, 255) if rng.random() < 0.6 else (255, 235, 255), False)
        x, y = int(rng.uniform(0, w - S)), int(rng.uniform(0, h * 0.8))
        L[y:y + S, x:x + S] += P[:L.shape[0] - y, :L.shape[1] - x] * rng.uniform(0.25, 0.5)
    F += cv2.GaussianBlur(L, (0, 0), h * 0.004)
    _bintang(F, rng, int(w * h / 9000), (255, 240, 255), 0.6, 4)
    return np.clip(F, 0, 255).astype(np.uint8)


def angkasa(w, h, rng):
    """PAHLAWAN ENERGI: luar angkasa gelap, nebula, bintang padat, planet besar."""
    F = _gradasi(h, w, [(0, (26, 8, 6)), (1, (40, 14, 10))])
    sh, sw = max(8, h // 4), max(8, w // 4)
    for col, base, kuat in (((170, 40, 180), 3, 70), ((210, 150, 30), 4, 55)):
        n = efek.fbm(rng, sh, sw, 5, base)
        m = np.clip(n - 0.45, 0, 1) ** 1.6 * 3
        m = cv2.resize(m, (w, h), interpolation=cv2.INTER_CUBIC)
        F += m[..., None] * np.array(col, np.float32) * kuat / 100
    _bintang(F, rng, int(w * h / 900), (255, 240, 230), 1.1, 16)
    # planet besar di kiri bawah
    c, r = (w * 0.1, h * 1.02), h * 0.36
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    k = np.sqrt((xx - c[0]) ** 2 + (yy - c[1]) ** 2) / r
    disk = np.clip((1 - k) * r * 0.5, 0, 1)
    lit = np.clip(((xx - c[0]) * 0.7 - (yy - c[1]) * 0.7) / r + 0.35, 0, 1)
    wob = cv2.resize(efek.fbm(rng, max(8, h // 8), max(8, w // 8), 2, 6), (w, h), interpolation=cv2.INTER_CUBIC)
    bands = 0.75 + 0.25 * np.sin((yy - c[1]) / r * 14 + 2 * wob)
    pcol = np.array((150, 95, 70), np.float32)[None, None, :] * (bands * lit)[..., None]
    F = F * (1 - disk[..., None]) + pcol * disk[..., None]
    rim = np.exp(-((k - 1) / 0.03) ** 2) * (lit + 0.2)
    F += rim[..., None] * np.array((255, 200, 120), np.float32) * 0.8
    # planet bercincin kecil di kanan atas
    c2, r2 = (int(w * 0.8), int(h * 0.2)), int(h * 0.04)
    cv2.ellipse(F, c2, (int(r2 * 2.3), int(r2 * 0.55)), -15, 180, 360, (150, 190, 220), max(1, r2 // 6), cv2.LINE_AA)
    cv2.circle(F, c2, r2, (90, 150, 210), -1, cv2.LINE_AA)
    cv2.ellipse(F, c2, (int(r2 * 2.3), int(r2 * 0.55)), -15, 0, 180, (170, 210, 235), max(1, r2 // 6), cv2.LINE_AA)
    return np.clip(F, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------
# Panggung: latar di belakang badan + lapisan cahaya
# ---------------------------------------------------------------------

class Panggung:
    """Dipakai di draw():  mulai(img, mask) -> gambar ke self.bg / self.fg (koordinat x self.k) -> selesai(img)."""

    def __init__(self, buat_latar):
        self.buat_latar = buat_latar
        self.base = None
        self._job = None
        self.alpha = None
        self.w = self.h = self.w2 = self.h2 = 0
        self.k = 0.5
        self.bg = self.fg = None
        self.flash = np.zeros(3, np.float32)

    def mulai(self, img, mask, latar=1.0):
        h, w = img.shape[:2]
        w2 = min(w, LEBAR_KERJA)
        h2 = max(2, int(round(h * w2 / w)))
        self.w, self.h, self.w2, self.h2, self.k = w, h, w2, h2, w2 / w
        self.alpha = self._alpha(mask, w2, h2)
        if LATAR and latar > 0.01 and self.alpha is not None:
            if (self.base is None or self.base.shape[:2] != (h, w)) and self._job != (w, h):
                self._job = (w, h)  # latar dibuat di thread lain (sekitar 0,3 detik) supaya layar tidak tersendat

                def run(size=(w, h)):
                    base = self.buat_latar(size[0], size[1], np.random.default_rng(7))
                    if self._job == size:
                        self.base = base
                threading.Thread(target=run, daemon=True).start()
            if self.base is not None and self.base.shape[:2] == (h, w):
                self._pasang_latar(img, latar)
        self.bg = np.zeros((h2, w2, 3), np.uint8)
        self.fg = np.zeros((h2, w2, 3), np.uint8)
        self.flash = np.zeros(3, np.float32)

    def _alpha(self, mask, w2, h2):
        """Badan = 1, latar = 0, di resolusi kerja (dihaluskan sedikit antar frame)."""
        if mask is None:
            self.alpha = None
            return None
        m = mask[:, :, 0] if mask.ndim == 3 else mask
        v = cv2.resize(m, (w2, h2), interpolation=cv2.INTER_AREA).astype(np.float32)
        a = np.abs(v - (255 - BADAN)) / 255
        a = cv2.GaussianBlur(a, (0, 0), 1.2)
        if self.alpha is not None and self.alpha.shape == a.shape:
            a = self.alpha * 0.35 + a * 0.65
        return a

    def _pasang_latar(self, img, latar):
        wb = np.clip((1 - self.alpha) * (LATAR_KUAT * latar * 255), 0, 255).astype(np.uint8)
        wb = cv2.cvtColor(cv2.resize(wb, (self.w, self.h), interpolation=cv2.INTER_LINEAR), cv2.COLOR_GRAY2BGR)
        bgp = cv2.multiply(self.base, wb, scale=1 / 255)
        cv2.multiply(img, cv2.bitwise_not(wb), dst=img, scale=1 / 255)
        cv2.add(img, bgp, dst=img)

    def P(self, pt):
        """Titik layar penuh -> titik lapisan cahaya."""
        return int(pt[0] * self.k), int(pt[1] * self.k)

    def badan(self, pt):
        """0..1: seberapa 'badan' titik layar ini (untuk efek yang sembunyi di belakang badan)."""
        if self.alpha is None:
            return 0.0
        x, y = self.P(pt)
        if 0 <= x < self.w2 and 0 <= y < self.h2:
            return float(self.alpha[y, x])
        return 0.0

    def selesai(self, img, pendar=1.0):
        """Gabungkan lapisan: belakang (terhalang badan) + depan, pendar dua lapis, tone map, tambahkan ke img."""
        w2, h2 = self.w2, self.h2
        L = self.bg.astype(np.float32)
        if self.alpha is not None:
            inv = cv2.cvtColor(1 - self.alpha, cv2.COLOR_GRAY2BGR)
            cv2.multiply(L, inv, dst=L)
        cv2.add(L, self.fg.astype(np.float32), dst=L)
        if pendar > 0:
            half = cv2.resize(L, (max(1, w2 // 2), max(1, h2 // 2)), interpolation=cv2.INTER_AREA)
            sm = cv2.resize(cv2.GaussianBlur(half, (0, 0), max(1.0, w2 * 0.002)), (w2, h2), interpolation=cv2.INTER_LINEAR)
            q = cv2.resize(half, (max(1, w2 // 8), max(1, h2 // 8)), interpolation=cv2.INTER_AREA)
            big = cv2.resize(cv2.GaussianBlur(q, (0, 0), max(1.0, w2 * 0.0015)), (w2, h2), interpolation=cv2.INTER_LINEAR)
            cv2.scaleAdd(sm, 0.8 * pendar, L, dst=L)
            cv2.scaleAdd(big, 1.2 * pendar, L, dst=L)
        if np.any(self.flash > 0):
            L += np.minimum(self.flash, 120).reshape(1, 1, 3)
        u8 = cv2.LUT(cv2.convertScaleAbs(L, alpha=0.5), TONE)
        cv2.add(img, cv2.resize(u8, (self.w, self.h), interpolation=cv2.INTER_LINEAR), dst=img)


def tambah(layer, P8, x, y, op=1.0):
    """Tambahkan (additive) sprite warna ke lapisan cahaya, pojok kiri atas di (x, y)."""
    h, w = layer.shape[:2]
    sh, sw = P8.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + sw), min(h, y + sh)
    if x1 <= x0 or y1 <= y0:
        return
    sp = P8[y0 - y:y1 - y, x0 - x:x1 - x]
    if op < 0.999:
        sp = cv2.convertScaleAbs(sp, alpha=op)
    roi = layer[y0:y1, x0:x1]
    cv2.add(roi, sp, dst=roi)


def sprite_putar(P8, I8, ang, skala=1.0):
    """Putar & skala sprite uint8 (lihat efek.to_sprite). Hasil persegi."""
    S = P8.shape[0]
    N = max(4, int(S * skala))
    M = cv2.getRotationMatrix2D((S / 2, S / 2), ang, skala)
    M[0, 2] += (N - S) / 2
    M[1, 2] += (N - S) / 2
    P = cv2.warpAffine(P8, M, (N, N), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))
    I = cv2.warpAffine(I8, M, (N, N), flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255))
    return P, I


# ---------------------------------------------------------------------
# Partikel
# ---------------------------------------------------------------------

KONFETI = [(80, 80, 255), (80, 220, 255), (255, 180, 60), (180, 105, 255), (120, 230, 120), (255, 255, 255)]


class Partikel:
    """Partikel sederhana. jenis: 'titik' (cahaya, di lapisan depan), 'kilau' (bintang 4 sudut),
    'konfeti' (kertas warna-warni), 'hati' (sprite hati)."""

    def __init__(self, rng=None):
        self.rng = rng or np.random.default_rng()
        self.items = []
        self.hati = {}

    def tambah(self, jenis, x, y, vx, vy, umur, ukuran, warna, g=0.0, hambat=0.0):
        self.items.append([jenis, float(x), float(y), float(vx), float(vy), 0.0, float(umur), float(ukuran), warna,
                           g, hambat, self.rng.uniform(0, 6.28), self.rng.uniform(-8, 8)])
        if len(self.items) > 900:
            del self.items[:len(self.items) - 900]

    def ledak(self, jenis, c, n, kec, umur, ukuran, warna, g=0.0, hambat=1.5, sebar=1.0, arah=None):
        for _ in range(n):
            a = self.rng.uniform(0, 2 * np.pi) if arah is None else arah + self.rng.normal(0, sebar)
            v = kec * self.rng.uniform(0.3, 1.0)
            col = warna if not isinstance(warna, list) else warna[int(self.rng.integers(len(warna)))]
            self.tambah(jenis, c[0], c[1], math.cos(a) * v, math.sin(a) * v, umur * self.rng.uniform(0.6, 1.2),
                        ukuran * self.rng.uniform(0.6, 1.3), col, g, hambat)

    def update(self, dt):
        keep = []
        for it in self.items:
            it[5] += dt
            if it[5] >= it[6]:
                continue
            k = math.exp(-it[10] * dt)
            it[3] *= k
            it[4] = it[4] * k + it[9] * dt
            if it[0] == "konfeti":
                it[3] += math.sin(it[5] * 6 + it[11]) * 60 * dt
            it[1] += it[3] * dt
            it[2] += it[4] * dt
            it[11] += it[12] * dt
            keep.append(it)
        self.items = keep

    def _hati(self, size, warna):
        key = (size, warna)
        if key not in self.hati:
            P, A = make_heart(size, warna, False)
            self.hati[key] = to_sprite(P, A)
        return self.hati[key]

    def gambar(self, img, pg):
        """img = gambar penuh (partikel tajam), pg = Panggung (cahaya di lapisan depan)."""
        A = cv2.LINE_AA
        for jenis, x, y, _vx, _vy, t, umur, ukuran, warna, _g, _h, rot, _sp in self.items:
            f = 1 - t / umur
            if jenis == "titik":
                r = max(1, int(ukuran * pg.k * (0.4 + 0.6 * f)))
                cv2.circle(pg.fg, pg.P((x, y)), r, [c * f for c in warna], -1, A)
            elif jenis == "kilau":  # memudar dengan mengecil (bukan menggelap) supaya rapi juga di latar terang
                r = ukuran * (0.3 + 0.7 * math.sin(math.pi * min(1.0, t / umur))) * min(1.0, f * 3)
                c = (int(x), int(y))
                col = warna
                for a in (rot, rot + math.pi / 2):
                    dx, dy = math.cos(a) * r, math.sin(a) * r
                    cv2.line(img, (int(x - dx), int(y - dy)), (int(x + dx), int(y + dy)), col, max(1, int(r / 7)), A)
                cv2.circle(pg.fg, pg.P(c), max(1, int(r * pg.k * 0.8)), [v * f for v in warna], -1, A)
            elif jenis == "konfeti":  # memudar dengan mengecil
                k = min(1.0, f * 4)
                a, b = ukuran * k, ukuran * 0.45 * abs(math.cos(rot * 2)) * k
                ca, sa = math.cos(rot), math.sin(rot)
                pts = np.array([(x + ca * a - sa * b, y + sa * a + ca * b), (x - ca * a - sa * b, y - sa * a + ca * b),
                                (x - ca * a + sa * b, y - sa * a - ca * b), (x + ca * a + sa * b, y + sa * a - ca * b)],
                               np.int32)
                cv2.fillConvexPoly(img, pts, warna, A)
            elif jenis == "hati":
                S = max(6, int(ukuran) // 2 * 2)
                P8, I8 = self._hati(S, warna)
                blit(img, P8, I8, int(x - S / 2), int(y - S / 2), min(1.0, f * 2.5))


# ---------------------------------------------------------------------
# Musik & suara
# ---------------------------------------------------------------------

def nada(m):
    """Nomor nada MIDI -> frekuensi (69 = A4 = 440 Hz)."""
    return 440.0 * 2 ** ((m - 69) / 12)


def _env(n, serang=0.005, luruh=0.3):
    t = _t(n)
    return (1 - np.exp(-t / max(serang, 1e-4))) * np.exp(-t / luruh)


def kotak_musik(f, dur=1.4):
    n = int(dur * SR)
    t = _t(n)
    y = (np.sin(2 * np.pi * f * t) * np.exp(-t * 3.0) + 0.45 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 6)
         + 0.25 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t * 9) + 0.1 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 15))
    return (y * (1 - np.exp(-t * 900))).astype(np.float32)


def epiano(f, dur=1.6):
    n = int(dur * SR)
    t = _t(n)
    y = (np.sin(2 * np.pi * f * t) * np.exp(-t * 1.5) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 3)
         + 0.18 * np.sin(2 * np.pi * f * 4.02 * t) * np.exp(-t * 9))
    y *= (1 + 0.12 * np.sin(2 * np.pi * 4.5 * t)) * (1 - np.exp(-t * 400))
    return y.astype(np.float32)


def petik(f, dur=0.6, terang=0.6):
    n = int(dur * SR)
    t = _t(n)
    y = np.zeros(n, np.float32)
    for k in range(1, 11):
        if f * k < SR / 2.3:
            y += (np.sin(2 * np.pi * k * f * t) / k ** (1.6 - terang) * np.exp(-t * (2.5 + 1.3 * k))).astype(np.float32)
    return y * (1 - np.exp(-t * 1500)).astype(np.float32)


def bass(f, dur=0.3, terang=900):
    n = int(dur * SR)
    return _filt(_osc(f, n, 12) * _env(n, 0.003, dur * 0.6), hi=terang).astype(np.float32)


def lead(f, dur=0.25, vibrato=0.006):
    n = int(dur * SR)
    t = _t(n)
    ph = 2 * np.pi * np.cumsum(f * (1 + vibrato * np.sin(2 * np.pi * 5.5 * t))) / SR
    y = sum(np.sin(k * ph) / k for k in (1, 3, 5, 7))
    return (y * _env(n, 0.01, dur * 0.8)).astype(np.float32)


def pad(freqs, n, terang=1500, serang=0.4):
    y = np.zeros(n, np.float32)
    for f in freqs:
        for dt in (0.996, 1.004):
            y += _osc(f * dt, n, 7)
    t = _t(n)
    env = np.minimum(1, t / serang) * np.minimum(1, (t[-1] - t) / 0.25)
    return _filt(y * env, hi=terang).astype(np.float32)


def kick(rng, dur=0.35):
    n = int(dur * SR)
    t = _t(n)
    f = 45 + 115 * np.exp(-t * 28)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7)
            + 0.25 * _noise(rng, n) * np.exp(-t * 300)).astype(np.float32)


def snare(rng, dur=0.22):
    n = int(dur * SR)
    t = _t(n)
    return (_norm(_filt(_noise(rng, n), 1500, 8000), 1) * np.exp(-t * 16)
            + 0.5 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 22)).astype(np.float32)


def tepuk(rng, dur=0.25):
    n = int(dur * SR)
    t = _t(n)
    env = sum(np.exp(-(t - dl) * 90) * (t >= dl) for dl in (0, 0.011, 0.022)) + 0.5 * np.exp(-t * 18)
    return _norm(_filt(_noise(rng, n) * env, 800, 4000), 0.8)


def hihat(rng, buka=False):
    n = int((0.2 if buka else 0.05) * SR)
    t = _t(n)
    return _norm(_filt(_noise(rng, n), 7000) * np.exp(-t * (16 if buka else 70)), 1)


def sapuan(f0, f1, dur, bentuk="sin"):
    """Nada meluncur dari f0 ke f1 (eksponensial)."""
    n = int(dur * SR)
    t = _t(n)
    f = f0 * (f1 / f0) ** (t / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    if bentuk == "kotak":
        return sum(np.sin(k * ph) / k for k in (1, 3, 5)).astype(np.float32)
    return np.sin(ph).astype(np.float32)


def gabung(*bagian):
    """Sambung beberapa potongan suara berurutan: (sinyal, mulai_detik)."""
    n = max(int(s * SR) + len(x) for x, s in bagian)
    out = np.zeros(n, np.float32)
    for x, s in bagian:
        i = int(s * SR)
        out[i:i + len(x)] += x
    return out


class Pola:
    """Sequencer kecil: loop beberapa birama 4/4 dengan resolusi 1/16, sambungan ujungnya mulus."""

    def __init__(self, bpm, birama):
        self.step = round(60 / bpm / 4 * SR)
        self.n = self.step * 16 * birama
        self.buf = np.zeros(self.n, np.float32)

    def taruh(self, sig, langkah, gain=1.0):
        _place(self.buf, sig * gain, int(round(langkah * self.step)))

    def hasil(self, puncak=0.8):
        return _norm(np.tanh(self.buf * 1.1), puncak)


class Musik:
    """Satu stream sounddevice untuk semua game DATE & PAHLAWAN: loop (volume naik-turun halus) + suara sekali bunyi."""

    def __init__(self):
        self.ok = False
        self.lock = threading.Lock()
        self.loops, self.shots, self.voices = {}, {}, []
        self.pos, self.gain, self.target = {}, {}, {}
        self.master = 0.0
        self.built = set()
        self.rng = np.random.default_rng()
        self.stream = None
        try:
            import sounddevice as sd
            self.stream = sd.OutputStream(samplerate=SR, channels=1, dtype="float32", blocksize=512, callback=self._cb)
            self.stream.start()
            self.ok = True
        except Exception as e:
            print("Musik game tidak tersedia:", e)

    def siapkan(self, kunci, pembuat):
        """Buat suara di latar belakang (sekali saja per kunci). pembuat(rng) -> (dict loop, dict sekali bunyi)."""
        if not self.ok or kunci in self.built:
            return
        self.built.add(kunci)

        def run():
            try:
                loops, shots = pembuat(np.random.default_rng(11))
            except Exception as e:  # suara gagal dibuat: game tetap jalan tanpa suara
                print("Gagal membuat suara", kunci, e)
                return
            with self.lock:
                for n, s in loops.items():
                    self.loops[n] = s.astype(np.float32)
                    self.pos.setdefault(n, 0)
                    self.gain.setdefault(n, 0.0)
                self.shots.update({k: (v if isinstance(v, list) else [v]) for k, v in shots.items()})

        threading.Thread(target=run, daemon=True).start()

    def loop(self, nama, level):
        self.target[nama] = float(level)

    def senyap(self):
        for n in list(self.target):
            self.target[n] = 0.0

    def waktu(self, nama):
        return self.pos.get(nama, 0) / SR

    def play(self, nama, gain=1.0, delay=0.0):
        v = self.shots.get(nama)
        if not self.ok or not v or self.master <= 0:
            return
        s = v[int(self.rng.integers(len(v)))]
        with self.lock:
            self.voices.append([s, -int(delay * SR), gain])
            if len(self.voices) > 24:
                self.voices = self.voices[-24:]

    def _cb(self, outdata, frames, time_info, status):
        out = np.zeros(frames, np.float32)
        with self.lock:
            for n, s in self.loops.items():
                g0, g1 = self.gain.get(n, 0.0), self.target.get(n, 0.0)
                if g0 < 1e-4 and g1 < 1e-4:
                    self.gain[n], self.pos[n] = 0.0, 0
                    continue
                ge = g0 + (g1 - g0) * min(1.0, frames / (SR * 0.3))
                idx = (self.pos[n] + np.arange(frames)) % len(s)
                out += s[idx] * np.linspace(g0, ge, frames, dtype=np.float32)
                self.pos[n] = (self.pos[n] + frames) % len(s)
                self.gain[n] = ge
            keep = []
            for v in self.voices:
                samples, pos, gain = v
                start = 0
                if pos < 0:
                    if -pos >= frames:
                        v[1] += frames
                        keep.append(v)
                        continue
                    start, pos = -pos, 0
                k = min(frames - start, len(samples) - pos)
                if k > 0:
                    out[start:start + k] += samples[pos:pos + k] * gain
                v[1] = pos + max(k, 0)
                if v[1] < len(samples):
                    keep.append(v)
            self.voices = keep
        outdata[:, 0] = np.tanh(out * self.master)

    def close(self):
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None


_musik = None


def musik():
    """Pencampur suara bersama (dibuat saat pertama dipakai)."""
    global _musik
    if _musik is None:
        _musik = Musik()
    return _musik


def tutup():
    if _musik is not None:
        _musik.close()


# ---------------------------------------------------------------------
# Kenangan: foto & photostrip
# ---------------------------------------------------------------------

def tanggal():
    t = time.localtime()
    return f"{t.tm_mday} {BULAN[t.tm_mon - 1]} {t.tm_year}"


def kecilkan(img, lebar=960):
    h, w = img.shape[:2]
    if w <= lebar:
        return img.copy()
    return cv2.resize(img, (lebar, int(h * lebar / w)), interpolation=cv2.INTER_AREA)


def simpan(img, prefix):
    """Simpan ke hasil/prefix_TANGGAL_JAM.jpg dengan watermark. Kembalikan path."""
    out = img.copy()
    if WATERMARK_FN is not None:
        WATERMARK_FN(out)
    folder = os.path.join(HERE, "hasil")
    os.makedirs(folder, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    path = os.path.join(folder, f"{prefix}_{stamp}.jpg")
    i = 2
    while os.path.exists(path):
        path = os.path.join(folder, f"{prefix}_{stamp}_{i}.jpg")
        i += 1
    cv2.imwrite(path, out, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return path


_TEKS = Teks()


def photostrip(fotos, judul, sub, kertas=(236, 226, 252), tinta=(110, 40, 150), kolom=1, lebar_foto=480):
    """fotos: [(gambar, keterangan, warna_keterangan)] -> kartu photostrip seperti photobooth."""
    n = max(1, len(fotos))
    tw = lebar_foto
    th = int(tw * 9 / 16)
    pad, cap, head, foot = 26, 42, 132, 64
    rows = (n + kolom - 1) // kolom
    W = kolom * (tw + 16) + (kolom + 1) * pad
    H = head + rows * (th + 16 + cap + pad) + foot
    out = np.empty((H, W, 3), np.uint8)
    out[:] = kertas
    rng = np.random.default_rng(len(judul) + n)
    soft = tuple(int(v + (255 - v) * 0.35) for v in tinta)
    for _ in range(int(W * H / 22000)):  # taburan hati kecil di kertas
        S = int(rng.uniform(14, 30))
        P, A = make_heart(S, soft, False)
        P8, I8 = to_sprite(P * 0.35, A * 0.35)
        blit(out, P8, I8, int(rng.uniform(0, W - S)), int(rng.uniform(0, H - S)))
    _TEKS.draw(out, judul, W / 2, 54, pas(judul, 46 if kolom > 1 else 40, W - 40, "judul"), tinta, "judul", center=True)
    _TEKS.draw(out, sub, W / 2, 104, pas(sub, 24, W - 40), tuple(int(v * 0.8) for v in tinta), center=True)
    for i, item in enumerate(fotos):
        foto, ket = item[0], item[1]
        col = item[2] if len(item) > 2 else tinta
        r, c = divmod(i, kolom)
        x = pad + c * (tw + 16 + pad)
        y = head + r * (th + 16 + cap + pad)
        cv2.rectangle(out, (x + 5, y + 6), (x + tw + 21, y + th + 22), tuple(int(v * 0.75) for v in kertas), -1)
        cv2.rectangle(out, (x, y), (x + tw + 16, y + th + 16), (255, 255, 255), -1)
        if foto is not None:
            out[y + 8:y + 8 + th, x + 8:x + 8 + tw] = cv2.resize(foto, (tw, th), interpolation=cv2.INTER_AREA)
        _TEKS.draw(out, ket, x + (tw + 16) / 2, y + th + 16 + cap / 2 + 4, pas(ket, 24, tw + 10), col, center=True)
    _TEKS.draw(out, "RETROLENS", 20, H - 46, 22, tuple(int(v * 0.8) for v in tinta), "judul")
    return out


# ---------------------------------------------------------------------
# Tulisan & tombol
# ---------------------------------------------------------------------

def lebar_teks(text, px, kind="tebal"):
    f = _TEKS._font(kind, px)
    if f is None:
        return cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, px / 30, 2)[0][0]
    return f.getlength(text)


def pas(text, px, maks, kind="tebal", minimal=12):
    """Ukuran huruf terbesar (<= px) supaya text muat dalam lebar maks."""
    px = int(px)
    while px > minimal and lebar_teks(text, px, kind) > maks:
        px -= 2
    return px


def bungkus(text, px, maks, kind="tebal"):
    """Pecah kalimat jadi beberapa baris yang muat dalam lebar maks."""
    lines, cur = [], ""
    for wd in text.split():
        t = (cur + " " + wd).strip()
        if not cur or lebar_teks(t, px, kind) <= maks:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def kotak(img, x0, y0, x1, y1, r, warna, alpha=1.0, tepi=None, tebal=2):
    """Kotak bersudut bulat, isi semi-transparan, garis tepi opsional."""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    r = int(max(1, min(r, (x1 - x0) // 2, (y1 - y0) // 2)))
    a0, b0, a1, b1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    if a1 <= a0 or b1 <= b0:
        return
    m = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.rectangle(m, (r, 0), (x1 - x0 - r, y1 - y0), 255, -1)
    cv2.rectangle(m, (0, r), (x1 - x0, y1 - y0 - r), 255, -1)
    for cx, cy in ((r, r), (x1 - x0 - r - 1, r), (r, y1 - y0 - r - 1), (x1 - x0 - r - 1, y1 - y0 - r - 1)):
        cv2.circle(m, (cx, cy), r, 255, -1, cv2.LINE_AA)
    m = m[b0 - y0:b1 - y0, a0 - x0:a1 - x0]
    roi = img[b0:b1, a0:a1]
    if alpha > 0:
        k = cv2.cvtColor(m, cv2.COLOR_GRAY2BGR)
        if alpha < 0.999:
            k = cv2.convertScaleAbs(k, alpha=alpha)
        col = np.empty_like(roi)
        col[:] = warna
        cv2.multiply(roi, cv2.bitwise_not(k), dst=roi, scale=1 / 255)
        cv2.add(roi, cv2.multiply(col, k, scale=1 / 255), dst=roi)
    if tepi is not None:
        A = cv2.LINE_AA
        t = max(1, int(tebal))
        cv2.line(img, (x0 + r, y0), (x1 - r, y0), tepi, t, A)
        cv2.line(img, (x0 + r, y1), (x1 - r, y1), tepi, t, A)
        cv2.line(img, (x0, y0 + r), (x0, y1 - r), tepi, t, A)
        cv2.line(img, (x1, y0 + r), (x1, y1 - r), tepi, t, A)
        for (cx, cy), a in (((x0 + r, y0 + r), 180), ((x1 - r, y0 + r), 270), ((x1 - r, y1 - r), 0), ((x0 + r, y1 - r), 90)):
            cv2.ellipse(img, (cx, cy), (r, r), 0, a, a + 90, tepi, t, A)


def ikon_tangan(img, c, R, ang, col, t, buka=True, cermin=False):
    """Tangan sederhana: telapak + 4 jari (+ jempol). ang = kemiringan dalam derajat (0 = jari ke atas)."""
    r = math.radians(ang)
    ca, sa = math.cos(r), math.sin(r)
    sx = -1 if cermin else 1

    def P(x, y):
        x *= sx
        return (int(c[0] + (x * ca - y * sa) * R), int(c[1] + (x * sa + y * ca) * R))

    pts = [P(-0.22, -0.18), P(0.22, -0.18), P(0.24, 0.18), P(0.0, 0.3), P(-0.24, 0.18)]
    cv2.fillPoly(img, [np.array(pts, np.int32)], col, cv2.LINE_AA)
    for x, L in zip((-0.165, -0.055, 0.055, 0.165), (0.34, 0.4, 0.36, 0.27) if buka else (0.08, 0.09, 0.08, 0.07)):
        cv2.line(img, P(x, -0.16), P(x, -0.16 - L), col, t, cv2.LINE_AA)
    if buka:
        cv2.line(img, P(-0.2, 0.06), P(-0.42, -0.12), col, t, cv2.LINE_AA)


def tombol(img, rect, label, hover=False, warna=PINK, teks=None):
    """Tombol bertema DATE (kotak bulat, huruf TTF)."""
    x0, y0, x1, y1 = [int(v) for v in rect]
    s = max(0.5, img.shape[1] / 1280)
    kotak(img, x0, y0, x1, y1, (y1 - y0) // 2, warna if hover else tuple(int(v * 0.55) for v in warna), 0.85,
          (255, 255, 255) if hover else tuple(int(v * 0.9) for v in warna), max(2, int((3 if hover else 2) * s)))
    T = teks or _TEKS
    px = pas(label, int((y1 - y0) * 0.46), x1 - x0 - 16 * s)
    T.draw(img, label, (x0 + x1) / 2, (y0 + y1) / 2, px, (255, 255, 255), center=True)
