"""AGEN RAHASIA: misi mata-mata. Hindari sinar laser MERAH dengan seluruh badan, ambil berlian dengan tangan.

Cara main
  - Tekan MULAI MISI. Saat SIAP duduk tegak di tengah layar dengan tangan di bawah: bentuk badanmu diukur
    (sekitar 1,5 detik). Dari ukuran itu dipasang REL LASER setinggi bahu; sinar hanya ada di atas rel.
  - Setiap sinar didahului garis PUTUS-PUTUS (peringatan, sekitar 1 detik) lalu menyala terang.
    Jauhkan badan dari sinar dengan MIRING ke kiri / kanan atau MENUNDUK. Pola dibuat dari bentuk badanmu
    sendiri dan diperiksa dulu, jadi selalu bisa dihindari sambil duduk: miring paling jauh sekitar
    seperlima lebar layar dan/atau menunduk sedikit. Tidak ada sinar yang menyapu seluruh layar tanpa celah.
  - Pola: palang turun (menunduk), penyapu samping, jepitan dua sisi, pemindai, sinar berputar,
    sinar silang, dinding laser ber-CELAH (masukkan badan ke celah hijau), dan sinar berkedip.
  - Kena sinar = TERDETEKSI: alarm, nyawa berkurang satu, lalu kebal 1,5 detik. Nyawa habis = tertangkap.
  - Sentuh BERLIAN dengan telapak / ujung telunjuk untuk poin; berturut-turut dalam 2 detik = COMBO.
    Berlian BRANKAS emas jarang muncul dan bernilai besar.
  - Setiap MISI makin cepat dan pola makin rapat (MISI 3 ke atas: dua pola sekaligus & sinar berkedip).
    Lolos satu MISI tanpa ketahuan = bonus. MISI 1-2 menampilkan ZONA AMAN (kepala hijau + panah).
  - Badan tidak terlihat lebih dari 1,5 detik = JEDA ("Masuk ke depan kamera").
  - Butuh selfie_segmenter.tflite (deteksi badan). Tanpa file itu game tetap jalan, tetapi hanya TANGAN
    yang dihitung (ada pesan di layar).
Rekor disimpan dengan kunci "agen".
"""
import math
import random

import cv2
import numpy as np

import efek
import games
from games import Game, ui_scale

# === PENGATURAN ===
NYAWA = 3                # jumlah nyawa
MIRING_MAKS = 0.20       # geser badan terjauh yang diminta pola (pecahan lebar layar); orang duduk bisa ~0.25
TUNDUK_MAKS = 0.15       # menunduk terdalam yang diminta (pecahan tinggi layar); orang duduk bisa ~0.2
PERINGATAN_AWAL = 1.2    # detik garis putus-putus sebelum sinar menyala di MISI 1
PERINGATAN_MIN = 0.8     # peringatan tersingkat (MISI tinggi)
KEBAL = 1.5              # detik kebal sesudah TERDETEKSI
AMBANG_KENA = 4          # jumlah titik badan yang tertimpa sinar (peta 192 kolom) supaya dihitung kena
ABAIKAN_BAWAH = 0.08     # pita bawah layar yang diabaikan (meja / tepi badan sering berisik)
RADIUS_AMBIL = 0.055     # jarak telapak / ujung telunjuk ke berlian untuk mengambil (pecahan lebar layar)
COMBO_DETIK = 2.0        # ambil berlian berikutnya dalam sekian detik = COMBO
PETUNJUK_MISI = 2        # MISI 1..n menampilkan ZONA AMAN (kepala hijau putus-putus + panah arah)
TERANG_KAMERA = 0.55     # kecerahan gambar kamera (0..1); makin kecil makin gelap, sinar makin menyala
LEBAR_CAHAYA = 320       # lebar lapisan pendar laser (piksel); kecilkan kalau terasa berat

A_ = cv2.LINE_AA
MW = 192                 # lebar peta badan / sinar untuk tabrakan (tinggi mengikuti rasio layar)
TEBAL_M = 2              # tebal sinar di peta tabrakan (sekitar 20 piksel di layar 1920)
MERAH = (40, 40, 255)
MERAH_INTI = (215, 215, 255)
CYAN = (255, 215, 90)
EMAS = (0, 215, 255)
HIJAU = (110, 255, 140)
PUTIH = (255, 255, 255)
K3 = np.ones((3, 3), np.uint8)
JUDUL_MISI = {1: "Pemanasan: palang, penyapu, pemindai", 2: "Sinar berputar, jepitan & dinding bercelah",
              3: "Sinar silang, berkedip, dua pola sekaligus"}


# ---------------------------------------------------------------------
# Alat gambar
# ---------------------------------------------------------------------

def _teks(img, s, org, scale, col, thick=1):
    """Teks + bayangan. Bayangan memakai tebal yang SAMA (di OpenCV 5 tebal mengubah lebar huruf)."""
    x, y = int(org[0]), int(org[1])
    o = 2 if scale < 1.2 else 3
    cv2.putText(img, s, (x + o, y + o), cv2.FONT_HERSHEY_SIMPLEX, scale, (12, 10, 10), thick, A_)
    cv2.putText(img, s, (x - 1, y + 1), cv2.FONT_HERSHEY_SIMPLEX, scale, (12, 10, 10), thick, A_)
    cv2.putText(img, s, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, col, thick, A_)


def _redup(img, a):
    """Gelapkan seluruh gambar (satu operasi OpenCV; games.dim memakai float dan jauh lebih lambat)."""
    cv2.convertScaleAbs(img, dst=img, alpha=1 - a)


def _lebar(s, scale, thick):
    return cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)[0][0]


def _teks_tengah(img, s, cx, y, scale, col, thick=1, maxw=None):
    if maxw:
        scale *= min(1.0, maxw / max(1, _lebar(s, scale, thick)))
    _teks(img, s, (cx - _lebar(s, scale, thick) / 2, y), scale, col, thick)


def _panel(img, x0, y0, x1, y1, a=0.6, col=(34, 16, 8)):
    """Kotak gelap kebiruan setengah tembus (dua operasi OpenCV kecil)."""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1)), min(h, int(y1))
    if x1 > x0 and y1 > y0:
        roi = img[y0:y1, x0:x1]
        cv2.convertScaleAbs(roi, dst=roi, alpha=1 - a)
        cv2.add(roi, (int(col[0] * a), int(col[1] * a), int(col[2] * a), 0), dst=roi)


def _putus(img, p0, p1, col, thick=1, dash=16, gap=11, fase=0.0):
    """Garis putus-putus (peringatan)."""
    x0, y0 = p0
    x1, y1 = p1
    L = math.hypot(x1 - x0, y1 - y0)
    if L < 1:
        return
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    step = dash + gap
    t = -(fase % 1.0) * step
    while t < L:
        a, b = max(0.0, t), min(L, t + dash)
        if b > a:
            cv2.line(img, (int(x0 + ux * a), int(y0 + uy * a)), (int(x0 + ux * b), int(y0 + uy * b)), col, thick, A_)
        t += step


def _elips_putus(img, c, ax, col, thick=1, n=28, fase=0.0):
    for i in range(0, n, 2):
        a0 = 2 * math.pi * (i + fase) / n
        a1 = 2 * math.pi * (i + 1 + fase) / n
        cv2.line(img, (int(c[0] + math.cos(a0) * ax[0]), int(c[1] + math.sin(a0) * ax[1])),
                 (int(c[0] + math.cos(a1) * ax[0]), int(c[1] + math.sin(a1) * ax[1])), col, thick, A_)


def _terang(c, k=0.45):
    return tuple(int(v + (255 - v) * k) for v in c)


def gambar_berlian(img, c, r, warna=CYAN, kilau=0.0):
    """Berlian bersegi: mahkota terang, paviliun gelap, garis segi, kilau bintang."""
    x, y = float(c[0]), float(c[1])

    def P(px, py):
        return int(x + px * r), int(y + py * r)

    badan = np.array([P(-1, -0.25), P(-0.55, -0.75), P(0.55, -0.75), P(1, -0.25), P(0, 1)], np.int32)
    cv2.fillConvexPoly(img, badan, tuple(int(v * 0.75) for v in warna), A_)
    mahkota = np.array([P(-1, -0.25), P(-0.55, -0.75), P(0.55, -0.75), P(1, -0.25)], np.int32)
    cv2.fillConvexPoly(img, mahkota, _terang(warna, 0.35), A_)
    cv2.fillConvexPoly(img, np.array([P(-0.3, -0.25), P(0.3, -0.25), P(0, 1)], np.int32), _terang(warna, 0.2), A_)
    t = max(1, int(r / 14))
    for a, b in (((-0.55, -0.75), (-0.3, -0.25)), ((0.55, -0.75), (0.3, -0.25)), ((-1, -0.25), (1, -0.25)),
                 ((-0.3, -0.25), (0, 1)), ((0.3, -0.25), (0, 1)), ((0, -0.75), (-0.3, -0.25)), ((0, -0.75), (0.3, -0.25))):
        cv2.line(img, P(*a), P(*b), _terang(warna, 0.6), t, A_)
    cv2.polylines(img, [badan], True, PUTIH, max(1, t), A_)
    if kilau > 0:
        sx, sy = P(-0.45, -0.55)
        L = r * (0.35 + 0.35 * kilau)
        cv2.line(img, (int(sx - L), sy), (int(sx + L), sy), PUTIH, max(1, t), A_)
        cv2.line(img, (sx, int(sy - L)), (sx, int(sy + L)), PUTIH, max(1, t), A_)


