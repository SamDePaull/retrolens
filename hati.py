"""Retrolens - HATI BERDUA (tab DATE): bikin hati berdua di depan kamera.

BEBAS     : masing-masing SATU tangan membentuk setengah hati. Makin rapi hatinya (simetris, ujung jari bertemu,
            tegak), makin heboh efeknya. Tahan sebentar = cekrek; setiap 4 foto jadi satu photostrip.
TANTANGAN : 6 pose pasangan berurutan (hati, tos, janji kelingking, tinju sapa, bingkai foto, segitiga).
            Setiap pose yang berhasil difoto; di akhir photostrip 6 foto disimpan ke hasil/.
"""
import math

import cv2
import numpy as np

import panggung as pg
from efek import Teks, blit, make_heart, to_sprite, two_hand_heart
from games import Game, ui_scale
from panggung import (SR, _filt, _noise, _norm, _t, bass, epiano, gabung, hihat, kick, kotak_musik, nada,
                      tepuk)

# ===================== PENGATURAN =====================
TAHAN_FOTO = 1.2      # BEBAS: tahan hati sekian detik -> cekrek (foto kenangan)
FOTO_PER_STRIP = 4    # BEBAS: setiap sekian foto jadi satu photostrip
TAHAN_POSE = 0.8      # TANTANGAN: tahan pose sekian detik sampai terfoto
LEWATI_DETIK = 12     # TANTANGAN: tombol LEWATI muncul kalau pose belum berhasil setelah sekian detik
# ======================================================

POSE = [
    ("HATI", "HATI", "Jempol bertemu di bawah, ujung jari bertemu di atas"),
    ("TOS", "TOS!", "Tempelkan telapak tangan kalian"),
    ("KELINGKING", "JANJI KELINGKING", "Kaitkan kelingking kalian, jari lain dilipat"),
    ("TINJU", "TINJU SAPA", "Adu kepalan tangan kalian pelan-pelan"),
    ("BINGKAI", "BINGKAI FOTO", "Masing-masing bentuk huruf L di pojok yang berseberangan"),
    ("SEGITIGA", "SEGITIGA", "Ujung telunjuk bertemu di atas, ujung jempol di bawah, jari lurus"),
]
# tingkat kerapian hati (BEBAS): (persen minimal, nama, warna)
TINGKAT = [(0, "LUMAYAN", (235, 235, 235)), (55, "MANIS", (230, 200, 255)), (75, "CANTIK!", (210, 150, 255)),
           (90, "SEMPURNA!", (120, 230, 255))]
PUJIAN = ["SO SWEET!", "KOMPAK!", "MANTAP!", "GEMES!", "SERASI!"]
MERAH_MUDA = [(150, 80, 255), (200, 130, 255), (120, 60, 230), (205, 170, 255)]
UNGU_TUA = (70, 20, 70)
TINTA = (120, 50, 190)

d, hsize, palm = pg.d, pg.hsize, pg.palm


# ---------------------------------------------------------------------
# Geometri & deteksi pose (a = tangan kiri layar, b = tangan kanan, u = jari tegak)
# ---------------------------------------------------------------------

def _tengah(*pts):
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def _vek(p, i, j):
    return (p[j][0] - p[i][0], p[j][1] - p[i][1])


def _sudut(u, v):
    nu, nv = math.hypot(*u), math.hypot(*v)
    if nu < 1e-6 or nv < 1e-6:
        return 0.0
    return math.degrees(math.acos(max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) / (nu * nv)))))


def _klip(x):
    return max(0.0, min(1.0, x))


def _hasil(ok, c=None, hint=None, bentuk=None):
    return dict(ok=ok, c=c, hint=hint, bentuk=bentuk)


def _ukuran(a, b):
    return (hsize(a) + hsize(b)) / 2


def telunjuk_lurus(p):
    return _sudut(_vek(p, 5, 6), _vek(p, 6, 8)) < 40


def pose_hati(a, b, ua, ub):
    s = _ukuran(a, b)
    r = two_hand_heart(a, b, ua, ub)
    if r is None:
        if d(a[4], b[4]) > 0.7 * s:
            return _hasil(False, hint="Pertemukan ujung JEMPOL kalian di bawah")
        return _hasil(False, hint="Pertemukan ujung jari di atas, lengkungkan seperti hati")
    c, size = r
    return _hasil(True, c, bentuk=("hati", size))


def pose_tos(a, b, ua, ub):
    s = _ukuran(a, b)
    if sum(ua[1:]) < 3 or sum(ub[1:]) < 3:
        return _hasil(False, hint="Buka telapak tangan kalian lebar-lebar")
    pa, pb = palm(a), palm(b)
    if d(pa, pb) > 1.15 * s:
        return _hasil(False, hint="Tempelkan telapak kalian: TOS!")
    return _hasil(True, _tengah(pa, pb), bentuk=("sentuh",))


def _ujung_kelingking(p):
    """Titik-titik di separuh ujung kelingking (bukan buku jari, supaya adu kepalan tidak ikut terhitung)."""
    return [p[19], p[20], _tengah(p[19], p[20]), _tengah(p[18], p[19])]


def pose_kelingking(a, b, ua, ub):
    s = _ukuran(a, b)
    if ua[1] or ua[2] or ub[1] or ub[2]:
        return _hasil(False, hint="Lipat jari lain, sisakan KELINGKING")
    dd, x, y = min(((d(x, y), x, y) for x in _ujung_kelingking(a) for y in _ujung_kelingking(b)), key=lambda q: q[0])
    if dd > 0.4 * s:
        return _hasil(False, hint="Kaitkan kelingking kalian")
    return _hasil(True, _tengah(x, y), bentuk=("sentuh",))


def pose_tinju(a, b, ua, ub):
    s = _ukuran(a, b)
    if any(ua[1:]) or any(ub[1:]):
        return _hasil(False, hint="Kepalkan tangan kalian")
    K = (5, 6, 9, 10, 13, 14, 17, 18)
    dd, x, y = min(((d(a[i], b[j]), a[i], b[j]) for i in K for j in K), key=lambda q: q[0])
    if dd > 0.6 * s:
        return _hasil(False, hint="Adu kepalan kalian di tengah")
    return _hasil(True, _tengah(x, y), bentuk=("sentuh",))


def _potong_garis(p1, p2, p3, p4):
    """Titik potong garis p1-p2 dengan garis p3-p4 (None kalau sejajar)."""
    den = (p1[0] - p2[0]) * (p3[1] - p4[1]) - (p1[1] - p2[1]) * (p3[0] - p4[0])
    if abs(den) < 1e-6:
        return None
    t = ((p1[0] - p3[0]) * (p3[1] - p4[1]) - (p1[1] - p3[1]) * (p3[0] - p4[0])) / den
    return (p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1]))


def bentuk_L(p, u):
    """Huruf L (jempol & telunjuk tegak lurus, jari lain terlipat) -> titik sudut L, atau None."""
    s = hsize(p)
    if not u[1] or sum(u[2:]) >= 2 or d(p[4], p[5]) < 0.6 * s:
        return None
    if not 45 < _sudut(_vek(p, 2, 4), _vek(p, 5, 8)) < 135:
        return None
    mid = _tengah(p[2], p[5])
    c = _potong_garis(p[2], p[4], p[5], p[8])
    if c is None or d(c, mid) > 1.2 * s:
        return mid
    return c


def _arah_L(p, D):
    """Lengan huruf L terbuka ke arah D (satu lengan tegak, satu mendatar)."""
    def ke(v, ax):
        L = math.hypot(*v)
        return L > 1e-6 and abs(v[ax]) > 0.45 * L and (v[ax] > 0) == (D[ax] > 0)
    th, ix = _vek(p, 2, 4), _vek(p, 5, 8)
    return (ke(ix, 1) and ke(th, 0)) or (ke(ix, 0) and ke(th, 1))


