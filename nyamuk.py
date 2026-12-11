"""Retrolens - permainan TEPUK NYAMUK: nyamuk berdengung di sekitar kepalamu, tepuk dengan kedua tangan!

Cara main:
  TEPUK kedua telapak tangan tepat di tempat nyamuk terbang. Saat kedua tangan berdekatan muncul lingkaran
  bidik di antara keduanya (kuning = ada nyamuk di dalamnya). Sesudah menepuk, pisahkan dulu kedua tangan.
  Nyamuk kadang HINGGAP di wajahmu (pipi, dahi, hidung) lalu menghisap darah: tepuk di depan wajahmu sebelum
  meterannya penuh! Terlambat = digigit: muncul BENTOL merah di wajah dan nyawa berkurang (3 nyawa).
  Dua nyamuk atau lebih dalam satu tepukan = COMBO.

Serangga:
  NYAMUK BIASA   terbang berkelok-kelok.
  NYAMUK CEPAT   ramping kehijauan, terbang zig-zag tajam.
  NYAMUK RAJA    besar bermahkota, goyang-goyang, perlu DUA kali tepuk.
  KUPU-KUPU      JANGAN ditepuk (poin berkurang).
  LALAT EMAS     cepat, bonus besar kalau kena.

Tiap GELOMBANG nyamuknya makin banyak, makin cepat, dan makin sering hinggap.
Wajah tidak terdeteksi (atau model wajah tidak ada) = nyamuk hinggap di sembarang tempat di layar.
Tangan tidak terlihat = permainan berhenti dulu.
Suara: dengung nyamuk sintetis (makin keras kalau nyamuk dekat wajah) + bunyi PLAK, lewat panggung.musik().
"""
import math

import cv2
import numpy as np

import games
import panggung as pg
from games import Game, draw_score_lives, progress_ring, ui_scale

# ===================== PENGATURAN =====================
NYAWA = 3
JARAK_TEPUK = 0.7    # dua telapak dianggap bertemu kalau jarak pusatnya < segini x ukuran tangan
JARAK_HILANG = 1.6   # ...atau satu tangan hilang (tertutup tangan lain) saat jaraknya masih < segini x ukuran tangan
LAJU_TEPUK = 2.5     # kedua tangan harus saling mendekat minimal segini x ukuran tangan per detik
KENA = 1.15          # jari-jari pukulan = KENA x ukuran tangan (besar = lebih mudah kena)
PISAH = 1.25         # sesudah menepuk, tangan harus berpisah sejauh ini (x ukuran tangan) sebelum menepuk lagi
JEDA_TEPUK = 0.25    # detik minimal antar tepukan
LAMA_HISAP = 3.0     # detik nyamuk menghisap sebelum menggigit (sedikit lebih cepat di gelombang tinggi)
LAMA_SIAP = 8.0      # detik layar petunjuk (langsung mulai kalau nyamuk latihan berhasil ditepuk)
KECEPATAN = 1.0      # pengali kecepatan semua serangga
DENGUNG = 0.5        # volume dengung nyamuk (0 = tanpa dengung)
# ======================================================

LAMA_INTRO, LAMA_BERES = 2.2, 2.0
BAWAH = 0.8  # serangga, teks & popup tetap di atas BAWAH x tinggi layar (bagian bawah dipakai main.py untuk
             # baris bantuan, watermark & toast)
A = cv2.LINE_AA
GARIS = (35, 28, 40)
JENIS = {  # uk = ukuran badan (x tinggi layar), laju = x tinggi layar per detik, umur 0 = tinggal sampai ditepuk
    "biasa": dict(uk=0.052, laju=0.30, hp=1, poin=10, umur=0.0),
    "cepat": dict(uk=0.046, laju=0.52, hp=1, poin=20, umur=0.0),
    "raja": dict(uk=0.085, laju=0.19, hp=2, poin=40, umur=0.0),
    "kupu": dict(uk=0.075, laju=0.17, hp=1, poin=-25, umur=9.0),
    "emas": dict(uk=0.06, laju=0.58, hp=1, poin=50, umur=6.0),
}
NYAMUK3 = ("biasa", "cepat", "raja")
GANTI = {"biasa": (0.7, 1.5), "cepat": (0.3, 0.6), "raja": (1.2, 2.2), "kupu": (1.2, 2.4), "emas": (0.35, 0.6)}
KAKU = {"biasa": 3.5, "cepat": 9.0, "raja": 2.2, "kupu": 2.5, "emas": 8.0}
WARNA_BADAN = {"biasa": (62, 56, 66), "cepat": (70, 98, 64), "raja": (48, 40, 112)}
SPOT_WAJAH = (151, 4, 50, 280)  # titik MediaPipe: dahi, ujung hidung, pipi kiri, pipi kanan
BARU = {"cepat": ("NYAMUK CEPAT: TERBANG ZIG-ZAG!", (120, 255, 160)),
        "kupu": ("KUPU-KUPU: JANGAN DITEPUK!", (200, 150, 255)),
        "raja": ("NYAMUK RAJA: TEPUK 2 KALI!", (0, 200, 255)),
        "emas": ("LALAT EMAS = BONUS BESAR!", (0, 215, 255))}
PIKTO_ACAK = np.random.default_rng(5).random(28).tolist()


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def palm(p):
    return (sum(p[i][0] for i in (0, 5, 9, 13, 17)) / 5, sum(p[i][1] for i in (0, 5, 9, 13, 17)) / 5)


def _ip(p):
    return int(round(p[0])), int(round(p[1]))


def _campur(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def _gelap(img, x0, y0, x1, y1, warna, a):
    """Kotak tembus pandang (cepat, untuk kotak besar)."""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1)), min(h, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    roi = img[y0:y1, x0:x1]
    cv2.convertScaleAbs(roi, dst=roi, alpha=1 - a)
    cv2.add(roi, (warna[0] * a, warna[1] * a, warna[2] * a, 0), dst=roi)


def _teks(img, s, cx, y, sc, warna, tebal=2, kiri=False):
    """Teks bergaris tepi hitam, rata tengah di cx (atau rata kiri kalau kiri=True)."""
    tebal = max(2, tebal)  # OpenCV 5: teks tebal 1 lebih sempit dari tebal >= 2, garis tepinya jadi bergeser (bayangan ganda)
    tw = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, sc, tebal)[0][0]
    org = (int(cx if kiri else cx - tw / 2), int(y))
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, sc, (0, 0, 0), tebal + max(2, int(tebal * 1.2)), A)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, sc, warna, tebal, A)


def _lapis(img, x0, y0, x1, y1):
    """(roi, salinan roi, pojok) untuk menggambar tembus pandang di kotak kecil; None kalau di luar layar."""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1)), min(h, int(y1))
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None
    roi = img[y0:y1, x0:x1]
    return roi, roi.copy(), (x0, y0)


# ---------------------------------------------------------------------
# Suara sintetis (dibuat sekali di latar belakang oleh panggung.Musik)
# ---------------------------------------------------------------------

def buat_suara(rng):
    """Loop dengung nyamuk (gergaji ~600 Hz + vibrato + goyangan volume, sambungan loop mulus)
    dan bunyi sekali: plak (3 variasi), wush (tepukan meleset), slurp (nyamuk mulai menghisap)."""
    SR = pg.SR
    n = int(2.0 * SR)
    t = np.arange(n) / SR

    def gergaji(f0, vib, dalam, fase):
        # fase dihitung persis: f0 * 2 detik dan vib * 2 detik bulat -> ujung loop menyambung mulus;
        # mulai di tengah lereng gergaji (+pi) supaya titik sambungan tidak jatuh di tepi curam gelombang
        ph = 2 * np.pi * f0 * t + np.pi - (f0 * dalam / vib) * (np.cos(2 * np.pi * vib * t + fase) - math.cos(fase))
        y = np.zeros(n)
        k = 1
        while k <= 16 and f0 * (1 + dalam) * k < SR / 2.3:
            y += np.sin(k * ph) / k
            k += 1
        return y

    y = gergaji(600.0, 6.0, 0.03, 0.0) + 0.7 * gergaji(604.0, 5.0, 0.025, 1.3)
    y *= (0.72 + 0.28 * np.sin(2 * np.pi * 1.5 * t)) * (0.88 + 0.12 * np.sin(2 * np.pi * 7.0 * t))
    dengung = pg._norm(pg._filt(y.astype(np.float32), 250, 5000), 0.5)

    def plak(seed):
        r = np.random.default_rng(seed)
        m = int(0.3 * SR)
        tt = np.arange(m) / SR
        dum = np.sin(2 * np.pi * np.cumsum(75 + 170 * np.exp(-tt * 45)) / SR) * np.exp(-tt * 16)
        cetar = pg._filt(pg._noise(r, m), 2500, 9000) * np.exp(-tt * 70)
        y = (pg.tepuk(r, 0.3)[:m] + 0.9 * dum + 0.6 * cetar) * (1 - np.exp(-tt * 3000))
        return pg._norm(y.astype(np.float32), 0.95)

    m = int(0.3 * SR)
    u = np.arange(m) / m
    bising = pg._noise(rng, m)
    wush = (pg._filt(bising, 300, 1200) * (1 - u) + pg._filt(bising, 1500, 5000) * u) * np.sin(np.pi * u) ** 2
    m2 = int(0.4 * SR)
    t2 = np.arange(m2) / SR
    ph = 2 * np.pi * np.cumsum(250 * 3.2 ** (t2 / 0.4)) / SR
    slurp = (np.sin(ph) + 0.4 * np.sin(2 * ph)) * (0.6 + 0.4 * np.sin(2 * np.pi * 28 * t2)) * np.sin(np.pi * t2 / 0.4)
    return ({"nyamuk_dengung": dengung},
            {"plak": [plak(1), plak(2), plak(3)], "wush": pg._norm(wush.astype(np.float32), 0.45),
             "slurp": pg._norm(slurp.astype(np.float32), 0.35)})


# ---------------------------------------------------------------------
# Gambar (semua karya sendiri, digambar dengan cv2)
# ---------------------------------------------------------------------

