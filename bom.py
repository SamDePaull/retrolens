"""Retrolens - BOM (menu GAME): kumbang robot menyerbu kue piknik. Pasang bom dengan telapak tangan!

BUKA TELAPAK LEBAR : jari-jari direnggangkan lebar -> bom muncul di telapak, sumbunya langsung menyala
JAUHKAN TANGAN     : sebelum bom meledak! Telapak di dalam lingkaran merah saat meledak = TANGAN GOSONG
TUTUP TANGAN       : supaya bisa memasang bom berikutnya (paling banyak 3 bom sekaligus)
Ledakan menghancurkan kumbang dan menyulut bom lain di dekatnya (RANTAI). Banyak kumbang dalam satu rantai
ledakan = skor dikali (x2, x3, ...). Kumbang KUNING cepat & zig-zag, kumbang BAJA butuh 2 ledakan, kumbang
MERAH ikut meledak. Jangan ledakkan KUPU-KUPU. Kumbang yang sampai ke kue memakan satu potong.
Permainan selesai kalau kue habis atau tangan gosong 3 kali.
"""
import math
import random

import cv2
import numpy as np

import games
import jari
import panggung as pg
from efek import Teks, blit, to_sprite
from games import Game, draw_game_over, draw_score_lives, ui_scale

# ===================== PENGATURAN =====================
NYAWA = 3              # tangan boleh gosong sekian kali
POTONG_KUE = 6         # jumlah potong kue
SUMBU = 2.0            # detik dari bom dipasang sampai meledak
RADIUS = 0.18          # jari-jari ledakan bom (x tinggi layar)
RADIUS_KUMBANG = 0.12  # jari-jari ledakan kumbang merah (x tinggi layar)
MAKS_BOM = 3           # bom yang menyala bersamaan paling banyak
TAHAN = 0.25           # detik telapak harus terbuka lebar (dan diam) sebelum bom muncul
LEBAR_MIN = 1.3        # jarak ujung telunjuk ke ujung kelingking minimal (x ukuran tangan) = telapak "lebar"
LEBAR_BUKU = 1.55      # ...dan minimal sekian kali lebar buku jari (naikkan kalau bom muncul sendiri, turunkan kalau susah)
KECEPATAN = 1.0        # kecepatan kumbang (0.8 = santai, 1.2 = sulit)
GOSONG_KEBAL = 1.3     # detik kebal setelah tangan gosong (supaya satu rantai ledakan tidak menghabiskan nyawa)
# ======================================================

A_ = cv2.LINE_AA
d, hsize, palm = pg.d, pg.hsize, pg.palm

SIAP_DETIK = 3.6       # layar SIAP? / MULAI!
JEDA_TANPA_TANGAN = 1.5
TAHAN_JEJAK = 0.25     # tangan yang hilang sesaat tetap dianggap ada sekian detik
R_KUMBANG = 0.038      # jari-jari kumbang biasa (x tinggi layar)
KEC_DASAR = 0.10       # kecepatan kumbang biasa (x tinggi layar per detik)
BEKAS_DETIK = 6.0      # bekas gosong di layar memudar dalam sekian detik

# jenis kumbang: r = ukuran (x R_KUMBANG), kec = x KEC_DASAR, warna BGR
KUMBANG = {
    "biasa":   dict(r=1.0, hp=1, skor=10, kec=1.0, cangkang=(150, 165, 35), terang=(215, 228, 120),
                    mata=(40, 235, 255)),
    "cepat":   dict(r=0.86, hp=1, skor=15, kec=1.55, cangkang=(30, 200, 255), terang=(160, 242, 255),
                    mata=(255, 235, 90)),
    "baja":    dict(r=1.25, hp=2, skor=25, kec=0.68, cangkang=(160, 156, 152), terang=(228, 225, 222),
                    mata=(70, 70, 255)),
    "meledak": dict(r=1.0, hp=1, skor=20, kec=0.9, cangkang=(55, 55, 225), terang=(160, 160, 255),
                    mata=(255, 255, 255)),
}
GELAP = (38, 30, 36)
SAYAP_KUPU = [((205, 165, 255), (150, 90, 235)), ((255, 205, 150), (230, 140, 60)), ((150, 235, 255), (40, 180, 240))]
BARU = {2: ("Baru: KUMBANG KUNING - cepat & zig-zag", "Jangan ledakkan KUPU-KUPU!"),
        3: ("Baru: KUMBANG BAJA - butuh 2 ledakan", None),
        4: ("Baru: KUMBANG MERAH - ikut meledak!", "Pakai untuk rantai ledakan")}
EMAS = (60, 210, 255)
MERAH = (60, 60, 255)
PUTIH = (255, 255, 255)


def susunan(n):
    """(jumlah kumbang, jeda muncul, bobot jenis) untuk gelombang ke-n."""
    total = min(30, 6 + 3 * (n - 1))
    jeda = max(0.55, 1.7 - 0.14 * (n - 1))
    bobot = {"biasa": 1.0}
    if n >= 2:
        bobot["cepat"] = min(0.6, 0.25 + 0.08 * (n - 2))
    if n >= 3:
        bobot["baja"] = min(0.45, 0.2 + 0.06 * (n - 3))
    if n >= 4:
        bobot["meledak"] = min(0.4, 0.22 + 0.05 * (n - 4))
    return total, jeda, bobot


def ukur_lebar(p):
    """(rentang/ukuran tangan, rentang/lebar buku jari, semua jari lurus?) untuk telapak 'lebar'."""
    s = hsize(p)
    span = d(p[8], p[20])
    knuckle = max(d(p[5], p[17]), 0.4 * s)
    up = jari.fingers_up(p)
    lurus = all(up[1:]) and d(p[4], p[8]) > 0.75 * s and (up[0] or d(p[4], p[5]) > 0.5 * s)
    return span / s, span / knuckle, lurus


# ---------------------------------------------------------------------
# Sprite (digambar 2x lalu diperkecil supaya halus; warna di kanvas BGRA sudah premultiplied)
# ---------------------------------------------------------------------

def _ke_sprite(c4, skala=0.5):
    if skala != 1:
        c4 = cv2.resize(c4, None, fx=skala, fy=skala, interpolation=cv2.INTER_AREA)
    return to_sprite(c4[..., :3].astype(np.float32), c4[..., 3].astype(np.float32) / 255)


def _c(col):
    return tuple(int(v) for v in col) + (255,)


def _gambar_kumbang(jenis, r, kaki, retak=False):
    """Kumbang robot dilihat dari atas, kepala menghadap ke atas. kaki = 0/1 (bingkai langkah)."""
    k = KUMBANG[jenis]
    S = int(r * 2.9) // 2 * 2 + 2
    S2 = 2 * S
    c = np.zeros((S2, S2, 4), np.uint8)
    C = S2 / 2
    u = 2.0 * r
    lebar = 0.86 if jenis == "cepat" else 1.0

    def P(x, y):
        return int(round(C + x * u * lebar)), int(round(C + y * u))

    tk = max(2, int(0.13 * u))
    for i, yy in enumerate((-0.28, 0.05, 0.38)):
        ay = 0.13 if (i + kaki) % 2 == 0 else -0.13
        for sx in (-1, 1):
            a = ay if sx > 0 else -ay
            p0, p1, p2 = P(sx * 0.42, yy), P(sx * 0.8, yy - 0.12 + a), P(sx * 0.98, yy + 0.16 + a)
            cv2.line(c, p0, p1, _c(GELAP), tk, A_)
            cv2.line(c, p1, p2, _c(GELAP), max(2, int(tk * 0.75)), A_)
    for sx in (-1, 1):
        pts = np.array([P(sx * 0.1, -0.72), P(sx * 0.28, -0.98), P(sx * 0.42, -1.1)], np.int32)
        cv2.polylines(c, [pts], False, _c(GELAP), max(2, int(0.07 * u)), A_)
        cv2.circle(c, tuple(pts[-1]), max(2, int(0.09 * u)), _c(k["mata"]), -1, A_)
    cv2.ellipse(c, P(0, -0.66), (int(0.34 * u * lebar), int(0.24 * u)), 0, 0, 360, _c(GELAP), -1, A_)
    for sx in (-1, 1):
        cv2.circle(c, P(sx * 0.15, -0.74), max(2, int(0.085 * u)), _c(k["mata"]), -1, A_)
        cv2.circle(c, P(sx * 0.15 - 0.03, -0.77), max(1, int(0.03 * u)), _c(PUTIH), -1, A_)
    tepi = tuple(int(v * 0.45) for v in k["cangkang"])
    cv2.ellipse(c, P(0, 0.1), (int(0.6 * u * lebar), int(0.8 * u)), 0, 0, 360, _c(tepi), -1, A_)
    cv2.ellipse(c, P(0, 0.1), (int(0.53 * u * lebar), int(0.73 * u)), 0, 0, 360, _c(k["cangkang"]), -1, A_)
    if jenis == "cepat":  # garis-garis hitam
        for yy in (-0.15, 0.2, 0.55):
            pts = np.array([P(-0.5, yy + 0.08), P(0, yy - 0.08), P(0.5, yy + 0.08)], np.int32)
            cv2.polylines(c, [pts], False, _c(GELAP), max(2, int(0.1 * u)), A_)
    cv2.ellipse(c, P(-0.24, -0.1), (int(0.13 * u * lebar), int(0.34 * u)), -8, 0, 360, _c(k["terang"]), -1, A_)
    cv2.line(c, P(0, -0.6), P(0, 0.8), _c(tepi), max(2, int(0.06 * u)), A_)
    if jenis == "biasa":  # paku keling
        for sx in (-1, 1):
            for yy in (0.1, 0.38):
                cv2.circle(c, P(sx * 0.3, yy), max(2, int(0.055 * u)), _c(k["terang"]), -1, A_)
    elif jenis == "baja":
        for a in np.linspace(0, 2 * math.pi, 12, endpoint=False):
            cv2.circle(c, P(0.44 * math.cos(a), 0.1 + 0.62 * math.sin(a)), max(2, int(0.05 * u)), _c(tepi), -1, A_)
        cv2.ellipse(c, P(0, 0.1), (int(0.53 * u), int(0.73 * u)), 0, 0, 360, _c((90, 88, 86)), max(2, int(0.05 * u)), A_)
        if retak:
            for pts in (((0.05, -0.45), (0.2, -0.2), (0.08, 0.0), (0.3, 0.25), (0.22, 0.5)),
                        ((-0.1, 0.1), (-0.3, 0.3), (-0.2, 0.5)), ((0.2, -0.2), (0.42, -0.15))):
                cv2.polylines(c, [np.array([P(x, y) for x, y in pts], np.int32)], False, _c((25, 25, 30)),
                              max(2, int(0.06 * u)), A_)
    elif jenis == "meledak":  # tabung bom di punggung
        cv2.circle(c, P(0, 0.2), int(0.3 * u), _c(GELAP), -1, A_)
        cv2.circle(c, P(-0.08, 0.12), int(0.09 * u), _c((110, 100, 110)), -1, A_)
        cv2.line(c, P(0.12, -0.02), P(0.22, -0.16), _c((60, 170, 220)), max(2, int(0.07 * u)), A_)
        cv2.circle(c, P(0.24, -0.19), max(2, int(0.07 * u)), _c((40, 200, 255)), -1, A_)
        for sx in (-1, 1):
            cv2.circle(c, P(sx * 0.38, 0.55), max(2, int(0.06 * u)), _c(PUTIH), -1, A_)
    return _ke_sprite(c)