def pose_bingkai(a, b, ua, ub):
    s = _ukuran(a, b)
    ca, cb = bentuk_L(a, ua), bentuk_L(b, ub)
    if ca is None or cb is None:
        return _hasil(False, hint="Masing-masing bentuk huruf L dengan jempol + telunjuk")
    D = (cb[0] - ca[0], cb[1] - ca[1])
    if abs(D[0]) < 1.2 * s or abs(D[1]) < 0.8 * s:
        return _hasil(False, hint="Taruh huruf L kalian di pojok berseberangan (kiri bawah + kanan atas)")
    if not (_arah_L(a, D) and _arah_L(b, (-D[0], -D[1]))):
        return _hasil(False, hint="Buka huruf L ke arah pasangan, jadi bingkai foto")
    (x0, x1), (y0, y1) = sorted((ca[0], cb[0])), sorted((ca[1], cb[1]))
    return _hasil(True, _tengah(ca, cb), bentuk=("bingkai", (x0, y0, x1, y1), ca, cb))


def pose_segitiga(a, b, ua, ub):
    s = _ukuran(a, b)
    if not (ua[1] and ub[1] and telunjuk_lurus(a) and telunjuk_lurus(b)):
        return _hasil(False, hint="Luruskan telunjuk kalian, ujungnya bertemu di atas")
    if d(a[8], b[8]) > 0.6 * s:
        return _hasil(False, hint="Pertemukan ujung TELUNJUK kalian di atas")
    if d(a[4], b[4]) > 0.8 * s:
        return _hasil(False, hint="Pertemukan ujung JEMPOL kalian di bawah")
    apex, base = _tengah(a[8], b[8]), _tengah(a[4], b[4])
    if apex[1] > base[1] - 0.8 * s:
        return _hasil(False, hint="Telunjuk di atas, jempol di bawah")
    return _hasil(True, _tengah(apex, base), bentuk=("segitiga", [apex, a[2], b[2]]))


DETEKSI = {"HATI": pose_hati, "TOS": pose_tos, "KELINGKING": pose_kelingking, "TINJU": pose_tinju,
           "BINGKAI": pose_bingkai, "SEGITIGA": pose_segitiga}


def kerapian_hati(a, b):
    """0..1: seberapa rapi hati dua tangan: ujung jempol & ujung jari bertemu, simetris seperti cermin, tegak.
    Simetri diukur dari tinggi pergelangan, kemiringan tangan, dan letak tengah hati (tidak terpengaruh besar
    kecilnya tangan, jadi pasangan dengan ukuran tangan berbeda tetap bisa dapat nilai tinggi)."""
    s = _ukuran(a, b)
    k1 = _klip(1 - (d(a[4], b[4]) - 0.2 * s) / (0.5 * s))
    top = min(((a[i], b[i]) for i in (8, 12)), key=lambda q: d(*q))
    k2 = _klip(1 - (d(*top) - 0.2 * s) / (0.55 * s))
    cx = (top[0][0] + top[1][0] + a[4][0] + b[4][0]) / 4
    tinggi = _klip(1 - abs(a[0][1] - b[0][1]) / (0.6 * s))
    ta = math.degrees(math.atan2(a[9][1] - a[0][1], a[9][0] - a[0][0]))
    tb = math.degrees(math.atan2(b[9][1] - b[0][1], -(b[9][0] - b[0][0])))  # dicerminkan
    miring = _klip(1 - abs((ta - tb + 180) % 360 - 180) / 35)
    tengah = _klip(1 - abs((cx - a[0][0]) - (b[0][0] - cx)) / (0.6 * s))
    idx = (0, 2, 4, 5, 8, 9, 12)
    err = sum(math.hypot((cx - a[i][0]) - (b[i][0] - cx), a[i][1] - b[i][1]) for i in idx) / (len(idx) * s)
    cermin = _klip(1 - err / 0.8)
    k3 = (tinggi + miring + tengah + cermin) / 4
    t, bt = _tengah(*top), _tengah(a[4], b[4])
    k4 = _klip(1 - abs(math.degrees(math.atan2(t[0] - bt[0], bt[1] - t[1]))) / 30)
    return 0.22 * k1 + 0.22 * k2 + 0.38 * k3 + 0.18 * k4


def tingkat(pct):
    return max(i for i, (lo, _, _) in enumerate(TINGKAT) if pct >= lo)


def _detak(t):
    """Denyut jantung (lub-dub) 0..1, satu siklus ~0,9 detik."""
    ph = (t * 1.1) % 1.0
    return math.exp(-((ph - 0.06) / 0.05) ** 2) + 0.6 * math.exp(-((ph - 0.26) / 0.05) ** 2)


def _dtk(x):
    return f"{x:.1f}".replace(".", ",") + " dtk"


def _menit(x):
    m, sec = divmod(int(round(x)), 60)
    return f"{m}:{sec:02d}"


# ---------------------------------------------------------------------
# Ikon pose (garis sederhana)
# ---------------------------------------------------------------------

def _hati_pts(c, R, n=72):
    t = np.linspace(0, 2 * np.pi, n)
    x = 16 * np.sin(t) ** 3
    y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    y -= (y.max() + y.min()) / 2
    sc = R / 17
    return np.stack([c[0] + x * sc, c[1] + y * sc], 1)


def _garis(img, pts, col, t, tutup=False):
    cv2.polylines(img, [np.array(pts, np.float32).astype(np.int32)], tutup, col, max(1, int(t)), cv2.LINE_AA)


def _tangan_ikon(img, c, R, ang, col, t, buka=True, cermin=False):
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


