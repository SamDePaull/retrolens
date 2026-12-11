"""Retrolens - permainan KEPALA BALON: benda-benda terbang ke wajahmu; tiap kena, KEPALAMU SENDIRI di gambar kamera
menggembung seperti balon. Kena 5 kali = DOR! kepalamu meletus.

KENDALI (pakai wajah, tanpa tangan)
- GESER / MIRINGKAN / RUNDUKKAN KEPALA  = menghindari bola angin, mulut pompa, dan hembusan angin
- BUKA MULUT LEBAR (tahan sebentar)      = meniup udara keluar: kepala kempis 1 tingkat, lalu jeda 4 detik
- Sentuhkan wajah ke BINTANG            = bonus poin

Setiap benda didahului tanda peringatan di tepi layar (~0,8 detik) yang membidik posisi wajahmu saat itu.
Skor = lama bertahan x 10 + 5 per hindaran + 25 per bintang. Makin lama, benda makin cepat dan makin banyak.
Rekor disimpan dengan kunci "balon". Butuh model wajah (face_landmarker.task).

Efek gembung: cv2.remap pada daerah sekitar wajah. Peta pergeseran ternormalisasi dihitung sekali per tingkat
(0..5), dicampur sesuai tingkat yang sedang beranimasi, lalu diubah ukurannya ke daerah wajah (murah, < 1 ms).
"""
import math
import random

import cv2
import numpy as np

import games
from games import FONT, blend_circle, dist, text, text_center, ui_scale

A = cv2.LINE_AA

# =====================================================================
# === PENGATURAN ===
# =====================================================================
LEVEL_DOR = 5                                     # kena sekian kali = DOR!
PERBESAR = [1.00, 1.20, 1.40, 1.60, 1.80, 2.00]   # perbesaran tengah wajah per tingkat gembung 0..5
JARI_JARI = [0.95, 1.04, 1.13, 1.22, 1.31, 1.40]  # jari-jari daerah gembung, x lebar wajah
DALAM = 0.62           # bagian dalam daerah gembung yang diperbesar rata; sisanya cincin yang meregang ke tepi
LONJONG = 1.15         # daerah gembung sedikit lebih tinggi daripada lebarnya
PETA_N = 160           # resolusi peta pergeseran ternormalisasi
JEDA_KEMPIS = 4.0      # detik jeda setelah meniup (mengempiskan) dengan mulut
MULUT_TAMBAH = 0.20    # mulut terbuka = rasio bibir (13-14 / 61-291) > rasio mulut tertutup + ini
MULUT_MIN = 0.28       # ... dan paling sedikit segini
TAHAN_MULUT = 0.25     # mulut harus terbuka sekian detik untuk meniup
TANPA_WAJAH = 1.0      # detik tanpa wajah -> permainan berhenti sementara
PERINGATAN = 0.8       # detik tanda peringatan sebelum benda datang (sedikit lebih pendek di tingkat sulit)
POIN_DETIK = 10
POIN_HINDAR = 5
POIN_BINTANG = 25
SULIT_PENUH = 90.0     # detik sampai kecepatan & jumlah benda maksimum
BATAS_BAWAH = 0.83     # di bawah h x ini main.py menggambar bantuan, watermark & toast: jangan taruh UI penting di sana

TEKS_KENA = ["POF!", "PFFT!", "NGIIK!", "BWUSH!", "PONG!"]
WARNA_TEKANAN = [(90, 220, 90), (60, 230, 200), (40, 220, 255), (40, 150, 255), (60, 60, 255)]
WARNA_KONFETI = [(80, 80, 255), (80, 220, 255), (90, 230, 120), (255, 160, 80), (230, 120, 255), (255, 255, 255)]


# ---------------------------------------------------------------------
# Peta gembung
# ---------------------------------------------------------------------

def _profil(r, m, a):
    """Jari-jari keluaran r (0..1) -> jari-jari sumber. Di dalam a: diperbesar rata m kali; cincin a..1: kurva
    Hermite yang menyambung mulus ke identitas (nilai 1, kemiringan 1) supaya tepi daerah tidak terlihat."""
    out = np.array(r, np.float64, copy=True)
    if m <= 1.0001:
        return out
    inn = out <= a
    out[inn] = out[inn] / m
    ring = (r > a) & (r < 1)
    h = 1 - a
    t = (np.asarray(r)[ring] - a) / h
    p0, m0, m1 = a / m, h / m, h
    out[ring] = ((2 * t ** 3 - 3 * t ** 2 + 1) * p0 + (t ** 3 - 2 * t ** 2 + t) * m0 + (-2 * t ** 3 + 3 * t ** 2)
                 + (t ** 3 - t ** 2) * m1)
    return out


def buat_peta():
    """Untuk tiap tingkat: koordinat sumber ternormalisasi (u, v) * f(r) / r di kisi PETA_N x PETA_N ([-1, 1]).
    Juga jendela goyang (1 di tengah, 0 di tepi) supaya goyangan tidak membuat sambungan di tepi daerah."""
    g = (np.arange(PETA_N) + 0.5) / PETA_N * 2 - 1
    u, v = np.meshgrid(g, g)
    r = np.sqrt(u * u + v * v)
    peta = []
    for m in PERBESAR:
        f = _profil(r, m, DALAM)
        k = np.where(r > 1e-6, f / np.maximum(r, 1e-6), 1.0 / m)
        peta.append(np.dstack([u * k, v * k]).astype(np.float32))
    win = (np.clip(1 - r * r, 0, 1) ** 2).astype(np.float32)
    return peta, win


def karet(col):
    """Warna wajah -> warna karet balon (lebih jenuh & cerah, rona tetap sama)."""
    hsv = cv2.cvtColor(np.uint8([[col]]), cv2.COLOR_BGR2HSV)[0, 0].astype(int)
    hsv[1] = min(255, int(hsv[1] * 1.3 + 15))
    hsv[2] = min(255, int(hsv[2] * 1.15 + 30))
    return tuple(int(v) for v in cv2.cvtColor(np.uint8([[hsv]]), cv2.COLOR_HSV2BGR)[0, 0])


def redup(img, k):
    """Gelapkan seluruh gambar (cepat, tanpa float64)."""
    cv2.convertScaleAbs(img, dst=img, alpha=k)


def campur_kotak(img, x0, y0, x1, y1, color, alpha):
    """Seperti games.blend_rect, tapi langsung di tempat tanpa membuat gambar warna seukuran kotak (jauh lebih cepat
    untuk kotak lebar seperti pita judul): roi = roi * (1 - alpha) + warna * alpha."""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1)), min(h, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    roi = img[y0:y1, x0:x1]
    cv2.convertScaleAbs(roi, dst=roi, alpha=1.0 - alpha)
    cv2.add(roi, (color[0] * alpha, color[1] * alpha, color[2] * alpha, 0.0), dst=roi)


def jam(sec):
    sec = int(max(0, sec))
    return f"{sec // 60}:{sec % 60:02d}"


def bintang_pts(c, r, ang, inner=0.45):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * inner
        a = ang + i * math.pi / 5 - math.pi / 2
        pts.append((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a)))
    return np.array(pts, np.int32)