def _orang(img, c, S, warna=CYAN, miring=0.0):
    """Ikon agen (kepala + bahu) untuk petunjuk; miring = geser kepala (x S)."""
    x, y = c
    cv2.ellipse(img, (int(x + miring * S * 0.45), int(y + 0.55 * S)), (int(0.62 * S), int(0.4 * S)), 0, 180, 360,
                warna, -1, A_)
    hx, hy = int(x + miring * S), int(y)
    cv2.circle(img, (hx, hy), int(0.3 * S), warna, -1, A_)
    cv2.circle(img, (hx, hy), int(0.3 * S), (40, 30, 20), max(1, int(S / 30)), A_)
    # kacamata hitam agen
    cv2.line(img, (hx - int(0.2 * S), hy - int(0.02 * S)), (hx + int(0.2 * S), hy - int(0.02 * S)), (30, 25, 25),
             max(2, int(S / 14)), A_)


def _telapak(img, c, S, ang=0.0, warna=PUTIH):
    """Telapak terbuka sederhana (untuk petunjuk ambil berlian)."""
    x, y = c
    a = math.radians(ang)
    ca, sa = math.cos(a), math.sin(a)

    def R(px, py):
        return int(x + (px * ca - py * sa) * S), int(y + (px * sa + py * ca) * S)

    t = max(2, int(S * 0.2))
    for px, L in ((-0.36, 0.55), (-0.12, 0.72), (0.12, 0.75), (0.34, 0.62)):
        cv2.line(img, R(px, -0.2), R(px * 1.1, -0.2 - L), (40, 40, 40), t + 3, A_)
        cv2.line(img, R(px, -0.2), R(px * 1.1, -0.2 - L), warna, t, A_)
    cv2.line(img, R(-0.4, 0.1), R(-0.85, -0.25), (40, 40, 40), t + 3, A_)
    cv2.line(img, R(-0.4, 0.1), R(-0.85, -0.25), warna, t, A_)
    cv2.ellipse(img, R(0, 0.12), (int(0.47 * S), int(0.42 * S)), ang, 0, 360, (40, 40, 40), -1, A_)
    cv2.ellipse(img, R(0, 0.12), (int(0.42 * S), int(0.37 * S)), ang, 0, 360, warna, -1, A_)