def ikon_pose(img, nama, c, R, col):
    """Gambar ikon pose di titik tengah c, kira-kira selebar 2R."""
    t = max(2, int(R * 0.11))
    A = cv2.LINE_AA
    cx, cy = c
    if nama == "HATI":
        _garis(img, _hati_pts(c, R * 0.8), col, t, True)
    elif nama == "TOS":
        _tangan_ikon(img, (cx - 0.27 * R, cy + 0.12 * R), R, 20, col, t, True, cermin=False)
        _tangan_ikon(img, (cx + 0.27 * R, cy + 0.12 * R), R, -20, col, t, True, cermin=True)
        for k in (-1, 0, 1):
            a = math.radians(-90 + 40 * k)
            p0 = (cx + math.cos(a) * 0.5 * R, cy - 0.45 * R + math.sin(a) * 0.12 * R)
            p1 = (cx + math.cos(a) * 0.72 * R, cy - 0.45 * R + math.sin(a) * 0.34 * R)
            cv2.line(img, (int(p0[0]), int(p0[1])), (int(p1[0]), int(p1[1])), col, max(1, t // 2), A)
    elif nama == "KELINGKING":
        for sx in (-1, 1):
            cv2.circle(img, (int(cx + sx * 0.52 * R), int(cy + 0.28 * R)), int(0.25 * R), col, -1, A)
            cv2.line(img, (int(cx + sx * 0.4 * R), int(cy + 0.12 * R)), (int(cx + sx * 0.2 * R), int(cy - 0.1 * R)),
                     col, t, A)
        cv2.ellipse(img, (int(cx - 0.08 * R), int(cy - 0.16 * R)), (int(0.17 * R), int(0.17 * R)), 0, 120, 420, col, t, A)
        cv2.ellipse(img, (int(cx + 0.08 * R), int(cy - 0.16 * R)), (int(0.17 * R), int(0.17 * R)), 0, -60, 240, col, t, A)
    elif nama == "TINJU":
        for sx in (-1, 1):
            _tangan_ikon(img, (cx + sx * 0.44 * R, cy), R * 0.95, sx * -90, col, t, False, cermin=sx > 0)
        for k in (-1, 1):
            cv2.line(img, (int(cx), int(cy + k * 0.38 * R)), (int(cx), int(cy + k * 0.62 * R)), col, max(1, t // 2), A)
            cv2.line(img, (int(cx + 0.12 * R), int(cy + k * 0.34 * R)), (int(cx + 0.3 * R), int(cy + k * 0.52 * R)),
                     col, max(1, t // 2), A)
            cv2.line(img, (int(cx - 0.12 * R), int(cy + k * 0.34 * R)), (int(cx - 0.3 * R), int(cy + k * 0.52 * R)),
                     col, max(1, t // 2), A)
    elif nama == "BINGKAI":
        x0, y0, x1, y1 = cx - 0.78 * R, cy - 0.52 * R, cx + 0.78 * R, cy + 0.52 * R
        L = 0.45 * R
        _garis(img, [(x0, y1 - L), (x0, y1), (x0 + L, y1)], col, t)
        _garis(img, [(x1 - L, y0), (x1, y0), (x1, y0 + L)], col, t)
        tt = max(1, t // 3)
        for (p, q) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            n = 7
            for i in range(0, n, 2):
                a0, a1 = i / n, (i + 1) / n
                cv2.line(img, (int(p[0] + (q[0] - p[0]) * a0), int(p[1] + (q[1] - p[1]) * a0)),
                         (int(p[0] + (q[0] - p[0]) * a1), int(p[1] + (q[1] - p[1]) * a1)), col, tt, A)
        _garis(img, _hati_pts(c, R * 0.22), col, max(1, t // 2), True)
    elif nama == "SEGITIGA":
        _garis(img, [(cx, cy - 0.62 * R), (cx - 0.68 * R, cy + 0.48 * R), (cx + 0.68 * R, cy + 0.48 * R)], col, t, True)


# ---------------------------------------------------------------------
# Suara
# ---------------------------------------------------------------------

def buat_suara(rng):
    p = pg.Pola(76, 4)
    prog = [(48, [60, 64, 67, 71]), (45, [57, 60, 64, 67]), (41, [57, 60, 64, 65]), (43, [55, 59, 62, 67])]
    arp = [0, 2, 1, 3, 2, 1, 3, 2]
    for bar, (root, ch) in enumerate(prog):
        b0 = bar * 16
        for m in ch:
            p.taruh(epiano(nada(m), 3.0), b0, 0.06)
        for m in ch[1:]:
            p.taruh(epiano(nada(m), 1.2), b0 + 10, 0.03)
        for i, k in enumerate(arp):
            p.taruh(kotak_musik(nada(ch[k] + 12), 1.0), b0 + i * 2, 0.05 if i % 2 == 0 else 0.032)
        p.taruh(bass(nada(root), 0.9, 420), b0, 0.4)
        p.taruh(bass(nada(root + 7), 0.5, 420), b0 + 8, 0.28)
        p.taruh(bass(nada(root + 12), 0.25, 420), b0 + 14, 0.16)
        p.taruh(kick(rng), b0, 0.28)
        p.taruh(kick(rng), b0 + 8, 0.2)
        p.taruh(kick(rng), b0 + 11, 0.1)
        for bt in (4, 12):
            p.taruh(tepuk(rng), b0 + bt, 0.08)
        for st in range(0, 16, 2):
            p.taruh(hihat(rng), b0 + st + 1, 0.022)
    loops = {"hati": p.hasil(0.5)}
    S = {}
    bel = lambda m, dur=1.0: kotak_musik(nada(m), dur)  # noqa: E731
    S["kilau"] = _norm(gabung((bel(84), 0), (bel(88), 0.07), (bel(91), 0.14)), 0.4)
    S["naik1"] = _norm(gabung(*[(bel(m), i * 0.06) for i, m in enumerate((76, 79, 84))]), 0.4)
    S["naik2"] = _norm(gabung(*[(bel(m), i * 0.06) for i, m in enumerate((79, 84, 88, 91))]), 0.45)
    S["sempurna"] = _norm(gabung(*[(bel(m, 1.4), i * 0.07) for i, m in enumerate((72, 76, 79, 84, 88, 91, 96))],
                                 (epiano(nada(72), 2.0) + epiano(nada(76), 2.0) + epiano(nada(79), 2.0), 0.5)), 0.55)
    n = int(0.05 * SR)
    klik = lambda: _filt(_noise(rng, n), 1800, 9000) * np.exp(-_t(n) * 140)  # noqa: E731
    n2 = int(0.16 * SR)
    whirr = _filt(_noise(rng, n2), 600, 2500) * np.exp(-_t(n2) * 18) * 0.35
    S["cekrek"] = _norm(gabung((klik(), 0), (whirr, 0.015), (klik() * 0.8, 0.09)), 0.6)

    def dug(f0, dur=0.22):
        m = int(dur * SR)
        t = _t(m)
        f = f0 * (1 + 0.8 * np.exp(-t * 35))
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 18) * (1 - np.exp(-t * 300))
        return np.tanh(2.5 * y).astype(np.float32)
    S["detak"] = _norm(gabung((dug(72), 0), (dug(62) * 0.75, 0.16)), 0.5)
    S["pose"] = _norm(gabung((bel(79, 0.8), 0), (bel(84, 1.0), 0.12)), 0.4)
    S["berhasil"] = _norm(gabung(*[(bel(m, 1.2), i * 0.08) for i, m in enumerate((72, 76, 79, 84))], (bel(88, 1.6), 0.34)),
                          0.5)
    S["mulai"] = _norm(gabung((bel(77, 1.0), 0), (bel(81, 1.0), 0.13), (bel(84, 1.4), 0.26)), 0.5)
    S["selesai"] = _norm(gabung(*[(bel(m, 1.5), i * 0.12) for i, m in enumerate((72, 76, 79, 84, 79, 84, 88))]), 0.55)
    S["strip"] = _norm(gabung(*[(bel(m, 1.0), i * 0.07) for i, m in enumerate((72, 76, 79, 84, 88, 91, 96))]), 0.5)
    n3 = int(0.45 * SR)
    S["lewati"] = _norm(_filt(_noise(rng, n3), 300, 3000) * np.sin(np.pi * _t(n3) / 0.45) ** 2, 0.3)
    return loops, S


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class HatiBerdua(Game):
    NAME = "HATI"
    NEEDS_MASK = True
    HELP = ["HATI BERDUA: BEBAS = bentuk hati berdua, makin rapi makin heboh | TANTANGAN = 6 pose pasangan",
            "Masing-masing pakai SATU tangan. Tahan sebentar = cekrek! Photostrip tersimpan otomatis di hasil/"]

    def __init__(self, sfx=None, scores=None, sound_on=None):
        super().__init__(sfx, scores)
        self.sound_on = sound_on or (lambda: True)
        self.rng = np.random.default_rng()
        self.stage = pg.Panggung(pg.senja)
        self.parts = pg.Partikel(self.rng)
        self.teks = Teks()
        self.big = None
        self.sprites = {}
        self.now = 0.0
        self.reset(0.0)

    # ---------- suara ----------
    def enter(self, now):
        pg.musik().siapkan("hati", buat_suara)
        self.reset(now)

    def leave(self):
        pg.musik().senyap()

    def play(self, name, gain=1.0, delay=0.0):
        if self.sound_on():
            pg.musik().play(name, gain, delay)

    # ---------- status ----------
    def reset(self, now):
        self.state, self.mode, self.t0 = "pilih", None, now
        self.res, self.hint = None, None
        self.flash, self.cekrek_t = 0.0, None
        self.want_photo, self.photo_label, self.photo_pct = None, "", 0
        self.polaroid = None
        self.popups = []
        self.bokeh = []
        self.strip, self.saved, self.new_best = None, None, False
        self.end_t = now
        # BEBAS
        self.q, self.vis = 0.0, 0.0
        self.hati_t, self.hati_seen, self.lepas_t = None, -1.0, now
        self.hati_c, self.hati_size = None, 0.0
        self.tier, self.beat_i = 0, None
        self.boleh_foto = True
        self.best_q = 0
        self.fotos = []
        self.preview_t = None
        # TANTANGAN
        self.pi = 0
        self.pose_t0 = now
        self.hold, self.last_ok = 0.0, -1.0
        self.pose_c, self.bentuk = None, None
        self.sukses_t, self.pujian = None, ""
        self.foto_pose, self.waktu = [], []
        self.total, self.n_done = 0.0, 0

    def _rect_pojok(self, w):
        s = ui_scale(w)
        return (int(w - 228 * s), int(self.top + 46 * s), int(w - 18 * s), int(self.top + 98 * s))

    def buttons(self, w, h):
        if self.state == "pilih":
            return self.center_buttons(["HATI:BEBAS", "HATI:TANTANGAN"], w, h, 0.6, bw=300, bh=72)
        if self.state == "bebas":
            return [("HATI:SELESAI", self._rect_pojok(w))]
        if self.state == "tantangan" and self.sukses_t is None and self.now - self.pose_t0 > LEWATI_DETIK:
            return [("HATI:LEWATI", self._rect_pojok(w))]
        if self.state == "hasil" and self.now - self.end_t > 1.0:
            return self.center_buttons(["HATI:MAIN LAGI"], w, h, 0.86, bw=260, bh=60)
        return []

    def draw_ui(self, img, now, hover=None):
        for label, rect in self.buttons(img.shape[1], img.shape[0]):
            pg.tombol(img, rect, label.split(":")[-1], label == hover, teks=self.teks)

    def click(self, label, now):
        name = label.split(":")[-1]
        if self.state == "pilih" and name in ("BEBAS", "TANTANGAN"):
            self.state = self.mode = name.lower()
            self.t0 = now
            self.play("mulai")
            if name == "TANTANGAN":
                self.foto_pose, self.waktu, self.pi = [], [], 0
                self._pose_baru(now)
        elif self.state == "bebas" and name == "SELESAI":
            self._selesai_bebas(now)
        elif self.state == "tantangan" and name == "LEWATI":
            self.waktu.append(None)
            self.play("lewati", 0.7)
            self._pose_berikut(now)
        elif self.state == "hasil" and name == "MAIN LAGI":
            self.reset(now)

    # ---------- per frame ----------
    def update(self, hands, labels, now, dt, w, h):
        self.now = now
        self.w, self.h = w, h
        dt = min(max(dt, 0.0), 0.1)
        s = ui_scale(w)
        m = pg.musik()
        m.master = pg.VOLUME if self.sound_on() else 0.0
        m.loop("hati", {"pilih": 0.35, "bebas": 0.38 + 0.17 * self.q, "tantangan": 0.42, "hasil": 0.28}[self.state])
        a, b = pg.bagi_pemain(hands, self.faces, w)
        self.parts.update(dt)
        self.flash = max(0.0, self.flash - dt * 2.5)
        self._bokeh(dt, s)
        if self.state == "bebas":
            self._update_bebas(a, b, now, dt, s)
        elif self.state == "tantangan":
            self._update_tantangan(a, b, now, dt, s)
        elif self.state == "hasil" and self.rng.random() < dt * 3:
            self.parts.tambah("hati", self.rng.uniform(0, w), -0.05 * h, self.rng.normal(0, 30) * s,
                              self.rng.uniform(80, 160) * s, 6.0, 4 * round(self.rng.uniform(6, 11)) * s,
                              MERAH_MUDA[int(self.rng.integers(4))], g=10 * s, hambat=0.2)

    def _bokeh(self, dt, s):
        """Hati-hati kecil melayang naik di belakang badan."""
        w, h = self.w, self.h
        if not self.bokeh:
            for _ in range(18):
                self.bokeh.append([self.rng.uniform(0, w), self.rng.uniform(0, h), self.rng.uniform(20, 50) * s,
                                   self.rng.uniform(0.025, 0.06) * h, self.rng.uniform(0, 6.28), int(self.rng.integers(4))])
        if len(self.bokeh) < 22 and self.rng.random() < dt * 4:
            self.bokeh.append([self.rng.uniform(0, w), h * 1.06, self.rng.uniform(20, 50) * s,
                               self.rng.uniform(0.025, 0.06) * h, self.rng.uniform(0, 6.28), int(self.rng.integers(4))])
        boost = 1 + 2.5 * (self.q if self.state == "bebas" else self.hold if self.state == "tantangan" else 0)
        for bk in self.bokeh:
            bk[1] -= bk[2] * dt * boost
            bk[4] += dt
        self.bokeh = [bk for bk in self.bokeh if bk[1] > -0.08 * h]

    def _hati_partikel(self, c, n, kec, ukuran, s, g=-40.0):
        for _ in range(n):
            a = self.rng.uniform(-math.pi * 0.85, -math.pi * 0.15)
            v = kec * self.rng.uniform(0.4, 1.0)
            self.parts.tambah("hati", c[0] + self.rng.normal(0, 10 * s), c[1] + self.rng.normal(0, 10 * s),
                              math.cos(a) * v, math.sin(a) * v, self.rng.uniform(1.2, 2.0),
                              4 * round(ukuran * self.rng.uniform(0.7, 1.3) / 4), MERAH_MUDA[int(self.rng.integers(4))],
                              g=g * s, hambat=0.9)

    def _konfeti(self, n, s):
        for _ in range(n):
            self.parts.tambah("konfeti", self.rng.uniform(0, self.w), self.rng.uniform(-0.3, 0) * self.h,
                              self.rng.normal(0, 60) * s, self.rng.uniform(150, 350) * s, 3.5, 11 * s,
                              pg.KONFETI[int(self.rng.integers(len(pg.KONFETI)))], g=120 * s, hambat=0.8)

    # ---------- BEBAS ----------
    def _update_bebas(self, a, b, now, dt, s):
        r = pose_hati(a, b, pg.tegak(a), pg.tegak(b)) if a is not None and b is not None else None
        self.res = r
        if r is None:
            self.hint = "Masing-masing angkat SATU tangan, bentuk setengah hati"
        else:
            self.hint = r["hint"]
        if r is not None and r["ok"]:
            q = kerapian_hati(a, b)
            c, size = r["c"], r["bentuk"][1]
            if self.hati_t is None:
                self.hati_t, self.tier, self.beat_i = now, 0, None
                self.hati_c, self.hati_size = c, size
                self.q = max(self.q, q * 0.5)
                self.play("kilau", 0.6)
            self.hati_seen = now
            self.q += (q - self.q) * min(1.0, dt * 5)
            k = min(1.0, dt * 14)
            self.hati_c = (self.hati_c[0] + (c[0] - self.hati_c[0]) * k, self.hati_c[1] + (c[1] - self.hati_c[1]) * k)
            self.hati_size += (size - self.hati_size) * min(1.0, dt * 10)
        elif self.hati_t is not None and now - self.hati_seen > 0.25:  # sebentar hilang = masih dianggap hati
            self.hati_t, self.lepas_t = None, now
        if self.hati_t is None:
            self.q = max(0.0, self.q - dt * 1.5)
            self.vis = max(0.0, self.vis - dt * 4)
            if not self.boleh_foto and now - self.lepas_t > 0.5:
                self.boleh_foto = True
            return
        self.vis = min(1.0, self.vis + dt * 6)
        q, c = self.q, self.hati_c
        pct = int(round(q * 100))
        lvl = tingkat(pct)
        if lvl > self.tier and now - self.hati_t > 0.35:
            self.tier = lvl
            self._naik(lvl, c, s)
        # efek terus-menerus: hati beterbangan dari tengah, kilau, hujan hati kalau rapi
        if self.rng.random() < dt * (2 + 22 * q * q):
            self._hati_partikel(c, 1, (140 + 160 * q) * s, (22 + 26 * q) * s, s)
        if self.rng.random() < dt * 14 * q:
            ang = self.rng.uniform(0, 2 * math.pi)
            rr = self.hati_size * self.rng.uniform(0.5, 0.9)
            self.parts.tambah("kilau", c[0] + math.cos(ang) * rr, c[1] + math.sin(ang) * rr, 0, -20 * s, 0.6,
                              (12 + 10 * q) * s, (220, 200, 255))
        if q > 0.75 and self.rng.random() < dt * 40 * (q - 0.6):
            self.parts.tambah("hati", self.rng.uniform(0, self.w), -0.05 * self.h, self.rng.normal(0, 30) * s,
                              self.rng.uniform(140, 240) * s, 5.0, 4 * round(self.rng.uniform(6, 12)) * s,
                              MERAH_MUDA[int(self.rng.integers(4))], g=30 * s, hambat=0.3)
        bi = int((now - self.hati_t) * 1.1)
        if bi != self.beat_i:
            self.beat_i = bi
            self.play("detak", 0.3 + 0.4 * q)
        if self.boleh_foto and now - self.hati_t >= TAHAN_FOTO:
            self.boleh_foto = False
            self.want_photo = now
            self.photo_label, self.photo_pct = f"Hati {pct}% - {TINGKAT[lvl][1]}", pct
            self.best_q = max(self.best_q, pct)
            if self.scores.submit("hati", pct):
                self.new_best = True
                self.popups.append(("REKOR BARU!", now))
            self.play("cekrek")
            self.cekrek_t = now

    def _naik(self, lvl, c, s):
        if lvl >= 3:
            self.play("sempurna")
            self.flash = 1.0
            self._hati_partikel(c, 22, 620 * s, 40 * s, s, g=160)
            self.parts.ledak("kilau", c, 18, 700 * s, 0.9, 24 * s, (160, 230, 255))
            self._konfeti(70, s)
        else:
            self.play("naik2" if lvl == 2 else "naik1")
            self.flash = 0.45
            self._hati_partikel(c, 6 + 5 * lvl, 420 * s, 32 * s, s, g=120)

    def _foto_bebas(self, foto, now):
        pct = self.photo_pct
        self.fotos.append((foto, self.photo_label, (40, 120, 200) if pct >= 90 else TINTA, pct))
        if len(self.fotos) >= FOTO_PER_STRIP:
            self._buat_strip(now)

    def _buat_strip(self, now):
        if self.mode == "bebas":
            best = max(f[3] for f in self.fotos)
            self.strip = pg.photostrip(self.fotos, "HATI BERDUA", f"{pg.tanggal()}  -  hati terapi {best}%",
                                       kertas=(238, 228, 255), tinta=TINTA, kolom=1, lebar_foto=420)
            self.fotos = []
            self.preview_t = now
            self.polaroid = None
        else:
            n = len(POSE)
            self.strip = pg.photostrip(self.foto_pose, "HATI BERDUA",
                                       f"Tantangan pose  -  {pg.tanggal()}  -  {self.n_done}/{n} pose  -  "
                                       f"{_menit(self.total)}", kertas=(238, 228, 255), tinta=TINTA, kolom=2,
                                       lebar_foto=440)
        self.play("strip", 0.8, 0.2)
        if pg.FOTO_OTOMATIS:
            try:
                path = pg.simpan(self.strip, "hati")
                self.saved = "Photostrip: hasil/" + path.replace("\\", "/").split("/")[-1]
            except Exception as e:
                self.saved = f"Gagal menyimpan: {e}"

    def _selesai_bebas(self, now):
        if self.fotos:
            self._buat_strip(now)
        self.state, self.end_t = "hasil", now
        self.play("selesai")
        self._konfeti(90, ui_scale(self.w))

    # ---------- TANTANGAN ----------
    def _pose_baru(self, now):
        self.pose_t0 = now
        self.hold, self.last_ok = 0.0, -1.0
        self.pose_c, self.bentuk, self.res = None, None, None
        self.sukses_t = None
        self.play("pose", 0.7)

    def _pose_berikut(self, now):
        self.pi += 1
        if self.pi >= len(POSE):
            self._selesai_tantangan(now)
        else:
            self._pose_baru(now)

    def _update_tantangan(self, a, b, now, dt, s):
        if self.sukses_t is not None:
            if now - self.sukses_t > 2.3:
                self._pose_berikut(now)
            return
        key = POSE[self.pi][0]
        if a is None or b is None:
            self.res, self.hint = None, "Butuh DUA tangan: masing-masing angkat satu"
        else:
            r = DETEKSI[key](a, b, pg.tegak(a), pg.tegak(b))
            self.res, self.hint = r, r["hint"]
            if r["ok"] and now - self.pose_t0 > 0.6:
                self.last_ok = now
                self.bentuk = r["bentuk"]
                k = min(1.0, dt * 14)
                c = r["c"]
                self.pose_c = c if self.pose_c is None else (self.pose_c[0] + (c[0] - self.pose_c[0]) * k,
                                                             self.pose_c[1] + (c[1] - self.pose_c[1]) * k)
        if now - self.last_ok < 0.25:  # deteksi sesekali hilang sebentar = masih dianggap menahan pose
            if self.hold == 0:
                self.play("kilau", 0.5)
            self.hold = min(1.0, self.hold + dt / TAHAN_POSE)
            if self.rng.random() < dt * 12 and self.pose_c is not None:
                self.parts.ledak("kilau", self.pose_c, 1, 160 * s, 0.6, 14 * s, (220, 200, 255))
            if self.hold >= 1.0:
                self._sukses(now, s)
        else:
            self.hold = max(0.0, self.hold - dt * 1.5)

    def _sukses(self, now, s):
        self.sukses_t = now
        dur = now - self.pose_t0
        self.waktu.append(dur)
        nama = POSE[self.pi][1]
        self.want_photo = now
        self.photo_label = f"{self.pi + 1}. {nama} - {_dtk(dur)}"
        self.pujian = PUJIAN[int(self.rng.integers(len(PUJIAN)))]
        self.play("cekrek")
        self.play("berhasil", 0.8, 0.25)
        self.cekrek_t = now
        c = self.pose_c
        self._hati_partikel(c, 16, 560 * s, 38 * s, s, g=160)
        self.parts.ledak("kilau", c, 14, 600 * s, 0.9, 22 * s, (180, 230, 255))
        self._konfeti(50, s)

    def _selesai_tantangan(self, now):
        self.state, self.end_t = "hasil", now
        done = [t for t in self.waktu if t is not None]
        self.total, self.n_done = sum(done), len(done)
        if self.n_done == len(POSE):
            self.new_best = self.scores.submit("hati_tantangan", round(self.total, 1), lower=True)
        if self.foto_pose:
            self._buat_strip(now)
        self.play("selesai")
        self._konfeti(120, ui_scale(self.w))

    # ---------- sprite ----------
    def _jantung(self, S):
        """Sprite hati besar (dibuat sekali, diperkecil sesuai ukuran)."""
        if self.big is None:
            self.big = to_sprite(*make_heart(320, (150, 80, 255), False))
        P8, I8 = self.big
        S = max(8, int(S))
        interp = cv2.INTER_AREA if S < P8.shape[0] else cv2.INTER_LINEAR
        return cv2.resize(P8, (S, S), interpolation=interp), cv2.resize(I8, (S, S), interpolation=interp)

    def _hati_kecil(self, S, warna, alpha=1.0):
        key = (S, warna, alpha)
        if key not in self.sprites:
            P, A = make_heart(S, warna, False)
            self.sprites[key] = to_sprite(P * alpha, A * alpha)
        return self.sprites[key]

    # ---------- gambar ----------
    def _sinar(self, c, kuat, now, n, warna, putar=0.25, r0=0.0):
        """Sinar berputar di belakang badan, mulai dari jarak r0 (pusatnya tidak menyilaukan)."""
        st = self.stage
        cx, cy = st.P(c)
        L = 1.6 * max(st.w2, st.h2)
        r0 *= st.k
        rot = now * putar
        da = math.pi / n * 0.42
        col = [float(v * kuat) for v in warna]
        for i in range(n):
            a = rot + i * 2 * math.pi / n
            c0, s0, c1, s1 = math.cos(a - da), math.sin(a - da), math.cos(a + da), math.sin(a + da)
            pts = np.array([(cx + r0 * c0, cy + r0 * s0), (cx + L * c0, cy + L * s0), (cx + L * c1, cy + L * s1),
                            (cx + r0 * c1, cy + r0 * s1)], np.int32)
            cv2.fillConvexPoly(st.bg, pts, col, cv2.LINE_AA)

    def _latar(self, now, s):
        st = self.stage
        w, h = self.w, self.h
        lv = self.q if self.state == "bebas" else self.hold if self.state == "tantangan" else 0.0
        self._sinar((w * 0.5, h * 0.74), 0.035 + 0.05 * lv, now, 16, (120, 190, 255), 0.08, r0=0.12 * h)
        boost = 1 + 1.5 * lv
        for x, y, _v, size, ph, ci in self.bokeh:
            S = max(4, int(size * st.k) // 2 * 2)
            P8, _ = self._hati_kecil(S, MERAH_MUDA[ci])
            op = min(0.6, (0.14 + 0.06 * math.sin(ph * 2)) * boost)
            pg.tambah(st.bg, P8, int((x + 8 * s * math.sin(ph)) * st.k - S / 2), int(y * st.k - S / 2), op)
        if self.state == "pilih":  # hati besar berdenyut di belakang badan
            S = int(h * 0.62 * st.k * (1 + 0.05 * _detak(now)))
            P8, _ = self._jantung(S)
            pg.tambah(st.bg, P8, int(w * 0.5 * st.k - S / 2), int(h * 0.4 * st.k - S / 2), 0.16)

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        st = self.stage
        st.mulai(img, self.mask)
        self._latar(now, s)
        if self.state == "bebas":
            self._cahaya_bebas(now, s)
        elif self.state == "tantangan":
            self._cahaya_pose(now, s)
        foto_sekarang = self.want_photo is not None and now >= self.want_photo
        st.flash = np.array((50, 30, 80), np.float32) * (0.0 if foto_sekarang else self.flash)
        self.parts.gambar(img, st)
        st.selesai(img, pendar=0.7)
        if self.state == "bebas":
            self._tajam_bebas(img, now, s)
        elif self.state == "tantangan":
            self._tajam_pose(img, now, s)
        # --- foto kenangan (sebelum tulisan) ---
        if foto_sekarang:
            foto = pg.kecilkan(img)
            self.want_photo = None
            self.polaroid = (foto, now)
            if self.state == "bebas":
                self._foto_bebas(foto, now)
            elif self.state == "tantangan":
                self.foto_pose.append((foto, self.photo_label, TINTA))
        # --- kilat kamera ---
        if self.cekrek_t is not None and now - self.cekrek_t < 0.35:
            a = 0.8 * (1 - (now - self.cekrek_t) / 0.35)
            cv2.convertScaleAbs(img, dst=img, alpha=1 - a, beta=255 * a)
        if self.state == "pilih":
            self._layar_pilih(img, now, s)
        elif self.state == "bebas":
            self._hud_bebas(img, now, s)
        elif self.state == "tantangan":
            self._hud_tantangan(img, now, s)
        elif self.state == "hasil":
            self._layar_hasil(img, now, s)
        if self.state in ("bebas", "tantangan"):
            self._gambar_polaroid(img, now, s)
            if self.hint and not (self.state == "bebas" and self.hati_t is not None) and \
                    not (self.state == "tantangan" and (self.sukses_t is not None or self.hold > 0.05)):
                T = self.teks
                px = pg.pas(self.hint, int(30 * s), w * 0.8)
                T.draw(img, self.hint, w / 2, h * 0.76, px, (255, 255, 255), glow=(120, 40, 160), center=True)
        for txt, t0 in self.popups:
            k = now - t0
            if k < 2.0:
                self.teks.draw(img, txt, w / 2, h * 0.36 - 30 * s * k, int(44 * s), (130, 240, 130), "judul",
                               glow=(40, 90, 40), center=True, op=min(1.0, 2 * (2.0 - k)))
        self.popups = [q for q in self.popups if now - q[1] < 2.0]

    # ----- BEBAS -----
    def _cahaya_bebas(self, now, s):
        if self.hati_c is None or self.vis < 0.02:
            return
        st = self.stage
        q = self.q
        self._sinar(self.hati_c, (0.03 + 0.13 * q) * self.vis, now, 14, (150, 90, 255), r0=self.hati_size * 0.7)
        beat = _detak(now - (self.hati_t or now))
        G = max(8, int(self.hati_size * (1.15 + 0.35 * q) * (1 + 0.08 * beat) * st.k) // 2 * 2)
        P8, _ = self._jantung(G)
        cx, cy = st.P(self.hati_c)
        pg.tambah(st.fg, P8, cx - G // 2, cy - G // 2, (0.05 + 0.15 * q) * self.vis)

    def _tajam_bebas(self, img, now, s):
        if self.hati_c is None or self.vis < 0.02:
            return
        beat = _detak(now - (self.hati_t or now))
        S = max(16, int(self.hati_size * (0.62 + 0.3 * self.q) * (1 + 0.1 * beat)) // 2 * 2)
        P8, I8 = self._jantung(S)
        blit(img, P8, I8, int(self.hati_c[0] - S / 2), int(self.hati_c[1] - S / 2), self.vis * (0.6 + 0.35 * self.q))

    def _hud_bebas(self, img, now, s):
        h, w = img.shape[:2]
        T = self.teks
        top = self.top
        x0 = 18 * s
        pg.kotak(img, x0, top + 46 * s, x0 + 200 * s, top + 98 * s, 26 * s, UNGU_TUA, 0.7, pg.PINK, 2 * s)
        T.draw(img, f"FOTO {len(self.fotos)}/{FOTO_PER_STRIP}", x0 + 100 * s, top + 72 * s, int(24 * s), (255, 255, 255),
               center=True)
        if self.vis > 0.05:
            pct = int(round(self.q * 100))
            lvl = tingkat(pct)
            nama, col = TINGKAT[lvl][1], TINGKAT[lvl][2]
            op = self.vis
            T.draw(img, "KERAPIAN HATI", w / 2, top + 36 * s, int(22 * s), (255, 235, 250), center=True, op=op)
            T.draw(img, f"{pct}%", w / 2, top + 92 * s, int(78 * s), (255, 255, 255), "judul", glow=(150, 60, 220),
                   center=True, op=op)
            T.draw(img, nama, w / 2, top + 152 * s, int(36 * s), col, "judul", glow=(120, 40, 160), center=True, op=op)
            bw, by = 300 * s, top + 186 * s
            pg.kotak(img, w / 2 - bw / 2, by, w / 2 + bw / 2, by + 14 * s, 7 * s, (60, 20, 60), 0.6 * op)
            pg.kotak(img, w / 2 - bw / 2, by, w / 2 - bw / 2 + max(14 * s, bw * self.q), by + 14 * s, 7 * s, col, op)
            if self.boleh_foto and self.hati_t is not None:  # cincin hitung mundur foto di sekeliling hati
                k = min(1.0, (now - self.hati_t) / TAHAN_FOTO)
                c = (int(self.hati_c[0]), int(self.hati_c[1]))
                R = int(max(50 * s, self.hati_size * 0.75))
                cv2.circle(img, c, R, (90, 40, 90), max(2, int(4 * s)), cv2.LINE_AA)
                cv2.ellipse(img, c, (R, R), -90, 0, 360 * k, (255, 255, 255), max(3, int(7 * s)), cv2.LINE_AA)
        else:
            pg.kotak(img, w * 0.27, top + 16 * s, w * 0.73, top + 126 * s, 28 * s, UNGU_TUA, 0.68, pg.PINK, 3 * s)
            T.draw(img, "Bentuk HATI berdua!", w / 2, top + 58 * s, int(44 * s), (255, 255, 255), "judul",
                   glow=(150, 60, 220), center=True)
            sub = "Makin rapi hatinya, makin heboh. Tahan sebentar = cekrek!"
            T.draw(img, sub, w / 2, top + 100 * s, pg.pas(sub, int(24 * s), w * 0.42), (240, 220, 255), center=True)
        if self.preview_t is not None and now - self.preview_t < 5.0 and self.strip is not None:
            self._pratinjau(img, now, s, self.preview_t)

    def _pratinjau(self, img, now, s, t0):
        """Photostrip yang baru tersimpan, muncul sebentar di kanan."""
        h, w = img.shape[:2]
        sh, sw = self.strip.shape[:2]
        sc = min(h * 0.55 / sh, w * 0.2 / sw)
        small = cv2.resize(self.strip, (max(1, int(sw * sc)), max(1, int(sh * sc))), interpolation=cv2.INTER_AREA)
        k = now - t0
        slide = min(1.0, k / 0.4) * min(1.0, (5.0 - k) / 0.4)
        x0 = int(w - (small.shape[1] + 30 * s) * slide)
        y0 = int(self.top + 120 * s)
        y1, x1 = min(h, y0 + small.shape[0]), min(w, x0 + small.shape[1])
        if x1 > x0 and y1 > y0:
            img[y0:y1, x0:x1] = small[:y1 - y0, :x1 - x0]
            txt, px = "Photostrip tersimpan!", int(22 * s)
            tx = min((x0 + x1) / 2, w - pg.lebar_teks(txt, px) / 2 - 16 * s)
            self.teks.draw(img, txt, tx, y1 + 24 * s, px, (255, 255, 255), glow=(120, 40, 160), center=True)

    # ----- TANTANGAN -----
    def _cahaya_pose(self, now, s):
        if self.pose_c is None:
            return
        st = self.stage
        k = self.hold if self.sukses_t is None else max(0.0, 1 - (now - self.sukses_t) / 1.8)
        if k <= 0.01:
            return
        self._sinar(self.pose_c, 0.03 + 0.1 * k, now, 12, (150, 90, 255), r0=90 * s)
        c = st.P(self.pose_c)
        b = self.bentuk
        if b is None:
            return
        col = (float(60 * k), float(35 * k), float(110 * k))
        tt = max(2, int(8 * s * st.k))
        if b[0] == "hati":
            G = max(8, int(b[1] * 1.2 * st.k) // 2 * 2)
            P8, _ = self._jantung(G)
            pg.tambah(st.fg, P8, c[0] - G // 2, c[1] - G // 2, 0.15 * k)
        elif b[0] == "segitiga":
            cv2.polylines(st.fg, [np.array([st.P(q) for q in b[1]], np.int32)], True, col, tt, cv2.LINE_AA)
        elif b[0] == "bingkai":
            x0, y0, x1, y1 = b[1]
            cv2.rectangle(st.fg, st.P((x0, y0)), st.P((x1, y1)), col, tt, cv2.LINE_AA)

    def _tajam_pose(self, img, now, s):
        b = self.bentuk
        if b is None or self.pose_c is None:
            return
        k = self.hold if self.sukses_t is None else 1.0
        if k <= 0.01:
            return
        A = cv2.LINE_AA
        if b[0] == "hati":
            S = max(16, int(b[1] * 0.7 * (0.6 + 0.4 * k)) // 2 * 2)
            P8, I8 = self._jantung(S)
            blit(img, P8, I8, int(self.pose_c[0] - S / 2), int(self.pose_c[1] - S / 2), 0.4 + 0.5 * k)
        elif b[0] == "segitiga":
            pts = np.array(b[1], np.int32)
            cv2.polylines(img, [pts], True, (150, 70, 230), max(2, int(7 * s)), A)
            cv2.polylines(img, [pts], True, (255, 240, 255), max(1, int(3 * s)), A)
        elif b[0] == "bingkai":
            x0, y0, x1, y1 = [int(v) for v in b[1]]
            cv2.rectangle(img, (x0, y0), (x1, y1), (255, 255, 255), max(2, int(6 * s * k)), A)
            L = int(min(x1 - x0, y1 - y0) * 0.18)
            for (px, py), (dx, dy) in (((x0, y0), (1, 1)), ((x1, y0), (-1, 1)), ((x1, y1), (-1, -1)), ((x0, y1), (1, -1))):
                cv2.line(img, (px, py), (px + dx * L, py), (180, 110, 255), max(3, int(10 * s)), A)
                cv2.line(img, (px, py), (px, py + dy * L), (180, 110, 255), max(3, int(10 * s)), A)

    def _hud_tantangan(self, img, now, s):
        h, w = img.shape[:2]
        T = self.teks
        top = self.top
        key, nama, cara = POSE[min(self.pi, len(POSE) - 1)]
        x0, x1 = w * 0.25, w * 0.75
        y0, y1 = top + 14 * s, top + 168 * s
        pg.kotak(img, x0, y0, x1, y1, 28 * s, UNGU_TUA, 0.72, pg.PINK, 3 * s)
        R = 54 * s
        ic = (x0 + 24 * s + R, (y0 + y1) / 2)
        cv2.circle(img, (int(ic[0]), int(ic[1])), int(R), (120, 50, 140), -1, cv2.LINE_AA)
        cv2.circle(img, (int(ic[0]), int(ic[1])), int(R), pg.PINK, max(2, int(2 * s)), cv2.LINE_AA)
        ikon_pose(img, key, ic, R * 0.78, (255, 255, 255))
        tx0, tx1 = ic[0] + R + 18 * s, x1 - 22 * s
        tcx = (tx0 + tx1) / 2
        T.draw(img, f"POSE {self.pi + 1}/{len(POSE)}", tcx, y0 + 26 * s, int(22 * s), (230, 200, 255), center=True)
        T.draw(img, nama, tcx, y0 + 68 * s, pg.pas(nama, int(50 * s), tx1 - tx0, "judul"), (255, 255, 255), "judul",
               glow=(150, 60, 220), center=True)
        px = int(22 * s)
        lines = pg.bungkus(cara, px, tx1 - tx0)
        if len(lines) > 2:
            lines, px = [cara], pg.pas(cara, px, tx1 - tx0)
        for j, ln in enumerate(lines):
            T.draw(img, ln, tcx, y0 + 118 * s + (j - (len(lines) - 1) / 2) * px * 1.2, px, (255, 235, 250), center=True)
        # kemajuan: 6 hati kecil + waktu
        S = int(30 * s) // 2 * 2
        gap = 10 * s
        n = len(POSE)
        hx = w / 2 - (n * S + (n - 1) * gap) / 2
        hy = int(y1 + 12 * s)
        for i in range(n):
            if i < len(self.waktu):
                spr = self._hati_kecil(S, (150, 80, 255) if self.waktu[i] is not None else (120, 110, 120))
            elif i == self.pi:
                spr = self._hati_kecil(S, (230, 200, 255), 0.6 + 0.4 * (math.sin(now * 6) > 0))
            else:
                spr = self._hati_kecil(S, (200, 190, 210), 0.45)
            blit(img, spr[0], spr[1], int(hx + i * (S + gap)), hy)
        el = sum(t for t in self.waktu if t is not None) + (0.0 if self.sukses_t is not None else now - self.pose_t0)
        T.draw(img, _menit(el), hx + n * (S + gap) + 34 * s, hy + S / 2, int(24 * s), (255, 255, 255), center=True)
        # cincin tahan pose
        if self.sukses_t is None and self.hold > 0.01 and self.pose_c is not None:
            c = (int(self.pose_c[0]), int(self.pose_c[1]))
            Rr = int(80 * s)
            cv2.circle(img, c, Rr, (90, 40, 90), max(2, int(4 * s)), cv2.LINE_AA)
            cv2.ellipse(img, c, (Rr, Rr), -90, 0, 360 * self.hold, (255, 255, 255), max(3, int(8 * s)), cv2.LINE_AA)
            T.draw(img, "Tahan...", c[0], c[1] + Rr + 26 * s, int(28 * s), (255, 255, 255), glow=(120, 40, 160),
                   center=True)
        if self.sukses_t is not None:
            k = now - self.sukses_t
            txt = "CEKREK!" if k < 0.55 else self.pujian
            T.draw(img, txt, w / 2, h * 0.66, int(84 * s), (255, 255, 255), "judul", glow=(150, 60, 220), center=True,
                   op=min(1.0, 3 * (2.3 - k)))

    def _gambar_polaroid(self, img, now, s):
        """Foto yang baru diambil, muncul sebentar seperti polaroid di kanan bawah."""
        if self.polaroid is None:
            return
        foto, t0 = self.polaroid
        k = now - t0
        if k > 2.4:
            self.polaroid = None
            return
        h, w = img.shape[:2]
        tw = int(w * 0.16)
        th = int(tw * foto.shape[0] / foto.shape[1])
        pad, bawah = int(7 * s), int(26 * s)
        W, H = tw + 2 * pad, th + pad + bawah
        slide = min(1.0, k / 0.3) * min(1.0, (2.4 - k) / 0.3)
        x0 = int(w - (W + 24 * s) * slide)
        y0 = int(h * 0.52)
        x1, y1 = min(w, x0 + W), min(h, y0 + H)
        if x1 <= x0 or y1 <= y0:
            return
        card = np.full((H, W, 3), 255, np.uint8)
        card[pad:pad + th, pad:pad + tw] = cv2.resize(foto, (tw, th), interpolation=cv2.INTER_AREA)
        img[y0:y1, x0:x1] = card[:y1 - y0, :x1 - x0]

    # ----- layar pilih & hasil -----
    def _layar_pilih(self, img, now, s):
        h, w = img.shape[:2]
        T = self.teks
        top = self.top
        b1, b2 = self.scores.best("hati"), self.scores.best("hati_tantangan")
        rek = []
        if b1:
            rek.append(f"rekor hati terapi: {b1}%")
        if b2:
            rek.append(f"rekor tantangan: {_menit(b2)}")
        y1 = top + (270 if rek else 236) * s
        pg.kotak(img, w * 0.22, top + 20 * s, w * 0.78, y1, 30 * s, UNGU_TUA, 0.68, pg.PINK, 3 * s)
        T.draw(img, "HATI BERDUA", w / 2, top + 80 * s, int(68 * s), (255, 255, 255), "judul", glow=(150, 60, 220),
               center=True)
        T.draw(img, "Bikin hati berdua di depan kamera", w / 2, top + 140 * s, int(32 * s), (230, 205, 255), center=True)
        sub = "Masing-masing pakai SATU tangan (atau satu orang dua tangan)"
        T.draw(img, sub, w / 2, top + 190 * s, pg.pas(sub, int(22 * s), w * 0.5), (255, 255, 255), center=True)
        if rek:
            T.draw(img, "   |   ".join(rek), w / 2, top + 236 * s, int(22 * s), (140, 225, 255), center=True)
        for (label, (bx0, by0, bx1, by1)), desc in zip(self.buttons(w, h), ("Makin rapi hatinya, makin heboh efeknya",
                                                                         "6 pose pasangan, semuanya difoto")):
            px = int(21 * s)
            for j, ln in enumerate(pg.bungkus(desc, px, bx1 - bx0 - 8 * s)[:2]):
                T.draw(img, ln, (bx0 + bx1) / 2, by1 + 24 * s + j * px * 1.25, px, (255, 235, 255), glow=(120, 40, 160),
                       center=True)

    def _layar_hasil(self, img, now, s):
        h, w = img.shape[:2]
        T = self.teks
        k = min(1.0, (now - self.end_t) / 0.6)
        cv2.convertScaleAbs(img, dst=img, alpha=1 - 0.55 * k)
        cx = w * 0.32 if self.strip is not None else w / 2
        if self.mode == "tantangan":
            n = len(POSE)
            judul = "TANTANGAN SELESAI!" if self.n_done == n else "TANTANGAN BERAKHIR"
            T.draw(img, judul, cx, h * 0.26, pg.pas(judul, int(54 * s), w * 0.56, "judul"), (255, 255, 255), "judul",
                   glow=(150, 60, 220), center=True)
            T.draw(img, f"{self.n_done}/{n} POSE", cx, h * 0.37, int(70 * s), (120, 230, 255), "judul", center=True)
            if self.n_done == n:
                T.draw(img, f"waktu {_menit(self.total)}", cx, h * 0.46, int(40 * s), (255, 255, 255), center=True)
                best = self.scores.best("hati_tantangan")
                rek = "REKOR BARU!" if self.new_best else (f"rekor kalian: {_menit(best)}" if best else "")
            else:
                rek = "Selesaikan 6 pose untuk mencatat rekor waktu"
        else:
            T.draw(img, "HATI BERDUA", cx, h * 0.26, int(54 * s), (255, 255, 255), "judul", glow=(150, 60, 220),
                   center=True)
            T.draw(img, "hati terapi kalian", cx, h * 0.34, int(28 * s), (230, 205, 255), center=True)
            T.draw(img, f"{self.best_q}%", cx, h * 0.43, int(80 * s), (120, 230, 255), "judul", center=True)
            best = self.scores.best("hati")
            rek = "REKOR BARU!" if self.new_best else (f"rekor kalian: {best}%" if best else "")
        if rek:
            T.draw(img, rek, cx, h * 0.54, int(30 * s), (130, 240, 130) if self.new_best else (230, 230, 230),
                   center=True)
        if self.saved:
            T.draw(img, self.saved, cx, h * 0.61, pg.pas(self.saved, int(22 * s), w * 0.56), (230, 210, 255), center=True)
        if self.strip is not None:
            sh, sw = self.strip.shape[:2]
            sc = min((h * 0.78) / sh, (w * 0.36) / sw)
            small = cv2.resize(self.strip, (int(sw * sc), int(sh * sc)), interpolation=cv2.INTER_AREA)
            y0 = int(max(self.top + 10 * s, h * 0.5 - small.shape[0] / 2))
            x0 = int(w * 0.62)
            y1, x1 = min(h, y0 + small.shape[0]), min(w, x0 + small.shape[1])
            img[y0:y1, x0:x1] = small[:y1 - y0, :x1 - x0]