def _gambar_kupu(r, buka):
    """Kupu-kupu dari atas. buka = 1 (sayap terbentang) .. 0.4 (mengatup)."""
    S = int(r * 3.2) // 2 * 2 + 2
    out = []
    for warna, tepi in SAYAP_KUPU:
        S2 = 2 * S
        c = np.zeros((S2, S2, 4), np.uint8)
        C = S2 / 2
        u = 2.0 * r

        def P(x, y):
            return int(round(C + x * u)), int(round(C + y * u))

        for sx in (-1, 1):
            for (cx, cy, ax, ay, ang, col) in ((0.62, -0.32, 0.62, 0.45, -25, warna), (0.45, 0.42, 0.42, 0.34, 25, warna)):
                cv2.ellipse(c, P(sx * cx * buka, cy), (max(2, int((ax + 0.05) * u * buka)), int((ay + 0.05) * u)),
                            sx * ang, 0, 360, _c(tepi), -1, A_)
                cv2.ellipse(c, P(sx * cx * buka, cy), (max(2, int(ax * u * buka)), int(ay * u)), sx * ang, 0, 360,
                            _c(col), -1, A_)
            cv2.circle(c, P(sx * 0.7 * buka, -0.4), max(2, int(0.13 * u)), _c(PUTIH), -1, A_)
            cv2.circle(c, P(sx * 0.48 * buka, 0.45), max(2, int(0.09 * u)), _c(tepi), -1, A_)
        cv2.ellipse(c, P(0, 0.05), (max(2, int(0.1 * u)), int(0.62 * u)), 0, 0, 360, _c(GELAP), -1, A_)
        for sx in (-1, 1):
            cv2.line(c, P(sx * 0.04, -0.55), P(sx * 0.3, -1.0), _c(GELAP), max(2, int(0.05 * u)), A_)
            cv2.circle(c, P(sx * 0.3, -1.0), max(2, int(0.07 * u)), _c(GELAP), -1, A_)
        out.append(_ke_sprite(c))
    return out


def _gambar_bom(r, merah=False):
    S = int(r * 2.6) // 2 * 2 + 2
    S2 = 2 * S
    c = np.zeros((S2, S2, 4), np.uint8)
    C = S2 / 2
    u = 2.0 * r

    def P(x, y):
        return int(round(C + x * u)), int(round(C + y * u))

    badan = (60, 40, 150) if merah else (70, 42, 32)
    cv2.circle(c, P(0, 0.08), int(0.98 * u), _c((20, 14, 12)), -1, A_)
    cv2.circle(c, P(0, 0.08), int(0.9 * u), _c(badan), -1, A_)
    cv2.ellipse(c, P(-0.32, -0.22), (int(0.3 * u), int(0.2 * u)), -40, 0, 360,
                _c((110, 90, 200) if merah else (150, 112, 95)), -1, A_)
    cv2.circle(c, P(-0.42, -0.32), max(2, int(0.08 * u)), _c(PUTIH), -1, A_)
    # tutup kuningan miring di kanan atas
    a = math.radians(-50)
    cx, cy = 0.78 * math.cos(a), 0.08 + 0.78 * math.sin(a)
    box = cv2.boxPoints(((C + cx * u, C + cy * u), (0.42 * u, 0.3 * u), 40))
    cv2.fillConvexPoly(c, box.astype(np.int32), _c((40, 130, 190)), A_)
    box2 = cv2.boxPoints(((C + cx * u, C + cy * u), (0.34 * u, 0.2 * u), 40))
    cv2.fillConvexPoly(c, box2.astype(np.int32), _c((90, 200, 240)), A_)
    return _ke_sprite(c)


def _cakram(R, warna, a_dalam, a_tepi, lunak=0.25):
    """Cakram lembut (premultiplied) jari-jari R: alpha a_dalam di tengah naik ke a_tepi di pinggir."""
    S = int(2 * R + 4)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    rho = np.hypot(xx - S / 2, yy - S / 2) / R
    t = np.clip((rho - (1 - lunak)) / lunak, 0, 1)
    A = (a_dalam + (a_tepi - a_dalam) * t * t) * np.clip((1.0 - rho) * R / 1.5, 0, 1)
    P = np.array(warna, np.float32) * A[..., None]
    return to_sprite(P, A)


def _kilau(R):
    """Cahaya ledakan (ditambahkan / additive): kuning-oranye, memudar ke tepi."""
    S = int(2 * R + 4)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    rho = np.hypot(xx - S / 2, yy - S / 2) / R
    a = np.clip(1 - rho, 0, 1) ** 2
    P = np.stack([a * 60, a * 170, a * 255], axis=-1)
    return np.clip(P, 0, 255).astype(np.uint8)


def _asap(R, warna=(150, 150, 150)):
    S = int(2 * R + 4)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    rho = np.hypot(xx - S / 2, yy - S / 2) / R
    A = np.clip(1 - rho, 0, 1) ** 1.6 * 0.85
    P = np.array(warna, np.float32) * A[..., None]
    return to_sprite(P, A)


def _gosong(R, seed):
    """Bekas gosong tidak beraturan."""
    rng = np.random.default_rng(seed)
    S = int(2 * R + 4)
    m = np.zeros((S, S), np.float32)
    for _ in range(9):
        a, rr = rng.uniform(0, 2 * math.pi), rng.uniform(0, 0.45 * R)
        cv2.circle(m, (int(S / 2 + rr * math.cos(a)), int(S / 2 + rr * math.sin(a))), int(rng.uniform(0.25, 0.5) * R),
                   1.0, -1, A_)
    for _ in range(14):  # cipratan
        a, rr = rng.uniform(0, 2 * math.pi), rng.uniform(0.55, 0.95) * R
        cv2.circle(m, (int(S / 2 + rr * math.cos(a)), int(S / 2 + rr * math.sin(a))), max(1, int(rng.uniform(0.03, 0.08) * R)),
                   0.8, -1, A_)
    A = cv2.GaussianBlur(m, (0, 0), R * 0.08) * 0.62
    P = np.array((18, 20, 26), np.float32) * A[..., None]
    return to_sprite(P, A)


