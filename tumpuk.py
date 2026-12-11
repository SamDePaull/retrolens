"""Retrolens - permainan TUMPUK DI KEPALA: tangkap barang yang jatuh dengan KEPALA, susun menara setinggi mungkin.

Di atas kepalamu ada topi dengan nampan. PENANDA di atas layar menunjukkan tempat barang berikutnya jatuh (dengan
hitungan mundur). GESER KEPALA ke bawah penanda untuk menangkap, MIRINGKAN KEPALA untuk menjaga keseimbangan.
Fisika 2D (pymunk): tumpukan bergoyang, bisa tergelincir dan runtuh; sentakan kepala yang cepat melempar barang.
Barang yang sampai di bawah layar (tidak tertangkap, atau jatuh dari tumpukan) = nyawa berkurang (3 nyawa).
Skor = tinggi menara tertinggi (cm) + bonus tangkapan. Rekor = menara tertinggi.
Makin lama dan makin tinggi: barang jatuh lebih cepat, angin bertiup, kadang dua barang sekaligus.
Akhir permainan: FOTO MENARA lengkap dengan penggaris tinggi."""
import math
import random

import cv2
import numpy as np

import games
from games import Game, blend_rect, progress_ring, ui_scale

try:
    import pymunk
except ImportError:  # dipasang lewat requirements.txt; tanpa pymunk permainan hanya menampilkan pesan
    pymunk = None

# ===================== PENGATURAN =====================
NYAWA = 3                # barang sampai di bawah layar sebanyak ini = permainan selesai
GRAVITASI = 3.2          # x tinggi layar per detik^2 (besar = tumpukan lebih 'menempel' saat kepala bergerak)
JATUH_MAKS = 0.8         # x tinggi layar per detik: kecepatan barang yang sedang jatuh (makin lama makin cepat, +0.5)
LEBAR_NAMPAN = 0.22      # lebar nampan di atas kepala (x tinggi layar)
NAMPAN_DI_ATAS = 0.25    # jarak nampan di atas dahi (x tinggi wajah)
PEKA_MIRING = 1.15       # kemiringan nampan = kemiringan kepala x ini
MIRING_MAKS = 45         # derajat: kemiringan nampan paling besar
ZONA_DATAR = 3           # derajat: kepala miring sekecil ini dianggap lurus (posisi netral diukur saat SIAP)
REDAM_PUTAR = 4.0        # peredam putaran barang di tumpukan (besar = runtuhnya pelan, sempat diselamatkan)
REDAM_GESER = 1.2        # peredam gerak barang di tumpukan relatif terhadap nampan (besar = lebih 'lengket')
HITUNG_JATUH = 1.5       # detik penanda tampil sebelum barang jatuh (makin lama makin cepat, sampai 0.9)
JEDA_BARANG = 2.4        # detik antar barang di awal (makin lama makin cepat, sampai 1.3)
ANGIN_MULAI = 35         # cm: di atas tinggi ini angin mulai bertiup
GANDA_MULAI = 40         # detik: setelah ini kadang dua barang jatuh sekaligus
KEBAL = 1.0              # detik: barang lain yang jatuh dalam jeda ini tidak mengurangi nyawa lagi (runtuh = 1 nyawa)
LAYAR_CM = 150           # tinggi layar = sekian cm (untuk mengukur tinggi menara)
HILANG = 1.0             # detik wajah tidak terlihat sebelum permainan dijeda
# ======================================================

A = cv2.LINE_AA
FONT = cv2.FONT_HERSHEY_SIMPLEX
DAHI, DAGU, MATA_KA, MATA_KI, PIPI_KA, PIPI_KI = 10, 152, 33, 263, 234, 454  # nomor titik wajah MediaPipe
TAHAN = 0.2              # detik pose kepala terakhir dipertahankan saat wajah sesaat tidak terdeteksi
SUB = 1 / 120            # langkah fisika (detik)
EMAS = (40, 200, 255)

BARANG = {  # uk = (lebar, tinggi) x tinggi layar, padat = berat, gesek, pantul, bonus tangkap, p = peluang (awal, akhir)
    "BUKU":     dict(uk=(0.150, 0.036), padat=1.0, gesek=0.75, pantul=0.05, bonus=5, p=(3.0, 1.2)),
    "BATA":     dict(uk=(0.100, 0.046), padat=2.6, gesek=0.85, pantul=0.02, bonus=5, p=(2.0, 1.2)),
    "BANTAL":   dict(uk=(0.155, 0.062), padat=0.35, gesek=0.95, pantul=0.05, bonus=5, p=(2.4, 1.0)),
    "KUE":      dict(uk=(0.115, 0.078), padat=0.8, gesek=0.75, pantul=0.05, bonus=8, p=(2.0, 1.2)),
    "EMBER":    dict(uk=(0.100, 0.080), padat=0.7, gesek=0.7, pantul=0.05, bonus=6, p=(0.8, 1.2)),
    "SEMANGKA": dict(uk=(0.125, 0.100), padat=1.0, gesek=0.7, pantul=0.08, bonus=8, p=(0.9, 1.3)),
    "IKAN":     dict(uk=(0.150, 0.056), padat=0.8, gesek=0.45, pantul=0.05, bonus=8, p=(0.7, 1.3)),
    "POT":      dict(uk=(0.085, 0.125), padat=1.2, gesek=0.8, pantul=0.03, bonus=8, p=(0.9, 1.2)),
    "KUCING":   dict(uk=(0.095, 0.095), padat=0.8, gesek=0.85, pantul=0.03, bonus=12, p=(0.6, 1.2)),
    "BALON":    dict(uk=(0.085, 0.085), padat=0.05, gesek=0.6, pantul=0.3, bonus=10, p=(0.5, 1.0)),
    "JELLY":    dict(uk=(0.100, 0.066), padat=0.7, gesek=0.65, pantul=0.9, bonus=8, p=(0.7, 1.2)),
}
WARNA = {  # pilihan warna utama (BGR)
    "BUKU": [(60, 60, 200), (175, 105, 40), (70, 150, 60), (150, 70, 140)],
    "BANTAL": [(235, 205, 245), (245, 225, 185)],
    "EMBER": [(205, 135, 40), (60, 70, 220)],
    "BALON": [(60, 60, 230), (40, 205, 250), (220, 140, 50), (90, 200, 90)],
    "JELLY": [(80, 205, 80), (70, 60, 230), (40, 150, 250)],
}


def _gelap(c, k=0.55):
    return tuple(int(v * k) for v in c)


def _terang(c, k=0.5):
    return tuple(int(v + (255 - v) * k) for v in c)


def _ip(p):
    return int(round(p[0])), int(round(p[1]))


def _elips(cx, cy, rx, ry, ang=0.0, n=32, a0=0.0, a1=2 * math.pi):
    t = np.linspace(a0, a1, n, endpoint=(a1 - a0) < 2 * math.pi - 1e-6)
    x, y = rx * np.cos(t), ry * np.sin(t)
    ca, sa = math.cos(ang), math.sin(ang)
    return np.stack([cx + x * ca - y * sa, cy + x * sa + y * ca], 1)


