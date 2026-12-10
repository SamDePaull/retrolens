"""Retrolens - PAHLAWAN ENERGI (menu GAME): lindungi wajahmu dari serbuan luar angkasa dengan tenaga tangan.

TELAPAK terbuka : tembakan energi keluar dari telapak; arahnya dari wajah ke tangan (dibantu bidikan otomatis)
KEPALAN         : perisai di depan wajah. Energinya terbatas dan terisi lagi kalau tidak dipakai
DUA TELAPAK     : satukan lalu DORONG ke arah kamera = SUPER (meterannya terisi dari musuh yang dihancurkan)
Gelombang demi gelombang meteor, drone pemburu, dan UFO penembak; setiap gelombang ke-5 datang BOS.
3 nyawa bersama. 2 PEMAIN: masing-masing satu tangan, SUPER dengan menyatukan telapak kalian berdua.
"""
import math

import cv2
import numpy as np

import efek
import panggung as pg
from efek import Teks, blit, to_sprite
from games import Game, seg_point_dist, ui_scale
from panggung import (SR, _filt, _noise, _norm, _osc, _t, bass, gabung, hihat, kick, lead, nada, pad, sapuan,
                      snare)

# ===================== PENGATURAN =====================
NYAWA = 3              # nyawa bersama
TEMBAKAN = 7           # tembakan energi per detik dari setiap telapak
BANTU_BIDIK = 40       # derajat: musuh di dalam kerucut ini dibidik otomatis (0 = tanpa bantuan)
PERISAI_DETIK = 4.0    # perisai yang dipakai terus-menerus habis setelah sekian detik
SUPER_DORONG = 1.12    # telapak tampak membesar sekian kali (didorong ke kamera) = SUPER dilepas
BOS_SETIAP = 5         # bos datang setiap gelombang ke-sekian
KECEPATAN = 1.0        # kecepatan musuh (0.8 = lebih santai, 1.2 = lebih sulit)
# ======================================================

# jenis musuh: r = jari-jari (x skala layar), skor, isi = tambahan meteran SUPER, kec = x tinggi layar per detik
MUSUH = {
    "METEOR": dict(r=40, hp=2, skor=10, isi=0.06, kec=0.15),
    "BATU": dict(r=60, hp=3, skor=20, isi=0.08, kec=0.12),
    "DRONE": dict(r=28, hp=1, skor=15, isi=0.06, kec=0.21),
    "UFO": dict(r=52, hp=4, skor=30, isi=0.12, kec=0.12),
}
KEC_BOLT = 1.7         # tembakan pahlawan, x tinggi layar per detik
KEC_PELURU = 0.34      # peluru UFO & bos
LAMA_ISYARAT = 1.4     # laser bos: garis peringatan sekian detik sebelum menembak
LAMA_LASER = 0.55
BIRU = (255, 190, 70)
BIRU_MUDA = (255, 235, 190)
EMAS = (60, 210, 255)
MERAH = (90, 90, 255)
NAVY = (70, 32, 18)
PINK_PELURU = (190, 80, 255)
A_ = cv2.LINE_AA

d, hsize, palm = pg.d, pg.hsize, pg.palm


def _satuan(x, y):
    L = math.hypot(x, y)
    return (x / L, y / L) if L > 1e-6 else (0.0, -1.0)


def _ip(p):
    return int(round(p[0])), int(round(p[1]))


# ---------------------------------------------------------------------
# Pemain, musuh, peluru
# ---------------------------------------------------------------------

class Pemain:
    """Satu pahlawan: wajah (yang dilindungi), tangan, dan perisai."""

    def __init__(self, i):
        self.i = i
        self.c, self.r, self.lihat = None, 0.0, -9.0
        self.energi, self.aktif, self.rusak = 1.0, False, False
        self.pakai_t, self.tangkis_t = -9.0, -9.0
        self.tangan = []

    @property
    def R(self):
        """Jari-jari perisai."""
        return self.r * 1.3


class Musuh:
    def __init__(self, jenis, r, hp, t0, tgt, var):
        self.jenis, self.r, self.hp, self.hp0, self.t0, self.tgt, self.var = jenis, r, hp, hp, t0, tgt, var
        self.x = self.y = self.y0 = 0.0
        self.vx = self.vy = self.kec = 0.0
        self.rot, self.vrot = 0.0, 0.0
        self.kena_t, self.tembak_t = -9.0, 0.0
        self.masuk = False


class Peluru:
    def __init__(self, x, y, vx, vy, r):
        self.x, self.y, self.vx, self.vy, self.r = x, y, vx, vy, r
        self.hidup = True


class Bolt:
    def __init__(self, x, y, arah):
        self.x, self.y, self.dx, self.dy = x, y, arah[0], arah[1]
        self.x0, self.y0 = x, y


class Bos:
    """Kapal induk: masuk dari atas, bergeser kiri-kanan, menyerang bergiliran (kipas peluru, drone, laser)."""

    def __init__(self, w, h, lvl, t0):
        self.W = int(0.4 * w) // 2 * 2
        self.H = int(self.W * 0.42)
        self.x, self.y = w / 2, -0.6 * self.H
        self.lvl = lvl
        self.hp0 = self.hp = 90 + 45 * (lvl - 1)
        self.t0 = t0
        self.masuk = True
        self.fase = 0.0
        self.serang_t = t0 + 3.6
        self.i = 0
        self.laser = None
        self.kena_t = -9.0
        self.mati_t = None

    def inti(self):
        return self.x, self.y - 0.08 * self.H

    def meriam(self, k):
        """k = -1 kiri, 1 kanan, 0 = meriam utama di bawah."""
        if k == 0:
            return self.x, self.y + 0.47 * self.H
        return self.x + k * 0.28 * self.W, self.y + 0.25 * self.H

    def kena(self, x, y):
        ex, ey = (x - self.x) / (0.46 * self.W), (y - self.y + 0.02 * self.H) / (0.38 * self.H)
        return ex * ex + ey * ey < 1.0


# ---------------------------------------------------------------------
# Sprite (digambar dengan kode, dibuat sekali per ukuran)
# ---------------------------------------------------------------------

def _kanvas(W, H):
    return np.zeros((H, W, 3), np.float32), np.zeros((H, W), np.float32)


def _jadi(col, A):
    A = np.clip(A, 0, 1)
    return to_sprite(col * A[..., None], A)