def _bayangan(r):
    S = int(r * 2.6) // 2 * 2 + 2
    m = np.zeros((S, S), np.float32)
    cv2.ellipse(m, (S // 2, S // 2), (int(r * 0.75), int(r * 0.95)), 0, 0, 360, 1.0, -1, A_)
    A = cv2.GaussianBlur(m, (0, 0), r * 0.2) * 0.38
    return to_sprite(np.zeros((S, S, 3), np.float32), A)


def _gambar_alas(w, h):
    """Tikar piknik kotak-kotak (trapesium) di tengah bawah. Kembalikan (P8, I8, x0, y0)."""
    y0, y1 = int(h * 0.8), h
    ht, hb = 0.3 * h, 0.44 * h
    x0 = int(w / 2 - hb) - 2
    W2, H2 = int(2 * hb) + 4, y1 - y0
    K = 2
    c = np.zeros((H2 * K, W2 * K, 4), np.uint8)
    cx = (w / 2 - x0) * K

    def pt(u, v):  # u = -1..1 kiri-kanan, v = 0 (atas) .. 1 (bawah)
        half = (ht + (hb - ht) * v) * K
        return int(cx + u * half), int(v * H2 * K)

    cols, rows = 8, 4
    for i in range(cols):
        for j in range(rows):
            u0, u1 = -1 + 2 * i / cols, -1 + 2 * (i + 1) / cols
            v0, v1 = j / rows, (j + 1) / rows
            col = (70, 70, 215) if (i + j) % 2 == 0 else (238, 242, 248)
            poly = np.array([pt(u0, v0), pt(u1, v0), pt(u1, v1), pt(u0, v1)], np.int32)
            cv2.fillConvexPoly(c, poly, _c(col), A_)
    for i in range(cols + 1):
        u = -1 + 2 * i / cols
        cv2.line(c, pt(u, 0), pt(u, 1), _c((90, 90, 175)), 2, A_)
    edge = np.array([pt(-1, 0), pt(1, 0), pt(1, 1), pt(-1, 1)], np.int32)
    cv2.polylines(c, [edge], True, _c((50, 50, 150)), 4, A_)
    P8, I8 = _ke_sprite(c)
    return P8, I8, x0, y0


def _gambar_kue(mask, rx, ry, th, h):
    """Kue tart bulat (pink, stroberi) dilihat miring, POTONG_KUE potong; potong yang hilang (mask False) bolong.
    Kembalikan (P8, I8, ox, oy): letak titik tengah permukaan kue di dalam sprite."""
    K = 2
    pad_t = 0.06 * h
    Wf = 2 * rx * 1.34 + 6
    Hf = pad_t + ry + th + ry * 1.36 + 8
    ox, oy = Wf / 2, pad_t + ry
    c = np.zeros((int(Hf * K), int(Wf * K), 4), np.uint8)
    cx, cy, RX, RY, TH = ox * K, oy * K, rx * K, ry * K, th * K
    n = len(mask)
    step = 2 * math.pi / n

    def X(a, rad=1.0, dy=0.0):
        return cx + rad * RX * math.cos(a), cy + rad * RY * math.sin(a) + dy

    def I(p):
        return int(round(p[0])), int(round(p[1]))

    # piring
    pc = (int(cx), int(cy + TH + 0.12 * RY))
    cv2.ellipse(c, pc, (int(1.3 * RX), int(1.3 * RY)), 0, 0, 360, _c((175, 175, 180)), -1, A_)
    cv2.ellipse(c, (pc[0], pc[1] - 3), (int(1.27 * RX), int(1.25 * RY)), 0, 0, 360, _c((248, 248, 250)), -1, A_)
    cv2.ellipse(c, (pc[0], pc[1] - 2), (int(1.02 * RX), int(1.0 * RY)), 0, 0, 360, _c((228, 230, 235)), 2, A_)
    rng = random.Random(5)
    for i in range(n):  # remah kue di tempat potongan yang sudah dimakan
        if mask[i]:
            continue
        for _ in range(7):
            a = (i + rng.uniform(0.15, 0.85)) * step
            p = X(a, rng.uniform(0.4, 1.1), TH + 0.1 * RY)
            cv2.circle(c, I(p), int(rng.uniform(0.02, 0.04) * RX), _c((80, 150, 205)), -1, A_)
    spons, krim, tepi_spons = (120, 196, 240), (236, 246, 255), (55, 110, 165)
    pink_atas, pink_sisi, pink_bawah, pink_tepi = (222, 196, 255), (200, 168, 250), (170, 130, 232), (150, 105, 210)
    urut = sorted(range(n), key=lambda i: math.sin((i + 0.5) * step))
    for i in urut:
        if not mask[i]:
            continue
        a0, a1 = i * step, (i + 1) * step
        # bidang potongan yang terlihat (tetangganya sudah dimakan)
        for a, tetangga, terlihat in ((a0, (i - 1) % n, math.cos(a0) < 0.02), (a1, (i + 1) % n, math.cos(a1) > -0.02)):
            if mask[tetangga] or not terlihat:
                continue
            q = np.array([I((cx, cy)), I(X(a)), I(X(a, dy=TH)), I((cx, cy + TH))], np.int32)
            cv2.fillConvexPoly(c, q, _c(spons), A_)
            for f in (0.36, 0.7):
                cv2.line(c, I((cx, cy + TH * f)), I(X(a, dy=TH * f)), _c(krim), max(2, int(TH * 0.13)), A_)
                m = X(a, 0.55, TH * f)
                cv2.circle(c, I(m), max(2, int(TH * 0.09)), _c((70, 70, 225)), -1, A_)
            cv2.polylines(c, [q], True, _c(tepi_spons), 2, A_)
        # sisi depan (frosting)
        lo, hi = max(a0, 0.0), min(a1, math.pi)
        if hi > lo:
            arc = [X(lo + (hi - lo) * t / 12) for t in range(13)]
            band = np.array([I(p) for p in arc] + [I((p[0], p[1] + TH)) for p in reversed(arc)], np.int32)
            cv2.fillPoly(c, [band], _c(pink_sisi), A_)
            low = np.array([I((p[0], p[1] + TH * 0.78)) for p in arc] + [I((p[0], p[1] + TH)) for p in reversed(arc)],
                           np.int32)
            cv2.fillPoly(c, [low], _c(pink_bawah), A_)
            cv2.polylines(c, [np.array([I((p[0], p[1] + TH)) for p in arc], np.int32)], False, _c(pink_tepi), 2, A_)
            for t in range(2):  # garis tepi tegak antar potongan
                p = arc[0] if t == 0 else arc[-1]
                if (t == 0 and lo == a0) or (t == 1 and hi == a1):
                    cv2.line(c, I(p), I((p[0], p[1] + TH)), _c(pink_tepi), 1, A_)
        # permukaan atas
        top = [I((cx, cy))] + [I(X(a0 + (a1 - a0) * t / 12)) for t in range(13)]
        cv2.fillPoly(c, [np.array(top, np.int32)], _c(pink_atas), A_)
        cv2.polylines(c, [np.array(top, np.int32)], True, _c(pink_tepi), 1, A_)
        # krim di pinggir & stroberi di tengah potongan
        for f in (0.25, 0.75):
            p = X(a0 + (a1 - a0) * f, 0.88)
            cv2.circle(c, I(p), max(3, int(0.085 * RX)), _c((205, 210, 225)), -1, A_)
            cv2.circle(c, I((p[0], p[1] - 0.012 * RX)), max(3, int(0.072 * RX)), _c(krim), -1, A_)
        m = X((a0 + a1) / 2, 0.55)
        sx, sy = I((m[0], m[1] - 0.05 * RX))
        cv2.ellipse(c, (sx, sy), (int(0.1 * RX), int(0.12 * RX)), 0, 0, 360, _c((45, 45, 200)), -1, A_)
        cv2.ellipse(c, (sx - int(0.03 * RX), sy - int(0.03 * RX)), (int(0.03 * RX), int(0.045 * RX)), 0, 0, 360,
                    _c((150, 150, 255)), -1, A_)
        for dx in (-1, 0, 1):
            cv2.ellipse(c, (sx + int(dx * 0.05 * RX), sy - int(0.11 * RX)), (int(0.05 * RX), int(0.025 * RX)),
                        dx * 30, 0, 360, _c((60, 175, 70)), -1, A_)
    P8, I8 = _ke_sprite(c)
    return P8, I8, ox, oy


# ---------------------------------------------------------------------
# Ikon kecil: tangan, bom, ledakan (dipakai di layar petunjuk dan menu GAME)
# ---------------------------------------------------------------------

def ikon_tangan(img, c, R, buka, warna=PUTIH, tebal=None):
    """Tangan sederhana menghadap kamera. buka 0 = rapat/menekuk, 1 = terbuka lebar."""
    x, y = c
    tb = tebal or max(3, int(R * 0.2))
    pc = (int(x), int(y + 0.28 * R))
    jari_ = [(-14, 0.78), (-4, 0.86), (6, 0.8), (16, 0.64)]
    tips = []
    for i, (ang, L) in enumerate(jari_):
        a = math.radians(ang * (0.6 + 2.6 * buka) - 90)
        bx = x + (-0.27 + 0.18 * i) * R
        by = y + 0.05 * R
        L2 = L * R * (0.45 + 0.55 * buka)
        tips.append(((int(bx), int(by)), (int(bx + math.cos(a) * L2), int(by + math.sin(a) * L2))))
    ta = math.radians(-150 - 25 * buka)
    jempol = ((int(x - 0.32 * R), int(y + 0.35 * R)),
              (int(x - 0.32 * R + math.cos(ta) * 0.55 * R * (0.6 + 0.4 * buka)),
               int(y + 0.35 * R + math.sin(ta) * 0.55 * R * (0.6 + 0.4 * buka))))
    for col, extra in (((20, 20, 20), 4), (warna, 0)):
        cv2.circle(img, pc, int(0.42 * R) + extra // 2, col, -1, A_)
        for a, b in tips + [jempol]:
            cv2.line(img, a, b, col, tb + extra, A_)


def ikon_bom(img, c, r, t=0.0, percik=True):
    x, y = int(c[0]), int(c[1])
    r = max(4, int(r))
    cv2.circle(img, (x, y), r + max(1, r // 10), (20, 14, 12), -1, A_)
    cv2.circle(img, (x, y), r, (70, 42, 32), -1, A_)
    cv2.ellipse(img, (x - r // 3, y - r // 3), (max(2, r // 3), max(1, r // 5)), -40, 0, 360, (150, 112, 95), -1, A_)
    cap = (int(x + 0.62 * r), int(y - 0.62 * r))
    cv2.circle(img, cap, max(2, int(0.25 * r)), (60, 170, 220), -1, A_)
    tip = (int(x + 1.0 * r), int(y - 1.15 * r))
    cv2.line(img, cap, ((cap[0] + tip[0]) // 2 + r // 6, (cap[1] + tip[1]) // 2 - r // 8), (60, 110, 160),
             max(2, r // 7), A_)
    cv2.line(img, ((cap[0] + tip[0]) // 2 + r // 6, (cap[1] + tip[1]) // 2 - r // 8), tip, (60, 110, 160),
             max(2, r // 7), A_)
    if percik:
        for i in range(8):
            a = i * math.pi / 4 + t * 3
            L = r * (0.35 if i % 2 else 0.55) * (0.8 + 0.2 * math.sin(t * 20 + i))
            cv2.line(img, tip, (int(tip[0] + math.cos(a) * L), int(tip[1] + math.sin(a) * L)),
                     (0, 220, 255) if i % 2 else (255, 255, 255), max(1, r // 10), A_)
        cv2.circle(img, tip, max(2, r // 5), (0, 200, 255), -1, A_)


def ikon_ledak(img, c, r, warna=(0, 150, 255), dalam=(0, 240, 255)):
    x, y = c
    for rad, col in ((r, warna), (r * 0.62, dalam)):
        pts = [(x + rad * (1 if i % 2 == 0 else 0.5) * math.cos(i * math.pi / 7),
                y + rad * (1 if i % 2 == 0 else 0.5) * math.sin(i * math.pi / 7)) for i in range(14)]
        cv2.fillPoly(img, [np.array(pts, np.int32)], col, A_)


def ikon(img, c, r):
    """Ikon menu GAME: bom bersumbu menyala + kilau ledakan kecil."""
    x, y = c
    ikon_ledak(img, (int(x + 0.55 * r), int(y - 0.55 * r)), 0.42 * r)
    ikon_bom(img, (int(x - 0.1 * r), int(y + 0.15 * r)), 0.7 * r, percik=False)
    tip = (int(x - 0.1 * r + 0.7 * r), int(y + 0.15 * r - 0.8 * r))
    cv2.circle(img, tip, max(2, int(0.12 * r)), (255, 255, 255), -1, A_)


games.IKON["BOM"] = ikon


# ---------------------------------------------------------------------
# Objek permainan
# ---------------------------------------------------------------------

class Tangan:
    """Satu tangan yang diikuti antar frame (label kiri/kanan MediaPipe tidak dipakai)."""

    def __init__(self, c, s, now):
        self.c, self.s, self.t = c, s, now
        self.raw = c
        self.buka = False       # telapak lebar (sudah dihaluskan)
        self.t_buka = None      # mulai terbuka lebar (dan diam)
        self.c0 = c             # posisi saat mulai terbuka lebar
        self.t_tidak = now      # mulai tidak lebar
        self.siap = True        # boleh memasang bom (harus menutup tangan dulu setelah memasang)
        self.penuh = False      # mencoba memasang saat bom sudah MAKS_BOM
        self.t_pasang = -9.0
        self.gosong = -9.0      # waktu nyata terakhir gosong
        self.span = 0.0
        self.knuck = 0.0

    def hidup(self, now):
        return now - self.t <= TAHAN_JEJAK


class Kumbang:
    def __init__(self, jenis, x, y, tx, ty, r, kec, seed):
        self.jenis = jenis
        self.bx, self.by = x, y       # posisi di garis lurus (zig-zag ditambahkan di atasnya)
        self.x, self.y = x, y
        self.tx, self.ty = tx, ty
        self.r = r
        self.kec = kec
        self.hp = KUMBANG[jenis]["hp"] if jenis in KUMBANG else 1
        self.t = 0.0
        self.seed = seed
        self.arah = math.atan2(ty - y, tx - x)
        self.kx = self.ky = 0.0       # dorongan ledakan
        self.kilat = -9.0             # waktu kena (kilat putih)
        self.y0 = y                   # kupu-kupu: garis terbang
        self.vx = 0.0


class BomAktif:
    def __init__(self, x, y, gt):
        self.x, self.y = x, y
        self.t0 = gt
        self.t_ledak = gt + SUMBU
        self.rantai = None
        self.disulut = False


class Rantai:
    """Satu rangkaian ledakan (bom pertama + semua yang tersulut olehnya)."""

    def __init__(self, x, y, gt):
        self.x, self.y = x, y
        self.kills, self.poin, self.n_bom = 0, 0, 0
        self.t_akhir = gt
        self.slow = False


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class Bom(Game):
    NAME = "BOM"
    HELP = ["BOM: buka telapak LEBAR (jari merenggang) = pasang bom, lalu JAUHKAN tangan | tutup tangan = bom berikutnya",
            "Ledakkan kumbang robot sebelum kue habis | ledakan menyulut bom lain (RANTAI) | jangan kena kupu-kupu"]
    TOAST = "BOM: buka telapak LEBAR untuk memasang bom, lalu JAUHKAN tanganmu!"

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.T = Teks()
        self.rng = random.Random()
        self._ukuran = None
        self.spr = {}
        self.cache_putar = {}
        self.cache_kue = {}
        self.cache_op = {}
        self.antre_teks = []
        self._bunyi_t = {}
        self._now = 0.0
        self.reset(0.0)

    # ----------------------------------------------------------------- dasar
    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state, self.t0 = "siap", now
        self.gt = 0.0
        self.skor, self.nyawa, self.kills = 0, NYAWA, 0
        self.kue = [True] * POTONG_KUE
        self.musuh, self.bom, self.efek, self.partikel, self.popup, self.bekas = [], [], [], [], [], []
        self.jadwal = []        # ledakan tertunda: [gt, x, y, R, rantai, kuat]
        self.rantai = []
        self.tangan = []
        self._hilang = []       # (waktu hilang, siap) tangan yang baru saja tidak terlihat
        self.gel, self.sisa, self.next_spawn, self.next_kupu = 0, 0, 0.0, 0.0
        self.jeda_spawn, self.bobot = 1.5, {"biasa": 1.0}
        self.beres_t = None
        self.kue_utuh = True
        self.banner = None      # (judul, sub, sub2, gt mulai, lama, warna)
        self.kebal = -9.0
        self.t_ledak_akhir = -9.0
        self.slowmo = -9.0
        self.kilat = -9.0
        self.goyang = (0.0, -9.0)
        self.tanpa_tangan = now
        self.jeda = False
        self.new_best = False
        self.alasan = ""
        self.mulai_main = None
        self.gosong_n = 0

    def buttons(self, w, h):
        return self.center_buttons(["BOM:MAIN LAGI"], w, h, 0.7) if self.state == "selesai" else []

    def click(self, label, now):
        if label == "BOM:MAIN LAGI":
            self.reset(now)
            self.sfx("pilih")

    def _bunyi(self, key, jeda=0.08):
        t = self.gt if self.state == "main" else self._now
        if t - self._bunyi_t.get(key, -9.0) >= jeda or t < self._bunyi_t.get(key, -9.0):
            self._bunyi_t[key] = t
            self.sfx(key)

    # ----------------------------------------------------------------- ukuran & sprite
    def _siapkan(self, w, h):
        if self._ukuran == (w, h):
            return
        self._ukuran = (w, h)
        self.cache_putar.clear()
        self.cache_kue.clear()
        self.cache_op.clear()
        S = self.spr
        S.clear()
        r0 = R_KUMBANG * h
        for j, k in KUMBANG.items():
            r = r0 * k["r"]
            for f in (0, 1):
                S[("k", j, f, False)] = _gambar_kumbang(j, r, f)
                if j == "baja":
                    S[("k", j, f, True)] = _gambar_kumbang(j, r, f, retak=True)
            S[("bayang", j)] = _bayangan(r)
        rk = r0 * 0.95
        S["kupu"] = [_gambar_kupu(rk, b) for b in (1.0, 0.45)]
        S[("bayang", "kupu")] = _bayangan(rk * 0.8)
        self.rb = 0.034 * h
        S["bom"] = _gambar_bom(self.rb)
        S["bom_merah"] = _gambar_bom(self.rb, merah=True)
        S[("bayang", "bom")] = _bayangan(self.rb * 1.05)
        self.R = RADIUS * h
        self.R2 = RADIUS_KUMBANG * h
        S["zona"] = _cakram(self.R, (40, 40, 255), 0.12, 0.34)
        S["zona2"] = _cakram(self.R2, (40, 60, 255), 0.1, 0.3)
        S["kilau"] = _kilau(self.R * 1.1)
        S["asap"] = [_asap(max(4, int(h * f))) for f in (0.02, 0.032, 0.05, 0.075, 0.1)]
        S["jelaga"] = [_asap(max(4, int(h * f)), (40, 40, 45)) for f in (0.02, 0.032, 0.05)]
        S["gosong"] = [_gosong(self.R * 0.62, i) for i in range(3)]
        S["alas"] = _gambar_alas(w, h)
        self._siapkan_teks(w, ui_scale(w))
        # kue
        self.kc = (w / 2, h * 0.86)
        self.krx, self.kry, self.kth = 0.14 * h, 0.052 * h, 0.07 * h

    def _op(self, key, spr, op):
        """Sprite dengan opasitas dibulatkan per 0,1 (disimpan) supaya tidak menghitung ulang tiap frame."""
        q = max(1, min(10, int(round(op * 10))))
        if q == 10:
            return spr
        ck = (key, q)
        hit = self.cache_op.get(ck)
        if hit is None:
            a = q / 10
            hit = (cv2.convertScaleAbs(spr[0], alpha=a), cv2.convertScaleAbs(spr[1], alpha=a, beta=255 * (1 - a)))
            if len(self.cache_op) > 400:
                self.cache_op.clear()
            self.cache_op[ck] = hit
        return hit

    def _spec_banner(self, judul, sub, sub2, warna, w, s):
        out = [(judul, pg.pas(judul, int(70 * s), w * 0.8, "judul"), warna, "judul", 0.38)]
        if sub:
            out.append((sub, pg.pas(sub, int(30 * s), w * 0.85), PUTIH, "tebal", 0.47))
        if sub2:
            out.append((sub2, pg.pas(sub2, int(28 * s), w * 0.85), (190, 150, 255), "tebal", 0.53))
        return out

    def _siapkan_teks(self, w, s):
        """Daftar tulisan yang pasti muncul, dibuat sedikit demi sedikit saat layar SIAP (supaya tidak tersendat)."""
        q = []
        for n in range(1, 11):
            total = susunan(n)[0]
            sub, sub2 = BARU.get(n, (f"{total} kumbang datang", None))
            if n == 1:
                sub, sub2 = "Ledakkan kumbang sebelum sampai ke kue!", None
            q += self._spec_banner(f"GELOMBANG {n}", sub, sub2, PUTIH, w, s)
            q += self._spec_banner(f"GELOMBANG {n} BERES!", f"KUE UTUH! BONUS +{25 * n}", None, EMAS, w, s)
            q.append((f"GELOMBANG {n}", int(26 * s), PUTIH, "judul", 0))
        q += self._spec_banner("GELOMBANG 1 BERES!", "Bersiap, gelombang berikutnya lebih ramai", None, EMAS, w, s)
        for teks, px, warna, kind in (("+10", 28, EMAS, "tebal"), ("+15", 28, EMAS, "tebal"), ("+20", 28, EMAS, "tebal"),
                                      ("+25", 28, EMAS, "tebal"), ("RETAK!", 24, (220, 220, 230), "tebal"),
                                      ("NYAM! -1 KUE", 30, (90, 90, 255), "tebal"),
                                      ("JANGAN KUPU-KUPU! -15", 30, (190, 140, 255), "tebal"),
                                      ("TANGAN GOSONG!", 40, (80, 110, 255), "judul"),
                                      ("RANTAI LEDAKAN!", 44, EMAS, "judul"), ("JAUHKAN!", 38, (60, 60, 255), "judul"),
                                      ("JAUHKAN!", 38, (120, 200, 255), "judul"), ("1", 26, PUTIH, "judul"),
                                      ("2", 26, PUTIH, "judul"), ("1", 26, (60, 80, 255), "judul"),
                                      (f"MAKS {MAKS_BOM} BOM", 24, (200, 200, 255), "tebal"),
                                      ("TUTUP TANGAN = bom lagi", 22, (230, 230, 230), "tebal")):
            q.append((teks, int(px * s), warna, kind, 0))
        self.antre_teks = q

    def _kue_sprite(self):
        key = tuple(self.kue)
        if key not in self.cache_kue:
            self.cache_kue[key] = _gambar_kue(key, self.krx, self.kry, self.kth, self.h)
        return self.cache_kue[key]

    def _putar(self, key, deg):
        q = int(round(deg / 10.0)) % 36
        ck = (key, q)
        hit = self.cache_putar.get(ck)
        if hit is None:
            P8, I8 = self.spr[key]
            hit = pg.sprite_putar(P8, I8, q * 10.0)
            if len(self.cache_putar) > 600:
                self.cache_putar.clear()
            self.cache_putar[ck] = hit
        return hit

    # ----------------------------------------------------------------- tangan
    def _lacak(self, hands, now):
        det = []
        for p in hands:
            sp, kn, lurus = ukur_lebar(p)
            det.append((palm(p), hsize(p), sp, kn, lurus))
        pairs = []
        for i, (c, s, *_r) in enumerate(det):
            for j, t in enumerate(self.tangan):
                dd = d(c, t.c)
                if dd < 3.0 * max(s, t.s):
                    pairs.append((dd, i, j))
        pairs.sort()
        used_d, used_t, match = set(), set(), {}
        for dd, i, j in pairs:
            if i in used_d or j in used_t:
                continue
            used_d.add(i)
            used_t.add(j)
            match[i] = self.tangan[j]
        # tangan yang bergerak sangat cepat / sesaat hilang: pasangkan dengan jejak yang belum terpakai
        sisa_t = [j for j in range(len(self.tangan)) if j not in used_t and self.tangan[j].t != now]
        for i, (c, s, *_r) in enumerate(det):
            if i in match or not sisa_t:
                continue
            j = min(sisa_t, key=lambda j: d(c, self.tangan[j].c))
            sisa_t.remove(j)
            match[i] = self.tangan[j]
            match[i].c = c
        for i, (c, s, sp, kn, lurus) in enumerate(det):
            t = match.get(i)
            if t is None:
                t = Tangan(c, s, now)
                # tangan yang baru hilang < 0,7 detik lalu muncul lagi: tetap harus menutup tangan dulu
                baru = [hl for hl in self._hilang if now - hl[0] < 0.7]
                if baru:
                    hl = max(baru, key=lambda hl: hl[0])
                    t.siap = hl[1]
                    self._hilang.remove(hl)
                self.tangan.append(t)
            else:
                k = 0.65
                t.c = (t.c[0] + (c[0] - t.c[0]) * k, t.c[1] + (c[1] - t.c[1]) * k)
                t.s += (s - t.s) * 0.3
            t.raw = c
            t.t = now
            t.span = t.span * 0.4 + sp * 0.6 if t.span else sp
            t.knuck = t.knuck * 0.4 + kn * 0.6 if t.knuck else kn
            lebar = lurus and t.span > LEBAR_MIN and t.knuck > LEBAR_BUKU
            if lebar:
                if not t.buka:
                    t.buka, t.t_buka, t.c0 = True, now, t.c
                elif d(t.c, t.c0) > 0.8 * t.s:  # tangan masih bergerak: hitung ulang
                    t.t_buka, t.c0 = now, t.c
                t.t_tidak = None
            else:
                if t.t_tidak is None:
                    t.t_tidak = now
                if t.buka and now - t.t_tidak > 0.08:
                    t.buka, t.t_buka, t.penuh = False, None, False
                if not t.buka and not t.siap and now - t.t_tidak >= 0.12:
                    t.siap = True
        for t in self.tangan:
            if not t.hidup(now):
                self._hilang.append((now, t.siap))
        self._hilang = [hl for hl in self._hilang if now - hl[0] < 0.7][-4:]
        self.tangan = [t for t in self.tangan if t.hidup(now)]

    def _pasang(self, now):
        for t in self.tangan:
            if t.t != now or not t.buka or t.t_buka is None or now - t.t_buka < TAHAN:
                continue
            if not t.siap:
                continue
            aktif = [b for b in self.bom]
            if len(aktif) >= MAKS_BOM:
                t.penuh = True
                continue
            t.penuh = False
            t.siap = False
            t.t_pasang = now
            self.bom.append(BomAktif(t.c[0], t.c[1], self.gt))
            self._bunyi("taruh", 0.05)

    # ----------------------------------------------------------------- gelombang & musuh
    def _mulai_gelombang(self, n):
        self.gel = n
        total, self.jeda_spawn, self.bobot = susunan(n)
        self.sisa = total
        self.next_spawn = self.gt + 2.3
        self.next_kupu = self.gt + self.rng.uniform(5.0, 8.0)
        self.beres_t = None
        self.kue_utuh = True
        sub, sub2 = BARU.get(n, ("Ledakkan semua kumbang!" if n == 1 else f"{total} kumbang datang", None))
        if n == 1:
            sub, sub2 = "Ledakkan kumbang sebelum sampai ke kue!", None
        self.banner = (f"GELOMBANG {n}", sub, sub2, self.gt, 2.3, PUTIH)
        self._bunyi("bintang", 0.2)

    def _spawn_satu(self, jenis, sisi=None, dekat=None):
        w, h = self.w, self.h
        k = KUMBANG[jenis]
        r = R_KUMBANG * h * k["r"]
        sisi = sisi or self.rng.choices(["kiri", "kanan", "atas"], [0.36, 0.36, 0.28])[0]
        top = self.top + 0.06 * h
        if dekat is not None:
            x, y = dekat[0] + self.rng.uniform(-2.5, 2.5) * r, dekat[1] + self.rng.uniform(-2.5, 2.5) * r
        elif sisi == "kiri":
            x, y = -r * 1.5, self.rng.uniform(top, 0.7 * h)
        elif sisi == "kanan":
            x, y = w + r * 1.5, self.rng.uniform(top, 0.7 * h)
        else:
            x = self.rng.uniform(0.08 * w, 0.92 * w)
            if abs(x - w / 2) < 0.12 * w:
                x += 0.24 * w if x > w / 2 else -0.24 * w
            y = self.top - r
        tx = self.kc[0] + self.rng.uniform(-0.5, 0.5) * self.krx
        ty = self.kc[1]
        kec = KEC_DASAR * h * k["kec"] * KECEPATAN * (1 + 0.07 * (self.gel - 1))
        m = Kumbang(jenis, x, y, tx, ty, r, kec, self.rng.uniform(0, 6.28))
        self.musuh.append(m)
        return m

    def _spawn_kupu(self):
        w, h = self.w, self.h
        r = R_KUMBANG * h * 0.95
        kiri = self.rng.random() < 0.5
        m = Kumbang("kupu", -r * 2 if kiri else w + r * 2, self.rng.uniform(0.28, 0.58) * h, 0, 0, r, 0,
                    self.rng.uniform(0, 6.28))
        m.vx = (1 if kiri else -1) * 0.12 * h
        m.y0 = m.y
        m.warna = self.rng.randrange(len(SAYAP_KUPU))
        self.musuh.append(m)

    def _spawn(self):
        if self.banner is not None and self.gt - self.banner[3] < self.banner[4] * 0.85:
            return
        if self.sisa > 0 and self.gt >= self.next_spawn:
            jenis = self.rng.choices(list(self.bobot), list(self.bobot.values()))[0]
            m = self._spawn_satu(jenis)
            self.sisa -= 1
            if self.gel >= 4 and self.sisa > 0 and self.rng.random() < 0.25:  # berpasangan
                j2 = self.rng.choices(list(self.bobot), list(self.bobot.values()))[0]
                m2 = self._spawn_satu(j2, dekat=(m.bx, m.by))
                m2.bx, m2.by = m2.x, m2.y
                self.sisa -= 1
            self.next_spawn = self.gt + self.jeda_spawn * self.rng.uniform(0.7, 1.25)
        if self.gel >= 2 and self.gt >= self.next_kupu:
            if sum(1 for m in self.musuh if m.jenis == "kupu") < 2:
                self._spawn_kupu()
            self.next_kupu = self.gt + self.rng.uniform(7.0, 11.0)

    def _musuh_update(self, gdt, now):
        h, w = self.h, self.w
        kx, ky = self.kc
        keep = []
        for m in self.musuh:
            m.t += gdt
            if m.jenis == "kupu":
                m.x += m.vx * gdt
                m.y = m.y0 + 0.05 * h * math.sin(m.t * 2.2 + m.seed) + 0.015 * h * math.sin(m.t * 9)
                if -m.r * 3 <= m.x <= w + m.r * 3:
                    keep.append(m)
                continue
            dx, dy = m.tx - m.bx, m.ty - m.by
            L = math.hypot(dx, dy) or 1.0
            ux, uy = dx / L, dy / L
            v = m.kec
            m.bx += (ux * v + m.kx) * gdt
            m.by += (uy * v + m.ky) * gdt
            dec = math.exp(-5.0 * gdt)
            m.kx *= dec
            m.ky *= dec
            lat = 0.0
            if m.jenis == "cepat":
                lat = 0.055 * h * math.sin(m.t * 5.0 + m.seed) * min(1.0, L / (0.25 * h))
            elif m.jenis != "baja":
                lat = 0.008 * h * math.sin(m.t * 3.0 + m.seed)
            nx, ny = m.bx - uy * lat, m.by + ux * lat
            if gdt > 0:
                vx, vy = (nx - m.x) / gdt, (ny - m.y) / gdt
                if vx * vx + vy * vy > 1:
                    target = math.atan2(vy, vx)
                    dd = (target - m.arah + math.pi) % (2 * math.pi) - math.pi
                    m.arah += dd * min(1.0, 12 * gdt)
            m.x, m.y = nx, ny
            # sampai ke kue?
            if ((m.x - kx) / (self.krx * 1.05)) ** 2 + ((m.y - ky) / (self.kry * 2.0 + self.kth * 0.5)) ** 2 < 1:
                self._makan_kue(m, now)
                continue
            keep.append(m)
        self.musuh = keep

    def _makan_kue(self, m, now):
        n = len(self.kue)
        kx, ky = self.kc
        a = math.atan2((m.y - ky) / self.kry, (m.x - kx) / self.krx) % (2 * math.pi)
        i0 = int(a / (2 * math.pi / n)) % n
        ada = [i for i in range(n) if self.kue[i]]
        if not ada:
            return
        i = min(ada, key=lambda i: min((i - i0) % n, (i0 - i) % n))
        self.kue[i] = False
        self.kue_utuh = False
        for _ in range(14):
            ang = self.rng.uniform(math.pi * 1.05, math.pi * 1.95)
            sp = self.rng.uniform(0.15, 0.4) * self.h
            self.partikel.append(["remah", m.x, m.y, math.cos(ang) * sp, math.sin(ang) * sp, 0.0,
                                  self.rng.uniform(0.5, 0.9), self.rng.uniform(0.004, 0.009) * self.h,
                                  self.rng.choice([(120, 196, 240), (222, 196, 255), (236, 246, 255)]), 1.4 * self.h,
                                  0.5, 0.0, 0.0])
        self._popup("NYAM! -1 KUE", m.x, m.y - 0.06 * self.h, now, (90, 90, 255), 30)
        self._bunyi("lewat", 0.15)
        self.goyang = (0.006 * self.h, now)
        if not any(self.kue):
            self._selesai(now, "kue")

    # ----------------------------------------------------------------- ledakan
    def _ledak(self, x, y, R, rantai, kuat, now):
        h = self.h
        self.efek.append([x, y, R, self.gt, kuat, self.rng.randrange(1 << 20)])
        self.bekas.append([x, y, R, self.gt, self.rng.randrange(3)])
        if len(self.bekas) > 14:
            self.bekas.pop(0)
        self.goyang = (max(self.goyang[0] if now - self.goyang[1] < 0.3 else 0, 0.014 * h * kuat), now)
        self._bunyi("ledak", 0.12)
        rng = self.rng
        for _ in range(int(18 * kuat) + 4):  # bola api
            a, sp = rng.uniform(0, 2 * math.pi), rng.uniform(1.0, 3.2) * R
            self.partikel.append(["api", x, y, math.cos(a) * sp, math.sin(a) * sp, 0.0, rng.uniform(0.3, 0.6),
                                  rng.uniform(0.1, 0.2) * R, rng.choice([(0, 140, 255), (0, 200, 255), (60, 235, 255),
                                                                         (40, 90, 240)]), -0.2 * h, 4.0, 0.0, 0.0])
        for _ in range(int(10 * kuat) + 2):  # percikan
            a, sp = rng.uniform(0, 2 * math.pi), rng.uniform(2.0, 4.5) * R
            self.partikel.append(["percik", x, y, math.cos(a) * sp, math.sin(a) * sp, 0.0, rng.uniform(0.2, 0.4),
                                  0.0, rng.choice([(255, 255, 255), (120, 240, 255)]), 0.8 * h, 3.0, 0.0, 0.0])
        for _ in range(int(5 * kuat) + 2):  # asap
            a, sp = rng.uniform(0, 2 * math.pi), rng.uniform(0.2, 0.7) * R
            self.partikel.append(["asap", x + math.cos(a) * R * 0.35, y + math.sin(a) * R * 0.35, math.cos(a) * sp,
                                  math.sin(a) * sp - 0.12 * h, 0.0, rng.uniform(1.0, 1.6), rng.uniform(0.28, 0.42) * R,
                                  None, 0.0, 1.8, 0.0, 0.0])
        rantai.t_akhir = self.gt
        self.t_ledak_akhir = self.gt
        for m in list(self.musuh):
            if m not in self.musuh:
                continue
            dd = math.hypot(m.x - x, m.y - y)
            if dd >= R + m.r * 0.5:
                continue
            if m.jenis == "kupu":
                self._kupu_kena(m, now)
                continue
            m.hp -= 1
            if m.hp <= 0:
                self._kumbang_mati(m, rantai, now)
            else:  # kumbang baja retak & terdorong
                m.kilat = self.gt
                L = max(dd, 1.0)
                m.kx, m.ky = (m.x - x) / L * 0.9 * h, (m.y - y) / L * 0.9 * h
                self._popup("RETAK!", m.x, m.y - m.r * 1.6, now, (220, 220, 230), 24)
                self._bunyi("rusak", 0.1)
        for b in self.bom:  # bom lain di dalam ledakan ikut meledak
            if math.hypot(b.x - x, b.y - y) < R:
                t_new = self.gt + 0.12
                if t_new < b.t_ledak:
                    b.t_ledak, b.rantai, b.disulut = t_new, rantai, True
        if self.gt >= self.kebal and self.state == "main":
            for t in self.tangan:
                if t.hidup(now) and d(t.c, (x, y)) < R * 0.85:
                    self._tangan_gosong(t, now)
                    break
        if not rantai.slow and (rantai.kills >= 4 or rantai.n_bom >= 2) and self.state == "main":
            rantai.slow = True
            self.slowmo = now + 0.9
            self.kilat = now
            self._popup("RANTAI LEDAKAN!", rantai.x, rantai.y - R * 0.9, now, EMAS, 44, judul=True)
            self._bunyi("combo", 0.2)

    def _kumbang_mati(self, m, rantai, now):
        if m in self.musuh:
            self.musuh.remove(m)
        base = KUMBANG[m.jenis]["skor"]
        self.skor += base
        self.kills += 1
        rantai.kills += 1
        rantai.poin += base
        k = KUMBANG[m.jenis]
        for _ in range(9):  # puing logam
            a, sp = self.rng.uniform(0, 2 * math.pi), self.rng.uniform(0.25, 0.7) * self.h
            self.partikel.append(["puing", m.x, m.y, math.cos(a) * sp, math.sin(a) * sp - 0.2 * self.h, 0.0,
                                  self.rng.uniform(0.5, 0.9), self.rng.uniform(0.3, 0.55) * m.r,
                                  self.rng.choice([k["cangkang"], k["terang"], GELAP]), 1.6 * self.h, 1.0,
                                  self.rng.uniform(0, 6.28), self.rng.uniform(-14, 14)])
        self._popup(f"+{base}", m.x, m.y - m.r * 1.4, now, EMAS, 28, acak=rantai.kills > 1)
        self._bunyi("pecah", 0.09)
        if m.jenis == "meledak":
            self.jadwal.append([self.gt + 0.15, m.x, m.y, self.R2, rantai, 0.75])

    def _kupu_kena(self, m, now):
        if m in self.musuh:
            self.musuh.remove(m)
        kurang = min(15, self.skor)
        self.skor -= kurang
        warna = SAYAP_KUPU[m.warna][0]
        for _ in range(12):
            a, sp = self.rng.uniform(0, 2 * math.pi), self.rng.uniform(0.1, 0.35) * self.h
            self.partikel.append(["puing", m.x, m.y, math.cos(a) * sp, math.sin(a) * sp, 0.0, 0.9,
                                  self.rng.uniform(0.25, 0.45) * m.r, warna, 0.5 * self.h, 1.5,
                                  self.rng.uniform(0, 6.28), self.rng.uniform(-8, 8)])
        self._popup("JANGAN KUPU-KUPU! -15" if kurang else "JANGAN KUPU-KUPU!", m.x, m.y - m.r * 1.5, now,
                    (190, 140, 255), 30)
        self._bunyi("salah", 0.2)

    def _tangan_gosong(self, t, now):
        t.gosong = now
        self.kebal = self.gt + GOSONG_KEBAL
        self.nyawa -= 1
        self.gosong_n += 1
        for _ in range(14):  # asap hitam membubung dari tangan
            a = self.rng.uniform(math.pi * 1.1, math.pi * 1.9)
            sp = self.rng.uniform(0.05, 0.16) * self.h
            self.partikel.append(["jelaga", t.c[0] + self.rng.uniform(-0.7, 0.7) * t.s,
                                  t.c[1] + self.rng.uniform(-0.6, 0.4) * t.s, math.cos(a) * sp,
                                  math.sin(a) * sp - 0.1 * self.h, 0.0, self.rng.uniform(1.0, 1.8),
                                  self.rng.uniform(0.35, 0.6) * t.s, None, 0.0, 1.0, 0.0, 0.0])
        for _ in range(16):  # bara api kecil
            a = self.rng.uniform(math.pi * 1.0, math.pi * 2.0)
            sp = self.rng.uniform(0.1, 0.35) * self.h
            self.partikel.append(["bara", t.c[0] + self.rng.uniform(-0.6, 0.6) * t.s, t.c[1], math.cos(a) * sp,
                                  math.sin(a) * sp, 0.0, self.rng.uniform(0.5, 1.1), self.rng.uniform(0.003, 0.007) * self.h,
                                  self.rng.choice([(0, 140, 255), (0, 210, 255), (90, 240, 255)]), 0.3 * self.h, 1.2,
                                  0.0, 0.0])
        self._popup("TANGAN GOSONG!", t.c[0], t.c[1] - 1.6 * t.s, now, (80, 110, 255), 40, judul=True)
        self._bunyi("pedas", 0.2)
        if self.nyawa <= 0:
            self._selesai(now, "gosong")

    def _jadwal_update(self, now):
        due = [j for j in self.jadwal if self.gt >= j[0]]
        self.jadwal = [j for j in self.jadwal if self.gt < j[0]]
        for j in due:  # _ledak bisa menambah jadwal baru (kumbang merah berantai)
            self._ledak(j[1], j[2], j[3], j[4], j[5], now)

    def _bom_update(self, now):
        for b in list(self.bom):
            if b not in self.bom or self.gt < b.t_ledak:
                continue
            self.bom.remove(b)
            r = b.rantai
            if r is None:
                r = Rantai(b.x, b.y, self.gt)
                self.rantai.append(r)
            r.n_bom += 1
            self._ledak(b.x, b.y, self.R, r, 1.0, now)

    def _rantai_update(self, now):
        for r in list(self.rantai):
            pending = any(j[4] is r for j in self.jadwal) or any(b.rantai is r for b in self.bom)
            if pending or self.gt - r.t_akhir < 0.35:
                continue
            self.rantai.remove(r)
            if r.kills >= 2:
                mult = min(5, r.kills)
                bonus = r.poin * (mult - 1)
                self.skor += bonus
                self._popup(f"x{mult}!  +{bonus}", r.x, r.y - self.R * 0.55, now, (90, 255, 140), 46, judul=True)
                self._bunyi("combo", 0.15)

    def _gelombang_update(self, now):
        kumbang = any(m.jenis != "kupu" for m in self.musuh)
        tenang = not self.jadwal and not self.rantai and self.gt - self.t_ledak_akhir > 1.1
        if self.sisa == 0 and not kumbang and self.beres_t is None and tenang:
            self.beres_t = self.gt
            bonus = 25 * self.gel if self.kue_utuh else 0
            self.skor += bonus
            sub = f"KUE UTUH! BONUS +{bonus}" if bonus else "Bersiap, gelombang berikutnya lebih ramai"
            self.banner = (f"GELOMBANG {self.gel} BERES!", sub, None, self.gt, 2.4, EMAS)
            self._bunyi("benar", 0.2)
        if self.beres_t is not None and self.gt - self.beres_t > 2.6:
            self._mulai_gelombang(self.gel + 1)

    def _selesai(self, now, alasan):
        if self.state == "selesai":
            return
        self.state, self.t0, self.alasan = "selesai", now, alasan
        self.popup = []  # jangan menumpuk di atas tulisan akhir
        self.new_best = self.skor > 0 and self.scores.submit("bom", self.skor)
        self.sfx("menang" if self.new_best else "kalah")

    def _popup(self, teks, x, y, now, warna, px, judul=False, acak=False):
        if acak:  # supaya angka dari banyak kumbang tidak menumpuk persis
            x += self.rng.uniform(-0.03, 0.03) * self.w
            y += self.rng.uniform(-0.03, 0.02) * self.h
        x = min(max(x, 0.12 * self.w), 0.88 * self.w)
        # tulisan melayang naik 60*s: jangan sampai masuk ke bawah baris HUD / panel petunjuk
        s = ui_scale(self.w)
        atas = self.top + 64 * s
        if self.gel <= 2 and x - 0.3 * len(teks) * px * s < 280 * s:  # panel petunjuk di kiri atas
            atas = self.top + 142 * s
        y = min(max(y, atas + 60 * s + 0.5 * px * s), 0.95 * self.h)
        self.popup.append([teks, x, y, now, warna, px, judul])
        if len(self.popup) > 14:
            self.popup.pop(0)

    # ----------------------------------------------------------------- update
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self._now = now
        dt = min(max(dt, 0.0), 0.05)
        self._siapkan(w, h)
        if self.antre_teks:  # satu tulisan per frame
            teks, px, warna, kind, _y = self.antre_teks.pop(0)
            self.T.sprite(teks, px, warna, kind, None)
        self._lacak(hands, now)
        self.popup = [p for p in self.popup if now - p[3] < 1.2]
        if self.state == "siap":
            if now - self.t0 >= SIAP_DETIK:
                self.state = "main"
                self.mulai_main = now
                self.tanpa_tangan = now
                self._mulai_gelombang(1)
            return
        if self.state == "selesai":
            self.gt += dt
            self._efek_update(dt)
            return
        if hands:
            self.tanpa_tangan = now
        self.jeda = now - self.tanpa_tangan > JEDA_TANPA_TANGAN
        if self.jeda:
            return
        gdt = dt * (0.3 if now < self.slowmo else 1.0)
        self.gt += gdt
        self._pasang(now)
        self._bom_update(now)
        self._jadwal_update(now)
        if self.state != "main":
            return
        self._musuh_update(gdt, now)
        if self.state != "main":
            return
        self._spawn()
        self._rantai_update(now)
        self._gelombang_update(now)
        self._efek_update(gdt)

    def _efek_update(self, gdt):
        self.efek = [e for e in self.efek if self.gt - e[3] < 0.6]
        self.bekas = [b for b in self.bekas if self.gt - b[3] < BEKAS_DETIK]
        keep = []
        for p in self.partikel:
            p[5] += gdt
            if p[5] >= p[6]:
                continue
            k = math.exp(-p[10] * gdt)
            p[3] *= k
            p[4] = p[4] * k + p[9] * gdt
            p[1] += p[3] * gdt
            p[2] += p[4] * gdt
            p[11] += p[12] * gdt
            keep.append(p)
        self.partikel = keep[-500:]

    # ----------------------------------------------------------------- gambar
    def _goyang_offset(self, now):
        amp, t0 = self.goyang
        k = now - t0
        if k > 0.35 or amp <= 0:
            return 0, 0
        a = amp * (1 - k / 0.35)
        return int(self.rng.uniform(-a, a)), int(self.rng.uniform(-a, a))

    def draw(self, img, now):
        h, w = img.shape[:2]
        if self._ukuran != (w, h):
            self.w, self.h = w, h
            self._siapkan(w, h)
        s = ui_scale(w)
        ox, oy = self._goyang_offset(now)
        S = self.spr
        # tikar & kue
        P8, I8, ax, ay = S["alas"]
        blit(img, P8, I8, ax + ox, ay + oy)
        P8, I8, kx0, ky0 = self._kue_sprite()
        blit(img, P8, I8, int(self.kc[0] - kx0) + ox, int(self.kc[1] - ky0) + oy)
        # bekas gosong
        for x, y, R, t0, v in self.bekas:
            op = 0.9 * min(1.0, (BEKAS_DETIK - (self.gt - t0)) / 2.0)
            P8, I8 = self._op(("gosong", v), S["gosong"][v], op)
            blit(img, P8, I8, int(x - P8.shape[1] / 2) + ox, int(y - P8.shape[0] / 2) + oy)
        # zona bahaya
        for b in self.bom:
            sisa = max(0.0, b.t_ledak - self.gt)
            f = 1 - sisa / SUMBU
            puls = 0.5 + 0.5 * math.sin(now * (6 + 18 * f))
            P8, I8 = self._op("zona", S["zona"], min(1.0, 0.45 + 0.35 * f + 0.2 * puls))
            blit(img, P8, I8, int(b.x - P8.shape[1] / 2) + ox, int(b.y - P8.shape[0] / 2) + oy)
            col = (0, int(170 - 130 * f), 255)
            rot = now * 60
            cx, cy = int(b.x) + ox, int(b.y) + oy
            for i in range(0, 24, 2):
                a0 = rot + i * 15
                cv2.ellipse(img, (cx, cy), (int(self.R), int(self.R)), 0, a0, a0 + 10, col, max(2, int(3 * s)), A_)
        for j in self.jadwal:  # kumbang merah yang akan meledak
            P8, I8 = S["zona2"]
            blit(img, P8, I8, int(j[1] - P8.shape[1] / 2) + ox, int(j[2] - P8.shape[0] / 2) + oy, 0.8)
        # kumbang & kupu-kupu
        for m in self.musuh:
            if m.jenis == "kupu":
                P8, I8 = S[("bayang", "kupu")]
                blit(img, P8, I8, int(m.x - P8.shape[1] / 2 + 0.3 * m.r) + ox, int(m.y - P8.shape[0] / 2 + 0.9 * m.r) + oy, 0.7)
                fr = S["kupu"][int(m.t * 9) % 2][m.warna]
                blit(img, fr[0], fr[1], int(m.x - fr[0].shape[1] / 2) + ox, int(m.y - fr[0].shape[0] / 2) + oy)
                continue
            P8, I8 = S[("bayang", m.jenis)]
            blit(img, P8, I8, int(m.x - P8.shape[1] / 2 + 0.15 * m.r) + ox, int(m.y - P8.shape[0] / 2 + 0.3 * m.r) + oy)
            fr = int(m.t * (10 if m.jenis == "cepat" else 7)) % 2
            key = ("k", m.jenis, fr, m.jenis == "baja" and m.hp < KUMBANG["baja"]["hp"])
            P8, I8 = self._putar(key, -math.degrees(m.arah) - 90)
            x0, y0 = int(m.x - P8.shape[1] / 2) + ox, int(m.y - P8.shape[0] / 2) + oy
            blit(img, P8, I8, x0, y0)
            if self.gt - m.kilat < 0.12:
                cv2.circle(img, (int(m.x) + ox, int(m.y) + oy), int(m.r * 0.8), PUTIH, -1, A_)
        # bom
        for b in self.bom:
            self._gambar_bom(img, b, now, ox, oy, s)
        # ledakan
        for x, y, R, t0, kuat, seed in self.efek:
            self._gambar_ledakan(img, x + ox, y + oy, R, self.gt - t0, kuat, seed, s)
        self._gambar_partikel(img, ox, oy, s)
        # popup
        for teks, x, y, t0, warna, px, judul in self.popup:
            k = (now - t0) / 1.2
            op = min(1.0, (1 - k) / 0.3)
            self.T.draw(img, teks, x, y - 60 * s * k, int(px * s), warna, "judul" if judul else "tebal",
                        op=max(0.0, op), center=True)
        if now - self.kilat < 0.18:
            op = 0.5 * (1 - (now - self.kilat) / 0.18)
            cv2.addWeighted(img, 1 - op, np.full_like(img, 255), op, 0, dst=img)
        self._gambar_hud(img, now, s)

    def _gambar_ledakan(self, img, x, y, R, k, kuat, seed, s):
        cx, cy = int(x), int(y)
        if k < 0.45:  # cahaya (ditambahkan, jadi terasa terang)
            G = self.spr["kilau"]
            sk = 0.75 + 0.25 * kuat
            if abs(sk - 1) > 0.02:
                G = cv2.resize(G, None, fx=sk, fy=sk, interpolation=cv2.INTER_LINEAR)
            pg.tambah(img, G, int(cx - G.shape[1] / 2), int(cy - G.shape[0] / 2), (1 - k / 0.45) ** 1.5)
        if k < 0.24:  # bintang ledakan bergerigi
            if k < 0.06:
                sk = 0.45 + 0.55 * k / 0.06
            else:
                sk = 1.0 - 0.45 * (k - 0.06) / 0.18
            rng = random.Random(seed)
            n = 14
            Ro = R * 0.82 * sk * (0.7 + 0.3 * kuat)
            pts = []
            for i in range(n):
                a = i * 2 * math.pi / n + rng.uniform(-0.12, 0.12)
                rad = Ro * (rng.uniform(0.85, 1.05) if i % 2 == 0 else rng.uniform(0.48, 0.6))
                pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
            telat = k > 0.12
            luar = (30, 80, 210) if telat else (0, 130, 255)
            P = np.array(pts, np.int32)
            cv2.fillPoly(img, [P], luar, A_)
            dalam = np.array([(cx + (px - cx) * 0.66, cy + (py - cy) * 0.66) for px, py in pts], np.int32)
            cv2.fillPoly(img, [dalam], (40, 200, 255) if telat else (60, 235, 255), A_)
            cv2.circle(img, (cx, cy), int(Ro * 0.32), (210, 250, 255), -1, A_)
        if k < 0.38:  # cincin kejut
            f = k / 0.38
            cv2.circle(img, (cx, cy), int(R * (0.35 + 0.75 * f)), (235, 250, 255),
                       max(1, int(16 * s * (1 - f) * kuat)), A_)

    def _gambar_bom(self, img, b, now, ox, oy, s):
        S = self.spr
        umur = self.gt - b.t0
        sisa = max(0.0, b.t_ledak - self.gt)
        merah = sisa < 0.6 and int(now * 12) % 2 == 0
        P8, I8 = S["bom_merah" if merah else "bom"]
        sk = 1.0
        if umur < 0.2:
            sk = 0.3 + 0.85 * (umur / 0.2)
        elif umur < 0.3:
            sk = 1.15 - 0.15 * (umur - 0.2) / 0.1
        if b.disulut:
            sk *= 1.0 + 0.12 * math.sin(now * 40)
        Pb, Ib = S[("bayang", "bom")]
        blit(img, Pb, Ib, int(b.x - Pb.shape[1] / 2 + 0.2 * self.rb) + ox, int(b.y - Pb.shape[0] / 2 + 0.5 * self.rb) + oy)
        if abs(sk - 1) > 0.01:
            P8, I8 = pg.sprite_putar(P8, I8, 0.0, sk)
        x0, y0 = int(b.x - P8.shape[1] / 2) + ox, int(b.y - P8.shape[0] / 2) + oy
        blit(img, P8, I8, x0, y0)
        # sumbu memendek
        rb = self.rb * sk
        a = math.radians(-50)
        cap = (b.x + 0.85 * rb * math.cos(a), b.y + 0.08 * rb + 0.85 * rb * math.sin(a))
        f = sisa / SUMBU
        pts = [cap]
        for i in range(1, 9):
            t = i / 8 * f
            pts.append((cap[0] + rb * (0.55 * t + 0.25 * math.sin(t * 5)), cap[1] - rb * (0.75 * t + 0.1 * math.sin(t * 7))))
        P = np.array([(int(px) + ox, int(py) + oy) for px, py in pts], np.int32)
        cv2.polylines(img, [P], False, (40, 80, 120), max(2, int(0.16 * rb)), A_)
        tip = (int(pts[-1][0]) + ox, int(pts[-1][1]) + oy)
        for i in range(7):
            ang = self.rng.uniform(0, 2 * math.pi)
            L = rb * self.rng.uniform(0.2, 0.55)
            cv2.line(img, tip, (int(tip[0] + math.cos(ang) * L), int(tip[1] + math.sin(ang) * L)),
                     self.rng.choice([(0, 230, 255), (255, 255, 255), (0, 150, 255)]), max(1, int(2 * s)), A_)
        cv2.circle(img, tip, max(2, int(0.18 * rb)), (200, 250, 255), -1, A_)
        # angka hitung mundur
        n = int(math.ceil(sisa))
        if n > 0 and not b.disulut:
            self.T.draw(img, str(n), int(b.x) + ox, int(b.y - 1.9 * rb) + oy, int(26 * s),
                        (60, 80, 255) if sisa < 1 else PUTIH, "judul", center=True)

    def _gambar_partikel(self, img, ox, oy, s):
        S = self.spr
        for kind, x, y, _vx, _vy, t, umur, ukuran, warna, _g, _hb, rot, _vr in self.partikel:
            f = 1 - t / umur
            X, Y = int(x) + ox, int(y) + oy
            if kind == "api":
                cv2.circle(img, (X, Y), max(1, int(ukuran * f ** 0.7)), warna, -1, A_)
            elif kind == "percik":
                L = 0.02 * self.h * f
                a = math.atan2(_vy, _vx)
                cv2.line(img, (X, Y), (int(X - math.cos(a) * L), int(Y - math.sin(a) * L)), warna, max(1, int(2 * s)), A_)
            elif kind in ("asap", "jelaga"):
                size = ukuran * (1 + 1.6 * (t / umur))
                daftar = S["asap"] if kind == "asap" else S["jelaga"]
                i = min(range(len(daftar)), key=lambda q: abs(daftar[q][0].shape[0] / 2 - size))
                P8, I8 = self._op((kind, i), daftar[i], (0.75 if kind == "asap" else 0.9) * min(1.0, f * 1.6))
                blit(img, P8, I8, int(X - P8.shape[1] / 2), int(Y - P8.shape[0] / 2))
            elif kind == "bara":
                cv2.circle(img, (X, Y), max(1, int(ukuran * f)), warna, -1, A_)
            elif kind == "puing":
                r = ukuran * min(1.0, f * 2.5)
                ca, sa = math.cos(rot) * r, math.sin(rot) * r
                pts = np.array([(X + ca - sa * 0.5, Y + sa + ca * 0.5), (X - ca - sa * 0.5, Y - sa + ca * 0.5),
                                (X - ca + sa * 0.5, Y - sa - ca * 0.5), (X + ca + sa * 0.5, Y + sa - ca * 0.5)], np.int32)
                cv2.fillConvexPoly(img, pts, warna, A_)
            elif kind == "remah":
                cv2.circle(img, (X, Y), max(1, int(ukuran * min(1.0, f * 2))), warna, -1, A_)

    def _gambar_tangan(self, img, now, s):
        R = self.R
        for t in self.tangan:
            if not t.hidup(now):
                continue
            c = (int(t.c[0]), int(t.c[1]))
            rr = int(max(0.45 * t.s, 18 * s))
            bahaya = [b for b in self.bom if d(t.c, (b.x, b.y)) < R]
            if now - t.gosong < 1.8:  # tangan gosong: jelaga menempel di telapak
                k = (now - t.gosong) / 1.8
                P8, I8 = self.spr["gosong"][1]
                sk = max(0.2, 2.6 * t.s / max(1, P8.shape[0]))
                P2, I2 = pg.sprite_putar(P8, I8, 0, sk)
                for _ in range(2):
                    blit(img, P2, I2, int(c[0] - P2.shape[1] / 2), int(c[1] - P2.shape[0] / 2), 1 - k)
            if self.state != "main":
                continue
            if bahaya:
                sisa = min(b.t_ledak - self.gt for b in bahaya)
                puls = 0.5 + 0.5 * math.sin(now * (10 + 20 * max(0.0, 1 - sisa / SUMBU)))
                cv2.circle(img, c, rr + int(6 * s * puls), MERAH, max(3, int(4 * s)), A_)
                self.T.draw(img, "JAUHKAN!", c[0], c[1] - rr - 34 * s, int(38 * s), (60, 60, 255) if puls > 0.5
                            else (120, 200, 255), "judul", center=True)
                continue
            if t.buka and t.siap and t.t_buka is not None:
                frac = min(1.0, (now - t.t_buka) / TAHAN)
                if t.penuh:
                    self.T.draw(img, f"MAKS {MAKS_BOM} BOM", c[0], c[1] - rr - 26 * s, int(24 * s), (200, 200, 255),
                                center=True)
                else:
                    cv2.circle(img, c, rr, (40, 40, 40), max(3, int(6 * s)), A_)
                    cv2.ellipse(img, c, (rr, rr), -90, 0, 360 * frac, (0, 170, 255), max(3, int(6 * s)), A_)
            elif t.buka and not t.siap and now - t.t_pasang > 0.7:
                self.T.draw(img, "TUTUP TANGAN = bom lagi", c[0], c[1] + rr + 28 * s, int(22 * s), (230, 230, 230),
                            center=True)
                cv2.circle(img, c, rr, (150, 150, 150), max(2, int(3 * s)), A_)
            else:
                for i in range(0, 12, 2):
                    a0 = now * 90 + i * 30
                    cv2.ellipse(img, c, (rr, rr), 0, a0, a0 + 18, PUTIH, max(2, int(3 * s)), A_)

    def _gambar_hud(self, img, now, s):
        h, w = img.shape[:2]
        top = self.top
        T = self.T
        draw_score_lives(img, top, self.skor, self.nyawa, s, NYAWA)
        if self.state in ("main", "selesai") and self.gel:
            T.draw(img, f"GELOMBANG {self.gel}", 18 * s, top + 16 * s, int(26 * s), PUTIH, "judul")
        # stok bom
        aktif = len(self.bom)
        x = w - 24 * s
        for i in range(MAKS_BOM):
            cx = int(x - i * 44 * s)
            cy = int(top + 40 * s)
            if i < MAKS_BOM - aktif:
                ikon_bom(img, (cx, cy), 14 * s, percik=False)
            else:
                cv2.circle(img, (cx, cy), int(14 * s), (120, 120, 120), max(1, int(2 * s)), A_)
        T.draw(img, "BOM", int(x - (MAKS_BOM - 1) * 44 * s - 46 * s), int(top + 40 * s), int(20 * s), PUTIH, center=True)
        # petunjuk kecil di gelombang awal
        if self.state == "main" and self.gel <= 2 and not self.jeda:
            self._panel_petunjuk(img, (int(18 * s), int(top + 54 * s)), s, now)
        # pengumuman gelombang
        if self.banner is not None and self.state == "main" and not self.jeda:
            judul, sub, sub2, t0, lama, warna = self.banner
            k = self.gt - t0
            op = max(0.0, min(1.0, k / 0.25, (lama - k) / 0.35))
            if op > 0.01:
                for teks, px, col, kind, yf in self._spec_banner(judul, sub, sub2, warna, w, s):
                    T.draw(img, teks, w / 2, h * yf, px, col, kind, op=op, center=True)
        if not (self.state == "main" and self.jeda):
            self._gambar_tangan(img, now, s)
        if self.state == "siap":
            self._layar_siap(img, now, s)
        elif self.state == "main" and self.jeda:
            cv2.convertScaleAbs(img, dst=img, alpha=0.5)
            T.draw(img, "JEDA", w / 2, h * 0.4, int(80 * s), PUTIH, "judul", glow=(0, 0, 0), center=True)
            T.draw(img, "Angkat tanganmu ke depan kamera", w / 2, h * 0.5, int(34 * s), (200, 230, 255), glow=(0, 0, 0),
                   center=True)
            ikon_tangan(img, (int(w / 2), int(h * 0.64)), 60 * s, 0.5 + 0.5 * math.sin(now * 4))
        elif self.state == "selesai":
            judul = "KUENYA HABIS!" if self.alasan == "kue" else "TANGAN GOSONG!"
            best = self.scores.best("bom")
            draw_game_over(img, judul, self.skor, best, self.new_best, s,
                           f"GELOMBANG {self.gel}  |  {self.kills} KUMBANG DILEDAKKAN")

    def _panel_petunjuk(self, img, xy, s, now):
        x, y = xy
        W, H = int(250 * s), int(84 * s)
        pg.kotak(img, x, y, x + W, y + H, 12 * s, (20, 20, 30), 0.55)
        buka = 0.5 + 0.5 * math.sin(now * 3)
        ikon_tangan(img, (int(x + 40 * s), int(y + 44 * s)), 30 * s, buka)
        if buka > 0.85:
            ikon_bom(img, (int(x + 40 * s), int(y + 52 * s)), 9 * s, now)
        self.T.draw(img, "BUKA LEBAR = BOM", x + 80 * s, y + 10 * s, int(19 * s), EMAS)
        self.T.draw(img, "lalu JAUHKAN tangan!", x + 80 * s, y + 34 * s, int(17 * s), PUTIH)
        self.T.draw(img, "tutup = isi ulang", x + 80 * s, y + 56 * s, int(15 * s), (200, 200, 200))

    def _layar_siap(self, img, now, s):
        h, w = img.shape[:2]
        k = now - self.t0
        cv2.convertScaleAbs(img, dst=img, alpha=0.62)
        T = self.T
        T.draw(img, "BOM!", w / 2, h * 0.2, int(78 * s), EMAS, "judul", glow=(0, 40, 120), center=True)
        T.draw(img, "Kumbang robot mengincar kue piknikmu!", w / 2, h * 0.29, int(30 * s), PUTIH, glow=(0, 0, 0),
               center=True)
        langkah = int(k / 0.9) % 3
        bw, bh, gap = int(250 * s), int(210 * s), int(26 * s)
        x0 = int(w / 2 - (3 * bw + 2 * gap) / 2)
        y0 = int(h * 0.36)
        teks = ["1. BUKA LEBAR", "2. BOM MUNCUL", "3. JAUHKAN!"]
        for i in range(3):
            x = x0 + i * (bw + gap)
            aktif = i == langkah
            pg.kotak(img, x, y0, x + bw, y0 + bh, 18 * s, (40, 60, 90) if aktif else (25, 25, 35), 0.8,
                     EMAS if aktif else (90, 90, 90), max(2, int(3 * s)))
            cx, cy = x + bw // 2, int(y0 + bh * 0.45)
            t = now * 2.5
            if i == 0:
                ikon_tangan(img, (cx, cy), 52 * s, 0.5 + 0.5 * math.sin(t))
            elif i == 1:
                ikon_tangan(img, (cx, cy + int(10 * s)), 46 * s, 1.0, (200, 200, 200))
                ikon_bom(img, (cx, cy + int(18 * s)), 26 * s, now)
            else:
                g = (now * 0.8) % 1.0
                ikon_ledak(img, (cx - int(40 * s), cy + int(10 * s)), int((28 + 22 * g) * s))
                ikon_tangan(img, (cx + int((20 + 40 * g) * s), cy - int(10 * s)), 40 * s, 1.0)
                for j in range(3):
                    yy = cy - int(30 * s) + j * int(16 * s)
                    cv2.line(img, (cx - int((5 - 20 * g) * s), yy), (cx + int((10 + 20 * g) * s), yy), PUTIH,
                             max(2, int(3 * s)), A_)
            T.draw(img, teks[i], cx, y0 + bh - 30 * s, int(26 * s), EMAS if aktif else PUTIH, "judul", center=True)
        msg = "SIAP?" if k < SIAP_DETIK - 1.1 else "MULAI!"
        T.draw(img, msg, w / 2, h * 0.79, int(80 * s), (0, 255, 255), "judul", glow=(0, 0, 0), center=True)
        T.draw(img, "Tutup tangan untuk bom berikutnya  |  paling banyak 3 bom", w / 2, h * 0.88, int(24 * s),
               (210, 210, 210), glow=(0, 0, 0), center=True)
