"""Retrolens - BALAP DRONE (menu GAME): terbangkan drone balap mungil melewati gerbang-gerbang bercahaya.

MIRINGKAN TELAPAK ke kiri / kanan (seperti memutar setir) : drone memiring dan berbelok
NAIKKAN / TURUNKAN TANGAN                                 : drone terbang naik / turun
KEPALKAN TANGAN                                           : rem (melambat, membantu di tikungan tajam)
Posisi netral tangan (tegak, di ketinggian biasa) diukur saat SIAP. Tangan tidak terlihat = JEDA.

Lewat gerbang = poin + dorongan kecepatan; lewat TENGAH gerbang (lingkaran putus-putus) = SEMPURNA.
Titik-titik putih di depan drone = arah terbangmu; tanda + di gerbang berikutnya hijau kalau arahmu sudah pas.
Menabrak tanah, gedung, pohon, atau balon udara = jatuh sebentar, lalu terbang lagi dari gerbang terakhir.

Mode BALAPAN : 20 gerbang di lintasan yang selalu sama, kejar waktu tercepat (gerbang terlewat +3 detik).
Mode BEBAS   : gerbang tanpa akhir dan makin lama makin cepat. Baterai terus berkurang dan terisi lagi di
               setiap gerbang; habis = selesai.
Dunia digambar sendiri dengan proyeksi perspektif (langit, gunung, ladang, pohon, gedung, balon, awan);
kamera asli tampil kecil di kiri atas, lengkap dengan garis kemiringan tangan dan penunjuk sikap drone.
"""
import math
import random

import cv2
import numpy as np

import games
from games import Game, dim, text, text_center, ui_scale

# ===================== PENGATURAN =====================
GERBANG_BALAPAN = 20      # jumlah gerbang di mode BALAPAN
KECEPATAN = 24.0          # kecepatan terbang dasar (meter per detik)
KECEPATAN_MAKS = 40.0     # mode BEBAS: kecepatan bertambah di setiap gerbang sampai segini
TAMBAH_KECEPATAN = 0.6    # mode BEBAS: tambahan kecepatan per gerbang
MIRING_PENUH = 32         # derajat kemiringan telapak untuk belok paling tajam
MIRING_MATI = 5           # derajat: kemiringan sekecil ini diabaikan (supaya mudah terbang lurus)
TINGGI_PENUH = 0.15       # naik/turunkan tangan sejauh ini (x tinggi layar) = naik/turun paling cepat
TINGGI_MATI = 0.02        # gerakan naik/turun sekecil ini diabaikan
BELOK_MAKS = 62           # derajat per detik
NAIK_MAKS = 9.0           # meter per detik
JARI_GERBANG = 4.5        # meter: jari-jari lubang gerbang (makin besar makin mudah)
JARI_SEMPURNA = 1.7       # meter: lewat sedekat ini dari tengah gerbang = SEMPURNA
PENALTI_LEWAT = 3.0       # BALAPAN: detik tambahan kalau gerbang terlewat
PENALTI_JATUH = 2.0       # BALAPAN: detik tambahan kalau jatuh
BATERAI_DETIK = 13.0      # BEBAS: baterai penuh habis setelah sekian detik
ISI_GERBANG = 0.30        # BEBAS: isi baterai per gerbang (SEMPURNA: x1,6)
KURANG_JATUH = 0.25       # BEBAS: baterai berkurang segini kalau jatuh
REM = True                # kepalkan tangan = rem
SEED_BALAPAN = 2026       # lintasan BALAPAN selalu sama (ganti angkanya untuk lintasan lain)
# ======================================================

A_ = cv2.LINE_AA
NEAR = 1.0                # meter: bidang potong dekat kamera
JAUH = 330.0              # meter: jarak pandang
POHON_JAUH = 230.0
KABUT0, KABUT1 = 80.0, 320.0
_JAUH_JENIS = {"pohon": 230.0, "awan": 520.0, "gedung": 300.0}
JARAK_KAMERA, TINGGI_KAMERA, TUNDUK = 8.5, 3.0, math.radians(9)
MIRING_DRONE = 38.0       # derajat kemiringan drone saat belok penuh
R_DRONE = 0.55            # meter: jari-jari tabrak drone
MATAHARI = np.array([math.sin(math.radians(32)) * math.cos(math.radians(24)), math.sin(math.radians(24)),
                     math.cos(math.radians(32)) * math.cos(math.radians(24))])

LANGIT = [(0.0, (238, 228, 214)), (0.05, (240, 212, 170)), (0.16, (236, 190, 125)), (0.4, (214, 150, 70)),
          (1.0, (170, 100, 35))]                       # (jarak dari cakrawala x tinggi layar, warna BGR)
TANAH = (78, 162, 98)
KABUT = (222, 222, 210)
LADANG = [(70, 178, 112), (52, 146, 82), (98, 196, 206), (72, 124, 160), (92, 204, 150), (62, 168, 140),
          (110, 205, 225)]
GEDUNG = [(208, 206, 214), (165, 182, 212), (186, 160, 132), (150, 152, 168), (125, 178, 228), (205, 190, 160)]
BALON = [((60, 60, 228), (40, 208, 250)), ((222, 140, 52), (250, 250, 250)), ((160, 80, 205), (60, 200, 255)),
         ((60, 172, 60), (238, 238, 238)), ((40, 140, 250), (230, 120, 60))]
ORANYE = (30, 140, 255)
EMAS = (60, 215, 255)
CYAN = (255, 230, 120)


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def _mix(c1, c2, t):
    t = min(1.0, max(0.0, t))
    return (int(c1[0] + (c2[0] - c1[0]) * t), int(c1[1] + (c2[1] - c1[1]) * t), int(c1[2] + (c2[2] - c1[2]) * t))


def _shade(c, k):
    return (min(255, int(c[0] * k)), min(255, int(c[1] * k)), min(255, int(c[2] * k)))


def _ip(p):
    return int(round(p[0])), int(round(p[1]))


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _arah(psi):
    return np.array([math.sin(psi), 0.0, math.cos(psi)])


def _teks(img, s, org, scale, col, thick=1):
    thick = max(2, thick)  # OpenCV 5: teks tebal 1 lebih sempit dari tebal >= 2, garis tepinya jadi bergeser (bayangan ganda)
    x, y = int(org[0]), int(org[1])
    cv2.putText(img, s, (x + 1, y + 2), cv2.FONT_HERSHEY_SIMPLEX, scale, (20, 20, 20), thick + 3, A_)
    cv2.putText(img, s, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, col, thick, A_)


def _teks_tengah(img, s, cx, y, scale, col, thick=1):
    tw = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)[0][0]
    _teks(img, s, (cx - tw / 2, y), scale, col, thick)


def _muat(s, scale, thick, maxw):
    """Skala teks yang diperkecil seperlunya agar lebarnya tidak melebihi maxw piksel."""
    tw = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)[0][0]
    return scale * min(1.0, maxw / max(1, tw))


def _panel(img, x0, y0, x1, y1, a=0.45, col=28):
    """Kotak gelap setengah tembus (satu operasi OpenCV, jauh lebih cepat dari blend_rect)."""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1)), min(h, int(y1))
    if x1 > x0 and y1 > y0:
        roi = img[y0:y1, x0:x1]
        cv2.convertScaleAbs(roi, dst=roi, alpha=1 - a, beta=col * a)


def _waktu(t):
    t = max(0.0, t)
    return f"{int(t // 60):02d}:{t % 60:04.1f}"


def _waktu2(t):
    t = max(0.0, t)
    return f"{int(t // 60):02d}:{t % 60:05.2f}"


def _profil(rng, n, kasar):
    """Garis punggung gunung melingkar 360 derajat (n titik), nilai 0..1."""
    x = np.linspace(0, 2 * math.pi, n, endpoint=False)
    y = np.zeros(n)
    for k, a in ((2, 1.0), (3, 0.6), (5, 0.45), (9, 0.25 * kasar), (17, 0.12 * kasar)):
        y += a * np.sin(k * x + rng.uniform(0, 6.3)) * rng.uniform(0.6, 1.0)
    y -= y.min()
    return y / max(1e-6, y.max())


# Model drone (meter, x kanan, y atas, z depan): disusun sekali, diubah bersama tiap frame
_S = 1.25
_ROTOR = [(x * _S, y * _S, z * _S) for x, y, z in ((-0.42, 0.03, 0.34), (0.42, 0.03, 0.34), (-0.42, 0.03, -0.34),
                                                    (0.42, 0.03, -0.34))]


def _model():
    pts, idx = [], {}

    def add(name, arr):
        idx[name] = len(pts)
        pts.extend(arr)

    ring16 = np.linspace(0, 2 * math.pi, 16, endpoint=False)
    add("rotor", _ROTOR)
    add("hub", [(0.0, 0.02 * _S, 0.0)])
    add("bot", [(math.cos(a) * 0.17 * _S, -0.07 * _S, math.sin(a) * 0.25 * _S) for a in ring16])
    add("top", [(math.cos(a) * 0.156 * _S, 0.07 * _S, math.sin(a) * 0.23 * _S) for a in ring16])
    add("dome", [(math.cos(a) * 0.09 * _S, 0.12 * _S, -0.02 * _S + math.sin(a) * 0.12 * _S)
                 for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)])
    add("hl", [(-0.04 * _S, 0.14 * _S, -0.06 * _S)])
    add("eye", [(0.0, 0.0, 0.27 * _S)])
    ring14 = np.linspace(0, 2 * math.pi, 14, endpoint=False)
    g = []
    for cx_, cy_, cz_ in _ROTOR:
        g += [(cx_ + math.cos(a) * 0.2 * _S, cy_ + 0.03 * _S, cz_ + math.sin(a) * 0.2 * _S) for a in ring14]
    add("guard", g)
    return np.array(pts, np.float64), idx


_MODEL, _IDX = _model()


# ---------------------------------------------------------------------
# Gambar kecil: telapak tangan (petunjuk), ikon menu
# ---------------------------------------------------------------------