def _kotak(x0, y0, x1, y1, r, n=5):
    r = max(0.0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    pts = []
    for cx, cy, a in ((x1 - r, y0 + r, -math.pi / 2), (x1 - r, y1 - r, 0.0), (x0 + r, y1 - r, math.pi / 2),
                      (x0 + r, y0 + r, math.pi)):
        for k in range(n + 1):
            t = a + k / n * math.pi / 2
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return np.array(pts)


def _pre4(c, a):
    """Sprite 4 kanal: warna sudah dikali alpha (premultiplied) + alpha."""
    af = a.astype(np.float32)[..., None] / 255.0
    return np.dstack([(c.astype(np.float32) * af + 0.5).astype(np.uint8), a])


def _campur(roi, s4):
    b, g, r, a = cv2.split(s4)
    inv = 255 - a
    roi[:] = cv2.add(cv2.multiply(roi, cv2.merge((inv, inv, inv)), scale=1 / 255.0), cv2.merge((b, g, r)))


def _tempel4(img, spr, x0, y0):
    H, W = img.shape[:2]
    sh, sw = spr.shape[:2]
    x0, y0 = int(x0), int(y0)
    ax0, ay0, ax1, ay1 = max(0, x0), max(0, y0), min(W, x0 + sw), min(H, y0 + sh)
    if ax1 > ax0 and ay1 > ay0:
        _campur(img[ay0:ay1, ax0:ax1], spr[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0])


def _tempel_putar(img, spr, anc, x, y, ang, sx=1.0, sy=1.0, piv=(0.0, 0.0), bayang=0.0, geser=(0, 0)):
    """Tempel sprite yang diputar 'ang' (radian) dan diskala (sx, sy) terhadap titik 'piv' (koordinat lokal).
    Titik lokal (0, 0) = anc di sprite = (x, y) di layar. bayang > 0: bayangan lembut digeser 'geser' piksel."""
    H, W = img.shape[:2]
    sh, sw = spr.shape[:2]
    ca, sa = math.cos(ang), math.sin(ang)
    m00, m01, m10, m11 = ca * sx, -sa * sy, sa * sx, ca * sy
    px, py = piv
    qx, qy = px - sx * px, py - sy * py  # pergeseran karena skala terhadap piv
    tx = x + ca * qx - sa * qy - (m00 * anc[0] + m01 * anc[1])
    ty = y + sa * qx + ca * qy - (m10 * anc[0] + m11 * anc[1])
    xs = (tx, tx + m00 * sw, tx + m01 * sh, tx + m00 * sw + m01 * sh)
    ys = (ty, ty + m10 * sw, ty + m11 * sh, ty + m10 * sw + m11 * sh)
    x0, y0 = max(0, int(math.floor(min(xs)))), max(0, int(math.floor(min(ys))))
    x1, y1 = min(W, int(math.ceil(max(xs))) + 1), min(H, int(math.ceil(max(ys))) + 1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    M = np.float32([[m00, m01, tx - x0], [m10, m11, ty - y0]])
    out = cv2.warpAffine(spr, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                         borderValue=(0, 0, 0, 0))
    if bayang > 0:
        dx, dy = int(geser[0]), int(geser[1])
        bx0, by0, bx1, by1 = x0 + dx, y0 + dy, min(W, x1 + dx), min(H, y1 + dy)
        if bx1 > bx0 and by1 > by0:
            a = out[:by1 - by0, :bx1 - bx0, 3]
            k = cv2.convertScaleAbs(a, alpha=-bayang, beta=255)
            roi = img[by0:by1, bx0:bx1]
            roi[:] = cv2.multiply(roi, cv2.merge((k, k, k)), scale=1 / 255.0)
    _campur(img[y0:y1, x0:x1], out)


_TEKS = {}


def teks(img, s, x, y, scale, color, thick=2, rata="tengah"):
    """Tulisan bergaris hitam (y = garis dasar), gambarnya disimpan supaya cepat. rata: tengah / kiri / kanan."""
    key = (s, round(scale, 3), color, thick)
    spr = _TEKS.get(key)
    if spr is None:
        (tw, th), base = cv2.getTextSize(s, FONT, scale, thick)
        pad = thick + 4
        c = np.zeros((th + base + 2 * pad, tw + 2 * pad, 3), np.uint8)
        al = np.zeros(c.shape[:2], np.uint8)
        org = (pad, pad + th)
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (2, 2)):
            o = (org[0] + dx, org[1] + dy)
            cv2.putText(c, s, o, FONT, scale, (0, 0, 0), thick, A)
            cv2.putText(al, s, o, FONT, scale, 255, thick, A)
        cv2.putText(c, s, org, FONT, scale, color, thick, A)
        cv2.putText(al, s, org, FONT, scale, 255, thick, A)
        spr = (_pre4(c, al), tw, th, pad)
        if len(_TEKS) > 200:
            _TEKS.clear()
        _TEKS[key] = spr
    s4, tw, th, pad = spr
    x0 = x - tw / 2 if rata == "tengah" else (x if rata == "kiri" else x - tw)
    x0 = min(max(int(x0) - pad, 0), img.shape[1] - tw - 2 * pad)
    _tempel4(img, s4, x0, int(y) - th - pad)
    return tw


def _redup(img, k):
    cv2.addWeighted(img, 1 - k, img, 0, 0, dst=img)


def _putus(img, a, b, warna, tebal, pjg=12, celah=8):
    """Garis putus-putus dari a ke b."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    if L < 1:
        return
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    d = 0.0
    while d < L:
        e = min(L, d + pjg)
        cv2.line(img, _ip((a[0] + ux * d, a[1] + uy * d)), _ip((a[0] + ux * e, a[1] + uy * e)), warna, tebal, A)
        d += pjg + celah


def _bintang(img, c, r, warna, tebal=2):
    x, y = _ip(c)
    r = max(2, int(r))
    cv2.line(img, (x - r, y), (x + r, y), warna, tebal, A)
    cv2.line(img, (x, y - r), (x, y + r), warna, tebal, A)
    d = max(1, int(r * 0.45))
    cv2.line(img, (x - d, y - d), (x + d, y + d), warna, max(1, tebal - 1), A)
    cv2.line(img, (x - d, y + d), (x + d, y - d), warna, max(1, tebal - 1), A)


# ---------------------------------------------------------------------
# Gambar barang (sprite digambar sekali per ukuran layar, lalu diputar mengikuti fisika)
# ---------------------------------------------------------------------

class _K:
    """Kanvas sprite: digambar dalam koordinat lokal barang (tengah barang = 0,0); warna + alpha."""

    def __init__(self, w, h, m, t):
        self.W, self.H = int(math.ceil(w + 2 * m)), int(math.ceil(h + 2 * m))
        self.ox, self.oy = self.W / 2.0, self.H / 2.0
        self.c = np.zeros((self.H, self.W, 3), np.uint8)
        self.a = np.zeros((self.H, self.W), np.uint8)
        self.t = t

    def _p(self, pts):
        return [np.round((np.asarray(pts, np.float64).reshape(-1, 2) + (self.ox, self.oy)) * 16).astype(np.int32)]

    def poly(self, pts, warna, alpha=255):
        p = self._p(pts)
        cv2.fillPoly(self.c, p, warna, A, 4)
        cv2.fillPoly(self.a, p, alpha, A, 4)

    def isi(self, pts, warna):  # detail di dalam bentuk (alpha tidak berubah)
        cv2.fillPoly(self.c, self._p(pts), warna, A, 4)

    def garis(self, pts, warna, tebal=None, tutup=False, alpha=False):
        p = self._p(pts)
        tb = max(1, int(round(self.t if tebal is None else tebal)))
        cv2.polylines(self.c, p, tutup, warna, tb, A, 4)
        if alpha:
            cv2.polylines(self.a, p, tutup, 255, tb, A, 4)

    def tepi(self, pts, warna):
        self.garis(pts, warna, tutup=True, alpha=True)


def _spr_buku(K, w, h, var, f):
    c = WARNA["BUKU"][var % 4]
    bentuk = _kotak(-w / 2, -h / 2, w / 2, h / 2, h * 0.2)
    K.poly(bentuk, c)
    K.isi(_kotak(-w / 2 + 0.17 * w, -h / 2 + 0.2 * h, w / 2 - 0.035 * w, h / 2 - 0.2 * h, h * 0.06), (215, 238, 250))
    for i in (1, 2, 3):
        y = -h / 2 + 0.2 * h + i * 0.6 * h / 4
        K.garis([(-w / 2 + 0.19 * w, y), (w / 2 - 0.06 * w, y)], (170, 195, 212), 1)
    for xx in (0.05, 0.11):
        K.garis([(-w / 2 + xx * w, -h / 2 + 0.17 * h), (-w / 2 + xx * w, h / 2 - 0.17 * h)], EMAS, max(1, K.t - 1))
    K.garis([(-w / 2 + 0.07 * w, -h / 2 + 0.1 * h), (w / 2 - 0.05 * w, -h / 2 + 0.1 * h)], _terang(c, 0.45), 1)
    K.tepi(bentuk, _gelap(c, 0.5))


def _spr_bata(K, w, h, var, f):
    bentuk = _kotak(-w / 2, -h / 2, w / 2, h / 2, h * 0.12)
    K.poly(bentuk, (50, 85, 180))
    K.isi(_kotak(-w / 2, -h / 2, w / 2, -h / 2 + 0.24 * h, h * 0.1), (95, 135, 220))
    K.isi(_kotak(-w / 2, h / 2 - 0.22 * h, w / 2, h / 2, h * 0.1), (38, 62, 140))
    rng = random.Random(11 + var)
    for _ in range(16):
        x, y, r = rng.uniform(-0.44, 0.44) * w, rng.uniform(-0.25, 0.3) * h, rng.uniform(0.03, 0.065) * h
        K.isi(_elips(x, y, r, r * 0.8, n=8), (38, 62, 140) if rng.random() < 0.6 else (100, 140, 225))
    for xx in (-0.28, 0.0, 0.28):  # lubang khas bata
        K.isi(_elips(xx * w, 0.02 * h, 0.07 * w, 0.17 * h, n=16), (30, 45, 100))
        K.garis(_elips(xx * w, 0.02 * h, 0.07 * w, 0.17 * h, n=16, a0=0.2, a1=2.9), (110, 150, 230), 1)
    K.tepi(bentuk, (25, 40, 100))


def _bantal_pts(w, h, n=8):
    ky, kx = 0.36 * h, 0.5 * w
    sudut = [(-kx, -ky), (kx, -ky), (kx, ky), (-kx, ky)]
    pts = []
    for i in range(4):
        (x0, y0), (x1, y1) = sudut[i], sudut[(i + 1) % 4]
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        L = math.hypot(mx, my) or 1
        nx, ny = mx / L, my / L
        bow = (0.5 * h - ky) if i % 2 == 0 else 0.0
        bow = bow if bow else -0.02 * w
        for k in range(n):
            u = k / n
            b = bow * math.sin(math.pi * u)
            pts.append((x0 + (x1 - x0) * u + nx * b, y0 + (y1 - y0) * u + ny * b))
    return np.array(pts)


def _spr_bantal(K, w, h, var, f):
    c = WARNA["BANTAL"][var % 2]
    bentuk = _bantal_pts(w, h)
    K.poly(bentuk, c)
    K.isi(_elips(0, 0.1 * h, 0.46 * w, 0.3 * h, n=30), _gelap(c, 0.88))
    K.isi(_elips(-0.04 * w, -0.08 * h, 0.36 * w, 0.22 * h, n=30), _terang(c, 0.45))
    dalam = _bantal_pts(w * 0.84, h * 0.6)
    for i in range(0, len(dalam), 2):
        K.garis([dalam[i], dalam[(i + 1) % len(dalam)]], _gelap(c, 0.7), 1)
    K.tepi(bentuk, _gelap(c, 0.55))


def _spr_kue(K, w, h, var, f):
    piring = _kotak(-w / 2, h / 2 - 0.13 * h, w / 2, h / 2, 0.06 * h)
    K.poly(piring, (235, 235, 240))
    K.isi(_kotak(-w / 2, h / 2 - 0.05 * h, w / 2, h / 2, 0.03 * h), (190, 190, 200))
    badan = _kotak(-0.44 * w, -h / 2 + 0.2 * h, 0.44 * w, h / 2 - 0.1 * h, 0.06 * h)
    K.poly(badan, (110, 185, 235))
    K.isi(_kotak(-0.44 * w, 0.12 * h, 0.44 * w, 0.2 * h, 0.02 * h), (245, 250, 255))  # lapisan krim
    K.isi(_kotak(-0.44 * w, 0.2 * h, 0.44 * w, h / 2 - 0.1 * h, 0.04 * h), (75, 140, 200))
    # lapisan gula merah muda dengan lelehan
    gula = [(-0.46 * w, -h / 2 + 0.16 * h), (0.46 * w, -h / 2 + 0.16 * h)]
    n = 9
    for i in range(n + 1):
        x = 0.46 * w - i * 0.92 * w / n
        y = -0.06 * h + (0.1 * h if i % 2 else 0.0) + (0.07 * h if i % 3 == 1 else 0.0)
        gula.append((x, y))
    K.poly(gula, (190, 150, 255))
    K.isi(_kotak(-0.4 * w, -h / 2 + 0.19 * h, 0.4 * w, -h / 2 + 0.25 * h, 0.03 * h), (225, 200, 255))
    rng = random.Random(5)
    for _ in range(9):
        x, y = rng.uniform(-0.38, 0.38) * w, rng.uniform(-0.25, -0.12) * h
        a = rng.uniform(0, math.pi)
        col = rng.choice([(255, 200, 80), (80, 230, 255), (120, 255, 140), (255, 255, 255)])
        K.garis([(x - 0.025 * w * math.cos(a), y - 0.025 * w * math.sin(a)),
                 (x + 0.025 * w * math.cos(a), y + 0.025 * w * math.sin(a))], col, max(1, K.t - 1))
    for xx in (-0.22, 0.0, 0.22):  # ceri
        cx, cy, r = xx * w, -h / 2 + 0.12 * h, 0.1 * h
        K.poly(_elips(cx, cy, r, r, n=16), (45, 45, 215))
        K.tepi(_elips(cx, cy, r, r, n=16), (25, 25, 120))
        K.isi(_elips(cx - 0.35 * r, cy - 0.35 * r, 0.3 * r, 0.3 * r, n=8), (200, 200, 255))
    K.tepi(badan, (40, 80, 130))
    K.garis(gula, (130, 90, 200), tutup=True, alpha=True)
    K.tepi(piring, (130, 130, 140))


def _spr_ember(K, w, h, var, f):
    c = WARNA["EMBER"][var % 2]
    bentuk = np.array([(-w / 2, -h / 2), (w / 2, -h / 2), (0.39 * w, h / 2), (-0.39 * w, h / 2)])
    K.poly(bentuk, c)
    for yy in (-0.05, 0.25):
        hw = (0.5 - (yy + 0.5) * 0.11) * w
        K.garis([(-hw, yy * h), (hw, yy * h)], _gelap(c, 0.7), max(1, K.t - 1))
    K.isi([(-0.36 * w, -0.32 * h), (-0.26 * w, -0.32 * h), (-0.22 * w, 0.42 * h), (-0.3 * w, 0.42 * h)], _terang(c, 0.35))
    K.isi(_kotak(-w / 2, -h / 2, w / 2, -h / 2 + 0.15 * h, 0.05 * h), _terang(c, 0.25))
    K.isi(_elips(0, -h / 2 + 0.06 * h, 0.4 * w, 0.045 * h, n=24), _gelap(c, 0.45))
    K.garis(_elips(0, -0.3 * h, 0.42 * w, 0.55 * h, n=24, a0=0.15, a1=math.pi - 0.15), (175, 175, 185), K.t)
    for sx in (-1, 1):
        K.isi(_elips(sx * 0.42 * w, -0.28 * h, 0.035 * w, 0.035 * w, n=10), (150, 150, 160))
    K.tepi(bentuk, _gelap(c, 0.45))


def _spr_semangka(K, w, h, var, f):
    bentuk = _elips(0, 0, w / 2, h / 2, n=40)
    K.poly(bentuk, (70, 175, 80))
    for k in range(-3, 4):
        x0 = k * w * 0.15
        pts = [(x0 * math.cos(math.asin(max(-1, min(1, 2 * y / h))) * 0.9) + 0.025 * w * math.sin(y / h * 14), y)
               for y in np.linspace(-h / 2, h / 2, 14)]
        K.garis(pts, (35, 105, 40), max(2, int(0.055 * w)))
    K.isi(_elips(0.06 * w, 0.1 * h, 0.44 * w, 0.4 * h, n=30, a0=-0.2, a1=math.pi * 0.9), (45, 125, 50))
    K.isi(_elips(-0.18 * w, -0.2 * h, 0.17 * w, 0.09 * h, ang=-0.5, n=20), (150, 225, 160))
    K.isi(_elips(-0.25 * w, -0.27 * h, 0.04 * w, 0.03 * h, n=10), (235, 255, 240))
    K.tepi(bentuk, (25, 70, 30))
    K.garis([(0, -h / 2 + 0.02 * h), (0.03 * w, -h / 2 - 0.05 * h), (0.07 * w, -h / 2 - 0.07 * h)], (50, 90, 120),
            max(2, K.t), alpha=True)


def _spr_ikan(K, w, h, var, f):
    c, perut, d = (40, 140, 250), (150, 210, 255), (20, 80, 160)
    ekor = [(0.16 * w, 0), (0.5 * w, -0.48 * h), (0.42 * w, 0), (0.5 * w, 0.48 * h)]
    if f == 1:  # ekor mengibas
        ekor = [(0.16 * w, 0), (0.46 * w, -0.5 * h), (0.47 * w, 0.05 * h), (0.52 * w, 0.4 * h)]
    K.poly(ekor, _gelap(c, 0.85))
    K.garis(ekor, d, tutup=True, alpha=True)
    sirip = [(-0.18 * w, -0.4 * h), (0.0, -0.5 * h), (0.1 * w, -0.32 * h)]
    K.poly(sirip, _gelap(c, 0.85))
    K.garis(sirip, d, tutup=True, alpha=True)
    badan = _elips(-0.1 * w, 0, 0.36 * w, 0.42 * h, n=36)
    K.poly(badan, c)
    K.isi(_elips(-0.12 * w, 0.17 * h, 0.3 * w, 0.2 * h, n=24), perut)
    for i in range(3):  # sisik
        for j in range(2):
            x, y = -0.02 * w + i * 0.08 * w, -0.12 * h + j * 0.16 * h
            K.garis(_elips(x, y, 0.04 * w, 0.07 * h, n=10, a0=-1.2, a1=1.2), _gelap(c, 0.75), 1)
    K.garis(_elips(-0.24 * w, 0.0, 0.07 * w, 0.26 * h, n=12, a0=-1.1, a1=1.1), d, max(1, K.t - 1))
    K.isi(_elips(-0.33 * w, -0.1 * h, 0.13 * h, 0.13 * h, n=16), (255, 255, 255))
    K.isi(_elips(-0.345 * w, -0.1 * h, 0.07 * h, 0.07 * h, n=12), (30, 30, 30))
    K.isi(_elips(-0.355 * w, -0.13 * h, 0.025 * h, 0.025 * h, n=8), (255, 255, 255))
    K.garis([(-0.46 * w, 0.06 * h), (-0.4 * w, 0.1 * h)], d, max(1, K.t - 1))
    K.tepi(badan, d)


def _spr_pot(K, w, h, var, f):
    tanah, terra = (40, 60, 95), (60, 110, 205)
    # bunga
    K.garis([(0, -0.03 * h), (0.01 * w, -0.3 * h)], (60, 150, 60), max(2, int(0.06 * w)), alpha=True)
    for sx, yy in ((-1, -0.14), (1, -0.2)):
        daun = _elips(sx * 0.13 * w, yy * h, 0.14 * w, 0.05 * h, ang=sx * -0.5, n=16)
        K.poly(daun, (70, 175, 80))
        K.tepi(daun, (30, 90, 35))
    pc = (0.01 * w, -0.33 * h)
    for i in range(5):
        a = i * 2 * math.pi / 5 - math.pi / 2
        pt = _elips(pc[0] + 0.13 * w * math.cos(a), pc[1] + 0.13 * w * math.sin(a), 0.11 * w, 0.11 * w, n=14)
        K.poly(pt, (190, 120, 255))
        K.tepi(pt, (120, 60, 180))
    K.poly(_elips(pc[0], pc[1], 0.09 * w, 0.09 * w, n=14), (40, 200, 250))
    K.tepi(_elips(pc[0], pc[1], 0.09 * w, 0.09 * w, n=14), (20, 120, 180))
    # pot
    badan = np.array([(-0.45 * w, 0.08 * h), (0.45 * w, 0.08 * h), (0.33 * w, 0.5 * h), (-0.33 * w, 0.5 * h)])
    K.poly(badan, terra)
    K.isi([(-0.45 * w, 0.08 * h), (0.45 * w, 0.08 * h), (0.43 * w, 0.15 * h), (-0.43 * w, 0.15 * h)], _gelap(terra, 0.75))
    K.isi([(-0.36 * w, 0.16 * h), (-0.27 * w, 0.16 * h), (-0.22 * w, 0.46 * h), (-0.28 * w, 0.46 * h)], _terang(terra, 0.3))
    K.tepi(badan, (30, 55, 110))
    bibir = _kotak(-0.5 * w, -0.04 * h, 0.5 * w, 0.09 * h, 0.03 * h)
    K.poly(bibir, _terang(terra, 0.15))
    K.isi(_elips(0, -0.035 * h, 0.44 * w, 0.025 * h, n=20), tanah)
    K.tepi(bibir, (30, 55, 110))


def _spr_kucing(K, w, h, var, f):
    c, d, muka = (70, 160, 245), (40, 105, 200), (195, 228, 252)
    tepi = (30, 65, 135)
    ekor_y = -0.25 if f == 1 else -0.05
    ekor = [(0.3 * w, 0.42 * h), (0.5 * w, 0.32 * h), (0.58 * w, 0.1 * h), (0.55 * w, ekor_y * h),
            (0.47 * w, (ekor_y - 0.08) * h)]
    K.garis(ekor, tepi, max(3, int(0.12 * w)), alpha=True)
    K.garis(ekor, c, max(2, int(0.12 * w) - 2 * K.t))
    badan = _elips(0, 0.2 * h, 0.42 * w, 0.3 * h, n=36)
    K.poly(badan, c)
    K.isi(_elips(0, 0.26 * h, 0.2 * w, 0.2 * h, n=24), muka)
    for sx in (-1, 1):
        K.garis([(sx * 0.38 * w, 0.1 * h), (sx * 0.28 * w, 0.14 * h)], d, max(1, K.t - 1))
        K.garis([(sx * 0.4 * w, 0.22 * h), (sx * 0.29 * w, 0.24 * h)], d, max(1, K.t - 1))
    K.tepi(badan, tepi)
    for sx in (-1, 1):  # kaki depan
        kaki = _elips(sx * 0.15 * w, 0.45 * h, 0.1 * w, 0.06 * h, n=16)
        K.poly(kaki, muka)
        K.tepi(kaki, tepi)
    for sx in (-1, 1):  # telinga
        tl = [(sx * 0.34 * w, -0.22 * h), (sx * 0.3 * w, -0.5 * h), (sx * 0.08 * w, -0.38 * h)]
        K.poly(tl, c)
        K.isi([(sx * 0.29 * w, -0.27 * h), (sx * 0.28 * w, -0.43 * h), (sx * 0.14 * w, -0.36 * h)], (180, 160, 250))
        K.tepi(tl, tepi)
    kepala = _elips(0, -0.17 * h, 0.36 * w, 0.27 * h, n=36)
    K.poly(kepala, c)
    K.isi(_elips(0, -0.07 * h, 0.2 * w, 0.13 * h, n=24), muka)
    for xx in (-0.08, 0.0, 0.08):
        K.garis([(xx * w, -0.43 * h), (xx * w * 0.8, -0.34 * h)], d, max(1, K.t - 1))
    if f == 1:  # mata ^ ^, mulut terbuka (meong!)
        for sx in (-1, 1):
            K.garis([(sx * 0.2 * w, -0.17 * h), (sx * 0.14 * w, -0.23 * h), (sx * 0.08 * w, -0.17 * h)], (40, 40, 40),
                    max(2, K.t))
        K.isi(_elips(0, -0.02 * h, 0.06 * w, 0.06 * h, n=16), (90, 80, 200))
        K.garis(_elips(0, -0.02 * h, 0.06 * w, 0.06 * h, n=16), (40, 40, 60), 1, tutup=True)
    else:
        for sx in (-1, 1):
            K.isi(_elips(sx * 0.14 * w, -0.18 * h, 0.06 * w, 0.075 * h, n=16), (40, 40, 40))
            K.isi(_elips(sx * 0.14 * w - 0.02 * w, -0.21 * h, 0.022 * w, 0.022 * w, n=8), (255, 255, 255))
        K.garis([(-0.06 * w, -0.04 * h), (-0.03 * w, -0.02 * h), (0, -0.05 * h), (0.03 * w, -0.02 * h),
                 (0.06 * w, -0.04 * h)], (40, 40, 60), 1)
    K.isi([(-0.03 * w, -0.09 * h), (0.03 * w, -0.09 * h), (0, -0.055 * h)], (150, 130, 240))
    for sx in (-1, 1):
        for dy in (-0.07, -0.03):
            K.garis([(sx * 0.16 * w, dy * h), (sx * 0.44 * w, (dy * 1.4 - 0.01) * h)], (90, 90, 90), 1, alpha=True)
    for sx in (-1, 1):
        K.isi(_elips(sx * 0.22 * w, -0.06 * h, 0.045 * w, 0.025 * h, n=10), (170, 160, 250))
    K.tepi(kepala, tepi)


def _spr_balon(K, w, h, var, f):
    c = WARNA["BALON"][var % 4]
    r = 0.46 * w
    tali = [(0, r + 0.06 * w)] + [(0.04 * w * math.sin(k * 1.3), r + 0.06 * w + k * 0.11 * w) for k in range(1, 9)]
    K.garis(tali, (210, 210, 210), max(1, K.t - 1), alpha=True)
    simpul = [(0, r - 0.02 * w), (0.06 * w, r + 0.08 * w), (-0.06 * w, r + 0.08 * w)]
    K.poly(simpul, _gelap(c, 0.8))
    K.tepi(simpul, _gelap(c, 0.45))
    bentuk = _elips(0, 0, r, r * 1.02, n=40)
    K.poly(bentuk, c)
    K.isi(_elips(0.08 * w, 0.1 * w, r * 0.85, r * 0.85, n=30, a0=-0.3, a1=2.0), _gelap(c, 0.82))
    K.isi(_elips(-0.16 * w, -0.17 * w, 0.09 * w, 0.17 * w, ang=0.6, n=20), _terang(c, 0.6))
    K.isi(_elips(-0.05 * w, -0.32 * w, 0.03 * w, 0.03 * w, n=8), (255, 255, 255))
    K.tepi(bentuk, _gelap(c, 0.5))


def _spr_jelly(K, w, h, var, f):
    c = WARNA["JELLY"][var % 3]
    bentuk = np.array([(-0.5 * w, 0.5 * h), (0.5 * w, 0.5 * h), (0.42 * w, -0.1 * h), (0.3 * w, -0.42 * h),
                       (0.12 * w, -0.5 * h), (-0.12 * w, -0.5 * h), (-0.3 * w, -0.42 * h), (-0.42 * w, -0.1 * h)])
    K.poly(bentuk, c, alpha=215)
    for xx in (-0.25, 0.0, 0.25):
        K.garis([(xx * w * 0.8, -0.42 * h), (xx * w, 0.45 * h)], _terang(c, 0.35), max(1, K.t - 1))
    K.isi(_kotak(-0.48 * w, 0.32 * h, 0.48 * w, 0.5 * h, 0.05 * h), _gelap(c, 0.75))
    K.garis([(-0.3 * w, -0.3 * h), (-0.36 * w, -0.05 * h), (-0.38 * w, 0.2 * h)], (255, 255, 255), max(2, K.t))
    K.isi(_elips(-0.12 * w, -0.36 * h, 0.06 * w, 0.04 * h, n=10), (255, 255, 255))
    K.tepi(bentuk, _gelap(c, 0.5))


_SPR_FN = {"BUKU": _spr_buku, "BATA": _spr_bata, "BANTAL": _spr_bantal, "KUE": _spr_kue, "EMBER": _spr_ember,
           "SEMANGKA": _spr_semangka, "IKAN": _spr_ikan, "POT": _spr_pot, "KUCING": _spr_kucing,
           "BALON": _spr_balon, "JELLY": _spr_jelly}
_SPR = {}


def sprite(jenis, var, f, H):
    """Sprite barang untuk layar setinggi H piksel -> (gambar 4 kanal premultiplied, titik tengah barang)."""
    key = (jenis, var, f, int(H))
    s = _SPR.get(key)
    if s is None:
        w, h = BARANG[jenis]["uk"][0] * H, BARANG[jenis]["uk"][1] * H
        t = max(2, int(round(H * 0.0026)))
        m = t + 0.012 * H + {"BALON": 0.09, "KUCING": 0.035, "SEMANGKA": 0.02}.get(jenis, 0.0) * H
        K = _K(w, h, m, t)
        _SPR_FN[jenis](K, w, h, var, f)
        s = (_pre4(K.c, K.a), (K.ox, K.oy))
        if len(_SPR) > 160:
            _SPR.clear()
        _SPR[key] = s
    return s


def _bentuk_fisika(jenis, body, w, h):
    P = pymunk.Poly
    if jenis in ("BUKU", "BATA", "KUE"):
        return [P.create_box(body, (w, h), 0.5)]
    if jenis == "BANTAL":
        r = h * 0.2
        return [P.create_box(body, (w - 2 * r, h - 2 * r), r)]
    if jenis == "EMBER":
        return [P(body, [(-w / 2, -h / 2), (w / 2, -h / 2), (0.39 * w, h / 2), (-0.39 * w, h / 2)])]
    if jenis == "SEMANGKA":
        return [P(body, [tuple(p) for p in _elips(0, 0, w / 2, h / 2, ang=math.pi / 10, n=10)])]  # sisi datar
    if jenis == "IKAN":
        return [P(body, [tuple(p) for p in _elips(-0.1 * w, 0, 0.36 * w, 0.42 * h, n=12)]),
                P(body, [(0.16 * w, 0), (0.5 * w, -0.45 * h), (0.5 * w, 0.45 * h)])]
    if jenis == "POT":
        return [P(body, [(-0.5 * w, -0.04 * h), (0.5 * w, -0.04 * h), (0.33 * w, 0.5 * h), (-0.33 * w, 0.5 * h)]),
                P(body, [(-0.26 * w, -0.48 * h), (0.26 * w, -0.48 * h), (0.26 * w, -0.04 * h), (-0.26 * w, -0.04 * h)])]
    if jenis == "KUCING":
        return [P(body, [(-0.47 * w, 0.5 * h), (0.47 * w, 0.5 * h), (0.45 * w, 0.1 * h), (0.36 * w, -0.3 * h),
                         (0.3 * w, -0.5 * h), (-0.3 * w, -0.5 * h), (-0.36 * w, -0.3 * h), (-0.45 * w, 0.1 * h)])]
    if jenis == "BALON":
        return [pymunk.Circle(body, 0.46 * w)]
    return [P(body, [(-0.5 * w, 0.5 * h), (0.5 * w, 0.5 * h), (0.42 * w, -0.1 * h), (0.3 * w, -0.42 * h),
                     (0.12 * w, -0.5 * h), (-0.12 * w, -0.5 * h), (-0.3 * w, -0.42 * h), (-0.42 * w, -0.1 * h)])]


def _vel_balon(body, gravity, damping, dt):
    """Balon: ringan, jatuh pelan dan sedikit melayang."""
    pymunk.Body.update_velocity(body, (gravity[0], gravity[1] * 0.12), damping * max(0.0, 1 - 2.2 * dt), dt)


class Barang:
    __slots__ = ("jenis", "var", "body", "w", "h", "lahir", "tumpuk", "diam", "tangkap", "t_aksi", "t_meong",
                 "goyang_t", "goyang_a", "kibas")

    def __init__(self, jenis, var, body, w, h, now):
        self.jenis, self.var, self.body, self.w, self.h, self.lahir = jenis, var, body, w, h, now
        self.tumpuk = 0.0     # detik terus-menerus menempel di tumpukan
        self.diam = 0.0       # detik diam (relatif terhadap nampan) di tumpukan
        self.tangkap = False
        self.t_aksi = now + random.uniform(2.0, 4.0)
        self.t_meong = -9.0
        self.goyang_t = -9.0
        self.goyang_a = 0.0
        self.kibas = -9.0


# ---------------------------------------------------------------------
# Ikon menu & petunjuk bergambar
# ---------------------------------------------------------------------

def ikon(img, c, r):
    x, y = c[0], c[1] - 0.12 * r
    r = int(round(1.2 * r))
    kulit, tepi = (150, 190, 235), (40, 50, 70)
    cv2.circle(img, (int(x), int(y + 0.55 * r)), int(0.38 * r), tepi, -1, A)
    cv2.circle(img, (int(x), int(y + 0.55 * r)), int(0.34 * r), kulit, -1, A)
    for sx in (-1, 1):
        cv2.circle(img, (int(x + sx * 0.13 * r), int(y + 0.5 * r)), max(1, int(0.05 * r)), (40, 40, 40), -1, A)
    cv2.ellipse(img, (int(x), int(y + 0.63 * r)), (int(0.12 * r), int(0.07 * r)), 0, 0, 180, (40, 40, 40),
                max(1, r // 20), A)
    cv2.rectangle(img, (int(x - 0.2 * r), int(y + 0.04 * r)), (int(x + 0.2 * r), int(y + 0.24 * r)), (120, 50, 90), -1)
    cv2.ellipse(img, (int(x), int(y + 0.24 * r)), (int(0.34 * r), int(0.06 * r)), 0, 0, 360, (100, 40, 75), -1, A)
    cv2.rectangle(img, (int(x - 0.42 * r), int(y - 0.02 * r)), (int(x + 0.42 * r), int(y + 0.05 * r)), (200, 205, 215),
                  -1)
    blok = [((60, 60, 200), 0.62, 0.14, 0.04), ((190, 150, 255), 0.44, 0.17, -0.06), ((70, 160, 245), 0.36, 0.17, 0.1)]
    yy = y - 0.02 * r
    for col, bw, bh, dx in blok:
        x0, x1 = x + (dx - bw / 2) * r, x + (dx + bw / 2) * r
        cv2.rectangle(img, (int(x0), int(yy - bh * r)), (int(x1), int(yy)), col, -1)
        cv2.rectangle(img, (int(x0), int(yy - bh * r)), (int(x1), int(yy)), tepi, max(1, r // 25))
        yy -= bh * r
    for sx in (-1, 1):  # telinga kucing di puncak
        cv2.fillPoly(img, [np.array([(int(x + 0.1 * r + sx * 0.12 * r), int(yy)),
                                     (int(x + 0.1 * r + sx * 0.14 * r), int(yy - 0.1 * r)),
                                     (int(x + 0.1 * r + sx * 0.03 * r), int(yy))], np.int32)], (70, 160, 245), A)


games.IKON["TUMPUK"] = ikon


def gambar_topi(img, base, ux, uy, fw, atas, warna=((120, 50, 90), (100, 40, 75), (40, 190, 250))):
    """Topi tinggi di dahi: 'base' = tengah pinggiran topi, (ux, uy) = arah atas kepala, 'atas' = tengah bawah nampan."""
    rx, ry = -uy, ux
    mahkota, pinggir, pita = warna
    tepi = (40, 20, 35)
    b0, b1 = 0.31 * fw, 0.27 * fw
    q = np.array([(base[0] - rx * b0, base[1] - ry * b0), (base[0] + rx * b0, base[1] + ry * b0),
                  (atas[0] + rx * b1, atas[1] + ry * b1), (atas[0] - rx * b1, atas[1] - ry * b1)])
    cv2.fillPoly(img, [np.round(q * 4).astype(np.int32)], mahkota, A, 2)
    tinggi = math.hypot(atas[0] - base[0], atas[1] - base[1])
    p0 = (base[0] + ux * 0.08 * tinggi, base[1] + uy * 0.08 * tinggi)
    p1 = (base[0] + ux * 0.3 * tinggi, base[1] + uy * 0.3 * tinggi)
    pb = np.array([(p0[0] - rx * b0 * 0.99, p0[1] - ry * b0 * 0.99), (p0[0] + rx * b0 * 0.99, p0[1] + ry * b0 * 0.99),
                   (p1[0] + rx * b0 * 0.96, p1[1] + ry * b0 * 0.96), (p1[0] - rx * b0 * 0.96, p1[1] - ry * b0 * 0.96)])
    cv2.fillPoly(img, [np.round(pb * 4).astype(np.int32)], pita, A, 2)
    hl0 = (base[0] - rx * b0 * 0.62 + ux * 0.36 * tinggi, base[1] - ry * b0 * 0.62 + uy * 0.36 * tinggi)
    hl1 = (atas[0] - rx * b1 * 0.6 - ux * 0.1 * tinggi, atas[1] - ry * b1 * 0.6 - uy * 0.1 * tinggi)
    cv2.line(img, _ip(hl0), _ip(hl1), _terang(mahkota, 0.35), max(2, int(fw * 0.03)), A)
    cv2.polylines(img, [np.round(q * 4).astype(np.int32)], True, tepi, max(2, int(fw * 0.012)), A, 2)
    ang = math.degrees(math.atan2(ry, rx))
    ax = (int(0.52 * fw), max(3, int(0.09 * fw)))
    cv2.ellipse(img, _ip(base), ax, ang, 0, 360, pinggir, -1, A)
    cv2.ellipse(img, _ip(base), ax, ang, 0, 360, tepi, max(2, int(fw * 0.012)), A)
    cv2.ellipse(img, _ip((base[0] - ux * 0.012 * fw, base[1] - uy * 0.012 * fw)), (int(0.45 * fw), max(2, int(0.05 * fw))),
                ang, 200, 340, _terang(pinggir, 0.3), max(1, int(fw * 0.01)), A)


def gambar_nampan(img, pos, ang, Wn, tn, lw, lh):
    ca, sa = math.cos(ang), math.sin(ang)

    def W(lx, ly):
        return (pos[0] + lx * ca - ly * sa, pos[1] + lx * sa + ly * ca)

    tepi = (55, 58, 66)
    pl = np.array([W(x, y) for x, y in _kotak(-Wn / 2, -tn / 2, Wn / 2, tn / 2, tn * 0.45, 3)])
    cv2.fillPoly(img, [np.round(pl * 4).astype(np.int32)], (190, 196, 206), A, 2)
    cv2.line(img, _ip(W(-Wn / 2 + tn, -tn * 0.18)), _ip(W(Wn / 2 - tn, -tn * 0.18)), (248, 250, 252),
             max(1, int(tn * 0.3)), A)
    cv2.line(img, _ip(W(-Wn / 2 + tn, tn * 0.3)), _ip(W(Wn / 2 - tn, tn * 0.3)), (125, 130, 142), max(1, int(tn * 0.25)),
             A)
    cv2.polylines(img, [np.round(pl * 4).astype(np.int32)], True, tepi, 2, A, 2)
    for sx in (-1, 1):
        x0 = sx * (Wn / 2 - lw / 2)
        bib = np.array([W(x0 + x, y) for x, y in _kotak(-lw / 2, -tn / 2 - lh, lw / 2, -tn / 2 + 1, lw * 0.4, 2)])
        cv2.fillPoly(img, [np.round(bib * 4).astype(np.int32)], (205, 210, 220), A, 2)
        cv2.polylines(img, [np.round(bib * 4).astype(np.int32)], True, tepi, 2, A, 2)
    cv2.circle(img, _ip(W(-Wn * 0.28, -tn * 0.05)), max(1, int(tn * 0.22)), (255, 255, 255), -1, A)


def gambar_petunjuk(img, cx, cy, s, t, judul="TANGKAP DENGAN KEPALA!"):
    bw, bh = int(640 * s), int(372 * s)
    x0, y0 = int(cx - bw / 2), int(cy - bh / 2)
    blend_rect(img, x0, y0, x0 + bw, y0 + bh, (60, 35, 10), 0.62)
    cv2.rectangle(img, (x0, y0), (x0 + bw, y0 + bh), (230, 200, 120), 2, A)
    if judul:
        teks(img, judul, cx, y0 + 34 * s, 0.75 * s, (255, 255, 255), 2)
    Hm = 520 * s  # ukuran barang mini
    # kepala yang menyeimbangkan tumpukan
    ang = 0.2 * math.sin(t * 1.7)
    hx, hy = cx - 150 * s, cy + 64 * s
    ux, uy = math.sin(ang), -math.cos(ang)
    cv2.circle(img, _ip((hx, hy)), int(46 * s), (60, 80, 110), -1, A)
    cv2.circle(img, _ip((hx, hy)), int(43 * s), (170, 200, 238), -1, A)
    for sx in (-1, 1):
        ex, ey = hx + sx * 15 * s * math.cos(ang) + ux * 8 * s, hy + sx * 15 * s * math.sin(ang) + uy * 8 * s
        cv2.circle(img, _ip((ex, ey)), max(2, int(5 * s)), (40, 40, 40), -1, A)
    cv2.ellipse(img, _ip((hx - ux * 12 * s, hy - uy * 12 * s)), (int(14 * s), int(8 * s)), math.degrees(ang), 10, 170,
                (40, 40, 40), max(1, int(2 * s)), A)
    base = (hx + ux * 40 * s, hy + uy * 40 * s)
    tn = 7 * s
    pos = (hx + ux * 82 * s, hy + uy * 82 * s)
    atas = (pos[0] - ux * tn / 2, pos[1] - uy * tn / 2)
    gambar_topi(img, base, ux, uy, 92 * s, atas)
    gambar_nampan(img, pos, ang, 150 * s, tn, 6 * s, 10 * s)
    off = tn / 2
    for jenis, var, lean in (("BUKU", 0, 0.0), ("KUE", 0, 0.05), ("KUCING", 0, 0.1)):
        spr, anc = sprite(jenis, var, 0, Hm)
        hh = BARANG[jenis]["uk"][1] * Hm
        a2 = ang * (1 + lean * 4)
        u2x, u2y = math.sin(a2), -math.cos(a2)
        px, py = pos[0] + ux * (off + hh / 2) + u2x * 0, pos[1] + uy * (off + hh / 2)
        _tempel_putar(img, spr, anc, px, py, a2)
        off += hh
    # penanda + barang jatuh
    mx, my = cx + 130 * s, y0 + 86 * s
    k = (t * 0.8) % 1.0
    progress_ring(img, (mx, my), 20 * s, 1 - k, (0, 230, 255))
    cv2.fillPoly(img, [np.array([_ip((mx - 9 * s, my + 27 * s)), _ip((mx + 9 * s, my + 27 * s)), _ip((mx, my + 39 * s))],
                                np.int32)], (0, 230, 255), A)
    spr, anc = sprite("BATA", 0, 0, Hm)
    fy = my + 50 * s + 115 * s * (k ** 1.6)
    _tempel_putar(img, spr, anc, mx, fy, 0.3 * math.sin(t * 3))
    teks(img, "PENANDA", mx + 95 * s, my + 8 * s, 0.6 * s, (0, 230, 255), 2)
    teks(img, "= tempat jatuh", mx + 95 * s, my + 34 * s, 0.55 * s, (255, 255, 255), 2)
    teks(img, "TANGKAP barang dengan KEPALA,", cx + 20 * s, y0 + bh - 46 * s, 0.68 * s, (0, 230, 255), 2)
    teks(img, "MIRINGKAN kepala untuk menjaga keseimbangan", cx, y0 + bh - 16 * s, 0.62 * s, (255, 255, 255), 2)


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class Tumpuk(Game):
    NAME = "TUMPUK"
    NEEDS_FACE = True
    HELP = ["TUMPUK DI KEPALA: geser kepala ke bawah PENANDA untuk menangkap barang dengan nampan di kepalamu",
            "MIRINGKAN kepala untuk menjaga keseimbangan | barang jatuh ke bawah layar = nyawa berkurang (3 nyawa)"]
    TOAST = "TUMPUK DI KEPALA: tangkap barang dengan kepalamu dan susun menara setinggi mungkin!"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.space = None
        self.items = []
        self.state = "siap"
        self.t0 = 0.0
        self.paused = False
        self.foto = None
        self.kartu = None
        self._now, self._dt = 0.0, 1 / 30
        self.reset(0.0)

    # ---------- dasar ----------
    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state = "siap"
        self.t0 = now
        self.t_main = now
        self.elapsed = 0.0
        self.score = 0
        self.bonus = 0
        self.lives = NYAWA
        self.best_cm = 0.0
        self.tinggi_cm = 0.0
        self.n_tangkap = 0
        self.n_jatuh = 0
        self.title = ""
        self.new_best = False
        self.paused = False
        self.t_wajah = now
        self.pose = None
        self.mentah = None
        self.antre = []
        self.t_berikut = now + 0.6
        self.angin = None
        self.t_angin = now + 4.0
        self.goresan = None
        self.popups = []
        self.parts = []
        self.t_hilang = -9.0
        self.t_bunyi = {}
        self.flash_t = -9.0
        self.t_selesai = -9.0
        self.t_kilat = -1.0
        self.foto = None
        self.foto_info = None
        self.minta_foto = False
        self.kartu = None
        self.tonggak = 0
        self.last_hitung = -1
        self.terhubung = []
        self.puncak = None
        self.rekor = self.scores.best("tumpuk")
        self.netral = 0.0
        self.space = None
        self.items = []

    def _bunyi(self, key, jeda=0.12, now=None):
        now = self._now if now is None else now
        if now - self.t_bunyi.get(key, -9.0) >= jeda:
            self.t_bunyi[key] = now
            self.sfx(key)

    def buttons(self, w, h):
        if self.state != "selesai":
            return []
        s = ui_scale(w)
        bw, bh = int(260 * s), int(52 * s)
        x = int(0.72 * w - bw / 2)
        y = int(0.78 * h)
        return [("TUMPUK:MAIN LAGI", (x, y, x + bw, y + bh))]

    def click(self, label, now):
        if label == "TUMPUK:MAIN LAGI":
            self.reset(now)

    # ---------- fisika ----------
    def _siapkan(self, w, h):
        sp = pymunk.Space()
        sp.gravity = (0, GRAVITASI * h)
        sp.iterations = 25
        sp.damping = 0.85
        sp.on_collision(post_solve=self._tumbuk)
        sp.on_collision(2, None, pre_solve=self._pantul)
        self.space = sp
        self.space_wh = (w, h)
        self.items = []
        b = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
        self.Wn, self.tn = LEBAR_NAMPAN * h, 0.016 * h
        self.lw, self.lh = 0.012 * h, 0.03 * h
        Wn, tn, lw, lh = self.Wn, self.tn, self.lw, self.lh
        shapes = [pymunk.Poly.create_box(b, (Wn, tn), 1.0)]
        for sx in (-1, 1):
            x0 = sx * (Wn / 2 - lw / 2)
            shapes.append(pymunk.Poly(b, [(x0 - lw / 2, -tn / 2 + 1), (x0 + lw / 2, -tn / 2 + 1),
                                          (x0 + lw / 2, -tn / 2 - lh), (x0 - lw / 2, -tn / 2 - lh)]))
        for s_ in shapes:
            s_.friction, s_.elasticity = 0.9, 0.5
        p = self.pose
        b.position = (p["px"], p["py"]) if p else (w / 2, h * 0.45)
        b.angle = p["ang"] if p else 0.0
        sp.add(b, *shapes)
        self.nampan = b

    def _tumbuk(self, arb, space, data):
        if not arb.is_first_contact:
            return
        a, b = arb.bodies
        m = min(x.mass for x in (a, b) if x.body_type == pymunk.Body.DYNAMIC) if (
            a.body_type == pymunk.Body.DYNAMIC or b.body_type == pymunk.Body.DYNAMIC) else 1.0
        dv = arb.total_impulse.length / max(1e-6, m) / max(1, self.h)
        jelly = False
        for x in (a, b):
            it = self._peta.get(x)
            if it is not None and it.jenis == "JELLY" and dv > 0.08:
                it.goyang_t, it.goyang_a = self._now, min(0.24, 0.06 + 0.25 * dv)
                jelly = True
        if dv > 0.25 and self.state == "main":
            self._bunyi("pantul" if jelly else "taruh", 0.15)

    def _pantul(self, arb, space, data):
        arb.restitution = 0.6

    def _ikuti(self, dt):
        """Gerakkan nampan (benda kinematik) menuju pose kepala: kecepatan dibatasi supaya lompatan deteksi aman."""
        b, p = self.nampan, self.pose
        h = self.h
        if p is None or self._now - self.t_wajah > TAHAN:
            b.velocity, b.angular_velocity = (0, 0), 0.0
            return
        dt = max(dt, 1e-3)  # main.py memberi dt = 0 di frame pertama
        dx, dy = p["px"] - b.position.x, p["py"] - b.position.y
        vx, vy = dx / dt, dy / dt
        v = math.hypot(vx, vy)
        vmax = 2.6 * h
        if v > vmax:
            vx, vy = vx * vmax / v, vy * vmax / v
        da = (p["ang"] - b.angle + math.pi) % (2 * math.pi) - math.pi
        w_ = max(-7.0, min(7.0, da / dt))
        b.velocity, b.angular_velocity = (vx, vy), w_

    def _fisika(self, dt):
        dt = min(dt, 0.05)
        n = max(1, int(math.ceil(dt / SUB - 1e-6)))
        sub = dt / n
        ang = self.angin
        for _ in range(n):
            if ang is not None:
                k = self._kuat_angin()
                if k:
                    for it in self.items:
                        bd = it.body
                        f = k * bd.mass * (2.5 if it.jenis == "BALON" else 1.0)
                        bd.apply_force_at_world_point((f, 0), bd.local_to_world(bd.center_of_gravity))
            self.space.step(sub)
        vmax = 3.2 * self.h
        vjatuh = (JATUH_MAKS + 0.5 * self._tingkat()) * self.h
        nb = self.nampan
        w0, (vx0, vy0), (px0, py0) = nb.angular_velocity, nb.velocity, nb.position
        kr, kg = math.exp(-REDAM_PUTAR * dt), math.exp(-REDAM_GESER * dt)
        for it in self.terhubung:
            bd = it.body
            bd.angular_velocity = w0 + (bd.angular_velocity - w0) * kr
            rx, ry = bd.position.x - px0, bd.position.y - py0
            ux, uy = vx0 - w0 * ry, vy0 + w0 * rx  # kecepatan nampan di titik barang
            bd.velocity = (ux + (bd.velocity.x - ux) * kg, uy + (bd.velocity.y - uy) * kg)
        for it in self.items:
            bd = it.body
            v = bd.velocity
            if not it.tangkap and it.tumpuk == 0 and v.y > vjatuh:
                bebas = []
                bd.each_arbiter(lambda arb, b_=bebas: b_.append(1))
                if not bebas:
                    bd.velocity = v = pymunk.Vec2d(v.x, vjatuh)
            sp = math.hypot(v.x, v.y)
            if sp > vmax:
                bd.velocity = (v.x * vmax / sp, v.y * vmax / sp)
            if abs(bd.angular_velocity) > 14:
                bd.angular_velocity = math.copysign(14, bd.angular_velocity)

    def _kuat_angin(self):
        a = self.angin
        if a is None or self._now < a["mulai"] or self._now > a["akhir"]:
            return 0.0
        u = (self._now - a["mulai"]) / (a["akhir"] - a["mulai"])
        return a["arah"] * a["kuat"] * math.sin(math.pi * u) ** 0.6

    # ---------- wajah ----------
    def _baca_wajah(self, now):
        faces = [f for f in (self.faces or []) if len(f) > PIPI_KI]
        if not faces:
            return False
        if self.mentah is not None:
            f = min(faces, key=lambda f: math.hypot(f[DAHI][0] - self.mentah[0], f[DAHI][1] - self.mentah[1]))
        else:
            f = max(faces, key=lambda f: math.hypot(f[PIPI_KA][0] - f[PIPI_KI][0], f[PIPI_KA][1] - f[PIPI_KI][1]))
        vx, vy = f[MATA_KI][0] - f[MATA_KA][0], f[MATA_KI][1] - f[MATA_KA][1]
        if vx < 0:
            vx, vy = -vx, -vy
        mentah = math.atan2(vy, vx)
        if self.state == "siap":  # posisi kepala netral tiap orang sedikit miring: diukur selama hitungan mundur
            self.netral += (mentah - self.netral) * (1 - math.exp(-self._dt / 0.6))
        ang = mentah - self.netral
        zd = math.radians(ZONA_DATAR)
        ang = math.copysign(max(0.0, abs(ang) - zd), ang) * PEKA_MIRING
        lim = math.radians(MIRING_MAKS)
        ang = max(-lim, min(lim, ang))
        fh = math.hypot(f[DAHI][0] - f[DAGU][0], f[DAHI][1] - f[DAGU][1])
        fw = math.hypot(f[PIPI_KA][0] - f[PIPI_KI][0], f[PIPI_KA][1] - f[PIPI_KI][1])
        dx, dy = f[DAHI]
        self.mentah = (dx, dy)
        lompat = self.pose is None or now - self.t_wajah > 0.5
        if lompat:
            self.pose = dict(dx=dx, dy=dy, ang=ang, fw=fw, fh=fh)
        else:
            p = self.pose
            k = 1 - math.exp(-self._dt / 0.07)
            ka = 1 - math.exp(-self._dt / 0.08)
            p["dx"] += (dx - p["dx"]) * k
            p["dy"] += (dy - p["dy"]) * k
            p["ang"] += (ang - p["ang"]) * ka
            p["fw"] += (fw - p["fw"]) * k * 0.5
            p["fh"] += (fh - p["fh"]) * k * 0.5
        p = self.pose
        ux, uy = math.sin(p["ang"]), -math.cos(p["ang"])
        jarak = NAMPAN_DI_ATAS * p["fh"]
        p["px"], p["py"] = p["dx"] + ux * jarak, p["dy"] + uy * jarak
        self.t_wajah = now
        return True

    # ---------- alur ----------
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        dt = max(0.0, dt)  # jam sistem bisa mundur sedikit
        self._now, self._dt = now, max(1e-3, dt)
        if pymunk is None or not self.face_ok:
            return
        ada = self._baca_wajah(now)
        if self.space is None or self.space_wh != (w, h):
            self._siapkan(w, h)
            self._peta = {}
        if self.state == "siap":
            if not ada and now - self.t_wajah > HILANG:
                self.t0 = now  # tunggu wajah dulu
            k = now - self.t0
            if int(k) != self.last_hitung and k < 3:
                self.last_hitung = int(k)
                self.sfx("hitung")
            self._ikuti(dt)
            self._fisika(dt)
            if k >= 3.2:
                self.state = "main"
                self.t_main = now
                self.t_berikut = now + 0.5
        elif self.state == "main":
            hilang = now - self.t_wajah > HILANG
            if hilang:
                self.paused = True
                return
            if self.paused:  # wajah kembali: bawa tumpukan ke posisi kepala yang baru
                self.paused = False
                self._pindah_tumpukan()
            self.elapsed += dt
            self._jadwal(now)
            self._cuaca(now)
            self._ikuti(dt)
            self._fisika(dt)
            self._periksa(now, dt)
            if self.lives <= 0:
                self._selesai(now)
        self._efek(now, dt)

    def _pindah_tumpukan(self):
        p = self.pose
        if p is None:
            return
        b = self.nampan
        dx, dy = p["px"] - b.position.x, p["py"] - b.position.y
        da = (p["ang"] - b.angle + math.pi) % (2 * math.pi) - math.pi
        ca, sa = math.cos(da), math.sin(da)
        ox, oy = b.position
        for it in self.terhubung:
            bd = it.body
            rx, ry = bd.position.x - ox, bd.position.y - oy
            bd.position = (ox + dx + rx * ca - ry * sa, oy + dy + rx * sa + ry * ca)
            bd.angle += da
            bd.velocity, bd.angular_velocity = (0, 0), 0.0
        b.position, b.angle = (p["px"], p["py"]), p["ang"]
        b.velocity, b.angular_velocity = (0, 0), 0.0
        self.space.reindex_shapes_for_body(b)
        for it in self.terhubung:
            self.space.reindex_shapes_for_body(it.body)

    def _tingkat(self):
        return max(0.0, min(1.0, 0.6 * self.elapsed / 100 + 0.4 * self.best_cm / 90))

    def _pilih_jenis(self):
        d = self._tingkat()
        nama = list(BARANG)
        bobot = [BARANG[n]["p"][0] * (1 - d) + BARANG[n]["p"][1] * d for n in nama]
        return random.choices(nama, bobot)[0]

    def _jadwal(self, now):
        w, h = self.w, self.h
        for m in [m for m in self.antre if now >= m["t"]]:
            self.antre.remove(m)
            self._jatuhkan(m["jenis"], m["var"], m["x"], now)
        if self.antre or now < self.t_berikut:
            return
        d = self._tingkat()
        durasi = HITUNG_JATUH + (0.9 - HITUNG_JATUH) * d
        px = self.nampan.position.x
        jauh = random.uniform(0.03, 0.12 + 0.2 * d) * w * random.choice((-1, 1))
        x = min(0.88 * w, max(0.12 * w, px + jauh))
        self.antre.append(dict(x=x, jenis=self._pilih_jenis(), var=random.randrange(4), t=now + durasi, durasi=durasi))
        if self.elapsed > GANDA_MULAI and random.random() < 0.12 + 0.3 * d:
            x2 = x + random.choice((-1, 1)) * random.uniform(0.2, 0.3) * w
            if not 0.1 * w < x2 < 0.9 * w:
                x2 = x - (x2 - x)
            x2 = min(0.9 * w, max(0.1 * w, x2))
            self.antre.append(dict(x=x2, jenis=self._pilih_jenis(), var=random.randrange(4), t=now + durasi + 0.35,
                                   durasi=durasi + 0.35))
        self.t_berikut = now + durasi + JEDA_BARANG + (1.3 - JEDA_BARANG) * d

    def _jatuhkan(self, jenis, var, x, now):
        h = self.h
        spec = BARANG[jenis]
        w_, h_ = spec["uk"][0] * h, spec["uk"][1] * h
        body = pymunk.Body()
        shapes = _bentuk_fisika(jenis, body, w_, h_)
        for s_ in shapes:
            s_.density = spec["padat"] * 1e-3
            s_.friction = spec["gesek"]
            s_.elasticity = spec["pantul"]
            s_.collision_type = 2 if jenis == "JELLY" else 1
        y = self.top + 0.12 * h
        if self.puncak is not None:  # menara sudah tinggi: barang muncul sedikit di atas puncaknya
            y = min(y, self.puncak - h_ - 0.03 * h)
        body.position = (x, y)
        body.angle = random.uniform(-0.2, 0.2)
        d = self._tingkat()
        body.velocity = (random.uniform(-0.02, 0.02) * h, (0.08 + 0.45 * d) * h)
        body.angular_velocity = random.uniform(-0.8, 0.8)
        if jenis == "BALON":
            body.velocity_func = _vel_balon
        self.space.add(body, *shapes)
        it = Barang(jenis, var, body, w_, h_, now)
        self.items.append(it)
        self._peta[body] = it
        self.n_jatuh += 1

    def _cuaca(self, now):
        a = self.angin
        if a is not None and now > a["akhir"]:
            self.angin = a = None
            self.t_angin = now + random.uniform(5.0, 9.0)
        if a is None and self.tinggi_cm >= ANGIN_MULAI and now >= self.t_angin:
            kuat = (0.12 + 0.16 * min(1.0, (self.tinggi_cm - ANGIN_MULAI) / 50)) * self.h
            mulai = now + 1.3
            self.angin = dict(arah=random.choice((-1, 1)), kuat=kuat, mulai=mulai, akhir=mulai + random.uniform(1.6, 2.6),
                              bunyi=False)
            n = 30
            self.goresan = np.column_stack([np.random.uniform(0, 1, n), np.random.uniform(0.12, 0.95, n),
                                            np.random.uniform(0.05, 0.13, n), np.random.uniform(1.1, 2.0, n)])
        if a is not None and not a["bunyi"] and now >= a["mulai"]:
            a["bunyi"] = True
            self._bunyi("lempar", 0.5)

    def _periksa(self, now, dt):
        h, w = self.h, self.w
        nb = self.nampan
        # barang yang sampai di bawah layar = nyawa berkurang
        for it in list(self.items):
            x, y = it.body.position
            if y > h + 0.12 * h or x < -0.6 * w or x > 1.6 * w:
                self._buang(it)
                if now - self.t_hilang >= KEBAL:
                    self.t_hilang = now
                    self.lives -= 1
                    self.flash_t = now
                    self.popups.append(("-1 NYAWA", min(w - 0.08 * w, max(0.08 * w, x)), h * 0.78, now,
                                        (80, 80, 255), 1.0))
                    self._bunyi("lepas", 0.3)
                for k in range(10):
                    a = random.uniform(math.pi, 2 * math.pi)
                    sp = random.uniform(0.1, 0.35) * h
                    self.parts.append([min(w, max(0, x)), h - 2, math.cos(a) * sp, math.sin(a) * sp, now, 0.6,
                                       (200, 200, 210), 0.012 * h, "debu"])
        # tumpukan: barang yang menempel ke nampan lewat sentuhan (langsung / lewat barang lain)
        tetangga = {}
        for it in self.items:
            lst = []
            it.body.each_arbiter(lambda arb, lst=lst, b=it.body: lst.append(arb.bodies[1] if arb.bodies[0] is b
                                                                             else arb.bodies[0]))
            tetangga[it.body] = lst
        dasar = [it.body for it in self.items if any(o is nb for o in tetangga[it.body])]
        seen = set(dasar)
        antri = list(dasar)
        while antri:
            bd = antri.pop()
            for o in tetangga.get(bd, ()):
                if o is not nb and o not in seen and o in self._peta:
                    seen.add(o)
                    antri.append(o)
        self.terhubung = [self._peta[bd] for bd in seen]
        vx0, vy0 = nb.velocity
        w0 = nb.angular_velocity
        px, py = nb.position
        puncak = None
        for it in self.items:
            bd = it.body
            if bd in seen:
                it.tumpuk += dt
                rx, ry = bd.position.x - px, bd.position.y - py
                vrx, vry = bd.velocity.x - (vx0 - w0 * ry), bd.velocity.y - (vy0 + w0 * rx)
                if math.hypot(vrx, vry) < 0.2 * h and abs(bd.angular_velocity - w0) < 1.5:
                    it.diam += dt
                else:
                    it.diam = 0.0
                if not it.tangkap and it.tumpuk > 0.2:
                    it.tangkap = True
                    self.n_tangkap += 1
                    bonus = BARANG[it.jenis]["bonus"]
                    self.bonus += bonus
                    self.popups.append((f"+{bonus}", bd.position.x, bd.position.y - it.h * 0.7, now, (80, 255, 120), 0.9))
                    for k in range(8):
                        a = random.uniform(0, 2 * math.pi)
                        self.parts.append([bd.position.x, bd.position.y, math.cos(a) * 0.25 * h, math.sin(a) * 0.25 * h,
                                           now, 0.5, random.choice((EMAS, (255, 255, 255))), 0.01 * h, "kilau"])
                    self._bunyi("taruh", 0.1)
                    if it.jenis == "KUCING":
                        it.t_aksi = now + 0.3
                if it.diam > 0.3:
                    top = min(s_.bb.bottom for s_ in bd.shapes)
                    puncak = top if puncak is None else min(puncak, top)
                self._aksi(it, now)
            else:
                it.tumpuk = 0.0
                it.diam = 0.0
        self.puncak = puncak
        dasar_y = py - self.tn / 2
        self.tinggi_cm = max(0.0, (dasar_y - puncak) / h * LAYAR_CM) if puncak is not None else 0.0
        if self.tinggi_cm > self.best_cm + 0.5:
            self.best_cm = self.tinggi_cm
            self.minta_foto = True  # FOTO MENARA = saat menara paling tinggi (diambil di draw, sebelum HUD)
            t = int(self.best_cm // 25)
            if t > self.tonggak:
                self.tonggak = t
                self.popups.append((f"{t * 25} cm!", px + self.Wn * 0.5 + 0.1 * h, puncak, now, EMAS, 1.4))
                self._bunyi("bintang", 0.3)
        self.score = self.bonus + int(round(self.best_cm))

    def _aksi(self, it, now):
        bd = it.body
        if it.jenis == "KUCING" and it.diam > 0.4 and now >= it.t_aksi:
            it.t_aksi = now + random.uniform(3.0, 5.5)
            it.t_meong = now
            arah = random.choice((-1, 1))
            m = bd.mass
            bd.apply_impulse_at_world_point((arah * m * 0.07 * self.h, -m * 0.14 * self.h),
                                            bd.local_to_world(bd.center_of_gravity))
            self._bunyi("seri", 0.8)
        elif it.jenis == "IKAN" and it.diam > 0.4 and now >= it.t_aksi:
            it.t_aksi = now + random.uniform(3.5, 6.0)
            it.kibas = now
            bd.angular_velocity += random.choice((-1, 1)) * 1.5
            bd.velocity = (bd.velocity.x, bd.velocity.y - 0.13 * self.h)

    def _buang(self, it):
        if it in self.items:
            self.items.remove(it)
        self._peta.pop(it.body, None)
        self.space.remove(it.body, *it.body.shapes)

    def _selesai(self, now):
        self.state = "selesai"
        self.t_selesai = now
        self.title = "NYAWA HABIS!"
        self.antre = []
        self.angin = None
        best = int(round(self.best_cm))
        self.new_best = best > 0 and self.scores.submit("tumpuk", best)
        self.t_kilat = -1.0
        self.sfx("kalah")

    def _efek(self, now, dt):
        h = self.h
        for p in self.parts:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            if p[8] == "debu":
                p[3] += 0.6 * h * dt
            else:
                p[2] *= 0.92
                p[3] *= 0.92
        self.parts = [p for p in self.parts if now - p[4] < p[5]]
        self.popups = [p for p in self.popups if now - p[3] < 1.2]
        if self.state == "selesai" and self.t_kilat < 0 and now - self.t_selesai > 0.8:
            self.t_kilat = now  # kilat kamera: FOTO MENARA muncul
            self.sfx("foto")

    # ---------- gambar ----------
    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        if pymunk is None or not self.face_ok:
            _redup(img, 0.45)
            teks(img, "TUMPUK DI KEPALA butuh " + ("library pymunk" if pymunk is None else "model wajah"), w / 2,
                 h * 0.45, 1.0 * s, (0, 255, 255), 3)
            teks(img, "jalankan ./retrolens.sh on" if pymunk is not None else "pip install pymunk", w / 2,
                 h * 0.45 + 44 * s, 0.75 * s, (255, 255, 255), 2)
            if pymunk is not None:
                teks(img, "(face_landmarker.task tidak ditemukan - permainan ini memakai wajahmu sebagai pijakan)",
                     w / 2, h * 0.45 + 80 * s, 0.6 * s, (220, 220, 220), 2)
            return
        if self.space is None:
            return
        if self.state == "selesai":
            if self.t_kilat < 0:  # sesaat setelah nyawa habis: menara terakhir, lalu kilat kamera
                self._gambar_dunia(img, now)
                if self.foto is None:
                    self._ambil_foto(img)
                _redup(img, 0.3)
                teks(img, self.title, w / 2, h * 0.45, 1.8 * s, (120, 120, 255), 5)
                return
            if self.kartu is None:
                self._buat_kartu(w, h)
            self._gambar_selesai(img, now)
            return
        self._gambar_angin(img, now)
        self._gambar_dunia(img, now)
        if self.minta_foto and self.state == "main":
            self.minta_foto = False
            self._ambil_foto(img)
        self._gambar_penanda(img, now)
        self._gambar_penggaris(img, s)
        if not self.paused:
            self._gambar_efek(img, now, s)
        self._hud(img, now, s)

    def _gambar_dunia(self, img, now):
        h = self.h
        p, nb = self.pose, self.nampan
        if p is not None and now - self.t_wajah < HILANG + 0.5:
            ux, uy = math.sin(p["ang"]), -math.cos(p["ang"])
            base = (p["dx"] + ux * 0.02 * p["fh"], p["dy"] + uy * 0.02 * p["fh"])
            ca, sa = math.cos(nb.angle), math.sin(nb.angle)
            atas = (nb.position.x - sa * self.tn / 2, nb.position.y + ca * self.tn / 2)
            gambar_topi(img, base, ux, uy, p["fw"], atas)
        gambar_nampan(img, nb.position, nb.angle, self.Wn, self.tn, self.lw, self.lh)
        geser = (int(0.006 * h), int(0.009 * h))
        for it in self.items:
            bd = it.body
            f = 0
            if it.jenis == "KUCING" and (now - it.t_meong < 0.9 or not it.tangkap):
                f = 1
            elif it.jenis == "IKAN" and now - it.kibas < 0.35:
                f = 1
            spr, anc = sprite(it.jenis, it.var, f, h)
            sx = sy = 1.0
            piv = (0.0, 0.0)
            if it.jenis == "JELLY":
                k = now - it.goyang_t
                if k < 0.9:
                    o = it.goyang_a * math.exp(-k / 0.28) * math.sin(k * 26)
                    sx, sy, piv = 1 + o, 1 - o, (0.0, it.h / 2)
            _tempel_putar(img, spr, anc, bd.position.x, bd.position.y, bd.angle, sx, sy, piv, 0.32, geser)
            if it.jenis == "KUCING" and now - it.t_meong < 1.2:
                self._gelembung(img, bd.position.x + it.w * 0.55, bd.position.y - it.h * 0.75, "meong!")

    def _gelembung(self, img, x, y, s_):
        h = self.h
        s = ui_scale(img.shape[1])
        sc = 0.6 * s
        tw = cv2.getTextSize(s_, FONT, sc, 2)[0][0]
        bw, bh = tw + 0.024 * h, 0.042 * h
        x = min(img.shape[1] - bw / 2 - 4, max(bw / 2 + 4, x))
        box = _kotak(x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2, bh * 0.45)
        ekor = np.array([(x - bw * 0.25, y + bh * 0.35), (x - bw * 0.42, y + bh * 0.95), (x - bw * 0.05, y + bh * 0.4)])
        for poly in (ekor, box):
            cv2.fillPoly(img, [np.round(poly * 4).astype(np.int32)], (255, 255, 255), A, 2)
        cv2.polylines(img, [np.round(box * 4).astype(np.int32)], True, (60, 60, 60), 2, A, 2)
        cv2.putText(img, s_, _ip((x - tw / 2, y + 0.009 * h)), FONT, sc, (40, 60, 160), 2, A)

    def _ambil_foto(self, img):
        h, w = img.shape[:2]
        nb = self.nampan
        kiri, kanan = nb.position.x - self.Wn / 2, nb.position.x + self.Wn / 2
        for it in self.terhubung:
            for s_ in it.body.shapes:
                kiri, kanan = min(kiri, s_.bb.left), max(kanan, s_.bb.right)
        self.foto = cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
        dasar = nb.position.y - self.tn / 2
        self.foto_info = dict(x=nb.position.x, dasar=dasar, puncak=self.puncak if self.puncak is not None else dasar,
                              cm=self.best_cm, kiri=kiri, kanan=kanan)

    def _gambar_angin(self, img, now):
        a = self.angin
        if a is None or self.goresan is None:
            return
        h, w = img.shape[:2]
        s = ui_scale(w)
        if now < a["mulai"]:
            sisi = "KIRI" if a["arah"] > 0 else "KANAN"
            kedip = int(now * 6) % 2 == 0
            x = 0.1 * w if a["arah"] > 0 else 0.9 * w
            teks(img, f"ANGIN DARI {sisi}!", x, self.top + 0.2 * h, 0.85 * s, (255, 255, 255) if kedip else (0, 230, 255), 3)
            ax = x - a["arah"] * 0.05 * w
            cv2.arrowedLine(img, _ip((ax, self.top + 0.24 * h)), _ip((ax + a["arah"] * 0.1 * w, self.top + 0.24 * h)),
                            (0, 230, 255), max(3, int(5 * s)), A, tipLength=0.35)
            return
        k = abs(self._kuat_angin()) / max(1e-6, a["kuat"])
        G = self.goresan
        n = int(len(G) * min(1.0, 0.3 + k))
        t = now - a["mulai"]
        for i in range(n):
            u0, v0, ln, sp = G[i]
            x = ((u0 + a["arah"] * sp * t) % 1.4 - 0.2) * w
            y = v0 * h + 0.01 * h * math.sin(t * 5 + i)
            L = ln * w * (0.6 + 0.4 * k)
            x1 = x - a["arah"] * L
            cv2.line(img, _ip((x1, y)), _ip((x, y)), (235, 240, 245), max(1, int(2 * s)), A)
            cv2.line(img, _ip((x1 - a["arah"] * L * 0.5, y)), _ip((x1, y)), (200, 205, 210), 1, A)

    def _gambar_penanda(self, img, now):
        h, w = img.shape[:2]
        my = self.top + 0.12 * h
        for m in self.antre:
            k = max(0.0, (m["t"] - now) / m["durasi"])
            x = m["x"]
            for yy in np.arange(my + 0.07 * h, h * 0.97, 0.045 * h):
                cv2.circle(img, _ip((x, yy)), max(2, int(0.0028 * h)), (235, 235, 235), -1, A)
            merah = k < 0.3 and int(now * 8) % 2 == 0
            col = (60, 60, 255) if merah else (0, 230, 255)
            r = 0.036 * h
            cv2.circle(img, _ip((x, my)), int(r), (40, 30, 20), -1, A)
            progress_ring(img, (x, my), r, k, col)
            spr, anc = sprite(m["jenis"], m["var"], 0, h * 0.38)
            _tempel_putar(img, spr, anc, x, my, 0.0)
            cv2.fillPoly(img, [np.array([_ip((x - 0.014 * h, my + r + 0.008 * h)), _ip((x + 0.014 * h, my + r + 0.008 * h)),
                                         _ip((x, my + r + 0.03 * h))], np.int32)], col, A)

    def _gambar_penggaris(self, img, s):
        h = self.h
        nb = self.nampan
        dasar = nb.position.y - self.tn / 2
        pxcm = h / LAYAR_CM
        x = nb.position.x + self.Wn / 2 + 0.035 * h
        if self.rekor > 0:
            yr = dasar - self.rekor * pxcm
            if yr > self.top + 0.1 * h:
                _putus(img, (nb.position.x - 0.15 * h, yr), (x + 0.02 * h, yr), EMAS, 2)
                teks(img, f"REKOR {self.rekor} cm", nb.position.x - 0.15 * h, yr - 6 * s, 0.5 * s, EMAS, 2, rata="kiri")
        if self.tinggi_cm < 1 or self.puncak is None:
            return
        top = self.puncak
        cv2.line(img, _ip((x, dasar)), _ip((x, top)), (255, 255, 255), max(2, int(3 * s)), A)
        for cm in range(10, int(self.tinggi_cm) + 1, 10):
            y = dasar - cm * pxcm
            cv2.line(img, _ip((x - 0.008 * h, y)), _ip((x + 0.008 * h, y)), (255, 255, 255), 2, A)
        cv2.line(img, _ip((x - 0.016 * h, top)), _ip((x + 0.016 * h, top)), (80, 255, 120), max(2, int(3 * s)), A)
        teks(img, f"{int(self.tinggi_cm)} cm", x + 0.022 * h, top + 8 * s, 0.75 * s, (80, 255, 120), 2, rata="kiri")

    def _gambar_efek(self, img, now, s):
        h = self.h
        for p in self.parts:
            k = (now - p[4]) / p[5]
            if p[8] == "debu":
                cv2.circle(img, _ip((p[0], p[1])), max(1, int(p[7] * (1 - 0.5 * k))), p[6], -1, A)
            else:
                _bintang(img, (p[0], p[1]), p[7] * (1 - k) + 2, p[6], 2)
        for msg, x, y, t0, color, sc in self.popups:
            k = (now - t0) / 1.2
            teks(img, msg, x, y - 0.05 * h * k, round(sc * s * 20) / 20, color, 3)

    def _hud(self, img, now, s):
        h, w = img.shape[:2]
        if self.state == "main":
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
            teks(img, f"TINGGI {int(self.tinggi_cm)} cm", 16 * s, y, 0.9 * s, (255, 255, 255), 2, rata="kiri")
            teks(img, f"TERTINGGI {int(self.best_cm)} cm", 16 * s, y + 30 * s, 0.6 * s, EMAS, 2, rata="kiri")
            if now - self.flash_t < 0.3:
                k = 1 - (now - self.flash_t) / 0.3
                cv2.rectangle(img, (0, 0), (w - 1, h - 1), (60, 60, 255), max(4, int(14 * s * k)))
        hint_y = h * 0.8  # 17% bawah layar dipakai main.py (teks bantuan, watermark, toast)
        if self.state == "siap":
            k = now - self.t0
            if now - self.t_wajah > HILANG:
                teks(img, "WAJAHMU TIDAK TERLIHAT", w / 2, self.top + 0.14 * h, 1.2 * s, (0, 255, 255), 3)
                teks(img, "hadapkan wajah ke kamera untuk mulai", w / 2, self.top + 0.14 * h + 40 * s, 0.7 * s,
                     (255, 255, 255), 2)
            else:
                teks(img, "SIAP?" if k < 2.2 else "MULAI!", w / 2, self.top + 0.14 * h, 1.9 * s, (0, 255, 255), 5)
            gambar_petunjuk(img, w / 2, h * 0.52, s, now)
            if self.pose is not None and self.pose["py"] < 0.4 * h:
                teks(img, "Turunkan kepala / mundur sedikit supaya menaranya muat", w / 2, h * 0.52 + 222 * s,
                     0.7 * s, (0, 230, 255), 2)
        elif self.state == "main":
            if self.paused:
                _redup(img, 0.35)
                teks(img, "WAJAHMU TIDAK TERLIHAT", w / 2, self.top + 0.16 * h, 1.2 * s, (0, 255, 255), 3)
                teks(img, "permainan dijeda - hadapkan wajah ke kamera", w / 2, self.top + 0.16 * h + 40 * s, 0.7 * s,
                     (230, 230, 230), 2)
                gambar_petunjuk(img, w / 2, h * 0.58, s, now, judul=None)
                return
            msg = None
            if self.n_tangkap == 0:
                msg = ("Geser kepala ke bawah PENANDA, tangkap barang dengan nampan!", (255, 255, 255))
            elif self.angin is not None and now < self.angin["mulai"]:
                msg = None
            elif self.n_tangkap < 3 and self.elapsed < 30:
                msg = ("Miringkan kepala untuk menjaga keseimbangan", (255, 255, 255))
            elif self.pose is not None and self.pose["py"] < 0.25 * h:
                msg = ("Turunkan kepala sedikit supaya menara muat", (0, 230, 255))
            if msg:
                teks(img, msg[0], w / 2, hint_y, 0.75 * s, msg[1], 2)

    # ---------- FOTO MENARA ----------
    def _buat_kartu(self, w, h):
        foto, info = self.foto, self.foto_info or {}
        fh, fw = foto.shape[:2]
        k0 = fw / w  # skala foto terhadap layar
        cw = int(fh * 0.78)
        cx0 = int(min(max(info.get("x", w / 2) * k0 - cw / 2, 0), fw - cw))
        ph = int(0.6 * h)
        pw = int(ph * cw / fh)
        k = ph / fh
        p = cv2.resize(foto[:, cx0:cx0 + cw], (pw, ph), interpolation=cv2.INTER_LINEAR)
        s = ui_scale(w)

        def P(X, Y):  # titik layar -> titik di foto kartu
            return (X * k0 - cx0) * k, Y * k0 * k

        pxcm = h / LAYAR_CM * k0 * k
        dasar_x, dasar_y = P(info.get("kanan", w / 2) + 0.03 * h, info.get("dasar", h / 2))
        rx = min(pw - 0.07 * ph, max(0.05 * ph, dasar_x))
        cm_best = info.get("cm", 0.0)
        top_y = dasar_y - cm_best * pxcm
        maks_cm = max(cm_best, 10.0) + 10
        y_end = max(0.04 * ph, dasar_y - maks_cm * pxcm)
        lw = max(10, int(0.045 * ph))
        cv2.rectangle(p, _ip((rx, y_end)), _ip((rx + lw, dasar_y)), (90, 200, 240), -1)
        cv2.rectangle(p, _ip((rx, y_end)), _ip((rx + lw, dasar_y)), (30, 60, 90), 2)
        cm = 0
        while dasar_y - cm * pxcm > y_end:
            y = dasar_y - cm * pxcm
            pj = lw * (0.75 if cm % 10 == 0 else 0.4)
            cv2.line(p, _ip((rx, y)), _ip((rx + pj, y)), (30, 40, 50), 2 if cm % 10 == 0 else 1, A)
            if cm % 20 == 0 and cm > 0:
                cv2.putText(p, str(cm), _ip((rx + lw + 4, y + 5)), FONT, 0.45 * s, (255, 255, 255), 3, A)
                cv2.putText(p, str(cm), _ip((rx + lw + 4, y + 5)), FONT, 0.45 * s, (30, 30, 30), 1, A)
            cm += 5
        if cm_best > 0:
            x0_ = P(info.get("kiri", 0), 0)[0]
            _putus(p, (max(0, x0_ - 0.02 * ph), top_y), (rx + lw, top_y), EMAS, max(2, int(3 * s)), 10, 6)
            _bintang(p, (rx + lw * 0.5, top_y), 0.03 * ph, (255, 255, 255), 2)
            lab = f"{int(round(cm_best))} cm"
            tw = cv2.getTextSize(lab, FONT, 0.7 * s, 2)[0][0]
            lx = max(4, min(pw - tw - 4, rx - tw - 0.03 * ph))
            cv2.putText(p, lab, _ip((lx, top_y - 8)), FONT, 0.7 * s, (0, 0, 0), 5, A)
            cv2.putText(p, lab, _ip((lx, top_y - 8)), FONT, 0.7 * s, EMAS, 2, A)
        rek = self.scores.best("tumpuk")
        if rek > cm_best + 1:
            yr = dasar_y - rek * pxcm
            if yr > 0.03 * ph:
                _putus(p, (0.05 * pw, yr), (rx + lw, yr), (255, 255, 255), 2, 8, 8)
                cv2.putText(p, f"REKOR {rek} cm", _ip((0.05 * pw, yr - 6)), FONT, 0.5 * s, (0, 0, 0), 4, A)
                cv2.putText(p, f"REKOR {rek} cm", _ip((0.05 * pw, yr - 6)), FONT, 0.5 * s, (255, 255, 255), 1, A)
        b, bb = int(0.018 * h), int(0.075 * h)
        kartu = np.full((ph + b + bb, pw + 2 * b, 3), (245, 248, 250), np.uint8)
        kartu[b:b + ph, b:b + pw] = p
        cv2.rectangle(kartu, (b - 1, b - 1), (b + pw, b + ph), (200, 200, 200), 1)
        cap = f"Menaraku: {int(round(cm_best))} cm"
        sc = 1.0 * s
        tw = cv2.getTextSize(cap, cv2.FONT_HERSHEY_SCRIPT_SIMPLEX, sc, 2)[0][0]
        cv2.putText(kartu, cap, (int((pw + 2 * b - tw) / 2), int(b + ph + bb * 0.68)), cv2.FONT_HERSHEY_SCRIPT_SIMPLEX,
                    sc, (70, 60, 50), 2, A)
        self.kartu = kartu

    def _gambar_selesai(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        _redup(img, 0.55)
        K = self.kartu
        kh, kw = K.shape[:2]
        x0 = int(0.33 * w - kw / 2)
        y0 = int((h - kh) / 2 + 0.035 * h)
        g = int(0.012 * h)
        blend_rect(img, x0 + g, y0 + g, x0 + kw + g, y0 + kh + g, (0, 0, 0), 0.45)
        X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(w, x0 + kw), min(h, y0 + kh)
        if X1 > X0 and Y1 > Y0:
            img[Y0:Y1, X0:X1] = K[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
        cx = 0.72 * w
        teks(img, "FOTO MENARA", cx, 0.22 * h, 1.5 * s, (255, 255, 255), 4)
        teks(img, self.title, cx, 0.29 * h, 0.8 * s, (120, 120, 255), 2)
        teks(img, "TERTINGGI", cx, 0.4 * h, 0.85 * s, (230, 230, 230), 2)
        teks(img, f"{int(round(self.best_cm))} cm", cx, 0.52 * h, 2.6 * s, (0, 255, 255), 6)
        teks(img, f"SKOR {self.score}   |   {self.n_tangkap} TANGKAPAN", cx, 0.61 * h, 0.8 * s, (255, 255, 255), 2)
        best = "REKOR BARU!" if self.new_best else f"REKOR: {self.scores.best('tumpuk')} cm"
        teks(img, best, cx, 0.7 * h, 1.0 * s if self.new_best else 0.8 * s,
             (80, 230, 80) if self.new_best else (220, 220, 220), 3 if self.new_best else 2)
        k = now - self.t_kilat
        if k < 0.4:
            a = 1 - k / 0.4
            cv2.convertScaleAbs(img, dst=img, alpha=1 - 0.85 * a, beta=255 * 0.85 * a)