def buat_meteor(S, var):
    rng = np.random.default_rng(40 + var)
    col, A = _kanvas(S, S)
    c, R = S / 2, S * 0.42
    n = 13
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.12, 0.12)
        rr = R * rng.uniform(0.8, 1.0)
        pts.append((c + math.cos(a) * rr, c + math.sin(a) * rr))
    cv2.fillPoly(A, [np.array(pts, np.int32)], 1.0, A_)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    nx, ny = (xx - c) / R, (yy - c) / R
    lit = np.clip(0.6 - 0.55 * (nx * 0.6 + ny * 0.8), 0.15, 1.0)
    tex = cv2.resize(efek.fbm(rng, 16, 16, 3, 3), (S, S), interpolation=cv2.INTER_CUBIC)
    col[:] = np.array((70, 86, 112), np.float32) * (lit * (0.7 + 0.6 * tex))[..., None]
    for _ in range(5):  # kawah
        a, rr = rng.uniform(0, 2 * math.pi), rng.uniform(0, 0.6) * R
        x, y, cr = c + math.cos(a) * rr, c + math.sin(a) * rr, max(2, int(rng.uniform(0.1, 0.2) * R))
        cv2.circle(col, (int(x), int(y)), cr, (38, 46, 58), -1, A_)
        cv2.ellipse(col, (int(x), int(y)), (cr, cr), 0, 10, 120, (105, 122, 150), max(1, cr // 4), A_)
    for _ in range(3):  # retakan lava
        x, y = c + rng.uniform(-0.45, 0.45) * R, c + rng.uniform(-0.45, 0.45) * R
        for _ in range(3):
            a, L = rng.uniform(0, 2 * math.pi), rng.uniform(0.15, 0.3) * R
            x2, y2 = x + math.cos(a) * L, y + math.sin(a) * L
            cv2.line(col, (int(x), int(y)), (int(x2), int(y2)), (50, 140, 255), max(1, S // 64), A_)
            x, y = x2, y2
    tepi = A - cv2.erode(A, np.ones((3, 3), np.uint8))
    col *= (1 - 0.6 * np.clip(tepi, 0, 1))[..., None]
    return _jadi(col, A)


def buat_drone(S):
    col, A = _kanvas(S, S)
    c = int(S / 2)
    t = max(2, S // 14)
    for k in range(4):  # lengan + baling-baling
        a = math.pi / 4 + k * math.pi / 2
        p = (int(c + math.cos(a) * S * 0.32), int(c + math.sin(a) * S * 0.32))
        rr = int(S * 0.13)
        cv2.line(A, (c, c), p, 1.0, t, A_)
        cv2.line(col, (c, c), p, (75, 75, 85), t, A_)
        cv2.circle(A, p, rr, 1.0, -1, A_)
        cv2.circle(col, p, rr, (50, 50, 58), -1, A_)
        cv2.circle(col, p, rr, (140, 140, 155), max(1, S // 40), A_)
        cv2.line(col, (p[0] - rr, p[1]), (p[0] + rr, p[1]), (175, 175, 190), max(1, S // 50), A_)
    rb = int(S * 0.24)
    cv2.circle(A, (c, c), rb, 1.0, -1, A_)
    cv2.circle(col, (c, c), rb, (62, 60, 72), -1, A_)
    cv2.circle(col, (int(c - S * 0.05), int(c - S * 0.06)), int(rb * 0.7), (92, 90, 106), -1, A_)
    cv2.circle(col, (c, c), rb, (160, 160, 178), max(1, S // 40), A_)
    cv2.circle(col, (c, c), int(S * 0.11), (40, 40, 220), -1, A_)  # mata merah
    cv2.circle(col, (int(c - S * 0.025), int(c - S * 0.025)), max(1, int(S * 0.04)), (210, 225, 255), -1, A_)
    return _jadi(col, A)


def buat_ufo(W):
    H = int(W * 0.62)
    col, A = _kanvas(W, H)
    cx, cy = int(W / 2), int(H * 0.6)
    bawah = (cx, int(cy + H * 0.15))
    cv2.ellipse(A, bawah, (int(W * 0.18), int(H * 0.1)), 0, 0, 360, 1.0, -1, A_)
    cv2.ellipse(col, bawah, (int(W * 0.18), int(H * 0.1)), 0, 0, 360, (70, 66, 78), -1, A_)
    kubah = (cx, int(cy - H * 0.08))
    cv2.ellipse(A, kubah, (int(W * 0.2), int(H * 0.36)), 0, 180, 360, 0.9, -1, A_)
    cv2.ellipse(col, kubah, (int(W * 0.2), int(H * 0.36)), 0, 180, 360, (225, 200, 140), -1, A_)
    cv2.ellipse(col, (int(cx - W * 0.07), int(cy - H * 0.27)), (max(1, int(W * 0.05)), max(1, int(H * 0.07))), -30, 0,
                360, (255, 250, 235), -1, A_)
    piring = (int(W * 0.48), int(H * 0.2))
    cv2.ellipse(A, (cx, cy), piring, 0, 0, 360, 1.0, -1, A_)
    cv2.ellipse(col, (cx, cy), piring, 0, 0, 360, (175, 168, 182), -1, A_)
    cv2.ellipse(col, (cx, cy), piring, 0, 0, 180, (100, 94, 108), -1, A_)
    cv2.ellipse(col, (cx, cy), piring, 0, 0, 360, (225, 220, 232), max(1, W // 90), A_)
    cv2.line(col, (int(cx - W * 0.47), cy), (int(cx + W * 0.47), cy), (60, 56, 66), max(1, W // 70), A_)
    return _jadi(col, A)


def buat_bos(W):
    H = int(W * 0.42)
    col, A = _kanvas(W, H)

    def U(x, y):
        return int(x * W), int(y * H)

    lambung = [U(0.5, 0.03), U(0.7, 0.15), U(0.97, 0.4), U(0.9, 0.6), U(0.66, 0.68), U(0.58, 0.93), U(0.42, 0.93),
               U(0.34, 0.68), U(0.1, 0.6), U(0.03, 0.4), U(0.3, 0.15)]
    cv2.fillPoly(A, [np.array(lambung, np.int32)], 1.0, A_)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    col[:] = np.array((86, 66, 72), np.float32) * (1.15 - 0.75 * yy)
    t = max(1, W // 260)
    gelap = (40, 30, 36)
    for x in (0.2, 0.33, 0.67, 0.8):
        cv2.line(col, U(x, 0.22), U(x, 0.6), gelap, t, A_)
    cv2.line(col, U(0.06, 0.44), U(0.94, 0.44), gelap, t, A_)
    atas = np.array([U(0.03, 0.4), U(0.3, 0.15), U(0.5, 0.03), U(0.7, 0.15), U(0.97, 0.4)], np.int32)
    cv2.polylines(col, [atas], False, (175, 155, 165), 2 * t, A_)
    for sx in (1, -1):  # garis merah di sayap
        pts = [U(0.5 + sx * 0.3, 0.36), U(0.5 + sx * 0.44, 0.45), U(0.5 + sx * 0.42, 0.5), U(0.5 + sx * 0.28, 0.42)]
        cv2.fillPoly(col, [np.array(pts, np.int32)], (50, 40, 170), A_)
    for sx in (-1, 1):  # meriam samping
        x = 0.5 + sx * 0.28
        cv2.rectangle(A, U(x - 0.022, 0.56), U(x + 0.022, 0.76), 1.0, -1)
        cv2.rectangle(col, U(x - 0.022, 0.56), U(x + 0.022, 0.76), (55, 48, 55), -1)
        cv2.rectangle(col, U(x - 0.022, 0.72), U(x + 0.022, 0.76), (120, 110, 125), -1)
    cv2.rectangle(A, U(0.47, 0.86), U(0.53, 0.99), 1.0, -1)  # meriam utama
    cv2.rectangle(col, U(0.47, 0.86), U(0.53, 0.99), (50, 44, 50), -1)
    cv2.rectangle(col, U(0.47, 0.95), U(0.53, 0.99), (120, 110, 125), -1)
    ci, ri = U(0.5, 0.42), int(H * 0.17)  # lubang inti (intinya digambar tiap frame)
    cv2.circle(col, ci, ri, (28, 22, 28), -1, A_)
    cv2.circle(col, ci, ri, (140, 125, 140), 2 * t, A_)
    return _jadi(col, A)


def buat_bola(S, warna):
    """Bola energi: inti putih, tepi berwarna, pinggirnya memudar."""
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    k = np.sqrt((xx - S / 2 + 0.5) ** 2 + (yy - S / 2 + 0.5) ** 2) / (S / 2)
    A = np.clip(1 - k, 0, 1) ** 1.5
    inti = np.clip(1 - k * 2.4, 0, 1)[..., None]
    col = np.array(warna, np.float32) * (1 - inti) + 255 * inti
    return _jadi(col, A)


def buat_cahaya(S, warna, kuat=1.0):
    """Pendar bulat untuk lapisan cahaya (ditambahkan, uint8)."""
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    k = np.sqrt((xx - S / 2 + 0.5) ** 2 + (yy - S / 2 + 0.5) ** 2) / (S / 2)
    L = np.clip(1 - k, 0, 1) ** 2 * kuat
    return np.clip(L[..., None] * np.array(warna, np.float32), 0, 255).astype(np.uint8)


def buat_gelembung(R):
    """Perisai: gelembung bersisik segi enam, tepinya paling terang (lapisan cahaya, uint8)."""
    S = 2 * R + 6
    c = S / 2
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    k = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / R
    dalam = (k <= 1).astype(np.float32)
    L = np.clip(k, 0, 1) ** 4 * dalam * 0.6 + np.exp(-((k - 1) / 0.035) ** 2)
    H = np.zeros((S, S), np.float32)
    g = max(5.0, R / 3.0)
    dy = g * math.sqrt(3) / 2
    for row in range(int(S / dy) + 2):
        y = row * dy
        x = -g + (g / 2 if row % 2 else 0)
        while x < S + g:
            hexa = [(x + g * 0.48 * math.cos(math.radians(30 + 60 * j)), y + g * 0.48 * math.sin(math.radians(30 + 60 * j)))
                    for j in range(6)]
            cv2.polylines(H, [np.array(hexa, np.int32)], True, 1.0, 1, A_)
            x += g
    L += H * dalam * (0.15 + 0.5 * k ** 2)
    return np.clip(L[..., None] * np.array(BIRU, np.float32) * 0.75, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------
# Suara
# ---------------------------------------------------------------------

def buat_suara(rng):
    """Musik synthwave (biasa & bos) + suara efek, semuanya dibuat dengan numpy."""
    p = pg.Pola(118, 4)  # Am - F - C - G
    birama = p.step * 16
    prog = [(45, (57, 60, 64)), (41, (57, 60, 65)), (48, (55, 60, 64)), (43, (55, 59, 62))]
    for i, (root, ch) in enumerate(prog):
        b0 = i * 16
        p.taruh(pad([nada(m) for m in ch], birama, 1500, 0.12), b0, 0.05)
        for k in range(8):
            p.taruh(bass(nada(root + (12 if k % 2 else 0)), 0.2, 700), b0 + 2 * k, 0.3 if k % 2 == 0 else 0.2)
        for k in range(16):
            m = ch[(0, 1, 2, 1)[k % 4]] + 12 + (12 if k in (6, 14) else 0)
            p.taruh(lead(nada(m), 0.11, 0.0), b0 + k, 0.045 if k % 4 == 0 else 0.03)
        for bt in (0, 4, 8, 12):
            p.taruh(kick(rng), b0 + bt, 0.45)
        for bt in (4, 12):
            p.taruh(snare(rng), b0 + bt, 0.2)
        for st in range(16):
            p.taruh(hihat(rng, st % 4 == 2), b0 + st, 0.035 if st % 2 else 0.02)
    q = pg.Pola(136, 2)  # bos: A - Bb - A - G#, lebih cepat & gelap
    for j, r in enumerate((45, 46, 45, 44)):
        b0 = j * 8
        q.taruh(pad([nada(r + 12), nada(r + 15), nada(r + 19)], q.step * 8, 1300, 0.05), b0, 0.04)
        for k in range(8):
            q.taruh(bass(nada(r), 0.12, 900), b0 + k, 0.3 if k % 2 == 0 else 0.18)
    for bt in range(0, 32, 4):
        q.taruh(kick(rng), bt, 0.5)
    for bt in (14, 30):
        q.taruh(kick(rng), bt, 0.3)
    for bt in range(4, 32, 8):
        q.taruh(snare(rng), bt, 0.26)
    for st in range(0, 32, 2):
        q.taruh(hihat(rng), st + 1, 0.05)
    for j, m in enumerate((81, 82, 81, 80)):
        q.taruh(lead(nada(m), 0.5, 0.01), j * 8, 0.04)
    loops = {"pahlawan": p.hasil(0.5), "pahlawan_bos": q.hasil(0.52)}

    def turun(f0, f1, dur, bentuk="kotak", cepat=3.0):
        n = int(dur * SR)
        return sapuan(f0, f1, dur, bentuk)[:n] * np.exp(-_t(n) * cepat / dur)

    def desis(dur, lo, hi, cepat):
        n = int(dur * SR)
        return _filt(_noise(rng, n), lo, hi) * np.exp(-_t(n) * cepat / dur)

    def dentum(dur, f0, cepat=5.0):
        n = int(dur * SR)
        t = _t(n)
        f = f0 * (1 + 2.0 * np.exp(-t * 18))
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * cepat / dur)

    def ledak(dur, hi, f0):
        return np.tanh(1.6 * (desis(dur, 40, hi, 4.0) * 1.3 + dentum(dur, f0) * 0.9)).astype(np.float32)

    def bel(m, dur=0.3):
        return lead(nada(m), dur)

    def akor(ms, dur):
        return sum(lead(nada(m), dur) for m in ms)

    S = {}
    S["tembak"] = [_norm(turun(1500 * k, 380 * k, 0.09) + 0.25 * desis(0.09, 2500, None, 8.0), 0.28)
                   for k in (0.9, 1.0, 1.12)]
    tik = desis(0.035, 2000, 9000, 6.0)
    S["tik"] = _norm(tik, 0.22)
    S["ledak"] = [_norm(ledak(0.5, 2200 * k, 75 * k), 0.5) for k in (0.8, 1.0, 1.25)]
    S["ledak_besar"] = _norm(gabung((ledak(1.8, 1100, 42), 0), (ledak(0.6, 2600, 70), 0.25), (ledak(0.6, 2000, 60), 0.6)),
                             0.75)
    S["kena"] = _norm(gabung((turun(700, 90, 0.5, "kotak", 2.0), 0), (ledak(0.45, 1500, 55), 0)), 0.6)
    n = int(0.3 * SR)
    S["perisai"] = _norm((sapuan(220, 660, 0.3) + 0.5 * sapuan(331, 990, 0.3))[:n] * np.sin(np.pi * _t(n) / 0.3), 0.32)
    n = int(0.45 * SR)
    t = _t(n)
    ping = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * (7 + 5 * i)) for i, f in enumerate((1250, 1870, 2630, 3480)))
    S["tangkis"] = _norm(gabung((ping * (1 - np.exp(-t * 3000)), 0), (tik * 0.5, 0)), 0.38)
    S["pecah"] = _norm(gabung((desis(0.4, 1500, None, 3.0), 0), (turun(900, 150, 0.45, "sin", 2.0), 0.02)), 0.45)
    n = int(1.6 * SR)
    t = _t(n)
    S["super_isi"] = _norm(sapuan(140, 1100, 1.6, "kotak")[:n] * (0.65 + 0.35 * np.sin(2 * np.pi * 14 * t))
                           * np.minimum(1, t / 0.15), 0.28)
    n = int(0.9 * SR)
    t = _t(n)
    whoosh = _filt(_noise(rng, n), 300, 5000) * np.minimum(1, t / 0.12) * np.exp(-t * 3)
    S["super"] = _norm(gabung((whoosh, 0), (ledak(2.0, 900, 38), 0.1), (turun(1800, 200, 0.8, "sin", 2.0) * 0.5, 0)), 0.85)
    S["siap"] = _norm(gabung(*[(bel(m, 0.25), i * 0.07) for i, m in enumerate((69, 73, 76, 81))]), 0.4)
    S["gelombang"] = _norm(gabung((akor((57, 64, 69), 0.16), 0), (akor((60, 67, 72), 0.16), 0.2),
                                  (akor((64, 71, 76), 0.5), 0.4)), 0.5)
    sir = np.concatenate([np.concatenate([sapuan(480, 760, 0.25, "kotak"), sapuan(760, 480, 0.25, "kotak")])
                          for _ in range(3)])
    n = len(sir)
    S["bos"] = _norm(sir * np.minimum(1, (n - np.arange(n)) / (0.2 * SR)) + 0.6 * _osc(55, n, 10), 0.5)
    S["menang"] = _norm(gabung(*[(bel(m, 0.3), i * 0.09) for i, m in enumerate((72, 76, 79, 84))],
                               (akor((72, 76, 79, 84), 0.9), 0.36)), 0.5)
    S["kalah"] = _norm(gabung(*[(bel(m, 0.5), i * 0.28) for i, m in enumerate((69, 65, 62, 57))],
                              (ledak(1.2, 800, 40) * 0.6, 0.9)), 0.55)
    n = int(0.18 * SR)
    t = _t(n)
    S["ufo_tembak"] = _norm(sapuan(1200, 380, 0.18)[:n] * (1 + 0.3 * np.sin(2 * np.pi * 40 * t)) * np.exp(-t * 10), 0.28)
    n = int(1.2 * SR)
    t = _t(n)
    S["laser_isi"] = _norm(sapuan(250, 1400, 1.2)[:n] * np.minimum(1, t / 0.1) * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * t)),
                           0.25)
    n = int(0.65 * SR)
    t = _t(n)
    S["laser"] = _norm((_osc(110, n, 14) + 0.7 * _osc(55, n, 8) + 0.3 * _filt(_noise(rng, n), 1500, None))
                       * np.minimum(1, t / 0.02) * np.minimum(1, (0.65 - t) / 0.12), 0.5)
    S["mulai"] = _norm(gabung(*[(bel(m, 0.22), i * 0.08) for i, m in enumerate((64, 69, 72, 76))],
                              (akor((69, 76, 81), 0.6), 0.34)), 0.5)
    return loops, S


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class PahlawanEnergi(Game):
    NAME = "PAHLAWAN"
    NEEDS_FACE = True
    NEEDS_MASK = True
    HELP = ["PAHLAWAN ENERGI: telapak terbuka = tembak, kepalan = perisai di depan wajah",
            "Satukan dua telapak lalu dorong ke kamera = SUPER. Musuh yang mengenai wajah = nyawa berkurang"]

    def __init__(self, sfx=None, scores=None, sound_on=None):
        super().__init__(sfx, scores)
        self.sound_on = sound_on or (lambda: True)
        self.rng = np.random.default_rng()
        self.stage = pg.Panggung(pg.angkasa)
        self.parts = pg.Partikel(self.rng)
        self.teks = Teks()
        self.spr, self.gelembung = {}, {}
        self.bintang = []
        self.vig = None
        self.now = 0.0
        self.terakhir = {}
        self.reset(0.0)

    # ---------- suara ----------
    def enter(self, now):
        pg.musik().siapkan("pahlawan", buat_suara)
        self.reset(now)

    def leave(self):
        pg.musik().senyap()

    def play(self, name, gain=1.0, delay=0.0, jeda=0.0):
        """jeda = jarak minimal (detik) antar bunyi yang sama, supaya tidak menumpuk."""
        if not self.sound_on():
            return
        if jeda > 0:
            if self.now - self.terakhir.get(name, -9.0) < jeda:
                return
            self.terakhir[name] = self.now
        pg.musik().play(name, gain, delay)

    # ---------- status ----------
    def reset(self, now):
        self.state, self.end_t = "pilih", now
        self.n_pemain = 1
        self.pemain = [Pemain(0), Pemain(1)]
        self.musuh, self.peluru, self.bolt = [], [], []
        self.cincin, self.popups = [], []
        self.bos, self.bos_gel = None, False
        self.skor, self.nyawa = 0, NYAWA
        self.gt = 0.0  # jam permainan (berhenti saat JEDA)
        self.gel, self.sub, self.sub_t, self.kali = 0, "umum", 0.0, 1.0
        self.antre, self.spawn_t = [], 0.0
        self.meter = 0.0
        self.gabung_c, self.isi_t, self.isi_base, self.isi_s = None, None, 1.0, 1.0
        self.kejut, self.super_t = None, -9.0
        self.kebal = 0.0
        self.merah = self.goyang = self.kilat = 0.0
        self.warp = 1.0
        self.jeda = False
        self.buka_sejak, self.kepal_sejak, self.tembak_lagi, self.api_t = {}, {}, {}, {}
        self.n_hancur = self.n_bos = self.n_super = self.n_tembak = self.n_kena = 0
        self.sempurna, self.bonus = True, 0
        self.new_best = False
        self.hint = None

    def _aktif(self):
        return self.pemain[:self.n_pemain]

    def buttons(self, w, h):
        if self.state == "pilih":
            return self.center_buttons(["PAHLAWAN:1 PEMAIN", "PAHLAWAN:2 PEMAIN"], w, h, 0.64, bw=320, bh=72)
        if self.state == "kalah" and self.now - self.end_t > 1.5:
            return self.center_buttons(["PAHLAWAN:MAIN LAGI"], w, h, 0.84, bw=260, bh=60)
        return []

    def draw_ui(self, img, now, hover=None):
        for label, rect in self.buttons(img.shape[1], img.shape[0]):
            pg.tombol(img, rect, label.split(":")[-1], label == hover, warna=pg.BIRU, teks=self.teks)

    def click(self, label, now):
        name = label.split(":")[-1]
        if self.state == "pilih" and name in ("1 PEMAIN", "2 PEMAIN"):
            self.reset(now)
            self.state, self.n_pemain = "main", int(name[0])
            self.play("mulai")
            self._gelombang_baru()
        elif self.state == "kalah" and name == "MAIN LAGI":
            self.reset(now)

    # ---------- per frame ----------
    def update(self, hands, labels, now, dt, w, h):
        self.now = now
        self.w, self.h = w, h
        dt = min(max(dt, 0.0), 0.1)
        s = ui_scale(w)
        m = pg.musik()
        m.master = pg.VOLUME if self.sound_on() else 0.0
        bos = self.state == "main" and self.bos_gel and self.sub != "beres"
        lv = {"pilih": 0.3, "main": 0.1 if self.jeda else 0.45, "kalah": 0.12}[self.state]
        m.loop("pahlawan", 0.0 if bos else lv)
        m.loop("pahlawan_bos", lv * 1.1 if bos else 0.0)
        self.parts.update(dt)
        self._gerak_bintang(dt)
        self.kilat = max(0.0, self.kilat - dt * 2.2)
        self.merah = max(0.0, self.merah - dt * 1.6)
        self.goyang = max(0.0, self.goyang - dt * 2.8)
        self.cincin = [c for c in self.cincin if now - c[2] < c[3]]
        self.popups = [q for q in self.popups if now - q[3] < 1.1]
        if self.state == "main":
            self._update_main(hands, now, dt, s)

    def _update_main(self, hands, now, dt, s):
        self._baca(hands, now, dt)
        if self.jeda:
            self.hint = None
            return
        self.gt += dt
        T = self.gt
        self._perisai(T, dt, s)
        self._super(T, s)
        self._tembak(T, now)
        self._atur_gelombang(T)
        self._gerak_musuh(T, dt)
        self._gerak_peluru(dt)
        self._gerak_bolt(T, dt, s)
        self._tabrak(T, s)
        if self.state != "main":
            return
        self._update_bos(T, dt, s)
        self._update_kejut(T, s)
        self.hint = self._petunjuk()

    # ---------- pemain: wajah & tangan ----------
    def _baca(self, hands, now, dt):
        w, h = self.w, self.h
        ps = self._aktif()
        if self.face_ok:
            info = [pg.wajah_info(f) for f in self.faces if len(f) > 454]
        elif self.n_pemain == 1:  # tanpa model wajah: lindungi "inti" di tengah layar
            info = [((w / 2, h * 0.4), 0.12 * h)]
        else:
            info = [((w * 0.3, h * 0.4), 0.12 * h), ((w * 0.7, h * 0.4), 0.12 * h)]
        if self.n_pemain == 1:
            pas = {0: max(info, key=lambda q: q[1])} if info else {}
            tangan = [sorted(hands[:2], key=lambda q: palm(q)[0])]
        else:
            info = sorted(sorted(info, key=lambda q: -q[1])[:2], key=lambda q: q[0][0])
            if len(info) == 2:
                pas = {0: info[0], 1: info[1]}
            elif info:
                c = info[0][0]
                kenal = [(d(p.c, c), p.i) for p in ps if p.c is not None]
                pas = {(min(kenal)[1] if kenal else (0 if c[0] < w / 2 else 1)): info[0]}
            else:
                pas = {}
            a, b = pg.bagi_pemain(hands, self.faces if self.face_ok else [], w)
            tangan = [[a] if a is not None else [], [b] if b is not None else []]
        for p in ps:
            q = pas.get(p.i)
            if q is not None:
                c, r = q
                if p.c is None or now - p.lihat > 0.5:
                    p.c, p.r = c, r
                else:
                    k = min(1.0, dt * 22)
                    p.c = (p.c[0] + (c[0] - p.c[0]) * k, p.c[1] + (c[1] - p.c[1]) * k)
                    p.r += (r - p.r) * min(1.0, dt * 8)
                p.lihat = now
            elif p.c is not None and now - p.lihat > 0.4:
                p.c = None
            p.tangan = []
            for j, hp in enumerate(tangan[p.i]):
                u = pg.tegak(hp)
                buka = pg.terbuka(u)
                p.tangan.append(dict(p=hp, c=palm(hp), s=hsize(hp), buka=buka, kepal=not buka and pg.kepal(hp, u),
                                     key=(p.i, j)))
        # JEDA kalau tidak ada wajah sama sekali
        if all(p.c is None for p in ps):
            if not self.jeda and now - max(p.lihat for p in ps) > 0.8:
                self.jeda = True
                self.isi_t, self.gabung_c = None, None
        elif self.jeda:
            self.jeda = False
            self.kebal = max(self.kebal, self.gt + 1.0)

    def _arah(self, p, t):
        """Arah tembakan: dari wajah ke telapak. Telapak di depan wajah / tanpa wajah: arah jari."""
        c = t["c"]
        if p.c is not None:
            dx, dy = c[0] - p.c[0], c[1] - p.c[1]
            if math.hypot(dx, dy) > 0.5 * p.r:
                return _satuan(dx, dy)
        q = t["p"]
        return _satuan(q[12][0] - q[0][0], q[12][1] - q[0][1])

    def _bidik(self, c, arah):
        """Bantuan bidik: kalau ada musuh di dalam kerucut BANTU_BIDIK, arahkan ke sana (memperhitungkan geraknya)."""
        if BANTU_BIDIK <= 0:
            return arah
        w, h = self.w, self.h
        batas = math.cos(math.radians(BANTU_BIDIK))
        cand = [(e.x, e.y, e.vx, e.vy, 0.0) for e in self.musuh if e.hp > 0]
        cand += [(q.x, q.y, q.vx, q.vy, 0.08) for q in self.peluru if q.hidup]
        b = self.bos
        if b is not None and b.mati_t is None:
            cand.append(b.inti() + (0.0, 0.0, 0.05))
        best, skor = None, -9.0
        for x, y, vx, vy, pen in cand:
            if not (0 <= x <= w and 0 <= y <= h):
                continue
            dx, dy = x - c[0], y - c[1]
            L = math.hypot(dx, dy)
            if L < 1:
                continue
            cs = (dx * arah[0] + dy * arah[1]) / L
            if cs < batas:
                continue
            sk = cs - 0.25 * L / h - pen
            if sk > skor:
                skor, best = sk, (x, y, vx, vy, L)
        if best is None:
            return arah
        x, y, vx, vy, L = best
        tt = L / (KEC_BOLT * h)
        return _satuan(x + vx * tt - c[0], y + vy * tt - c[1])

    # ---------- tembak, perisai, super ----------
    def _tembak(self, T, now):
        dua = self.gabung_c is not None  # telapak sedang disatukan (SUPER): tidak menembak
        buka = set()
        for p in self._aktif():
            for t in p.tangan:
                if not t["buka"]:
                    continue
                key = t["key"]
                buka.add(key)
                t0 = self.buka_sejak.setdefault(key, T)
                if dua or T - t0 < 0.1 or T < self.tembak_lagi.get(key, 0.0):
                    continue
                self.tembak_lagi[key] = T + 1.0 / TEMBAKAN
                arah = self._bidik(t["c"], self._arah(p, t))
                c = t["c"]
                self.bolt.append(Bolt(c[0] + arah[0] * 0.4 * t["s"], c[1] + arah[1] * 0.4 * t["s"], arah))
                self.api_t[key] = now
                self.n_tembak += 1
                self.play("tembak", 0.16, jeda=0.06)
        for k in list(self.buka_sejak):
            if k not in buka:
                del self.buka_sejak[k]

    def _perisai(self, T, dt, s):
        for p in self._aktif():
            mau = any(t["kepal"] for t in p.tangan)
            if mau:
                mau = T - self.kepal_sejak.setdefault(p.i, T) >= 0.06
            else:
                self.kepal_sejak.pop(p.i, None)
            if mau and not p.rusak and p.c is not None:
                if not p.aktif:
                    self.play("perisai", 0.5)
                p.aktif = True
                p.energi -= dt / PERISAI_DETIK
                p.pakai_t = T
                if p.energi <= 0:
                    self._pecah(p, s)
            else:
                p.aktif = False
                if T - p.pakai_t > 0.6:
                    p.energi = min(1.0, p.energi + dt * 0.28)
                if p.rusak and p.energi >= 0.4:
                    p.rusak = False

    def _tangkis(self, p, at, biaya, T, s):
        p.energi -= biaya
        p.tangkis_t = T
        self.play("tangkis", 0.5, jeda=0.05)
        a = math.atan2(at[1] - p.c[1], at[0] - p.c[0])
        tp = (p.c[0] + math.cos(a) * p.R, p.c[1] + math.sin(a) * p.R)
        self.parts.ledak("kilau", tp, 5, 300 * s, 0.4, 14 * s, BIRU_MUDA)
        self.parts.ledak("titik", tp, 8, 380 * s, 0.35, 8 * s, [BIRU, (255, 255, 255)])
        if p.energi <= 0:
            self._pecah(p, s)

    def _pecah(self, p, s):
        p.energi, p.rusak, p.aktif = 0.0, True, False
        self.play("pecah", 0.6)
        for j in range(14):
            a = j / 14 * 2 * math.pi
            self.parts.ledak("kilau", (p.c[0] + math.cos(a) * p.R, p.c[1] + math.sin(a) * p.R), 1, 260 * s, 0.6, 16 * s,
                             BIRU_MUDA, arah=a, sebar=0.3)

    def _super(self, T, s):
        semua = [t for p in self._aktif() for t in p.tangan]
        dua = None
        if len(semua) == 2 and all(t["buka"] for t in semua):
            a, b = semua
            sz = (a["s"] + b["s"]) / 2
            if d(a["c"], b["c"]) < 1.7 * sz:
                dua = ((a["c"][0] + b["c"][0]) / 2, (a["c"][1] + b["c"][1]) / 2), sz
        if dua is None:
            self.gabung_c, self.isi_t = None, None
            return
        c, sz = dua
        self.gabung_c = c if self.gabung_c is None else (self.gabung_c[0] + (c[0] - self.gabung_c[0]) * 0.5,
                                                         self.gabung_c[1] + (c[1] - self.gabung_c[1]) * 0.5)
        self.isi_s = sz
        if self.meter < 1:
            return
        if self.isi_t is None:
            self.isi_t, self.isi_base = T, sz
            self.play("super_isi", 0.6)
        self.isi_base = min(self.isi_base, sz)
        lama = T - self.isi_t
        if lama >= 0.45 and (sz >= self.isi_base * SUPER_DORONG or lama >= 1.6):
            self._lepas_super(T, s)

    def _lepas_super(self, T, s):
        c = self.gabung_c
        self.meter, self.isi_t = 0.0, None
        self.n_super += 1
        self.kejut = dict(c=c, t0=T, R=0.0)
        self.super_t = T
        self.kilat, self.goyang = 1.0, 0.8
        self.play("super", 0.9)
        self.parts.ledak("kilau", c, 24, 900 * s, 0.9, 26 * s, (255, 240, 200))
        self.parts.ledak("titik", c, 40, 1100 * s, 0.9, 16 * s, [BIRU, (255, 240, 200), (255, 255, 255)])
        self.popups.append(("SUPER!", c[0], c[1] - 70 * s, self.now, EMAS, 90))
        b = self.bos
        if b is not None and b.mati_t is None and not b.masuk:
            self._lukai_bos(0.25 * b.hp0, b.inti(), T, s)

    def _isi(self, x):
        if self.meter >= 1:
            return
        self.meter = min(1.0, self.meter + x)
        if self.meter >= 1:
            self.play("siap", 0.7)
            self.popups.append(("SUPER SIAP!", self.w / 2, self.h * 0.3, self.now, EMAS, 54))

    def _update_kejut(self, T, s):
        k = self.kejut
        if k is None:
            return
        k["R"] = R = (T - k["t0"]) * 1.9 * self.h
        c = k["c"]
        for e in self.musuh:
            if e.hp > 0 and d((e.x, e.y), c) < R + e.r:
                e.hp = 0
                self._hancur(e, isi=False)
        for q in self.peluru:
            if q.hidup and d((q.x, q.y), c) < R + q.r:
                q.hidup = False
                self.parts.ledak("titik", (q.x, q.y), 6, 200 * s, 0.3, 7 * s, [PINK_PELURU, (255, 255, 255)])
        self.musuh = [e for e in self.musuh if e.hp > 0]
        self.peluru = [q for q in self.peluru if q.hidup]
        if R > 1.5 * max(self.w, self.h):
            self.kejut = None

    # ---------- gelombang ----------
    def _gelombang_baru(self):
        self.gel += 1
        n = self.gel
        self.sub, self.sub_t = "umum", self.gt
        self.sempurna, self.bonus = True, 0
        self.kali = KECEPATAN * min(2.0, 1 + 0.06 * (n - 1))
        self.bos_gel = n % BOS_SETIAP == 0
        if self.bos_gel:
            self.antre = []
            self.play("bos", 0.7)
        else:
            total = 5 + 2 * n
            ufo = 0 if n < 3 else min(3, 1 + (n - 3) // 3)
            drone = 0 if n < 2 else int(round((total - ufo) * min(0.45, 0.15 + 0.05 * n)))
            batu = 0 if n < 2 else int(round((total - ufo - drone) * 0.25))
            q = ["METEOR"] * (total - ufo - drone - batu) + ["BATU"] * batu + ["DRONE"] * drone + ["UFO"] * ufo
            self.rng.shuffle(q)
            if n == 1 or q[0] == "UFO":
                q.remove("METEOR")
                q.insert(0, "METEOR")
            self.antre = q
            self.play("gelombang", 0.7)

    def _atur_gelombang(self, T):
        if self.sub == "umum":
            if T - self.sub_t > 2.4:
                self.sub, self.sub_t = "lawan", T
                self.spawn_t = T + 0.2
                if self.bos_gel:
                    self.bos = Bos(self.w, self.h, self.gel // BOS_SETIAP, T)
        elif self.sub == "lawan":
            if self.bos_gel:
                if self.bos is None and not self.musuh:
                    self._gelombang_beres(T)
                return
            if self.antre and T >= self.spawn_t and len(self.musuh) < min(11, 4 + self.gel):
                if self.antre[0] == "UFO" and sum(e.jenis == "UFO" for e in self.musuh) >= 2:
                    self.antre.append(self.antre.pop(0))
                    self.spawn_t = T + 0.4
                else:
                    self._spawn(self.antre.pop(0), T)
                    self.spawn_t = T + max(0.55, 1.5 - 0.08 * self.gel) * self.rng.uniform(0.75, 1.25)
            if not self.antre and not self.musuh:
                self._gelombang_beres(T)
        elif self.sub == "beres" and T - self.sub_t > 2.6:
            self._gelombang_baru()

    def _gelombang_beres(self, T):
        self.sub, self.sub_t = "beres", T
        s = ui_scale(self.w)
        for q in self.peluru:
            self.parts.ledak("titik", (q.x, q.y), 6, 200 * s, 0.3, 7 * s, [PINK_PELURU])
        self.peluru = []
        if self.sempurna:
            self.bonus = 100 * self.gel
            self.skor += self.bonus
        self.play("menang", 0.7)

    def _target(self):
        ada = [p.i for p in self._aktif() if p.c is not None]
        return int(self.rng.choice(ada)) if ada else 0

    def _pos_target(self, i):
        p = self.pemain[i]
        if p.c is not None:
            return p.c
        lain = [q.c for q in self._aktif() if q.c is not None]
        return lain[0] if lain else (self.w / 2, self.h * 0.4)

    def _spawn(self, jenis, T, dari=None):
        w, h = self.w, self.h
        D = MUSUH[jenis]
        r = D["r"] * ui_scale(w)
        e = Musuh(jenis, r, D["hp"], T, self._target(), int(self.rng.integers(3)))
        e.kec = D["kec"] * h * self.kali * self.rng.uniform(0.9, 1.15)
        if jenis == "UFO":
            sisi = -1 if self.rng.random() < 0.5 else 1
            e.x = -r * 1.5 if sisi < 0 else w + r * 1.5
            e.y = e.y0 = h * self.rng.uniform(0.15, 0.3)
            e.vx = -sisi * 0.12 * w * self.kali
            e.tembak_t = T + 1.6
            self.musuh.append(e)
            return
        if dari is not None:
            x, y = dari
        elif self.rng.random() < 0.6:
            x, y = w * self.rng.uniform(0.06, 0.94), -r
        else:
            x, y = (-r if self.rng.random() < 0.5 else w + r), h * self.rng.uniform(0.04, 0.45)
        tc = self._pos_target(e.tgt)
        fr = self.pemain[e.tgt].r or 0.1 * h
        dx, dy = _satuan(tc[0] + self.rng.normal(0, 0.35) * fr - x, tc[1] + self.rng.normal(0, 0.25) * fr - y)
        e.x, e.y, e.vx, e.vy = x, y, dx * e.kec, dy * e.kec
        e.rot = self.rng.uniform(0, 360)
        e.vrot = self.rng.uniform(150, 260) * (1 if self.rng.random() < 0.5 else -1) if jenis == "DRONE" else \
            self.rng.uniform(-80, 80)
        self.musuh.append(e)

    # ---------- gerak ----------
    def _gerak_musuh(self, T, dt):
        w, h = self.w, self.h
        for e in self.musuh:
            e.rot += e.vrot * dt
            if e.jenis == "DRONE":  # memburu wajah sambil meliuk
                tc = self._pos_target(e.tgt)
                cur = math.atan2(e.vy, e.vx)
                da = (math.atan2(tc[1] - e.y, tc[0] - e.x) - cur + math.pi) % (2 * math.pi) - math.pi
                cur += max(-1.7 * dt, min(1.7 * dt, da))
                e.vx, e.vy = math.cos(cur) * e.kec, math.sin(cur) * e.kec
                wob = math.sin((T - e.t0) * 5 + e.var) * 0.08 * h
                e.x += (e.vx - math.sin(cur) * wob) * dt
                e.y += (e.vy + math.cos(cur) * wob) * dt
            elif e.jenis == "UFO":  # melayang kiri-kanan di atas, menembak wajah
                e.x += e.vx * dt
                if not e.masuk and 0.08 * w < e.x < 0.92 * w:
                    e.masuk = True
                if e.masuk and ((e.x < 0.08 * w and e.vx < 0) or (e.x > 0.92 * w and e.vx > 0)):
                    e.vx = -e.vx
                e.y = e.y0 + 0.025 * h * math.sin((T - e.t0) * 1.7 + e.var)
                if e.masuk and T >= e.tembak_t:
                    tgt = e.tgt if self.pemain[e.tgt].c is not None else self._target()
                    self._tembakkan((e.x, e.y + e.r * 0.3), self._pos_target(tgt), 1.0)
                    e.tembak_t = T + 2.3 * self.rng.uniform(0.85, 1.2) / self.kali ** 0.5
                    self.play("ufo_tembak", 0.5)
            else:
                e.x += e.vx * dt
                e.y += e.vy * dt
            if e.jenis != "UFO" and (e.y > h + 2 * e.r or e.x < -0.15 * w or e.x > 1.15 * w or e.y < -0.4 * h):
                e.hp = 0  # lolos dari layar
        self.musuh = [e for e in self.musuh if e.hp > 0]

    def _tembakkan(self, o, tc, kec, sudut=0.0):
        a = math.atan2(tc[1] - o[1], tc[0] - o[0]) + sudut
        V = KEC_PELURU * kec * self.h * self.kali ** 0.5
        self.peluru.append(Peluru(o[0], o[1], math.cos(a) * V, math.sin(a) * V, 13 * ui_scale(self.w)))

    def _gerak_peluru(self, dt):
        w, h = self.w, self.h
        for q in self.peluru:
            q.x += q.vx * dt
            q.y += q.vy * dt
            if q.x < -0.1 * w or q.x > 1.1 * w or q.y < -0.2 * h or q.y > 1.1 * h:
                q.hidup = False
        self.peluru = [q for q in self.peluru if q.hidup]

    def _gerak_bolt(self, T, dt, s):
        V = KEC_BOLT * self.h
        keep = []
        for b in self.bolt:
            x0, y0 = b.x, b.y
            b.x += b.dx * V * dt
            b.y += b.dy * V * dt
            kena = None
            for e in self.musuh:
                if e.hp > 0 and seg_point_dist((x0, y0), (b.x, b.y), (e.x, e.y)) < e.r * 0.9:
                    kena = e
                    break
            if kena is not None:
                self._lukai(kena, (b.x, b.y), T, s)
            else:
                for q in self.peluru:
                    if q.hidup and seg_point_dist((x0, y0), (b.x, b.y), (q.x, q.y)) < q.r * 1.4:
                        q.hidup = False
                        self.skor += 2
                        self._isi(0.01)
                        self.parts.ledak("titik", (q.x, q.y), 8, 260 * s, 0.35, 8 * s, [PINK_PELURU, (255, 255, 255)])
                        kena = q
                        break
            if kena is None and self.bos is not None and self.bos.mati_t is None and \
                    (self.bos.kena(b.x, b.y) or self.bos.kena((x0 + b.x) / 2, (y0 + b.y) / 2)):
                self.skor += 1
                self._isi(0.003)
                self._lukai_bos(1, (b.x, b.y), T, s)
                kena = self.bos
            if kena is not None:
                self.n_kena += 1
            elif -60 < b.x < self.w + 60 and -60 < b.y < self.h + 60:
                keep.append(b)
        self.bolt = keep
        self.musuh = [e for e in self.musuh if e.hp > 0]
        self.peluru = [q for q in self.peluru if q.hidup]

    # ---------- kena & hancur ----------
    def _lukai(self, e, at, T, s):
        e.hp -= 1
        e.kena_t = T
        self.parts.ledak("titik", at, 4, 260 * s, 0.3, 6 * s, [(255, 220, 140), (255, 255, 255)])
        if e.hp <= 0:
            self._hancur(e)
        else:
            self.play("tik", 0.3, jeda=0.05)

    def _hancur(self, e, tangkis=False, isi=True):
        D = MUSUH[e.jenis]
        poin = D["skor"] // 2 if tangkis else D["skor"]
        self.skor += poin
        self.n_hancur += 1
        if isi:
            self._isi(D["isi"] * (0.5 if tangkis else 1.0))
        self._ledakan((e.x, e.y), e.r, e.jenis)
        self.popups.append((f"+{poin}", e.x, e.y - e.r, self.now, (255, 255, 255), 26))
        self.play("ledak", 0.45, jeda=0.05)

    def _ledakan(self, c, r, jenis):
        s = ui_scale(self.w)
        sk = r / (40 * s)
        if jenis in ("METEOR", "BATU"):
            warna = [(40, 130, 255), (70, 190, 255), (180, 230, 255)]
            self.parts.ledak("konfeti", c, int(8 * sk) + 4, 380 * s * sk, 1.1, 7 * s * sk,
                             [(58, 72, 92), (80, 98, 124), (46, 56, 70)], g=160 * s, hambat=0.7)
        elif jenis == "DRONE":
            warna = [(60, 60, 255), (90, 170, 255), (255, 255, 255)]
        else:
            warna = [(255, 210, 120), (220, 130, 255), (255, 255, 255)]
        self.parts.ledak("titik", c, int(16 * sk) + 6, 480 * s * sk, 0.65, 11 * s * sk, warna)
        self.parts.ledak("kilau", c, 4, 300 * s, 0.5, 16 * s, (220, 240, 255))
        self.cincin.append([c[0], c[1], self.now, 0.4, r * 2.2, (255, 190, 110)])

    def _tabrak(self, T, s):
        """Musuh & peluru yang sampai ke wajah: ditangkis perisai, atau nyawa berkurang."""
        for p in self._aktif():
            if p.c is None:
                continue
            R = p.R
            for e in self.musuh:
                if e.hp <= 0 or e.jenis == "UFO":
                    continue
                dd = d((e.x, e.y), p.c)
                if p.aktif and dd < R + e.r * 0.35:
                    e.hp = 0
                    self._tangkis(p, (e.x, e.y), 0.16 if e.jenis == "BATU" else 0.1, T, s)
                    self._hancur(e, tangkis=True)
                elif dd < p.r * 0.7 + e.r * 0.45:
                    e.hp = 0
                    self._ledakan((e.x, e.y), e.r, e.jenis)
                    self._kena(p, (e.x, e.y), T, s)
            for q in self.peluru:
                if not q.hidup:
                    continue
                dd = d((q.x, q.y), p.c)
                if p.aktif and dd < R + q.r:
                    q.hidup = False
                    self._tangkis(p, (q.x, q.y), 0.05, T, s)
                elif dd < p.r * 0.7 + q.r:
                    q.hidup = False
                    self.parts.ledak("titik", (q.x, q.y), 10, 300 * s, 0.4, 9 * s, [PINK_PELURU, (255, 255, 255)])
                    self._kena(p, (q.x, q.y), T, s)
            if self.state != "main":
                return
        self.musuh = [e for e in self.musuh if e.hp > 0]
        self.peluru = [q for q in self.peluru if q.hidup]

    def _kena(self, p, at, T, s):
        if T < self.kebal or self.state != "main":
            return False
        self.nyawa -= 1
        self.kebal = T + 1.6
        self.sempurna = False
        self.merah, self.goyang = 1.0, 1.0
        self.play("kena", 0.8)
        self.parts.ledak("titik", at, 26, 600 * s, 0.7, 14 * s, [(60, 60, 255), (80, 160, 255), (255, 255, 255)])
        if self.nyawa <= 0:
            self._kalah(s)
        return True

    def _kalah(self, s):
        self.state, self.end_t = "kalah", self.now
        key = "pahlawan" if self.n_pemain == 1 else "pahlawan_2p"
        self.new_best = self.skor > 0 and self.scores.submit(key, self.skor)
        self.play("kalah", 0.8)
        self.bolt = []
        self.isi_t, self.gabung_c, self.kejut = None, None, None
        for p in self._aktif():
            p.aktif = False
            if p.c is not None:
                self.parts.ledak("titik", p.c, 50, 900 * s, 1.0, 16 * s, [(60, 60, 255), (80, 160, 255), (255, 255, 255)])

    # ---------- bos ----------
    def _lukai_bos(self, dmg, at, T, s):
        b = self.bos
        if b is None or b.mati_t is not None:
            return
        b.hp -= dmg
        b.kena_t = T
        self.parts.ledak("titik", at, 4, 260 * s, 0.3, 7 * s, [(255, 220, 160), (255, 255, 255)])
        self.play("tik", 0.3, jeda=0.06)
        if b.hp <= 0:
            b.hp, b.mati_t, b.laser = 0, T, None
            for e in self.musuh:
                self._ledakan((e.x, e.y), e.r, e.jenis)
            for q in self.peluru:
                self.parts.ledak("titik", (q.x, q.y), 6, 200 * s, 0.3, 7 * s, [PINK_PELURU])
            self.musuh, self.peluru = [], []
            self.play("ledak_besar", 0.7)

    def _update_bos(self, T, dt, s):
        b = self.bos
        if b is None:
            return
        w, h = self.w, self.h
        if b.mati_t is not None:  # rentetan ledakan lalu ledakan besar
            k = T - b.mati_t
            if k < 1.7 and self.rng.random() < dt * 16:
                x = b.x + self.rng.uniform(-0.4, 0.4) * b.W
                y = b.y + self.rng.uniform(-0.3, 0.3) * b.H
                self._ledakan((x, y), 40 * s, "UFO")
                self.play("ledak", 0.6, jeda=0.08)
                self.goyang = max(self.goyang, 0.35)
            if k >= 1.8:
                poin = 500 * b.lvl
                self.skor += poin
                self.n_bos += 1
                c = (b.x, b.y)
                self.parts.ledak("titik", c, 70, 1100 * s, 1.1, 18 * s, [(255, 210, 120), (120, 200, 255), (255, 255, 255)])
                self.parts.ledak("kilau", c, 26, 900 * s, 1.0, 30 * s, (200, 240, 255))
                self.parts.ledak("konfeti", c, 40, 700 * s, 1.6, 12 * s, [(80, 70, 80), (110, 95, 105), (60, 50, 170)],
                                 g=260 * s, hambat=0.5)
                self.cincin.append([c[0], c[1], self.now, 0.8, b.W * 0.9, (200, 220, 255)])
                self.popups.append((f"+{poin}", c[0], c[1], self.now, EMAS, 64))
                if self.nyawa < NYAWA:  # hadiah: satu nyawa kembali
                    self.nyawa += 1
                    self.popups.append(("+1 NYAWA", self.w / 2, self.h * 0.3, self.now, (150, 255, 150), 50))
                self.kilat, self.goyang = 1.0, 1.0
                self.play("ledak_besar", 0.9)
                self.bos = None
            return
        if b.masuk:
            b.y += (0.24 * h - b.y) * min(1.0, dt * 1.5)
            if T - b.t0 > 2.6:
                b.masuk = False
            return
        if b.laser is not None:
            self._bos_laser(b, T, dt, s)
            return
        b.fase += dt
        b.x = w / 2 + 0.24 * w * math.sin(b.fase * 0.5)
        b.y = 0.24 * h + 0.025 * h * math.sin(b.fase * 1.3)
        if T >= b.serang_t:
            self._bos_serang(b, T)

    def _bos_serang(self, b, T):
        jenis = ("kipas", "drone", "laser")[b.i % 3]
        b.i += 1
        jeda = max(2.0, 3.4 - 0.3 * (b.lvl - 1))
        if jenis == "kipas":
            n = 5 + 2 * min(3, b.lvl - 1)
            tc = self._pos_target(self._target())
            for j in range(n):
                self._tembakkan(b.meriam(0), tc, 0.85, math.radians((j - (n - 1) / 2) * 12))
            self.play("ufo_tembak", 0.8)
        elif jenis == "drone":
            for j in range(1 + min(3, b.lvl)):
                self._spawn("DRONE", T, dari=b.meriam(-1 if j % 2 == 0 else 1))
            self.play("ufo_tembak", 0.6)
        else:
            o = b.meriam(0)
            tc = self._pos_target(self._target())
            b.laser = dict(t0=T, o=o, arah=_satuan(tc[0] - o[0], tc[1] - o[1]), kena=False, tembak=False, ujung=None)
            self.play("laser_isi", 0.6)
            jeda += LAMA_ISYARAT + LAMA_LASER
        b.serang_t = T + jeda

    def _bos_laser(self, b, T, dt, s):
        """Garis peringatan dulu (bos diam), lalu sinar: geser kepala keluar dari garis, atau tahan dengan perisai."""
        L = b.laser
        k = T - L["t0"]
        if k >= LAMA_ISYARAT:
            if not L["tembak"]:
                L["tembak"] = True
                self.play("laser", 0.8)
                self.goyang = max(self.goyang, 0.45)
            o, ar = L["o"], L["arah"]
            lebar = 0.035 * self.h
            ujung = 3.0 * max(self.w, self.h)
            lewat = []
            for p in self._aktif():
                if p.c is None:
                    continue
                vx, vy = p.c[0] - o[0], p.c[1] - o[1]
                t = vx * ar[0] + vy * ar[1]
                if t <= 0:
                    continue
                jarak = abs(vx * ar[1] - vy * ar[0])
                lewat.append((p, t, jarak))
                if p.aktif and jarak < p.R + lebar:  # sinar berhenti di perisai
                    tt = t - math.sqrt(max(0.0, p.R ** 2 - min(jarak, p.R) ** 2))
                    ujung = min(ujung, tt)
            for p, t, jarak in lewat:
                if p.aktif and jarak < p.R + lebar:
                    p.energi -= dt * 0.5
                    p.tangkis_t = T
                    if self.rng.random() < dt * 25:
                        self.parts.ledak("kilau", (o[0] + ar[0] * ujung, o[1] + ar[1] * ujung), 2, 320 * s, 0.35, 14 * s,
                                         (220, 200, 255))
                    if p.energi <= 0:
                        self._pecah(p, s)
                elif jarak < lebar + p.r * 0.6 and t < ujung and not L["kena"]:
                    L["kena"] = True
                    self._kena(p, p.c, T, s)
            L["ujung"] = ujung
        if k >= LAMA_ISYARAT + LAMA_LASER:
            b.laser = None

    # ---------- petunjuk ----------
    def _petunjuk(self):
        b = self.bos
        putih = (255, 255, 255)
        if b is not None and b.laser is not None:
            return "AWAS LASER! Geser kepala keluar dari garis, atau KEPALKAN tangan", (150, 150, 255)
        if self.isi_t is not None:
            return "DORONG kedua telapak ke arah kamera!", EMAS
        if self.meter >= 1:
            return "SUPER SIAP! Satukan DUA TELAPAK lalu DORONG ke kamera", EMAS
        if not any(p.tangan for p in self._aktif()):
            return "Angkat tanganmu! TELAPAK = tembak, KEPAL = perisai", putih
        if self.n_pemain == 2 and sum(p.c is not None for p in self._aktif()) < 2:
            return "Mode 2 pemain: pemain kedua masuk ke kamera", putih
        if self.gabung_c is not None and self.gt - self.super_t > 2.5:
            return "SUPER belum penuh: hancurkan musuh dulu", putih
        if any(p.rusak for p in self._aktif()):
            return "Perisai rusak! Tunggu sampai terisi lagi", (150, 170, 255)
        if self.gel == 1 and self.n_tembak < 20:
            return "Buka TELAPAK ke arah meteor: tembakan keluar dari tanganmu", putih
        return None

    def _info_gelombang(self):
        n = self.gel
        if self.bos_gel:
            return "BOS DATANG!", "Tembak kapalnya! Awas laser: geser kepala atau KEPALKAN tangan"
        teks = {1: "Buka TELAPAK ke arah meteor untuk menembak",
                2: "Awas DRONE pemburu dan meteor besar!",
                3: "UFO menembak balik: KEPALKAN tangan = PERISAI",
                4: "Isi penuh SUPER, satukan dua telapak lalu DORONG"}.get(n, f"{5 + 2 * n} musuh, makin cepat!")
        return f"GELOMBANG {n}", teks

    # ---------- latar: bintang meluncur ----------
    def _gerak_bintang(self, dt):
        if not self.bintang:
            for _ in range(80):
                self.bintang.append([self.rng.uniform(0, 2 * math.pi), self.rng.uniform(0.02, 1.2),
                                     self.rng.uniform(0.04, 0.12), self.rng.uniform(0.4, 1.0)])
        cepat = 6.0 if (self.state == "main" and self.sub == "umum" and not self.jeda) else 1.0
        self.warp += (cepat - self.warp) * min(1.0, dt * 2.5)
        for b in self.bintang:
            b[1] += b[2] * dt * self.warp * (0.25 + b[1])
            if b[1] > 1.25:
                b[0], b[1] = self.rng.uniform(0, 2 * math.pi), self.rng.uniform(0.02, 0.15)

    def _gambar_bintang(self):
        st = self.stage
        D = math.hypot(self.w, self.h) / 2
        cx, cy = self.w / 2, self.h * 0.42
        ekor = 0.015 + 0.045 * (self.warp - 1)
        for a, r, _v, br in self.bintang:
            ca, sa = math.cos(a), math.sin(a)
            r0 = max(0.0, r - ekor * (0.4 + r))
            q = min(1.0, r * 2.5) * br
            cv2.line(st.bg, st.P((cx + ca * r0 * D, cy + sa * r0 * D)), st.P((cx + ca * r * D, cy + sa * r * D)),
                     (255 * q, 225 * q, 200 * q), 1 if self.warp < 2 else 2, A_)

    # ---------- gambar ----------
    def _spr(self, key, buat):
        v = self.spr.get(key)
        if v is None:
            if len(self.spr) > 160:
                self.spr.clear()
            v = self.spr[key] = buat()
        return v

    def _bola(self, S, warna):
        S = max(8, int(S) // 6 * 6)
        return self._spr(("bola", S, warna), lambda: buat_bola(S, warna))

    def _tempel_belakang(self, img, P8, I8, x, y, op=1.0):
        """Tempel sprite di BELAKANG badan (tertutup badan menurut masker segmentasi)."""
        st = self.stage
        if st.alpha is None:
            blit(img, P8, I8, x, y, op)
            return
        h, w = img.shape[:2]
        sh, sw = P8.shape[:2]
        x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + sw), min(h, y + sh)
        if x1 <= x0 or y1 <= y0:
            return
        k = st.k
        ax0, ay0 = min(st.w2 - 1, int(x0 * k)), min(st.h2 - 1, int(y0 * k))
        ax1, ay1 = max(ax0 + 1, min(st.w2, int(math.ceil(x1 * k)))), max(ay0 + 1, min(st.h2, int(math.ceil(y1 * k))))
        keep = cv2.resize(1 - st.alpha[ay0:ay1, ax0:ax1], (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
        k8 = cv2.cvtColor(np.clip(keep * (255 * op), 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        sp = cv2.multiply(P8[y0 - y:y1 - y, x0 - x:x1 - x], k8, scale=1 / 255)
        si = cv2.bitwise_not(cv2.multiply(cv2.bitwise_not(I8[y0 - y:y1 - y, x0 - x:x1 - x]), k8, scale=1 / 255))
        roi = img[y0:y1, x0:x1]
        cv2.multiply(roi, si, dst=roi, scale=1 / 255)
        cv2.add(roi, sp, dst=roi)

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        st = self.stage
        st.mulai(img, self.mask)
        self._gambar_bintang()
        main = self.state in ("main", "kalah")
        if main:
            self._gambar_belakang(img, now, s)
            self._cahaya(now, s)
        else:
            S = int(h * 0.7 * st.k * (1 + 0.04 * math.sin(now * 2))) // 8 * 8
            P = self._spr(("orb", S), lambda: buat_cahaya(S, BIRU, 0.6))
            pg.tambah(st.bg, P, int(w * 0.5 * st.k - S / 2), int(h * 0.42 * st.k - S / 2))
        self.parts.gambar(img, st)
        st.flash = np.array((90, 70, 40), np.float32) * self.kilat
        st.selesai(img, pendar=0.9)
        if main:
            self._gambar_depan(img, now, s)
        if self.state == "main":
            self._hud(img, now, s)
        if self.state == "pilih":
            self._layar_pilih(img, now, s)
        elif self.state == "kalah":
            self._layar_kalah(img, now, s)
        for txt, x, y, t0, col, px in self.popups:
            k = now - t0
            self.teks.draw(img, txt, x, y - 50 * s * k, int(px * s), col, "judul", glow=(80, 40, 10), center=True,
                           op=max(0.0, min(1.0, 2.5 * (1.1 - k))))
        if self.goyang > 0.02:
            a = self.goyang ** 2 * 14 * s
            dx, dy = int(round(math.sin(now * 61) * a)), int(round(math.cos(now * 47) * a))
            if dx or dy:
                M = np.float32([[1, 0, dx], [0, 1, dy]])
                img[:] = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_REPLICATE)

    def _gambar_belakang(self, img, now, s):
        """UFO dan kapal bos melayang jauh di belakang badan."""
        T = self.gt
        for e in self.musuh:
            if e.jenis == "UFO":
                W = max(8, int(e.r * 2.6) // 2 * 2)
                P8, I8 = self._spr(("ufo", W), lambda: buat_ufo(W))
                self._tempel_belakang(img, P8, I8, int(e.x - W / 2), int(e.y - P8.shape[0] * 0.6))
        b = self.bos
        if b is None:
            return
        P8, I8 = self._spr(("bos", b.W), lambda: buat_bos(b.W))
        jx = jy = 0
        op = 1.0
        if b.mati_t is not None:
            k = T - b.mati_t
            jx, jy = [int(v) for v in self.rng.normal(0, 6 * s, 2)]
            op = max(0.0, 1 - (k - 1.4) / 0.4)
        if op <= 0.01:
            return
        self._tempel_belakang(img, P8, I8, int(b.x - b.W / 2) + jx, int(b.y - b.H / 2) + jy, op)
        ci = b.inti()
        kilat = T - b.kena_t < 0.06
        S = int(b.H * 0.3) // 6 * 6 + 6
        Pc, Ic = self._bola(S * (1.2 if kilat else 1.0), (200, 200, 255) if kilat else (50, 50, 255))
        n = Pc.shape[0]
        self._tempel_belakang(img, Pc, Ic, int(ci[0] - n / 2) + jx, int(ci[1] - n / 2) + jy, op)

    def _cahaya(self, now, s):
        st = self.stage
        k = st.k
        T = self.gt
        bg, fg = st.bg, st.fg
        for e in self.musuh:
            if e.jenis == "UFO":  # lampu tepi berputar + isi tembakan (di belakang badan)
                W = e.r * 2.6
                for j in range(6):
                    a = j / 6 * 2 * math.pi + now * 3
                    if math.sin(a) > -0.3:
                        col = ((80, 220, 255), (255, 120, 220), (120, 255, 140))[j % 3]
                        cv2.circle(bg, st.P((e.x + math.cos(a) * W * 0.4, e.y + math.sin(a) * W * 0.07)),
                                   max(1, int(6 * s * k)), col, -1, A_)
                sisa = e.tembak_t - T
                if e.masuk and sisa < 0.6:
                    q = 1 - max(0.0, sisa) / 0.6
                    cv2.circle(bg, st.P((e.x, e.y + e.r * 0.35)), max(2, int(e.r * 0.6 * q * k)),
                               [v * q for v in PINK_PELURU], -1, A_)
            elif e.jenis in ("METEOR", "BATU"):  # ekor api
                ux, uy = _satuan(-e.vx, -e.vy)
                for j in range(4, -1, -1):
                    f = 1 - j / 5
                    c = st.P((e.x + ux * e.r * (0.5 + j * 0.55), e.y + uy * e.r * (0.5 + j * 0.55)))
                    cv2.circle(fg, c, max(1, int(e.r * (0.7 * f + 0.12) * k)), (25 * f, 85 * f, 190 * f), -1, A_)
            elif e.jenis == "DRONE":
                cv2.circle(fg, st.P((e.x, e.y)), max(1, int(e.r * 0.45 * k)), (30, 30, 170), -1, A_)
            if T - e.kena_t < 0.08:
                cv2.circle(bg if e.jenis == "UFO" else fg, st.P((e.x, e.y)), max(1, int(e.r * k)), (150, 150, 150), -1, A_)
        b = self.bos
        if b is not None and (b.mati_t is None or T - b.mati_t < 1.6):
            puls = 0.6 + 0.4 * math.sin(now * 4)
            col = (200, 200, 255) if T - b.kena_t < 0.07 else (40, 40, 210)
            cv2.circle(bg, st.P(b.inti()), max(2, int(b.H * 0.3 * puls * k)), [v * 0.8 for v in col], -1, A_)
            for sx in (-1, 1):
                cv2.circle(bg, st.P(b.meriam(sx)), max(2, int(b.H * 0.08 * k)), (40, 90, 200), -1, A_)
            if b.laser is not None:
                q = min(1.0, (T - b.laser["t0"]) / LAMA_ISYARAT)
                cv2.circle(bg, st.P(b.meriam(0)), max(2, int(b.H * 0.25 * q * k)), [v * q for v in (110, 60, 255)], -1,
                           A_)
        # sinar laser
        if b is not None and b.laser is not None:
            L = b.laser
            q = T - L["t0"]
            o, ar = L["o"], L["arah"]
            ujung = L["ujung"] if L["ujung"] is not None else 3.0 * max(self.w, self.h)
            ujung_pt = (o[0] + ar[0] * ujung, o[1] + ar[1] * ujung)
            if q < LAMA_ISYARAT:
                kedip = 0.5 + 0.5 * math.sin(now * 30)
                cv2.line(fg, st.P(o), st.P(ujung_pt), [v * (0.25 + 0.35 * kedip) for v in (60, 40, 255)],
                         max(1, int(4 * s * k)), A_)
            else:
                cv2.line(fg, st.P(o), st.P(ujung_pt), (110, 70, 255), max(3, int(0.09 * self.h * k)), A_)
        # tembakan pahlawan & peluru musuh
        ekor = 0.06 * self.h
        for bl in self.bolt:
            tr = min(ekor, math.hypot(bl.x - bl.x0, bl.y - bl.y0))
            cv2.line(fg, st.P((bl.x - bl.dx * tr, bl.y - bl.dy * tr)), st.P((bl.x, bl.y)), (255, 170, 50),
                     max(2, int(10 * s * k)), A_)
        for q in self.peluru:
            cv2.circle(fg, st.P((q.x, q.y)), max(2, int(q.r * 1.8 * k)), (150, 50, 200), -1, A_)
        # perisai
        for p in self._aktif():
            if p.c is None:
                continue
            kuat = 0.8 + 0.2 * math.sin(now * 9) if p.aktif else 0.0
            kuat = max(kuat, 1.0 - (T - p.tangkis_t) / 0.3)
            if kuat > 0.01:
                R2 = max(8, int(p.R * k) // 4 * 4)
                if R2 not in self.gelembung:
                    if len(self.gelembung) > 40:
                        self.gelembung.clear()
                    self.gelembung[R2] = buat_gelembung(R2)
                P = self.gelembung[R2]
                c = st.P(p.c)
                pg.tambah(fg, P, c[0] - P.shape[1] // 2, c[1] - P.shape[0] // 2, min(1.0, kuat))
        # telapak: aura energi (+ kilat saat menembak), kepalan berperisai bersinar
        for p in self._aktif():
            for t in p.tangan:
                c = st.P(t["c"])
                if t["buka"] and self.gabung_c is None:
                    api = max(0.0, 1 - (now - self.api_t.get(t["key"], -9.0)) / 0.12)
                    r = int(t["s"] * (0.5 + 0.3 * api + 0.04 * math.sin(now * 20)) * k)
                    cv2.circle(fg, c, max(2, r), [v * (0.4 + 0.45 * api) for v in BIRU], -1, A_)
                elif t["kepal"] and p.aktif:
                    cv2.circle(fg, c, max(2, int(t["s"] * 0.5 * k)), [v * 0.45 for v in BIRU], -1, A_)
        # SUPER: bola energi di antara telapak + listrik
        if self.gabung_c is not None:
            c = st.P(self.gabung_c)
            if self.isi_t is not None:
                q = min(1.0, (T - self.isi_t) / 1.6)
                R = max(3, int(self.isi_s * (0.6 + 1.0 * q) * k))
                cv2.circle(fg, c, R, (255, 210, 120), -1, A_)
                for _ in range(5):
                    a = self.rng.uniform(0, 2 * math.pi)
                    pts = [c]
                    for j in range(1, 5):
                        rr = R * (1 + 0.5 * j)
                        aa = a + self.rng.normal(0, 0.25)
                        pts.append((int(c[0] + math.cos(aa) * rr), int(c[1] + math.sin(aa) * rr)))
                    cv2.polylines(fg, [np.array(pts, np.int32)], False, (255, 235, 180), max(1, int(3 * s * k)), A_)
            else:
                cv2.circle(fg, c, max(2, int(self.isi_s * 0.5 * k)), [v * 0.3 for v in EMAS], -1, A_)
        # gelombang kejut SUPER
        if self.kejut is not None:
            cv2.circle(fg, st.P(self.kejut["c"]), max(2, int(self.kejut["R"] * k)), (255, 210, 120),
                       max(3, int(30 * s * k)), A_)
        for x, y, t0, dur, rm, col in self.cincin:
            q = (now - t0) / dur
            if 0 <= q < 1:
                cv2.circle(fg, st.P((x, y)), max(1, int(rm * (0.3 + 0.7 * q) * k)), [v * (1 - q) for v in col],
                           max(1, int(10 * s * k * (1 - q))), A_)
        # tepi merah saat kena / nyawa tinggal satu
        v = 0.6 * self.merah + (0.1 + 0.1 * math.sin(now * 6) if self.nyawa == 1 and self.state == "main" else 0.0)
        if v > 0.01:
            if self.vig is None or self.vig.shape[:2] != fg.shape[:2]:
                h2, w2 = fg.shape[:2]
                yy, xx = np.mgrid[0:h2, 0:w2].astype(np.float32)
                kk = np.sqrt(((xx - w2 / 2) / (w2 / 2)) ** 2 + ((yy - h2 / 2) / (h2 / 2)) ** 2)
                m = np.clip((kk - 0.85) / 0.55, 0, 1) ** 1.6
                self.vig = np.clip(m[..., None] * np.array((20, 20, 150), np.float32), 0, 255).astype(np.uint8)
            cv2.addWeighted(fg, 1.0, self.vig, min(1.0, v), 0, dst=fg)

    def _gambar_depan(self, img, now, s):
        T = self.gt
        h, w = img.shape[:2]
        for q in self.peluru:
            c = _ip((q.x, q.y))
            cv2.circle(img, c, int(q.r), PINK_PELURU, -1, A_)
            cv2.circle(img, c, max(1, int(q.r * 0.55)), (240, 225, 255), -1, A_)
        for e in self.musuh:
            if e.jenis in ("METEOR", "BATU"):
                S = max(8, int(e.r * 2.4) // 2 * 2)
                base = self._spr(("m", e.var, S), lambda: buat_meteor(S, e.var))
            elif e.jenis == "DRONE":
                S = max(8, int(e.r * 2.3) // 2 * 2)
                base = self._spr(("d", S), lambda: buat_drone(S))
            else:
                continue
            P8, I8 = pg.sprite_putar(base[0], base[1], e.rot)
            blit(img, P8, I8, int(e.x - S / 2), int(e.y - S / 2))
        ekor = 0.05 * self.h
        for bl in self.bolt:
            tr = min(ekor, math.hypot(bl.x - bl.x0, bl.y - bl.y0))
            cv2.line(img, _ip((bl.x - bl.dx * tr, bl.y - bl.dy * tr)), _ip((bl.x, bl.y)), (255, 250, 235),
                     max(2, int(3.5 * s)), A_)
        b = self.bos
        if b is not None and b.laser is not None:
            L = b.laser
            q = T - L["t0"]
            o, ar = L["o"], L["arah"]
            ujung = L["ujung"] if L["ujung"] is not None else 3.0 * max(w, h)
            if q < LAMA_ISYARAT:  # garis putus-putus berkedip
                if math.sin(now * 30) > -0.3:
                    step = 34 * s
                    for j in range(int(1.5 * max(w, h) / step)):
                        a0, a1 = j * step, j * step + step * 0.55
                        cv2.line(img, _ip((o[0] + ar[0] * a0, o[1] + ar[1] * a0)),
                                 _ip((o[0] + ar[0] * a1, o[1] + ar[1] * a1)), (70, 70, 255), max(2, int(3 * s)), A_)
            else:
                f = max(0.0, min(1.0, (q - LAMA_ISYARAT) / 0.06, (LAMA_ISYARAT + LAMA_LASER - q) / 0.12))
                e = _ip((o[0] + ar[0] * ujung, o[1] + ar[1] * ujung))
                cv2.line(img, _ip(o), e, (140, 90, 255), max(2, int(0.05 * h * f)), A_)
                cv2.line(img, _ip(o), e, (240, 230, 255), max(1, int(0.018 * h * f)), A_)
        # perisai & meteran energinya
        for p in self._aktif():
            if p.c is None:
                continue
            c, R = _ip(p.c), int(p.R)
            if p.aktif:
                cv2.circle(img, c, R, BIRU_MUDA, max(2, int(3 * s)), A_)
                for j in range(3):
                    a0 = now * 120 + j * 120
                    cv2.ellipse(img, c, (R + int(7 * s), R + int(7 * s)), 0, a0, a0 + 50, BIRU, max(2, int(5 * s)), A_)
            if p.aktif or p.energi < 0.999 or p.rusak:
                Rb = R + int(18 * s)
                cv2.ellipse(img, c, (Rb, Rb), 0, 60, 120, (70, 55, 50), max(3, int(7 * s)), A_)
                if p.energi > 0.01:
                    cv2.ellipse(img, c, (Rb, Rb), 0, 120 - 60 * p.energi, 120, (90, 90, 255) if p.rusak else BIRU,
                                max(3, int(7 * s)), A_)
            if T < self.kebal and int(now * 10) % 2 == 0:
                cv2.circle(img, c, int(p.r * 0.8), (80, 80, 255), max(2, int(3 * s)), A_)
        # bola energi di telapak
        for p in self._aktif():
            for t in p.tangan:
                if t["buka"] and self.gabung_c is None:
                    P8, I8 = self._bola(t["s"] * 0.9, BIRU)
                    n = P8.shape[0]
                    blit(img, P8, I8, int(t["c"][0] - n / 2), int(t["c"][1] - n / 2), 0.85)
        if self.gabung_c is not None and self.isi_t is not None:
            c = self.gabung_c
            q = min(1.0, (T - self.isi_t) / 1.6)
            P8, I8 = self._bola(self.isi_s * (1.0 + 1.6 * q), EMAS)
            n = P8.shape[0]
            blit(img, P8, I8, int(c[0] - n / 2), int(c[1] - n / 2), 0.95)
            Rr = int(n * 0.6)
            cv2.ellipse(img, _ip(c), (Rr, Rr), -90, 0, 360 * q, (255, 255, 255), max(2, int(4 * s)), A_)
            if T - self.isi_t > 0.45:
                self.teks.draw(img, "DORONG!", c[0], c[1] - Rr - 30 * s, int(40 * s), EMAS, "judul", glow=(20, 60, 120),
                               center=True)
        if self.kejut is not None:
            cv2.circle(img, _ip(self.kejut["c"]), int(self.kejut["R"]), (255, 245, 220), max(2, int(5 * s)), A_)

    # ---------- HUD ----------
    def _ikon_nyawa(self, img, c, R, penuh, now):
        pts = np.array([(c[0] + x * R, c[1] + y * R) for x, y in ((-0.85, -0.9), (0.85, -0.9), (0.85, 0.05), (0, 1.0),
                                                                  (-0.85, 0.05))], np.int32)
        if penuh:
            if self.nyawa == 1 and math.sin(now * 8) < 0:
                cv2.fillPoly(img, [pts], (80, 80, 255), A_)
            else:
                cv2.fillPoly(img, [pts], (230, 160, 50), A_)
            cv2.polylines(img, [pts], True, (255, 240, 210), max(1, int(R * 0.14)), A_)
            dalam = np.array([(c[0] + x * R * 0.45, c[1] + (y - 0.05) * R * 0.45) for x, y in
                              ((-0.85, -0.9), (0.85, -0.9), (0.85, 0.05), (0, 1.0), (-0.85, 0.05))], np.int32)
            cv2.fillPoly(img, [dalam], (255, 235, 190), A_)
        else:
            cv2.polylines(img, [pts], True, (110, 100, 100), max(1, int(R * 0.12)), A_)

    def _hud(self, img, now, s):
        h, w = img.shape[:2]
        T = self.teks
        top = self.top
        x0 = 18 * s
        pg.kotak(img, x0, top + 38 * s, x0 + 236 * s, top + 104 * s, 24 * s, NAVY, 0.72, BIRU, 2 * s)
        T.draw(img, f"GELOMBANG {self.gel}", x0 + 118 * s, top + 61 * s, int(24 * s), (255, 255, 255), center=True)
        if self.bos_gel:
            sub, col = "BOS!", (130, 130, 255)
        else:
            sub, col = f"musuh tersisa {len(self.antre) + len(self.musuh)}", BIRU_MUDA
        T.draw(img, sub, x0 + 118 * s, top + 87 * s, int(19 * s), col, center=True)
        T.draw(img, str(self.skor), w / 2, top + 54 * s, int(52 * s), (255, 255, 255), "judul", glow=(170, 100, 20),
               center=True)
        for i in range(NYAWA):
            self._ikon_nyawa(img, (w / 2 + (128 + i * 40) * s, top + 54 * s), 15 * s, i < self.nyawa, now)
        # meteran SUPER
        bw, by, bh = 320 * s, top + 92 * s, 16 * s
        xa = w / 2 - bw / 2
        penuh = self.meter >= 1
        kd = 0.5 + 0.5 * math.sin(now * 8)
        col = tuple(int(a + (b - a) * kd) for a, b in zip(EMAS, (255, 255, 255))) if penuh else BIRU
        pg.kotak(img, xa, by, xa + bw, by + bh, bh / 2, (60, 30, 15), 0.75, (190, 150, 90), max(1, int(1.5 * s)))
        if self.meter > 0.01:
            pg.kotak(img, xa, by, xa + max(bh, bw * self.meter), by + bh, bh / 2, col, 0.95)
        T.draw(img, "SUPER", xa - 46 * s, by + bh / 2, int(20 * s), col if penuh else (255, 255, 255), center=True)
        if penuh:
            T.draw(img, "SIAP!", xa + bw + 42 * s, by + bh / 2, int(24 * s), col, "judul", center=True)
        b = self.bos
        if b is not None and b.mati_t is None:  # nyawa bos: bar di bawah kapal
            bw2, by2 = b.W * 0.5, b.y + 0.6 * b.H
            xb = b.x - bw2 / 2
            pg.kotak(img, xb, by2, xb + bw2, by2 + 12 * s, 6 * s, (30, 20, 60), 0.75, (120, 110, 255), max(1, int(1.5 * s)))
            f = max(0.0, b.hp / b.hp0)
            if f > 0:
                pg.kotak(img, xb, by2, xb + max(12 * s, bw2 * f), by2 + 12 * s, 6 * s, (60, 60, 240), 0.95)
            T.draw(img, f"KAPAL INDUK LV.{b.lvl}", b.x, by2 + 28 * s, int(18 * s), (170, 170, 255), glow=(40, 20, 60),
                   center=True)
        # pengumuman gelombang
        if self.sub in ("umum", "beres") and not self.jeda:
            k = self.gt - self.sub_t
            dur = 2.4 if self.sub == "umum" else 2.6
            op = max(0.0, min(1.0, k / 0.25, (dur - k) / 0.35))
            if op > 0.01:
                if self.sub == "umum":
                    judul, sub = self._info_gelombang()
                    col = (130, 130, 255) if self.bos_gel else (255, 255, 255)
                    if self.bos_gel and op > 0.3:
                        self._garis_bahaya(img, now, s)
                else:
                    judul = "BOS DIKALAHKAN!" if self.bos_gel else f"GELOMBANG {self.gel} BERES!"
                    sub = f"TANPA TERLUKA! BONUS +{self.bonus}" if self.bonus else "Bersiap untuk gelombang berikutnya"
                    col = EMAS
                T.draw(img, judul, w / 2, h * 0.42, pg.pas(judul, int(76 * s), w * 0.8, "judul"), col, "judul",
                       glow=(90, 40, 10), center=True, op=op)
                T.draw(img, sub, w / 2, h * 0.52, pg.pas(sub, int(30 * s), w * 0.8), BIRU_MUDA, glow=(90, 40, 10),
                       center=True, op=op)
        if self.jeda:
            cv2.convertScaleAbs(img, dst=img, alpha=0.5)
            T.draw(img, "JEDA", w / 2, h * 0.42, int(80 * s), (255, 255, 255), "judul", glow=(170, 100, 20), center=True)
            T.draw(img, "Tunjukkan wajahmu ke kamera untuk lanjut", w / 2, h * 0.52, int(30 * s), BIRU_MUDA, center=True)
        elif self.hint:
            txt, col = self.hint
            T.draw(img, txt, w / 2, h * 0.84, pg.pas(txt, int(28 * s), w * 0.8), col, glow=(90, 40, 10), center=True)

    def _garis_bahaya(self, img, now, s):
        h, w = img.shape[:2]
        for yc in (h * 0.31, h * 0.61):
            y0, y1 = int(yc - 14 * s), int(yc + 14 * s)
            pg.kotak(img, 0, y0, w, y1, 1, (20, 20, 30), 0.75)
            step = int(44 * s)
            off = int(now * 90 * s) % step
            for x in range(-2 * step + off, w + step, step):
                pts = np.array([(x, y0), (x + step // 2, y0), (x + step // 2 + (y1 - y0), y1), (x + (y1 - y0), y1)],
                               np.int32)
                cv2.fillConvexPoly(img, pts, (40, 40, 230), A_)

    def _ikon_kontrol(self, img, jenis, c, R, now):
        """Ikon cara main di layar pilih. R = jari-jari lingkaran ikon."""
        putih = (255, 255, 255)
        cx, cy = c
        if jenis == "buka":  # telapak + tembakan keluar ke kanan atas
            Rh = 1.2 * R
            pg.ikon_tangan(img, (cx - 0.05 * R, cy + 0.32 * R), Rh, 0, putih, max(2, int(Rh * 0.1)), True)
            for j in range(3):
                a = math.radians(-62 + j * 24)
                r0 = R * (0.42 + 0.22 * ((now * 2 + j * 0.3) % 1))
                p0 = (cx + 0.12 * R + math.cos(a) * r0, cy - 0.12 * R + math.sin(a) * r0)
                p1 = (p0[0] + math.cos(a) * R * 0.2, p0[1] + math.sin(a) * R * 0.2)
                cv2.line(img, _ip(p0), _ip(p1), BIRU_MUDA, max(2, int(R * 0.09)), A_)
        elif jenis == "kepal":  # kepalan + perisai melengkung di atasnya
            Rh = 1.35 * R
            pg.ikon_tangan(img, (cx, cy + 0.3 * R), Rh, 0, putih, max(2, int(Rh * 0.12)), False)
            cv2.ellipse(img, _ip((cx, cy + 0.25 * R)), (int(R * 0.72), int(R * 0.72)), 0, 205, 335, BIRU_MUDA,
                        max(2, int(R * 0.1)), A_)
        else:  # dua telapak menyatu + bola SUPER
            Rh = 0.95 * R
            t = max(2, int(Rh * 0.1))
            pg.ikon_tangan(img, (cx - 0.24 * R, cy + 0.42 * R), Rh, 10, putih, t, True)
            pg.ikon_tangan(img, (cx + 0.24 * R, cy + 0.42 * R), Rh, -10, putih, t, True, cermin=True)
            cv2.circle(img, _ip((cx, cy - 0.48 * R)), max(2, int(R * (0.2 + 0.04 * math.sin(now * 6)))), EMAS, -1, A_)

    def _layar_pilih(self, img, now, s):
        h, w = img.shape[:2]
        T = self.teks
        top = self.top
        b1, b2 = self.scores.best("pahlawan"), self.scores.best("pahlawan_2p")
        rek = []
        if b1:
            rek.append(f"rekor 1 pemain: {b1}")
        if b2:
            rek.append(f"rekor 2 pemain: {b2}")
        y1 = top + (338 if rek else 304) * s
        pg.kotak(img, w * 0.2, top + 18 * s, w * 0.8, y1, 30 * s, NAVY, 0.72, BIRU, 3 * s)
        judul = "PAHLAWAN ENERGI"
        T.draw(img, judul, w / 2, top + 74 * s, pg.pas(judul, int(66 * s), w * 0.56, "judul"), (255, 255, 255), "judul",
               glow=(170, 100, 20), center=True)
        T.draw(img, "Lindungi wajahmu dari serbuan luar angkasa!", w / 2, top + 128 * s, int(28 * s), BIRU_MUDA,
               center=True)
        kontrol = [("buka", "TELAPAK", "tembak energi"), ("kepal", "KEPAL", "perisai wajah"),
                   ("super", "2 TELAPAK + DORONG", "SUPER")]
        for j, (ik, a, b) in enumerate(kontrol):
            cx, cy, R = w / 2 + (j - 1) * w * 0.19, top + 196 * s, 38 * s
            cv2.circle(img, _ip((cx, cy)), int(R), (90, 45, 25), -1, A_)
            cv2.circle(img, _ip((cx, cy)), int(R), BIRU, max(2, int(2 * s)), A_)
            self._ikon_kontrol(img, ik, (cx, cy), R, now)
            T.draw(img, a, cx, cy + R + 22 * s, pg.pas(a, int(22 * s), w * 0.18), (255, 255, 255), center=True)
            T.draw(img, b, cx, cy + R + 48 * s, int(20 * s), EMAS if ik == "super" else BIRU_MUDA, center=True)
        if rek:
            T.draw(img, "   |   ".join(rek), w / 2, top + 314 * s, int(22 * s), EMAS, center=True)
        btn = self.buttons(w, h)
        desk = ("Dua tangan, satu pahlawan", "Satu tangan per orang, nyawa bersama")
        px = min(pg.pas(t, int(21 * s), r[2] - r[0] - 4 * s) for t, (_, r) in zip(desk, btn))
        for (label, (bx0, by0, bx1, by1)), desc in zip(btn, desk):
            T.draw(img, desc, (bx0 + bx1) / 2, by1 + 24 * s, px, (255, 240, 220), glow=(120, 60, 20), center=True)

    def _layar_kalah(self, img, now, s):
        h, w = img.shape[:2]
        T = self.teks
        k = min(1.0, (now - self.end_t) / 0.8)
        cv2.convertScaleAbs(img, dst=img, alpha=1 - 0.6 * k)
        op = k
        judul = "PAHLAWAN TUMBANG"
        T.draw(img, judul, w / 2, h * 0.22, pg.pas(judul, int(64 * s), w * 0.8, "judul"), (150, 150, 255), "judul",
               glow=(40, 20, 90), center=True, op=op)
        T.draw(img, "SKOR", w / 2, h * 0.31, int(26 * s), BIRU_MUDA, center=True, op=op)
        T.draw(img, str(self.skor), w / 2, h * 0.41, int(96 * s), EMAS, "judul", glow=(20, 60, 120), center=True, op=op)
        info = (f"gelombang {self.gel}   |   {self.n_hancur} musuh hancur   |   {self.n_bos} bos   |   "
                f"SUPER {self.n_super}x")
        T.draw(img, info, w / 2, h * 0.52, pg.pas(info, int(26 * s), w * 0.85), (255, 255, 255), center=True, op=op)
        if self.n_tembak:
            akurasi = f"ketepatan tembakan {round(100 * self.n_kena / self.n_tembak)}%"
            T.draw(img, akurasi, w / 2, h * 0.58, int(22 * s), BIRU_MUDA, center=True, op=op)
        key = "pahlawan" if self.n_pemain == 1 else "pahlawan_2p"
        best = self.scores.best(key)
        rek = "REKOR BARU!" if self.new_best else (f"rekor {self.n_pemain} pemain: {best}" if best else "")
        if rek:
            T.draw(img, rek, w / 2, h * 0.67, int(34 * s), (130, 240, 130) if self.new_best else (230, 230, 230),
                   "judul" if self.new_best else "tebal", center=True, op=op)