def gambar_telapak(img, wrist, size, ang_deg, warna=(255, 255, 255), garis=(40, 40, 40)):
    """Telapak tangan sederhana (pergelangan di 'wrist', jari ke atas), diputar ang_deg searah jarum jam."""
    a = math.radians(ang_deg)
    ca, sa = math.cos(a), math.sin(a)

    def P(x, y):
        return int(wrist[0] + (x * ca - y * sa) * size), int(wrist[1] + (x * sa + y * ca) * size)

    th = max(2, int(0.16 * size))
    jari = [((-0.3, -0.92), (-0.36, -1.42)), ((-0.1, -0.98), (-0.11, -1.58)), ((0.1, -0.98), (0.12, -1.55)),
            ((0.29, -0.9), (0.36, -1.32))]
    jempol = ((-0.36, -0.45), (-0.78, -0.86))
    for lw, col in ((th + max(2, th // 3), garis), (th, warna)):
        for b, t_ in jari + [jempol]:
            cv2.line(img, P(*b), P(*t_), col, lw, A_)
        poly = np.array([P(-0.42, -0.1), P(0.38, -0.1), P(0.42, -0.95), P(-0.42, -0.95)], np.int32)
        if col is garis:
            cv2.polylines(img, [poly], True, col, max(2, th // 3) * 2, A_)
        cv2.fillPoly(img, [poly], col, A_)
    cv2.line(img, P(-0.2, 0.0), P(0.2, 0.0), garis, max(1, th // 3), A_)


def ikon(img, c, r):
    x, y = c
    t = max(1, r // 8)

    def P(dx, dy):
        return int(x + dx * r), int(y + dy * r)

    cv2.ellipse(img, P(0, -0.05), (int(r * 0.95), int(r * 0.95)), 0, 195, 345, (0, 140, 255), t * 3, A_)
    cv2.ellipse(img, P(0, -0.05), (int(r * 0.95), int(r * 0.95)), 0, 195, 345, EMAS, t + 1, A_)
    rot = [(-0.58, -0.02), (0.58, -0.02), (-0.66, 0.5), (0.66, 0.5)]
    for dx, dy in rot:
        cv2.line(img, P(0, 0.25), P(dx, dy), (60, 60, 72), t + 2, A_)
    for dx, dy in rot:
        cv2.ellipse(img, P(dx, dy), (int(r * 0.3), int(r * 0.11)), 0, 0, 360, CYAN, max(1, t), A_)
        cv2.line(img, P(dx - 0.24, dy), P(dx + 0.24, dy), (230, 230, 230), max(1, t), A_)
    cv2.ellipse(img, P(0, 0.25), (int(r * 0.3), int(r * 0.2)), 0, 0, 360, ORANYE, -1, A_)
    cv2.ellipse(img, P(0, 0.25), (int(r * 0.3), int(r * 0.2)), 0, 0, 360, (30, 40, 60), max(1, t // 2), A_)
    cv2.circle(img, P(0, 0.3), max(2, int(r * 0.09)), (40, 30, 30), -1, A_)
    cv2.circle(img, P(-0.03, 0.27), max(1, int(r * 0.03)), (255, 255, 255), -1, A_)


games.IKON["DRONE"] = ikon


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class Drone(Game):
    NAME = "DRONE"
    HELP = ["BALAP DRONE: miringkan telapak = belok | naikkan/turunkan tangan = naik/turun | kepal = rem",
            "Lewat tengah gerbang = SEMPURNA + lebih cepat | jangan menabrak tanah, gedung, pohon, dan balon"]
    TOAST = "BALAP DRONE: miringkan telapak untuk belok, naik-turunkan tangan untuk terbang naik-turun"

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.mode = "BALAPAN"
        self.cal_ang, self.cal_y = 0.0, 0.55
        self.pip = None
        self._langit_cache = {}
        self._mask_cache = {}
        self._reset_input()
        self._buat_dunia("BALAPAN")
        self.state, self.t_state = "pilih", 0.0

    # ------------------------------------------------------------ alur
    def enter(self, now):
        self._reset_input()
        self._buat_dunia(self.mode)
        self.state, self.t_state = "pilih", now

    def buttons(self, w, h):
        if self.state == "pilih":
            return self.center_buttons(["DRONE:BALAPAN", "DRONE:BEBAS"], w, h, 0.65, bw=300, bh=64)
        if self.state == "selesai" and self.now - self.t_state > 0.8:
            return self.center_buttons(["DRONE:MAIN LAGI", "DRONE:GANTI MODE"], w, h, 0.76, bw=290, bh=60)
        return []

    def click(self, label, now):
        if label in ("DRONE:BALAPAN", "DRONE:BEBAS"):
            self._mulai(label.split(":")[1], now)
        elif label == "DRONE:MAIN LAGI":
            self._mulai(self.mode, now)
        elif label == "DRONE:GANTI MODE":
            self._buat_dunia(self.mode)
            self.state, self.t_state = "pilih", now

    def _mulai(self, mode, now):
        self.sfx("pilih")
        self._buat_dunia(mode)
        self.state, self.t_state = "siap", now
        self.kal_prog, self.kal_buf, self.siap_fase, self.t_fase = 0.0, [], 0, now

    # ------------------------------------------------------------ dunia
    def _reset_input(self):
        self.raw = None            # (sudut, tinggi) mentah terakhir
        self.sm = None             # dihaluskan
        self.last_seen = -99.0
        self.last_palm = None
        self.hand = None           # titik tangan terakhir (untuk gambar kecil)
        self.kepal_t = 0.0
        self.rem = False
        self.cmd_roll = self.cmd_naik = 0.0
        self.ada = False

    def _kec_dasar(self, k=None):
        if self.mode == "BALAPAN":
            return KECEPATAN
        k = self.passed if k is None else k
        return min(KECEPATAN_MAKS, KECEPATAN - 3 + TAMBAH_KECEPATAN * k)

    def _buat_dunia(self, mode):
        self.mode = mode
        seed = SEED_BALAPAN if mode == "BALAPAN" else random.randrange(1 << 30)
        self.rng = random.Random(seed)
        self.seed = seed
        self.now = getattr(self, "now", 0.0)
        self.obj, self.gates = [], []
        self.V = np.zeros((1, 3))
        self.dirty = True
        self.gen_p = np.array([0.0, 8.0, 0.0])
        self.gen_psi = 0.0
        # drone
        self.pos = np.array([0.0, 8.0, 0.0])
        self.yaw, self.bank, self.vy, self.nose = 0.0, 0.0, 0.0, 0.0
        self.speed, self.boost = 0.0, 0.0
        self.cam_yaw, self.cam_roll = 0.0, 0.0
        self.cam_pos = self.pos - _arah(0.0) * JARAK_KAMERA + np.array([0.0, TINGGI_KAMERA, 0.0])
        self.next_gate = 0
        self.passed = self.perfect = self.missed = self.crashes = 0
        self.streak = self.best_streak = 0
        self.score = 0
        self.battery = 1.0
        self.waktu = 0.0
        self.penalti = 0.0
        self.top_speed = 0.0
        self.crash_t = None
        self.inv_until = 0.0
        self.shake_until = self.flash_until = 0.0
        self.flash_col = (255, 255, 255)
        self.jauh_t = 0.0
        self.last_d = None
        self.hasil = None
        self.new_best = False
        self.popups, self.parts = [], []
        self.jeda = False
        self.t_main = 0.0
        self.drone_scr = None
        self.mountain = (_profil(self.rng, 240, 1.0), _profil(self.rng, 240, 1.6))
        self._pemandangan(np.array([0.0, 0.0, -40.0]), 0.0, 80.0, awal=True)
        n = GERBANG_BALAPAN if mode == "BALAPAN" else 7
        for _ in range(n):
            self._segmen()

    def _tambah(self, jenis, v, **kw):
        o = dict(jenis=jenis, v=np.asarray(v, np.float64), **kw)
        self.obj.append(o)
        self.dirty = True
        return o

    def _segmen(self):
        rng = self.rng
        k = len(self.gates)
        sulit = 0.8 if self.mode == "BALAPAN" else min(1.0, 0.25 + k / 18)
        spd = self._kec_dasar(k)
        if k == 0:
            dpsi, dy, L = 0.0, 0.5, 52.0
        else:
            L = rng.uniform(58, 70) * spd / KECEPATAN
            maks = 16 + 26 * sulit
            if rng.random() < 0.2:
                dpsi = rng.uniform(-5, 5)
            else:
                dpsi = rng.choice((-1, 1)) * rng.uniform(10, maks)
            psi_deg = math.degrees(self.gen_psi)
            if abs(psi_deg + dpsi) > 75:  # jangan terus berputar ke satu arah
                dpsi = -math.copysign(abs(dpsi), psi_deg)
            dy = rng.uniform(-1, 1) * (2 + 5 * sulit) if k > 1 else rng.uniform(-1.5, 1.5)
        dps = math.radians(dpsi)
        chord = self.gen_psi + dps / 2
        p0 = self.gen_p.copy()
        p1 = p0 + _arah(chord) * L
        p1[1] = min(24.0, max(4.5, p0[1] + dy))
        psi1 = self.gen_psi + dps
        self.gen_p, self.gen_psi = p1, psi1
        g = self._tambah("gerbang", self._v_gerbang(p1, psi1), idx=k, pos=p1.copy(), psi=psi1,
                         finis=(self.mode == "BALAPAN" and k == GERBANG_BALAPAN - 1), L=L)
        self.gates.append(g)
        self._pemandangan(p0, chord, L, k=k, p1=p1, sulit=sulit, turn=dpsi)
        return g

    def _v_gerbang(self, G, psi):
        u = np.array([math.cos(psi), 0.0, -math.sin(psi)])
        n = _arah(psi)
        up = np.array([0.0, 1.0, 0.0])
        t = np.linspace(0, 2 * math.pi, 25)[:-1]
        ring = G + JARI_GERBANG * (np.cos(t)[:, None] * u + np.sin(t)[:, None] * up)
        t2 = np.linspace(0, 2 * math.pi, 17)[:-1]
        inner = G + JARI_SEMPURNA * (np.cos(t2)[:, None] * u + np.sin(t2)[:, None] * up)
        ground = np.array([G[0], 0.0, G[2]])
        t3 = np.linspace(0, 2 * math.pi, 11)[:-1]
        shadow = ground + JARI_GERBANG * np.cos(t3)[:, None] * u + 0.8 * np.sin(t3)[:, None] * n
        return np.vstack([G[None], ring, inner, (G - up * JARI_GERBANG)[None], ground[None], shadow])

    def _pemandangan(self, p0, psi, L, k=-1, p1=None, sulit=0.0, turn=0.0, awal=False):
        """Pohon, ladang, gedung, balon, dan awan di sekitar satu ruas lintasan."""
        rng = self.rng
        f = _arah(psi)
        side = np.array([math.cos(psi), 0.0, -math.sin(psi)])
        base = np.array([p0[0], 0.0, p0[2]])

        def titik(along, lat):
            return base + f * along + side * lat

        n_pohon = 14 if awal else 8
        for _ in range(n_pohon):
            lat = rng.choice((-1, 1)) * rng.uniform(11, 95)
            P = titik(rng.uniform(0, L), lat)
            hgt = rng.uniform(5, 11)
            r = hgt * rng.uniform(0.28, 0.36)
            self._tambah("pohon", [P, P + [0, hgt * 0.22, 0], P + [0, hgt, 0]], r=r,
                         col=rng.choice([(48, 120, 52), (40, 104, 60), (60, 134, 46), (52, 126, 80)]))
        for _ in range(3 if not awal else 5):
            lat = rng.choice((-1, 1)) * rng.uniform(14, 110)
            C = titik(rng.uniform(-10, L + 10), lat)
            a = rng.uniform(0, math.pi)
            hw, hd = rng.uniform(12, 30), rng.uniform(10, 24)
            ca, sa = math.cos(a), math.sin(a)
            corners = [C + [ca * x - sa * z, 0.0, sa * x + ca * z] for x, z in ((-hw, -hd), (hw, -hd), (hw, hd),
                                                                              (-hw, hd))]
            self._tambah("ladang", [C] + corners, col=rng.choice(LADANG))
        if not awal and rng.random() < 0.9:
            C = titik(rng.uniform(0, L), rng.uniform(-150, 150)) + [0, rng.uniform(55, 85), 0]
            self._tambah("awan", [C], r=rng.uniform(9, 16), seed=rng.randrange(1000))
        if awal:
            self._tambah("landasan", [np.array([0.0, 0.0, 0.0])] +
                         [np.array([x, 0.02, z]) for x, z in ((-3, -3), (3, -3), (3, 3), (-3, 3))])
            return
        # gedung: pemandangan agak jauh + kadang tiang rintangan dekat gerbang / di sisi dalam tikungan
        if rng.random() < 0.75:
            lat = rng.choice((-1, 1)) * rng.uniform(22, 70)
            self._gedung(titik(rng.uniform(0, L), lat), rng.uniform(14, 40))
        if k >= 2 and rng.random() < 0.35 + 0.4 * sulit:
            sisi = -1 if turn > 0 else 1  # sisi dalam tikungan berikutnya
            if rng.random() < 0.5:
                sisi = rng.choice((-1, 1))
            P = titik(L * rng.uniform(0.35, 0.7), sisi * rng.uniform(9.5, 15))
            self._gedung(P, rng.uniform(26, 42), sempit=True)
        if k >= 3 and rng.random() < 0.3 + 0.45 * sulit:
            # balon udara di tengah ruas: dekat garis lurus antar gerbang (minta sedikit menghindar)
            mid = p0 + (p1 - p0) * rng.uniform(0.45, 0.6)
            r_b = 3.0
            off = (r_b + 1.4 + rng.uniform(0.0, 2.5)) * rng.choice((-1, 1))
            if self.mode == "BEBAS" and k > 10 and rng.random() < 0.3:
                off = rng.uniform(-1.0, 1.0)  # tepat di jalur: harus menghindar
            C = mid + side * off + [0, rng.uniform(-2.0, 2.5), 0]
            C[1] = max(r_b + 3, C[1])
            self._tambah("balon", [C, C - [0, r_b * 1.6, 0]], r=r_b, col=rng.choice(BALON), y0=C[1],
                         ph=rng.uniform(0, 6.3))

    def _gedung(self, P, H, sempit=False):
        rng = self.rng
        hx = rng.uniform(3, 5) if sempit else rng.uniform(5, 11)
        hz = rng.uniform(3, 5) if sempit else rng.uniform(5, 11)
        x, z = P[0], P[2]
        b = [[x - hx, 0, z - hz], [x + hx, 0, z - hz], [x + hx, 0, z + hz], [x - hx, 0, z + hz]]
        t = [[c[0], H, c[2]] for c in b]
        self._tambah("gedung", [[x, H / 2, z]] + b + t, hx=hx, hz=hz, H=H, col=rng.choice(GEDUNG),
                     lampu=H > 28 or sempit, lantai=rng.choice((3, 4, 5)))

    def _rapikan(self):
        """BEBAS: buang benda yang sudah jauh di belakang."""
        if self.mode != "BEBAS" or len(self.obj) < 260:
            return
        f = _arah(self.yaw)
        keep = []
        for o in self.obj:
            d = o["v"][0] - self.pos
            if o["jenis"] == "gerbang" and o["idx"] >= self.next_gate - 1:
                keep.append(o)
            elif o["jenis"] != "gerbang" and d[0] * f[0] + d[2] * f[2] > -120:
                keep.append(o)
        self.obj = keep
        self.dirty = True

    def _bangun_V(self):
        i = 0
        for o in self.obj:
            o["i0"] = i
            i += len(o["v"])
        self.V = np.vstack([o["v"] for o in self.obj]) if self.obj else np.zeros((1, 3))
        self.anc = np.array([o["i0"] for o in self.obj], np.int64)
        self.maxz = np.array([_JAUH_JENIS.get(o["jenis"], JAUH) for o in self.obj])
        self.dirty = False

    # ------------------------------------------------------------ masukan tangan
    def _baca_tangan(self, hands, now, dt, h):
        cand = []
        for p in hands:
            s = max(1.0, _dist(p[0], p[9]))
            c = (sum(p[i][0] for i in (0, 5, 9, 13, 17)) / 5, sum(p[i][1] for i in (0, 5, 9, 13, 17)) / 5)
            ang = math.degrees(math.atan2(p[9][0] - p[0][0], -(p[9][1] - p[0][1])))
            if c[1] > 0.93 * h or abs(ang) > 100:  # tangan istirahat di bawah / menunjuk ke bawah: abaikan
                continue
            sc = s
            if self.last_palm is not None:
                sc -= 0.6 * _dist(c, self.last_palm) / max(1.0, 0.25 * h) * s
            cand.append((sc, p, c, ang, s))
        if not cand:
            self.ada = False
            return
        _, p, c, ang, s = max(cand, key=lambda z: z[0])
        folded = sum(_dist(p[tip], p[0]) < _dist(p[pip], p[0]) for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18)))
        self.kepal_t = min(0.3, self.kepal_t + dt) if folded >= 3 else max(0.0, self.kepal_t - dt)
        if self.kepal_t >= 0.12:
            self.rem = True
        elif self.kepal_t <= 0.02:
            self.rem = False
        raw = (ang, c[1] / h)
        if self.sm is None or now - self.last_seen > 0.5:
            self.sm = raw
        else:
            k = 1 - math.exp(-max(dt, 1e-3) / 0.09)
            self.sm = (self.sm[0] + (raw[0] - self.sm[0]) * k, self.sm[1] + (raw[1] - self.sm[1]) * k)
        self.raw = raw
        self.last_seen = now
        self.last_palm = c
        self.hand = p
        self.ada = True

    def _perintah(self, now):
        """Ubah sudut & tinggi tangan (dihaluskan) jadi perintah belok dan naik (-1..1)."""
        if self.sm is None or now - self.last_seen > 0.25:
            self.cmd_roll = self.cmd_naik = 0.0
            return
        d = self.sm[0] - self.cal_ang
        r = 0.0 if abs(d) < MIRING_MATI else math.copysign(min(1.0, (abs(d) - MIRING_MATI) /
                                                                  (MIRING_PENUH - MIRING_MATI)), d)
        e = self.cal_y - self.sm[1]
        a = 0.0 if abs(e) < TINGGI_MATI else math.copysign(min(1.0, (abs(e) - TINGGI_MATI) /
                                                                  (TINGGI_PENUH - TINGGI_MATI)), e)
        self.cmd_roll = r * (0.45 + 0.55 * abs(r))
        self.cmd_naik = a * (0.45 + 0.55 * abs(a))

    # ------------------------------------------------------------ update
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self.now = now
        dt = min(max(dt, 0.0), 0.05)
        self._baca_tangan(hands, now, dt, h)
        self._perintah(now)
        hilang = now - self.last_seen
        if self.state == "siap":
            self._siap(now, dt)
        elif self.state == "main":
            self.jeda = hilang > 0.45 and self.crash_t is None
            if not self.jeda:
                self._terbang(now, dt)
        if self.state in ("pilih", "siap", "selesai"):
            self._melayang(now, dt)
        self._ikuti_kamera(now, dt)
        self._update_efek(now, dt)

    def _siap(self, now, dt):
        if self.siap_fase == 0:
            if self.ada and self.raw is not None:
                self.kal_prog = min(1.0, self.kal_prog + dt / 1.3)
                self.kal_buf.append(self.raw)
                self.kal_buf = self.kal_buf[-40:]
            else:
                self.kal_prog = max(0.0, self.kal_prog - dt * 0.7)
            if self.kal_prog >= 1.0:
                angs = sorted(a for a, _ in self.kal_buf[-25:])
                ys = sorted(y for _, y in self.kal_buf[-25:])
                self.cal_ang = max(-25.0, min(25.0, angs[len(angs) // 2]))
                self.cal_y = max(0.22, min(0.8, ys[len(ys) // 2]))
                self.sm = (self.cal_ang, self.cal_y)
                self.siap_fase, self.t_fase = 1, now
                self.sfx("hitung")
        elif self.siap_fase == 1 and now - self.t_fase > 0.9:
            self.state, self.t_state, self.t_main = "main", now, now
            self.speed = self._kec_dasar() * 0.7
            self.sfx("lempar")

    def _melayang(self, now, dt):
        """Drone melayang di tempat (menu, siap, selesai). Saat siap, miringnya mengikuti tangan."""
        tgt = self.cmd_roll * MIRING_DRONE if self.state == "siap" else 6 * math.sin(now * 0.9)
        self.bank += (tgt - self.bank) * (1 - math.exp(-dt / 0.14))
        if self.state == "selesai":
            self.speed *= math.exp(-dt / 0.8)
            self.pos += _arah(self.yaw) * self.speed * dt
            self.pos[1] += (max(6.0, self.pos[1]) - self.pos[1]) * (1 - math.exp(-dt / 0.5))
        self.nose = 4 * math.sin(now * 1.3)

    def _terbang(self, now, dt):
        if self.crash_t is not None:
            k = now - self.crash_t
            self.bank += 540 * dt
            self.pos[1] = max(0.3, self.pos[1] - (4 + 12 * k) * dt)
            self.pos += _arah(self.yaw) * self.speed * 0.3 * dt
            self.speed *= math.exp(-dt / 0.4)
            if k > 1.1:
                self._muncul_lagi(now)
            self._waktu_jalan(dt)
            return
        t_bank = self.cmd_roll * MIRING_DRONE
        self.bank += (t_bank - self.bank) * (1 - math.exp(-dt / 0.14))
        self.yaw = _wrap(self.yaw + math.radians(BELOK_MAKS) * (self.bank / MIRING_DRONE) * dt)
        self.vy += (self.cmd_naik * NAIK_MAKS - self.vy) * (1 - math.exp(-dt / 0.18))
        base = self._kec_dasar()
        tgt = base * (0.55 if (self.rem and REM) else 1.0) + self.boost
        ramp = min(1.0, (now - self.t_main) / 1.0) if now - self.t_main < 1.0 else 1.0
        self.speed += (tgt * ramp - self.speed) * (1 - math.exp(-dt / 0.55))
        self.boost = max(0.0, self.boost - 4.0 * dt)
        self.top_speed = max(self.top_speed, self.speed)
        self.nose = -6 - 8 * (self.speed / KECEPATAN - 0.7) + 14 * self.vy / NAIK_MAKS
        p0 = self.pos.copy()
        self.pos = self.pos + np.array([math.sin(self.yaw) * self.speed, self.vy, math.cos(self.yaw) * self.speed]) * dt
        if self.pos[1] > 42:
            self.pos[1], self.vy = 42.0, min(self.vy, 0.0)
        self._cek_gerbang(p0, self.pos, now)
        if self.state != "main":
            return
        self._cek_tabrak(now)
        self._cek_jalur(now, dt)
        self._waktu_jalan(dt)
        if self.mode == "BEBAS":
            while len(self.gates) < self.next_gate + 7:
                self._segmen()
            if int(now * 2) != int((now - dt) * 2):
                self._rapikan()

    def _waktu_jalan(self, dt):
        self.waktu += dt
        if self.mode == "BEBAS" and self.state == "main":
            self.battery -= dt / BATERAI_DETIK
            if self.battery <= 0:
                self.battery = 0.0
                self._selesai(self.now, menang=False)

    def _cek_gerbang(self, p0, p1, now):
        if self.next_gate >= len(self.gates):
            return
        g = self.gates[self.next_gate]
        G, n = g["pos"], _arah(g["psi"])
        s0, s1 = float(np.dot(p0 - G, n)), float(np.dot(p1 - G, n))
        if s0 < 0 <= s1:
            t = -s0 / (s1 - s0)
            X = p0 + (p1 - p0) * t - G
            u = np.array([math.cos(g["psi"]), 0.0, -math.sin(g["psi"])])
            lat, ver = float(np.dot(X, u)), float(X[1])
            d = math.hypot(lat, ver)
            if d <= JARI_GERBANG:
                self._lewat(g, d, now)
            elif abs(lat) < 60:
                self._terlewat(g, now)

    def _lewat(self, g, d, now):
        perf = d <= JARI_SEMPURNA
        self.passed += 1
        self.next_gate += 1
        self.streak += 1
        self.best_streak = max(self.best_streak, self.streak)
        self.boost = 9.0 if perf else 5.0
        self.jauh_t, self.last_d = 0.0, None
        w, h = self.w, self.h
        s = ui_scale(w)
        if perf:
            self.perfect += 1
            self.sfx("bintang")
        else:
            self.sfx("pantul")
        if self.mode == "BEBAS":
            pts = 100 + (150 if perf else 0) + 25 * min(self.streak - 1, 10)
            self.score += pts
            self.battery = min(1.0, self.battery + ISI_GERBANG * (1.6 if perf else 1.0))
            self._popup(f"+{pts}", w / 2, h * 0.36, (255, 255, 255), 1.2)
        msg = "SEMPURNA!" if perf else "GERBANG!"
        self._popup(msg, w / 2, h * 0.29, EMAS if perf else (255, 255, 255), 1.5 if perf else 1.1)
        if self.streak >= 3 and self.streak % 3 == 0:
            self._popup(f"BERUNTUN x{self.streak}", w / 2, h * 0.43, (120, 255, 160), 1.0)
            self.sfx("combo")
        # percikan cincin dari tengah layar
        col = EMAS if perf else CYAN
        for i in range(36 if perf else 22):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(0.35, 0.8) * h
            self.parts.append([w / 2 + math.cos(a) * 0.12 * h, h * 0.45 + math.sin(a) * 0.12 * h, math.cos(a) * sp,
                               math.sin(a) * sp, now, random.uniform(0.4, 0.8),
                               random.choice([col, (255, 255, 255)]), random.uniform(3, 7) * s, 0.0])
        if self.mode == "BALAPAN" and self.next_gate >= len(self.gates):
            self._selesai(now, menang=True)

    def _terlewat(self, g, now):
        self.missed += 1
        self.next_gate += 1
        self.streak = 0
        self.jauh_t, self.last_d = 0.0, None
        self.sfx("lewat")
        if self.mode == "BALAPAN":
            self.penalti += PENALTI_LEWAT
            self._popup(f"TERLEWAT  +{PENALTI_LEWAT:.0f} DTK", self.w / 2, self.h * 0.3, (90, 90, 255), 1.1)
            if self.next_gate >= len(self.gates):
                self._selesai(now, menang=True)
        else:
            self._popup("TERLEWAT", self.w / 2, self.h * 0.3, (90, 90, 255), 1.1)

    def _cek_tabrak(self, now):
        if now < self.inv_until:
            return
        if self.pos[1] < 0.45:
            self._jatuh(now, "MENABRAK TANAH!")
            return
        P = self.pos
        if self.dirty:
            self._bangun_V()
        dd = np.abs(self.V[self.anc] - P)
        near = np.nonzero((dd[:, 0] < 20) & (dd[:, 2] < 20))[0]
        for i in near:
            o = self.obj[i]
            j = o["jenis"]
            if j == "gedung":
                c = o["v"][0]
                if (abs(P[0] - c[0]) < o["hx"] + R_DRONE and abs(P[2] - c[2]) < o["hz"] + R_DRONE
                        and P[1] < o["H"] + R_DRONE):
                    self._jatuh(now, "MENABRAK GEDUNG!")
                    return
            elif j == "balon":
                if np.linalg.norm(P - o["v"][0]) < o["r"] * 0.92 + R_DRONE:
                    self._jatuh(now, "MENABRAK BALON!")
                    return
            elif j == "pohon":
                g = o["v"][0]
                if P[1] < o["v"][2][1] and math.hypot(P[0] - g[0], P[2] - g[2]) < o["r"] * 0.6 + R_DRONE:
                    self._jatuh(now, "MENABRAK POHON!")
                    return

    def _cek_jalur(self, now, dt):
        """Terbang terlalu jauh dari gerbang berikutnya (dan makin jauh) = keluar jalur, terbang lagi."""
        if self.next_gate >= len(self.gates):
            return
        g = self.gates[self.next_gate]
        d = float(np.linalg.norm(g["pos"] - self.pos))
        if self.last_d is not None and d > g["L"] + 40 and d > self.last_d:
            self.jauh_t += dt
        else:
            self.jauh_t = max(0.0, self.jauh_t - dt)
        self.last_d = d
        if self.jauh_t > 1.6:
            self._jatuh(now, "KELUAR JALUR!", ledak=False)

    def _jatuh(self, now, sebab, ledak=True):
        self.crash_t = now
        self.crashes += 1
        self.streak = 0
        self.jauh_t, self.last_d = 0.0, None
        self.shake_until = now + (0.45 if ledak else 0.0)
        self.flash_until, self.flash_col = now + 0.14, (90, 120, 255)
        self.sfx("ledak" if ledak else "salah")
        w, h = self.w, self.h
        self._popup(sebab, w / 2, h * 0.3, (90, 90, 255), 1.3)
        if self.mode == "BALAPAN":
            self.penalti += PENALTI_JATUH
            self._popup(f"+{PENALTI_JATUH:.0f} DTK", w / 2, h * 0.37, (90, 90, 255), 1.0)
        else:
            self.battery = max(0.0, self.battery - KURANG_JATUH)
            self._popup(f"BATERAI -{int(KURANG_JATUH * 100)}%", w / 2, h * 0.37, (90, 90, 255), 1.0)
        if ledak and self.drone_scr is not None:
            x, y, k = self.drone_scr
            s = ui_scale(w)
            for i in range(40):
                a = random.uniform(0, 2 * math.pi)
                sp = random.uniform(0.15, 0.7) * h
                self.parts.append([x, y, math.cos(a) * sp, math.sin(a) * sp - 0.2 * h, now, random.uniform(0.4, 0.9),
                                   random.choice([(0, 200, 255), (0, 120, 255), (255, 255, 255), (60, 60, 70)]),
                                   random.uniform(3, 8) * s, 1.4 * h])

    def _muncul_lagi(self, now):
        self.crash_t = None
        if self.mode == "BEBAS" and self.battery <= 0:
            self._selesai(now, menang=False)
            return
        if self.next_gate > 0:
            g = self.gates[self.next_gate - 1]
            P = g["pos"] + _arah(g["psi"]) * 4.0
        else:
            P = np.array([0.0, 8.0, 0.0])
        if self.next_gate < len(self.gates):
            T = self.gates[self.next_gate]["pos"]
            self.yaw = math.atan2(T[0] - P[0], T[2] - P[2])
            P[1] = max(4.0, P[1])
        self.pos = P.copy()
        self.bank, self.vy = 0.0, 0.0
        self.speed = self._kec_dasar() * 0.6
        self.inv_until = now + 1.6
        self.cam_yaw = self.yaw
        self.cam_pos = self.pos - _arah(self.yaw) * JARAK_KAMERA + np.array([0.0, TINGGI_KAMERA, 0.0])
        self.t_main = now - 0.3

    def _selesai(self, now, menang):
        if self.state == "selesai":
            return
        self.state, self.t_state = "selesai", now
        self.crash_t = None
        self.popups = []
        if self.mode == "BALAPAN":
            total = self.waktu + self.penalti
            self.hasil = total
            self.new_best = self.scores.submit("drone_balapan", round(total, 2), lower=True)
        else:
            self.hasil = self.score
            self.new_best = self.scores.submit("drone_bebas", self.score)
        self.sfx("menang" if (menang or self.new_best) else "kalah")
        if menang or self.new_best:
            w, h = self.w, self.h
            s = ui_scale(w)
            for i in range(90):
                a = random.uniform(0, 2 * math.pi)
                sp = random.uniform(0.2, 0.9) * h
                self.parts.append([w / 2, h * 0.45, math.cos(a) * sp, math.sin(a) * sp - 0.3 * h, now,
                                   random.uniform(0.8, 1.6), random.choice([EMAS, CYAN, (150, 110, 255),
                                                                            (120, 255, 140), (255, 255, 255)]),
                                   random.uniform(4, 9) * s, 0.9 * h])

    # ------------------------------------------------------------ kamera & efek
    def _ikuti_kamera(self, now, dt):
        if self.state in ("pilih", "selesai"):
            spin = (now - self.t_state) * (0.35 if self.state == "selesai" else 0.0)
            tgt_yaw = self.yaw + spin + (0.35 * math.sin(now * 0.25) if self.state == "pilih" else 0.0)
        else:
            tgt_yaw = self.yaw
        k = 1 - math.exp(-dt / 0.22)
        self.cam_yaw = _wrap(self.cam_yaw + _wrap(tgt_yaw - self.cam_yaw) * k)
        self.cam_roll += (math.radians(self.bank) * 0.33 - self.cam_roll) * (1 - math.exp(-dt / 0.2))
        tgt = self.pos - _arah(self.cam_yaw) * JARAK_KAMERA + np.array([0.0, TINGGI_KAMERA, 0.0])
        if self.state == "pilih":
            # kamera digeser ke kiri & sedikit naik: drone tampil di pojok kanan bawah, bebas dari tombol/teks
            tgt -= np.array([math.cos(self.cam_yaw), 0.0, -math.sin(self.cam_yaw)]) * 3.4
            tgt[1] += 0.6
        self.cam_pos = self.cam_pos + (tgt - self.cam_pos) * (1 - math.exp(-dt / 0.07))
        self.cam_pos[1] = max(1.3, self.cam_pos[1])

    def _popup(self, msg, x, y, col, size):
        self.popups.append([msg, x, y, self.now, col, size])

    def _update_efek(self, now, dt):
        for p in self.parts:
            p[3] += p[8] * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[2] *= math.exp(-dt * 1.5)
        self.parts = [p for p in self.parts if now - p[4] < p[5]]
        self.popups = [p for p in self.popups if now - p[3] < 1.3]

    # ------------------------------------------------------------ gambar
    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        self._ambil_pip(img, w, h, s)
        self._set_kamera(w, h, now)
        if self.dirty:
            self._bangun_V()
        self._proyeksi()
        self._cand = self._kandidat(w)
        self._gambar_langit(img, w, h)
        self._gambar_darat(img, now)
        self._gambar_benda(img, now, w, h, s)
        self._gambar_bantuan(img, now, w, h, s)
        self._gambar_efek(img, now, w, h, s)
        self._gambar_hud(img, now, w, h, s)
        if self.state == "pilih":
            self._layar_pilih(img, now, w, h, s)
        elif self.state == "siap":
            self._layar_siap(img, now, w, h, s)
        elif self.state == "main":
            if self.jeda:
                self._layar_jeda(img, now, w, h, s)
            elif now - self.t_main < 0.8:
                text_center(img, "TERBANG!", w / 2, h * 0.42, 2.4 * s, EMAS, 5)
        elif self.state == "selesai":
            self._layar_selesai(img, now, w, h, s)
        if now < self.flash_until:
            k = (self.flash_until - now) / 0.14
            cv2.addWeighted(img, 1 - 0.55 * k, np.full_like(img, self.flash_col), 0.55 * k, 0, dst=img)

    def _ambil_pip(self, img, w, h, s):
        pw = int(250 * s)
        ph = int(pw * h / w)
        self.pip = cv2.resize(img, (pw, ph), interpolation=cv2.INTER_LINEAR)

    def _set_kamera(self, w, h, now):
        self.f = 0.9 * w
        self.cx, self.cy = w / 2, h * 0.42
        psi, th = self.cam_yaw, TUNDUK
        fh = _arah(psi)
        right = np.array([math.cos(psi), 0.0, -math.sin(psi)])
        up = np.array([0.0, 1.0, 0.0])
        self.cf = fh * math.cos(th) - up * math.sin(th)
        self.cu = up * math.cos(th) + fh * math.sin(th)
        self.cr = right
        self.roll = self.cam_roll
        self.cam = self.cam_pos.copy()
        if now < self.shake_until:
            k = (self.shake_until - now) / 0.45
            self.cam += np.array([random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)]) * 0.35 * k

    def _cam_xyz(self, P):
        d = P - self.cam
        dx, dy, dz = d[:, 0], d[:, 1], d[:, 2]
        cr, cu, cf = self.cr, self.cu, self.cf
        xr = dx * cr[0] + dz * cr[2]
        yu = dx * cu[0] + dy * cu[1] + dz * cu[2]
        zf = dx * cf[0] + dy * cf[1] + dz * cf[2]
        c, s_ = math.cos(self.roll), math.sin(self.roll)
        return xr * c - yu * s_, xr * s_ + yu * c, zf

    def _proyeksi(self):
        x2, y2, z = self._cam_xyz(self.V)
        zz = np.maximum(z, 0.05)
        self.SX = self.cx + self.f * x2 / zz
        self.SY = self.cy - self.f * y2 / zz
        self.X2, self.Y2, self.Z = x2, y2, z

    def _p1(self, P):
        """Proyeksi satu titik dunia -> (sx, sy, z)."""
        x2, y2, z = self._cam_xyz(np.asarray(P, np.float64)[None])
        zz = max(float(z[0]), 0.05)
        return self.cx + self.f * float(x2[0]) / zz, self.cy - self.f * float(y2[0]) / zz, float(z[0])

    def _poly(self, idx):
        z = self.Z[idx]
        if (z > NEAR).all():
            return np.stack([self.SX[idx], self.SY[idx]], 1).astype(np.int32)
        if not (z > NEAR).any():
            return None
        pts = [(self.X2[i], self.Y2[i], self.Z[i]) for i in idx]
        out = []
        for a, b in zip(pts, pts[1:] + pts[:1]):
            ina, inb = a[2] > NEAR, b[2] > NEAR
            if ina:
                out.append(a)
            if ina != inb:
                t = (NEAR - a[2]) / (b[2] - a[2])
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), NEAR))
        if len(out) < 3:
            return None
        arr = np.array(out)
        return np.stack([self.cx + self.f * arr[:, 0] / arr[:, 2], self.cy - self.f * arr[:, 1] / arr[:, 2]],
                        1).astype(np.int32)

    def _kabut(self, col, z):
        return _mix(col, KABUT, (z - KABUT0) / (KABUT1 - KABUT0) * 0.85)

    def _gambar_langit(self, img, w, h):
        th, rho = TUNDUK, self.roll
        t = self.f * math.tan(th)
        H = (self.cx - t * math.sin(rho), self.cy - t * math.cos(rho))
        dx, dy = math.cos(rho), -math.sin(rho)
        nx, ny = -math.sin(rho), -math.cos(rho)
        L = 3 * w
        cv2.rectangle(img, (0, 0), (w, h), TANAH, -1)

        def band(o0, o1, col):
            q = np.array([(H[0] - dx * L + nx * o0, H[1] - dy * L + ny * o0), (H[0] + dx * L + nx * o0, H[1] + dy * L + ny * o0),
                          (H[0] + dx * L + nx * o1, H[1] + dy * L + ny * o1), (H[0] - dx * L + nx * o1, H[1] - dy * L + ny * o1)],
                         np.int32)
            cv2.fillPoly(img, [q], col)

        # langit: pita-pita warna sejajar cakrawala
        offs = [0.0, 0.03, 0.075, 0.14, 0.23, 0.36, 0.54, 0.8, 3.0]
        for i in range(len(offs) - 1):
            o = (offs[i] + offs[i + 1]) / 2
            col = LANGIT[-1][1]
            for (p0, c0), (p1, c1) in zip(LANGIT, LANGIT[1:]):
                if p0 <= o <= p1:
                    col = _mix(c0, c1, (o - p0) / (p1 - p0))
                    break
            band(offs[i] * h, offs[i + 1] * h + 1, col)
        # matahari
        sx, sy, sz = self._p1(self.cam + MATAHARI * 4000)
        if sz > 0 and -0.2 * w < sx < 1.2 * w:
            for r, col in ((0.13, (226, 236, 240)), (0.085, (214, 244, 252)), (0.05, (200, 250, 255)),
                           (0.032, (235, 255, 255))):
                cv2.circle(img, (int(sx), int(sy)), int(r * h), col, -1, A_)
        # gunung (2 lapis, sangat jauh: ikut bergerak bersama kamera)
        for prof, tinggi, col in ((self.mountain[0], 4.6, (196, 170, 150)), (self.mountain[1], 2.2, (150, 166, 120))):
            n = len(prof)
            a0 = self.cam_yaw - math.radians(62)
            angs = a0 + np.linspace(0, math.radians(124), 42)
            idx = ((angs % (2 * math.pi)) / (2 * math.pi) * n).astype(int) % n
            el = np.radians(0.4 + prof[idx] * tinggi)
            D = 6000.0
            P = np.stack([np.sin(angs) * np.cos(el), np.sin(el), np.cos(angs) * np.cos(el)], 1) * D + self.cam
            low = np.stack([np.sin(angs[[-1, 0]]), np.full(2, -0.08), np.cos(angs[[-1, 0]])], 1) * D + self.cam
            P = np.vstack([P, low])
            x2, y2, z = self._cam_xyz(P)
            if (z <= 0).any():
                continue
            pts = np.stack([self.cx + self.f * x2 / z, self.cy - self.f * y2 / z], 1).astype(np.int32)
            cv2.fillPoly(img, [pts], col, A_)
        # kabut di dekat cakrawala (sisi tanah)
        band(-0.012 * h, 1, _mix(KABUT, TANAH, 0.15))
        band(-0.035 * h, -0.012 * h, _mix(KABUT, TANAH, 0.45))
        band(-0.07 * h, -0.035 * h, _mix(KABUT, TANAH, 0.75))

    def _terlihat(self, o, margin=0.6):
        i0, n = o["i0"], len(o["v"])
        z = self.Z[i0:i0 + n]
        if not (z > NEAR).any() or z.min() > JAUH:
            return False
        sx = self.SX[i0:i0 + n][z > NEAR]
        return sx.max() > -margin * self.w and sx.min() < (1 + margin) * self.w

    def _gambar_darat(self, img, now):
        lad = []
        for o in self._cand:
            if o["jenis"] in ("ladang", "landasan") and self._terlihat(o, 0.2):
                lad.append((self.Z[o["i0"]], o))
        lad.sort(key=lambda z: -z[0])
        for z, o in lad:
            i0 = o["i0"]
            poly = self._poly(list(range(i0 + 1, i0 + 5)))
            if poly is None:
                continue
            if o["jenis"] == "landasan":
                cv2.fillPoly(img, [poly], self._kabut((120, 120, 125), z), A_)
                cv2.polylines(img, [poly], True, self._kabut((230, 230, 230), z), 2, A_)
                c = self._p1(o["v"][0])
                if c[2] > NEAR:
                    k = self.f / c[2]
                    text_center(img, "H", c[0], c[1] + 0.4 * k, max(0.3, 0.06 * k), (240, 240, 240), max(1, int(k * 0.02)))
                continue
            cv2.fillPoly(img, [poly], self._kabut(o["col"], z), A_ if z < 120 else cv2.LINE_8)
        # bayangan gerbang
        for g in self.gates[self.next_gate:self.next_gate + 4]:
            if "i0" not in g:
                continue
            i0 = g["i0"]
            idx = list(range(i0 + 43, i0 + 53))
            if self.Z[i0 + 42] < NEAR or self.Z[i0 + 42] > JAUH:
                continue
            poly = self._poly(idx)
            if poly is not None:
                cv2.fillPoly(img, [poly], self._kabut((50, 110, 62), self.Z[i0 + 42]), A_)
        # bayangan drone (setengah tembus)
        alt = max(0.0, self.pos[1])
        if alt < 40:
            g = np.array([self.pos[0], 0.0, self.pos[2]])
            fw = _arah(self.yaw)
            sd = np.array([math.cos(self.yaw), 0.0, -math.sin(self.yaw)])
            rr = 0.75 * (1 + alt / 30)
            pts = []
            for a in np.linspace(0, 2 * math.pi, 12, endpoint=False):
                x2, y2, z = self._cam_xyz((g + sd * math.cos(a) * rr + fw * math.sin(a) * rr * 0.8)[None])
                if z[0] <= NEAR:
                    pts = []
                    break
                pts.append((self.cx + self.f * x2[0] / z[0], self.cy - self.f * y2[0] / z[0]))
            if pts:
                poly = np.array(pts, np.int32)
                x0, y0 = poly.min(0) - 2
                x1, y1 = poly.max(0) + 2
                x0, y0, x1, y1 = max(0, x0), max(0, y0), min(img.shape[1], x1), min(img.shape[0], y1)
                if x1 > x0 and y1 > y0:
                    roi = img[y0:y1, x0:x1]
                    ov = roi.copy()
                    cv2.fillPoly(ov, [poly - [x0, y0]], (30, 60, 35), A_)
                    a = 0.45 * (1 - alt / 45)
                    cv2.addWeighted(ov, a, roi, 1 - a, 0, dst=roi)

    def _kandidat(self, w):
        if not len(self.obj):
            return []
        Za, SXa = self.Z[self.anc], self.SX[self.anc]
        idx = np.nonzero((Za > -45) & (Za < self.maxz) & (SXa > -1.2 * w) & (SXa < 2.2 * w))[0]
        return [self.obj[i] for i in idx]

    def _gambar_benda(self, img, now, w, h, s):
        items = []
        for o in self._cand:
            j = o["jenis"]
            if j in ("ladang", "landasan"):
                continue
            if j == "gerbang" and o["idx"] < self.next_gate:
                continue
            if j == "gerbang" and o["idx"] > self.next_gate + 4:
                continue
            i0 = o["i0"]
            z = self.Z[i0]
            if j == "pohon" and (z > POHON_JAUH or z < NEAR):
                continue
            if j == "balon":  # balon naik-turun pelan
                o["v"][0][1] = o["y0"] + 0.8 * math.sin(now * 0.7 + o["ph"])
                o["v"][1][1] = o["v"][0][1] - o["r"] * 1.6
                x2, y2, zz = self._cam_xyz(o["v"])
                self.X2[i0:i0 + 2], self.Y2[i0:i0 + 2], self.Z[i0:i0 + 2] = x2, y2, zz
                zc = np.maximum(zz, 0.05)
                self.SX[i0:i0 + 2] = self.cx + self.f * x2 / zc
                self.SY[i0:i0 + 2] = self.cy - self.f * y2 / zc
                z = zz[0]
            if j in ("pohon", "balon", "awan"):
                if z < NEAR or z > JAUH * (1.6 if j == "awan" else 1):
                    continue
                if not (-0.3 * w < self.SX[i0] < 1.3 * w):
                    continue
            elif not self._terlihat(o, 0.3):
                continue
            elif j == "gedung" and self.Z[i0 + 1:i0 + 9].min() > 270:
                continue
            items.append((z, o))
        dz = self._p1(self.pos)[2]
        items.append((dz, None))
        items.sort(key=lambda t: -t[0])
        for z, o in items:
            if o is None:
                self._gambar_drone(img, now, s)
                continue
            j = o["jenis"]
            if j == "pohon":
                self._gambar_pohon(img, o, z)
            elif j == "gedung":
                self._gambar_gedung(img, o, z, now)
            elif j == "balon":
                self._gambar_balon(img, o, z)
            elif j == "gerbang":
                self._gambar_gerbang(img, o, z, now, s)
            elif j == "awan":
                self._gambar_awan(img, o, z)

    def _gambar_pohon(self, img, o, z):
        i0 = o["i0"]
        g = (self.SX[i0], self.SY[i0])
        b = (self.SX[i0 + 1], self.SY[i0 + 1])
        t = (self.SX[i0 + 2], self.SY[i0 + 2])
        k = self.f / max(z, NEAR)
        rw = o["r"] * k
        col = self._kabut(o["col"], z)
        if rw < 2.0:
            cv2.line(img, _ip(g), _ip(t), col, max(1, int(rw * 1.5)), A_)
            return
        ax, ay = t[0] - b[0], t[1] - b[1]
        L = math.hypot(ax, ay) or 1.0
        px, py = -ay / L, ax / L
        cv2.line(img, _ip(g), _ip(b), self._kabut((40, 72, 110), z), max(1, int(0.35 * k)), A_)
        left = np.array([t, b, (b[0] - px * rw, b[1] - py * rw)], np.int32)
        right = np.array([t, b, (b[0] + px * rw, b[1] + py * rw)], np.int32)
        cv2.fillPoly(img, [left], _shade(col, 0.78), A_)
        cv2.fillPoly(img, [right], _shade(col, 1.12), A_)

    def _gambar_gedung(self, img, o, z, now):
        i0 = o["i0"]
        c = o["v"][0]
        cam = self.cam
        base = o["col"]
        faces = []
        # sisi: (indeks sudut bawah a, b) + normal
        sisi = [((1, 2), (0, 0, -1)), ((2, 3), (1, 0, 0)), ((3, 4), (0, 0, 1)), ((4, 1), (-1, 0, 0))]
        for (a, b), n in sisi:
            if n[0] and (cam[0] - c[0]) * n[0] <= o["hx"]:
                continue
            if n[2] and (cam[2] - c[2]) * n[2] <= o["hz"]:
                continue
            faces.append(([i0 + a, i0 + b, i0 + b + 4, i0 + a + 4], n))
        lit = lambda n: 0.72 + 0.4 * max(0.0, n[0] * MATAHARI[0] + n[1] * MATAHARI[1] + n[2] * MATAHARI[2])
        dekat = z < 150
        for idx, n in faces:
            poly = self._poly(idx)
            if poly is None:
                continue
            col = self._kabut(_shade(base, lit(n)), z)
            cv2.fillPoly(img, [poly], col, A_ if dekat else cv2.LINE_8)
            if not dekat:
                continue
            if z < 95 and (self.Z[idx] > NEAR).all():
                # jendela: garis-garis lantai
                lc = self._kabut(_shade(base, lit(n) * 0.72), z)
                p = [(self.SX[i], self.SY[i]) for i in idx]
                nl = o["lantai"]
                for q in range(1, nl + 1):
                    t = q / (nl + 1)
                    a = (p[0][0] + (p[3][0] - p[0][0]) * t, p[0][1] + (p[3][1] - p[0][1]) * t)
                    b = (p[1][0] + (p[2][0] - p[1][0]) * t, p[1][1] + (p[2][1] - p[1][1]) * t)
                    cv2.line(img, _ip(a), _ip(b), lc, max(1, int(2.2 * self.f / max(z, 1) / 6)), A_)
            cv2.polylines(img, [poly], True, self._kabut(_shade(base, 0.55), z), 1, A_)
        if cam[1] > o["H"]:
            poly = self._poly([i0 + 5, i0 + 6, i0 + 7, i0 + 8])
            if poly is not None:
                cv2.fillPoly(img, [poly], self._kabut(_shade(base, 0.9), z), A_ if dekat else cv2.LINE_8)
                if dekat:
                    cv2.polylines(img, [poly], True, self._kabut(_shade(base, 0.55), z), 1, A_)
        if o["lampu"] and int(now * 1.6 + c[0]) % 2 == 0:
            tx, ty, tz = self._p1([c[0], o["H"] + 0.6, c[2]])
            if tz > NEAR:
                r = max(2, int(0.5 * self.f / tz))
                cv2.circle(img, (int(tx), int(ty)), r, (60, 60, 255), -1, A_)
                cv2.circle(img, (int(tx), int(ty)), max(1, r // 2), (200, 200, 255), -1, A_)

    def _gambar_balon(self, img, o, z):
        i0 = o["i0"]
        c = np.array([self.SX[i0], self.SY[i0]])
        b = np.array([self.SX[i0 + 1], self.SY[i0 + 1]])
        R = o["r"] * self.f / max(z, NEAR)
        if R < 1.5:
            return
        if R < 9:
            cv2.circle(img, _ip(c), int(R) + 1, self._kabut(o["col"][0], z), -1, A_)
            cv2.line(img, _ip(c), _ip(b), self._kabut((40, 90, 140), z), max(1, int(R / 3)))
            return
        ax = b - c
        L = float(np.hypot(*ax)) or 1.0
        ax /= L
        px = np.array([-ax[1], ax[0]])
        ca, cb = self._kabut(o["col"][0], z), self._kabut(o["col"][1], z)
        dark = self._kabut((40, 50, 70), z)
        # lancip ke bawah
        tip = c + ax * R * 1.25
        cone = np.array([c - px * R * 0.86 + ax * R * 0.45, c + px * R * 0.86 + ax * R * 0.45, tip + px * R * 0.2,
                         tip - px * R * 0.2], np.int32)
        cv2.fillPoly(img, [cone], ca, A_)
        ci = _ip(c)
        cv2.circle(img, ci, int(R), ca, -1, A_)
        ang = math.degrees(math.atan2(px[1], px[0]))
        cv2.ellipse(img, ci, (max(1, int(R * 0.64)), int(R)), ang, 0, 360, cb, -1, A_)
        cv2.ellipse(img, ci, (max(1, int(R * 0.28)), int(R)), ang, 0, 360, ca, -1, A_)
        cv2.ellipse(img, _ip(c - px * R * 0.38 - ax * R * 0.4), (max(1, int(R * 0.14)), max(1, int(R * 0.22))), ang,
                    0, 360, self._kabut((250, 250, 250), z), -1, A_)
        cv2.circle(img, ci, int(R), _shade(ca, 0.6), max(1, int(R / 25)), A_)
        for sgn in (-1, 1):
            cv2.line(img, _ip(tip + px * R * 0.18 * sgn), _ip(b + px * R * 0.14 * sgn - ax * R * 0.05), dark,
                     max(1, int(R / 30)), A_)
        bw = R * 0.2
        box = np.array([b - px * bw - ax * bw * 0.2, b + px * bw - ax * bw * 0.2, b + px * bw * 0.85 + ax * bw * 1.2,
                        b - px * bw * 0.85 + ax * bw * 1.2], np.int32)
        cv2.fillPoly(img, [box], self._kabut((40, 90, 140), z), A_)

    def _gambar_awan(self, img, o, z):
        i0 = o["i0"]
        c = (self.SX[i0], self.SY[i0])
        R = o["r"] * self.f / max(z, NEAR)
        if R < 2:
            return
        rnd = random.Random(o["seed"])
        col = _mix((250, 250, 250), LANGIT[2][1], (z - 200) / 500)
        shadow = _mix((225, 225, 232), LANGIT[2][1], (z - 200) / 500)
        blobs = [(0, 0, 1.0)] + [(rnd.uniform(-1.4, 1.4), rnd.uniform(-0.3, 0.25), rnd.uniform(0.55, 0.85))
                                 for _ in range(4)]
        if R > 25:
            for dx, dy, r in blobs[:3]:
                cv2.circle(img, (int(c[0] + dx * R), int(c[1] + dy * R + 0.12 * R)), int(r * R), shadow, -1, A_)
        for dx, dy, r in blobs:
            cv2.circle(img, (int(c[0] + dx * R), int(c[1] + dy * R)), int(r * R * 0.95), col, -1, A_)

    def _gambar_gerbang(self, img, g, z, now, s):
        i0 = g["i0"]
        k = self.f / max(z, NEAR)
        nxt = g["idx"] == self.next_gate
        far = g["idx"] - self.next_gate
        ring = list(range(i0 + 1, i0 + 25))
        # tiang ke tanah
        pt, pb = i0 + 41, i0 + 42
        if self.Z[pt] > NEAR and self.Z[pb] > NEAR:
            cv2.line(img, (int(self.SX[pt]), int(self.SY[pt])), (int(self.SX[pb]), int(self.SY[pb])),
                     self._kabut((70, 70, 80), z), max(1, int(0.22 * k)), A_)
        if g.get("finis"):
            cols = [(30, 30, 30), (245, 245, 245)]
            th = max(2, min(70, int(0.55 * k)))
            for i in range(24):
                a, b = ring[i], ring[(i + 1) % 24]
                if self.Z[a] > NEAR and self.Z[b] > NEAR:
                    cv2.line(img, (int(self.SX[a]), int(self.SY[a])), (int(self.SX[b]), int(self.SY[b])),
                             cols[(i // 2) % 2], th, A_)
        else:
            if nxt:
                pulse = 0.5 + 0.5 * math.sin(now * 7)
                layers = [(0.75, _mix((0, 90, 220), (0, 140, 255), pulse)), (0.42, (40, 205, 255)), (0.16, (210, 255, 255))]
            else:
                fade = min(1.0, 0.25 + 0.2 * far)
                layers = [(0.42, self._kabut(_mix((230, 160, 60), KABUT, fade * 0.5), z)),
                          (0.16, self._kabut(_mix((255, 240, 190), KABUT, fade * 0.3), z))]
            ok = self.Z[ring] > NEAR
            if not nxt and k < 6:
                layers = layers[1:]
            pts = np.stack([self.SX[ring], self.SY[ring]], 1).astype(np.int32) if ok.all() else None
            for li, (lw, col) in enumerate(layers):
                th = max(1, min(60, int(lw * k)))
                lt = cv2.LINE_8 if (li == 0 and th > 8) else A_
                if pts is not None:
                    cv2.polylines(img, [pts], True, col, th, lt)
                else:
                    for i in range(24):
                        a, b = ring[i], ring[(i + 1) % 24]
                        if self.Z[a] > NEAR and self.Z[b] > NEAR:
                            cv2.line(img, (int(self.SX[a]), int(self.SY[a])), (int(self.SX[b]), int(self.SY[b])),
                                     col, th, lt)
        if nxt or g.get("finis"):
            inner = list(range(i0 + 25, i0 + 41))
            if (self.Z[inner] > NEAR).all():
                th = max(1, min(14, int(0.09 * k)))
                for i in range(0, 16, 2):
                    a, b = inner[i], inner[(i + 1) % 16]
                    cv2.line(img, (int(self.SX[a]), int(self.SY[a])), (int(self.SX[b]), int(self.SY[b])),
                             (255, 255, 255), th, A_)
            top = ring[6]
            if self.Z[top] > NEAR and k > 3:
                label = "FINIS" if g.get("finis") else str(g["idx"] + 1)
                sc = max(0.5 * s, min(1.6 * s, 0.05 * k))
                _teks_tengah(img, label, self.SX[top], self.SY[top] - 0.9 * k, sc, (255, 255, 255), max(2, int(sc * 2.2)))

    def _gambar_drone(self, img, now, s):
        sx, sy, z = self._p1(self.pos)
        if z <= NEAR:
            return
        k = self.f / z
        self.drone_scr = (sx, sy, k)
        if now < self.inv_until and int(now * 10) % 2 == 0 and self.state == "main":
            return
        rel = _wrap(self.yaw - self.cam_yaw)
        d = self.pos - self.cam
        eps = math.atan2(-d[1], max(math.hypot(d[0], d[2]), 0.1))  # drone dilihat dari atas
        phi, de, rho = math.radians(self.bank), math.radians(self.nose), self.roll
        # semua titik model sekaligus: statis + baling-baling yang berputar
        ang = now * 47.0
        bl = []
        for i, (cx_, cy_, cz_) in enumerate(_ROTOR):
            for bi in range(2):
                a = ang * (1 if i % 2 else -1) + bi * math.pi / 2 + i
                c, s_ = math.cos(a) * 0.18 * _S, math.sin(a) * 0.18 * _S
                bl += [(cx_ + c, cy_ + 0.04 * _S, cz_ + s_), (cx_ - c, cy_ + 0.04 * _S, cz_ - s_)]
        P = np.vstack([_MODEL, np.array(bl)])
        x, y, zz = P[:, 0], P[:, 1], P[:, 2]
        cp, sp = math.cos(phi), math.sin(phi)
        x, y = x * cp + y * sp, -x * sp + y * cp                                   # miring
        cd, sd = math.cos(de), math.sin(de)
        y, zz = y * cd - zz * sd, y * sd + zz * cd                                 # angguk
        cr, sr = math.cos(rel), math.sin(rel)
        x, zz = x * cr + zz * sr, -x * sr + zz * cr                                # hadap
        ce, se = math.cos(eps), math.sin(eps)
        y, zz = y * ce + zz * se, -y * se + zz * ce                                # dari atas
        ck, sk = math.cos(rho), math.sin(rho)
        x2, y2 = x * ck - y * sk, x * sk + y * ck                                  # guling kamera
        Q = np.stack([sx + k * x2, sy - k * y2], 1)
        Qi = Q.astype(np.int32)
        o = _IDX
        rz = zz[o["rotor"]:o["rotor"] + 4]
        hub = tuple(Qi[o["hub"]])
        lw = max(2, int(0.06 * k * _S))
        dark = (52, 52, 62)
        body_z = zz[o["hub"]]
        boost = self.boost > 1.0 and self.state == "main"
        order = list(np.argsort(-rz))

        def rotor(i):
            g0 = o["guard"] + 14 * i
            ring = Qi[g0:g0 + 14]
            cv2.polylines(img, [ring], True, (40, 40, 48), lw + 2, A_)
            cv2.polylines(img, [ring], True, CYAN if i < 2 else (200, 200, 210), max(1, lw - 1), A_)
            b0 = len(_MODEL) + 4 * i
            for j in (0, 2):
                cv2.line(img, tuple(Qi[b0 + j]), tuple(Qi[b0 + j + 1]), (235, 235, 235), max(1, lw // 2), A_)
            c = tuple(Qi[o["rotor"] + i])
            if i < 2:
                cv2.circle(img, c, max(2, int(0.04 * k * _S)), (255, 255, 160), -1, A_)
            else:
                if boost:
                    cv2.circle(img, c, max(3, int(0.09 * k * _S)), (255, 220, 120), -1, A_)
                cv2.circle(img, c, max(2, int(0.04 * k * _S)), (70, 70, 255), -1, A_)

        for i in order:  # lengan
            c = tuple(Qi[o["rotor"] + i])
            cv2.line(img, hub, c, dark, lw + 2, A_)
            cv2.line(img, hub, c, (90, 90, 104), max(1, lw - 1), A_)
        for i in order:  # rotor yang lebih jauh dari kamera digambar sebelum badan
            if rz[i] > body_z:
                rotor(i)
        cv2.fillPoly(img, [Qi[o["bot"]:o["bot"] + 16]], (20, 80, 170), A_)
        top = Qi[o["top"]:o["top"] + 16]
        cv2.fillPoly(img, [top], ORANYE, A_)
        cv2.polylines(img, [top], True, (20, 60, 130), max(1, lw // 2), A_)
        cv2.fillPoly(img, [Qi[o["dome"]:o["dome"] + 12]], (90, 60, 40), A_)
        cv2.circle(img, tuple(Qi[o["hl"]]), max(1, int(0.025 * k * _S)), (255, 230, 200), -1, A_)
        eye = tuple(Qi[o["eye"]])
        cv2.circle(img, eye, max(2, int(0.045 * k * _S)), (35, 30, 30), -1, A_)
        cv2.circle(img, eye, max(1, int(0.018 * k * _S)), (255, 200, 120), -1, A_)
        for i in order:
            if rz[i] <= body_z:
                rotor(i)

    def _gambar_bantuan(self, img, now, w, h, s):
        """Titik-titik arah terbang, tanda bidik di gerbang berikutnya, dan panah kalau gerbang di luar layar."""
        if self.state != "main" or self.crash_t is not None or self.next_gate >= len(self.gates):
            return
        vel = np.array([math.sin(self.yaw) * self.speed, self.vy, math.cos(self.yaw) * self.speed])
        for i, t in enumerate((0.45, 0.7, 0.95, 1.2, 1.45)):
            x, y, z = self._p1(self.pos + vel * t)
            if z > NEAR:
                cv2.circle(img, (int(x), int(y)), max(2, int((5 - i * 0.6) * s)), (255, 255, 255), -1, A_)
                cv2.circle(img, (int(x), int(y)), max(2, int((5 - i * 0.6) * s)), (60, 60, 60), 1, A_)
        g = self.gates[self.next_gate]
        G, n = g["pos"], _arah(g["psi"])
        vn = float(np.dot(vel, n))
        s0 = float(np.dot(self.pos - G, n))
        if vn > 1 and s0 < 0:
            X = self.pos + vel * (-s0 / vn)
            x, y, z = self._p1(X)
            if z > NEAR:
                d = float(np.linalg.norm(X - G))
                col = (80, 240, 80) if d <= JARI_SEMPURNA else ((0, 220, 255) if d <= JARI_GERBANG else (80, 80, 255))
                r = max(5, int(0.5 * self.f / z))
                cv2.line(img, (int(x - r), int(y)), (int(x + r), int(y)), col, max(2, int(2 * s)), A_)
                cv2.line(img, (int(x), int(y - r)), (int(x), int(y + r)), col, max(2, int(2 * s)), A_)
        x, y, z = self._p1(G)
        m = 40 * s
        if z <= NEAR or not (m < x < w - m and self.top + m < y < h - m):
            cx_, cy_ = w / 2, h * 0.5
            if z <= NEAR:
                dx, dy = (x - self.cx), (y - self.cy)
                dx, dy = -dx, -dy
            else:
                dx, dy = x - cx_, y - cy_
            L = math.hypot(dx, dy) or 1.0
            dx, dy = dx / L, dy / L
            tx = min(max(cx_ + dx * w, m * 1.5), w - m * 1.5)
            ty = min(max(cy_ + dy * h, self.top + m * 1.5), h - m * 1.5)
            tip = (tx + dx * 26 * s, ty + dy * 26 * s)
            px, py = -dy, dx
            tri = np.array([tip, (tx + px * 18 * s, ty + py * 18 * s), (tx - px * 18 * s, ty - py * 18 * s)], np.int32)
            pulse = 0.5 + 0.5 * math.sin(now * 8)
            cv2.fillPoly(img, [tri], _mix((0, 150, 255), (80, 240, 255), pulse), A_)
            cv2.polylines(img, [tri], True, (30, 30, 30), max(1, int(2 * s)), A_)
            dist_m = float(np.linalg.norm(G - self.pos))
            _teks_tengah(img, f"{dist_m:.0f} m", tx - dx * 30 * s, ty - dy * 30 * s + 8 * s, 0.6 * s, (255, 255, 255), 2)

    def _gambar_efek(self, img, now, w, h, s):
        # garis kecepatan saat dorongan
        if self.state == "main" and self.crash_t is None and not self.jeda and self.boost > 2.0:
            n = int(8 + self.boost * 2)
            rnd = random.Random(int(now * 30))
            for _ in range(n):
                a = rnd.uniform(0, 2 * math.pi)
                r0 = rnd.uniform(0.42, 0.6) * w
                r1 = r0 + rnd.uniform(0.08, 0.2) * w
                c, s_ = math.cos(a), math.sin(a) * 0.62
                cv2.line(img, (int(self.cx + c * r0), int(self.cy + s_ * r0)), (int(self.cx + c * r1), int(self.cy + s_ * r1)),
                         (255, 255, 255), max(1, int(2 * s)), A_)
        if self.state != "selesai":
            self._gambar_partikel(img, now)
        for msg, x, y, t0, col, size in self.popups:
            k = (now - t0) / 1.3
            sc = size * s * (1.0 + 0.25 * max(0.0, 0.15 - k) / 0.15)
            _teks_tengah(img, msg, x, y - 50 * k * s, sc, col, max(2, int(2.4 * sc)))

    def _gambar_partikel(self, img, now):
        for x, y, vx, vy, t0, life, col, size, g in self.parts:
            k = (now - t0) / life
            r = max(1, int(size * (1 - k)))
            cv2.circle(img, (int(x), int(y)), r, col, -1, A_)

    # ------------------------------------------------------------ HUD
    def _gambar_hud(self, img, now, w, h, s):
        top = self.top
        # kamera kecil + penunjuk
        px0, py0 = int(14 * s), int(top + 12 * s)
        if self.pip is not None:
            ph, pw = self.pip.shape[:2]
            if py0 + ph < h and px0 + pw < w:
                img[py0:py0 + ph, px0:px0 + pw] = self.pip
                self._gambar_tangan_kecil(img, px0, py0, pw, ph, s)
                cv2.rectangle(img, (px0 - 2, py0 - 2), (px0 + pw + 1, py0 + ph + 1), (255, 255, 255), max(2, int(2 * s)))
                _teks(img, "KAMERA", (px0 + 6 * s, py0 + 20 * s), 0.5 * s, (255, 255, 255), 1)
                if self.state == "main" or (self.state == "siap" and self.siap_fase == 1):
                    gx = px0 + pw + int(16 * s)
                    self._gambar_horizon(img, gx, py0, ph, s, now)
        if self.state != "main" and not (self.state == "siap" and self.siap_fase == 1):
            return
        # panel tengah atas
        cx_ = w / 2
        y = top + int(44 * s)
        if self.mode == "BALAPAN":
            t = self.waktu + self.penalti
            _panel(img, cx_ - 170 * s, top + 6 * s, cx_ + 170 * s, top + 92 * s)
            _teks_tengah(img, _waktu(t), cx_, y + 6 * s, 1.35 * s, (255, 255, 255), 3)
            _teks_tengah(img, f"GERBANG {min(self.passed + self.missed + 1, GERBANG_BALAPAN)}/{GERBANG_BALAPAN}",
                         cx_, y + 38 * s, 0.7 * s, EMAS, 2)
        else:
            _panel(img, cx_ - 170 * s, top + 6 * s, cx_ + 170 * s, top + 100 * s)
            _teks_tengah(img, f"SKOR {self.score}", cx_, y + 4 * s, 1.2 * s, (255, 255, 255), 3)
            # baris baterai: label + batang, seluruhnya di dalam panel (tidak menabrak pita ketinggian)
            bw, bh = 230 * s, 18 * s
            lw = cv2.getTextSize("BATERAI", cv2.FONT_HERSHEY_SIMPLEX, 0.5 * s, 1)[0][0]
            x_ = cx_ - (lw + 8 * s + bw + 6 * s) / 2
            bx, by = x_ + lw + 8 * s, y + 22 * s
            _teks(img, "BATERAI", (x_, by + 14 * s), 0.5 * s, (230, 230, 230), 1)
            cv2.rectangle(img, (int(bx), int(by)), (int(bx + bw), int(by + bh)), (40, 40, 40), -1)
            lv = self.battery
            col = (80, 220, 80) if lv > 0.5 else ((0, 210, 255) if lv > 0.25 else (60, 60, 255))
            if lv > 0.25 or int(now * 4) % 2 == 0:
                cv2.rectangle(img, (int(bx), int(by)), (int(bx + bw * lv), int(by + bh)), col, -1)
            cv2.rectangle(img, (int(bx), int(by)), (int(bx + bw), int(by + bh)), (240, 240, 240), max(1, int(2 * s)))
            cv2.rectangle(img, (int(bx + bw), int(by + bh * 0.25)), (int(bx + bw + 6 * s), int(by + bh * 0.75)),
                          (240, 240, 240), -1)
            _teks_tengah(img, f"GERBANG {self.passed}", cx_, by + bh + 26 * s, 0.6 * s, EMAS, 2)
        if self.state == "main" and self.rem and REM and not self.jeda and self.drone_scr is not None:
            x, y_, k = self.drone_scr
            _teks_tengah(img, "REM", x, y_ + 0.75 * k, 0.8 * s, (90, 90, 255), 2)

    def _gambar_tangan_kecil(self, img, x0, y0, pw, ph, s):
        """Kerangka tangan pengendali di kamera kecil + garis kemiringan dan garis tinggi netral."""
        sc = pw / self.w
        yline = int(y0 + self.cal_y * self.h * sc)
        for xx in range(x0, x0 + pw, int(14 * s)):
            cv2.line(img, (xx, yline), (min(x0 + pw, xx + int(7 * s)), yline), (0, 220, 255), 1)
        if self.hand is None or self.now - self.last_seen > 0.3:
            return
        p = [(x0 + x * sc, y0 + y * sc) for x, y in self.hand]
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11),
                     (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (0, 17), (17, 18), (18, 19), (19, 20)):
            cv2.line(img, _ip(p[a]), _ip(p[b]), (120, 255, 120), 1, A_)
        wr, mc = p[0], p[9]
        L = _dist(wr, mc) * 2.2
        a_ref = math.radians(self.cal_ang)
        cv2.line(img, _ip(wr), _ip((wr[0] + math.sin(a_ref) * L, wr[1] - math.cos(a_ref) * L)), (200, 200, 200), 1, A_)
        a = math.radians(self.sm[0] if self.sm else 0.0)
        col = (0, 220, 255) if abs(self.cmd_roll) > 0.01 else (120, 255, 120)
        cv2.line(img, _ip(wr), _ip((wr[0] + math.sin(a) * L, wr[1] - math.cos(a) * L)), col, max(2, int(3 * s)), A_)

    def _gambar_horizon(self, img, gx, gy, ph, s, now):
        """Penunjuk sikap drone (cakrawala buatan) + pita ketinggian."""
        R = int(ph * 0.42)
        cx_, cy_ = gx + R, gy + R + int(4 * s)
        key = R
        if key not in self._mask_cache:
            m = np.zeros((2 * R + 1, 2 * R + 1), np.uint8)
            cv2.circle(m, (R, R), R, 255, -1)
            sky = np.zeros((2 * R + 1, 2 * R + 1, 3), np.uint8)
            cv2.rectangle(sky, (0, 0), (2 * R + 1, 2 * R + 1), (235, 190, 120), -1)
            self._mask_cache = {key: (m, sky)}
        m, sky = self._mask_cache[key]
        patch = sky.copy()
        phi = math.radians(self.bank)
        off = -self.vy / NAIK_MAKS * R * 0.45
        ca, sa = math.cos(phi), math.sin(phi)
        # cakrawala buatan berputar berlawanan arah miring drone
        dxl, dyl = ca, -sa
        nx, ny = sa, ca  # arah tanah
        c0 = (R + nx * off, R + ny * off)
        L = 3 * R
        ground = np.array([(c0[0] - dxl * L, c0[1] - dyl * L), (c0[0] + dxl * L, c0[1] + dyl * L),
                           (c0[0] + dxl * L + nx * L, c0[1] + dyl * L + ny * L),
                           (c0[0] - dxl * L + nx * L, c0[1] - dyl * L + ny * L)], np.int32)
        cv2.fillPoly(patch, [ground], (60, 140, 90))
        cv2.line(patch, _ip((c0[0] - dxl * L, c0[1] - dyl * L)), _ip((c0[0] + dxl * L, c0[1] + dyl * L)),
                 (255, 255, 255), max(1, int(2 * s)), A_)
        y0, x0 = cy_ - R, cx_ - R
        if y0 < 0 or x0 < 0 or y0 + 2 * R + 1 > img.shape[0] or x0 + 2 * R + 1 > img.shape[1]:
            return
        roi = img[y0:y0 + 2 * R + 1, x0:x0 + 2 * R + 1]
        cv2.copyTo(patch, m, roi)
        # drone tetap di tengah
        cv2.line(img, (cx_ - int(R * 0.55), cy_), (cx_ - int(R * 0.18), cy_), ORANYE, max(2, int(4 * s)), A_)
        cv2.line(img, (cx_ + int(R * 0.18), cy_), (cx_ + int(R * 0.55), cy_), ORANYE, max(2, int(4 * s)), A_)
        cv2.circle(img, (cx_, cy_), max(3, int(R * 0.1)), ORANYE, -1, A_)
        cv2.circle(img, (cx_, cy_), R, (255, 255, 255), max(2, int(2 * s)), A_)
        for t in (-30, 30):
            a_ = math.radians(t - 90)
            cv2.line(img, (int(cx_ + math.cos(a_) * R * 0.86), int(cy_ + math.sin(a_) * R * 0.86)),
                     (int(cx_ + math.cos(a_) * R), int(cy_ + math.sin(a_) * R)), (255, 255, 255), max(1, int(2 * s)), A_)
        if not self.ada and self.state in ("main", "siap"):
            text_center(img, "?", cx_, cy_ + 14 * s, 1.2 * s, (90, 90, 255), 3)
        # pita ketinggian
        bx = cx_ + R + int(14 * s)
        top_, bot_ = gy + int(6 * s), gy + 2 * R + int(2 * s)
        cv2.rectangle(img, (bx, top_), (bx + int(10 * s), bot_), (40, 40, 40), -1)
        cv2.rectangle(img, (bx, top_), (bx + int(10 * s), bot_), (230, 230, 230), 1)
        Ymax = 30.0

        def yy(alt):
            return int(bot_ - (bot_ - top_) * min(1.0, max(0.0, alt / Ymax)))

        if self.next_gate < len(self.gates):
            ga = self.gates[self.next_gate]["pos"][1]
            cv2.circle(img, (bx + int(5 * s), yy(ga)), max(3, int(7 * s)), EMAS, max(2, int(2 * s)), A_)
        ty = yy(self.pos[1])
        tri = np.array([(bx - int(3 * s), ty), (bx - int(13 * s), ty - int(7 * s)), (bx - int(13 * s), ty + int(7 * s))], np.int32)
        cv2.fillPoly(img, [tri], ORANYE, A_)
        _teks(img, f"{self.pos[1]:.0f} m", (bx + int(16 * s), ty + int(6 * s)), 0.5 * s, (255, 255, 255), 1)
        kmh = self.speed * 3.6
        _teks(img, f"{kmh:.0f} km/j", (gx, bot_ + int(26 * s)), 0.55 * s, (255, 255, 255), 1)

    # ------------------------------------------------------------ layar-layar
    def _petunjuk(self, img, now, cx, cy, s, size=None):
        """Gambar petunjuk: telapak miring kiri-kanan dengan panah, dan panah naik-turun."""
        size = size or 70 * s
        ang = 28 * math.sin(now * 2.0)
        gambar_telapak(img, (cx - 0.9 * size, cy + 0.85 * size), size, ang)
        # panah lengkung kiri-kanan di atas telapak
        c = (int(cx - 0.9 * size), int(cy + 0.85 * size))
        rr = int(1.9 * size)
        cv2.ellipse(img, c, (rr, rr), 0, -128, -100, EMAS, max(2, int(5 * s)), A_)
        cv2.ellipse(img, c, (rr, rr), 0, -80, -52, EMAS, max(2, int(5 * s)), A_)
        for a_deg, sgn in ((-128, -1), (-52, 1)):
            a = math.radians(a_deg)
            tip = (c[0] + math.cos(a) * rr, c[1] + math.sin(a) * rr)
            tang = (-math.sin(a) * sgn, math.cos(a) * sgn)
            cv2.arrowedLine(img, _ip((tip[0] - tang[0] * 2, tip[1] - tang[1] * 2)), _ip((tip[0] + tang[0] * 22 * s,
                            tip[1] + tang[1] * 22 * s)), EMAS, max(2, int(5 * s)), A_, tipLength=0.9)
        # telapak kedua naik-turun
        bob = math.sin(now * 2.0 + 1.5) * 0.35 * size
        hx = cx + 0.9 * size
        gambar_telapak(img, (hx, cy + 0.85 * size + bob), size * 0.8, 0)
        ax = int(hx + 0.85 * size)
        cv2.arrowedLine(img, (ax, int(cy + 0.4 * size)), (ax, int(cy - 0.75 * size)), CYAN, max(2, int(5 * s)), A_,
                        tipLength=0.3)
        cv2.arrowedLine(img, (ax, int(cy + 0.9 * size)), (ax, int(cy + 2.0 * size)), CYAN, max(2, int(5 * s)), A_,
                        tipLength=0.3)
        text(img, "NAIK", (ax + 12 * s, cy - 0.45 * size), 0.6 * s, CYAN, 2)
        text(img, "TURUN", (ax + 12 * s, cy + 1.9 * size), 0.6 * s, CYAN, 2)
        tw = cv2.getTextSize("BELOK", cv2.FONT_HERSHEY_SIMPLEX, 0.6 * s, 2)[0][0]
        text(img, "BELOK", (c[0] - rr * 0.62 - tw - 10 * s, c[1] - rr * 0.72), 0.6 * s, EMAS, 2)

    def _layar_pilih(self, img, now, w, h, s):
        dim(img, 0.35)
        text_center(img, "BALAP DRONE", w / 2, h * 0.2, 2.2 * s, EMAS, 6)
        sub = "Terbangkan drone melewati gerbang dengan telapak tanganmu"
        text_center(img, sub, w / 2, h * 0.265, _muat(sub, 0.75 * s, 2, w - 2 * 284 * s), (255, 255, 255), 2)
        self._petunjuk(img, now, w / 2, h * 0.405, s, 58 * s)
        text_center(img, "MIRINGKAN TELAPAK = BELOK   |   NAIK / TURUNKAN TANGAN = NAIK / TURUN   |   KEPAL = REM",
                    w / 2, h * 0.605, 0.6 * s, (255, 255, 255), 2)
        btn = dict(self.buttons(w, h))
        ket = {"DRONE:BALAPAN": ("20 gerbang, kejar waktu tercepat",
                                 "TERBAIK " + (_waktu2(self.scores.data["drone_balapan"])
                                               if "drone_balapan" in self.scores.data else "-")),
               "DRONE:BEBAS": ("tanpa akhir, jaga baterai",
                               "TERBAIK " + (str(self.scores.data["drone_bebas"])
                                             if "drone_bebas" in self.scores.data else "-"))}
        for lab, (a, b) in ket.items():
            if lab in btn:
                x0, y0, x1, y1 = btn[lab]
                text_center(img, a, (x0 + x1) / 2, y1 + 28 * s, 0.6 * s, (235, 235, 235), 2)
                text_center(img, b, (x0 + x1) / 2, y1 + 56 * s, 0.6 * s, EMAS, 2)

    def _layar_siap(self, img, now, w, h, s):
        if self.siap_fase == 0:
            _panel(img, w * 0.26, h * 0.16, w * 0.74, h * 0.71, 0.72, 22)
            judul = "TAHAN TELAPAK TANGAN TEGAK DI DEPAN KAMERA"
            text_center(img, judul, w / 2, h * 0.22, _muat(judul, 0.85 * s, 2, w * 0.44), (255, 255, 255), 2)
            self._petunjuk(img, now, w / 2, h * 0.39, s, 54 * s)
            c = (int(w / 2), int(h * 0.62))
            games.progress_ring(img, c, 26 * s, self.kal_prog, EMAS)
            msg = "MENGUKUR POSISI TANGAN..." if self.ada else "ANGKAT TANGANMU KE DEPAN KAMERA"
            text_center(img, msg, w / 2, h * 0.685, 0.65 * s, EMAS if self.ada else (120, 160, 255), 2)
        else:
            text_center(img, "SIAP?", w / 2, h * 0.42, 2.4 * s, EMAS, 5)

    def _layar_jeda(self, img, now, w, h, s):
        _panel(img, w * 0.3, h * 0.28, w * 0.7, h * 0.63, 0.55, 25)
        text_center(img, "JEDA", w / 2, h * 0.36, 1.8 * s, EMAS, 4)
        text_center(img, "Angkat tanganmu ke depan kamera", w / 2, h * 0.43, 0.8 * s, (255, 255, 255), 2)
        gambar_telapak(img, (w / 2, h * 0.595), 52 * s, 12 * math.sin(now * 3))

    def _layar_selesai(self, img, now, w, h, s):
        dim(img, 0.45)
        if self.mode == "BALAPAN":
            text_center(img, "FINIS!", w / 2, h * 0.3, 2.0 * s, EMAS, 5)
            text_center(img, f"WAKTU {_waktu2(self.hasil)}", w / 2, h * 0.42, 1.6 * s, (255, 255, 255), 4)
            extra = (f"SEMPURNA {self.perfect}/{GERBANG_BALAPAN}  |  TERLEWAT {self.missed}  |  JATUH {self.crashes}"
                     f"  |  PENALTI +{self.penalti:.0f} DTK")
            best = ("REKOR BARU!" if self.new_best else
                    "TERBAIK: " + _waktu2(self.scores.data.get("drone_balapan", self.hasil)))
        else:
            text_center(img, "BATERAI HABIS!", w / 2, h * 0.3, 1.8 * s, (90, 90, 255), 5)
            text_center(img, f"SKOR {self.hasil}", w / 2, h * 0.42, 1.6 * s, (255, 255, 255), 4)
            extra = (f"GERBANG {self.passed}  |  SEMPURNA {self.perfect}  |  BERUNTUN {self.best_streak}"
                     f"  |  TERCEPAT {self.top_speed * 3.6:.0f} km/j")
            best = "REKOR BARU!" if self.new_best else f"TERBAIK: {self.scores.best('drone_bebas')}"
        text_center(img, extra, w / 2, h * 0.52, 0.75 * s, (255, 255, 255), 2)
        text_center(img, best, w / 2, h * 0.61, 1.0 * s, (80, 230, 80) if self.new_best else (220, 220, 220), 2)
        self._gambar_partikel(img, now)
