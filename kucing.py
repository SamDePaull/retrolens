"""Retrolens - permainan KUCING PENURUT: ajari kucing oranye OYEN trik dengan gerakan tangan.

OYEN tinggal di lantai bagian bawah layar. Beri perintah dengan tangan:
- DUDUK  : telapak terbuka digerakkan cepat ke BAWAH
- LOMPAT : telapak terbuka digerakkan cepat ke ATAS
- GULING : putar ujung telunjuk membentuk satu lingkaran
- KEJAR  : tunjuk dengan telunjuk = titik laser merah. OYEN mengejar, mengintai, lalu menerkam
           (tahan titiknya diam di bagian bawah supaya bisa ditangkap)
- TOS    : tahan telapak terbuka diam di bagian bawah layar, OYEN datang lalu tos dengan kakinya
- MAKAN  : kepalkan tangan lalu goyang kiri-kanan (kantong camilan) = camilan dilempar ke OYEN

OYEN punya MOOD (hati di kiri atas). Mood bagus = menurut, mood jelek = kadang cuek ("MEONG?").
Camilan dan tos menaikkan mood, perintah bertubi-tubi menurunkannya. Kalau lama dibiarkan, OYEN berulah:
menjilat kaki, menguap, menyenggol gelas di bangku, sampai tertidur.

Mode SIRKUS: 75 detik, kerjakan KARTU PERINTAH secepatnya (kartu ganda = bonus, beruntun = combo).
Mode BEBAS : main sepuasnya tanpa skor.
Semua gambar (kucing, bangku, camilan) digambar dengan kode, tanpa file gambar.
"""
import math
import random
from collections import deque

import cv2
import numpy as np

import games
from games import Game, dim, text, text_center, ui_scale
from jari import fingers_up

# ===================== PENGATURAN =====================
NAMA = "OYEN"             # nama kucing
LAMA_SIRKUS = 75          # detik satu ronde SIRKUS
WAKTU_KARTU = 9.0         # detik untuk satu kartu perintah (kartu ganda dapat 1,5x)
PELUANG_GANDA = 0.3       # peluang kartu ganda ("LOMPAT lalu DUDUK") mulai kartu ke-4
MOOD_AWAL = 70            # mood awal 0-100 (5 hati)
MOOD_TURUN = 0.5          # mood berkurang per detik saat SIRKUS (beri camilan / tos supaya naik lagi)
MOOD_CAMILAN = 18         # mood naik saat makan camilan
MOOD_TOS = 10             # mood naik saat tos
MOOD_TRIK = 1             # trik berhasil (dipuji) menaikkan mood sedikit
MOOD_SPAM = 6             # perintah bertubi-tubi (lebih dari 3 dalam 4 detik) menurunkan mood
JEDA_CAMILAN = 3.5        # detik minimal antar camilan
UKURAN = 0.1              # satuan ukuran kucing (x tinggi layar). OYEN berdiri setinggi kira-kira 3,3 satuan
LANTAI = 0.9              # posisi kaki OYEN (x tinggi layar)
KEPEKAAN_USAP = 1.4       # DUDUK / LOMPAT: telapak bergerak minimal ini x ukuran tangan (kecilkan = lebih peka)
TOS_TAHAN = 0.7           # detik telapak ditahan diam untuk TOS
GULING_SUDUT = 300        # derajat putaran telunjuk untuk GULING
GOYANG_BALIK = 3          # jumlah bolak-balik kepalan untuk melempar camilan
JANGKAU_LASER = 4.8       # setinggi apa (satuan ukuran kucing dari lantai) titik laser masih bisa diterkam

# Warna (BGR)
GARIS = (45, 50, 88)       # garis tepi cokelat tua
BULU = (62, 152, 246)      # oranye
BULU_JAUH = (46, 120, 212)  # kaki di sisi jauh
LORENG = (34, 98, 206)     # loreng kucing belang oranye
KRIM = (206, 236, 255)     # dada, moncong, perut
PUTIH = (250, 250, 252)    # kaki "kaus kaki" putih
KAOS_JAUH = (214, 218, 228)
TELINGA = (168, 150, 250)  # telinga dalam
HIDUNG = (130, 110, 236)
PIPI = (178, 162, 255)
MATA = (38, 30, 36)
MULUT = (70, 45, 125)
LIDAH = (140, 122, 250)
BANTALAN = (172, 150, 246)  # bantalan kaki
KUMIS = (70, 66, 90)
# ======================================================

A = cv2.LINE_AA
SH = 4                    # titik desimal untuk gambar halus (koordinat x 16)
F = 16.0
TAU = 2 * math.pi
PERINTAH = ["DUDUK", "LOMPAT", "GULING", "KEJAR", "TOS", "MAKAN"]
PETUNJUK = {
    "DUDUK": ["telapak terbuka", "cepat ke BAWAH"],
    "LOMPAT": ["telapak terbuka", "cepat ke ATAS"],
    "GULING": ["putar telunjuk", "satu lingkaran"],
    "KEJAR": ["tunjuk = laser", "tahan di bawah"],
    "TOS": ["tahan telapak", "diam di bawah"],
    "MAKAN": ["kepalkan tangan", "goyang kiri-kanan"],
}
WARNA_PERINTAH = {"DUDUK": (255, 190, 90), "LOMPAT": (100, 225, 120), "GULING": (235, 140, 255),
                  "KEJAR": (90, 90, 255), "TOS": (60, 205, 255), "MAKAN": (90, 175, 250)}
GANDA = [("LOMPAT", "DUDUK"), ("DUDUK", "LOMPAT"), ("GULING", "DUDUK"), ("DUDUK", "TOS"), ("LOMPAT", "GULING"),
         ("KEJAR", "DUDUK"), ("GULING", "LOMPAT"), ("MAKAN", "TOS")]
BISA_DISELA = {"diri", "jalan", "lari", "duduk", "jilat", "menguap", "abaikan", "intai", "tidur"}
SIBUK = {"lompat", "guling", "terkam", "tos", "makan", "senggol", "kaget"}
LAMA = {"lompat": 0.95, "guling": 1.15, "terkam": 0.6, "tos": 1.0, "makan": 1.8, "jilat": 2.2, "menguap": 1.7,
        "abaikan": 1.4, "kaget": 0.55, "senggol": 1.4, "intai": 0.45}


# ---------------------------------------------------------------------
# Alat bantu
# ---------------------------------------------------------------------

def d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def hsize(p):
    return max(1.0, d(p[0], p[9]))


def telapak(p):
    return (sum(p[i][0] for i in (0, 5, 9, 13, 17)) / 5, sum(p[i][1] for i in (0, 5, 9, 13, 17)) / 5)


def jenis_tangan(p):
    """'buka' (telapak terbuka), 'tunjuk' (hanya telunjuk), 'kepal' (kepalan), atau 'lain'."""
    u = fingers_up(p)
    s = hsize(p)
    if sum(u[1:]) >= 4:
        return "buka"
    if u[1] and not u[2] and not u[3] and not u[4] and d(p[8], p[0]) > 1.45 * s:
        return "tunjuk"
    c = telapak(p)
    if not any(u[1:]) and all(d(p[i], c) < 1.05 * s for i in (8, 12, 16, 20)):
        return "kepal"
    return "lain"


def jepit(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def bezier(p0, p1, p2, p3, n=12):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0],
                    u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1]))
    return out


def hitung_balik(xs, amp):
    """Jumlah balik arah (kiri <-> kanan) yang ayunannya minimal amp."""
    if not xs:
        return 0
    arah, ref, n = 0, xs[0], 0
    for x in xs[1:]:
        if arah == 0:
            if abs(x - ref) >= amp:
                arah, ref = (1 if x > ref else -1), x
        elif arah == 1:
            if x > ref:
                ref = x
            elif ref - x >= amp:
                n, arah, ref = n + 1, -1, x
        else:
            if x < ref:
                ref = x
            elif x - ref >= amp:
                n, arah, ref = n + 1, 1, x
    return n


_HATI = [(16 * math.sin(a) ** 3 / 16, -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a)
                                        - math.cos(4 * a)) / 16) for a in np.linspace(0, TAU, 28, endpoint=False)]