def gambar_petunjuk(img, cx, cy, S, now):
    """Piktogram: agen menunduk di bawah palang laser / miring menjauhi penyapu, tangan mengambil berlian."""
    ox, oy = cx - 1.35 * S, cy
    fase = (now % 4.0)
    t = max(2, int(S / 16))
    if fase < 2.0:  # palang turun -> menunduk
        k = math.sin(min(1.0, fase / 1.6) * math.pi)
        yb = oy - 1.0 * S + 0.55 * S * k
        tunduk = 0.42 * S * max(0.0, min(1.0, (k - 0.15) * 1.6))
        cv2.line(img, (int(ox - 1.1 * S), int(yb)), (int(ox + 1.1 * S), int(yb)), MERAH, t * 3, A_)
        cv2.line(img, (int(ox - 1.1 * S), int(yb)), (int(ox + 1.1 * S), int(yb)), MERAH_INTI, t, A_)
        _orang(img, (ox, oy - 0.25 * S + tunduk), S)
        lab = "MENUNDUK"
    else:  # penyapu dari kiri -> miring kanan
        k = math.sin(min(1.0, (fase - 2.0) / 1.6) * math.pi)
        xb = ox - 1.1 * S + 0.85 * S * k
        cv2.line(img, (int(xb), int(oy - 1.0 * S)), (int(xb), int(oy + 0.75 * S)), MERAH, t * 3, A_)
        cv2.line(img, (int(xb), int(oy - 1.0 * S)), (int(xb), int(oy + 0.75 * S)), MERAH_INTI, t, A_)
        _orang(img, (ox, oy - 0.25 * S), S, miring=0.75 * max(0.0, min(1.0, (k - 0.1) * 1.6)))
        lab = "MIRING"
    _teks_tengah(img, lab, ox, oy + 1.15 * S, 0.62 * S / 58, MERAH_INTI, 2)
    # berlian + tangan
    bx, by = cx + 1.25 * S, cy - 0.25 * S
    gk = (now % 2.2) / 2.2
    reach = min(1.0, gk / 0.55)
    gambar_berlian(img, (bx, by), 0.38 * S, CYAN, kilau=1.0 if gk > 0.55 else 0.0)
    hx = bx - 0.9 * S * (1 - reach) + 0.1 * S
    hy = by + 1.0 * S * (1 - reach) + 0.55 * S
    _telapak(img, (hx, hy), 0.55 * S, -15)
    if gk > 0.55:
        for i in range(6):
            a = i * math.pi / 3 + now * 2
            r0, r1 = 0.5 * S, 0.75 * S
            cv2.line(img, (int(bx + math.cos(a) * r0), int(by + math.sin(a) * r0)),
                     (int(bx + math.cos(a) * r1), int(by + math.sin(a) * r1)), PUTIH, max(1, t // 2), A_)
    _teks_tengah(img, "AMBIL BERLIAN", bx, oy + 1.15 * S, 0.62 * S / 58, CYAN, 2)


def ikon(img, c, r):
    """Ikon menu: dua sinar laser bersilang + berlian."""
    x, y = c
    t = max(1, r // 8)
    for a, b in (((-0.95, -0.55), (0.95, 0.75)), ((0.95, -0.55), (-0.95, 0.75))):
        p0 = (int(x + a[0] * r), int(y + a[1] * r))
        p1 = (int(x + b[0] * r), int(y + b[1] * r))
        cv2.line(img, p0, p1, (30, 30, 170), t * 4, A_)
        cv2.line(img, p0, p1, MERAH, t * 2, A_)
        cv2.line(img, p0, p1, MERAH_INTI, max(1, t // 2), A_)
    gambar_berlian(img, (x, y - 0.05 * r), 0.48 * r, CYAN, kilau=1.0)


games.IKON["AGEN"] = ikon


def _ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _templat(mw, mh):
    """Badan duduk standar (dipakai kalau badan tidak terukur / tanpa selfie_segmenter)."""
    S = np.zeros((mh, mw), np.uint8)
    cv2.ellipse(S, (int(0.5 * mw), int(0.46 * mh)), (max(2, int(0.075 * mw)), max(2, int(0.14 * mh))), 0, 0, 360, 1, -1)
    pts = np.array([(0.44, 0.58), (0.56, 0.58), (0.78, 0.82), (0.86, 1.0), (0.14, 1.0), (0.22, 0.82)]) * [mw, mh]
    cv2.fillPoly(S, [pts.astype(np.int32)], 1)
    return S


def _bersihkan(P, min_area=6, min_frac=0.0):
    """Buang bintik kecil masker (dan bagian yang jauh lebih kecil dari badan utama kalau min_frac > 0)."""
    n, lab, st, _ = cv2.connectedComponentsWithStats(P, connectivity=8)
    if n <= 1:
        return P
    areas = st[1:, cv2.CC_STAT_AREA]
    keep = np.zeros(n, np.uint8)
    keep[1:] = areas >= max(min_area, areas.max() * min_frac)
    return keep[lab]


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class Agen(Game):
    NAME = "AGEN"
    HELP = ["AGEN RAHASIA: hindari sinar MERAH dengan badanmu (miring / menunduk) | garis putus-putus = peringatan",
            "Sentuh BERLIAN dengan tangan (berturut-turut = COMBO) | kena sinar = TERDETEKSI, nyawa berkurang"]
    TOAST = "AGEN RAHASIA: hindari laser dengan badan, ambil berlian dengan tangan"
    NEEDS_MASK = True

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        v = np.arange(256, dtype=np.float32) * TERANG_KAMERA
        self._lut = np.dstack([np.clip(v * 1.0 + 26, 0, 255), np.clip(v * 0.82 + 14, 0, 255),
                               np.clip(v * 0.42 + 4, 0, 255)]).astype(np.uint8).reshape(256, 1, 3)
        self.state, self.t_state = "pilih", 0.0
        self.now = 0.0
        self.hands = []
        self.P = None
        self.MH = 108
        self.person_frac = 0.0
        self.person_t = -99.0
        self.fallback = False
        self.no_mask_since = None
        self.kepala = None  # pusat kepala sekarang (pecahan layar)
        self.FT = 0.15
        self.S0 = None
        self._kosongkan()

    # ------------------------------------------------------------ alur
    def _kosongkan(self):
        self.lives = NYAWA
        self.score = 0
        self.tm = 0.0
        self.misi = 1
        self.events = []
        self.made = self.total = self.done = 0
        self.next_warn_tm = 0.0
        self.antara = None
        self.mission_hit = False
        self.invul_until = -1.0
        self.ov_prev = 0
        self.jeda = False
        self.back_t = None
        self.kalah_t = None
        self.flash_until = self.alarm_until = -1.0
        self.diamonds = []
        self.next_diamond_tm = 0.0
        self.brankas_tm = None
        self.combo = 0
        self.last_collect_tm = -99.0
        self.parts, self.popups = [], []
        self.banner = None
        self.prev_pose = (0.0, 0.0)
        self.dinding_dibuat = False
        self.riwayat = []
        self.hit_pos = None
        self.new_best = False
        self.stat = dict(lolos=0, berlian=0, brankas=0, kena=0, dinding_lolos=0, menantang_lolos=0)
        self.kal_prog, self.kal_acc, self.kal_n, self.siap_fase, self.t_fase = 0.0, None, 0, 0, 0.0

    def enter(self, now):
        self._kosongkan()
        self.state, self.t_state = "pilih", now
        self.now = now

    def buttons(self, w, h):
        if self.state == "pilih":
            return self.center_buttons(["AGEN:MULAI MISI"], w, h, 0.68, bw=330, bh=64)
        if self.state == "selesai" and self.now - self.t_state > 0.8:
            return self.center_buttons(["AGEN:MAIN LAGI"], w, h, 0.70, bw=300, bh=62)
        return []

    def click(self, label, now):
        if label in ("AGEN:MULAI MISI", "AGEN:MAIN LAGI"):
            self.sfx("pilih")
            self._kosongkan()
            self.state, self.t_state = "siap", now

    def _selesai(self, now):
        self.state, self.t_state = "selesai", now
        self.new_best = self.scores.submit("agen", self.score)
        self.sfx("menang" if self.new_best else "kalah")
        self.popups = []

    # ------------------------------------------------------------ masker & badan
    def _baca_masker(self, hands, w, h, now):
        mh = max(2, int(round(MW * h / w)))
        self.MH = mh
        m = self.mask
        if m is None:
            if self.no_mask_since is None:
                self.no_mask_since = now
            if now - self.no_mask_since > 1.0:
                self.fallback = True
            if self.fallback:
                P = np.zeros((mh, MW), np.uint8)
                for p in hands:
                    pts = np.array([(x * MW / w, y * mh / h) for x, y in p], np.int32)
                    cv2.fillConvexPoly(P, cv2.convexHull(pts), 1)
                P = cv2.dilate(P, K3)
                self.P = P
                self.person_frac = 1.0 if hands else 0.0
            elif self.P is None or self.P.shape != (mh, MW):
                self.P = np.zeros((mh, MW), np.uint8)
            return
        self.no_mask_since = None
        self.fallback = False
        m2 = m[:, :, 0] if m.ndim == 3 else m
        small = cv2.resize(m2, (MW, mh), interpolation=cv2.INTER_AREA)
        P = (small < 110) if efek.BADAN == 0 else (small > 145)
        P = cv2.erode(P.astype(np.uint8), K3)
        P = _bersihkan(P, 8)
        self.P = P
        self.person_frac = float(cv2.countNonZero(P)) / (MW * mh)
        ys = np.nonzero(P.sum(axis=1) >= 2)[0]
        if len(ys):
            band = P[ys[0]:ys[0] + max(2, int(0.1 * mh))]
            xs = np.nonzero(band)[1]
            k = ((xs.mean() + 0.5) / MW, (ys[0] + 0.09 * mh) / mh)
            self.kepala = k if self.kepala is None else (self.kepala[0] * 0.6 + k[0] * 0.4,
                                                          self.kepala[1] * 0.6 + k[1] * 0.4)

    def _kalibrasi(self, S):
        mh = S.shape[0]
        S = _bersihkan(S.astype(np.uint8), 6, 0.15)
        ys = np.nonzero(S.sum(axis=1) >= 2)[0]
        # badan tak terukur atau tidak masuk akal -> badan standar: terlalu kecil, kepala di bawah 0,6 h
        # (hampir tak ada badan di atas rel, bisa kosong sama sekali), atau "badan" memenuhi layar (masker rusak)
        self.cal_default = int(S.sum()) < 40 or len(ys) == 0 or ys[0] > 0.6 * mh or float(S.mean()) > 0.7
        if self.cal_default:
            S = _templat(MW, mh)
            ys = np.nonzero(S.sum(axis=1) >= 2)[0]
        widths = np.zeros(mh)
        for y in range(mh):
            xs = np.nonzero(S[y])[0]
            if len(xs):
                widths[y] = xs[-1] - xs[0] + 1
        top = int(ys[0]) if len(ys) else int(0.32 * mh)
        nb = max(2, int(0.12 * mh))
        band = S[top:top + nb]
        cx = (np.nonzero(band)[1].mean() + 0.5) / MW
        hw = float(np.median([v for v in widths[top:top + nb] if v > 0] or [MW * 0.12]))
        sh = None
        for y in range(top + nb, mh):
            if widths[y] >= 1.7 * hw:
                sh = y
                break
        rail = (sh + 0.02 * mh) / mh if sh is not None else top / mh + 0.45
        self.RL = float(min(0.78, max(max(0.5, top / mh + 0.28), rail)))
        self.top0, self.cx0, self.hw0 = top / mh, cx, hw / MW
        self.S0 = S
        f = S.copy()
        f[int(self.RL * mh):] = 0
        self.S0f = f
        self.S0e = cv2.erode(f, K3)
        self._baris = []
        for y in range(mh):
            xs = np.nonzero(f[y])[0]
            if len(xs):
                self._baris.append((y, int(xs[0]), int(xs[-1])))
        cols = np.nonzero(f.any(axis=0))[0]
        if len(cols) == 0:   # pengaman terakhir (tidak terjadi dengan pemeriksaan di atas): jangan pernah crash
            cols = np.array([int(0.4 * MW), int(0.6 * MW) - 1])
        self.home_l, self.home_r = cols[0] / MW, (cols[-1] + 1) / MW

    def _amplop(self, pose, mx, my):
        """Badan pada pose (dx, dy), hanya di atas rel: gabungan geser kaku dan model condong (bahu bergeser
        lebih sedikit dari kepala), tiap baris diisi penuh kiri-kanan, lalu dilebarkan mx, my (pecahan layar)."""
        dx, dy = pose
        mh = self.MH
        out = np.zeros((mh, MW), np.uint8)
        top = self.top0 * mh
        span = max(1.0, self.RL * mh - top)
        for y, l, r in self._baris:
            k = 1 - 0.65 * min(1.0, max(0.0, (y - top) / span))
            s1, s2 = dx * MW, dx * k * MW
            y1, y2 = y + dy * mh, y + dy * k * mh
            ya, yb = int(math.floor(min(y1, y2))), int(math.ceil(max(y1, y2)))
            xa, xb = int(math.floor(l + min(s1, s2))), int(math.ceil(r + max(s1, s2)))
            out[max(0, ya):max(0, min(mh, yb + 1)), max(0, xa):max(0, min(MW, xb + 1))] = 1
        kx, ky = 2 * int(round(mx * MW)) + 1, 2 * int(round(my * mh)) + 1
        if kx > 1 or ky > 1:
            out = cv2.dilate(out, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kx, ky)))
        return out

    def _geom(self, E):
        """(atas, kiri, kanan) amplop di bagian medan laser, pecahan layar."""
        mh = self.MH
        f = E[:int(self.RL * mh)]
        rows = np.nonzero(f.any(axis=1))[0]
        cols = np.nonzero(f.any(axis=0))[0]
        if len(rows) == 0:
            return None
        return rows[0] / mh, cols[0] / MW, (cols[-1] + 1) / MW

    # ------------------------------------------------------------ pola sinar
    def _durasi(self, b):
        if b["jenis"] in ("bar", "sapu"):
            return b["d_in"] + b["hold"] + b["d_out"]
        return b["dur"]

    def _segmen(self, b, u, paksa=False):
        """Ruas-ruas sinar (pecahan layar) pada u detik sesudah menyala; [] kalau sedang padam (berkedip)."""
        j = b["jenis"]
        if not paksa and b.get("kedip"):
            per, duty = b["kedip"]
            if (u % per) / per >= duty:
                return []
        FT, RL = b["FT"], b["RL"]
        if j in ("bar", "sapu"):
            if u < b["d_in"]:
                v = b["a"] + (b["b"] - b["a"]) * _ease(u / b["d_in"])
            elif u < b["d_in"] + b["hold"]:
                v = b["b"]
            else:
                v = b["b"] + (b["a"] - b["b"]) * _ease((u - b["d_in"] - b["hold"]) / b["d_out"])
            return [(0.0, v, 1.0, v)] if j == "bar" else [(v, FT, v, RL)]
        if j == "pindai":
            x = b["a"] + (b["b"] - b["a"]) * max(0.0, min(1.0, u / b["dur"]))
            return [(x, FT, x, b["y_end"])]
        if j == "putar":
            a = b["a0"] + b["om"] * u
            dx_, dy_ = b["R"] * math.cos(a), b["R"] * math.sin(a) * b["asp"]
            return [(b["px"] - dx_, b["py"] - dy_, b["px"] + dx_, b["py"] + dy_)]
        if j == "garis":
            return [b["seg"]]
        return []

    def _gambar_ke(self, B, b, u, tebal, nilai=1, paksa=False, sx=None, sy=None):
        """Rasterkan sinar b (waktu u) ke peta B berukuran (sy, sx)."""
        hB, wB = B.shape[:2]
        if b["jenis"] == "dinding":
            x0, y0, x1, y1 = b["gap"]
            cv2.rectangle(B, (0, int(b["FT"] * hB)), (wB - 1, int(b["RL"] * hB)), nilai, -1)
            cv2.rectangle(B, (int(x0 * wB), int(y0 * hB)), (int(x1 * wB), hB), 0, -1)
            return
        for x0, y0, x1, y1 in self._segmen(b, u, paksa):
            cv2.line(B, (int(x0 * wB), int(y0 * hB)), (int(x1 * wB), int(y1 * hB)), nilai, tebal)

    def _sapuan(self, beams):
        """Seluruh daerah yang pernah dilewati sinar-sinar ini (peta tabrakan) - untuk memeriksa pola."""
        mh = self.MH
        B = np.zeros((mh, MW), np.uint8)
        for b in beams:
            j = b["jenis"]
            FT, RL = int(b["FT"] * mh), int(b["RL"] * mh)
            if j == "bar":
                cv2.rectangle(B, (0, FT), (MW - 1, int(math.ceil(b["b"] * mh))), 1, -1)
            elif j == "pindai":
                cv2.rectangle(B, (int(min(b["a"], b["b"]) * MW), FT), (int(max(b["a"], b["b"]) * MW), int(math.ceil(b["y_end"] * mh))), 1, -1)
            elif j == "sapu":
                cv2.rectangle(B, (int(min(b["a"], b["b"]) * MW), FT), (int(math.ceil(max(b["a"], b["b"]) * MW)), RL), 1, -1)
            elif j == "putar":
                cv2.circle(B, (int(b["px"] * MW), int(b["py"] * mh)), int(math.ceil(b["R"] * MW)) + 1, 1, -1)
            else:
                self._gambar_ke(B, b, 0.0, TEBAL_M, 1, paksa=True)
        return cv2.dilate(B, K3)

    def _dasar(self, jenis, **kw):
        b = dict(jenis=jenis, FT=self.FT, RL=self.RL)
        b.update(kw)
        return b

    def _bangun(self, jenis, pose):
        """Pola sinar yang aman untuk badan pada 'pose'. None kalau tidak cocok."""
        sp = self.speed
        dx, dy = pose
        FT, RL = self.FT, self.RL
        if jenis in ("bar", "pindai"):
            if dy <= 0:
                return None
            g = self._geom(self._amplop(pose, 0.03, 0.035))
            if g is None:
                return None
            y_to = g[0] - 0.012
            if y_to < FT + 0.04 or y_to < self.top0 + 0.035 or y_to > RL - 0.08:
                return None
            if jenis == "bar":
                return [self._dasar("bar", a=FT, b=y_to, d_in=0.5 / sp, hold=1.0 / sp, d_out=0.4 / sp)]
            kiri = random.random() < 0.5
            return [self._dasar("pindai", a=-0.01 if kiri else 1.01, b=1.01 if kiri else -0.01, y_end=y_to,
                                dur=2.1 / sp)]
        if jenis == "sapu":
            if abs(dx) < 0.05:
                return None
            g = self._geom(self._amplop(pose, 0.035, 0.03))
            if g is None:
                return None
            if dx > 0:
                x_to = g[1] - 0.006
                if x_to < 0.07 or x_to < self.home_l + 0.03:
                    return None
                a = 0.0
            else:
                x_to = g[2] + 0.006
                if x_to > 0.93 or x_to > self.home_r - 0.03:
                    return None
                a = 1.0
            return [self._dasar("sapu", a=a, b=x_to, d_in=0.5 / sp, hold=0.95 / sp, d_out=0.4 / sp)]
        if jenis == "jepit":
            g = self._geom(self._amplop(pose, 0.05, 0.03))
            if g is None:
                return None
            xl, xr = g[1] - 0.006, g[2] + 0.006
            out = []
            if xl >= 0.05:
                out.append(self._dasar("sapu", a=0.0, b=xl, d_in=0.55 / sp, hold=0.9 / sp, d_out=0.4 / sp))
            if xr <= 0.95:
                out.append(self._dasar("sapu", a=1.0, b=xr, d_in=0.55 / sp, hold=0.9 / sp, d_out=0.4 / sp))
            return out or None
        if jenis == "dinding":
            g = self._geom(self._amplop(pose, 0.05, 0.04))
            if g is None:
                return None
            gap = (max(0.0, g[1]), max(FT + 0.02, g[0] - 0.01), min(1.0, g[2]), RL)
            if gap[2] - gap[0] > 0.86:
                return None
            return [self._dasar("dinding", gap=gap, dur=1.5 / sp)]
        if jenis == "putar":
            # baling-baling laser: berporos di tepi badan yang ditinggalkan (atau di atas kepala kalau menunduk),
            # jari-jarinya berhenti sebelum badan pada pose tujuan
            E = self._amplop(pose, 0.03, 0.035)
            E[int(RL * self.MH):] = 0
            ys, xs = np.nonzero(E)
            if len(xs) == 0:
                return None
            if dx > 0.05:
                px, py = self.home_l + 0.02, self.top0 + 0.1
            elif dx < -0.05:
                px, py = self.home_r - 0.02, self.top0 + 0.1
            elif dy > 0.05:
                px, py = self.cx0, max(FT + 0.02, self.top0 - 0.01)
            else:
                return None
            asp = self.w / max(1, self.h)  # pecahan tinggi -> satuan lebar
            d = np.min(np.hypot((xs + 0.5) / MW - px, ((ys + 0.5) / self.MH - py) / asp))
            R = min(0.2, float(d) - 0.012)
            if R < 0.06:
                return None
            om = random.choice((1, -1)) * 2 * math.pi / (1.5 / sp)
            return [self._dasar("putar", px=px, py=py, R=R, asp=asp, a0=random.uniform(0, math.pi), om=om,
                                dur=2.4 / sp)]
        if jenis == "silang":
            E = self._amplop(pose, 0.05, 0.065)
            E[int(RL * self.MH):] = 0
            g = self._geom(E)
            if g is None or g[0] - FT < 0.09:
                return None
            ys, xs = np.nonzero(E)
            top_rows = xs[ys <= ys.min() + 3]
            cxp = (top_rows.mean() + 0.5) / MW
            cy = max(FT + 0.03, g[0] - 0.04)
            asp = self.h / max(1, self.w)
            X = (xs + 0.5) / MW - cxp
            Y = np.maximum((ys + 0.5) / self.MH - cy, 1e-3) * asp
            m = X / Y
            sl, sr = float(m.min()) - 0.06, float(m.max()) + 0.06
            out = []
            for s in (sl, sr):
                xa = cxp + s * (FT - cy) * asp
                xb = cxp + s * (RL - cy) * asp
                out.append(self._dasar("garis", seg=(xa, FT, xb, RL), dur=1.7 / sp))
            return out
        return None

    def _pilih_pose(self, jenis):
        M, T = MIRING_MAKS, TUNDUK_MAKS
        n = self.misi
        sisi = [-M, -0.65 * M, 0.65 * M, M]
        if jenis in ("bar", "pindai"):
            dx, dy = random.choice([0.0, 0.0, 0.0] + ([-0.65 * M, 0.65 * M] if n >= 3 else [])), T
        elif jenis in ("sapu", "jepit"):
            dx, dy = random.choice(sisi), (T if n >= 3 and random.random() < 0.3 else 0.0)
        elif jenis == "dinding":
            dx = random.choice(sisi + ([0.0] if abs(self.prev_pose[0]) > 0.05 else []))
            dy = T if n >= 3 and random.random() < 0.35 else 0.0
        elif jenis == "putar":
            dx, dy = random.choice(sisi), (T if random.random() < 0.4 else 0.0)
        else:
            dx, dy = random.choice(sisi + [0.0]), random.choice([0.0, T])
        if abs(dx) > 0.05 and abs(dx - self.prev_pose[0]) < 0.01 and dy == self.prev_pose[1]:
            dx = -dx
        if not 0.1 <= self.cx0 + dx <= 0.9:
            dx = -dx
        if not 0.1 <= self.cx0 + dx <= 0.9:
            dx = 0.0
        return (dx, dy)

    def _rancang(self):
        n = self.misi
        pool = ["bar", "sapu", "pindai"]
        if n >= 2:
            pool += ["jepit", "dinding", "putar"]
        if n >= 3:
            pool += ["silang"]
        paksa = "dinding" if n == 2 and not self.dinding_dibuat and self.made >= 2 else None
        combo = n >= 3 and random.random() < min(0.6, 0.3 + 0.1 * (n - 3))
        r = self.riwayat[-4:]
        urut = sorted(pool, key=lambda k: (r.count(k) + (3 if r and r[-1] == k else 0), random.random()))
        for i in range(16):
            jenis = paksa or urut[i % len(urut)]
            pose = self._pilih_pose(jenis)
            beams = self._bangun(jenis, pose)
            if not beams:
                continue
            aman = self._amplop(pose, 0.012, 0.015)
            sw = self._sapuan(beams)
            if cv2.countNonZero(cv2.bitwise_and(sw, aman)):
                continue
            if cv2.countNonZero(cv2.bitwise_and(sw, self.S0e)) < 6:
                continue  # tidak memaksa bergerak
            kinds = [jenis]
            if combo:
                lain = [k for k in pool if k != jenis]
                random.shuffle(lain)
                for k2 in lain[:4]:
                    b2 = self._bangun(k2, pose)
                    if b2 and not cv2.countNonZero(cv2.bitwise_and(self._sapuan(b2), aman)):
                        beams += b2
                        kinds.append(k2)
                        break
            if n >= 3 and random.random() < 0.35:
                for b in beams:
                    if b["jenis"] in ("garis", "bar"):
                        b["kedip"] = (0.75 / self.speed, 0.62)
            if "dinding" in kinds:
                self.dinding_dibuat = True
            self.riwayat += kinds
            return pose, beams, kinds, True
        # cadangan: pola aman yang tidak memaksa (badan aneh / di pinggir layar)
        pose = (0.0, 0.0)
        aman = self._amplop(pose, 0.03, 0.03)
        g = self._geom(aman)
        beams = []
        if g and g[0] - self.FT > 0.06:
            beams = [self._dasar("bar", a=self.FT, b=g[0] - 0.02, d_in=0.5, hold=0.8, d_out=0.4)]
        return pose, beams, ["bar"], False

    def _buat_event(self):
        pose, beams, kinds, menantang = self._rancang()
        warn = self.warn
        t_act = self.tm + warn
        act = max([self._durasi(b) for b in beams] or [1.0])
        e = dict(pose=pose, beams=beams, jenis=kinds, t_warn=self.tm, t_act=t_act, t_end=t_act + act,
                 kena=False, selesai=False, menantang=menantang, sw=self._sapuan(beams) if beams else None)
        self.events.append(e)
        self.made += 1
        gap = max(0.0, 0.55 - 0.1 * (self.misi - 1))
        self.next_warn_tm = e["t_end"] - 0.5 * warn + gap
        self.prev_pose = pose

    def _ikuti(self):
        """Kejadian yang sedang harus dihindari: yang menyala, kalau tidak ada yang sedang diperingatkan."""
        tm = self.tm
        act = [e for e in self.events if e["t_act"] <= tm < e["t_end"]]
        if act:
            return min(act, key=lambda e: e["t_end"])
        warn = [e for e in self.events if e["t_warn"] <= tm < e["t_act"]]
        if warn:
            return min(warn, key=lambda e: e["t_act"])
        return None

    def _mulai_misi(self, n, now):
        self.misi = n
        self.speed = min(1.8, 1 + 0.12 * (n - 1))
        self.warn = max(PERINGATAN_MIN, PERINGATAN_AWAL - 0.1 * (n - 1))
        self.total = min(14, 6 + 2 * (n - 1))
        self.made = self.done = 0
        self.events = []
        self.mission_hit = False
        self.antara = None
        self.next_warn_tm = self.tm + 1.7
        self.banner = now
        self.brankas_tm = self.tm + random.uniform(7, 15) if n >= 2 else None
        self.next_diamond_tm = self.tm + 2.2
        self.sfx("lempar")

    # ------------------------------------------------------------ update
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self.now = now
        dt = min(max(dt, 0.0), 0.1)
        self.hands = hands
        self.FT = min(0.3, (self.top + 0.085 * h) / h)
        self._baca_masker(hands, w, h, now)
        if self.S0 is not None and self.S0.shape != (self.MH, MW):
            # ukuran / rasio kamera berubah di tengah permainan: sesuaikan ukuran badan, buang pola lama
            self._kalibrasi(cv2.resize(self.S0, (MW, self.MH), interpolation=cv2.INTER_NEAREST))
            self.events, self.diamonds = [], []
            self.made = self.done
            self.next_warn_tm = self.tm + 1.0
        ada = (len(hands) > 0) if self.fallback else self.person_frac >= 0.012
        if ada:
            self.person_t = now
        self._update_efek(now, dt)
        if self.state == "siap":
            self._update_siap(now, dt, ada)
        elif self.state == "main":
            self._update_main(now, dt, ada, hands, w, h)

    def _update_siap(self, now, dt, ada):
        if self.siap_fase == 0:
            if self.fallback:
                self.kal_prog += dt / 1.4
            elif ada:
                self.kal_prog += dt / 1.4
                p = self.P.astype(np.float32)
                if self.kal_acc is None or self.kal_acc.shape != p.shape:
                    self.kal_acc, self.kal_n = np.zeros_like(p), 0
                self.kal_acc += p
                self.kal_n += 1
            else:
                self.kal_prog = max(0.0, self.kal_prog - dt / 0.8)
                if self.kal_prog <= 0:
                    self.kal_acc, self.kal_n = None, 0
            if self.kal_prog >= 1.0:
                if self.fallback or self.kal_acc is None or self.kal_n == 0:
                    S = _templat(MW, self.MH)
                else:
                    S = (self.kal_acc / self.kal_n > 0.5).astype(np.uint8)
                self._kalibrasi(S)
                self.siap_fase, self.t_fase = 1, now
                self.sfx("hitung")
        elif max(0.0, now - self.t_fase) >= 1.5:
            self.state, self.t_state = "main", now
            self.tm = 0.0
            self._mulai_misi(1, now)

    def _update_main(self, now, dt, ada, hands, w, h):
        if self.lives <= 0:
            if self.kalah_t is not None and now - self.kalah_t > 1.4:
                self._selesai(now)
            return
        if not ada and now - self.person_t > 1.5:
            self.jeda = True
        if self.jeda:
            if ada:
                if self.back_t is None:
                    self.back_t = now
                if now - self.back_t > 0.3:
                    self.jeda, self.back_t = False, None
                    self.invul_until = self.tm + 1.2
                    self.ov_prev = 0
            else:
                self.back_t = None
            return
        self.tm += dt
        tm = self.tm
        if self.antara is not None:
            if tm - self.antara >= 2.8:
                self._mulai_misi(self.misi + 1, now)
            self._update_berlian(hands, w, h, False)
            return
        if self.made < self.total and tm >= self.next_warn_tm:
            self._buat_event()
        for e in self.events:
            if not e["selesai"] and tm >= e["t_end"]:
                e["selesai"] = True
                self.done += 1
                if not e["kena"] and e["beams"]:
                    self.stat["lolos"] += 1
                    if e["menantang"]:
                        self.stat["menantang_lolos"] += 1
                    if "dinding" in e["jenis"] and abs(e["pose"][0]) > 0.05:
                        self.stat["dinding_lolos"] += 1
                    self.score += 50
                    self._popup("LOLOS +50", w * 0.5, h * (self.FT + 0.06), HIJAU, 0.8)
        self.events = [e for e in self.events if not e["selesai"] or tm - e["t_end"] < 0.5]
        if self.made >= self.total and self.done >= self.total:
            self.antara = tm
            bonus = 0 if self.mission_hit else 200 * self.misi
            self.score += bonus
            self.sfx("benar")
            self.bonus_misi = bonus
        # tabrakan badan x sinar
        if tm >= self.invul_until:
            ov = self._tumpang(tm)
            if ov >= AMBANG_KENA and self.ov_prev >= AMBANG_KENA:
                self._kena(now)
            self.ov_prev = ov
        else:
            self.ov_prev = 0
        self._update_berlian(hands, w, h, True)

    def _tumpang(self, tm):
        """Jumlah titik badan yang tertimpa sinar yang sedang menyala (peta kecil)."""
        if self.P is None:
            return 0
        mh = self.MH
        B = np.zeros((mh, MW), np.uint8)
        any_ = False
        for e in self.events:
            if e["t_act"] <= tm < e["t_end"] and not e["selesai"]:
                for b in e["beams"]:
                    self._gambar_ke(B, b, tm - e["t_act"], TEBAL_M)
                    any_ = True
        if not any_:
            return 0
        lim = int(min(self.RL + 0.01, 1 - ABAIKAN_BAWAH) * mh)
        B[lim:] = 0
        hit = cv2.bitwise_and(B, self.P)
        n = cv2.countNonZero(hit)
        if n >= AMBANG_KENA:
            ys, xs = np.nonzero(hit)
            self.hit_pos = ((xs.mean() + 0.5) / MW, (ys.mean() + 0.5) / mh)
        return n

    def _kena(self, now):
        self.lives -= 1
        self.stat["kena"] += 1
        self.mission_hit = True
        self.invul_until = self.tm + KEBAL
        self.flash_until, self.alarm_until = now + 0.35, now + 1.7
        self.combo = 0
        for e in self.events:
            if e["t_act"] <= self.tm < e["t_end"]:
                e["kena"] = True
        self.sfx("ledak")
        w, h = self.w, self.h
        hx, hy = self.hit_pos or (0.5, 0.4)
        self._popup("TERDETEKSI!", w * 0.5, h * 0.42, (60, 60, 255), 1.9, 1.5)
        for _ in range(26):
            a = random.uniform(0, 2 * math.pi)
            v = random.uniform(150, 520) * ui_scale(w)
            self.parts.append([hx * w, hy * h, math.cos(a) * v, math.sin(a) * v, now, random.uniform(0.4, 0.9),
                               random.choice([(60, 60, 255), (120, 160, 255), (255, 255, 255)]), random.uniform(3, 7) * ui_scale(w)])
        if self.lives <= 0:
            self.kalah_t = now

    # ------------------------------------------------------------ berlian
    def _update_berlian(self, hands, w, h, spawn):
        tm = self.tm
        s = ui_scale(w)
        maks = 2 if self.misi < 3 else 3
        if spawn and tm >= self.next_diamond_tm and len(self.diamonds) < maks:
            brankas = self.brankas_tm is not None and tm >= self.brankas_tm
            if self._taruh_berlian(brankas):
                if brankas:
                    self.brankas_tm = None
                self.next_diamond_tm = tm + random.uniform(2.3, 3.6)
            else:
                self.next_diamond_tm = tm + 0.4
        tips = []
        for p in hands:
            tips.append((sum(p[i][0] for i in (0, 5, 9, 13, 17)) / 5, sum(p[i][1] for i in (0, 5, 9, 13, 17)) / 5))
            tips.append(p[8])
        keep = []
        for d in self.diamonds:
            r = (0.03 if d["brankas"] else 0.022) * w
            x, y = d["x"] * w, d["y"] * h
            got = any(math.hypot(tx - x, ty - y) < RADIUS_AMBIL * w + r for tx, ty in tips)
            if got:
                self._ambil(d, x, y, s)
            elif tm - d["t0"] < d["umur"]:
                keep.append(d)
        self.diamonds = keep

    def _taruh_berlian(self, brankas):
        """Berlian di tempat yang terjangkau tangan, tidak di jalur sinar yang menyala / akan menyala."""
        mh = self.MH
        bad = np.zeros((mh, MW), np.uint8)
        for e in self.events:
            if e["sw"] is not None and not e["selesai"]:
                cv2.bitwise_or(bad, e["sw"], dst=bad)
        bad = cv2.dilate(bad, K3, iterations=3)
        cx = self.kepala[0] if self.kepala else self.cx0
        for _ in range(30):
            sisi = random.choice((-1, 1))
            x = cx + sisi * random.uniform(0.13, 0.36 if not brankas else 0.42)
            y = random.uniform(self.FT + 0.06, self.RL - 0.07)
            if not 0.07 <= x <= 0.93:
                continue
            if bad[min(mh - 1, int(y * mh)), min(MW - 1, int(x * MW))]:
                continue
            if any(math.hypot(x - d["x"], (y - d["y"]) * 0.56) < 0.12 for d in self.diamonds):
                continue
            self.diamonds.append(dict(x=x, y=y, t0=self.tm, umur=5.0 if brankas else 6.5, brankas=brankas))
            return True
        return False

    def _ambil(self, d, x, y, s):
        tm = self.tm
        self.combo = self.combo + 1 if tm - self.last_collect_tm <= COMBO_DETIK else 1
        self.last_collect_tm = tm
        k = min(self.combo, 5)
        if d["brankas"]:
            pts = 500 + 100 * (k - 1)
            self.stat["brankas"] += 1
            self.sfx("tangkap")
            self._popup(f"BRANKAS! +{pts}", x, y - 40 * s, EMAS, 1.2)
        else:
            pts = 100 * k
            self.sfx("combo" if k >= 2 else "bintang")
            self._popup(f"+{pts}" + (f"  COMBO x{k}" if k >= 2 else ""), x, y - 40 * s, CYAN, 1.0)
        self.score += pts
        self.stat["berlian"] += 1
        col = EMAS if d["brankas"] else CYAN
        for _ in range(22 if d["brankas"] else 14):
            a = random.uniform(0, 2 * math.pi)
            v = random.uniform(120, 420) * s
            self.parts.append([x, y, math.cos(a) * v, math.sin(a) * v, self.now, random.uniform(0.35, 0.8),
                               random.choice([col, PUTIH]), random.uniform(3, 6) * s])

    # ------------------------------------------------------------ efek
    def _popup(self, msg, x, y, col, size, life=1.2):
        self.popups.append([msg, x, y, self.now, col, size, life])

    def _update_efek(self, now, dt):
        for p in self.parts:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[2] *= math.exp(-dt * 2.5)
            p[3] *= math.exp(-dt * 2.5)
        self.parts = [p for p in self.parts if now - p[4] < p[5]]
        self.popups = [p for p in self.popups if now - p[3] < p[6]]

    # ------------------------------------------------------------ gambar
    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        cv2.LUT(img, self._lut, dst=img)
        lw = min(w, LEBAR_CAHAYA)
        lh = max(2, int(round(h * lw / w)))
        L = np.zeros((lh, lw, 3), np.uint8)
        if now < self.flash_until:
            k = (self.flash_until - now) / 0.35
            cv2.rectangle(L, (0, 0), (lw, lh), (0, 0, int(110 * k)), -1)
        self._cahaya_badan(L, now)
        tm = self.tm
        main = self.state == "main"
        if main:
            for e in self.events:
                if e["t_act"] <= tm < e["t_end"]:
                    for b in e["beams"]:
                        self._sinar_cahaya(L, b, tm - e["t_act"])
            for d in self.diamonds:
                c = (int(d["x"] * lw), int(d["y"] * lh))
                cv2.circle(L, c, max(2, int(lw * (0.03 if d["brankas"] else 0.02))), EMAS if d["brankas"] else (200, 160, 60), -1, A_)
        elif self.state == "pilih":
            self._hias_menu(L, now)
        alarm = now < self.alarm_until
        for sx in (0.035, 0.965):
            c = (int(sx * lw), int((self.top / h + 0.045) * lh))
            if alarm and (int(now * 8) % 2 == (0 if sx < 0.5 else 1)):
                cv2.circle(L, c, max(3, int(lw * 0.05)), (40, 40, 255), -1, A_)
        G = cv2.GaussianBlur(L, (0, 0), max(1.0, lw * 0.011))
        L2 = cv2.addWeighted(L, 0.75, G, 1.7, 0)
        cv2.add(img, cv2.resize(L2, (w, h), interpolation=cv2.INTER_LINEAR), dst=img)
        # garis tajam di atas pendar
        if main or self.state == "siap" and self.siap_fase == 1:
            self._gambar_rel(img, w, h, s)
        if main:
            fol = self._ikuti()
            for e in self.events:
                if e["t_warn"] <= tm < e["t_act"]:
                    self._gambar_peringatan(img, e, tm, w, h, s)
                elif e["t_act"] <= tm < e["t_end"]:
                    for b in e["beams"]:
                        self._sinar_tajam(img, b, tm - e["t_act"], w, h, s)
            if fol is not None and self.misi <= PETUNJUK_MISI and fol["beams"] and not self.jeda:
                self._gambar_zona(img, fol, w, h, s, now)
            for d in self.diamonds:
                umur = tm - d["t0"]
                if d["umur"] - umur < 1.5 and int(now * 8) % 2 == 0:
                    continue
                r = (0.03 if d["brankas"] else 0.022) * w
                bob = math.sin(now * 3 + d["x"] * 9) * 4 * s
                gambar_berlian(img, (d["x"] * w, d["y"] * h + bob), r, EMAS if d["brankas"] else CYAN,
                               kilau=0.5 + 0.5 * math.sin(now * 5 + d["y"] * 7))
                if d["brankas"]:
                    _teks_tengah(img, "BRANKAS", d["x"] * w, d["y"] * h + r + 26 * s, 0.6 * s, EMAS, 2)
            self._gambar_tangan(img, w, h, s)
        self._gambar_partikel(img, now)
        for msg, x, y, t0, col, size, life in self.popups:
            k = max(0.0, now - t0) / life
            _teks_tengah(img, msg, x, y - 60 * s * k, size * s, col, 3 if size >= 1.5 else 2)
        self._gambar_hud(img, now, w, h, s)
        if self.state == "pilih":
            self._layar_pilih(img, now, w, h, s)
        elif self.state == "siap":
            self._layar_siap(img, now, w, h, s)
        elif self.state == "main":
            self._layar_main(img, now, w, h, s)
        elif self.state == "selesai":
            self._layar_selesai(img, now, w, h, s)
        if self.fallback:
            self._pesan_fallback(img, w, h, s)

    def _cahaya_badan(self, L, now):
        """Garis tepi badan bercahaya (dan isian tipis) dari masker, di lapisan cahaya."""
        if self.P is None or self.fallback:
            return
        lh, lw = L.shape[:2]
        Pb = cv2.resize(self.P, (lw, lh), interpolation=cv2.INTER_NEAREST)
        kebal = self.state == "main" and self.tm < self.invul_until and not self.jeda
        col = (60, 60, 255) if kebal and int(now * 10) % 2 == 0 else (230, 170, 40)
        cv2.add(L, (40, 26, 6, 0), dst=L, mask=Pb)
        edge = cv2.morphologyEx(Pb, cv2.MORPH_GRADIENT, K3)
        cv2.add(L, col + (0,), dst=L, mask=edge)

    def _hias_menu(self, L, now):
        lh, lw = L.shape[:2]
        for sisi, ph in ((1, 0.0), (-1, 1.7)):
            a = math.radians(66 + 8 * math.sin(now * 0.7 + ph))
            px = 0 if sisi > 0 else lw
            ex = px + sisi * math.cos(a) * lw * 1.4
            ey = math.sin(a) * lw * 1.4
            cv2.line(L, (px, 0), (int(ex), int(ey)), (40, 40, 230), max(2, lw // 110), A_)

    def _sinar_cahaya(self, L, b, u):
        lh, lw = L.shape[:2]
        if b["jenis"] == "dinding":
            self._dinding(L, b, lw, lh, (0, 0, 32), (25, 25, 165), max(1, lw // 300), u)
            return
        for x0, y0, x1, y1 in self._segmen(b, u):
            p0, p1 = (int(x0 * lw), int(y0 * lh)), (int(x1 * lw), int(y1 * lh))
            cv2.line(L, p0, p1, (30, 30, 235), max(2, int(lw * 0.012)), A_)
            cv2.line(L, p0, p1, (130, 130, 255), max(1, int(lw * 0.004)), A_)

    def _dinding(self, img, b, w, h, isi, garis, tebal, u):
        x0, y0, x1, y1 = b["gap"]
        FT, RL = int(b["FT"] * h), int(b["RL"] * h)
        gx0, gy0, gx1 = int(x0 * w), int(y0 * h), int(x1 * w)
        if isi is not None:
            for r in ((0, FT, w, gy0), (0, gy0, gx0, RL), (gx1, gy0, w, RL)):
                if r[2] > r[0] and r[3] > r[1]:
                    cv2.rectangle(img, (r[0], r[1]), (r[2], r[3]), isi, -1)
        step = max(4, int(w * 0.045))
        off = int((u * 0.6 * step) % step)
        for x in range(-off, w + step, step):
            if gx0 < x < gx1:
                cv2.line(img, (x, FT), (x, gy0), garis, tebal, A_)
            elif 0 <= x <= w:
                cv2.line(img, (x, FT), (x, RL), garis, tebal, A_)
        for y in range(FT, RL + 1, step):
            if y < gy0:
                cv2.line(img, (0, y), (w, y), garis, tebal, A_)
            else:
                cv2.line(img, (0, y), (gx0, y), garis, tebal, A_)
                cv2.line(img, (gx1, y), (w, y), garis, tebal, A_)
        cv2.rectangle(img, (gx0, gy0), (gx1, RL), garis, tebal * 2, A_)

    def _sinar_tajam(self, img, b, u, w, h, s):
        if b["jenis"] == "dinding":
            self._dinding(img, b, w, h, None, (110, 110, 255), max(1, int(1.5 * s)), u)
            x0, y0, x1, y1 = b["gap"]
            _teks_tengah(img, "CELAH", (x0 + x1) / 2 * w, y0 * h + 30 * s, 0.7 * s, HIJAU, 2)
            return
        segs = self._segmen(b, u)
        for x0, y0, x1, y1 in segs:
            p0, p1 = (int(x0 * w), int(y0 * h)), (int(x1 * w), int(y1 * h))
            cv2.line(img, p0, p1, MERAH_INTI, max(2, int(3 * s)), A_)
            for p in (p0, p1):
                if 0 <= p[0] <= w and 0 <= p[1] <= h:
                    cv2.circle(img, p, int(7 * s), (40, 40, 200), -1, A_)
                    cv2.circle(img, p, max(2, int(3 * s)), PUTIH, -1, A_)
        if not segs and b.get("kedip"):  # sedang padam: bayangan tipis
            for x0, y0, x1, y1 in self._segmen(b, u, paksa=True):
                _putus(img, (x0 * w, y0 * h), (x1 * w, y1 * h), (70, 70, 170), 1, int(10 * s), int(10 * s))

    def _gambar_peringatan(self, img, e, tm, w, h, s):
        k = 0.55 + 0.45 * math.sin(tm * 14)
        col = (int(60 * k), int(80 * k + 40), int(255 * k))
        t = max(1, int(2 * s))
        fase = tm * 1.8
        dash, gap = int(16 * s), int(11 * s)
        for b in e["beams"]:
            j = b["jenis"]
            FT, RL = b["FT"] * h, b["RL"] * h
            if j == "bar":
                y = b["b"] * h
                _putus(img, (0, y), (w, y), col, t, dash, gap, fase)
                for fx in (0.2, 0.5, 0.8):
                    cv2.arrowedLine(img, (int(fx * w), int(FT)), (int(fx * w), int(FT + min(70 * s, (y - FT) * 0.8))), col, t, A_, tipLength=0.35)
            elif j == "sapu":
                x = b["b"] * w
                _putus(img, (x, FT), (x, RL), col, t, dash, gap, fase)
                ym = (FT + RL) / 2
                x0 = b["a"] * w + (20 * s if b["a"] < 0.5 else -20 * s)
                cv2.arrowedLine(img, (int(x0), int(ym)), (int(x0 + (x - x0) * 0.75), int(ym)), col, t + 1, A_, tipLength=0.12)
            elif j == "pindai":
                xa = min(w - 2, max(2, b["a"] * w))
                ye = b["y_end"] * h
                _putus(img, (xa, FT), (xa, ye), col, t, dash, gap, fase)
                _putus(img, (0, ye), (w, ye), (int(40 * k), int(60 * k + 30), int(170 * k)), 1, dash, gap, -fase)
                xb = (0.25 if b["b"] > b["a"] else 0.75) * w
                cv2.arrowedLine(img, (int(xa), int(FT + 20 * s)), (int(xb), int(FT + 20 * s)), col, t + 1, A_, tipLength=0.08)
            elif j == "putar":
                c = (b["px"] * w, b["py"] * h)
                R = b["R"] * w
                _elips_putus(img, c, (R, R), col, t, 40, tm * (1.5 if b["om"] > 0 else -1.5))
                x0, y0, x1, y1 = self._segmen(b, 0.0, paksa=True)[0]
                _putus(img, (x0 * w, y0 * h), (x1 * w, y1 * h), col, t, dash, gap, fase)
                a0 = math.degrees(b["a0"]) + 30
                span = 70 if b["om"] > 0 else -70
                cv2.ellipse(img, (int(c[0]), int(c[1])), (int(R * 0.55), int(R * 0.55)), 0, a0, a0 + span, col, t, A_)
                cv2.circle(img, (int(c[0]), int(c[1])), int(9 * s), (40, 40, 200), -1, A_)
            elif j == "garis":
                x0, y0, x1, y1 = b["seg"]
                _putus(img, (x0 * w, y0 * h), (x1 * w, y1 * h), col, t, dash, gap, fase)
            elif j == "dinding":
                x0, y0, x1, y1 = b["gap"]
                step = int(w * 0.09)
                for x in range(0, w + 1, step):
                    if not x0 * w < x < x1 * w:
                        _putus(img, (x, FT), (x, RL), (int(40 * k), int(50 * k + 30), int(170 * k)), 1, dash, gap, fase)
                    else:
                        _putus(img, (x, FT), (x, y0 * h), (int(40 * k), int(50 * k + 30), int(170 * k)), 1, dash, gap, fase)
                _putus(img, (0, FT), (w, FT), col, t, dash, gap, fase)
                g0, g1 = (int(x0 * w), int(y0 * h)), (int(x1 * w), int(RL))
                for a, c in (((g0[0], g0[1]), (g1[0], g0[1])), ((g0[0], g0[1]), (g0[0], g1[1])), ((g1[0], g0[1]), (g1[0], g1[1]))):
                    _putus(img, a, c, HIJAU, t + 1, dash, gap, -fase)
                _teks_tengah(img, "MASUK KE CELAH", (x0 + x1) / 2 * w, y0 * h + 34 * s, 0.75 * s, HIJAU, 2)

    def _gambar_zona(self, img, e, w, h, s, now):
        """ZONA AMAN: kepala hijau putus-putus di pose tujuan + panah dari kepala sekarang + perintah."""
        dx, dy = e["pose"]
        tx, ty = (self.cx0 + dx) * w, (self.top0 + 0.1 + dy) * h
        ax = max(22 * s, self.hw0 * w * 0.55)
        _elips_putus(img, (tx, ty), (ax, ax * 1.25), HIJAU, max(2, int(2 * s)), 30, now * 2)
        if self.kepala is not None:
            kx, ky = self.kepala[0] * w, self.kepala[1] * h
            if math.hypot(tx - kx, ty - ky) > 0.04 * w:
                cv2.arrowedLine(img, (int(kx), int(ky)), (int(kx + (tx - kx) * 0.8), int(ky + (ty - ky) * 0.8)),
                                HIJAU, max(3, int(4 * s)), A_, tipLength=0.2)
        arah = []
        if dy > 0.05:
            arah.append("MENUNDUK")
        if dx > 0.05:
            arah.append("MIRING KANAN")
        elif dx < -0.05:
            arah.append("MIRING KIRI")
        msg = " + ".join(arah) if arah else "TETAP DI TENGAH"
        _teks_tengah(img, msg, tx, ty - ax * 1.25 - 16 * s, 0.75 * s, HIJAU, 2)

    def _gambar_rel(self, img, w, h, s):
        y = int(self.RL * h)
        _putus(img, (0, y), (w, y), (70, 60, 150), max(1, int(1.5 * s)), int(6 * s), int(8 * s))
        for x in (int(12 * s), w - int(12 * s)):
            cv2.rectangle(img, (x - int(8 * s), y - int(6 * s)), (x + int(8 * s), y + int(6 * s)), (60, 50, 140), -1)

    def _gambar_tangan(self, img, w, h, s):
        for p in self.hands:
            c = (int(sum(p[i][0] for i in (0, 5, 9, 13, 17)) / 5), int(sum(p[i][1] for i in (0, 5, 9, 13, 17)) / 5))
            cv2.circle(img, c, int(RADIUS_AMBIL * w * 0.55), CYAN, max(1, int(2 * s)), A_)
            cv2.circle(img, (int(p[8][0]), int(p[8][1])), int(7 * s), CYAN, -1, A_)

    def _gambar_partikel(self, img, now):
        for x, y, vx, vy, t0, life, col, size in self.parts:
            k = max(0.0, now - t0) / life
            cv2.circle(img, (int(x), int(y)), max(1, int(size * (1 - k))), col, -1, A_)

    # ------------------------------------------------------------ HUD & layar
    def _gambar_hud(self, img, now, w, h, s):
        top = self.top
        m = int(14 * s)
        L = int(0.045 * w)
        t = max(2, int(2 * s))
        for (x, y, sx, sy) in ((m, top + m, 1, 1), (w - m, top + m, -1, 1), (m, h - m, 1, -1), (w - m, h - m, -1, -1)):
            cv2.line(img, (x, y), (x + sx * L, y), CYAN, t, A_)
            cv2.line(img, (x, y), (x, y + sy * L), CYAN, t, A_)
        alarm = now < self.alarm_until
        for i, sx in enumerate((0.035, 0.965)):
            c = (int(sx * w), int(top + 0.045 * h))
            on = alarm and int(now * 8) % 2 == i
            cv2.ellipse(img, (c[0], c[1] + int(10 * s)), (int(20 * s), int(20 * s)), 0, 180, 360,
                        (90, 90, 255) if on else (60, 50, 90), -1, A_)
            cv2.rectangle(img, (c[0] - int(24 * s), c[1] + int(10 * s)), (c[0] + int(24 * s), c[1] + int(16 * s)),
                          (70, 70, 80), -1)
        if self.state not in ("main", "selesai"):
            return
        y = top + int(44 * s)
        _teks(img, f"MISI {self.misi}", (0.07 * w, y), 1.0 * s, PUTIH, 2)
        if self.state == "main" and self.total:
            bw = int(150 * s)
            x0, y0 = int(0.07 * w), y + int(12 * s)
            cv2.rectangle(img, (x0, y0), (x0 + bw, y0 + int(8 * s)), (60, 50, 50), -1)
            cv2.rectangle(img, (x0, y0), (x0 + int(bw * min(1.0, self.done / self.total)), y0 + int(8 * s)), CYAN, -1)
        _teks_tengah(img, f"SKOR {self.score}", w / 2, y, 1.15 * s, PUTIH, 3)
        if self.state == "main" and self.combo >= 2 and self.tm - self.last_collect_tm <= COMBO_DETIK:
            _teks_tengah(img, f"COMBO x{min(self.combo, 5)}", w / 2, y + 30 * s, 0.65 * s, CYAN, 2)
        for i in range(NYAWA):
            cx, cy = int(0.93 * w - (NYAWA - 1 - i) * 40 * s), int(y - 12 * s)
            pts = np.array([(cx, cy - int(13 * s)), (cx + int(11 * s), cy), (cx, cy + int(13 * s)), (cx - int(11 * s), cy)], np.int32)
            if i < self.lives:
                cv2.fillConvexPoly(img, pts, CYAN, A_)
                cv2.polylines(img, [pts], True, PUTIH, max(1, int(2 * s)), A_)
            else:
                cv2.polylines(img, [pts], True, (90, 80, 80), max(1, int(2 * s)), A_)
                d = int(9 * s)
                cv2.line(img, (cx - d, cy - d), (cx + d, cy + d), (60, 60, 255), max(2, int(3 * s)), A_)
                cv2.line(img, (cx - d, cy + d), (cx + d, cy - d), (60, 60, 255), max(2, int(3 * s)), A_)

    def _layar_pilih(self, img, now, w, h, s):
        _redup(img, 0.3)
        # semua teks di atas 0,83 h: pita bawah dipakai main.py (baris bantuan, watermark, toast)
        _teks_tengah(img, "AGEN RAHASIA", w / 2, h * 0.19, 2.2 * s, (70, 70, 255), 6)
        _teks_tengah(img, "Curi berlian dari brankas tanpa tersentuh sinar laser", w / 2, h * 0.25, 0.75 * s, PUTIH, 2,
                     maxw=w - 2 * 120 * s)
        gambar_petunjuk(img, w / 2, h * 0.41, 62 * s, now)
        _teks_tengah(img, "HINDARI SINAR MERAH DENGAN BADANMU (MIRING / MENUNDUK)   |   AMBIL BERLIAN DENGAN TANGAN",
                     w / 2, h * 0.585, 0.6 * s, PUTIH, 2, maxw=w * 0.92)
        _teks_tengah(img, "Garis putus-putus = peringatan, lalu sinar menyala.  Duduk saja, tidak perlu berdiri.",
                     w / 2, h * 0.625, 0.55 * s, (200, 200, 200), 1, maxw=w * 0.9)
        best = self.scores.data.get("agen")
        _teks_tengah(img, f"TERBAIK {best}" if best is not None else "TERBAIK -", w / 2, h * 0.68 + 64 * s + 32 * s,
                     0.65 * s, EMAS, 2)

    def _layar_siap(self, img, now, w, h, s):
        if self.siap_fase == 0:
            _panel(img, w * 0.27, h * 0.2, w * 0.73, h * 0.68, 0.62)
            _teks_tengah(img, "DUDUK TEGAK DI TENGAH, TANGAN DI BAWAH", w / 2, h * 0.27, 0.85 * s, PUTIH, 2, maxw=w * 0.43)
            _teks_tengah(img, "badanmu diukur supaya semua sinar bisa dihindari", w / 2, h * 0.315, 0.6 * s,
                         (210, 210, 210), 1, maxw=w * 0.43)
            _orang(img, (w / 2, h * 0.42), 70 * s, CYAN)
            games.progress_ring(img, (int(w / 2), int(h * 0.57)), 26 * s, min(1.0, self.kal_prog), CYAN)
            if self.fallback:
                msg, col = "TANPA DETEKSI BADAN: memakai badan standar", EMAS
            elif self.person_frac >= 0.012:
                msg, col = "MENGUKUR BADAN...", CYAN
            else:
                msg, col = "MASUK KE DEPAN KAMERA", (120, 160, 255)
            _teks_tengah(img, msg, w / 2, h * 0.645, 0.7 * s, col, 2, maxw=w * 0.43)
        else:
            _teks_tengah(img, "MISI 1", w / 2, h * 0.4, 2.2 * s, (70, 70, 255), 5)
            _teks_tengah(img, "SIAP?", w / 2, h * 0.49, 1.2 * s, PUTIH, 3)

    def _layar_main(self, img, now, w, h, s):
        if self.lives <= 0:
            return
        if self.jeda:
            _panel(img, w * 0.3, h * 0.3, w * 0.7, h * 0.62, 0.62)
            _teks_tengah(img, "JEDA", w / 2, h * 0.39, 1.8 * s, EMAS, 4)
            _teks_tengah(img, "Masuk ke depan kamera" if not self.fallback else "Tunjukkan tanganmu ke kamera",
                         w / 2, h * 0.46, 0.85 * s, PUTIH, 2)
            _orang(img, (w / 2, h * 0.53), 46 * s, CYAN, miring=0.3 * math.sin(now * 3))
            return
        if self.antara is not None:
            _panel(img, w * 0.28, h * 0.3, w * 0.72, h * 0.6, 0.6)
            _teks_tengah(img, f"MISI {self.misi} SELESAI!", w / 2, h * 0.39, 1.6 * s, HIJAU, 4)
            b = getattr(self, "bonus_misi", 0)
            _teks_tengah(img, f"TANPA KETAHUAN  +{b}" if b else "Lain kali jangan sampai terdeteksi", w / 2, h * 0.46,
                         0.85 * s, EMAS if b else (210, 210, 210), 2)
            _teks_tengah(img, f"MISI {self.misi + 1} sebentar lagi: lebih cepat!", w / 2, h * 0.53, 0.7 * s, PUTIH, 2)
            return
        if self.banner is not None and 0 <= now - self.banner < 1.6:
            _teks_tengah(img, f"MISI {self.misi}", w / 2, h * 0.4, 2.2 * s, (70, 70, 255), 5)
            _teks_tengah(img, JUDUL_MISI.get(self.misi, "Makin cepat, makin rapat!"), w / 2, h * 0.47, 0.8 * s, PUTIH, 2)

    def _layar_selesai(self, img, now, w, h, s):
        _redup(img, 0.45)
        _teks_tengah(img, "TERTANGKAP!", w / 2, h * 0.3, 2.0 * s, (70, 70, 255), 5)
        _teks_tengah(img, f"SKOR {self.score}", w / 2, h * 0.42, 1.6 * s, PUTIH, 4)
        st = self.stat
        _teks_tengah(img, f"MISI {self.misi}  |  BERLIAN {st['berlian']}  |  BRANKAS {st['brankas']}  |  "
                          f"SINAR DIHINDARI {st['lolos']}", w / 2, h * 0.52, 0.75 * s, PUTIH, 2, maxw=w * 0.9)
        best = self.scores.data.get("agen", self.score)
        _teks_tengah(img, "REKOR BARU!" if self.new_best else f"TERBAIK: {best}", w / 2, h * 0.61, 1.0 * s,
                     (80, 230, 80) if self.new_best else (220, 220, 220), 2)

    def _pesan_fallback(self, img, w, h, s):
        """Pesan jelas kalau selfie_segmenter tidak ada (masker None): saat main dua baris di bawah HUD,
        di layar lain satu baris (menu / SIAP di atas judul, layar akhir di antara HUD dan judul).
        Tidak pernah di pita bawah 17% (dipakai main.py untuk bantuan & watermark)."""
        if self.state == "main":
            y0 = self.top + int(0.1 * h)
            _panel(img, w * 0.16, y0, w * 0.84, y0 + 70 * s, 0.75, (10, 10, 60))
            cv2.rectangle(img, (int(w * 0.16), int(y0)), (int(w * 0.84), int(y0 + 70 * s)), (60, 60, 255),
                          max(1, int(2 * s)))
            _teks_tengah(img, "BADAN TIDAK TERDETEKSI: game ini butuh selfie_segmenter.tflite", w / 2, y0 + 30 * s,
                         0.7 * s, (120, 160, 255), 2, maxw=w * 0.66)
            _teks_tengah(img, "Sementara hanya TANGAN yang dihitung kena sinar. Taruh file itu di folder Retrolens.",
                         w / 2, y0 + 58 * s, 0.55 * s, PUTIH, 1, maxw=w * 0.66)
            return
        y0 = self.top + 8 * s
        if self.state == "selesai":   # di tengah celah antara baris HUD dan judul TERTANGKAP!
            atas, bawah = self.top + 48 * s, h * 0.3 - 50 * s
            y0 = max(atas, (atas + bawah) / 2 - 20 * s)
        _panel(img, w * 0.14, y0, w * 0.86, y0 + 40 * s, 0.75, (10, 10, 60))
        cv2.rectangle(img, (int(w * 0.14), int(y0)), (int(w * 0.86), int(y0 + 40 * s)), (60, 60, 255), max(1, int(2 * s)))
        _teks_tengah(img, "BADAN TIDAK TERDETEKSI (butuh selfie_segmenter.tflite): hanya TANGAN yang dihitung",
                     w / 2, y0 + 27 * s, 0.6 * s, (120, 160, 255), 2, maxw=w * 0.7)