def gambar_bintang(img, c, r, warna, t=2):
    x, y = c
    r = max(2.0, r)
    cv2.line(img, (int(x - r), int(y)), (int(x + r), int(y)), warna, t, A)
    cv2.line(img, (int(x), int(y - r)), (int(x), int(y + r)), warna, t, A)
    q = r * 0.45
    cv2.line(img, (int(x - q), int(y - q)), (int(x + q), int(y + q)), warna, max(1, t - 1), A)
    cv2.line(img, (int(x - q), int(y + q)), (int(x + q), int(y - q)), warna, max(1, t - 1), A)


def _kaki(img, a, b, t):
    """Satu ruas kaki belang hitam-putih."""
    for i in range(4):
        p = (a[0] + (b[0] - a[0]) * i / 4, a[1] + (b[1] - a[1]) * i / 4)
        q = (a[0] + (b[0] - a[0]) * (i + 1) / 4, a[1] + (b[1] - a[1]) * (i + 1) / 4)
        cv2.line(img, _ip(p), _ip(q), (35, 32, 38) if i % 2 == 0 else (235, 235, 240), t, A)


def gambar_nyamuk(img, x, y, uk, now, ph=0.0, arah=1, ang=0.0, jenis="biasa", isi=0.0, hinggap=False,
                  pusing=0.0, luka=False):
    """Nyamuk kartun: mata besar setengah terpejam (menyebalkan), belalai panjang, perut & kaki belang,
    sayap kabur karena mengepak cepat. isi 0..1 = perut terisi darah. arah 1 = menghadap kanan."""
    ca, sa = math.cos(ang), math.sin(ang)
    deg = math.degrees(ang)

    def P(lx, ly):
        lx *= arah
        return int(round(x + (lx * ca - ly * sa) * uk)), int(round(y + (lx * sa + ly * ca) * uk))

    def E(lx, ly, ax, ay, th, warna):
        cv2.ellipse(img, P(lx, ly), (max(1, int(ax * uk)), max(1, int(ay * uk))), deg + arah * th, 0, 360, warna, -1, A)

    t = max(1, int(uk * 0.05))
    t2 = max(1, t // 2 + 1)
    badan = WARNA_BADAN.get(jenis, WARNA_BADAN["biasa"])
    terang = _campur(badan, (255, 255, 255), 0.35)
    # kaki belang
    if hinggap:
        kaki = (((0.12, 0.1), (0.3, -0.04), (0.55, 0.42)), ((0.02, 0.12), (0.04, -0.02), (0.12, 0.46)),
                ((-0.08, 0.1), (-0.34, -0.03), (-0.62, 0.4)))
    else:
        g = [0.05 * math.sin(now * 6 + ph + i) for i in range(3)]
        kaki = (((0.12, 0.1), (0.26, 0.3), (0.44 + g[0], 0.52)), ((0.02, 0.12), (0.02, 0.36), (0.08 + g[1], 0.66)),
                ((-0.08, 0.1), (-0.3, 0.28), (-0.56 + g[2], 0.55)))
    for jauh in (True, False):
        dx, dy = (0.07, -0.04) if jauh else (0.0, 0.0)
        for pinggul, lutut, telapak in kaki:
            a, b, c = (P(pinggul[0] + dx, pinggul[1] + dy), P(lutut[0] + dx, lutut[1] + dy),
                       P(telapak[0] + dx, telapak[1] + dy))
            cv2.polylines(img, [np.array([a, b, c], np.int32)], False, GARIS, t + 2, A)
            _kaki(img, a, b, t)
            _kaki(img, b, c, t)
    # sayap tembus pandang (kabur saat terbang, terlipat saat hinggap)
    r0 = int(1.25 * uk) + 2
    lp = _lapis(img, x - r0, y - r0, x + r0, y + r0)
    if lp is not None:
        roi, over, (ox, oy) = lp
        if hinggap:
            sayap = [(-0.42, -0.14, 0.4, 0.1, -6.0)]
        else:
            sayap = []
            for k in range(3):
                a_ = -118 + 38 * math.sin(now * 63 + ph + 2.1 * k)
                sayap.append((-0.02 + 0.3 * math.cos(math.radians(a_)), -0.12 + 0.3 * math.sin(math.radians(a_)),
                              0.33, 0.11, a_))
        for lx, ly, ax, ay, th in sayap:
            px, py = P(lx, ly)
            ax_ = (max(1, int(ax * uk)), max(1, int(ay * uk)))
            cv2.ellipse(over, (px - ox, py - oy), ax_, deg + arah * th, 0, 360, (250, 242, 230), -1, A)
            cv2.ellipse(over, (px - ox, py - oy), ax_, deg + arah * th, 0, 360, (150, 140, 135), max(1, t // 2), A)
        al = 0.6 if hinggap else 0.45
        cv2.addWeighted(over, al, roi, 1 - al, 0, dst=roi)
    # perut belang (membesar & memerah saat menghisap)
    L = 0.4 * (1 + 0.45 * isi)
    W = 0.15 * (1 + 0.9 * isi)
    c14, s14 = math.cos(math.radians(14)), math.sin(math.radians(14))
    bx0, by0 = -0.1, 0.03
    pcx, pcy = bx0 - c14 * L, by0 + s14 * L
    warna_perut = _campur(badan, (40, 40, 215), isi)
    E(pcx, pcy, L + 0.035, W + 0.035, -14, GARIS)
    E(pcx, pcy, L, W, -14, warna_perut)
    for u in (0.35, 0.6, 0.85):
        qx, qy = bx0 - c14 * 2 * L * u, by0 + s14 * 2 * L * u
        ww = W * math.sqrt(max(0.0, 1 - (2 * u - 1) ** 2)) * 0.95
        cv2.line(img, P(qx - s14 * ww, qy - c14 * ww), P(qx + s14 * ww, qy + c14 * ww),
                 (235, 235, 240) if isi < 0.5 else (170, 160, 255), max(1, int(0.045 * uk)), A)
    if isi > 0.05:
        E(pcx + 0.08, pcy - W * 0.35, L * 0.35, W * 0.22, -14, _campur(warna_perut, (255, 255, 255), 0.45))
    # dada
    E(0.0, 0.0, 0.245, 0.205, 0, GARIS)
    E(0.0, 0.0, 0.21, 0.17, 0, badan)
    E(-0.03, -0.07, 0.12, 0.06, -10, terang)
    # belalai & antena
    cv2.line(img, P(0.36, -0.01), P(*((0.5, 0.44) if hinggap else (0.8, 0.2))), GARIS, max(2, int(0.045 * uk)), A)
    for ax_, ay_ in ((0.46, -0.38), (0.34, -0.42)):
        cv2.line(img, P(0.3, -0.15), P(ax_, ay_), GARIS, t2, A)
    # kepala
    cv2.circle(img, P(0.28, -0.05), max(2, int(0.155 * uk)), GARIS, -1, A)
    cv2.circle(img, P(0.28, -0.05), max(2, int(0.13 * uk)), badan, -1, A)
    # mata besar setengah terpejam
    ec = P(0.31, -0.08)
    er = max(2, int(0.1 * uk))
    cv2.circle(img, ec, er, (250, 250, 250), -1, A)
    if pusing > 0:
        for k in range(2):
            aa = now * 12 + k * math.pi
            cv2.circle(img, (int(ec[0] + 0.45 * er * math.cos(aa)), int(ec[1] + 0.45 * er * math.sin(aa))),
                       max(1, er // 3), GARIS, -1, A)
    else:
        cv2.circle(img, (ec[0] + int(arah * 0.35 * er), ec[1] + int(0.15 * er)), max(1, int(0.5 * er)), (20, 20, 20),
                   -1, A)
        cv2.ellipse(img, ec, (er, er), deg, 180, 360, badan, -1, A)
        cv2.line(img, (int(ec[0] - er * ca), int(ec[1] - er * sa)), (int(ec[0] + er * ca), int(ec[1] + er * sa)),
                 GARIS, t2, A)
    cv2.circle(img, ec, er, GARIS, t2, A)
    cv2.ellipse(img, P(0.3, 0.03), (max(1, int(0.06 * uk)), max(1, int(0.035 * uk))), deg, 10, 170, GARIS, t2, A)
    if jenis == "raja":
        mk = np.array([P(0.16, -0.17), P(0.18, -0.36), P(0.24, -0.25), P(0.29, -0.4), P(0.34, -0.25), P(0.4, -0.36),
                       P(0.41, -0.17)], np.int32)
        cv2.fillPoly(img, [mk], (0, 200, 255), A)
        cv2.polylines(img, [mk], True, GARIS, t2, A)
        if luka:  # plester silang
            for a, b in (((-0.12, -0.1), (0.1, 0.1)), ((-0.12, 0.1), (0.1, -0.1))):
                cv2.line(img, P(*a), P(*b), (240, 240, 250), max(2, int(0.07 * uk)), A)
    if jenis == "cepat" and not hinggap:
        for k in range(3):
            cv2.line(img, P(-1.05, -0.12 + 0.12 * k), P(-1.4 - 0.1 * k, -0.12 + 0.12 * k), (235, 235, 235), t, A)
    if pusing > 0:
        for k in range(3):
            aa = now * 5 + k * 2.1
            gambar_bintang(img, P(0.28 + 0.32 * math.cos(aa), -0.38 + 0.1 * math.sin(aa)), 0.09 * uk, (0, 230, 255), t2)


def gambar_kupu(img, x, y, uk, now, ph=0.0, pusing=0.0):
    """Kupu-kupu ramah (jangan ditepuk!): sayap oranye & kuning mengepak, wajah tersenyum."""
    f = 0.3 + 0.7 * abs(math.cos(now * 7 + ph))
    t = max(1, int(uk * 0.04))
    for sd in (-1, 1):
        c1 = (int(x + sd * 0.4 * uk * f), int(y - 0.18 * uk))
        a1 = (max(1, int(0.42 * uk * f)), max(1, int(0.34 * uk)))
        cv2.ellipse(img, c1, (a1[0] + t, a1[1] + t), -sd * 25, 0, 360, GARIS, -1, A)
        cv2.ellipse(img, c1, a1, -sd * 25, 0, 360, (60, 150, 255), -1, A)
        cv2.circle(img, (int(x + sd * 0.5 * uk * f), int(y - 0.24 * uk)), max(1, int(0.12 * uk * min(1.0, f + 0.2))),
                   (190, 120, 255), -1, A)
        cv2.circle(img, (int(x + sd * 0.66 * uk * f), int(y - 0.36 * uk)), max(1, int(0.05 * uk)), (255, 255, 255),
                   -1, A)
        c2 = (int(x + sd * 0.28 * uk * f), int(y + 0.2 * uk))
        a2 = (max(1, int(0.3 * uk * f)), max(1, int(0.24 * uk)))
        cv2.ellipse(img, c2, (a2[0] + t, a2[1] + t), sd * 30, 0, 360, GARIS, -1, A)
        cv2.ellipse(img, c2, a2, sd * 30, 0, 360, (70, 220, 255), -1, A)
    cv2.line(img, (int(x), int(y - 0.3 * uk)), (int(x), int(y + 0.36 * uk)), GARIS, max(2, int(0.16 * uk)), A)
    cv2.line(img, (int(x), int(y - 0.28 * uk)), (int(x), int(y + 0.33 * uk)), (90, 70, 110), max(1, int(0.1 * uk)), A)
    hx, hy = x, y - 0.42 * uk
    for sd in (-1, 1):
        pts = np.int32([(hx + sd * 0.05 * uk, hy - 0.08 * uk), (hx + sd * 0.1 * uk, hy - 0.3 * uk),
                        (hx + sd * 0.22 * uk, hy - 0.38 * uk)])
        cv2.polylines(img, [pts], False, GARIS, t, A)
        cv2.circle(img, _ip(pts[-1]), max(2, int(0.045 * uk)), GARIS, -1, A)
    cv2.circle(img, _ip((hx, hy)), max(2, int(0.13 * uk)), GARIS, -1, A)
    cv2.circle(img, _ip((hx, hy)), max(2, int(0.11 * uk)), (120, 100, 140), -1, A)
    for sd in (-1, 1):
        cv2.circle(img, _ip((hx + sd * 0.045 * uk, hy - 0.02 * uk)), max(1, int(0.022 * uk)), (255, 255, 255), -1, A)
        cv2.circle(img, _ip((hx + sd * 0.075 * uk, hy + 0.03 * uk)), max(1, int(0.02 * uk)), (180, 140, 255), -1, A)
    cv2.ellipse(img, _ip((hx, hy + 0.02 * uk)), (max(1, int(0.05 * uk)), max(1, int(0.035 * uk))), 0, 20, 160,
                (255, 255, 255), max(1, t // 2 + 1), A)
    if pusing > 0:
        for k in range(3):
            aa = now * 5 + k * 2.1
            gambar_bintang(img, (hx + 0.3 * uk * math.cos(aa), hy - 0.25 * uk + 0.1 * uk * math.sin(aa)), 0.08 * uk,
                           (0, 230, 255), max(1, t))


def gambar_lalat_emas(img, x, y, uk, now, ph=0.0, arah=1):
    """Lalat emas bulat mengkilap dengan mata merah besar dan kilauan (bonus!)."""
    t = max(1, int(uk * 0.05))
    r0 = int(0.9 * uk) + 2
    lp = _lapis(img, x - r0, y - r0, x + r0, y + r0)
    if lp is not None:
        roi, over, (ox, oy) = lp
        for k in range(3):
            a = math.radians(-90 + 50 * math.sin(now * 70 + ph + 2.1 * k))
            c = (int(x - ox + math.cos(a) * 0.32 * uk), int(y - oy + math.sin(a) * 0.32 * uk))
            cv2.ellipse(over, c, (max(1, int(0.3 * uk)), max(1, int(0.13 * uk))), math.degrees(a), 0, 360,
                        (250, 245, 235), -1, A)
        cv2.addWeighted(over, 0.45, roi, 0.55, 0, dst=roi)
    for k in (-1, 0, 1):
        cv2.line(img, _ip((x + k * 0.12 * uk, y + 0.2 * uk)), _ip((x + k * 0.2 * uk, y + 0.46 * uk)), GARIS, t, A)
    R = max(3, int(0.3 * uk))
    cv2.circle(img, _ip((x, y)), R + t, GARIS, -1, A)
    cv2.circle(img, _ip((x, y)), R, (0, 190, 250), -1, A)
    cv2.ellipse(img, _ip((x, y)), (R, R), 0, 20, 160, (0, 140, 205), -1, A)
    cv2.ellipse(img, _ip((x - 0.1 * uk, y - 0.12 * uk)), (max(1, int(0.1 * uk)), max(1, int(0.06 * uk))), -30, 0, 360,
                (190, 245, 255), -1, A)
    for ex, ey, er in ((0.24, -0.1, 0.15), (0.08, -0.2, 0.13)):
        c = _ip((x + arah * ex * uk, y + ey * uk))
        cv2.circle(img, c, max(2, int(er * uk)) + t, GARIS, -1, A)
        cv2.circle(img, c, max(2, int(er * uk)), (50, 40, 210), -1, A)
        cv2.circle(img, (c[0] - int(0.04 * uk), c[1] - int(0.04 * uk)), max(1, int(0.035 * uk)), (255, 255, 255), -1, A)
    for k in range(2):
        aa = now * 3 + ph + k * math.pi
        gambar_bintang(img, (x + math.cos(aa) * 0.65 * uk, y + math.sin(aa) * 0.5 * uk),
                       0.11 * uk * (0.6 + 0.4 * math.sin(now * 10 + k)), (200, 255, 255), max(1, t))


def gambar_gepeng(img, x, y, uk, a, darah, bentuk, arah=1):
    """Nyamuk gepeng sesudah ditepuk, memudar (a = 1 -> 0). bentuk = 12 angka acak untuk bentuk cipratan."""
    if a <= 0.02:
        return
    r0 = int(1.2 * uk) + 2
    lp = _lapis(img, x - r0, y - r0, x + r0, y + r0)
    if lp is None:
        return
    roi, over, (ox, oy) = lp
    cx, cy = x - ox, y - oy
    warna = (40, 30, 185) if darah else (60, 105, 95)
    pts = []
    for i in range(20):  # cipratan membulat tak beraturan
        aa = i / 20 * 2 * math.pi
        v = 0.5 * (bentuk[i // 2] + bentuk[(i // 2 + 1) % 10]) if i % 2 else bentuk[i // 2]
        rr = uk * (0.36 + 0.24 * v)
        pts.append((cx + math.cos(aa) * rr * 1.2, cy + math.sin(aa) * rr * 0.85))
    cv2.fillPoly(over, [np.int32(np.round(pts))], warna, A)
    for i in range(4):
        aa = bentuk[i] * 6.28
        cv2.circle(over, _ip((cx + math.cos(aa) * uk * 0.42, cy + math.sin(aa) * uk * 0.3)),
                   max(2, int(uk * (0.16 + 0.08 * bentuk[i + 4]))), warna, -1, A)
    for i in range(3):
        aa = bentuk[10] * 6.28 + i * 2.1
        cv2.circle(over, _ip((cx + math.cos(aa) * uk * 0.85, cy + math.sin(aa) * uk * 0.6)),
                   max(1, int(uk * (0.05 + 0.04 * bentuk[11]))), warna, -1, A)
    t = max(1, int(uk * 0.05))
    for k in range(6):
        aa = math.radians(-150 + k * 55 + 10 * bentuk[k])
        cv2.line(over, _ip((cx, cy)), _ip((cx + math.cos(aa) * uk * 0.62, cy + math.sin(aa) * uk * 0.5)), GARIS, t, A)
    cv2.ellipse(over, _ip((cx, cy)), (max(1, int(0.48 * uk)), max(1, int(0.1 * uk))), 0, 0, 360, (55, 50, 60), -1, A)
    cv2.ellipse(over, _ip((cx - arah * 0.1 * uk, cy - 0.12 * uk)), (max(1, int(0.3 * uk)), max(1, int(0.08 * uk))),
                arah * 20, 0, 360, (225, 225, 230), -1, A)
    ex, ey, e = cx + arah * 0.42 * uk, cy - 0.02 * uk, max(2, int(0.07 * uk))
    for sx in (-1, 1):
        cv2.line(over, (int(ex - e), int(ey - e * sx)), (int(ex + e), int(ey + e * sx)), (245, 245, 245), t, A)
    cv2.addWeighted(over, a, roi, 1 - a, 0, dst=roi)


def gambar_bentol(img, x, y, r, umur):
    """Bentol merah bekas gigitan (berdenyut pelan, garis gatal saat baru)."""
    rr = max(3.0, r * (1 + 0.07 * math.sin(umur * 6)))
    R = int(rr * 1.5) + 2
    lp = _lapis(img, x - R, y - R, x + R, y + R)
    if lp is None:
        return
    roi, over, (ox, oy) = lp
    c = (int(x - ox), int(y - oy))
    cv2.circle(over, c, int(rr * 1.4), (120, 130, 240), -1, A)
    cv2.circle(over, c, int(rr), (70, 70, 225), -1, A)
    cv2.addWeighted(over, 0.6, roi, 0.4, 0, dst=roi)
    cv2.ellipse(img, (int(x - 0.3 * rr), int(y - 0.35 * rr)), (max(1, int(0.3 * rr)), max(1, int(0.18 * rr))), -30,
                0, 360, (225, 225, 255), -1, A)
    cv2.circle(img, (int(x), int(y)), max(1, int(0.13 * rr)), (30, 25, 140), -1, A)
    if umur < 2.5:
        for k in range(3):
            aa = -2.2 + k * 0.7
            cv2.line(img, _ip((x + math.cos(aa) * rr * 1.6, y + math.sin(aa) * rr * 1.6)),
                     _ip((x + math.cos(aa) * rr * 2.2, y + math.sin(aa) * rr * 2.2)), (60, 60, 230),
                     max(1, int(rr * 0.12)), A)


def gambar_plak(img, x, y, r, k, acak, teks="PLAK!"):
    """Ledakan komik PLAK! (k = 0..1 umur animasi)."""
    if k >= 1:
        return
    sc = (0.55 + 0.55 * min(1.0, k / 0.1)) * (1.0 if k < 0.65 else max(0.25, 1 - (k - 0.65) / 0.35))
    R = r * sc
    n = len(acak) // 2
    luar, dalam = [], []
    for i in range(2 * n):
        aa = i * math.pi / n + acak[0]
        rr = R * ((0.95 + 0.25 * acak[i]) if i % 2 == 0 else (0.55 + 0.1 * acak[i]))
        luar.append((x + math.cos(aa) * rr, y + math.sin(aa) * rr))
        dalam.append((x + math.cos(aa) * rr * 0.62, y + math.sin(aa) * rr * 0.62))
    pl = np.int32(np.round(luar))
    cv2.fillPoly(img, [pl], (30, 210, 255), A)
    cv2.polylines(img, [pl], True, (40, 40, 220), max(2, int(R * 0.06)), A)
    cv2.fillPoly(img, [np.int32(np.round(dalam))], (230, 250, 255), A)
    if teks:
        _teks(img, teks, x, y + R * 0.16, R / 85.0, (40, 40, 230), max(2, int(R / 24)))


def gambar_wush(img, x, y, r, k, s):
    """Kepulan kecil saat tepukan tidak kena apa-apa."""
    if k >= 1:
        return
    for i in range(3):
        aa = i * 2.1 + 0.5
        c = (int(x + math.cos(aa) * r * 0.35 * k), int(y + math.sin(aa) * r * 0.35 * k))
        cv2.circle(img, c, max(2, int(r * (0.25 + 0.45 * k) * (1 - 0.15 * i))), (235, 235, 235),
                   max(1, int(3 * s * (1 - k))), A)
    if k < 0.6:
        _teks(img, "wush", x, y + 8 * s, 0.6 * s, (225, 225, 225), 1)


def gambar_tangan(img, cx, cy, s, sisi):
    """Tangan kartun dilihat dari samping untuk piktogram. sisi = -1 tangan kiri, 1 tangan kanan."""
    kulit, gelap = (150, 195, 245), (90, 135, 195)
    t = max(2, int(0.05 * s))
    jempol = (int(cx + sisi * 0.3 * s), int(cy + 0.05 * s))
    sumbu = (max(1, int(0.11 * s)), max(1, int(0.25 * s)))
    cv2.ellipse(img, jempol, (sumbu[0] + t, sumbu[1] + t), sisi * 25, 0, 360, GARIS, -1, A)
    cv2.ellipse(img, jempol, sumbu, sisi * 25, 0, 360, kulit, -1, A)
    pts = [(cx + 0.27 * s * math.cos(math.radians(a)), cy - 0.38 * s - 0.27 * s * math.sin(math.radians(a)))
           for a in range(0, 181, 15)]
    pts += [(cx - 0.27 * s, cy + 0.38 * s), (cx - 0.2 * s, cy + 0.62 * s), (cx + 0.2 * s, cy + 0.62 * s),
            (cx + 0.27 * s, cy + 0.38 * s)]
    pl = np.int32(np.round(pts))
    cv2.fillPoly(img, [pl], kulit, A)
    cv2.polylines(img, [pl], True, GARIS, t, A)
    for k in (-1, 0, 1):
        x_ = int(cx + k * 0.13 * s)
        cv2.line(img, (x_, int(cy - 0.55 * s)), (x_, int(cy - 0.25 * s)), gelap, max(1, int(0.03 * s)), A)
    cv2.rectangle(img, (int(cx - 0.24 * s), int(cy + 0.6 * s)), (int(cx + 0.24 * s), int(cy + 0.78 * s)),
                  (200, 120, 60), -1)
    cv2.rectangle(img, (int(cx - 0.24 * s), int(cy + 0.6 * s)), (int(cx + 0.24 * s), int(cy + 0.78 * s)), GARIS, t)


def ikon(img, c, r):
    """Ikon menu: nyamuk di tengah ledakan PLAK, dua tangan siap menepuk."""
    x, y = c
    gambar_plak(img, x, y, 0.62 * r, 0.3, PIKTO_ACAK, "")
    gambar_nyamuk(img, x, y - 0.02 * r, 0.6 * r, 0.37)
    gambar_tangan(img, x - 0.74 * r, y + 0.12 * r, 0.62 * r, -1)
    gambar_tangan(img, x + 0.74 * r, y + 0.12 * r, 0.62 * r, 1)


games.IKON["NYAMUK"] = ikon


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class Serangga:
    __slots__ = ("jenis", "x", "y", "vx", "vy", "uk", "laju", "hp", "state", "t0", "tx", "ty", "t_tgt", "ph",
                 "spot", "isi", "pusing", "kenyang", "arah", "luka", "umur")

    def __init__(self, jenis, x, y, h, gt, rng):
        J = JENIS[jenis]
        self.jenis, self.x, self.y = jenis, float(x), float(y)
        self.vx = self.vy = 0.0
        self.uk = J["uk"] * h
        self.laju, self.hp, self.umur = J["laju"], J["hp"], J["umur"]
        self.state, self.t0 = "terbang", gt  # terbang / turun (menuju tempat hinggap) / hisap / kabur
        self.tx, self.ty, self.t_tgt = float(x), float(y), -1.0
        self.ph = float(rng.uniform(0, 2 * math.pi))
        self.spot, self.isi, self.pusing = None, 0.0, 0.0
        self.kenyang = self.luka = False
        self.arah = 1


class Nyamuk(Game):
    NAME = "NYAMUK"
    NEEDS_FACE = True
    PAKAI_SUARA = True
    HELP = ["TEPUK NYAMUK: TEPUK kedua telapak tangan tepat di nyamuk | 2 nyamuk sekali tepuk = COMBO",
            "Nyamuk hinggap di wajah? tepuk di depan wajahmu sebelum menggigit | kupu-kupu jangan, lalat emas = bonus"]
    TOAST = "TEPUK NYAMUK: tepuk kedua tanganmu tepat di nyamuk!"

    def __init__(self, sfx=None, scores=None, sound_on=None):
        super().__init__(sfx, scores)
        self.sound_on = sound_on or (lambda: True)
        self.rng = np.random.default_rng()
        self.now = 0.0
        self.reset(0.0)

    # ---------- suara ----------
    def enter(self, now):
        pg.musik().siapkan("nyamuk", buat_suara)
        self.reset(now)

    def leave(self):
        pg.musik().loop("nyamuk_dengung", 0.0)

    def _bunyi(self, nama, cadangan=None, gain=1.0):
        """Bunyi sintetis kalau sudah siap, kalau tidak pakai suara sistem (cadangan)."""
        m = pg.musik()
        if m.ok and nama in m.shots:
            m.play(nama, gain)
        elif cadangan:
            self.sfx(cadangan)

    # ---------- status ----------
    def reset(self, now, siap=True):
        self.state, self.t0, self.t_state, self.gt = ("siap" if siap else "intro"), now, 0.0, 0.0
        self.score, self.lives, self.gel = 0, NYAWA, 0
        self.antre, self.maks, self.p_hinggap, self.kec, self.lama_hisap = [], 2, 0.1, KECEPATAN, LAMA_HISAP
        self.t_spawn, self.subjudul, self.bonus = 0.0, "", 0
        self.serangga, self.latihan = [], None
        self.gepeng, self.ledakan, self.wush, self.popups, self.bentol, self.partikel = [], [], [], [], [], []
        self.tracks, self.riwayat, self.next_id = [], {}, 0
        self.siaga, self.t_tepuk = True, -9.0
        self.t_tangan = self.t_dua = now
        self.jeda = False
        self.wajah, self.t_wajah, self.wfw, self.wc, self.wr = None, -9.0, 100.0, None, 100.0
        self.banner, self.dikenal = None, set()
        self.n_tepuk = self.n_combo = self.meleset = self.digigit_gel = 0
        self.t_meleset = -9.0
        self.goyang, self.merah = (-9.0, 0.0, 0.0), -9.0
        self.rekor_baru = False
        self.tepuk_terakhir = []
        self._ukuran = None

    def buttons(self, w, h):
        if self.state == "selesai" and self.now - self.t0 > 1.0:
            return self.center_buttons(["NYAMUK:MAIN LAGI"], w, h, 0.7)
        return []

    def click(self, label, now):
        if label == "NYAMUK:MAIN LAGI" and self.state == "selesai":
            self.reset(now, siap=False)
            self._gelombang_baru(now)

    # ---------- per frame ----------
    def update(self, hands, labels, now, dt, w, h):
        self.now, self.w, self.h = now, w, h
        dt = min(max(dt, 0.0), 0.1)
        if self._ukuran != (w, h):
            if self._ukuran is not None:
                self._skala_ulang(w / self._ukuran[0], h / self._ukuran[1])
            self._ukuran = (w, h)
        m = pg.musik()
        m.master = pg.VOLUME if self.sound_on() else 0.0
        self._lacak_wajah(now)
        tepuk = self._lacak_tangan(hands, now)
        self.tepuk_terakhir = tepuk
        if hands:
            self.t_tangan = now
        if len(hands) >= 2:
            self.t_dua = now
        aktif = self.state in ("intro", "main", "beres")
        self.jeda = aktif and now - self.t_tangan > 1.5
        st = self.state
        if st == "siap":
            self.gt += dt
            self._update_siap(tepuk, now, dt, w, h)
        elif st == "mulai":
            self.gt += dt
            if now - self.t0 > 0.9:
                self._gelombang_baru(now)
        elif aktif and not self.jeda:
            self.gt += dt
            if st == "intro" and self.gt - self.t_state > LAMA_INTRO:
                self.state, self.t_state = "main", self.gt
            if self.state == "main":
                self._spawn_tick(now)
                self._putuskan_hinggap(dt)
            self._update_serangga(dt, now, w, h)
            for cx, cy, hs in tepuk:
                if self.state != "selesai":
                    self._proses_tepuk(cx, cy, hs, now)
            if self.state == "main" and not self.antre and not self._nyamuk_hidup():
                self._beres(now)
            elif self.state == "beres" and self.gt - self.t_state > LAMA_BERES:
                self._gelombang_baru(now)
        elif st == "selesai":
            self._update_serangga(dt, now, w, h)
        self._update_efek(dt, now)
        m.loop("nyamuk_dengung", self._level_dengung(w, h))

    def _skala_ulang(self, fx, fy):
        """Ukuran layar berubah di tengah permainan: sesuaikan posisi & ukuran serangga, buang efek sementara."""
        for q in self.serangga + ([self.latihan] if self.latihan is not None else []):
            q.x, q.y, q.tx, q.ty, q.vx, q.vy, q.uk = q.x * fx, q.y * fy, q.tx * fx, q.ty * fy, q.vx * fx, q.vy * fy, q.uk * fy
            if q.spot and q.spot[0] == "layar":
                q.spot = ("layar", q.spot[1] * fx, q.spot[2] * fy)
        for b in self.bentol:
            b["x"], b["y"] = b["x"] * fx, b["y"] * fy
            if b["spot"] and b["spot"][0] == "layar":
                b["spot"] = ("layar", b["spot"][1] * fx, b["spot"][2] * fy)
        self.tracks, self.riwayat, self.wajah = [], {}, None
        self.gepeng, self.ledakan, self.wush, self.popups, self.partikel = [], [], [], [], []

    # ---------- wajah ----------
    def _lacak_wajah(self, now):
        fs = [f for f in (self.faces or []) if len(f) > 454]
        if not fs:
            return
        f = max(fs, key=lambda q: dist(q[234], q[454]))
        self.wajah, self.t_wajah = f, now
        self.wfw = max(20.0, dist(f[234], f[454]))
        self.wc = ((f[234][0] + f[454][0]) / 2, (f[10][1] + f[152][1]) / 2)
        self.wr = 0.62 * max(self.wfw, dist(f[10], f[152]))

    def _wajah_kini(self):
        """Wajah terakhir (tetap dipakai 0,6 detik sesudah hilang, mis. tertutup tangan saat menepuk)."""
        return self.wajah if self.wajah is not None and self.now - self.t_wajah < 0.6 else None

    def _pos_spot(self, spot):
        if spot is None:
            return None
        if spot[0] == "wajah":
            f = self._wajah_kini()
            if f is None:
                return None
            p = f[spot[1]]
            return p[0] + spot[2][0] * self.wfw, p[1] + spot[2][1] * self.wfw
        return spot[1], spot[2]

    def _pilih_spot(self):
        r = self.rng
        if self._wajah_kini() is not None:
            dipakai = {s.spot[1] for s in self.serangga if s.spot and s.spot[0] == "wajah"}
            opsi = [i for i in SPOT_WAJAH if i not in dipakai]
            if not opsi:
                return None
            return ("wajah", int(r.choice(opsi)), (float(r.uniform(-0.05, 0.05)), float(r.uniform(-0.04, 0.04))))
        if self.face_ok and self.now - self.t_wajah < 3.0:
            return None  # wajah baru saja hilang: tunggu
        return ("layar", float(r.uniform(0.3, 0.7) * self.w), float(r.uniform(0.38, 0.72) * self.h))

    # ---------- tepukan ----------
    def _lacak_tangan(self, hands, now):
        """Lacak pusat telapak, kembalikan daftar tepukan [(x, y, ukuran tangan)] di frame ini.
        Tepukan = dua telapak mendekat cepat lalu bertemu, ATAU satu tangan hilang (tertutup tangan lain)
        saat keduanya sudah dekat dan sedang mendekat cepat."""
        det = [(palm(p), max(8.0, dist(p[0], p[9]))) for p in hands if len(p) >= 21]
        for tr in self.tracks:
            tr["lihat"] = False
        cand = sorted((dist(c, tr["pos"]), i, j) for i, (c, _) in enumerate(det) for j, tr in enumerate(self.tracks))
        pakai_d, pakai_t = set(), set()
        for dd, i, j in cand:
            if i in pakai_d or j in pakai_t:
                continue
            c, s = det[i]
            tr = self.tracks[j]
            if dd > 3.0 * max(s, tr["hs"]):
                continue
            pakai_d.add(i)
            pakai_t.add(j)
            tr.update(pos=c, hs=0.7 * tr["hs"] + 0.3 * s, lihat=True, t=now)
        for i, (c, s) in enumerate(det):
            if i not in pakai_d:
                self.tracks.append(dict(id=self.next_id, pos=c, hs=s, lihat=True, t=now))
                self.next_id += 1
        lihat = [tr for tr in self.tracks if tr["lihat"]]
        for i in range(len(lihat)):
            for j in range(i + 1, len(lihat)):
                a, b = lihat[i], lihat[j]
                hs = 0.5 * (a["hs"] + b["hs"])
                d = dist(a["pos"], b["pos"])
                key = (min(a["id"], b["id"]), max(a["id"], b["id"]))
                self.riwayat.setdefault(key, []).append(
                    (now, d, 0.5 * (a["pos"][0] + b["pos"][0]), 0.5 * (a["pos"][1] + b["pos"][1]), hs))
                if d > PISAH * hs:
                    self.siaga = True  # tangan sudah berpisah lagi
        for key in list(self.riwayat):
            rw = [e for e in self.riwayat[key] if now - e[0] < 0.4]
            if rw:
                self.riwayat[key] = rw
            else:
                del self.riwayat[key]
        hasil = []
        if self.siaga:
            per_id = {tr["id"]: tr for tr in self.tracks}
            for key, rw in self.riwayat.items():
                a, b = per_id.get(key[0]), per_id.get(key[1])
                if a is None or b is None:
                    continue
                t1, d1, mx, my, hs = rw[-1]
                if a["lihat"] and b["lihat"]:
                    if t1 == now and d1 < JARAK_TEPUK * hs and self._laju_dekat(rw) >= LAJU_TEPUK * hs:
                        hasil.append((mx, my, hs))
                        break
                elif now - t1 <= 0.15:
                    v = self._laju_dekat(rw)
                    # jarak saat tangan hilang diperkirakan dari kecepatan mendekat (tepukan cepat > 0,5 tangan/frame)
                    if v < LAJU_TEPUK * hs or d1 - v * min(0.1, now - t1) >= JARAK_HILANG * hs:
                        continue
                    sisa = a if a["lihat"] else (b if b["lihat"] else None)
                    if sisa is not None:  # tangan yang masih terlihat ada di depan, tepat di titik tepukan
                        mx, my = 0.5 * (mx + sisa["pos"][0]), 0.5 * (my + sisa["pos"][1])
                    hasil.append((mx, my, hs))
                    break
            if hasil:  # tepukan terpakai: tangan harus berpisah dulu sebelum tepukan berikutnya
                self.siaga = False
                self.riwayat.clear()
                if now - self.t_tepuk < JEDA_TEPUK:
                    hasil = []  # terlalu cepat sesudah tepukan sebelumnya: diabaikan
                else:
                    self.t_tepuk = now
        self.tracks = [tr for tr in self.tracks if now - tr["t"] < 0.35]
        return hasil

    @staticmethod
    def _laju_dekat(rw):
        """Kecepatan kedua tangan saling mendekat (piksel/detik) dalam ~0,2 detik terakhir riwayat."""
        t1, d1 = rw[-1][0], rw[-1][1]
        best = 0.0
        for e in rw[:-1]:
            dt_ = t1 - e[0]
            if 0.06 <= dt_ <= 0.2:
                best = max(best, (e[1] - d1) / dt_)
        return best

    def _proses_tepuk(self, cx, cy, hs, now):
        R = KENA * hs
        kena = [s for s in self.serangga if dist((s.x, s.y), (cx, cy)) < R + 0.3 * s.uk]
        if not kena:
            self.meleset += 1
            self.t_meleset = now
            self._wush_di(cx, cy, hs, now)
            return
        self.meleset = 0
        n = 0
        for s in kena:
            j = s.jenis
            if j == "kupu":
                self._tambah_skor(JENIS[j]["poin"])
                self._popup(("JANGAN KUPU-KUPU! -25", s.x, s.y - s.uk, now, (200, 150, 255), 0.9, 1.4))
                s.pusing = 1.5
                self._kabur(s)
                self.sfx("goyang")
                continue
            if j == "emas":
                self._tambah_skor(JENIS[j]["poin"])
                self._popup(("LALAT EMAS +50", s.x, s.y - s.uk, now, (0, 215, 255), 1.0, 1.3))
                self._kilau(s.x, s.y, now, 10)
                self.serangga.remove(s)
                self.sfx("bintang")
                continue
            n += 1
            if s.hp > 1:
                s.hp -= 1
                s.pusing, s.luka, s.t_tgt = 1.8, True, -1.0
                if s.state in ("turun", "hisap"):
                    s.state, s.spot, s.isi = "terbang", None, 0.0
                self._tambah_skor(5)
                self._popup(("SEKALI LAGI!", s.x, s.y - s.uk, now, (0, 200, 255), 0.9, 1.1))
                continue
            poin = JENIS[j]["poin"] + (10 if s.state == "hisap" else 0)
            self._tambah_skor(poin)
            self._popup((f"+{poin}" + ("  DI WAJAH!" if s.state == "hisap" else ""), s.x, s.y - s.uk, now,
                                (255, 255, 255), 0.9, 1.0))
            self._tambah_gepeng(s, now)
            self.serangga.remove(s)
            self.n_tepuk += 1
        if n >= 2:
            bonus = 20 * (n - 1)
            self._tambah_skor(bonus)
            self.n_combo += 1
            self._popup((f"COMBO x{n}! +{bonus}", cx, cy - 1.5 * hs, now, (0, 230, 255), 1.3, 1.5))
            self.sfx("combo")
        self._plak(cx, cy, hs, now, max(1, n))

    def _plak(self, cx, cy, hs, now, n=1):
        self.ledakan.append(dict(x=cx, y=cy, r=(1.0 + 0.25 * (n - 1)) * hs, t0=now, acak=self.rng.random(28).tolist(),
                                 teks="PLAK!!" if n >= 2 else "PLAK!"))
        self.goyang = (now, 0.16, 0.007 * self.h * (1.5 if n >= 2 else 1.0))
        self._bunyi("plak", "pukul")

    def _wush_di(self, cx, cy, hs, now):
        self.wush.append((cx, cy, 0.9 * hs, now))
        self._bunyi("wush", None, 0.6)

    def _popup(self, q):
        """Tambah tulisan melayang; posisinya dijaga di dalam layar dan di atas bagian bawah layar."""
        msg, x, y, t0, warna, sk, umur = q
        self.popups.append((msg, min(max(x, 0.12 * self.w), 0.88 * self.w), min(y, BAWAH * self.h), t0, warna, sk, umur))

    def _tambah_skor(self, p):
        self.score = max(0, self.score + int(p))

    def _tambah_gepeng(self, s, now):
        self.gepeng.append(dict(x=s.x, y=s.y, uk=s.uk, t0=now, darah=s.isi > 0.15 or s.kenyang,
                                bentuk=self.rng.random(12).tolist(), arah=s.arah))

    def _kilau(self, x, y, now, n):
        r = self.rng
        for _ in range(n):
            a, v = r.uniform(0, 2 * math.pi), r.uniform(0.1, 0.35) * self.h
            self.partikel.append([x, y, math.cos(a) * v, math.sin(a) * v, now, r.uniform(0.4, 0.8),
                                  r.uniform(0.012, 0.022) * self.h])

    # ---------- gelombang ----------
    def _gelombang_baru(self, now):
        self.gel += 1
        n, r = self.gel, self.rng
        if n == 1:
            daftar, self.maks, self.p_hinggap = ["biasa"] * 4, 2, 0.10
            sub = "Tepuk nyamuknya dengan kedua tangan!"
        elif n == 2:
            daftar, self.maks, self.p_hinggap = ["biasa", "cepat", "biasa", "kupu", "biasa", "cepat", "biasa"], 3, 0.13
            sub = "NYAMUK CEPAT ZIG-ZAG + KUPU-KUPU (JANGAN DITEPUK!)"
        elif n == 3:
            daftar = ["biasa", "raja", "cepat", "emas", "biasa", "cepat", "raja", "biasa"]
            self.maks, self.p_hinggap = 3, 0.16
            sub = "NYAMUK RAJA (TEPUK 2X) + LALAT EMAS (BONUS)"
        else:
            daftar = [str(j) for j in r.choice(["biasa", "cepat", "raja"], size=min(14, 5 + n), p=[0.5, 0.33, 0.17])]
            for extra in ["kupu"] * (2 if n >= 6 else 1) + ["emas"]:
                daftar.insert(int(r.integers(1, len(daftar))), extra)
            self.maks, self.p_hinggap = min(6, 2 + n // 2), min(0.32, 0.10 + 0.03 * n)
            sub = "LEBIH BANYAK, LEBIH CEPAT, LEBIH SERING HINGGAP!"
        self.antre = daftar
        self.kec = KECEPATAN * min(1.6, 1 + 0.07 * (n - 1))
        self.lama_hisap = max(2.0, LAMA_HISAP - 0.1 * (n - 1))
        self.t_spawn = self.gt + LAMA_INTRO
        self.digigit_gel = 0
        self.subjudul = sub
        self.state, self.t_state = "intro", self.gt
        self.sfx("pilih")

    def _nyamuk_hidup(self):
        return [s for s in self.serangga if s.jenis in NYAMUK3 and s.state != "kabur"]

    def _spawn_tick(self, now):
        if not self.antre or self.gt < self.t_spawn:
            return
        nxt = self.antre[0]
        if nxt in NYAMUK3 and len(self._nyamuk_hidup()) >= self.maks:
            return
        self.antre.pop(0)
        w, h, r = self.w, self.h, self.rng
        sisi = int(r.choice([0, 1, 2], p=[0.4, 0.4, 0.2]))
        if sisi == 2:
            x, y = r.uniform(0.2, 0.8) * w, -0.05 * h
        else:
            x, y = (-0.04 * w if sisi == 0 else 1.04 * w), r.uniform(0.25, 0.7) * h
        self.serangga.append(Serangga(nxt, x, y, h, self.gt, r))
        self.t_spawn = self.gt + max(0.45, 1.4 - 0.08 * self.gel) * float(r.uniform(0.7, 1.3))
        if nxt in BARU and nxt not in self.dikenal:
            self.dikenal.add(nxt)
            self.banner = (BARU[nxt][0], BARU[nxt][1], now, now + 2.8)

    def _beres(self, now):
        self.state, self.t_state = "beres", self.gt
        self.bonus = 15 * self.gel + (25 if self.digigit_gel == 0 else 0)
        self._tambah_skor(self.bonus)
        for s in self.serangga:
            if s.state != "kabur":
                self._kabur(s)
        self.sfx("menang")

    def _selesai(self, now):
        self.state, self.t0 = "selesai", now
        self.rekor_baru = self.scores.submit("nyamuk", self.score)
        for s in self.serangga:
            if s.state != "kabur":
                self._kabur(s)
        self.antre = []
        self.sfx("kalah")

    # ---------- serangga ----------
    def _area(self, w, h):
        if self._wajah_kini() is not None:
            cx, cy = self.wc
            return cx, cy, max(2.4 * self.wr, 0.3 * h), max(1.5 * self.wr, 0.22 * h)
        return w / 2, 0.52 * h, 0.34 * w, 0.26 * h

    def _kabur(self, s):
        s.state, s.spot = "kabur", None
        s.tx = -0.2 * self.w if s.x < self.w / 2 else 1.2 * self.w
        s.ty = s.y + float(self.rng.uniform(-0.25, 0.1)) * self.h

    def _target_baru(self, s, w, h, area):
        r = self.rng
        if s.jenis == "emas":
            tx, ty = r.uniform(0.08, 0.92) * w, r.uniform(self.top + 0.16 * h, (BAWAH - 0.04) * h)
        else:
            cx, cy, rx, ry = area
            a, u = r.uniform(0, 2 * math.pi), math.sqrt(r.uniform(0.12, 1.0))
            tx, ty = cx + math.cos(a) * rx * u, cy + math.sin(a) * ry * u
        s.tx = min(max(tx, 0.05 * w), 0.95 * w)
        s.ty = min(max(ty, self.top + 0.15 * h), BAWAH * h)
        lo, hi = GANTI[s.jenis]
        s.t_tgt = self.gt + float(r.uniform(lo, hi))

    def _gerak(self, s, dt, w, h, area):
        """Terbang berkelok (tiap jenis punya gaya), turun ke tempat hinggap, atau kabur keluar layar."""
        if dt <= 0:
            return
        gt = self.gt
        s.pusing = max(0.0, s.pusing - dt)
        if s.state in ("turun", "hisap"):
            p = self._pos_spot(s.spot)
            if p is None:  # wajah hilang: terbang lagi
                s.state, s.spot, s.isi, s.t_tgt = "terbang", None, 0.0, -1.0
            else:
                s.tx, s.ty = p
                if s.state == "hisap":
                    s.x, s.y, s.vx, s.vy = p[0], p[1], 0.0, 0.0
                    return
        if s.state == "terbang" and (gt >= s.t_tgt or math.hypot(s.tx - s.x, s.ty - s.y) < 0.03 * h):
            self._target_baru(s, w, h, area)
        dx, dy = s.tx - s.x, s.ty - s.y
        d = math.hypot(dx, dy) + 1e-6
        v0 = s.laju * self.kec * h * (0.45 if s.pusing > 0 else 1.0) * (0.6 if s.kenyang else 1.0)
        lambat = 1.0
        if s.state == "turun":
            v0 *= 1.5
            lambat = min(1.0, d / (0.05 * h) + 0.25)
            if d < max(4.0, 0.22 * s.uk):
                s.state, s.isi = "hisap", 0.0
                s.x, s.y, s.vx, s.vy = s.tx, s.ty, 0.0, 0.0
                self._bunyi("slurp", "makan", 0.7)
                return
        elif s.state == "kabur":
            v0 *= 1.3
        ux, uy = dx / d, dy / d
        j = s.jenis
        if j == "cepat":
            lat = 0.9 if math.sin(gt * 11 + s.ph) > 0 else -0.9
        elif j == "emas":
            lat = 0.7 * math.sin(gt * 9 + s.ph)
        elif j == "kupu":
            lat = 0.6 * math.sin(gt * 2.5 + s.ph)
        elif j == "raja":
            lat = 0.45 * math.sin(gt * 2.2 + s.ph)
        else:
            lat = 0.65 * math.sin(gt * 4.3 + s.ph)
        if s.state == "turun":
            lat *= 0.25
        mvx = (ux - uy * lat) * v0 * lambat
        mvy = (uy + ux * lat) * v0 * lambat
        if j == "kupu":
            mvy += 0.6 * v0 * math.sin(gt * 7 + s.ph)
        k = min(1.0, KAKU[j] * dt)
        s.vx += (mvx - s.vx) * k
        s.vy += (mvy - s.vy) * k
        s.x += s.vx * dt
        s.y += s.vy * dt
        if abs(s.vx) > 0.03 * h:
            s.arah = 1 if s.vx > 0 else -1

    def _putuskan_hinggap(self, dt):
        batas = 1 if self.gel <= 2 else 2
        n = sum(1 for s in self.serangga if s.state in ("turun", "hisap"))
        for s in self.serangga:
            if n >= batas:
                return
            if (s.jenis in NYAMUK3 and s.state == "terbang" and s.pusing <= 0 and not s.kenyang
                    and self.gt - s.t0 > 2.0 and self.rng.random() < self.p_hinggap * dt):
                spot = self._pilih_spot()
                if spot is not None:
                    s.spot, s.state = spot, "turun"
                    n += 1

    def _update_serangga(self, dt, now, w, h):
        area = self._area(w, h)
        keep = []
        for s in self.serangga:
            if s.umur and s.state != "kabur" and self.gt - s.t0 > s.umur:
                self._kabur(s)
            self._gerak(s, dt, w, h, area)
            if s.state == "hisap" and self.state != "selesai":
                s.isi += dt / self.lama_hisap
                if s.isi >= 1.0:
                    self._gigit(s, now)
            if s.state == "kabur" and not (-0.1 * w < s.x < 1.1 * w and -0.15 * h < s.y < 1.15 * h):
                continue
            keep.append(s)
        self.serangga = keep

    def _gigit(self, s, now):
        p = self._pos_spot(s.spot) or (s.x, s.y)
        self.bentol.append(dict(spot=s.spot, x=p[0], y=p[1], t0=now))
        self.lives -= 1
        self.digigit_gel += 1
        s.kenyang, s.isi = True, 1.0
        self._kabur(s)
        self._popup(("GATAL! NYAWA -1", p[0], p[1] - 0.06 * self.h, now, (80, 80, 255), 1.0, 1.4))
        self.merah = now
        self.goyang = (now, 0.2, 0.006 * self.h)
        self.sfx("salah")
        if self.lives <= 0:
            self._selesai(now)

    def _update_siap(self, tepuk, now, dt, w, h):
        if self.latihan is None:
            self.latihan = Serangga("biasa", w * 0.5, h * 0.68, h, self.gt, self.rng)
            self.latihan.laju = 0.16
        s = self.latihan
        self._gerak(s, dt, w, h, (w * 0.5, h * 0.68, 0.17 * w, 0.06 * h))
        for cx, cy, hs in tepuk:
            if dist((cx, cy), (s.x, s.y)) < KENA * hs + 0.3 * s.uk:
                self._plak(cx, cy, hs, now, 1)
                self._tambah_gepeng(s, now)
                self._popup(("MANTAP!", cx, cy - 1.3 * hs, now, (80, 255, 120), 1.2, 1.0))
                self.latihan = None
                self.state, self.t0 = "mulai", now
                return
            self._wush_di(cx, cy, hs, now)
        if now - self.t0 > LAMA_SIAP:
            self.latihan = None
            self._gelombang_baru(now)

    def _update_efek(self, dt, now):
        self.popups = [q for q in self.popups if now - q[3] < q[6]]
        self.ledakan = [b for b in self.ledakan if now - b["t0"] < 0.5]
        self.wush = [q for q in self.wush if now - q[3] < 0.4]
        self.gepeng = [g for g in self.gepeng if now - g["t0"] < 1.8]
        keep = []
        for p in self.partikel:
            if now - p[4] < p[5]:
                p[0] += p[2] * dt
                p[1] += p[3] * dt
                p[2] *= max(0.0, 1 - 2.5 * dt)
                p[3] *= max(0.0, 1 - 2.5 * dt)
                keep.append(p)
        self.partikel = keep

    def _level_dengung(self, w, h):
        """Volume dengung mengikuti jarak nyamuk terbang terdekat ke wajah (atau ke tengah layar)."""
        if self.state not in ("siap", "intro", "main", "beres") or DENGUNG <= 0:
            return 0.0
        c = self.wc if self._wajah_kini() is not None else (w / 2, h / 2)
        ds = [dist((s.x, s.y), c) for s in self.serangga
              if s.jenis in NYAMUK3 and s.state in ("terbang", "turun") and -0.05 * w < s.x < 1.05 * w]
        if self.latihan is not None:
            ds.append(dist((self.latihan.x, self.latihan.y), c))
        if not ds:
            return 0.0
        lv = DENGUNG * min(1.0, max(0.15, 1.1 - min(ds) / (0.6 * h)))
        return lv * (0.25 if self.jeda else 1.0)

    # ---------- gambar ----------
    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        g0, gd, ga = self.goyang
        if now - g0 < gd and ga >= 1:
            k = 1 - (now - g0) / gd
            self._geser(img, int(round(ga * k * math.sin(now * 95))), int(round(ga * k * math.cos(now * 83))))
        if self.state != "selesai":
            self._gambar_bentol(img, now)
        for gp in self.gepeng:
            gambar_gepeng(img, gp["x"], gp["y"], gp["uk"], min(1.0, 1.4 * (1 - (now - gp["t0"]) / 1.8)), gp["darah"],
                          gp["bentuk"], gp["arah"])
        for sg in sorted(self.serangga, key=lambda q: q.state != "hisap"):
            self._gambar_serangga(img, sg, now, s)
        self._gambar_bidik(img, now, s)
        for x, y, r, t0 in self.wush:
            gambar_wush(img, x, y, r, (now - t0) / 0.4, s)
        for b in self.ledakan:
            gambar_plak(img, b["x"], b["y"], b["r"], (now - b["t0"]) / 0.5, b["acak"], b["teks"])
        for p in self.partikel:
            k = (now - p[4]) / p[5]
            gambar_bintang(img, (p[0], p[1]), p[6] * math.sin(math.pi * min(1.0, k)),
                           (255, 255, 255) if int(k * 8) % 2 else (80, 230, 255), max(1, int(2 * s)))
        if now - self.merah < 0.6:
            self._kilat_merah(img, 1 - (now - self.merah) / 0.6)
        if self.state not in ("siap", "mulai", "selesai"):
            self._hud(img, now, s)
        for msg, x, y, t0, warna, sk, umur in self.popups:
            _teks(img, msg, x, y - 50 * s * (now - t0) / umur, sk * s, warna, max(2, int(2 * sk * s)))
        st = self.state
        if st in ("siap", "mulai"):
            self._gambar_siap(img, now, s)
        elif st == "intro":
            self._pita(img, f"GELOMBANG {self.gel}", self.subjudul, (0, 255, 255), s)
        elif st == "beres":
            self._pita(img, "BERES!", f"BONUS +{self.bonus}" + ("  (TANPA DIGIGIT!)" if self.digigit_gel == 0 else ""),
                       (80, 255, 120), s)
        elif st == "selesai":
            self._gambar_akhir(img, now, s)
        if self.jeda:
            self._gambar_jeda(img, now, s)

    @staticmethod
    def _geser(img, dx, dy):
        """Guncangan layar kecil: geser isi gambar dx, dy piksel."""
        h, w = img.shape[:2]
        if (dx == 0 and dy == 0) or abs(dx) >= w or abs(dy) >= h:
            return
        src = img[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)].copy()
        img[max(0, dy):max(0, dy) + src.shape[0], max(0, dx):max(0, dx) + src.shape[1]] = src

    def _gambar_serangga(self, img, sg, now, s):
        j = sg.jenis
        x, y = sg.x, sg.y
        if sg.state != "hisap":  # getaran kecil khas serangga
            x += 0.05 * sg.uk * math.sin(now * 37 + sg.ph)
            y += 0.05 * sg.uk * math.cos(now * 41 + sg.ph)
        if j == "kupu":
            gambar_kupu(img, x, y, sg.uk, now, sg.ph, sg.pusing)
            return
        if j == "emas":
            gambar_lalat_emas(img, x, y, sg.uk, now, sg.ph, sg.arah)
            return
        ang = 0.0
        hisap = sg.state == "hisap"
        if hisap:  # ujung belalai tepat di kulit
            x, y = x - sg.arah * 0.5 * sg.uk, y - 0.44 * sg.uk
        elif math.hypot(sg.vx, sg.vy) > 1:
            ang = sg.arah * max(-0.45, min(0.45, math.atan2(sg.vy, abs(sg.vx)) * 0.5))
        if j == "raja":
            ang += 0.18 * math.sin(now * 5 + sg.ph)
        gambar_nyamuk(img, x, y, sg.uk, now, sg.ph, sg.arah, ang, j, sg.isi, hisap, sg.pusing, sg.luka)
        if hisap:
            c = (int(x + sg.arah * 0.75 * sg.uk), int(y - 0.85 * sg.uk))
            rr = max(6, int(0.26 * sg.uk))
            cv2.circle(img, c, rr, (30, 30, 30), -1, A)
            progress_ring(img, c, rr, min(1.0, sg.isi), _campur((0, 230, 255), (60, 60, 255), sg.isi))
            if int(now * 3) % 2 == 0:
                _teks(img, "SLURP", x, y - 1.25 * sg.uk, 0.55 * s, (255, 255, 255), 2)

    def _gambar_bidik(self, img, now, s):
        """Lingkaran bidik di antara dua tangan yang berdekatan (kuning = ada nyamuk, merah muda = kupu-kupu)."""
        if self.state not in ("siap", "intro", "main", "beres") or self.jeda:
            return
        lihat = [tr for tr in self.tracks if tr["lihat"]]
        best = None
        for i in range(len(lihat)):
            for j in range(i + 1, len(lihat)):
                a, b = lihat[i], lihat[j]
                hs = 0.5 * (a["hs"] + b["hs"])
                d = dist(a["pos"], b["pos"])
                if d < 4.0 * hs and (best is None or d < best[0]):
                    best = (d, (a["pos"][0] + b["pos"][0]) / 2, (a["pos"][1] + b["pos"][1]) / 2, hs)
        if best is None:
            return
        _, mx, my, hs = best
        R = KENA * hs
        isi = [q for q in self.serangga + ([self.latihan] if self.latihan is not None else [])
               if dist((q.x, q.y), (mx, my)) < R + 0.3 * q.uk]
        warna = (230, 230, 230)
        if any(q.jenis == "kupu" for q in isi):
            warna = (180, 120, 255)
        elif isi:
            warna = (0, 230, 255)
        for k in range(0, 16, 2):
            a0 = k * 22.5 + now * 40
            cv2.ellipse(img, (int(mx), int(my)), (int(R), int(R)), 0, a0, a0 + 22.5, warna, max(1, int(2 * s)), A)

    def _gambar_bentol(self, img, now):
        f = self._wajah_kini()
        for b in self.bentol:
            sp = b["spot"]
            if sp and sp[0] == "wajah":
                if f is None:
                    continue
                p = f[sp[1]]
                x, y, r = p[0] + sp[2][0] * self.wfw, p[1] + sp[2][1] * self.wfw, 0.075 * self.wfw
            else:
                x, y, r = b["x"], b["y"], 0.028 * self.h
            gambar_bentol(img, x, y, r, now - b["t0"])

    def _kilat_merah(self, img, a):
        h, w = img.shape[:2]
        t, al, c = int(0.07 * h), 0.5 * a, (40, 40, 230)
        _gelap(img, 0, 0, w, t, c, al)
        _gelap(img, 0, h - t, w, h, c, al)
        _gelap(img, 0, t, t, h - t, c, al)
        _gelap(img, w - t, t, w, h - t, c, al)

    def _hud(self, img, now, s):
        h, w = img.shape[:2]
        y = draw_score_lives(img, self.top, self.score, self.lives, s, NYAWA)
        sisa = sum(1 for j in self.antre if j in NYAMUK3) + len(self._nyamuk_hidup())
        _teks(img, f"GELOMBANG {self.gel}   |   SISA NYAMUK {sisa}", w / 2, y + int(38 * s), 0.7 * s, (255, 255, 255), 2)
        by = y + int(84 * s)
        hisap = [q for q in self.serangga if q.state == "hisap"]
        if hisap and int(now * 4) % 3 != 2:
            teks = ("NYAMUK DI WAJAHMU! TEPUK DI DEPAN WAJAH!" if hisap[0].spot and hisap[0].spot[0] == "wajah"
                    else "NYAMUK HINGGAP! TEPUK SEBELUM MENGGIGIT!")
            _gelap(img, w * 0.15, by - int(34 * s), w * 0.85, by + int(14 * s), (20, 20, 140), 0.6)
            _teks(img, teks, w / 2, by, 0.85 * s, (255, 255, 255), 2)
        elif self.banner and now < self.banner[3]:
            _gelap(img, w * 0.2, by - int(34 * s), w * 0.8, by + int(14 * s), (25, 25, 25), 0.6)
            _teks(img, self.banner[0], w / 2, by, 0.85 * s, self.banner[1], 2)
        if self.state == "main" and not self.jeda:
            lihat = [tr for tr in self.tracks if tr["lihat"]]
            if len(lihat) == 1 and now - self.t_dua > 2.5:
                px, py = lihat[0]["pos"]
                _teks(img, "PAKAI DUA TANGAN!", min(max(px, 0.12 * w), 0.88 * w), min(py - 1.6 * lihat[0]["hs"], BAWAH * h),
                      0.75 * s, (0, 230, 255), 2)
            if self.meleset >= 3 and now - self.t_meleset < 3.0:
                _teks(img, "TEPUK TEPAT DI NYAMUK!", w / 2, h * 0.75, 0.9 * s, (0, 230, 255), 2)
                _teks(img, "tunggu nyamuknya masuk ke lingkaran di antara kedua tanganmu", w / 2, h * 0.75 + 30 * s,
                      0.6 * s, (255, 255, 255), 1)

    def _pita(self, img, judul, sub, warna, s):
        h, w = img.shape[:2]
        y = int(h * 0.44)
        _gelap(img, 0, y - int(70 * s), w, y + int(64 * s), (20, 20, 20), 0.55)
        _teks(img, judul, w / 2, y, 1.9 * s, warna, 5)
        _teks(img, sub, w / 2, y + int(46 * s), 0.85 * s, (255, 255, 255), 2)

    def _gambar_siap(self, img, now, s):
        h, w = img.shape[:2]
        if self.state == "mulai":
            _teks(img, "MULAI!", w / 2, h * 0.42, 2.2 * s, (80, 255, 120), 6)
            return
        pw, ph = int(420 * s), int(170 * s)
        x0, y0 = (w - pw) // 2, int(h * 0.1) + int(70 * s)
        t1, t2 = "TEPUK TANGAN tepat di nyamuk!", "nyamuk hinggap di wajah? tepuk di depan wajahmu!"
        half = max(pw // 2 + int(24 * s),
                   cv2.getTextSize(t1, cv2.FONT_HERSHEY_SIMPLEX, 0.9 * s, 2)[0][0] // 2 + int(22 * s),
                   cv2.getTextSize(t2, cv2.FONT_HERSHEY_SIMPLEX, 0.62 * s, 1)[0][0] // 2 + int(22 * s))
        _gelap(img, w // 2 - half, y0 - int(70 * s), w // 2 + half, y0 + ph + int(86 * s), (25, 25, 25), 0.72)
        _teks(img, "TEPUK NYAMUK!", w / 2, y0 - int(22 * s), 1.3 * s, (0, 255, 255), 3)
        self._piktogram(img, x0, y0, pw, ph, now, s)
        _teks(img, t1, w / 2, y0 + ph + int(38 * s), 0.9 * s, (255, 255, 255), 2)
        _teks(img, t2, w / 2, y0 + ph + int(70 * s), 0.62 * s, (200, 225, 255), 1)
        if self.latihan is not None:
            q = self.latihan
            self._gambar_serangga(img, q, now, s)
            _teks(img, "COBA: TEPUK NYAMUK INI!", q.x, q.y - 1.3 * q.uk, 0.7 * s, (0, 230, 255), 2)
        sisa = max(0.0, LAMA_SIAP - (now - self.t0))
        c = (int(w / 2 + half - 30 * s), int(y0 - 40 * s))
        progress_ring(img, c, int(18 * s), sisa / LAMA_SIAP, (0, 255, 255))
        _teks(img, str(int(math.ceil(sisa))), c[0], c[1] + int(7 * s), 0.6 * s, (255, 255, 255), 2)

    def _piktogram(self, img, x0, y0, pw, ph, now, s):
        """Dua tangan kartun menepuk nyamuk: mendekat, PLAK!, lalu berpisah meninggalkan nyamuk gepeng."""
        cv2.rectangle(img, (x0, y0), (x0 + pw, y0 + ph), (228, 236, 242), -1)
        cv2.rectangle(img, (x0, y0), (x0 + pw, y0 + ph), (255, 255, 255), max(2, int(3 * s)))
        k = (now % 1.8) / 1.8
        cx, cy = x0 + pw / 2, y0 + ph * 0.5
        hs, uk = ph * 0.6, ph * 0.3
        jauh, rapat = 0.36 * pw, 0.16 * ph * 0.6
        plak = False
        if k < 0.45:
            u = k / 0.45
            dx = rapat + (jauh - rapat) * (1 - u ** 2.2)
            gambar_nyamuk(img, cx + 0.04 * pw * math.sin(now * 5), cy - 0.08 * ph + 0.05 * ph * math.sin(now * 9), uk,
                          now)
            if u > 0.5:  # garis gerak
                for sd in (-1, 1):
                    for kk in range(2):
                        yy = int(cy - 0.15 * ph + kk * 0.3 * ph)
                        xx = cx + sd * (dx + 0.34 * hs)
                        cv2.line(img, (int(xx), yy), (int(xx + sd * 0.1 * pw), yy), (150, 150, 150), max(1, int(2 * s)), A)
        elif k < 0.72:
            dx, plak = rapat, True
            gambar_plak(img, cx, cy - 0.05 * ph, 0.5 * ph, (k - 0.45) / 0.27 * 0.6, PIKTO_ACAK, "")
        else:
            u = (k - 0.72) / 0.28
            dx = rapat + jauh * 0.7 * u
            gambar_gepeng(img, cx, cy, uk, 1.0 - 0.5 * u, False, PIKTO_ACAK, 1)
        gambar_tangan(img, cx - dx, cy, hs, -1)
        gambar_tangan(img, cx + dx, cy, hs, 1)
        if plak:
            _teks(img, "PLAK!", cx, y0 + 0.2 * ph, 0.9 * s, (40, 40, 230), 3)

    def _gambar_jeda(self, img, now, s):
        h, w = img.shape[:2]
        y = int(h * 0.62)
        t1 = "ANGKAT KEDUA TANGANMU KE DEPAN KAMERA"
        tw = cv2.getTextSize(t1, cv2.FONT_HERSHEY_SIMPLEX, 0.85 * s, 2)[0][0]
        cx = w / 2 + 60 * s
        _gelap(img, cx - tw / 2 - 150 * s, y - int(80 * s), cx + tw / 2 + 30 * s, y + int(46 * s), (20, 20, 20), 0.7)
        hx = cx - tw / 2 - 85 * s
        b = 5 * s * math.sin(now * 5)
        gambar_tangan(img, hx - 26 * s, y - 20 * s + b, 62 * s, -1)
        gambar_tangan(img, hx + 26 * s, y - 20 * s - b, 62 * s, 1)
        _teks(img, t1, cx, y - int(22 * s), 0.85 * s, (0, 255, 255), 2)
        _teks(img, "nyamuknya ikut berhenti dulu", cx, y + int(16 * s), 0.65 * s, (255, 255, 255), 2)

    def _gambar_akhir(self, img, now, s):
        h, w = img.shape[:2]
        _gelap(img, 0, 0, w, h, (0, 0, 0), 0.5)
        self._gambar_bentol(img, now)  # bentolnya tetap kelihatan :)
        _teks(img, "NYAMUKNYA MENANG...", w / 2, h * 0.3, 1.4 * s, (255, 255, 255), 3)
        _teks(img, f"SKOR: {self.score}", w / 2, h * 0.42, 1.6 * s, (0, 255, 255), 4)
        _teks(img, f"DITEPUK {self.n_tepuk}   |   COMBO {self.n_combo}   |   GELOMBANG {self.gel}", w / 2, h * 0.51,
              0.85 * s, (255, 255, 255), 2)
        if self.rekor_baru:
            if int(now * 3) % 2 == 0:
                _teks(img, "REKOR BARU!", w / 2, h * 0.6, 1.2 * s, (80, 255, 120), 3)
        else:
            _teks(img, f"TERBAIK: {self.scores.best('nyamuk')}", w / 2, h * 0.6, 0.9 * s, (255, 255, 255), 2)