_BINTANG = [((1.0 if i % 2 == 0 else 0.45) * math.cos(-math.pi / 2 + i * math.pi / 5),
             (1.0 if i % 2 == 0 else 0.45) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]


def bentuk(img, pts, c, r, warna, garis=None, sudut=0.0, tebal=1):
    ca, sa = math.cos(sudut), math.sin(sudut)
    arr = np.array([[int((c[0] + (x * ca - y * sa) * r) * F), int((c[1] + (x * sa + y * ca) * r) * F)]
                    for x, y in pts], np.int32)
    if garis is not None:
        cv2.polylines(img, [arr], True, garis, tebal * 2, A, SH)
    cv2.fillPoly(img, [arr], warna, A, SH)


def hati(img, c, r, warna, garis=None, tebal=1):
    bentuk(img, _HATI, c, r, warna, garis, 0.0, tebal)


def bintang(img, c, r, warna, sudut=0.0, garis=None):
    bentuk(img, _BINTANG, c, r, warna, garis, sudut, 1)


def bayangan(img, cx, cy, rx, ry, kuat=0.35):
    h, w = img.shape[:2]
    rx, ry = max(2, int(rx)), max(2, int(ry))
    x0, y0, x1, y1 = int(cx - rx * 1.4), int(cy - ry * 2), int(cx + rx * 1.4) + 1, int(cy + ry * 2) + 1
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    if x1 - x0 < 3 or y1 - y0 < 3:
        return
    roi = img[y0:y1, x0:x1]
    m = np.zeros(roi.shape[:2], np.uint8)
    cv2.ellipse(m, (int(cx - x0), int(cy - y0)), (rx, ry), 0, 0, 360, int(255 * kuat), -1, A)
    m = cv2.GaussianBlur(m, (0, 0), max(1.0, ry * 0.45))
    cv2.multiply(roi, cv2.cvtColor(255 - m, cv2.COLOR_GRAY2BGR), dst=roi, scale=1 / 255)


def kotak(img, x0, y0, x1, y1, warna, alpha=0.8, r=12, garis=None, tebal=2):
    """Kotak bersudut bulat, setengah tembus."""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    if X1 - X0 < 2 or Y1 - Y0 < 2:
        return
    r = int(max(2, min(r, (x1 - x0) // 2, (y1 - y0) // 2)))
    m = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.rectangle(m, (r, 0), (x1 - x0 - r, y1 - y0), 255, -1)
    cv2.rectangle(m, (0, r), (x1 - x0, y1 - y0 - r), 255, -1)
    for cx, cy in ((r, r), (x1 - x0 - r - 1, r), (r, y1 - y0 - r - 1), (x1 - x0 - r - 1, y1 - y0 - r - 1)):
        cv2.circle(m, (cx, cy), r, 255, -1, A)
    m = m[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
    roi = img[Y0:Y1, X0:X1]
    # Badan kotak alpha-nya rata -> addWeighted (cepat). Hanya piksel anti-alias di lengkung sudut yang dicampur
    # per piksel; dulu seluruh kotak dihitung float dan memakan ~3 ms per kotak besar.
    ys, xs = np.nonzero(cv2.inRange(m, 1, 254))
    tepi = roi[ys, xs].astype(np.float32)
    rata = cv2.addWeighted(roi, 1 - alpha, np.full_like(roi, warna), alpha, 0)
    cv2.copyTo(rata, cv2.inRange(m, 255, 255), roi)
    if len(ys):
        a = (m[ys, xs].astype(np.float32) * (alpha / 255))[:, None]
        roi[ys, xs] = (tepi * (1 - a) + np.array(warna, np.float32) * a).astype(np.uint8)
    if garis is not None:
        cv2.line(img, (x0 + r, y0), (x1 - r, y0), garis, tebal, A)
        cv2.line(img, (x0 + r, y1 - 1), (x1 - r, y1 - 1), garis, tebal, A)
        cv2.line(img, (x0, y0 + r), (x0, y1 - r), garis, tebal, A)
        cv2.line(img, (x1 - 1, y0 + r), (x1 - 1, y1 - r), garis, tebal, A)
        for (cx, cy), a0 in (((x0 + r, y0 + r), 180), ((x1 - r - 1, y0 + r), 270), ((x0 + r, y1 - r - 1), 90),
                             ((x1 - r - 1, y1 - r - 1), 0)):
            cv2.ellipse(img, (cx, cy), (r, r), 0, a0, a0 + 90, garis, tebal, A)


def gelembung(img, teks, cx, cy, s, arah=0, warna_teks=(40, 40, 60)):
    """Balon kata, ujung ekor di (cx, cy). arah 0 = balon di atas, 1 = di kanan atas, -1 = di kiri atas."""
    sc = 0.75 * s
    tw, th = cv2.getTextSize(teks, cv2.FONT_HERSHEY_SIMPLEX, sc, 2)[0]
    pw, ph = tw + int(26 * s), th + int(22 * s)
    x0, y1 = int(cx - pw * (0.5, 0.1, 0.9)[arah]), int(cy - 14 * s)
    y0 = y1 - ph
    w = img.shape[1]
    if x0 < 4:
        x0 = 4
    if x0 + pw > w - 4:
        x0 = w - 4 - pw
    bx = jepit(cx + arah * 6 * s, x0 + ph / 2, x0 + pw - ph / 2)  # pangkal ekor tetap di dalam balon
    tail = np.array([(int(bx - 8 * s), y1 - 2), (int(bx + 8 * s), y1 - 2), (int(cx), int(cy))], np.int32)
    cv2.fillPoly(img, [tail], (250, 250, 252), A)
    cv2.polylines(img, [tail], True, GARIS, max(1, int(2 * s)), A)
    kotak(img, x0, y0, x0 + pw, y1, (250, 250, 252), 1.0, int(ph / 2), GARIS, max(1, int(2 * s)))
    cv2.fillPoly(img, [tail - np.array([0, 3])], (250, 250, 252), A)
    cv2.putText(img, teks, (x0 + (pw - tw) // 2, y1 - (ph - th) // 2), cv2.FONT_HERSHEY_SIMPLEX, sc, warna_teks, 2, A)


def ikan(img, c, r, sudut=0.0):
    """Camilan biskuit berbentuk ikan."""
    ca, sa = math.cos(sudut), math.sin(sudut)

    def P(x, y):
        return (int((c[0] + (x * ca - y * sa) * r) * F), int((c[1] + (x * sa + y * ca) * r) * F))
    ekor_ = np.array([P(-0.7, 0), P(-1.25, -0.5), P(-1.25, 0.5)], np.int32)
    cv2.fillPoly(img, [ekor_], (60, 130, 215), A, SH)
    cv2.polylines(img, [ekor_], True, GARIS, max(1, int(r * 0.16)), A, SH)
    badan = cv2.ellipse2Poly((0, 0), (100, 55), int(math.degrees(sudut)), 0, 360, 15)
    arr = np.array([[int((c[0] + x * r / 100) * F), int((c[1] + y * r / 100) * F)] for x, y in badan], np.int32)
    cv2.fillPoly(img, [arr], (80, 160, 235), A, SH)
    cv2.polylines(img, [arr], True, GARIS, max(1, int(r * 0.16)), A, SH)
    cv2.circle(img, P(0.5, -0.12), max(1, int(r * 0.13 * F)), MATA, -1, A, SH)
    for k in (-0.15, 0.15):
        cv2.line(img, P(k, -0.35), P(k + 0.12, 0.35), (50, 115, 200), max(1, int(r * 0.1)), A, SH)


def kantong(img, c, r, sudut=0.0):
    """Kantong camilan dari kertas, dipegang kepalan."""
    ca, sa = math.cos(sudut), math.sin(sudut)

    def P(x, y):
        return (int((c[0] + (x * ca - y * sa) * r) * F), int((c[1] + (x * sa + y * ca) * r) * F))
    body = np.array([P(-0.62, -0.55), P(0.62, -0.55), P(0.72, 0.85), P(-0.72, 0.85)], np.int32)
    cv2.fillPoly(img, [body], (105, 165, 215), A, SH)
    cv2.polylines(img, [body], True, GARIS, max(2, int(r * 0.09)), A, SH)
    lipat = np.array([P(-0.66, -0.55), P(0.66, -0.55), P(0.6, -0.85), P(-0.6, -0.85)], np.int32)
    cv2.fillPoly(img, [lipat], (80, 140, 195), A, SH)
    cv2.polylines(img, [lipat], True, GARIS, max(2, int(r * 0.09)), A, SH)
    ikan(img, (c[0] + (0.0 * ca - 0.18 * sa) * r, c[1] + (0.0 * sa + 0.18 * ca) * r), r * 0.36, sudut)


# ---------------------------------------------------------------------
# Kanvas: bentuk-bentuk dalam koordinat kucing (satuan UKURAN, y negatif = ke atas, x positif = arah hadap)
# ---------------------------------------------------------------------

class Kanvas:
    def __init__(self):
        self.it = []

    def e(self, c, ax, ay, warna, ang=0.0, garis=True):
        self.it.append((0, c, ax, ay, ang, warna, garis))

    def p(self, pts, warna, garis=True):
        self.it.append((1, pts, warna, garis))

    def l(self, pts, tebal, warna, garis=True):
        self.it.append((2, pts, tebal, warna, garis))

    def a(self, c, ax, ay, a0, a1, tebal, warna, ang=0.0):
        self.it.append((3, c, ax, ay, ang, a0, a1, tebal, warna))

    def s(self, c, ax, ay, a0, a1, warna, ang=0.0):
        self.it.append((4, c, ax, ay, ang, a0, a1, 0, warna))

    def gambar(self, img, X0, Y0, S, hadap=1, rot=0.0, pivot=(0.0, -1.0), sq=(1.0, 1.0)):
        cr, sr = math.cos(rot), math.sin(rot)
        sx, sy = sq
        px, py = pivot[0] * sx, pivot[1] * sy
        ow = max(2.0, 0.05 * S)
        owi = int(round(ow))
        rdeg = math.degrees(rot)
        m = (sx + sy) / 2

        def T(q):
            x, y = q[0] * sx, q[1] * sy
            if rot:
                dx, dy = x - px, y - py
                x, y = px + dx * cr - dy * sr, py + dx * sr + dy * cr
            return int(round((X0 + hadap * x * S) * F)), int(round((Y0 + y * S) * F))

        for it in self.it:
            k = it[0]
            if k == 0:
                _, c, ax, ay, ang, warna, garis = it
                cc = T(c)
                ad = hadap * (ang + rdeg)
                axp, ayp = max(0.6, ax * S * sx), max(0.6, ay * S * sy)
                if garis:
                    cv2.ellipse(img, cc, (int((axp + ow) * F), int((ayp + ow) * F)), ad, 0, 360, GARIS, -1, A, SH)
                cv2.ellipse(img, cc, (int(axp * F), int(ayp * F)), ad, 0, 360, warna, -1, A, SH)
            elif k == 1:
                _, pts, warna, garis = it
                arr = np.array([T(q) for q in pts], np.int32)
                if garis:
                    cv2.polylines(img, [arr], True, GARIS, max(1, 2 * owi), A, SH)
                cv2.fillPoly(img, [arr], warna, A, SH)
            elif k == 2:
                _, pts, tebal, warna, garis = it
                arr = np.array([T(q) for q in pts], np.int32)
                th = max(1, int(round(tebal * S * m)))
                if garis:
                    cv2.polylines(img, [arr], False, GARIS, th + 2 * owi, A, SH)
                cv2.polylines(img, [arr], False, warna, th, A, SH)
            else:
                _, c, ax, ay, ang, a0, a1, tebal, warna = it
                cc = T(c)
                ad = hadap * (ang + rdeg)
                if hadap < 0:
                    a0, a1 = 180 - a1, 180 - a0
                th = -1 if k == 4 else max(1, int(round(tebal * S * m)))
                cv2.ellipse(img, cc, (max(1, int(ax * S * sx * F)), max(1, int(ay * S * sy * F))), ad, a0, a1,
                            warna, th, A, SH)


# ---------------------------------------------------------------------
# Bagian tubuh OYEN
# ---------------------------------------------------------------------

def kepala(K, hc, hs, tilt, ek):
    """Kepala selalu menghadap kamera (gaya kartun). ek = ekspresi: mata, mulut, lihat, putar, telinga, pipi."""
    ct, st_ = math.cos(tilt), math.sin(tilt)
    hx, hy = hc

    def P(x, y):
        x, y = x * hs, y * hs
        return (hx + x * ct - y * st_, hy + x * st_ + y * ct)

    td = math.degrees(tilt)
    tr = ek.get("putar", 0.0) * 0.17
    tl, tk = ek.get("telinga", (0.0, 0.0))
    for sg, ro in ((-1, tl), (1, tk)):
        bx, by = sg * 0.5, -0.52
        c_, s_ = math.cos(sg * ro), math.sin(sg * ro)

        def E(x, y, bx=bx, by=by, c_=c_, s_=s_):
            dx, dy = x - bx, y - by
            return P(bx + dx * c_ - dy * s_, by + dx * s_ + dy * c_)
        K.p([E(sg * 0.84, -0.24), E(sg * 0.16, -0.7), E(sg * 0.7, -1.14)], BULU)
        K.p([E(sg * 0.7, -0.4), E(sg * 0.34, -0.66), E(sg * 0.64, -0.96)], TELINGA, garis=False)
    K.e(P(0, 0), 0.93 * hs, 0.8 * hs, BULU, ang=td)
    for x0 in (-0.2, 0.0, 0.2):
        K.l([P(x0 + tr * 0.4, -0.75), P(x0 * 0.75 + tr * 0.4, -0.52)], 0.075 * hs, LORENG, garis=False)
    for sg in (-1, 1):
        for y0 in (0.0, 0.15):
            K.l([P(sg * 0.86, y0), P(sg * 0.67, y0 + 0.03)], 0.06 * hs, LORENG, garis=False)
    K.e(P(tr, 0.34), 0.37 * hs, 0.25 * hs, KRIM, ang=td, garis=False)
    if ek.get("pipi"):
        for sg in (-1, 1):
            K.e(P(sg * 0.56 + tr, 0.2), 0.13 * hs, 0.07 * hs, PIPI, ang=td, garis=False)
    mata = ek.get("mata", "buka")
    lx, ly = ek.get("lihat", (0.0, 0.0))
    for sg in (-1, 1):
        ex, ey = sg * 0.34 + tr, -0.02
        if mata in ("buka", "kaget", "fokus", "ngantuk"):
            bx_, by_ = {"buka": (0.15, 0.19), "kaget": (0.18, 0.235), "fokus": (0.17, 0.2), "ngantuk": (0.15, 0.17)}[mata]
            cx_, cy_ = ex + lx * 0.05, ey + ly * 0.045
            K.e(P(cx_, cy_), bx_ * hs, by_ * hs, MATA, ang=td, garis=False)
            hl = {"buka": 0.065, "kaget": 0.08, "fokus": 0.045, "ngantuk": 0.05}[mata]
            if mata == "ngantuk":
                K.s(P(ex, ey + 0.01), (bx_ + 0.04) * hs, (by_ + 0.04) * hs, 180, 360, BULU, ang=td)
                K.l([P(ex - bx_ - 0.02, ey + 0.01), P(ex + bx_ + 0.02, ey + 0.01)], 0.045 * hs, GARIS, garis=False)
                K.e(P(cx_ - 0.04, cy_ + 0.08), hl * 0.7 * hs, hl * 0.7 * hs, PUTIH, garis=False)
            else:
                K.e(P(cx_ + 0.05, cy_ - 0.07), hl * hs, hl * hs, PUTIH, garis=False)
                K.e(P(cx_ - 0.045, cy_ + 0.065), hl * 0.45 * hs, hl * 0.45 * hs, PUTIH, garis=False)
            if mata == "fokus":
                K.l([P(ex - sg * 0.17, ey - 0.27), P(ex + sg * 0.13, ey - 0.21)], 0.045 * hs, LORENG, garis=False)
        elif mata == "senang":
            K.a(P(ex, ey + 0.05), 0.13 * hs, 0.12 * hs, 180, 360, 0.055 * hs, MATA, ang=td)
        elif mata in ("tutup", "kedip"):
            K.a(P(ex, ey - 0.05), 0.13 * hs, 0.08 * hs, 0, 180, 0.05 * hs, MATA, ang=td)
        elif mata == "kesal":
            K.l([P(ex - sg * 0.14, ey + 0.035), P(ex + sg * 0.14, ey - 0.03)], 0.055 * hs, MATA, garis=False)
    K.p([P(tr - 0.085, 0.155), P(tr + 0.085, 0.155), P(tr, 0.245)], HIDUNG, garis=False)
    mulut = ek.get("mulut", "w")
    if mulut in ("w", "lidah"):
        K.l([P(tr, 0.245), P(tr, 0.285)], 0.035 * hs, GARIS, garis=False)
        K.a(P(tr - 0.075, 0.27), 0.075 * hs, 0.06 * hs, 0, 180, 0.038 * hs, GARIS, ang=td)
        K.a(P(tr + 0.075, 0.27), 0.075 * hs, 0.06 * hs, 0, 180, 0.038 * hs, GARIS, ang=td)
        if mulut == "lidah":
            K.e(P(tr + 0.02, 0.385), 0.06 * hs, 0.075 * hs, LIDAH, ang=td)
    elif mulut == "buka":
        K.l([P(tr, 0.245), P(tr, 0.28)], 0.035 * hs, GARIS, garis=False)
        K.e(P(tr, 0.37), 0.11 * hs, 0.1 * hs, MULUT, ang=td, garis=False)
        K.e(P(tr, 0.415), 0.07 * hs, 0.045 * hs, LIDAH, ang=td, garis=False)
    elif mulut == "lebar":
        K.e(P(tr, 0.43), 0.2 * hs, 0.23 * hs, MULUT, ang=td, garis=False)
        K.e(P(tr, 0.53), 0.13 * hs, 0.08 * hs, LIDAH, ang=td, garis=False)
        for sg in (-1, 1):
            K.p([P(tr + sg * 0.14, 0.27), P(tr + sg * 0.07, 0.27), P(tr + sg * 0.105, 0.34)], PUTIH, garis=False)
    for sg in (-1, 1):
        for y0, y1 in ((0.27, 0.18), (0.33, 0.33), (0.39, 0.48)):
            K.l([P(sg * 0.33 + tr, y0), P(sg * 0.98 + tr, y1)], 0.024 * hs, KUMIS, garis=False)


EKOR = {  # titik kontrol bezier relatif pangkal, ujung lengkung, (kibas titik 3, kibas titik 4)
    "naik": ([(0, 0), (-0.6, -0.12), (-1.0, -1.0), (-0.5, -1.75)], (0.22, -0.14), (0.25, 0.55)),
    "rendah": ([(0, 0), (-0.6, 0.12), (-1.2, 0.3), (-1.75, 0.2)], (-0.2, -0.16), (0.1, 0.25)),
    "lurus": ([(0, 0), (-0.7, 0.02), (-1.3, -0.12), (-1.95, -0.3)], (-0.25, -0.1), (0.1, 0.25)),
    "duduk": ([(0, 0), (0.7, 0.12), (1.0, -0.75), (0.62, -1.32)], (-0.24, -0.12), (0.2, 0.3)),
    "tidur": ([(0, 0), (-0.25, 0.28), (0.6, 0.36), (1.5, 0.3)], (0.15, -0.05), (0.0, 0.05)),
}


def ekor(K, base, mode, kibas, tebal=0.3):
    pts, ujung, (k3, k4) = EKOR[mode]
    p = [(base[0] + x, base[1] + y) for x, y in pts]
    if mode in ("naik", "duduk"):
        p[2] = (p[2][0] + kibas * k3, p[2][1])
        p[3] = (p[3][0] + kibas * k4, p[3][1])
    else:
        p[2] = (p[2][0], p[2][1] + kibas * k3)
        p[3] = (p[3][0], p[3][1] + kibas * k4)
    L = bezier(*p, n=12)
    L.append((L[-1][0] + ujung[0] + kibas * 0.08, L[-1][1] + ujung[1]))
    K.l(L, tebal, BULU)
    for i, j in ((4, 6), (7, 9), (10, 14)):
        K.l(L[i:j + 1], tebal * 0.96, LORENG, garis=False)


def kaki(K, anc, foot, warna, kaos=PUTIH):
    fx, fy = foot
    K.l([anc, (fx, fy - 0.2)], 0.36, warna)
    if fy > -0.06:
        K.e((fx + 0.05, fy - 0.12), 0.24, 0.13, kaos)
    else:
        ang = math.degrees(math.atan2(fy - anc[1], fx - anc[0])) - 90
        K.e((fx, fy - 0.12), 0.22, 0.15, kaos, ang=ang)


def pose_samping(K, o):
    """Badan dilihat dari samping (berdiri, jalan, lari, lompat, mengintai, makan)."""
    bx, by = o["bc"]
    bax, bay = o.get("bax", 1.2), o.get("bay", 0.62)
    br = o.get("br", 0.0)
    cr, sr = math.cos(br), math.sin(br)

    def B(x, y):
        return (bx + x * cr - y * sr, by + x * sr + y * cr)
    bd = math.degrees(br)
    kk = o["kaki"]
    bahu, pinggul = B(bax * 0.55, bay * 0.3), B(-bax * 0.55, bay * 0.3)
    ekor(K, B(-bax * 0.92, -bay * 0.2), o.get("ekor", "naik"), o.get("kibas", 0.0))
    kaki(K, (bahu[0] + 0.15, bahu[1]), kk["dj"], BULU_JAUH, KAOS_JAUH)
    kaki(K, (pinggul[0] + 0.15, pinggul[1]), kk["bj"], BULU_JAUH, KAOS_JAUH)
    K.e((bx, by), bax, bay, BULU, ang=bd)
    K.e(B(bax * 0.08, bay * 0.42), bax * 0.66, bay * 0.42, KRIM, ang=bd, garis=False)
    for fx in (-0.55, -0.12, 0.3):
        x = fx * bax
        yt = -bay * math.sqrt(max(0.0, 1 - fx * fx))
        K.p([B(x - 0.12, yt + 0.03), B(x + 0.13, yt + 0.03), B(x + 0.05, yt + 0.4), B(x - 0.05, yt + 0.37)],
            LORENG, garis=False)
    K.e(B(bax * 0.62, -bay * 0.1), 0.3, 0.38, KRIM, ang=bd, garis=False)
    kaki(K, bahu, kk["dd"], BULU)
    kaki(K, pinggul, kk["bd"], BULU)
    kepala(K, o["hc"], o.get("hs", 1.0), o.get("ht", 0.0), o["ek"])


def pose_duduk(K, o):
    """Duduk menghadap kamera. angkat = titik (koordinat kucing) kaki depan yang diangkat (tos / menjilat)."""
    nap = o.get("napas", 0.0)
    ekor(K, (0.42, -0.4), "duduk", o.get("kibas", 0.0))
    for sg in (-1, 1):
        K.e((sg * 0.6, -0.5), 0.46, 0.5, BULU)
    for sg in (-1, 1):
        for k in (0, 1):
            K.l([(sg * (0.82 - 0.06 * k), -0.8 + 0.2 * k), (sg * (0.62 - 0.05 * k), -0.68 + 0.2 * k)], 0.075,
                LORENG, garis=False)
    K.e((0, -1.08 - nap * 0.5), 0.76, 0.98 + nap, BULU)
    K.e((0, -1.0 - nap * 0.5), 0.44, 0.72 + nap, KRIM, garis=False)
    for sg in (-1, 1):
        K.e((sg * 0.8, -0.1), 0.27, 0.13, PUTIH)
    angkat = o.get("angkat")
    for sg in (-1, 1):
        if angkat is not None and sg == 1:
            continue
        K.l([(sg * 0.24, -1.05), (sg * 0.24, -0.3)], 0.34, BULU)
        K.e((sg * 0.24, -0.13), 0.22, 0.14, PUTIH)
    kepala(K, o["hc"], o.get("hs", 1.0), o.get("ht", 0.0), o["ek"])
    if angkat is not None:
        bh = (0.3, -1.5)
        tx, ty = angkat
        dx, dy = tx - bh[0], ty - bh[1]
        L = math.hypot(dx, dy)
        if L > 1.9:
            tx, ty = bh[0] + dx / L * 1.9, bh[1] + dy / L * 1.9
        K.l([bh, (tx, ty)], 0.32, BULU)
        K.e((tx, ty), 0.24, 0.23, PUTIH)
        if o.get("bantalan", True):
            K.e((tx, ty + 0.05), 0.11, 0.085, BANTALAN, garis=False)
            for qx, qy in ((-0.12, -0.1), (0.0, -0.15), (0.12, -0.1)):
                K.e((tx + qx, ty + qy), 0.045, 0.045, BANTALAN, garis=False)


def pose_bola(K, o):
    """Meringkuk seperti bola (untuk GULING; seluruh gambar diputar)."""
    c = (0.0, -0.95)
    arc = [(c[0] + 1.02 * math.cos(a), c[1] + 1.02 * math.sin(a))
           for a in np.linspace(math.radians(140), math.radians(255), 10)]
    K.l(arc, 0.3, BULU)
    K.l(arc[-3:], 0.29, LORENG, garis=False)
    K.e(c, 0.95, 0.95, BULU)
    K.e((0.12, -0.7), 0.55, 0.36, KRIM, garis=False)
    for a0 in (200, 235, 270):
        a = math.radians(a0)
        K.l([(c[0] + 0.88 * math.cos(a), c[1] + 0.88 * math.sin(a)),
             (c[0] + 0.55 * math.cos(a), c[1] + 0.55 * math.sin(a))], 0.13, LORENG, garis=False)
    for x, y, an in ((0.62, -0.36, 30), (0.3, -0.14, 0), (0.82, -0.7, 60), (-0.08, -0.1, -10)):
        K.e((x, y), 0.21, 0.13, PUTIH, ang=an)
    kepala(K, (0.42, -1.42), 0.8, 0.35, o["ek"])


def pose_tidur(K, o):
    nap = o.get("napas", 0.0)
    K.e((-0.1, -0.58 - nap * 0.3), 1.25, 0.58 + nap, BULU)
    for fx in (-0.6, -0.15, 0.3):
        x = -0.1 + fx * 1.25
        yt = -0.58 - 0.58 * math.sqrt(max(0.0, 1 - fx * fx))
        K.p([(x - 0.12, yt + 0.03), (x + 0.13, yt + 0.03), (x + 0.05, yt + 0.36), (x - 0.05, yt + 0.33)],
            LORENG, garis=False)
    K.e((0.78, -0.12), 0.3, 0.12, PUTIH)
    ekor(K, (-1.2, -0.38), "tidur", o.get("kibas", 0.0))
    kepala(K, (0.95, -0.8), 0.86, 0.22, o["ek"])


# ---------------------------------------------------------------------
# Ikon & piktogram gerakan tangan
# ---------------------------------------------------------------------

def ikon_tangan(img, c, r, jenis, warna=(236, 240, 248)):
    """Tangan sederhana: 'buka' (telapak), 'tunjuk', 'kepal'."""
    x, y = c
    g = (40, 40, 52)
    tb = max(2, int(r * 0.2))
    o = max(1, int(r * 0.07))
    jari_ = []
    if jenis == "buka":
        jari_ = [((-0.3, -0.05), (-0.36, -0.62)), ((-0.1, -0.1), (-0.11, -0.78)), ((0.1, -0.1), (0.12, -0.74)),
                 ((0.29, -0.05), (0.36, -0.55)), ((-0.36, 0.25), (-0.72, -0.02))]
    elif jenis == "tunjuk":
        jari_ = [((-0.1, -0.1), (-0.12, -0.85)), ((-0.36, 0.22), (-0.55, 0.05))]
    P = lambda dx, dy: (int(x + dx * r), int(y + dy * r))
    for a, b in jari_:
        cv2.line(img, P(*a), P(*b), g, tb + 2 * o, A)
    if jenis == "kepal":
        cv2.circle(img, P(0, 0.12), int(r * 0.5) + o, g, -1, A)
    else:
        cv2.ellipse(img, P(0, 0.2), (int(r * 0.42) + o, int(r * 0.4) + o), 0, 0, 360, g, -1, A)
    for a, b in jari_:
        cv2.line(img, P(*a), P(*b), warna, tb, A)
    if jenis == "kepal":
        cv2.circle(img, P(0, 0.12), int(r * 0.5), warna, -1, A)
        for k in range(4):
            cv2.ellipse(img, P(-0.3 + k * 0.2, -0.22), (int(r * 0.11), int(r * 0.09)), 0, 180, 360, g, max(1, o), A)
        cv2.line(img, P(-0.32, 0.2), P(0.12, 0.08), g, max(1, o), A)
    else:
        cv2.ellipse(img, P(0, 0.2), (int(r * 0.42), int(r * 0.4)), 0, 0, 360, warna, -1, A)
        if jenis == "tunjuk":
            for k in range(3):
                cv2.ellipse(img, P(0.08 + k * 0.14, -0.12), (int(r * 0.08), int(r * 0.06)), 0, 180, 360, g, max(1, o), A)


def kaki_ikon(img, c, r, warna=(170, 150, 246)):
    x, y = c
    cv2.ellipse(img, (int(x), int(y + r * 0.25)), (int(r * 0.45), int(r * 0.36)), 0, 0, 360, warna, -1, A)
    for dx, dy in ((-0.5, -0.25), (-0.17, -0.5), (0.17, -0.5), (0.5, -0.25)):
        cv2.circle(img, (int(x + dx * r), int(y + dy * r)), max(1, int(r * 0.17)), warna, -1, A)


def pikto(img, nama, c, r, t):
    """Piktogram gerakan untuk tiap perintah (dianimasikan dengan waktu t)."""
    x, y = c
    kuning = (60, 230, 255)
    tb = max(2, int(r * 0.12))
    if nama in ("DUDUK", "LOMPAT"):
        k = (t * 1.1) % 1.0
        arah = 1 if nama == "DUDUK" else -1
        off = arah * (-0.28 + 0.56 * min(1.0, k / 0.6)) * r
        ikon_tangan(img, (x - 0.25 * r, y + off), r * 0.62, "buka")
        y0, y1 = (y - 0.55 * r, y + 0.55 * r) if arah > 0 else (y + 0.55 * r, y - 0.55 * r)
        cv2.arrowedLine(img, (int(x + 0.55 * r), int(y0)), (int(x + 0.55 * r), int(y1)), (30, 30, 40), tb + 4, A,
                        tipLength=0.35)
        cv2.arrowedLine(img, (int(x + 0.55 * r), int(y0)), (int(x + 0.55 * r), int(y1)), kuning, tb, A,
                        tipLength=0.35)
    elif nama == "GULING":
        cx, cy, rr = x + 0.18 * r, y - 0.32 * r, 0.42 * r
        a = (t * 4.0) % TAU
        tip = (cx + rr * math.cos(a), cy + rr * math.sin(a))
        cv2.ellipse(img, (int(cx), int(cy)), (int(rr), int(rr)), 0, 0, 300, (30, 30, 40), tb + 4, A)
        cv2.ellipse(img, (int(cx), int(cy)), (int(rr), int(rr)), 0, 0, 300, kuning, tb, A)
        a1 = math.radians(300)
        hd = (cx + rr * math.cos(a1), cy + rr * math.sin(a1))
        tg, nr = (-math.sin(a1), math.cos(a1)), (math.cos(a1), math.sin(a1))  # arah garis singgung & normal
        seg = np.array([(hd[0] + tg[0] * 0.26 * r, hd[1] + tg[1] * 0.26 * r),
                        (hd[0] - tg[0] * 0.04 * r + nr[0] * 0.17 * r, hd[1] - tg[1] * 0.04 * r + nr[1] * 0.17 * r),
                        (hd[0] - tg[0] * 0.04 * r - nr[0] * 0.17 * r, hd[1] - tg[1] * 0.04 * r - nr[1] * 0.17 * r)],
                       np.int32)
        cv2.polylines(img, [seg], True, (30, 30, 40), 4, A)
        cv2.fillPoly(img, [seg], kuning, A)
        ikon_tangan(img, (tip[0] + 0.1 * r, tip[1] + 0.62 * r), r * 0.55, "tunjuk")
    elif nama == "KEJAR":
        ikon_tangan(img, (x - 0.32 * r, y + 0.3 * r), r * 0.6, "tunjuk")
        dx = 0.12 * r * math.sin(t * 5)
        dot = (x + 0.45 * r + dx, y - 0.45 * r)
        cv2.circle(img, (int(dot[0]), int(dot[1])), int(r * 0.2), (90, 90, 255), -1, A)
        cv2.circle(img, (int(dot[0]), int(dot[1])), int(r * 0.11), (40, 40, 255), -1, A)
        cv2.circle(img, (int(dot[0]), int(dot[1])), int(r * 0.05), (230, 230, 255), -1, A)
        cv2.line(img, (int(x - 0.38 * r), int(y - 0.3 * r)), (int(dot[0] - 0.2 * r), int(dot[1] + 0.05 * r)),
                 (90, 90, 255), max(1, tb // 2), A)
        kaki_ikon(img, (x + 0.5 * r, y + 0.55 * r), r * 0.25)
    elif nama == "TOS":
        ikon_tangan(img, (x, y - 0.05 * r), r * 0.62, "buka")
        k = (t * 0.8) % 1.0
        cv2.ellipse(img, (int(x), int(y - 0.05 * r)), (int(0.78 * r), int(0.78 * r)), -90, 0, 360 * k, kuning, tb, A)
        kaki_ikon(img, (x + 0.62 * r, y + 0.6 * r), r * 0.28)
    elif nama == "MAKAN":
        sx = 0.22 * r * math.sin(t * 14)
        ikon_tangan(img, (x + sx, y + 0.15 * r), r * 0.6, "kepal")
        for sg in (-1, 1):
            for k in range(2):
                xx = x + sg * (0.62 + 0.15 * k) * r
                cv2.line(img, (int(xx), int(y - 0.12 * r + k * 0.2 * r)), (int(xx), int(y + 0.3 * r + k * 0.2 * r)),
                         kuning, max(1, tb // 2), A)
        ikan(img, (x + 0.05 * r, y - 0.6 * r), r * 0.26, 0.2 * math.sin(t * 3))


def ikon(img, c, r):
    """Ikon menu: wajah OYEN."""
    x, y = c
    o = max(1, r // 10)

    def P(dx, dy):
        return (int(x + dx * r), int(y + dy * r))
    for sg in (-1, 1):
        pts = np.array([P(sg * 0.84, -0.1), P(sg * 0.2, -0.56), P(sg * 0.72, -1.0)], np.int32)
        cv2.fillPoly(img, [pts], BULU, A)
        cv2.polylines(img, [pts], True, GARIS, o, A)
        inner = np.array([P(sg * 0.68, -0.25), P(sg * 0.36, -0.52), P(sg * 0.64, -0.82)], np.int32)
        cv2.fillPoly(img, [inner], TELINGA, A)
    cv2.ellipse(img, P(0, 0.12), (int(0.9 * r) + o, int(0.76 * r) + o), 0, 0, 360, GARIS, -1, A)
    cv2.ellipse(img, P(0, 0.12), (int(0.9 * r), int(0.76 * r)), 0, 0, 360, BULU, -1, A)
    for dx in (-0.18, 0.0, 0.18):
        cv2.line(img, P(dx, -0.58), P(dx * 0.75, -0.38), LORENG, max(1, r // 9), A)
    cv2.ellipse(img, P(0, 0.42), (int(0.36 * r), int(0.24 * r)), 0, 0, 360, KRIM, -1, A)
    for sg in (-1, 1):
        cv2.ellipse(img, P(sg * 0.33, 0.08), (max(1, int(0.13 * r)), max(1, int(0.17 * r))), 0, 0, 360, MATA, -1, A)
        cv2.circle(img, P(sg * 0.33 + 0.05, 0.02), max(1, int(0.055 * r)), PUTIH, -1, A)
    cv2.fillPoly(img, [np.array([P(-0.08, 0.25), P(0.08, 0.25), P(0, 0.33)], np.int32)], HIDUNG, A)
    for sg in (-1, 1):
        cv2.line(img, P(sg * 0.32, 0.4), P(sg * 1.0, 0.32), KUMIS, 1, A)
        cv2.line(img, P(sg * 0.32, 0.47), P(sg * 1.0, 0.52), KUMIS, 1, A)


games.IKON["KUCING"] = ikon


# ---------------------------------------------------------------------
# Pembaca gerakan tangan
# ---------------------------------------------------------------------

class Jejak:
    """Satu tangan yang diikuti dari frame ke frame."""

    def __init__(self, tid, now, p):
        self.id = tid
        self.lahir = self.lihat = now
        self.hist = deque()           # (t, px, py, s, jenis, sx, sy)
        self.jenis = jenis_tangan(p)
        self.calon, self.calon_n = None, 0
        self.sp = telapak(p)          # telapak dihaluskan
        self.st = p[8]                # ujung telunjuk dihaluskan
        self.s = hsize(p)
        self.p = p
        self.jalur = []               # jejak ujung telunjuk untuk GULING
        self.usap_dari = now
        self.goyang_dari = now
        self.blok = {}
        self.tos_t0 = None
        self.tos_kunci = None
        self.tos_boleh = now + 0.3
        self.tunjuk_t0 = None
        self.kepal_t0 = None
        self.n_balik = 0
        self.usap = None              # (arah, waktu) untuk panah umpan balik

    def isi(self, p, now):
        j = jenis_tangan(p)
        if j == self.jenis:
            self.calon, self.calon_n = None, 0
        else:
            if j == self.calon:
                self.calon_n += 1
            else:
                self.calon, self.calon_n = j, 1
            if self.calon_n >= 2:
                self.jenis, self.calon, self.calon_n = j, None, 0
        c, s = telapak(p), hsize(p)
        k = 0.55
        self.sp = (self.sp[0] + (c[0] - self.sp[0]) * k, self.sp[1] + (c[1] - self.sp[1]) * k)
        self.st = (self.st[0] + (p[8][0] - self.st[0]) * k, self.st[1] + (p[8][1] - self.st[1]) * k)
        self.s = self.s * 0.8 + s * 0.2
        self.hist.append((now, c[0], c[1], s, self.jenis, self.sp[0], self.sp[1]))
        while self.hist and now - self.hist[0][0] > 1.6:
            self.hist.popleft()
        self.lihat = now
        self.p = p


class Gestur:
    """Mengubah tangan per frame menjadi perintah: DUDUK, LOMPAT, GULING, TOS, MAKAN (+ titik laser & umpan balik)."""

    def __init__(self):
        self.jejak = []
        self.nid = 1

    def update(self, hands, now, w, h, aktif=True):
        dipakai = set()
        baru = []
        for p in hands:
            c, s = telapak(p), hsize(p)
            best, bd = None, 3.0 * s
            for tr in self.jejak:
                if tr.id in dipakai:
                    continue
                dd = d(c, tr.sp)
                if dd < bd:
                    best, bd = tr, dd
            if best is None:
                best = Jejak(self.nid, now, p)
                self.nid += 1
                baru.append(best)
            else:
                best.isi(p, now)
            dipakai.add(best.id)
        self.jejak += baru
        self.jejak = [tr for tr in self.jejak if now - tr.lihat <= 0.25]
        ev = []
        for tr in self.jejak:
            if tr.id in dipakai and tr.lihat == now:
                ev += self._cek(tr, now, h, aktif)
        return ev

    def _cek(self, tr, now, h, aktif):
        ev = []
        s = tr.s
        info = {"pos": tr.sp, "id": tr.id, "s": s}
        # --- DUDUK / LOMPAT: telapak terbuka diusap cepat ke bawah / atas ---
        if tr.jenis == "buka":
            run = []
            dari = max(now - 0.45, tr.usap_dari, tr.lahir + 0.25)  # abaikan gerak tangan yang baru masuk layar
            for q in reversed(tr.hist):
                if q[0] < dari or q[4] != "buka":
                    break
                run.append(q)
            run.reverse()
            if len(run) >= 4:
                ms = sorted(q[3] for q in run)[len(run) // 2]
                dy, dx = run[-1][2] - run[0][2], run[-1][1] - run[0][1]
                rec = [q for q in run if q[0] >= now - 0.25]
                dyr = rec[-1][2] - rec[0][2] if len(rec) >= 2 else 0.0
                if (abs(dy) >= KEPEKAAN_USAP * ms and abs(dyr) >= 0.8 * ms and abs(dx) <= 0.8 * abs(dy)
                        and dy * dyr > 0):
                    cmd = "DUDUK" if dy > 0 else "LOMPAT"
                    lawan = "LOMPAT" if cmd == "DUDUK" else "DUDUK"
                    if now >= tr.blok.get(cmd, 0.0):
                        tr.usap_dari = now
                        tr.blok[cmd] = now + 0.6
                        tr.blok[lawan] = now + 0.9
                        tr.tos_boleh, tr.tos_t0 = now + 1.0, None
                        tr.usap = (1 if dy > 0 else -1, now)
                        if aktif:
                            ev.append((cmd, dict(info)))
        # --- GULING: ujung telunjuk memutar satu lingkaran ---
        if tr.jenis == "tunjuk":
            q = tr.st
            if not tr.jalur or d(q, tr.jalur[-1][1:]) >= 0.15 * s:
                tr.jalur.append((now, q[0], q[1]))
            while tr.jalur and now - tr.jalur[0][0] > 1.8:
                tr.jalur.pop(0)
            if len(tr.jalur) >= 8 and now >= tr.blok.get("GULING", 0.0):
                tot, prev = 0.0, None
                for i in range(1, len(tr.jalur)):
                    a = math.atan2(tr.jalur[i][2] - tr.jalur[i - 1][2], tr.jalur[i][1] - tr.jalur[i - 1][1])
                    if prev is not None:
                        tot += jepit((a - prev + math.pi) % TAU - math.pi, -1.4, 1.4)
                    prev = a
                xs = [p_[1] for p_ in tr.jalur]
                ys = [p_[2] for p_ in tr.jalur]
                if (abs(tot) >= math.radians(GULING_SUDUT) and max(xs) - min(xs) >= 0.7 * s
                        and max(ys) - min(ys) >= 0.7 * s):
                    tr.jalur = []
                    tr.blok["GULING"] = now + 0.8
                    if aktif:
                        i2 = dict(info)
                        i2["arah"] = 1 if tot > 0 else -1
                        i2["pos"] = tr.st
                        ev.append(("GULING", i2))
            if tr.tunjuk_t0 is None:
                tr.tunjuk_t0 = now
        else:
            tr.jalur = []
            tr.tunjuk_t0 = None
        # --- MAKAN: kepalan digoyang kiri-kanan ---
        if tr.jenis == "kepal":
            if tr.kepal_t0 is None:
                tr.kepal_t0 = now
            xs = []
            for q in reversed(tr.hist):
                if q[0] < max(now - 1.2, tr.goyang_dari) or q[4] != "kepal":
                    break
                xs.append(q[1])
            xs.reverse()
            n = hitung_balik(xs, 0.3 * s)
            if n > tr.n_balik:
                ev.append(("kresek", dict(info)))
            tr.n_balik = n
            if n >= GOYANG_BALIK and now >= tr.blok.get("MAKAN", 0.0):
                tr.blok["MAKAN"] = now + 1.0
                tr.goyang_dari, tr.n_balik = now, 0
                if aktif:
                    ev.append(("MAKAN", dict(info)))
        else:
            tr.kepal_t0 = None
            tr.n_balik = 0
        # --- TOS: telapak terbuka ditahan diam di bagian bawah ---
        if tr.tos_kunci is not None and (tr.jenis != "buka" or d(tr.sp, tr.tos_kunci) > 1.2 * s):
            tr.tos_kunci = None
        if tr.jenis == "buka" and tr.sp[1] > 0.5 * h and now >= tr.tos_boleh and tr.tos_kunci is None:
            rec = [q for q in tr.hist if q[0] >= now - 0.3 and q[4] == "buka"]
            diam = len(rec) >= 3 and max(d((q[5], q[6]), tr.sp) for q in rec) < 0.3 * s
            if diam:
                if tr.tos_t0 is None:
                    tr.tos_t0 = now
                if now - tr.tos_t0 >= TOS_TAHAN:
                    tr.tos_t0 = None
                    tr.tos_kunci = tr.sp
                    if aktif:
                        ev.append(("TOS", dict(info)))
            else:
                tr.tos_t0 = None
        else:
            tr.tos_t0 = None
        return ev

    def laser(self, now):
        """Titik laser = ujung telunjuk tangan yang menunjuk minimal 0,2 detik (tetap ada 0,25 detik saat hilang)."""
        best = None
        for tr in self.jejak:
            if tr.jenis == "tunjuk" and tr.tunjuk_t0 is not None and now - tr.tunjuk_t0 >= 0.2:
                if best is None or tr.tunjuk_t0 < best.tunjuk_t0:
                    best = tr
        return None if best is None else best.st

    def tos_hint(self, now):
        for tr in self.jejak:
            if tr.tos_t0 is not None and now - tr.tos_t0 >= 0.15:
                return tr.sp
        return None


# ---------------------------------------------------------------------
# OYEN si kucing: otak & gerak
# ---------------------------------------------------------------------

class Oyen:
    def __init__(self, g, x, rng):
        self.g = g
        self.rng = rng
        self.x, self.alt, self.hadap = x, 0.0, 1
        self.aksi, self.t0, self.data = "duduk", 0.0, {"lama": 99}
        self.tujuan, self.rencana = x, None
        self.fase = 0.0
        self.mood = MOOD_AWAL
        self.antri = None
        self.diperintah = None
        self.gelembung = None
        self.kedip_t, self.kedip_sampai = 1.5, 0.0
        self.telinga_t, self.telinga_sampai, self.telinga_sisi = 3.0, 0.0, 0
        self.lihat = None
        self.idle_t0, self.idle_next = 0.0, 2.0
        self.riwayat = deque()
        self.pertama, self.gagal = True, False
        self.pop_t = -9.0
        self.seed = rng.uniform(0, 10)

    # ---------- dasar ----------
    def mulai(self, aksi, now, **data):
        duduk_lama = self.aksi in ("duduk", "tos", "jilat", "menguap", "abaikan", "dadah")
        duduk_baru = aksi in ("duduk", "tos", "jilat", "menguap", "abaikan", "dadah")
        if duduk_lama != duduk_baru or aksi in ("guling", "tidur") or self.aksi in ("guling", "tidur"):
            self.pop_t = now
        self.aksi, self.t0, self.data = aksi, now, data
        if aksi not in ("lompat", "terkam", "kaget"):
            self.alt = 0.0

    def bicara(self, teks, lama, now):
        self.gelembung = (teks, now + lama)

    def sibuk(self):
        return self.aksi in SIBUK

    def batas(self):
        g = self.g
        return g.x_bangku + 2.3 * g.S, g.w * 0.9 - 1.5 * g.S  # kepala tidak menutupi gelas di bangku

    def jalan_ke(self, x, now, lari=False, rencana=None):
        lo, hi = self.batas()
        self.tujuan = jepit(x, lo, hi)
        self.rencana = rencana
        a = "lari" if lari else "jalan"
        if self.aksi not in ("jalan", "lari"):
            self.mulai(a, now)
        else:
            self.aksi = a

    def titik_cakar(self):
        """Posisi layar kaki depan saat menerkam."""
        g = self.g
        return (self.x + self.hadap * 1.5 * g.S, g.lantai - (self.alt + 1.6) * g.S)

    def kepala_layar(self):
        g = self.g
        a = self.aksi
        if a in ("duduk", "tos", "jilat", "menguap", "abaikan", "dadah"):
            hx, hy = 0.0, -2.3
        elif a == "tidur":
            hx, hy = 0.95, -0.8
        elif a == "guling":
            hx, hy = 0.0, -1.2
        elif a == "makan":
            hx, hy = 1.3, -0.95
        elif a == "senggol":
            hx, hy = 0.55, -2.45
        else:
            hx, hy = 1.02, -2.1
        return (self.x + self.hadap * hx * g.S, g.lantai - (self.alt - hy) * g.S)

    # ---------- perintah ----------
    def perintah(self, cmd, info, now):
        g = self.g
        self.idle_t0 = now
        self.riwayat.append(now)
        while self.riwayat and now - self.riwayat[0] > 4.0:
            self.riwayat.popleft()
        if len(self.riwayat) > 3:
            self.mood -= MOOD_SPAM
            if self.rng.random() < 0.5 and not self.sibuk():
                self.bicara("HMPH!", 1.0, now)
            return "spam"
        if self.aksi == "tidur":
            self.antri = (cmd, info, now)
            self.mulai("kaget", now)
            self.bicara("!", 0.6, now)
            g.sfx("buka")
            return "bangun"
        if self.sibuk() or (self.aksi == "abaikan" and now - self.t0 < 0.6):
            if self.antri is None:
                self.antri = (cmd, info, now)
                return "antri"
            self.mood -= MOOD_SPAM * 0.5
            return "spam"
        return "ok" if self._jalankan(cmd, info, now) else "abaikan"

    def _jalankan(self, cmd, info, now):
        g = self.g
        S = g.S
        p = 0.35 + 0.65 * (max(0.0, self.mood) / 100.0) ** 0.7
        if self.pertama or self.gagal:
            p = 1.0
        self.pertama = False
        if self.rng.random() > p:
            self.gagal = True
            jenis = self.rng.choice(["bingung", "cuek", "jilat", "menguap"])
            teks = {"bingung": "MEONG?", "cuek": "HMPH!", "jilat": "...", "menguap": "HOAAM~"}[jenis]
            self.mulai("abaikan", now, jenis=jenis)
            self.bicara(teks, 1.4, now)
            self.rencana = None
            g.sfx("seri")
            return False
        self.gagal = False
        self.diperintah = cmd
        self.rencana = None
        lo, hi = self.batas()
        if cmd == "DUDUK":
            self.mulai("duduk", now, lama=3.0 if g.mode == "SIRKUS" else 5.0)
        elif cmd == "LOMPAT":
            dx = self.hadap * 1.0 * S
            if not lo <= self.x + dx <= hi:
                dx = -dx
                self.hadap = -self.hadap
            self.mulai("lompat", now, x0=self.x, dx=dx)
        elif cmd == "GULING":
            arah = info.get("arah", self.hadap)
            if not lo <= self.x + arah * 3.3 * S <= hi:
                arah = -arah
            self.hadap = arah
            self.mulai("guling", now, x0=self.x)
            g.sfx("goyang")
        elif cmd == "TOS":
            px, py = info["pos"]
            arah = 1 if px >= self.x else -1
            tx = px - arah * 0.95 * S
            if abs(tx - self.x) < 0.5 * S:
                self.hadap = arah
                self.mulai("tos", now, target=(px, py))
            else:
                self.jalan_ke(tx, now, lari=True, rencana=("tos", (px, py)))
        return True

    def _selesai(self, now):
        if self.antri is not None and now - self.antri[2] < 2.5:
            cmd, info, _ = self.antri
            self.antri = None
            self._jalankan(cmd, info, now)
            return
        self.antri = None
        self.mulai("diri", now)
        self.idle_next = now + self.rng.uniform(1.0, 2.5)

    def _sukses(self, nama):
        if self.diperintah == nama or nama in ("KEJAR", "MAKAN"):
            self.g.trik(nama)
            self.mood += MOOD_TRIK
            if self.diperintah == nama:
                self.diperintah = None

    def _sampai(self, now):
        g = self.g
        r, self.rencana = self.rencana, None
        if r is None:
            self.mulai("diri", now)
            self.idle_next = now + self.rng.uniform(1.0, 3.0)
            return
        if r[0] == "makan":
            cam = g.camilan
            if cam is None or not cam.lantai:
                self.mulai("diri", now)
                return
            self.hadap = 1 if cam.x >= self.x else -1
            self.mulai("makan", now)
        elif r[0] == "tos":
            px, py = r[1]
            self.hadap = 1 if px >= self.x else -1
            self.mulai("tos", now, target=(px, py))
        elif r[0] == "tidur":
            self.mulai("tidur", now)
            self.bicara("ZZZ...", 1.5, now)
        elif r[0] == "senggol":
            self.hadap = -1 if g.x_bangku < self.x else 1
            if g.gelas_siap():
                self.mulai("senggol", now)
            else:
                self.mulai("diri", now)

    def _kejar(self, las, now):
        g = self.g
        S = g.S
        lx, ly = las
        dx = lx - self.x
        alt_t = (g.lantai - ly) / S
        if self.aksi == "intai":
            if abs(dx) > 2.6 * S:
                arah = 1 if dx > 0 else -1
                self.jalan_ke(lx - arah * 1.4 * S, now, lari=True)
            return
        if abs(dx) > 2.0 * S:
            arah = 1 if dx > 0 else -1
            self.jalan_ke(lx - arah * 1.4 * S, now, lari=True)
            return
        if abs(dx) > 0.25 * S:
            self.hadap = 1 if dx > 0 else -1
        if alt_t <= JANGKAU_LASER:
            self.mulai("intai", now)
        else:
            if self.aksi != "duduk" or not self.data.get("lihat_atas"):
                self.mulai("duduk", now, lama=99, lihat_atas=True)
            g.laser_tinggi = now

    def _terkam(self, las, now):
        g = self.g
        S = g.S
        lx, ly = las
        arah = 1 if lx >= self.x else -1
        self.hadap = arah
        lo, hi = self.batas()
        x1 = jepit(lx - arah * 1.5 * S, lo, hi)
        pk = jepit((g.lantai - ly) / S - 1.6, 0.6, 3.6)
        self.mulai("terkam", now, x0=self.x, x1=x1, puncak=pk)
        g.sfx("tarik")

    def _iseng(self, now, ctx):
        g = self.g
        S = g.S
        self.idle_next = now + self.rng.uniform(2.5, 5.0)
        diam = now - self.idle_t0
        lo, hi = self.batas()
        if ctx.get("ulah") and diam > 7:
            pil = ["jilat", "menguap", "jalan"]
            if g.gelas_siap():
                pil += ["senggol", "senggol"]
            if diam > 16 and g.mode == "BEBAS":
                pil += ["tidur", "tidur"]
            c = self.rng.choice(pil)
            if c == "senggol":  # satu-satunya saat OYEN boleh sedekat ini dengan bangku
                self.jalan_ke(g.x_bangku + 1.9 * S, now, rencana=("senggol",))
                self.tujuan = g.x_bangku + 1.9 * S
            elif c == "tidur":  # cari tempat nyaman di tengah karpet dulu
                tx = jepit(g.w * self.rng.uniform(0.42, 0.62), lo, hi)
                if abs(tx - self.x) > 1.0 * S:
                    self.jalan_ke(tx, now, rencana=("tidur",))
                else:
                    self.mulai("tidur", now)
                    self.bicara("ZZZ...", 1.5, now)
            elif c == "jalan":
                self.jalan_ke(self.x + self.rng.uniform(-0.3, 0.3) * g.w, now)
            else:
                self.mulai(c, now)
            return
        r = self.rng.random()
        if r < 0.5:
            tx = jepit(self.x + self.rng.uniform(-0.3, 0.3) * g.w, lo, hi)
            if abs(tx - self.x) > 1.5 * S:
                self.jalan_ke(tx, now)
        elif r < 0.75 and g.mode != "SIRKUS":
            self.mulai("duduk", now, lama=self.rng.uniform(3.0, 6.0))

    # ---------- tiap frame ----------
    def update(self, dt, now, ctx):
        g = self.g
        S = g.S
        if now >= self.kedip_t:
            self.kedip_sampai = now + 0.13
            self.kedip_t = now + self.rng.uniform(2.2, 5.0)
        if now >= self.telinga_t:
            self.telinga_sampai = now + 0.2
            self.telinga_sisi = self.rng.randint(0, 1)
            self.telinga_t = now + self.rng.uniform(3.0, 7.0)
        if self.gelembung and now > self.gelembung[1]:
            self.gelembung = None
        lo, hi = self.batas()

        if ctx.get("tenang"):  # layar pilih / selesai: duduk manis di tengah
            tengah = ctx["tengah"]
            if self.aksi in ("jalan", "lari"):
                self._langkah(dt, now, ctx, lo, hi)
            elif abs(self.x - tengah) > 1.0 * S:
                self.rencana = None
                self.jalan_ke(tengah, now)
            elif ctx.get("dadah"):
                if self.aksi != "dadah":
                    self.mulai("dadah", now)
            elif self.aksi not in ("duduk", "jilat", "menguap"):
                self.mulai("duduk", now, lama=99)
            elif self.aksi in ("jilat", "menguap") and now - self.t0 >= LAMA[self.aksi]:
                self.mulai("duduk", now, lama=99)
            elif self.aksi == "duduk" and now >= self.idle_next:
                self.idle_next = now + self.rng.uniform(4.0, 7.0)
                if self.rng.random() < 0.5:
                    self.mulai(self.rng.choice(["jilat", "menguap"]), now)
        else:
            a = self.aksi
            if a in BISA_DISELA:
                cam = ctx.get("camilan")
                las = ctx.get("laser")
                makan = self.rencana is not None and self.rencana[0] == "makan"
                if cam is not None and cam.lantai and not makan:
                    if a == "tidur":
                        self.mulai("kaget", now)
                        self.bicara("!", 0.6, now)
                    else:
                        arah = 1 if cam.x >= self.x else -1
                        self.jalan_ke(cam.x - arah * 1.25 * S, now, lari=True, rencana=("makan",))
                        if self.rng.random() < 0.02:
                            self.bicara("NYAM?", 0.8, now)
                elif las is not None and not makan:
                    if a == "tidur":
                        self.mulai("kaget", now)
                        self.bicara("!", 0.6, now)
                    elif not (self.rencana and self.rencana[0] == "tos"):
                        self._kejar(las, now)
                elif ctx.get("tos") is not None and a in ("diri", "jalan", "duduk") and self.rencana is None:
                    tx = ctx["tos"][0]
                    if abs(tx - self.x) > 1.6 * S:
                        arah = 1 if tx >= self.x else -1
                        self.jalan_ke(tx - arah * 0.95 * S, now)
            self._langkah(dt, now, ctx, lo, hi)
        self.mood = jepit(self.mood, 0.0, 100.0)

    def _langkah(self, dt, now, ctx, lo, hi):
        g = self.g
        S = g.S
        a = self.aksi
        ta = now - self.t0
        dat = self.data
        if a in ("jalan", "lari"):
            v = (7.5 if a == "lari" else 3.4) * S
            dx = self.tujuan - self.x
            if abs(dx) <= v * dt + 0.5:
                self.x = self.tujuan
                self._sampai(now)
            else:
                self.hadap = 1 if dx > 0 else -1
                self.x += self.hadap * v * dt
                self.fase += dt * (15.0 if a == "lari" else 9.0)
        elif a == "lompat":
            t_a, t_air = 0.18, 0.6
            if ta < t_a:
                self.alt = 0.0
            elif ta < t_a + t_air:
                if not dat.get("naik"):
                    dat["naik"] = True
                    g.sfx("pantul")
                    g.debu(self.x, 6)
                u = (ta - t_a) / t_air
                self.alt = 2.8 * 4 * u * (1 - u)
                self.x = jepit(dat["x0"] + dat["dx"] * u, min(lo, dat["x0"]), max(hi, dat["x0"]))
            else:
                self.alt = 0.0
                if not dat.get("darat"):
                    dat["darat"] = True
                    g.sfx("taruh")
                    g.debu(self.x, 10)
                    self._sukses("LOMPAT")
                if ta >= LAMA["lompat"]:
                    self._selesai(now)
        elif a == "guling":
            if 0.15 <= ta < 1.0:
                u = (ta - 0.15) / 0.85
                self.x = jepit(dat["x0"] + self.hadap * 3.3 * S * u, min(lo, dat["x0"]), max(hi, dat["x0"]))
            if ta >= 1.0 and not dat.get("ok"):
                dat["ok"] = True
                g.debu(self.x, 8)
                self._sukses("GULING")
            if ta >= LAMA["guling"]:
                self._selesai(now)
        elif a == "intai":
            las = ctx.get("laser")
            if las is None:
                self.mulai("diri", now)
            elif abs(las[0] - self.x) > 2.6 * S:
                self._kejar(las, now)
            elif ta >= LAMA["intai"]:
                self._terkam(las, now)
        elif a == "terkam":
            u = min(1.0, ta / LAMA["terkam"])
            self.x = dat["x0"] + (dat["x1"] - dat["x0"]) * (1 - (1 - u) ** 2)
            pk = dat["puncak"]
            if u < 0.55:
                self.alt = pk * math.sin(math.pi / 2 * u / 0.55)
            else:
                self.alt = pk * math.cos(math.pi / 2 * (u - 0.55) / 0.45)
            if u >= 0.55 and not dat.get("cek"):
                dat["cek"] = True
                las = ctx.get("laser")
                cakar = self.titik_cakar()
                if las is not None and d(las, cakar) < 1.6 * S:
                    dat["dapat"] = True
                    self.mood += 3
                    g.tangkap(cakar)
                    self._sukses("KEJAR")
            if u >= 1.0:
                self.alt = 0.0
                g.debu(self.x, 8)
                if not dat.get("dapat"):
                    g.popup("MELESET!", self.x, g.lantai - 3.6 * S, (200, 200, 255), 0.8)
                self._selesai(now)
        elif a == "tos":
            if ta >= 0.32 and not dat.get("kena"):
                dat["kena"] = True
                self.mood += MOOD_TOS
                g.tos_kena(self.titik_tos())
                self._sukses("TOS")
            if ta >= LAMA["tos"]:
                self._selesai(now)
        elif a == "makan":
            if not dat.get("mulai"):
                dat["mulai"] = True
                self.mood += MOOD_CAMILAN
                g.sfx("makan")
                self._sukses("MAKAN")
            if ta - dat.get("remah", 0.0) >= 0.22:
                dat["remah"] = ta
                g.remah(self.x + self.hadap * 1.45 * S, g.lantai - 0.6 * S)
            if ta >= LAMA["makan"]:
                g.camilan = None
                g.hati_burst(self.kepala_layar())
                self.bicara("NYAM!", 1.0, now)
                self._selesai(now)
        elif a == "duduk":
            if ta >= 0.25 and not dat.get("ok"):
                dat["ok"] = True
                self._sukses("DUDUK")
            if dat.get("lihat_atas") and ctx.get("laser") is None:
                self.mulai("diri", now)
            elif ta >= dat.get("lama", 3.0):
                self.mulai("diri", now)
                self.idle_next = now + self.rng.uniform(1.0, 2.5)
        elif a == "senggol":
            if ta >= 0.8 and not dat.get("dorong"):
                dat["dorong"] = True
                g.gelas_jatuh(self.hadap)
            if ta >= LAMA["senggol"]:
                self.bicara("UPS!", 1.0, now)
                self._selesai(now)
        elif a == "kaget":
            self.alt = 0.6 * math.sin(math.pi * min(1.0, ta / LAMA["kaget"]))
            if ta >= LAMA["kaget"]:
                self.alt = 0.0
                self._selesai(now)
        elif a in ("jilat", "menguap", "abaikan"):
            if ta >= LAMA[a]:
                self._selesai(now)
        elif a == "diri":
            if now >= self.idle_next:
                self._iseng(now, ctx)

    def titik_tos(self):
        g = self.g
        tx, ty = self.data.get("target", (self.x, g.lantai - 3.0 * g.S))
        lx, ly = self._lokal(tx, ty)
        bh = (0.3, -1.5)
        dx, dy = lx - bh[0], ly - bh[1]
        L = math.hypot(dx, dy)
        if L > 1.9:
            lx, ly = bh[0] + dx / L * 1.9, bh[1] + dy / L * 1.9
        return (self.x + self.hadap * lx * g.S, g.lantai + ly * g.S)

    def _lokal(self, sx, sy):
        g = self.g
        return ((sx - self.x) / g.S * self.hadap, (sy - (g.lantai - self.alt * g.S)) / g.S)

    # ---------- gambar ----------
    def ekspresi(self, now):
        ek = {"mata": "buka", "mulut": "w", "lihat": (0.0, 0.0), "putar": 0.0, "telinga": (0.0, 0.0),
              "pipi": self.mood >= 70}
        if self.lihat is not None:
            hx, hy = self.kepala_layar()
            vx, vy = self.lihat[0] - hx, self.lihat[1] - hy
            L = math.hypot(vx, vy)
            if L > 1:
                ek["lihat"] = (jepit(vx / L * self.hadap * 1.2, -1, 1), jepit(vy / L * 1.2, -1, 1))
        if now < self.telinga_sampai:
            ek["telinga"] = (0.35, 0.0) if self.telinga_sisi == 0 else (0.0, 0.35)
        if self.mood < 30:
            ek["telinga"] = (0.4, 0.4)
        return ek

    def gambar(self, img, now):
        g = self.g
        S = g.S
        a, ta = self.aksi, now - self.t0
        ek = self.ekspresi(now)
        K = Kanvas()
        rot, pivot, sq = 0.0, (0.0, -1.0), [1.0, 1.0]
        kib = math.sin(now * 2.3 + self.seed)
        nap = 0.018 * math.sin(now * TAU / 2.4)
        lebar_bayang = 1.5
        dat = self.data
        if a in ("duduk", "tos", "jilat", "menguap", "abaikan", "dadah"):
            o = dict(kibas=kib, napas=nap, hc=(0.0, -2.3), ht=0.06 * math.sin(now * 0.8 + self.seed), ek=ek)
            if a == "duduk":
                if dat.get("lihat_atas"):
                    ek["lihat"] = (ek["lihat"][0], -1.0)
                    o["ht"] = -0.1
                    o["kibas"] = math.sin(now * 7)
            elif a == "tos":
                ek.update(mata="senang", mulut="buka", pipi=True)
                tx, ty = self._lokal(*self.titik_tos())
                k = jepit(ta / 0.3, 0, 1) if ta < 0.6 else jepit(1 - (ta - 0.6) / 0.4, 0, 1)
                k = k * k * (3 - 2 * k)
                o["angkat"] = (0.24 + (tx - 0.24) * k, -0.3 + (ty + 0.3) * k)
            elif a == "jilat":
                ek.update(mata="tutup", mulut="lidah")
                o["ht"] = 0.12
                o["angkat"] = (0.16 + 0.03 * math.sin(ta * 12), -1.98 + 0.05 * math.sin(ta * 12))
                o["bantalan"] = False
            elif a == "menguap":
                k = math.sin(math.pi * jepit(ta / LAMA["menguap"], 0, 1))
                ek.update(mata="tutup", mulut="lebar" if k > 0.35 else "w", telinga=(0.25 * k, 0.25 * k))
                o["ht"] = -0.15 * k
                o["napas"] = 0.06 * k
            elif a == "abaikan":
                j = dat.get("jenis", "bingung")
                if j == "bingung":
                    ek.update(mulut="buka")
                    o["ht"] = 0.3
                elif j == "cuek":
                    ek.update(mata="kesal", putar=-1.0, telinga=(0.3, 0.3))
                    o["ht"] = -0.12
                elif j == "jilat":
                    ek.update(mata="tutup", mulut="lidah")
                    o["angkat"] = (0.16 + 0.03 * math.sin(ta * 12), -1.98)
                    o["bantalan"] = False
                else:
                    ek.update(mata="tutup", mulut="lebar")
                    o["ht"] = -0.15
            elif a == "dadah":
                ek.update(mata="senang", mulut="buka", pipi=True)
                o["angkat"] = (1.0 + 0.25 * math.sin(now * 7), -2.75)
            pose_duduk(K, o)
            lebar_bayang = 1.25
        elif a == "guling":
            ek.update(mata="senang", mulut="buka")
            if ta < 0.15:
                k = ta / 0.15
                sq = [1 + 0.1 * k, 1 - 0.12 * k]
            elif ta < 1.0:
                rot = TAU * (ta - 0.15) / 0.85
            else:
                k = 1 - (ta - 1.0) / 0.15
                sq = [1 + 0.1 * k, 1 - 0.12 * k]
            pivot = (0.0, -0.95)
            pose_bola(K, dict(ek=ek))
            lebar_bayang = 1.1
        elif a == "tidur":
            ek.update(mata="tutup", telinga=(0.15, 0.15))
            pose_tidur(K, dict(ek=ek, napas=0.04 * math.sin(now * TAU / 3.2), kibas=0.3 * math.sin(now * 0.8)))
            lebar_bayang = 1.6
        else:
            o = dict(bc=(0.0, -1.3), bay=0.62 * (1 + nap), hc=(1.02, -2.1), ht=0.05 * math.sin(now * 0.7),
                     ek=ek, kibas=kib, ekor="naik",
                     kaki={"dd": (0.72, 0.0), "dj": (0.87, 0.0), "bd": (-0.62, 0.0), "bj": (-0.47, 0.0)})
            if a in ("jalan", "lari"):
                f = self.fase
                amp, lift = (0.3, 0.24) if a == "jalan" else (0.48, 0.36)

                def kk(base, off):
                    ph = f + off
                    return (base + amp * math.sin(ph), -lift * max(0.0, math.cos(ph)))
                o["kaki"] = {"dd": kk(0.72, 0), "bj": kk(-0.47, 0), "dj": kk(0.87, math.pi), "bd": kk(-0.62, math.pi)}
                bob = (0.06 if a == "jalan" else 0.12) * abs(math.sin(f))
                o["bc"] = (0.0, -1.3 - bob)
                o["hc"] = (1.02, -2.1 - bob * 0.8)
                ek["putar"] = 0.45
                if a == "lari":
                    o.update(bax=1.28, bay=0.58, ekor="lurus", kibas=0.5 * math.sin(f * 0.5))
                    if g.laser_ada:
                        ek["mata"] = "fokus"
            elif a == "diri":
                ek["putar"] = 0.15 * math.sin(now * 0.5 + self.seed)
            elif a in ("lompat", "kaget"):
                if a == "lompat":
                    t_a, t_air = 0.18, 0.6
                    ek.update(mata="senang", mulut="buka")
                    if ta < t_a:
                        k = math.sin(math.pi / 2 * ta / t_a)
                        sq = [1 + 0.1 * k, 1 - 0.14 * k]
                    elif ta < t_a + t_air:
                        u = (ta - t_a) / t_air
                        rot = -0.32 * (1 - 2 * u)
                        pivot = (0.0, -1.3)
                        o["kaki"] = {"dd": (1.15, -0.75), "dj": (1.3, -0.85), "bd": (-1.05, -0.5), "bj": (-0.9, -0.58)}
                        o["ekor"] = "lurus"
                        sq = [0.94, 1.08] if u < 0.4 else [1.0, 1.0]
                    else:
                        k = math.sin(math.pi * jepit((ta - t_a - t_air) / (LAMA["lompat"] - t_a - t_air), 0, 1))
                        sq = [1 + 0.12 * k, 1 - 0.15 * k]
                else:
                    ek.update(mata="kaget", mulut="buka", telinga=(-0.2, -0.2))
                    ek["putar"] = 0.0
            elif a == "intai":
                wig = 0.07 * math.sin(ta * 38)
                o.update(bc=(0.0, -1.0), br=0.1, hc=(1.14, -1.6), ekor="rendah", kibas=math.sin(ta * 20))
                o["kaki"] = {"dd": (0.82, 0.0), "dj": (0.97, 0.0), "bd": (-0.6 + wig, 0.0), "bj": (-0.45 + wig, 0.0)}
                ek.update(mata="fokus", telinga=(-0.15, -0.15), putar=0.4)
            elif a == "terkam":
                u = jepit(ta / LAMA["terkam"], 0, 1)
                rot = -0.4 * (1 - u / 0.55) if u < 0.55 else 0.45 * (u - 0.55) / 0.45
                pivot = (0.0, -1.3)
                o["kaki"] = {"dd": (1.5, -1.45), "dj": (1.62, -1.6), "bd": (-1.45, -0.55), "bj": (-1.3, -0.62)}
                o.update(ekor="lurus", bax=1.3, bay=0.56)
                ek.update(mata="fokus", mulut="buka", putar=0.5)
                if dat.get("dapat"):
                    ek["mata"] = "senang"
            elif a == "makan":
                o.update(hc=(1.3, -0.95), ht=0.25, kibas=math.sin(now * 6))
                ek.update(mata="senang", mulut="buka" if int(ta / 0.15) % 2 else "w", putar=0.3)
            elif a == "senggol":  # badan sedikit berdiri, kaki depan menjulur ke gelas, kepala mundur
                k = jepit((ta - 0.4) / 0.4, 0, 1) if ta < 0.8 else jepit(1 - (ta - 0.9) / 0.4, 0, 1)
                k = k * k * (3 - 2 * k)
                o["kaki"] = dict(o["kaki"])
                o["kaki"]["dd"] = (0.72 + 1.08 * k, -1.95 * k)
                o.update(bc=(0.0, -1.3 - 0.15 * k), br=-0.15 * k, hc=(1.02 - 0.47 * k, -2.1 - 0.35 * k))
                if ta < 0.8:
                    ek.update(mata="ngantuk", putar=0.0)
                else:
                    ek.update(mata="kaget" if ta < 1.05 else "senang", mulut="buka")
            pose_samping(K, o)
        # transisi: memantul sedikit (squash) saat ganti pose
        kp = now - self.pop_t
        if 0 <= kp < 0.18 and a not in ("lompat", "guling"):
            k = math.sin(math.pi * kp / 0.18)
            sq = [sq[0] * (1 + 0.07 * k), sq[1] * (1 - 0.09 * k)]
        if now < self.kedip_sampai and ek.get("mata") in ("buka", "fokus"):
            ek["mata"] = "kedip"
        X, Y = self.x, g.lantai - self.alt * S
        k_b = 1.0 / (1.0 + 0.35 * self.alt)
        bayangan(img, self.x, g.lantai + 0.05 * S, lebar_bayang * S * k_b, 0.22 * S * k_b, 0.42 * k_b)
        K.gambar(img, X, Y, S, self.hadap, rot, pivot, sq)


# ---------------------------------------------------------------------
# Camilan & gelas
# ---------------------------------------------------------------------

class Camilan:
    def __init__(self, x0, y0, x1, y1, now, tinggi):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.t0 = now
        self.tinggi = tinggi
        self.x, self.y = x0, y0
        self.lantai = False
        self.sudut = 0.0

    def update(self, now, dt, g):
        if self.lantai:
            return
        u = min(1.0, (now - self.t0) / 0.75)
        self.x = self.x0 + (self.x1 - self.x0) * u
        self.y = self.y0 + (self.y1 - self.y0) * u - self.tinggi * 4 * u * (1 - u)
        self.sudut += dt * 11
        if u >= 1.0:
            self.lantai = True
            self.sudut = 0.0
            g.sfx("taruh")
            g.debu(self.x, 4)


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class Kucing(Game):
    NAME = "KUCING"
    HELP = ["KUCING: telapak cepat ke BAWAH = DUDUK, ke ATAS = LOMPAT | putar telunjuk = GULING | tunjuk = laser KEJAR",
            "Tahan telapak diam di bawah = TOS | kepal + goyang kiri-kanan = camilan | mood jelek = OYEN cuek"]
    TOAST = "KUCING PENURUT: ajari OYEN trik dengan gerakan tangan!"

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.rng = random.Random()
        self.lantai_cache = {}
        self.S, self.lantai = UKURAN * self.h, LANTAI * self.h
        self.reset(0.0)

    # ---------- status ----------
    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state, self.t0 = "pilih", now
        self.mode = None
        self.now = now
        self.gestur = Gestur()
        self.x_bangku = 0.085 * self.w
        self.oyen = Oyen(self, self.w / 2, self.rng)
        self.partikel, self.popups = [], []
        self.camilan = None
        self.camilan_t = -9.0
        self.gelas = {"state": "siap", "t": now}
        self.skor, self.trik_n, self.beruntun, self.beruntun_maks = 0, 0, 0, 0
        self.sisa = LAMA_SIRKUS
        self.kartu, self.kartu_n, self.kartu_jeda = None, 0, now + 1.0
        self.terakhir = None
        self.t_tangan = now
        self.jeda = False
        self.laser_ada = False
        self.laser_tinggi = -9.0
        self.laser_jejak = deque(maxlen=8)
        self.new_best = False
        self.kilat = None
        self.zzz_t = now
        self.kresek_t = -9.0

    def buttons(self, w, h):
        s = ui_scale(w)
        top = self.top
        if self.state == "pilih":
            return self.center_buttons(["KUCING:SIRKUS", "KUCING:BEBAS"], w, h, (top + 282 * s) / h, bw=250, bh=60)
        if self.state == "selesai":
            return self.center_buttons(["KUCING:MAIN LAGI", "KUCING:GANTI MODE"], w, h, 0.47, bw=250, bh=58)
        if self.state in ("main", "siap") and self.mode == "BEBAS":
            return [("KUCING:SELESAI", (int(w - 186 * s), int(top + 12 * s), int(w - 16 * s), int(top + 56 * s)))]
        return []

    def click(self, label, now):
        if label == "KUCING:SIRKUS":
            self._mulai("SIRKUS", now)
        elif label == "KUCING:BEBAS":
            self._mulai("BEBAS", now)
        elif label == "KUCING:MAIN LAGI":
            self._mulai(self.mode or "SIRKUS", now)
        elif label in ("KUCING:GANTI MODE", "KUCING:SELESAI"):
            self.reset(now)

    def _mulai(self, mode, now):
        self.reset(now)
        self.mode = mode
        self.state, self.t0 = "siap", now
        self.oyen.mulai("diri", now)
        self.oyen.idle_t0 = now
        self.oyen.idle_next = now + 3.0
        self.sfx("pilih")

    # ---------- dipanggil OYEN ----------
    def trik(self, nama):
        now = self.now
        hx, hy = self.oyen.kepala_layar()
        s = ui_scale(self.w)
        for _ in range(10):
            a = self.rng.uniform(0, TAU)
            v = self.rng.uniform(0.25, 0.6) * self.h
            self._p("bintang", hx, hy, math.cos(a) * v, math.sin(a) * v - 0.2 * self.h, 0.8, self.rng.uniform(9, 16) * s,
                    (60, 230, 255), g=0.6 * self.h)
        if self.state != "main":
            return
        if self.mode == "BEBAS":
            kata = {"KEJAR": "TANGKAP!", "TOS": None, "MAKAN": None}.get(
                nama, self.rng.choice(["PINTAR!", "HEBAT!", "BAGUS!"]))  # TOS & MAKAN sudah punya tulisan sendiri
            if kata:
                self.popup(kata, hx, hy - 1.75 * self.S, WARNA_PERINTAH.get(nama, (255, 255, 255)), 1.0)
            self.sfx("benar")
            self.trik_n += 1
            if self.rng.random() < 0.3:
                self.oyen.bicara("MEONG!", 0.9, now)
            return
        k = self.kartu
        if k is None or k["selesai"] or k["langkah"][k["i"]] != nama:
            if nama not in ("KEJAR", "MAKAN"):
                self.popup("BUKAN ITU!" if k is not None and not k["selesai"] else "PINTAR!", hx,
                           hy - 1.75 * self.S, (200, 200, 220), 0.8)
            return
        k["i"] += 1
        self.sfx("benar")
        if k["i"] < len(k["langkah"]):
            self.popup("LANJUT!", hx, hy - 1.75 * self.S, (120, 255, 120), 1.0)
            return
        k["selesai"] = True
        self.beruntun += 1
        self.beruntun_maks = max(self.beruntun_maks, self.beruntun)
        self.trik_n += len(k["langkah"])
        sisa = max(0.0, k["batas"] - k["umur"]) / k["batas"]
        mult = 1 + 0.25 * (min(self.beruntun, 5) - 1)
        poin = int(round((100 + 100 * sisa) * len(k["langkah"]) * (1.5 if len(k["langkah"]) > 1 else 1.0)
                         * mult / 10.0)) * 10
        self.skor += poin
        self.popup(f"+{poin}", hx, hy - 1.75 * self.S, (60, 230, 255), 1.3)
        if self.beruntun >= 2:
            self.popup(f"COMBO x{self.beruntun}", self.w / 2, self.top + 264 * s, (90, 200, 255), 1.0, naik=0)
            if self.beruntun >= 3:
                self.sfx("combo")
        self.kartu_jeda = now + 1.0
        if self.rng.random() < 0.35:
            self.oyen.bicara("MEONG!", 0.9, now)

    def tangkap(self, pos):
        self.sfx("tangkap")
        for _ in range(14):
            a = self.rng.uniform(0, TAU)
            v = self.rng.uniform(0.2, 0.5) * self.h
            self._p("bulat", pos[0], pos[1], math.cos(a) * v, math.sin(a) * v, 0.5, 6, (80, 80, 255), g=0.3 * self.h)

    def tos_kena(self, pos):
        self.sfx("pukul")
        self.kilat = (pos, self.now)
        self.popup("TOS!", pos[0], pos[1] - 0.8 * self.S, (60, 205, 255), 1.3)
        for _ in range(12):
            a = self.rng.uniform(0, TAU)
            v = self.rng.uniform(0.3, 0.7) * self.h
            self._p("bintang", pos[0], pos[1], math.cos(a) * v, math.sin(a) * v, 0.6, 12 * ui_scale(self.w),
                    (60, 230, 255), g=0.4 * self.h)

    def hati_burst(self, pos):
        for _ in range(6):
            self._p("hati", pos[0] + self.rng.uniform(-0.5, 0.5) * self.S, pos[1], self.rng.uniform(-0.05, 0.05) * self.h,
                    -self.rng.uniform(0.12, 0.25) * self.h, 1.3, self.rng.uniform(10, 16) * ui_scale(self.w), PIPI)

    def debu(self, x, n):
        for _ in range(n):
            sg = self.rng.choice((-1, 1))
            self._p("debu", x + sg * self.rng.uniform(0.2, 1.0) * self.S, self.lantai,
                    sg * self.rng.uniform(0.05, 0.2) * self.h, -self.rng.uniform(0.02, 0.08) * self.h, 0.5,
                    self.rng.uniform(5, 10) * ui_scale(self.w), (225, 225, 235))

    def remah(self, x, y):
        for _ in range(3):
            self._p("bulat", x, y, self.rng.uniform(-0.15, 0.15) * self.h, -self.rng.uniform(0.05, 0.2) * self.h, 0.5,
                    self.rng.uniform(2, 4) * ui_scale(self.w), (70, 140, 210), g=1.2 * self.h)

    def gelas_siap(self):
        return self.gelas["state"] == "siap"

    def gelas_jatuh(self, arah):
        S = self.S
        self.gelas.update(state="jatuh", x=self.x_bangku, y=self.lantai - 1.75 * S - 0.3 * S, vx=arah * 1.2 * S,
                          vy=-1.6 * S, sudut=0.0, putar=arah * 9.0, t=self.now, pantul=0)
        self.sfx("lempar")

    def popup(self, teks, x, y, warna, ukuran=1.0, naik=50):
        self.popups.append((teks, x, y, self.now, warna, ukuran, naik))

    def _p(self, jenis, x, y, vx, vy, umur, ukuran, warna, g=0.0):
        self.partikel.append([jenis, x, y, vx, vy, self.now, umur, ukuran, warna, g, self.rng.uniform(-3, 3)])

    # ---------- kartu SIRKUS ----------
    def _kartu_baru(self, now):
        self.kartu_n += 1
        if self.kartu_n <= 2:
            pil = [c for c in ("DUDUK", "LOMPAT") if c != self.terakhir]
            langkah = (self.rng.choice(pil),)
        elif self.kartu_n >= 4 and self.rng.random() < PELUANG_GANDA:
            langkah = self.rng.choice(GANDA)
        else:
            pil = [c for c in PERINTAH if c != self.terakhir]
            bobot = [3 if c in ("DUDUK", "LOMPAT") else 2 for c in pil]
            langkah = (self.rng.choices(pil, bobot)[0],)
        self.terakhir = langkah[-1]
        self.kartu = {"langkah": langkah, "i": 0, "umur": 0.0, "batas": WAKTU_KARTU * (1.5 if len(langkah) > 1 else 1.0),
                      "selesai": False, "t0": now}
        self.sfx("pilih")

    # ---------- tiap frame ----------
    def update(self, hands, labels, now, dt, w, h):
        if (w, h) != (self.w, self.h):
            self.oyen.x *= w / max(1, self.w)
            self.oyen.tujuan *= w / max(1, self.w)
            self.w, self.h = w, h
            self.x_bangku = 0.085 * w
            self.S, self.lantai = UKURAN * h, LANTAI * h
            lo, hi = self.oyen.batas()
            self.oyen.x = jepit(self.oyen.x, lo, hi)
        self.S, self.lantai = UKURAN * h, LANTAI * h
        dt = min(max(dt, 0.0), 0.05)
        self.now = now
        if hands:
            self.t_tangan = now
        aktif = self.state == "main"
        ev = self.gestur.update(hands, now, w, h, aktif)

        if self.state == "siap" and now - self.t0 >= 2.8:
            self.state, self.t0 = "main", now
            self.oyen.idle_t0 = now
            self.kartu_jeda = now + 0.3
            self.sfx("hitung")
        self.jeda = self.state == "main" and now - self.t_tangan > 1.5

        if self.state == "main":
            for cmd, info in ev:
                self._perintah(cmd, info, now)
            if self.mode == "SIRKUS":
                if not self.jeda:
                    self.sisa -= dt
                    self.oyen.mood -= MOOD_TURUN * dt
                    if self.kartu is not None and not self.kartu["selesai"]:
                        self.kartu["umur"] += dt
                        if self.kartu["umur"] >= self.kartu["batas"]:
                            self.kartu["selesai"] = True
                            self.kartu["habis"] = True
                            self.beruntun = 0
                            self.popup("WAKTU HABIS", w / 2, self.top + 262 * ui_scale(w), (120, 120, 255), 0.9,
                                       naik=0)
                            self.sfx("lewat")
                            self.kartu_jeda = now + 1.0
                    if (self.kartu is None or self.kartu["selesai"]) and now >= self.kartu_jeda:
                        self._kartu_baru(now)
                if self.sisa <= 0:
                    self.sisa = 0
                    self.state, self.t0 = "selesai", now
                    self.new_best = self.scores.submit("kucing", self.skor)
                    self.sfx("menang")
                    self.oyen.antri = None

        # laser
        las = self.gestur.laser(now) if self.state == "main" else None
        self.laser_ada = las is not None
        if las is not None:
            self.laser_jejak.append((now, las))
            self.oyen.idle_t0 = now  # sedang diajak main laser: jangan berulah
        # camilan
        if self.camilan is not None:
            self.camilan.update(now, dt, self)
        tenang = self.state in ("pilih", "selesai")
        ctx = {"laser": las, "camilan": self.camilan, "tos": self.gestur.tos_hint(now) if aktif else None,
               "ulah": self.state == "main", "tenang": tenang, "tengah": w / 2, "dadah": self.state == "selesai"}
        self.oyen.lihat = las if las is not None else ((self.camilan.x, self.camilan.y) if self.camilan else None)
        if self.oyen.lihat is None and ctx["tos"] is not None:
            self.oyen.lihat = ctx["tos"]
        self.oyen.update(dt, now, ctx)
        self._gelas(dt, now)
        if self.oyen.aksi == "tidur" and now - self.zzz_t > 0.9:
            self.zzz_t = now
            hx, hy = self.oyen.kepala_layar()
            self._p("z", hx + self.oyen.hadap * 0.5 * self.S, hy - 0.6 * self.S, 0.04 * h * self.oyen.hadap,
                    -0.07 * h, 2.0, 1.0, (255, 255, 255))
        if self.state == "selesai" and self.rng.random() < 0.08:
            self._p("hati", self.rng.uniform(0.3, 0.7) * w, h * 0.95, self.rng.uniform(-0.03, 0.03) * h,
                    -self.rng.uniform(0.15, 0.3) * h, 2.0, self.rng.uniform(10, 18) * ui_scale(w), PIPI)
        # partikel
        keep = []
        for p in self.partikel:
            p[4] += p[9] * dt
            p[1] += p[3] * dt
            p[2] += p[4] * dt
            if now - p[5] < p[6]:
                keep.append(p)
        self.partikel = keep[-160:]
        self.popups = [pp for pp in self.popups if now - pp[3] < 1.1]

    def _perintah(self, cmd, info, now):
        s = ui_scale(self.w)
        x, y = info["pos"]
        if cmd == "kresek":
            self.sfx("goyang")
            if now - self.kresek_t > 1.2:
                self.popup("KRESEK!", x + 1.5 * info["s"], y - 0.3 * info["s"], (150, 210, 250), 0.6)
            self.kresek_t = now
            return
        warna = WARNA_PERINTAH.get(cmd, (255, 255, 255))
        if cmd == "MAKAN":
            if now - self.camilan_t < JEDA_CAMILAN or self.camilan is not None:
                self.popup("TUNGGU...", x, y - 1.2 * info["s"], (200, 200, 220), 0.7)
                return
            self.camilan_t = now
            o = self.oyen
            lo, hi = o.batas()
            tx = jepit(o.x + o.hadap * 1.9 * self.S, lo + 0.5 * self.S, hi)
            if abs(tx - o.x) < 1.2 * self.S:
                tx = jepit(o.x - o.hadap * 1.9 * self.S, lo + 0.5 * self.S, hi)
            self.camilan = Camilan(x, y, tx, self.lantai - 0.12 * self.S, now, 0.22 * self.h)
            self.popup("CAMILAN!", x, y - 1.6 * info["s"], warna, 0.9)
            self.sfx("lempar")
            o.idle_t0 = now
            return
        if cmd != "TOS":  # TOS sudah punya cincin + tulisan "TOS!" saat ditepuk
            self.popup(cmd + "!", x, y - 1.2 * info["s"], warna, 1.0)
        self.sfx("pilih")
        hasil = self.oyen.perintah(cmd, info, now)
        if hasil == "spam":
            self.popup("SABAR!", self.oyen.x, self.lantai - 4.0 * self.S, (150, 150, 255), 0.8)

    def _gelas(self, dt, now):
        gl = self.gelas
        S = self.S
        if gl["state"] == "jatuh":
            gl["vy"] += 28 * S * dt
            gl["x"] += gl["vx"] * dt
            gl["y"] += gl["vy"] * dt
            gl["sudut"] += gl["putar"] * dt
            dasar = self.lantai - 0.22 * S
            if gl["y"] >= dasar and gl["vy"] > 0:
                gl["y"] = dasar
                if gl["pantul"] == 0:
                    self.sfx("kaleng")
                    self.popup("KLONTANG!", gl["x"], dasar - 1.0 * S, (230, 230, 240), 0.8)
                    self.debu(gl["x"], 5)
                gl["pantul"] += 1
                gl["vy"] *= -0.35
                gl["vx"] *= 0.6
                gl["putar"] *= 0.5
                if abs(gl["vy"]) < 1.5 * S:
                    gl["vy"] = gl["vx"] = gl["putar"] = 0.0
                    gl["sudut"] = math.copysign(math.pi / 2, gl["sudut"] or 1.0)
                    gl["state"], gl["t"] = "lantai", now
        elif gl["state"] == "lantai" and now - gl["t"] > 5.0:
            gl["state"], gl["t"] = "hilang", now
        elif gl["state"] == "hilang" and now - gl["t"] > 2.0:
            gl["state"], gl["t"] = "siap", now
            for _ in range(8):
                a = self.rng.uniform(0, TAU)
                self._p("bintang", self.x_bangku, self.lantai - 2.1 * S, math.cos(a) * 0.1 * self.h,
                        math.sin(a) * 0.1 * self.h, 0.6, 8 * ui_scale(self.w), (255, 255, 255))

    # ---------- gambar ----------
    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        self._lantai(img)
        if self.mode == "SIRKUS" and self.state in ("siap", "main"):
            self._bendera(img, now)
        self._bangku(img, now)
        if self.camilan is not None:
            c = self.camilan
            k = 1.0
            if self.oyen.aksi == "makan":
                k = max(0.15, 1 - (now - self.oyen.t0) / LAMA["makan"])
            if c.lantai:
                bayangan(img, c.x, self.lantai, 0.35 * self.S * k, 0.08 * self.S, 0.35)
            ikan(img, (c.x, c.y), 0.32 * self.S * k, c.sudut)
        if self.state != "selesai":
            self.oyen.gambar(img, now)
        self._umpan_balik(img, now, s)
        if self.state != "selesai":
            self._gambar_partikel(img, now)
        if self.state != "selesai":
            self._gelembung(img, s)
        if self.state == "pilih":
            self._layar_pilih(img, now, s)
        elif self.state == "siap":
            self._hud(img, now, s)
            self._layar_siap(img, now, s)
        elif self.state == "main":
            self._hud(img, now, s)
            if self.jeda:
                self._tanpa_tangan(img, now, s)
            elif now - self.laser_tinggi < 0.3:
                las = self.gestur.laser(now)
                jej = [q for t_, q in self.laser_jejak if now - t_ < 0.3]
                diam = len(jej) >= 2 and max(d(q, jej[-1]) for q in jej) < 0.8 * self.S  # bukan sedang memutar
                if las is not None and diam:
                    text_center(img, "TURUNKAN TITIKNYA!", las[0], las[1] - 30 * s, 0.6 * s, (120, 120, 255), 2)
        elif self.state == "selesai":
            self._layar_selesai(img, now, s)
        for teks, x, y, t0, warna, uk, naik in self.popups:
            k = (now - t0) / 1.1
            text_center(img, teks, x, y - naik * k * s, uk * s, warna, max(2, int(2 * s * uk)))

    def _lantai(self, img):
        h, w = img.shape[:2]
        mode = "SIRKUS" if self.mode == "SIRKUS" else "KARPET"
        key = (w, h, mode)
        if key not in self.lantai_cache:
            self.lantai_cache = {key: buat_lantai(w, h, mode)}
        y0, pm, inv = self.lantai_cache[key]
        roi = img[y0:h]
        cv2.multiply(roi, inv, dst=roi, scale=1 / 255)
        cv2.add(roi, pm, dst=roi)

    def _bendera(self, img, now):
        h, w = img.shape[:2]
        y0 = self.top + 0.012 * h
        n = 18
        warna = [(60, 60, 220), (60, 210, 250), (220, 160, 60), (90, 200, 90)]
        pts = []
        for i in range(n + 1):
            x = w * i / n
            y = y0 + 0.035 * h * math.sin(math.pi * ((i % (n // 2)) / (n // 2)))
            pts.append((x, y))
        cv2.polylines(img, [np.array(pts, np.int32)], False, (230, 230, 230), max(1, int(h / 500)), A)
        for i in range(n):
            (xa, ya), (xb, yb) = pts[i], pts[i + 1]
            gw = 0.02 * math.sin(now * 2 + i)
            tri = np.array([(xa + (xb - xa) * 0.15, ya + (yb - ya) * 0.15), (xa + (xb - xa) * 0.85, ya + (yb - ya) * 0.85),
                            ((xa + xb) / 2 + gw * h, (ya + yb) / 2 + 0.04 * h)], np.int32)
            cv2.fillPoly(img, [tri], warna[i % 4], A)

    def _bangku(self, img, now):
        S = self.S
        x, y = self.x_bangku, self.lantai
        bayangan(img, x, y + 0.03 * S, 0.9 * S, 0.16 * S, 0.35)
        kayu, gelap = (60, 115, 175), (40, 80, 130)
        tb = max(2, int(0.16 * S))
        o = max(2, int(0.05 * S))
        for dx in (-0.5, 0.5, 0.0):
            p0, p1 = (int(x + dx * 0.6 * S), int(y - 1.62 * S)), (int(x + dx * S), int(y - 0.02 * S))
            cv2.line(img, p0, p1, GARIS, tb + 2 * o, A)
            cv2.line(img, p0, p1, gelap if dx == 0.0 else kayu, tb, A)
        cy = int(y - 1.7 * S)
        cv2.ellipse(img, (int(x), cy + int(0.08 * S)), (int(0.8 * S) + o, int(0.2 * S) + o), 0, 0, 360, GARIS, -1, A)
        cv2.ellipse(img, (int(x), cy + int(0.08 * S)), (int(0.8 * S), int(0.2 * S)), 0, 0, 360, gelap, -1, A)
        cv2.ellipse(img, (int(x), cy), (int(0.8 * S), int(0.2 * S)), 0, 0, 360, kayu, -1, A)
        cv2.ellipse(img, (int(x), cy), (int(0.8 * S), int(0.2 * S)), 0, 0, 360, GARIS, o, A)
        gl = self.gelas
        if gl["state"] == "siap":
            self._gelas_gambar(img, x, cy - 0.3 * S, 0.0, 1.0)
        elif gl["state"] in ("jatuh", "lantai"):
            self._gelas_gambar(img, gl["x"], gl["y"], gl["sudut"], 1.0)
        elif gl["state"] == "hilang":
            pass

    def _gelas_gambar(self, img, x, y, sudut, k):
        S = self.S * k
        ca, sa = math.cos(sudut), math.sin(sudut)

        def P(dx, dy):
            return (int((x + (dx * ca - dy * sa) * S) * F), int((y + (dx * sa + dy * ca) * S) * F))
        o = max(2, int(0.05 * self.S))
        tl = np.array([P(0.22, -0.15), P(0.42, -0.12), P(0.42, 0.14), P(0.22, 0.16)], np.int32)
        cv2.polylines(img, [tl], False, GARIS, max(2, int(0.16 * S)), A, SH)
        cv2.polylines(img, [tl], False, (220, 150, 70), max(1, int(0.08 * S)), A, SH)
        body = np.array([P(-0.26, -0.3), P(0.26, -0.3), P(0.24, 0.3), P(-0.24, 0.3)], np.int32)
        cv2.polylines(img, [body], True, GARIS, 2 * o, A, SH)
        cv2.fillPoly(img, [body], (225, 160, 80), A, SH)
        hati_c = ((x + (0.0 * ca - 0.02 * sa) * S), (y + (0.0 * sa + 0.02 * ca) * S))
        hati(img, hati_c, 0.12 * S, (250, 250, 255))
        top = np.array([P(-0.26, -0.3), P(0.26, -0.3)], np.int32)
        cv2.polylines(img, [top], False, (250, 230, 200), max(1, int(0.06 * S)), A, SH)

    def _umpan_balik(self, img, now, s):
        h = self.h
        if self.state != "main":
            return
        # jejak & titik laser
        las = self.gestur.laser(now)
        jej = [q for t, q in self.laser_jejak if now - t < 0.25]
        for i in range(1, len(jej)):
            cv2.line(img, (int(jej[i - 1][0]), int(jej[i - 1][1])), (int(jej[i][0]), int(jej[i][1])), (70, 70, 255),
                     max(1, int(0.006 * h * i / len(jej))), A)
        if las is not None:
            games.blend_circle(img, las, 0.03 * h, (60, 60, 255), 0.35)
            cv2.circle(img, (int(las[0]), int(las[1])), max(3, int(0.011 * h)), (40, 40, 255), -1, A)
            cv2.circle(img, (int(las[0]), int(las[1])), max(1, int(0.005 * h)), (220, 220, 255), -1, A)
        for tr in self.gestur.jejak:
            if now - tr.lihat > 0.25:
                continue
            if tr.jenis == "tunjuk" and len(tr.jalur) >= 3:
                for i in range(1, len(tr.jalur)):
                    k = i / len(tr.jalur)
                    cv2.line(img, (int(tr.jalur[i - 1][1]), int(tr.jalur[i - 1][2])),
                             (int(tr.jalur[i][1]), int(tr.jalur[i][2])), (235, 140, 255), max(1, int(5 * s * k)), A)
            if tr.tos_t0 is not None:
                prog = min(1.0, (now - tr.tos_t0) / TOS_TAHAN)
                r = 1.05 * tr.s
                games.progress_ring(img, tr.sp, r, prog, (60, 205, 255))
                text_center(img, "TOS", tr.sp[0], tr.sp[1] - r - 10 * s, 0.6 * s, (60, 205, 255), 2)
            if tr.jenis == "kepal" and tr.kepal_t0 is not None and now - tr.kepal_t0 > 0.15:
                xs = [q[1] for q in list(tr.hist)[-4:]]
                miring = jepit((xs[-1] - xs[0]) / max(1.0, tr.s) * 0.5, -0.6, 0.6) if len(xs) >= 2 else 0.0
                kantong(img, (tr.sp[0], tr.sp[1] - 0.15 * tr.s), 0.75 * tr.s, miring)
                if tr.n_balik == 0 and now - tr.kepal_t0 > 0.6 and self.camilan is None and now - self.camilan_t > 1.5:
                    text_center(img, "GOYANG!", tr.sp[0], tr.sp[1] - 1.3 * tr.s, 0.55 * s, (150, 210, 250), 2)
            if tr.usap is not None and now - tr.usap[1] < 0.5:
                k = (now - tr.usap[1]) / 0.5
                x, y = tr.sp
                L = 1.6 * tr.s
                warna = WARNA_PERINTAH["DUDUK" if tr.usap[0] > 0 else "LOMPAT"]
                p0 = (int(x + 1.2 * tr.s), int(y - tr.usap[0] * L * (1.0 - k)))
                p1 = (int(x + 1.2 * tr.s), int(y + tr.usap[0] * L * 0.4))
                cv2.arrowedLine(img, p0, p1, warna, max(2, int(8 * s * (1 - k))), A, tipLength=0.35)
        if self.kilat is not None and now - self.kilat[1] < 0.3:
            k = (now - self.kilat[1]) / 0.3
            (x, y) = self.kilat[0]
            for i in range(8):
                a = i * math.pi / 4
                r0, r1 = (0.3 + 0.8 * k) * self.S, (0.6 + 1.2 * k) * self.S
                cv2.line(img, (int(x + r0 * math.cos(a)), int(y + r0 * math.sin(a))),
                         (int(x + r1 * math.cos(a)), int(y + r1 * math.sin(a))), (255, 255, 255),
                         max(1, int(6 * s * (1 - k))), A)

    def _gambar_partikel(self, img, now):
        for jenis, x, y, vx, vy, t0, umur, uk, warna, g, sp in self.partikel:
            k = (now - t0) / umur
            if jenis == "bintang":
                bintang(img, (x, y), uk * (1 - 0.6 * k), warna, sp * (now - t0))
            elif jenis == "hati":
                hati(img, (x, y), uk * (1 - 0.3 * k), warna, (90, 60, 160))
            elif jenis == "z":
                text(img, "z", (x, y), (0.7 + 0.6 * k) * ui_scale(self.w), (255, 255, 255), 2)
            elif jenis == "debu":
                games.blend_circle(img, (x, y), uk * (1 + k), warna, 0.5 * (1 - k))
            else:
                cv2.circle(img, (int(x), int(y)), max(1, int(uk * (1 - 0.5 * k))), warna, -1, A)

    # ---------- HUD ----------
    def _hud(self, img, now, s):
        h, w = img.shape[:2]
        top = self.top
        # mood
        x0, y0 = int(16 * s), int(top + 14 * s)
        kotak(img, x0, y0, x0 + int(210 * s), y0 + int(70 * s), (30, 25, 40), 0.55, int(14 * s))
        text(img, f"MOOD {NAMA}", (x0 + 12 * s, y0 + 24 * s), 0.55 * s, (255, 255, 255), 2)
        m = self.oyen.mood
        for i in range(5):
            c = (x0 + (30 + i * 38) * s, y0 + 48 * s)
            hati(img, c, 14 * s, (90, 80, 100), (40, 30, 50))
            isi = jepit((m - i * 20) / 20, 0, 1)
            if isi >= 0.75:
                hati(img, c, 14 * s, PIPI, (90, 60, 160))
            elif isi >= 0.25:
                bentuk(img, [q for q in _HATI if q[0] <= 0.02], c, 14 * s, PIPI)
        if self.mode != "SIRKUS":
            self._legenda(img, now, s)
            return
        teks = f"SKOR {self.skor}"
        tw = cv2.getTextSize(teks, cv2.FONT_HERSHEY_SIMPLEX, 1.0 * s, 3)[0][0]
        kotak(img, w / 2 - tw / 2 - 18 * s, top + 8 * s, w / 2 + tw / 2 + 18 * s, top + 52 * s, (30, 25, 40), 0.55,
              int(14 * s))
        text_center(img, teks, w / 2, top + 40 * s, 1.0 * s, (255, 255, 255), 3)
        # waktu
        c = (w - 54 * s, top + 52 * s)
        games.progress_ring(img, c, 30 * s, self.sisa / LAMA_SIRKUS, (60, 230, 255) if self.sisa > 10 else (80, 80, 255))
        text_center(img, str(int(math.ceil(self.sisa))), c[0], c[1] + 9 * s, 0.75 * s, (255, 255, 255), 2)
        if self.state == "main" and self.kartu is not None:
            self._gambar_kartu(img, now, s)

    def _gambar_kartu(self, img, now, s):
        h, w = img.shape[:2]
        k = self.kartu
        n = len(k["langkah"])
        kw, kh = (250 if n == 1 else 430) * s, 168 * s
        cx, y0 = w / 2, self.top + 58 * s
        x0 = cx - kw / 2
        warna_tepi = (60, 210, 250)
        if k["selesai"] and not k.get("habis"):
            warna_tepi = (90, 230, 90)
        elif k.get("habis"):
            warna_tepi = (90, 90, 230)
        kotak(img, x0, y0, x0 + kw, y0 + kh, (40, 30, 60), 0.78, int(16 * s), warna_tepi, max(2, int(3 * s)))
        judul = "PERINTAH GANDA" if n > 1 else "PERINTAH"
        text_center(img, judul, cx, y0 + 24 * s, 0.5 * s, (200, 200, 220), 1)
        for i, nama in enumerate(k["langkah"]):
            px = cx if n == 1 else cx + (i - 0.5) * 210 * s
            done = i < k["i"]
            pikto(img, nama, (px, y0 + 78 * s), 40 * s, now)
            text_center(img, nama, px, y0 + 140 * s, 0.8 * s, (120, 255, 120) if done else WARNA_PERINTAH[nama], 2)
            if done:
                cv2.circle(img, (int(px + 40 * s), int(y0 + 50 * s)), int(16 * s), (90, 220, 90), -1, A)
                cv2.polylines(img, [np.array([(px + 32 * s, y0 + 50 * s), (px + 38 * s, y0 + 57 * s),
                                              (px + 49 * s, y0 + 43 * s)], np.int32)], False, (255, 255, 255),
                              max(2, int(3 * s)), A)
        if n > 1:
            text_center(img, "lalu", cx, y0 + 84 * s, 0.6 * s, (255, 255, 255), 2)
            cv2.arrowedLine(img, (int(cx - 20 * s), int(y0 + 96 * s)), (int(cx + 22 * s), int(y0 + 96 * s)),
                            (255, 255, 255), max(2, int(3 * s)), A, tipLength=0.4)
        if not k["selesai"]:
            sisa = max(0.0, 1 - k["umur"] / k["batas"])
            bx0, bx1, by = x0 + 14 * s, x0 + kw - 14 * s, y0 + kh - 12 * s
            cv2.line(img, (int(bx0), int(by)), (int(bx1), int(by)), (70, 70, 80), max(3, int(6 * s)), A)
            col = (90, 220, 90) if sisa > 0.5 else (60, 200, 255) if sisa > 0.25 else (80, 80, 255)
            cv2.line(img, (int(bx0), int(by)), (int(bx0 + (bx1 - bx0) * sisa), int(by)), col, max(3, int(6 * s)), A)
        if self.beruntun >= 2 and not any(pp[0].startswith("COMBO") for pp in self.popups):
            text(img, f"COMBO x{self.beruntun}", (x0 + kw + 14 * s, y0 + 40 * s), 0.7 * s, (90, 200, 255), 2)

    def _legenda(self, img, now, s):
        h, w = img.shape[:2]
        rw, rh = 250 * s, 46 * s
        x0, y0 = w - rw - 16 * s, self.top + 70 * s
        kotak(img, x0, y0, x0 + rw, y0 + rh * 6 + 12 * s, (30, 25, 40), 0.55, int(14 * s))
        for i, nama in enumerate(PERINTAH):
            yy = y0 + 6 * s + i * rh
            pikto(img, nama, (x0 + 30 * s, yy + rh / 2), 19 * s, now)
            text(img, nama, (x0 + 60 * s, yy + 20 * s), 0.55 * s, WARNA_PERINTAH[nama], 2)
            text(img, " ".join(PETUNJUK[nama]), (x0 + 60 * s, yy + 38 * s), 0.4 * s, (230, 230, 230), 1)

    def _layar_pilih(self, img, now, s):
        h, w = img.shape[:2]
        top = self.top
        kotak(img, 16 * s, top + 10 * s, w - 16 * s, top + 262 * s, (30, 25, 40), 0.6, int(18 * s))
        text_center(img, "KUCING PENURUT", w / 2, top + 58 * s, 1.5 * s, (60, 200, 255), 4)
        text_center(img, f"Ajari {NAMA} trik dengan gerakan tangan. Dia menurut... kadang-kadang!", w / 2,
                    top + 92 * s, 0.6 * s, (255, 255, 255), 2)
        n = len(PERINTAH)
        cw = min(200 * s, (w - 60 * s) / n - 10 * s)
        x = (w - (cw * n + 10 * s * (n - 1))) / 2
        for i, nama in enumerate(PERINTAH):
            x0 = x + i * (cw + 10 * s)
            y0 = top + 108 * s
            kotak(img, x0, y0, x0 + cw, y0 + 145 * s, (60, 50, 80), 0.75, int(12 * s), WARNA_PERINTAH[nama], 2)
            pikto(img, nama, (x0 + cw / 2, y0 + 50 * s), 32 * s, now + i * 0.3)
            text_center(img, nama, x0 + cw / 2, y0 + 102 * s, 0.62 * s, WARNA_PERINTAH[nama], 2)
            for j, baris in enumerate(PETUNJUK[nama]):
                text_center(img, baris, x0 + cw / 2, y0 + (120 + 16 * j) * s, 0.42 * s, (235, 235, 235), 1)

    def _layar_siap(self, img, now, s):
        h, w = img.shape[:2]
        el = now - self.t0
        teks = "SIAP?" if el < 1.4 else "MULAI!"
        text_center(img, teks, w / 2, h * 0.47, 2.0 * s, (60, 230, 255), 5)
        if self.mode == "SIRKUS":
            baris = "Kerjakan KARTU PERINTAH di atas secepatnya!"
        else:
            baris = f"Coba semua gerakan di kanan. {NAMA} menurut... kadang-kadang!"
        text_center(img, baris, w / 2, h * 0.47 + 46 * s, 0.7 * s, (255, 255, 255), 2)
        nama = PERINTAH[int(el / 0.95) % 3]
        kotak(img, w / 2 - 70 * s, h * 0.47 - 200 * s, w / 2 + 70 * s, h * 0.47 - 70 * s, (40, 30, 60), 0.7, int(14 * s),
              WARNA_PERINTAH[nama], 2)
        pikto(img, nama, (w / 2, h * 0.47 - 145 * s), 38 * s, now)
        text_center(img, nama, w / 2, h * 0.47 - 82 * s, 0.6 * s, WARNA_PERINTAH[nama], 2)

    def _tanpa_tangan(self, img, now, s):
        h, w = img.shape[:2]
        cx, cy = w / 2, (self.top + 310 * s) if self.mode == "SIRKUS" else h * 0.42  # di bawah kartu perintah
        kotak(img, cx - 300 * s, cy - 70 * s, cx + 300 * s, cy + 60 * s, (30, 25, 40), 0.75, int(16 * s),
              (60, 200, 255), 2)
        ikon_tangan(img, (cx - 230 * s + 8 * s * math.sin(now * 6), cy - 4 * s), 34 * s, "buka")
        text(img, "ANGKAT TANGANMU", (cx - 175 * s, cy - 18 * s), 0.85 * s, (255, 255, 255), 2)
        text(img, "KE DEPAN KAMERA", (cx - 175 * s, cy + 18 * s), 0.85 * s, (255, 255, 255), 2)
        if self.mode == "SIRKUS":
            text(img, "waktu berhenti dulu", (cx - 175 * s, cy + 44 * s), 0.5 * s, (200, 200, 220), 1)

    def _layar_selesai(self, img, now, s):
        h, w = img.shape[:2]
        dim(img, 0.5)
        self.oyen.gambar(img, now)
        self._gambar_partikel(img, now)
        if self.mode == "SIRKUS":
            text_center(img, "SIRKUS SELESAI!", w / 2, h * 0.19, 1.4 * s, (255, 255, 255), 3)
            text_center(img, f"SKOR: {self.skor}", w / 2, h * 0.28, 1.6 * s, (60, 230, 255), 4)
            text_center(img, f"TRIK BERHASIL: {self.trik_n}    COMBO TERBAIK: {self.beruntun_maks}", w / 2, h * 0.345,
                        0.7 * s, (255, 255, 255), 2)
            best = "REKOR BARU!" if self.new_best else f"TERBAIK: {self.scores.best('kucing')}"
            text_center(img, best, w / 2, h * 0.41, 0.9 * s, (80, 230, 80) if self.new_best else (220, 220, 220), 2)
        else:
            text_center(img, f"TERIMA KASIH SUDAH MAIN DENGAN {NAMA}!", w / 2, h * 0.3, 1.0 * s, (255, 255, 255), 3)
        self._gelembung(img, s)

    def _gelembung(self, img, s):
        """Balon kata OYEN di samping kepala (atas kepala dipakai untuk tulisan skor)."""
        if not self.oyen.gelembung:
            return
        hx, hy = self.oyen.kepala_layar()
        arah = 1 if hx < self.w * 0.55 else -1
        gelembung(img, self.oyen.gelembung[0], hx + arah * 0.95 * self.S, hy - 0.5 * self.S, s, arah)


def buat_lantai(w, h, mode):
    """Lantai di bawah OYEN (arena sirkus / karpet), disiapkan sekali per ukuran layar: (y0, premultiplied, 255-alpha)."""
    y0 = int(0.78 * h)
    bh = h - y0
    rgba = np.zeros((bh, w, 4), np.uint8)
    cx, cy = w // 2, int(LANTAI * h + 0.012 * h) - y0
    ax, ay = int(0.44 * w), int(0.078 * h)
    cv2.ellipse(rgba, (cx, cy + int(0.012 * h)), (ax + 6, ay + 6), 0, 0, 360, (20, 20, 30, 110), -1, A)
    if mode == "SIRKUS":
        n = 28
        for i in range(n):
            col = (50, 50, 215, 235) if i % 2 == 0 else (70, 215, 250, 235)
            cv2.ellipse(rgba, (cx, cy), (ax, ay), 0, i * 360 / n, (i + 1) * 360 / n, col, -1, A)
        cv2.ellipse(rgba, (cx, cy), (int(ax * 0.95), int(ay * 0.8)), 0, 0, 360, (110, 165, 215, 225), -1, A)
        cv2.ellipse(rgba, (cx, cy), (int(ax * 0.6), int(ay * 0.48)), 0, 0, 360, (140, 195, 235, 150), max(2, h // 300), A)
    else:
        for i, (k, col) in enumerate(((1.0, (150, 110, 70, 230)), (0.9, (190, 160, 110, 230)), (0.76, (150, 110, 70, 230)),
                                      (0.62, (200, 175, 125, 230)), (0.4, (170, 135, 90, 230)))):
            cv2.ellipse(rgba, (cx, cy), (int(ax * k), int(ay * k)), 0, 0, 360, col, -1, A)
        for i in range(36):
            a = i * TAU / 36
            p = (int(cx + ax * 0.95 * math.cos(a)), int(cy + ay * 0.95 * math.sin(a)))
            cv2.circle(rgba, p, max(2, h // 220), (230, 220, 200, 230), -1, A)
    a = rgba[..., 3:4].astype(np.float32) / 255
    pm = (rgba[..., :3].astype(np.float32) * a).astype(np.uint8)
    inv = np.repeat((255 - rgba[..., 3:4]).astype(np.uint8), 3, axis=2)
    return y0, pm, inv