def gambar_kipas(img, c, r, ang, side):
    """Kipas kecil di tepi layar (penembak bola angin)."""
    x, y = int(c[0]), int(c[1])
    r = max(4, int(r))
    st = (x - int(side * r * 0.2), y + int(r * 1.0))
    cv2.line(img, (x, y), st, (60, 60, 70), max(2, r // 4), A)
    cv2.ellipse(img, (st[0], st[1] + r // 6), (int(r * 0.7), max(2, r // 5)), 0, 0, 360, (60, 60, 70), -1, A)
    cv2.circle(img, (x, y), r, (205, 215, 225), -1, A)
    for k in range(3):
        a = ang + k * 2 * math.pi / 3
        p = np.array([(x, y), (x + r * 0.9 * math.cos(a - 0.45), y + r * 0.9 * math.sin(a - 0.45)),
                      (x + r * 0.95 * math.cos(a + 0.2), y + r * 0.95 * math.sin(a + 0.2))], np.int32)
        cv2.fillPoly(img, [p], (90, 180, 250), A)
    cv2.circle(img, (x, y), r, (50, 60, 70), max(2, r // 8), A)
    for k in range(-2, 3):  # jeruji
        cv2.line(img, (x + int(k * r * 0.35), y - int(r * 0.9)), (x + int(k * r * 0.35), y + int(r * 0.9)),
                 (120, 130, 140), 1, A)
    cv2.circle(img, (x, y), max(2, r // 5), (50, 60, 70), -1, A)


def gambar_pompa(img, c, r, ang):
    """Mulut pompa (ujung logam + badan merah + selang) menghadap arah ang (radian)."""
    ca, sa = math.cos(ang), math.sin(ang)

    def P(fx, fy):
        return (int(c[0] + (fx * ca - fy * sa) * r), int(c[1] + (fx * sa + fy * ca) * r))
    body = np.array([P(-1.4, -0.45), P(0.2, -0.45), P(0.2, 0.45), P(-1.4, 0.45)], np.int32)
    tip = np.array([P(0.2, -0.32), P(1.25, -0.10), P(1.25, 0.10), P(0.2, 0.32)], np.int32)
    cv2.line(img, P(-1.4, 0), P(-2.4, 0.35), (40, 40, 40), max(2, int(r * 0.32)), A)   # selang
    cv2.fillPoly(img, [body], (50, 60, 225), A)
    cv2.polylines(img, [body], True, (30, 30, 120), max(1, int(r * 0.1)), A)
    cv2.line(img, P(-1.1, -0.45), P(-1.1, 0.45), (210, 210, 230), max(1, int(r * 0.12)), A)
    cv2.fillPoly(img, [tip], (200, 205, 215), A)
    cv2.polylines(img, [tip], True, (90, 90, 100), max(1, int(r * 0.08)), A)


def kepala_kartun(img, c, r, buka=False, col=(150, 190, 240), kaget=False):
    x, y = int(c[0]), int(c[1])
    r = int(r)
    cv2.circle(img, (x, y), r, col, -1, A)
    cv2.circle(img, (x, y), r, (40, 60, 90), max(2, r // 12), A)
    for sx in (-1, 1):
        cv2.circle(img, (x + int(sx * r * 0.36), y - int(r * 0.15)), max(2, r // 9), (30, 30, 40), -1, A)
    if buka:
        cv2.ellipse(img, (x, y + int(r * 0.42)), (int(r * 0.24), int(r * 0.30)), 0, 0, 360, (40, 30, 90), -1, A)
    elif kaget:
        cv2.circle(img, (x, y + int(r * 0.45)), max(2, int(r * 0.14)), (40, 30, 90), -1, A)
    else:
        cv2.ellipse(img, (x, y + int(r * 0.25)), (int(r * 0.35), int(r * 0.25)), 0, 20, 160, (40, 30, 90),
                    max(2, r // 12), A)


def ikon(img, c, r):
    """Ikon menu: kepala balon merah muda bermuka kaget, dengan kilap, simpul, dan tali."""
    x, y = int(c[0]), int(c[1] - r * 0.12)
    rx, ry = int(r * 0.66), int(r * 0.76)
    cv2.ellipse(img, (x, y), (rx, ry), 0, 0, 360, (170, 110, 255), -1, A)
    cv2.ellipse(img, (x, y), (rx, ry), 0, 0, 360, (90, 40, 170), max(2, int(r * 0.06)), A)
    cv2.ellipse(img, (x, y), (int(rx * 0.72), int(ry * 0.74)), 0, 205, 250, (255, 255, 255), max(2, int(r * 0.09)), A)
    for sx in (-1, 1):
        cv2.circle(img, (x + int(sx * rx * 0.38), y - int(ry * 0.08)), max(2, int(r * 0.08)), (40, 30, 60), -1, A)
    cv2.ellipse(img, (x, y + int(ry * 0.38)), (int(r * 0.11), int(r * 0.15)), 0, 0, 360, (40, 30, 90), -1, A)
    kn = np.array([(x, y + ry - 2), (x - int(r * 0.12), y + ry + int(r * 0.14)), (x + int(r * 0.12), y + ry + int(r * 0.14))],
                  np.int32)
    cv2.fillPoly(img, [kn], (120, 60, 220), A)
    pts = [(x + int(math.sin(k * 0.9) * r * 0.08), y + ry + int(r * 0.14) + int(k * r * 0.07)) for k in range(6)]
    cv2.polylines(img, [np.array(pts, np.int32)], False, (230, 230, 230), max(1, int(r * 0.04)), A)
    for k in range(3):  # garis angin
        yy = y - int(ry * 0.5) + k * int(r * 0.22)
        cv2.line(img, (x - rx - int(r * 0.35), yy), (x - rx - int(r * 0.12), yy), (255, 230, 160), max(1, int(r * 0.05)), A)


games.IKON["BALON"] = ikon


# ---------------------------------------------------------------------

class Balon(games.Game):
    NAME = "BALON"
    NEEDS_FACE = True
    HELP = ["BALON: GESER / RUNDUKKAN KEPALA untuk menghindar | tiap kena kepalamu menggembung | 5 kali = DOR!",
            "BUKA MULUT lebar = tiup, kempis 1 tingkat (jeda 4 detik) | sentuh BINTANG dengan wajah = +25 | skor tertinggi"]
    TOAST = "KEPALA BALON: hindari angin dengan kepalamu! Buka mulut = kempiskan kepala"

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self._peta, self._win = buat_peta()
        self._tab_r = np.linspace(0.0, 1.0, 65)
        self.base = None   # rasio mulut tertutup hasil kalibrasi (dibawa ke MAIN LAGI)
        self.reset(0.0)

    # ----------------------------------------------------------- keadaan
    def enter(self, now):
        self.base = None
        self.reset(now)

    def reset(self, now):
        self.state, self.t0 = "siap", now
        self._now = now
        self.gt = 0.0                  # jam permainan: hanya maju saat main & tidak berhenti sementara
        self.dodges = self.stars = 0
        self.score = 0
        self.new_best = False
        self.lvl, self.vis, self.vel = 0, 0.0, 0.0
        self.wob, self.wob_t = 0.0, -9.0
        self.face, self.fc, self.fw, self.fh, self.face_t = None, None, 0.0, 0.0, -9.0
        self.chin = self.mc = None
        self.ratio, self.mw = 0.0, 1.0
        self.samples, self.calib_t, self.tutup_ok = [], None, False
        self.open, self.open_since, self.blown = False, None, False
        self.cd_until, self.puff_until = 0.0, -9.0
        self.items, self.next_spawn, self.next_star = [], 1.6, 7.0
        self.parts, self.pops = [], []
        self.paused = False
        self.pop_t, self.burst = None, False
        self.skin_c, self.skin_fw, self.skin_col = None, 0.0, (120, 150, 200)
        self.face_col, self.col_t = (120, 150, 200), -9.0
        self._warp = None
        self._simpul_y = None
        self._meter_samping = False

    def _mulai(self, now):
        self.state, self.t0 = "main", now
        self.gt = 0.0
        self.next_spawn, self.next_star = 1.6, 7.0
        self.blown = True   # mulut yang dibuka untuk mulai tidak dihitung sebagai tiupan
        self.sfx("buka")
        self._teks("MULAI!", (self.w / 2, self.h * 0.32), (80, 255, 120), 1.8, 1.0)

    # ----------------------------------------------------------- tombol
    def buttons(self, w, h):
        if self.state == "selesai":
            return self.center_buttons(["BALON:MAIN LAGI"], w, h, 0.74, bw=300)
        return []

    def click(self, label, now):
        if label == "BALON:MAIN LAGI":
            wajah = (self.face, self.fc, self.fw, self.fh, self.face_t, self.ratio, self.mc, self.chin, self.mw)
            self.reset(now)
            (self.face, self.fc, self.fw, self.fh, self.face_t, self.ratio, self.mc, self.chin, self.mw) = wajah
            if self.base is not None:   # mulut sudah dikalibrasi: langsung main lagi
                self._mulai(now)

    # ----------------------------------------------------------- wajah & mulut
    def _baca_wajah(self, now):
        f = None
        if self.faces:
            if self.fc is not None:
                f = min(self.faces, key=lambda q: dist(q[1], self.fc))
            else:
                f = max(self.faces, key=lambda q: dist(q[234], q[454]))
        if f is None:
            if now - self.face_t > 0.25:   # pose terakhir ditahan sebentar saat deteksi putus
                self.face = None
            return
        fw, fh = max(20.0, dist(f[234], f[454])), max(20.0, dist(f[10], f[152]))
        # pusat kepala: rata-rata titik tengah kedua pipi dan sumbu dahi-dagu (pas juga untuk wajah menyamping),
        # sedikit ke atas karena rambut ikut menggembung
        c = (((f[234][0] + f[454][0]) / 2 + (f[10][0] + f[152][0]) / 2) / 2, (f[10][1] + f[152][1]) / 2 - 0.05 * fh)
        if self.fc is None or self.face is None or dist(c, self.fc) > 0.6 * fw:
            self.fc, self.fw, self.fh = c, fw, fh
        else:
            self.fc = (self.fc[0] + (c[0] - self.fc[0]) * 0.65, self.fc[1] + (c[1] - self.fc[1]) * 0.65)
            self.fw += (fw - self.fw) * 0.3
            self.fh += (fh - self.fh) * 0.3
        self.face, self.face_t = f, now
        self.mw = max(1.0, dist(f[61], f[291]))
        self.ratio = dist(f[13], f[14]) / self.mw
        self.mc = ((f[13][0] + f[14][0]) / 2, (f[13][1] + f[14][1]) / 2)
        self.chin = f[152]

    def _baca_mulut(self, now):
        if self.face is None:
            self.open, self.open_since = False, None
            return
        base = self.base if self.base is not None else 0.06
        on = max(MULUT_MIN, base + MULUT_TAMBAH)
        off = base + 0.6 * MULUT_TAMBAH
        self.open = self.ratio > (off if self.open else on)
        if self.open:
            if self.open_since is None:
                self.open_since = now
        else:
            self.open_since = None
            self.blown = False
            if self.base is not None and self.ratio < self.base + 0.06:   # ikuti mulut tertutup pelan-pelan
                self.base += (self.ratio - self.base) * (0.15 if self.ratio < self.base else 0.01)

    def _r_kepala(self):
        """Jari-jari lingkaran wajah untuk tabrakan: ikut membesar saat menggembung (kepala balon = sasaran besar)."""
        return 0.46 * max(40.0, self.fw) * float(np.interp(min(5.0, self.vis), range(6), PERBESAR))

    # ----------------------------------------------------------- update
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self._now = now
        dt = min(max(dt, 0.0), 0.05)
        self._baca_wajah(now)
        self._baca_mulut(now)
        away = now - self.face_t > TANPA_WAJAH
        target = 5.0 if self.state == "dor" else float(self.lvl)
        self.vel += (75.0 * (target - self.vis) - 11.0 * self.vel) * dt   # pegas: membal sedikit
        self.vis = min(5.3, max(0.0, self.vis + self.vel * dt))
        if self.state == "siap":
            self._siap(now)
        elif self.state == "main":
            self.paused = away or not self.face_ok
            if not self.paused:
                self.gt += dt
                self._main(now, dt)
        elif self.state == "dor":
            k = max(0.0, now - self.pop_t)
            if k >= 0.35 and not self.burst:
                self._meletus(now)
            if k >= 1.95:
                self.state, self.t0 = "selesai", now
                self.new_best = self.scores.submit("balon", self.score)
                self.sfx("menang" if self.new_best else "kalah")
        self._efek(now, dt)

    def _siap(self, now):
        if not self.face_ok or self.face is None:
            return
        if self.base is None:   # kalibrasi mulut tertutup
            if self.calib_t is None:
                self.calib_t = now
            self.samples.append(self.ratio)
            if now - self.calib_t >= 1.0 and len(self.samples) >= 10:
                self.base = min(0.12, float(np.percentile(self.samples, 30)))
                self.sfx("pilih")
            return
        if not self.open:
            self.tutup_ok = True
        elif self.tutup_ok and self.open_since is not None and now - self.open_since >= 0.35:
            self._mulai(now)

    def _main(self, now, dt):
        g = self.gt
        if g >= self.next_spawn:
            self._luncurkan()
        if g >= self.next_star:
            self._buat("bintang", 0.0)
            self.next_star = g + random.uniform(6.0, 9.5)
        R = self._r_kepala()
        fc = self.fc if self.face is not None else None
        keep = []
        for it in self.items:
            if self._gerak(it, dt, fc, R, now):
                keep.append(it)
            if self.state != "main":   # kena terakhir -> DOR!
                break
        self.items = keep if self.state == "main" else []
        if self.state != "main":
            return
        if self.open_since is not None and not self.blown and now - self.open_since >= TAHAN_MULUT:
            self.blown = True   # satu tiupan per buka mulut
            if self.lvl >= 1 and g >= self.cd_until:
                self.lvl -= 1
                self.cd_until = g + JEDA_KEMPIS
                self.puff_until = now + 0.9
                self.wob, self.wob_t = 0.6, now
                self.sfx("hapus")
                self._teks("PSSSHH!", (self.fc[0] + 0.7 * R, self.fc[1] + 0.3 * R), (255, 240, 210), 1.1, 0.9)
            elif self.lvl >= 1:
                self._teks("TUNGGU...", (self.fc[0], self.fc[1] + 1.2 * R), (210, 210, 210), 0.8, 0.8)
        self.score = int(g * POIN_DETIK) + self.dodges * POIN_HINDAR + self.stars * POIN_BINTANG

    # ----------------------------------------------------------- benda
    def _luncurkan(self):
        g = self.gt
        k = min(1.0, g / SULIT_PENUH)
        pool = ["angin"] if g < 8 else (["angin", "pompa"] if g < 18 else ["angin", "angin", "pompa", "hembus"])
        n = 1
        if g > 25:
            n = random.choice([1, 1, 2])
        if g > 50:
            n = random.choice([1, 2, 2, 3])
        kinds = [random.choice(pool) for _ in range(n)]
        if kinds.count("hembus") > 1:   # paling banyak satu hembusan sekaligus
            kinds = ["hembus"] + [x for x in kinds if x != "hembus"]
        for i, kind in enumerate(kinds):
            self._buat(kind, i * 0.3)
        self.next_spawn = g + (2.4 - 1.5 * k) * random.uniform(0.85, 1.15) + 0.3 * (n - 1)

    def _buat(self, kind, delay):
        w, h = self.w, self.h
        g = self.gt
        k = min(1.0, g / SULIT_PENUH)
        fc = self.fc or (w / 2, h / 2)
        R = self._r_kepala()
        top = self.top + 0.05 * h
        side = random.choice((-1, 1))
        it = {"kind": kind, "phase": "warn", "t": g + delay, "tw": max(0.6, PERINGATAN - 0.15 * k), "counted": False,
              "dmin": 1e9, "ang": random.uniform(0, 6.3), "side": side, "spin": 0.0}
        if kind == "hembus":
            it.update(y=fc[1], half=max(0.07 * h, 0.42 * self.fw), dir=-side, v=w * (0.75 + 0.35 * k),
                      front=(w if side > 0 else 0.0))
            it["start"] = it["front"]
            return self.items.append(it)
        if kind == "bintang":
            y = random.uniform(0.32, 0.75) * h
            r = 0.038 * h
            sx = -r if side < 0 else w + r
            it.update(phase="fly", tw=0.0, sx=sx, sy=y, x=sx, y=y, y0=y, vx=-side * w * 0.17, vy=0.0, r=r, spin=1.5)
            return self.items.append(it)
        tx = fc[0] + random.uniform(-0.25, 0.25) * R
        ty = fc[1] + random.uniform(-0.25, 0.25) * R
        if kind == "angin":
            sx = 0.035 * w if side < 0 else 0.965 * w
            sy = min(0.74 * h, max(0.30 * h, fc[1] + random.uniform(-0.25, 0.25) * h))   # di bawah kotak skor, di atas bantuan
            v, r = h * (0.45 + 0.35 * k), 0.042 * h
        else:   # pompa: dari atas
            sx = min(0.94 * w, max(0.06 * w, fc[0] + random.uniform(-0.35, 0.35) * w))
            sy = top + 0.02 * h
            v, r = h * (0.75 + 0.45 * k), 0.030 * h
        d = max(1.0, math.hypot(tx - sx, ty - sy))
        it.update(sx=sx, sy=sy, x=sx, y=sy, vx=(tx - sx) / d * v, vy=(ty - sy) / d * v, r=r,
                  ang=math.atan2(ty - sy, tx - sx), spin=(random.choice((-1, 1)) * 2.5 if kind == "angin" else 0.0))
        self.items.append(it)

    def _gerak(self, it, dt, fc, R, now):
        """Gerakkan satu benda; kembalikan False kalau benda selesai (kena / keluar layar)."""
        g = self.gt
        if g < it["t"]:
            return True
        if it["phase"] == "warn":
            if g - it["t"] >= it["tw"]:
                it["phase"], it["fire"] = "fly", g
                if it["kind"] == "hembus":
                    self.sfx("lewat")
            return True
        kind = it["kind"]
        if kind == "hembus":
            it["front"] += it["dir"] * it["v"] * dt
            if fc is not None and not it["counted"] and (it["front"] - fc[0]) * it["dir"] >= 0:
                it["counted"] = True
                if abs(fc[1] - it["y"]) < it["half"] + 0.25 * R:
                    self._kena(it, now, fc)
                else:
                    self._hindar((fc[0], fc[1] - R))
            return (it["front"] - it["start"]) * it["dir"] < 1.5 * self.w
        it["x"] += it["vx"] * dt
        it["y"] += it["vy"] * dt
        it["ang"] += it["spin"] * dt
        if kind == "bintang":
            it["y"] = it["y0"] + math.sin((g - it["t"]) * 2.2) * 0.04 * self.h
        if fc is not None:
            d = dist((it["x"], it["y"]), fc)
            if d < it["r"] + R:
                if kind == "bintang":
                    self._bintang(it, now)
                else:
                    self._kena(it, now, (it["x"], it["y"]))
                return False
            if kind != "bintang":
                if d < it["dmin"]:
                    it["dmin"] = d
                elif not it["counted"] and d > it["dmin"] + 0.02 * self.h and it["dmin"] < R + it["r"] + 0.3 * self.h:
                    it["counted"] = True
                    self._hindar((it["x"], it["y"]))
        m = 0.15 * max(self.w, self.h)
        return -m < it["x"] < self.w + m and -m < it["y"] < self.h + m

    def _kena(self, it, now, at):
        self.lvl = min(LEVEL_DOR, self.lvl + 1)
        self.wob, self.wob_t = 1.0, now
        self.sfx("rusak")
        self._teks(random.choice(TEKS_KENA), (at[0], at[1] - 0.05 * self.h), (90, 230, 255), 1.3, 0.9)
        self._kepul(at, 10, 0.12)
        if self.lvl >= LEVEL_DOR:
            self.state, self.pop_t, self.burst = "dor", now, False
            self.items = []
            self.skin_c, self.skin_fw = self.fc, self.fw
            self.skin_col = karet(self.face_col)

    def _hindar(self, at):
        self.dodges += 1
        self._teks(f"+{POIN_HINDAR}", at, (200, 255, 200), 0.75, 0.7)

    def _bintang(self, it, now):
        self.stars += 1
        self.sfx("bintang")
        self._teks(f"+{POIN_BINTANG} BINTANG!", (it["x"], it["y"] - 0.04 * self.h), (60, 230, 255), 1.0, 1.0)
        for _ in range(16):
            a, sp = random.uniform(0, 6.3), random.uniform(0.1, 0.35) * self.h
            self.parts.append([it["x"], it["y"], math.cos(a) * sp, math.sin(a) * sp, 0.7, 0.0, (60, 230, 255),
                               random.uniform(4, 8), "kilau"])

    def _meletus(self, now):
        self.burst = True
        self.sfx("tembak")
        cx, cy = self.skin_c
        self.pops = []
        self.parts = [p for p in self.parts if p[8] != "kepul"]
        for _ in range(110):
            a, sp = random.uniform(0, 6.3), random.uniform(0.25, 0.95) * self.h
            self.parts.append([cx, cy, math.cos(a) * sp, math.sin(a) * sp - 0.25 * self.h, random.uniform(1.2, 2.0), 0.0,
                               random.choice(WARNA_KONFETI), random.uniform(5, 11), "konfeti"])
        self._kepul((cx, cy), 14, 0.8)

    # ----------------------------------------------------------- efek
    def _teks(self, msg, at, col, sc, life):
        y = min(at[1], BATAS_BAWAH * self.h - 40 * ui_scale(self.w))   # jangan masuk area bantuan main.py
        self.pops.append({"msg": msg, "x": at[0], "y": y, "t0": self._now, "col": col, "sc": sc, "life": life})

    def _kepul(self, at, n, spd):
        for _ in range(n):
            a, sp = random.uniform(0, 6.3), random.uniform(0.3, 1.0) * spd * self.h
            self.parts.append([at[0], at[1], math.cos(a) * sp, math.sin(a) * sp, random.uniform(0.4, 0.7), 0.0,
                               (245, 245, 245), random.uniform(0.012, 0.022) * self.h, "kepul"])

    def _efek(self, now, dt):
        if now < self.puff_until and self.mc is not None and self.state == "main":   # semburan udara dari mulut
            mx, my = self._ke_keluar(self.mc)
            for _ in range(2):
                a = math.pi / 2 + random.uniform(-0.7, 0.7)
                sp = random.uniform(0.25, 0.45) * self.h
                self.parts.append([mx, my, math.cos(a) * sp, math.sin(a) * sp, random.uniform(0.5, 0.8), 0.0,
                                   (250, 250, 250), random.uniform(0.010, 0.018) * self.h, "kepul"])
        keep = []
        for p in self.parts:
            p[5] += dt
            if p[5] >= p[4]:
                continue
            if p[8] == "konfeti":
                p[3] += 0.9 * self.h * dt
                p[2] *= 0.985
            else:
                p[2] *= 0.93
                p[3] *= 0.93
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            keep.append(p)
        self.parts = keep[-260:]
        self.pops = [q for q in self.pops if now - q["t0"] < q["life"]]

    # ----------------------------------------------------------- gambar
    def draw(self, img, now):
        h, w = img.shape[:2]
        self.w, self.h = w, h
        self._warp = None
        self._simpul_y = None
        if self.face is not None and now - self.col_t > 0.5 and self.state in ("siap", "main"):
            self._warna_wajah(img)
            self.col_t = now
        dor_awal = self.state == "dor" and now - self.pop_t < 0.35
        if self.face is not None and self.fc is not None and (self.state in ("siap", "main") or dor_awal) and self.vis > 0.02:
            self._gembung(img, now)
            self._kilap(img, now)
        for it in self.items:
            self._gambar_benda(img, it, now)
        if self.state == "dor":
            self._kepulan(img)
            self._gambar_dor(img, now)
            self._gambar_efek(img, now, kepul=False)
        else:
            self._gambar_efek(img, now)
        if self.state == "main":
            self._meter(img, now)
            self._hud(img, now)
            if self.paused and self.face_ok:
                self._jeda(img, now)
        elif self.state == "siap":
            self._intro(img, now)
        elif self.state == "selesai":
            self._hasil(img)
        if not self.face_ok:
            self._tanpa_model(img)

    def _warna_wajah(self, img):
        """Warna kulit wajah: median beberapa titik pipi (tanpa kumis, kacamata, atau bayangan hidung)."""
        H, W = img.shape[:2]
        r = max(3, int(0.05 * self.fw))
        cols = []
        for i in (50, 280, 205, 425, 117, 346):
            x, y = int(self.face[i][0]), int(self.face[i][1])
            if r <= x < W - r and r <= y < H - r:
                cols.append(img[y - r:y + r:3, x - r:x + r:3].reshape(-1, 3))
        if cols:
            self.face_col = tuple(int(c) for c in np.median(np.vstack(cols), axis=0))

    def _gembung(self, img, now):
        """Gembungkan kepala di gambar kamera (cv2.remap pada ROI di sekitar wajah)."""
        tj = now - self.wob_t
        jig = 0.16 * self.wob * math.exp(-3.2 * tj) * math.sin(tj * 2 * math.pi * 4.5) if 0 <= tj < 1.3 else 0.0
        v = self.vis + 0.03 * math.sin(now * 5.0) * min(1.0, self.vis / 4.0)   # 'bernapas' tegang di tingkat tinggi
        extra = max(0.0, v - 5.0)
        v = min(5.0, max(0.0, v))
        i = min(LEVEL_DOR - 1, int(v))
        t = v - i
        us = self._peta[i] * (1 - t) + self._peta[i + 1] * t
        if abs(jig) > 1e-3:   # goyang: memipih / memanjang bergantian
            us[..., 0] *= 1 - jig * self._win
            us[..., 1] *= 1 + jig * self._win
        kR = float(np.interp(v, range(6), JARI_JARI)) + 0.3 * extra
        w2 = max(16, int(2 * kR * self.fw) // 8 * 8)
        h2 = max(16, int(2 * kR * self.fw * LONJONG) // 8 * 8)
        Rx, Ry = w2 / 2.0, h2 / 2.0
        cx, cy = self.fc
        if self.state == "dor":   # gemetar sebelum meletus
            cx += random.uniform(-1, 1) * 0.03 * self.fw
            cy += random.uniform(-1, 1) * 0.03 * self.fw
        H, W = img.shape[:2]
        x0, y0 = int(round(cx - Rx)), int(round(cy - Ry))
        ax0, ay0, ax1, ay1 = max(0, x0), max(0, y0), min(W, x0 + w2), min(H, y0 + h2)
        if ax1 - ax0 < 4 or ay1 - ay0 < 4:
            return
        ox, oy = ax0 - x0, ay0 - y0   # bagian ROI yang terpotong tepi layar
        small = np.empty_like(us)      # peta kecil -> koordinat piksel relatif ke bagian ROI yang terlihat
        small[..., 0] = us[..., 0] * Rx + (Rx - 0.5 - ox)
        small[..., 1] = us[..., 1] * Ry + (Ry - 0.5 - oy)
        # perbesar HANYA bagian yang terlihat (sama dengan cv2.resize lalu dipotong, tanpa membuat peta penuh yang
        # bisa > 30 MB saat wajah sangat dekat ke kamera)
        sx, sy = small.shape[1] / w2, small.shape[0] / h2
        M = np.float32([[sx, 0, (ox + 0.5) * sx - 0.5], [0, sy, (oy + 0.5) * sy - 0.5]])
        sub = cv2.warpAffine(small, M, (ax1 - ax0, ay1 - ay0), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                             borderMode=cv2.BORDER_REPLICATE)
        roi = img[ay0:ay1, ax0:ax1]
        roi[:] = cv2.remap(roi, sub, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        self._warp = (cx, cy, Rx, Ry, v)

    def _keluar(self, rs, m):
        """Jari-jari sumber -> jari-jari keluaran (kebalikan _profil, lewat tabel)."""
        if rs >= 1.0:
            return rs
        return float(np.interp(rs, _profil(self._tab_r, m, DALAM), self._tab_r))

    def _ke_keluar(self, p):
        """Titik di gambar asli -> posisinya setelah kepala digembungkan."""
        if self._warp is None:
            return p
        cx, cy, Rx, Ry, v = self._warp
        u, vv = (p[0] - cx) / Rx, (p[1] - cy) / Ry
        rs = math.hypot(u, vv)
        if rs < 1e-6 or rs >= 1:
            return p
        k = self._keluar(rs, float(np.interp(v, range(6), PERBESAR))) / rs
        return (cx + u * k * Rx, cy + vv * k * Ry)

    def _alfa(self, img, box, fn, alpha):
        """Gambar fn(lapisan, x0, y0) di kotak kecil lalu campurkan dengan alpha."""
        H, W = img.shape[:2]
        x0, y0, x1, y1 = [int(v) for v in box]
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
        if x1 - x0 < 2 or y1 - y0 < 2:
            return
        roi = img[y0:y1, x0:x1]
        lay = roi.copy()
        fn(lay, x0, y0)
        cv2.addWeighted(lay, alpha, roi, 1 - alpha, 0, dst=roi)

    def _kilap(self, img, now):
        """Kilap balon di dahi, garis regang di samping, dan simpul balon di bawah dagu (tingkat tinggi)."""
        if self._warp is None:
            return
        cx, cy, Rx, Ry, v = self._warp
        m = float(np.interp(v, range(6), PERBESAR))
        hx = self._keluar(0.52 * self.fw / Rx, m) * Rx
        hy = self._keluar(0.55 * self.fh / Ry, m) * Ry
        c = (int(cx), int(cy))
        if v > 2.0:
            a = min(0.6, (v - 2.0) * 0.22)
            th = max(3, int(0.075 * hx))

            def kilap(lay, x0, y0):
                cc = (c[0] - x0, c[1] - y0)
                cv2.ellipse(lay, cc, (int(hx * 0.80), int(hy * 0.82)), 0, 203, 247, (255, 255, 255), th, A)
                a2 = math.radians(256)
                cv2.circle(lay, (int(cc[0] + hx * 0.80 * math.cos(a2)), int(cc[1] + hy * 0.82 * math.sin(a2))),
                           max(2, int(th * 0.6)), (255, 255, 255), -1, A)
            self._alfa(img, (cx - hx, cy - hy, cx + 0.2 * hx, cy), kilap, a)
        if v > 3.0:
            a = min(0.45, (v - 3.0) * 0.3)
            th = max(2, int(0.025 * hx))

            def regang(lay, x0, y0):
                for sgn in (-1, 1):
                    for k in range(3):
                        ex = c[0] - x0 + sgn * hx * (0.93 - 0.05 * k)
                        cv2.ellipse(lay, (int(ex), c[1] - y0 + int(hy * (0.05 * k - 0.05))),
                                    (int(hx * 0.10), int(hy * 0.18)), 0, 90 - sgn * 90 - 35, 90 - sgn * 90 + 35,
                                    (255, 255, 255), th, A)
            self._alfa(img, (cx - hx * 1.1, cy - hy * 0.4, cx + hx * 1.1, cy + hy * 0.4), regang, a)
        if v > 3.5 and self.chin is not None:
            kx, ky = self._ke_keluar(self.chin)
            k = min(1.0, (v - 3.5) / 0.8)
            s = 0.13 * self.fw * k
            col = tuple(int(q * 0.8) for q in karet(self.face_col))
            dark = tuple(int(q * 0.4) for q in self.face_col)
            ky += 0.02 * self.fw
            knot = np.array([(kx, ky - s * 0.2), (kx - s * 0.75, ky + s * 0.9), (kx + s * 0.75, ky + s * 0.9)], np.int32)
            cv2.fillPoly(img, [knot], col, A)
            cv2.polylines(img, [knot], True, dark, max(1, int(s * 0.12)), A)
            self._simpul_y = ky + s * 0.9
            sw = math.sin(now * 3)
            pts = [(kx + math.sin(j * 0.9 + now * 4) * s * 0.35 + sw * j * s * 0.05, ky + s * 0.9 + j * s * 0.45)
                   for j in range(9)]
            cv2.polylines(img, [np.array(pts, np.int32)], False, (235, 235, 235), max(1, int(s * 0.14)), A)

    def _gambar_benda(self, img, it, now):
        g = self.gt
        if g < it["t"]:
            return
        s = ui_scale(self.w)
        kind = it["kind"]
        if it["phase"] == "warn":
            frac = min(1.0, (g - it["t"]) / max(1e-3, it["tw"]))
            pulse = 0.5 + 0.5 * math.sin(now * 18)
            col = (40, int(120 + 120 * pulse), 255)
            if kind == "hembus":
                x0 = 0 if it["side"] < 0 else self.w - int(0.045 * self.w)
                y0, y1 = it["y"] - it["half"], it["y"] + it["half"]
                campur_kotak(img, 0, y0, self.w, y1, (255, 230, 160), 0.10 + 0.08 * pulse)
                campur_kotak(img, x0, y0, x0 + 0.045 * self.w, y1, (255, 220, 120), 0.45 + 0.25 * pulse)
                for yy in (y0, y1):
                    for xx in range(0, self.w, int(40 * s)):
                        cv2.line(img, (xx, int(yy)), (xx + int(20 * s), int(yy)), (255, 230, 170), max(1, int(2 * s)), A)
                d = it["dir"]
                for k in range(3):
                    bx = x0 + 0.0225 * self.w + d * (k - 1) * 0.012 * self.w
                    pts = np.array([(bx - d * 0.006 * self.w, it["y"] - 0.025 * self.h), (bx + d * 0.006 * self.w, it["y"]),
                                    (bx - d * 0.006 * self.w, it["y"] + 0.025 * self.h)], np.int32)
                    cv2.polylines(img, [pts], False, col, max(2, int(3 * s)), A)
                text_center(img, "RUNDUK!", self.w / 2, min(y0 - 10 * s, BATAS_BAWAH * self.h - 40 * s), 0.7 * s,
                            (255, 230, 170), 2)
                return
            ang = it["ang"]
            ex, ey = it["sx"], it["sy"]
            ln = 0.10 * self.h * (0.6 + 0.4 * frac)
            for k in range(1, 6):   # garis bidik putus-putus ke arah wajah
                a0 = 0.13 * self.h + k * 0.05 * self.h
                p0 = (int(ex + math.cos(ang) * a0), int(ey + math.sin(ang) * a0))
                p1 = (int(ex + math.cos(ang) * (a0 + 0.022 * self.h)), int(ey + math.sin(ang) * (a0 + 0.022 * self.h)))
                cv2.line(img, p0, p1, (255, 255, 255), max(1, int(2 * s)), A)
            tip = (int(ex + math.cos(ang) * (0.06 * self.h + ln)), int(ey + math.sin(ang) * (0.06 * self.h + ln)))
            base = (int(ex + math.cos(ang) * 0.06 * self.h), int(ey + math.sin(ang) * 0.06 * self.h))
            cv2.arrowedLine(img, base, tip, (0, 0, 0), max(4, int(8 * s)), A, tipLength=0.45)
            cv2.arrowedLine(img, base, tip, col, max(2, int(5 * s)), A, tipLength=0.45)
            if kind == "angin":
                gambar_kipas(img, (ex, ey), 0.045 * self.h, (g - it["t"]) * (6 + 30 * frac), it["side"])
            else:
                shake = math.sin(now * 40) * 0.006 * self.h
                gambar_pompa(img, (ex + shake, ey), 0.026 * self.h * (1.1 + 0.2 * pulse), ang)
                cv2.circle(img, (int(ex + 0.045 * self.h), int(ey + 0.01 * self.h)), int(0.018 * self.h), (40, 40, 230), -1, A)
                text_center(img, "!", ex + 0.045 * self.h, ey + 0.022 * self.h, 0.6 * s, (255, 255, 255), 2)
            return
        if kind == "hembus":
            d = it["dir"]
            fx = it["front"]
            y0, y1 = it["y"] - it["half"], it["y"] + it["half"]
            L = 0.45 * self.w
            xa, xb = (fx - L, fx) if d > 0 else (fx, fx + L)

            def angin(lay, ox, oy):
                for k in range(8):
                    yy = int(y0 + (k + 0.5) * (y1 - y0) / 8 - oy)
                    ln = L * (0.45 + 0.5 * ((k * 37) % 10) / 10)
                    p0 = int(fx - d * ln - ox)
                    cv2.line(lay, (p0, yy), (int(fx - ox), yy), (255, 245, 225), max(2, int(4 * s)), A)
                for k in range(3):
                    yy = int(y0 + (k + 0.5) * (y1 - y0) / 3 - oy)
                    cv2.ellipse(lay, (int(fx - ox - d * 0.02 * self.w), yy), (int(0.02 * self.w), int(0.03 * self.h)),
                                0, -90 if d > 0 else 90, 180 if d > 0 else 360, (255, 255, 255), max(2, int(3 * s)), A)
            self._alfa(img, (xa - 0.05 * self.w, y0, xb + 0.05 * self.w, y1), angin, 0.75)
            return
        x, y, r = it["x"], it["y"], it["r"]
        if kind == "angin":
            if g - it.get("fire", g) < 0.45:
                gambar_kipas(img, (it["sx"], it["sy"]), 0.045 * self.h, g * 40, it["side"])
            sp = math.hypot(it["vx"], it["vy"]) or 1.0
            ux, uy = it["vx"] / sp, it["vy"] / sp
            for k in range(3):   # garis laju
                off = (k - 1) * r * 0.5
                p0 = (int(x - ux * r * 1.2 - uy * off), int(y - uy * r * 1.2 + ux * off))
                p1 = (int(x - ux * r * 2.6 - uy * off), int(y - uy * r * 2.6 + ux * off))
                cv2.line(img, p0, p1, (255, 240, 220), max(2, int(3 * s)), A)
            blend_circle(img, (x, y), r, (255, 245, 235), 0.6)
            a = it["ang"]
            for k in range(2):
                cv2.ellipse(img, (int(x), int(y)), (int(r * (0.75 - 0.3 * k)), int(r * (0.75 - 0.3 * k))),
                            math.degrees(a) + k * 140, 0, 250, (230, 170, 90), max(2, int(3 * s)), A)
            cv2.circle(img, (int(x), int(y)), int(r), (230, 200, 160), max(1, int(2 * s)), A)
        elif kind == "pompa":
            ang = math.atan2(it["vy"], it["vx"])
            for k in range(2):
                off = (k - 0.5) * r * 0.8
                p0 = (int(x - math.cos(ang) * r * 2.6 - math.sin(ang) * off), int(y - math.sin(ang) * r * 2.6 + math.cos(ang) * off))
                p1 = (int(x - math.cos(ang) * r * 4.2 - math.sin(ang) * off), int(y - math.sin(ang) * r * 4.2 + math.cos(ang) * off))
                cv2.line(img, p0, p1, (255, 255, 255), max(1, int(2 * s)), A)
            gambar_pompa(img, (x, y), r, ang)
        elif kind == "bintang":
            blend_circle(img, (x, y), r * 1.6, (80, 230, 255), 0.25)
            pts = bintang_pts((x, y), r, it["ang"])
            cv2.fillPoly(img, [pts], (40, 215, 255), A)
            cv2.polylines(img, [pts], True, (20, 120, 220), max(2, int(2 * s)), A)

    def _gambar_efek(self, img, now, kepul=True):
        s = ui_scale(self.w)
        if kepul:
            self._kepulan(img)
        for x, y, vx, vy, life, age, col, size, kind in self.parts:
            k = 1 - age / life
            if kind == "kepul":
                continue
            if kind == "konfeti":
                a = age * 10 + x * 0.05
                dx, dy = math.cos(a) * size, math.sin(a) * size * 0.45
                cv2.line(img, (int(x - dx), int(y - dy)), (int(x + dx), int(y + dy)), col, max(2, int(size * 0.55)), A)
            else:
                rr = size * (0.4 + 0.6 * k)
                cv2.line(img, (int(x - rr), int(y)), (int(x + rr), int(y)), col, max(1, int(2 * k + 1)), A)
                cv2.line(img, (int(x), int(y - rr)), (int(x), int(y + rr)), col, max(1, int(2 * k + 1)), A)
        for q in self.pops:
            k = (now - q["t0"]) / q["life"]
            sc = q["sc"] * s * (0.7 + 0.3 * min(1.0, k * 6))
            th = max(2, int(3 * s * q["sc"]))
            tw = cv2.getTextSize(q["msg"], FONT, sc, th)[0][0]
            x, y = min(max(q["x"] - tw / 2, 8 * s), self.w - tw - 8 * s), q["y"] - 40 * s * k
            cv2.putText(img, q["msg"], (int(x), int(y)), FONT, sc, (0, 0, 0), th + max(2, int(3 * s)), A)
            cv2.putText(img, q["msg"], (int(x), int(y)), FONT, sc, q["col"], th, A)

    def _kepulan(self, img):
        """Gumpalan udara: digambar di satu lapisan per kelompok umur lalu dicampur sekali (lebih ringan)."""
        for muda, alpha in ((True, 0.6), (False, 0.3)):
            ps = [(p[0], p[1], p[7] * (1.0 + 1.6 * p[5] / p[4])) for p in self.parts
                  if p[8] == "kepul" and (p[5] / p[4] < 0.5) == muda]
            if not ps:
                continue
            x0 = min(x - r for x, y, r in ps) - 2
            y0 = min(y - r for x, y, r in ps) - 2
            x1 = max(x + r for x, y, r in ps) + 2
            y1 = max(y + r for x, y, r in ps) + 2

            def isi(lay, ox, oy, ps=ps):
                for x, y, r in ps:
                    cv2.circle(lay, (int(x - ox), int(y - oy)), max(1, int(r)), (250, 250, 250), -1, A)
            self._alfa(img, (x0, y0, x1, y1), isi, alpha)

    def _gambar_dor(self, img, now):
        s = ui_scale(self.w)
        k = max(0.0, now - self.pop_t)
        cx, cy = self.skin_c
        if k < 0.35:   # tegang sebelum meletus
            R = 0.9 * self.skin_fw
            for j in range(12):
                a = j * math.pi / 6 + now * 3
                p0 = (int(cx + math.cos(a) * R * 1.05), int(cy + math.sin(a) * R * 1.15))
                p1 = (int(cx + math.cos(a) * R * 1.30), int(cy + math.sin(a) * R * 1.40))
                cv2.line(img, p0, p1, (60, 60, 255), max(2, int(4 * s)), A)
            text_center(img, "NGIIIIK...", cx, cy - 1.25 * R, (0.9 + 1.5 * k) * s, (255, 255, 255), max(2, int(3 * s)))
            return
        if k < 0.43:   # kilat putih
            cv2.convertScaleAbs(img, dst=img, alpha=0.45, beta=0.55 * 255)   # campur putih 55%, cepat
        self._kulit(img, now, k - 0.35)
        if k < 1.5:
            t = k - 0.35
            sc = (2.4 + 1.2 * math.exp(-8 * t)) * s
            R = 0.75 * self.skin_fw * (1.2 + 0.3 * math.exp(-6 * t))
            pts12 = []
            for j in range(24):
                rr = R * (1.0 if j % 2 == 0 else 0.62)
                a = j * math.pi / 12
                pts12.append((cx + rr * math.cos(a), cy - 0.35 * self.skin_fw + rr * 0.8 * math.sin(a)))
            pts = np.array(pts12, np.int32)
            cv2.fillPoly(img, [pts], (40, 220, 255), A)
            cv2.polylines(img, [pts], True, (30, 60, 220), max(3, int(5 * s)), A)
            th = max(4, int(7 * s))
            tw = cv2.getTextSize("DOR!", FONT, sc, th)[0][0]
            org = (int(cx - tw / 2), int(cy - 0.35 * self.skin_fw + 22 * s))
            cv2.putText(img, "DOR!", org, FONT, sc, (20, 20, 20), th + int(6 * s), A)
            cv2.putText(img, "DOR!", org, FONT, sc, (60, 60, 255), th, A)

    def _kulit(self, img, now, t):
        """Kulit balon yang kempis menggantikan kepala: kusut, bergerigi di atas, mengepak, warna = warna wajah."""
        cx, cy = self.skin_c
        fw = self.skin_fw
        decay = math.exp(-1.4 * t)
        cy += 0.12 * fw * min(1.0, t / 1.2)
        col = self.skin_col
        dark = tuple(int(q * 0.5) for q in col)
        light = tuple(min(255, int(q * 1.2 + 35)) for q in col)
        pts = []
        N = 40
        for i in range(N):
            th = 2 * math.pi * i / N
            sx, sy = math.cos(th), math.sin(th)
            rx = 0.70 * fw * (1 + 0.10 * math.sin(3 * th + t * 11) * decay)
            ry = 0.88 * fw * (1 + 0.07 * math.sin(2 * th - t * 9) * decay)
            if sy < -0.25:   # tepi atas sobek bergerigi
                jag = (0.17 if i % 2 else -0.03) * fw
                rx += jag * abs(sx)
                ry += jag
            if sy > 0.3:     # bagian bawah melorot
                ry *= 1.0 + 0.10 * sy
            flap = 1 + 0.20 * math.sin(t * 15) * decay * abs(sx) ** 2
            pts.append((cx + sx * rx * flap, cy + sy * ry))
        poly = np.array(pts, np.int32)
        cv2.fillPoly(img, [poly], col, A)
        cv2.polylines(img, [poly], True, dark, max(2, int(0.025 * fw)), A)
        lt = max(2, int(0.02 * fw))
        for (ox, oy, ax, ay, a0, a1) in ((-0.30, 0.15, 0.22, 0.30, 280, 400), (0.28, 0.25, 0.20, 0.28, 140, 260),
                                         (0.0, 0.55, 0.30, 0.12, 200, 340), (-0.1, -0.35, 0.25, 0.10, 20, 160)):
            cv2.ellipse(img, (int(cx + ox * fw), int(cy + oy * fw)), (int(ax * fw), int(ay * fw)),
                        8 * math.sin(t * 9) * decay, a0, a1, dark, lt, A)
        cv2.ellipse(img, (int(cx - 0.35 * fw), int(cy - 0.30 * fw)), (int(0.12 * fw), int(0.22 * fw)), -20, 200, 300,
                    light, max(2, int(0.035 * fw)), A)
        e = int(0.07 * fw)
        for sxx in (-1, 1):   # mata x x
            ex, ey = int(cx + sxx * 0.22 * fw), int(cy - 0.05 * fw)
            cv2.line(img, (ex - e, ey - e), (ex + e, ey + e), dark, max(2, int(0.03 * fw)), A)
            cv2.line(img, (ex - e, ey + e), (ex + e, ey - e), dark, max(2, int(0.03 * fw)), A)
        mpts = [(cx - 0.2 * fw + j * 0.05 * fw, cy + 0.28 * fw + math.sin(j * 1.6 + t * 10) * 0.025 * fw) for j in range(9)]
        cv2.polylines(img, [np.array(mpts, np.int32)], False, dark, max(2, int(0.025 * fw)), A)
        by = cy + 0.88 * fw * 1.08
        knot = np.array([(cx, by - 0.04 * fw), (cx - 0.09 * fw, by + 0.10 * fw), (cx + 0.09 * fw, by + 0.10 * fw)], np.int32)
        cv2.fillPoly(img, [knot], dark, A)

    def _meter(self, img, now):
        """Meter jeda tiup di bawah wajah."""
        if self.face is None or self.fc is None:
            return
        s = ui_scale(self.w)
        g = self.gt
        cooling = g < self.cd_until
        if self.lvl == 0 and not cooling:
            return
        R = self._r_kepala()
        bw, bh = 0.62 * max(60.0, self.fw), max(8, int(9 * s))
        batas = BATAS_BAWAH * self.h - bh - 30 * s   # batang + tulisannya harus selesai di atas area bantuan main.py
        y = self.fc[1] + 1.18 * R + 0.06 * self.fw
        if self._simpul_y is not None:   # jangan menutupi simpul balon
            y = max(y, self._simpul_y + 0.08 * self.fw)
        if self._meter_samping:          # histeresis supaya tidak bolak-balik
            self._meter_samping = y > batas - 25 * s
        else:
            self._meter_samping = y > batas
        if self._meter_samping:          # wajah dekat / rendah: taruh di samping kepala, setinggi dagu
            jarak = 1.02 * R + 14 * s
            x0 = self.fc[0] + jarak if self.fc[0] + jarak + bw < self.w - 10 * s else self.fc[0] - jarak - bw
            x0 = min(max(x0, 10 * s), self.w - bw - 10 * s)
            y = min(batas, self.fc[1] + 0.55 * R)
        else:
            x0 = self.fc[0] - bw / 2
        y = max(self.top + 10 * s, y)
        cx = x0 + bw / 2
        campur_kotak(img, x0 - 4 * s, y - 4 * s, x0 + bw + 4 * s, y + bh + 4 * s, (20, 20, 20), 0.6)
        if cooling:
            frac = min(1.0, max(0.0, 1 - (self.cd_until - g) / JEDA_KEMPIS))
            cv2.rectangle(img, (int(x0), int(y)), (int(x0 + bw * frac), int(y + bh)), (200, 160, 90), -1)
            text_center(img, "isi udara...", cx, y + bh + 20 * s, 0.5 * s, (220, 220, 220), 1)
        else:
            pulse = 0.5 + 0.5 * math.sin(now * 6)
            cv2.rectangle(img, (int(x0), int(y)), (int(x0 + bw), int(y + bh)), (80, int(200 + 55 * pulse), 90), -1)
            text_center(img, "BUKA MULUT = TIUP", cx, y + bh + 22 * s, 0.55 * s, (120, 255, 140), 2)

    def _hud(self, img, now):
        s = ui_scale(self.w)
        x0, y0 = int(14 * s), int(self.top + 10 * s)
        bw, bh = int(270 * s), int(128 * s)
        campur_kotak(img, x0, y0, x0 + bw, y0 + bh, (25, 20, 15), 0.65)
        text(img, "SKOR", (x0 + 12 * s, y0 + 22 * s), 0.5 * s, (180, 200, 210), 1)
        text(img, str(self.score), (x0 + 12 * s, y0 + 60 * s), 1.2 * s, (255, 255, 255), max(2, int(3 * s)))
        text(img, f"{jam(self.gt)}   HINDAR {self.dodges}   BINTANG {self.stars}", (x0 + 12 * s, y0 + 84 * s), 0.45 * s,
             (220, 230, 240), 1)
        text(img, "TEKANAN", (x0 + 12 * s, y0 + 112 * s), 0.42 * s, (180, 200, 210), 1)
        for i in range(LEVEL_DOR):
            sx = x0 + 92 * s + i * 34 * s
            sy = y0 + 100 * s
            full = i < self.lvl
            blink = self.lvl == LEVEL_DOR - 1 and int(now * 6) % 2 == 0
            col = WARNA_TEKANAN[i] if full else (70, 70, 70)
            if i == LEVEL_DOR - 1 and blink:
                col = (60, 60, 255)
            cv2.rectangle(img, (int(sx), int(sy)), (int(sx + 28 * s), int(sy + 16 * s)), col, -1)
            cv2.rectangle(img, (int(sx), int(sy)), (int(sx + 28 * s), int(sy + 16 * s)), (20, 20, 20), 1)
        text_center(img, "DOR!", x0 + 92 * s + (LEVEL_DOR - 1) * 34 * s + 14 * s, y0 + 96 * s, 0.38 * s, (90, 90, 255), 1)
        best = self.scores.best("balon")
        if best:
            msg = f"REKOR {best}"
            tw = cv2.getTextSize(msg, FONT, 0.6 * s, 2)[0][0]
            text(img, msg, (self.w - tw - 16 * s, self.top + 34 * s), 0.6 * s, (220, 220, 220), 2)

    def _y_kotak_bawah(self):
        """Puncak kotak pesan paling bawah: kotak (tinggi 96*s) selesai tepat di atas area bantuan main.py."""
        return BATAS_BAWAH * self.h - 106 * ui_scale(self.w)

    def _kotak_pesan(self, img, y, judul, sub, col=(60, 200, 245), cincin=None):
        """Kotak pesan di tengah; cincin = 0..1 menggambar lingkaran kemajuan di sisi kanan, di dalam kotak."""
        s = ui_scale(self.w)
        tw = max(cv2.getTextSize(judul, FONT, 0.9 * s, 2)[0][0], cv2.getTextSize(sub, FONT, 0.6 * s, 1)[0][0])
        ruang = 70 * s if cincin is not None else 0.0
        bw, bh = tw + 60 * s + ruang, 96 * s
        x0 = self.w / 2 - bw / 2
        tx = self.w / 2 - ruang / 2
        campur_kotak(img, x0, y, x0 + bw, y + bh, (20, 15, 10), 0.85)
        cv2.rectangle(img, (int(x0), int(y)), (int(x0 + bw), int(y + bh)), col, max(2, int(2 * s)))
        text_center(img, judul, tx, y + 42 * s, 0.9 * s, (255, 255, 255), 2)
        text_center(img, sub, tx, y + 76 * s, 0.6 * s, (80, 220, 255), 1)
        if cincin is not None:
            games.progress_ring(img, (x0 + bw - 46 * s, y + bh / 2), 24 * s, cincin, col)

    def _jeda(self, img, now):
        self._kotak_pesan(img, self.h * 0.40, "WAJAHMU TIDAK TERLIHAT",
                          "Hadapkan wajah ke kamera - permainan berhenti sementara")

    def _tanpa_model(self, img):
        self._kotak_pesan(img, self._y_kotak_bawah(), "MODEL WAJAH TIDAK ADA",
                          "Game ini butuh face_landmarker.task - jalankan ./retrolens.sh on (diunduh otomatis)", (60, 60, 255))

    def _intro(self, img, now):
        s = ui_scale(self.w)
        w, h = self.w, self.h
        campur_kotak(img, 0, self.top, w, self.top + 0.20 * h, (20, 15, 10), 0.6)
        text_center(img, "KEPALA BALON", w / 2, self.top + 0.10 * h, 2.0 * s, (170, 110, 255), max(3, int(6 * s)))
        text_center(img, "Benda terbang ke wajahmu. Tiap kena, kepalamu menggembung... 5 kali = DOR!", w / 2,
                    self.top + 0.165 * h, 0.62 * s, (255, 255, 255), 2)
        cw, ch = 0.21 * w, 0.35 * h
        y0 = 0.30 * h
        for i, (judul, l1, l2) in enumerate((("GESER KEPALA", "untuk menghindar", "(merunduk juga bisa)"),
                                             ("BUKA MULUT", "untuk mengempiskan", f"(lalu jeda {int(JEDA_KEMPIS)} detik)"))):
            x0 = 0.03 * w if i == 0 else w - 0.03 * w - cw
            campur_kotak(img, x0, y0, x0 + cw, y0 + ch, (30, 25, 20), 0.82)
            cv2.rectangle(img, (int(x0), int(y0)), (int(x0 + cw), int(y0 + ch)), (170, 110, 255), max(2, int(2 * s)))
            cxx, cyy = x0 + cw / 2, y0 + ch * 0.36
            r = 0.05 * h
            if i == 0:
                sw = math.sin(now * 2.5) * cw * 0.22
                for gx in (-1, 1):
                    blend_circle(img, (cxx + gx * cw * 0.22, cyy), r, (150, 190, 240), 0.25)
                kepala_kartun(img, (cxx + sw, cyy), r)
                for gx in (-1, 1):
                    a = (int(cxx + gx * r * 1.4), int(cyy + r * 1.45))
                    b = (int(cxx + gx * r * 2.6), int(cyy + r * 1.45))
                    cv2.arrowedLine(img, a, b, (255, 255, 255), max(2, int(4 * s)), A, tipLength=0.35)
                px = x0 + cw * 0.02 + ((now * 0.45) % 1.0) * cw * 0.96
                blend_circle(img, (px, cyy - r * 1.35), r * 0.32, (255, 245, 235), 0.7)
            else:
                buka = int(now * 1.2) % 2 == 0
                kepala_kartun(img, (cxx, cyy), r * (1.15 if not buka else 1.0 + 0.15 * (1 - (now * 1.2) % 1.0)), buka=buka)
                if buka:
                    for j in range(4):
                        k = (now * 2 + j * 0.25) % 1.0
                        blend_circle(img, (cxx + (j - 1.5) * r * 0.25, cyy + r * (0.9 + 1.3 * k)), r * (0.12 + 0.2 * k),
                                     (250, 250, 250), 0.7 * (1 - k))
            text_center(img, judul, cxx, y0 + ch * 0.72, 0.8 * s, (170, 110, 255), 2)
            text_center(img, l1, cxx, y0 + ch * 0.84, 0.55 * s, (235, 235, 235), 1)
            text_center(img, l2, cxx, y0 + ch * 0.93, 0.5 * s, (200, 200, 200), 1)
        # status di bawah
        if not self.face_ok:
            return
        if self.face is None:
            self._kotak_pesan(img, self._y_kotak_bawah(), "HADAPKAN WAJAH KE KAMERA",
                              "Wajahmu harus terlihat jelas untuk mulai")
            return
        R = self._r_kepala()
        cv2.ellipse(img, (int(self.fc[0]), int(self.fc[1])), (int(R * 1.05), int(R * 1.3)), 0, 0, 360, (170, 110, 255),
                    max(2, int(3 * s)), A)
        if self.base is None:
            frac = 0.0 if self.calib_t is None else min(1.0, max(0.0, now - self.calib_t) / 1.0)
            self._kotak_pesan(img, self._y_kotak_bawah(), "TUTUP MULUT SEBENTAR...", "mengukur mulutmu", (170, 110, 255),
                              frac)
            return
        frac = 0.0 if self.open_since is None or not self.tutup_ok else min(1.0, max(0.0, now - self.open_since) / 0.35)
        self._kotak_pesan(img, self._y_kotak_bawah(), "BUKA MULUT LEBAR UNTUK MULAI!", "tahan sebentar sampai lingkaran penuh",
                          (90, 230, 120), frac)

    def _hasil(self, img):
        s = ui_scale(self.w)
        w, h = self.w, self.h
        redup(img, 0.45)
        text_center(img, "DOR! KEPALAMU MELETUS!", w / 2, h * 0.30, 1.4 * s, (170, 110, 255), max(3, int(4 * s)))
        text_center(img, f"SKOR: {self.score}", w / 2, h * 0.43, 1.6 * s, (0, 255, 255), max(3, int(4 * s)))
        text_center(img, f"bertahan {jam(self.gt)}  |  hindar {self.dodges}  |  bintang {self.stars}", w / 2, h * 0.52,
                    0.8 * s, (235, 235, 235), 2)
        if self.new_best:
            text_center(img, "REKOR BARU!", w / 2, h * 0.62, 1.1 * s, (80, 230, 80), max(2, int(3 * s)))
        else:
            text_center(img, f"TERBAIK: {self.scores.best('balon')}", w / 2, h * 0.62, 0.9 * s, (220, 220, 220), 2)
