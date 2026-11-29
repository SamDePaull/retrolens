"""Retrolens - permainan KETAPEL: robohkan benteng robot dengan ketapel.

CUBIT (jempol + telunjuk) peluru di ketapel, TARIK ke samping / belakang, lalu LEPAS cubitan = tembak.
Balok kardus, kaca, besi dan robot jatuh, terguling dan saling menimpa (fisika pymunk).
Semua robot hancur = menang. Sisa peluru = bonus & bintang."""
import math
import random

import cv2
import numpy as np

from games import Game, blend_circle, blend_rect, dim, dist, draw_button, text, text_center, ui_scale
from render3d import Camera, Mesh, beam_faces, draw_faces, mesh_faces

try:
    import pymunk
except ImportError:  # dipasang lewat requirements.txt; tanpa pymunk permainan hanya menampilkan pesan
    pymunk = None

# ===================== PENGATURAN =====================
TARIK_MAKS = 0.2         # tarikan karet terjauh, x tinggi layar
KECEPATAN_MAKS = 1150    # kecepatan peluru saat ditarik penuh (dunia permainan = 1280 x 720)
GRAVITASI = 900
PRATINJAU = 0.55         # panjang garis bidikan, dalam detik lintasan (0 = tanpa garis bidikan)
CUBIT_TUTUP = 0.35       # jarak jempol-telunjuk / ukuran tangan: di bawah ini = mencubit
CUBIT_BUKA = 0.55        # di atas ini = cubitan dilepas
# ======================================================

DW, DH, TANAH = 1280, 720, 660          # ukuran dunia, tinggi permukaan tanah
KETAPEL_X, KANTONG = 210, (210.0, 512.0)  # tiang ketapel, posisi peluru saat siap ditarik
DMG_MIN = 350            # impuls benturan di bawah ini tidak merusak (beban diam, sentuhan kecil)

# Bahan balok (warna BGR)
BAHAN = {
    "kardus": dict(dens=0.6, hp=900, fric=0.9, elas=0.1, col=(95, 155, 205), gelap=(45, 90, 135), skor=300),
    "kaca":   dict(dens=1.0, hp=450, fric=0.4, elas=0.1, col=(240, 220, 175), gelap=(200, 165, 110), skor=500),
    "besi":   dict(dens=2.8, hp=3200, fric=0.7, elas=0.05, col=(170, 165, 160), gelap=(90, 85, 80), skor=800),
}
PELURU = {
    "BATU": dict(r=20, dens=4.0, col=(135, 140, 145), gelap=(80, 85, 90)),
    "BESI": dict(r=16, dens=12.0, col=(95, 95, 105), gelap=(40, 40, 45)),     # berat: menembus kaca & kardus
    "BOM":  dict(r=22, dens=3.0, col=(45, 45, 50), gelap=(20, 20, 20)),       # cubit lagi saat terbang = meledak
    "PECAH": dict(r=18, dens=4.0, col=(70, 175, 90), gelap=(30, 100, 45)),    # cubit lagi saat terbang = jadi 3
    "MAGNET": dict(r=21, dens=5.0, col=(60, 60, 210), gelap=(30, 30, 120)),   # cubit lagi / setelah kena = menarik besi
}
TEBAL = 70               # tebal balok ke dalam layar (tampilan 3D)
LAMBAT = 0.3             # kecepatan waktu saat gerak lambat (ledakan besar, BOS hancur, runtuhan besar)
ROBOT = dict(s=46, dens=1.2, hp=850, skor=5000, col=(175, 165, 120), gelap=(95, 85, 55))
BOS = dict(s=90, dens=1.5, hp=4000, skor=15000, col=(150, 90, 150), gelap=(80, 40, 80))


class _B:
    """Penyusun level: semua ukuran dalam satuan dunia, 'bottom' = y alas benda."""

    def __init__(self, name, ammo):
        self.name, self.ammo, self.items = name, ammo, []

    def box(self, mat, x, bottom, w, h):
        self.items.append(("b", mat, x, bottom - h / 2, w, h))
        return bottom - h

    def robot(self, x, bottom, boss=False):
        s = (BOS if boss else ROBOT)["s"]
        self.items.append(("r", x, bottom - s / 2, boss))
        return bottom - s

    def frame(self, mat, x, bottom, span, h, t=20, plank_mat=None):
        """Dua tiang + papan di atasnya. Kembalikan y permukaan atas papan."""
        self.box(mat, x - span / 2, bottom, t, h)
        self.box(mat, x + span / 2, bottom, t, h)
        return self.box(plank_mat or mat, x, bottom - h, span + t + 16, t)

    def hill(self, x0, x1, top):
        self.items.append(("s", x0, top, x1, TANAH))
        return top


def make_levels():
    G = TANAH
    L = []

    b = _B("POS JAGA", ["BATU", "BATU", "BATU"])
    top = b.frame("kardus", 920, G, 120, 110)
    b.robot(920, G)
    b.robot(920, top)
    L.append(b)

    b = _B("PIRAMIDA", ["BOM", "BESI", "BATU", "BATU"])
    b.box("kardus", 880, G, 60, 60)
    b.box("kardus", 1040, G, 60, 60)
    b.robot(960, G)
    y = b.box("kardus", 960, G - 60, 240, 20)
    b.box("besi", 905, y, 40, 60)
    b.box("besi", 1015, y, 40, 60)
    b.robot(960, y)
    y = b.box("kaca", 960, y - 60, 180, 20)
    b.robot(960, y)
    L.append(b)

    b = _B("MENARA KACA", ["BATU", "BATU", "BESI"])
    y = b.frame("kardus", 960, G, 110, 100, plank_mat="kaca")
    b.robot(960, G)
    y2 = b.frame("kaca", 960, y, 110, 100)
    b.robot(960, y)
    b.robot(960, y2)
    L.append(b)

    b = _B("TEMBOK BESI", ["BATU", "BOM", "BOM"])
    b.box("besi", 790, G, 30, 170)
    b.frame("kardus", 950, G, 100, 90)
    b.robot(950, G)
    y = b.frame("kardus", 1110, G, 100, 90)
    b.robot(1110, G)
    b.robot(1110, y)
    L.append(b)

    b = _B("DUA BENTENG", ["BATU", "BESI", "BOM", "BATU"])
    y = b.frame("besi", 820, G, 110, 100, plank_mat="kardus")
    b.robot(820, G)
    b.box("kaca", 820, y, 30, 60)
    y = b.frame("kaca", 1090, G, 110, 100)
    b.robot(1090, G)
    y2 = b.frame("kardus", 1090, y, 110, 90)
    b.robot(1090, y)
    b.robot(1090, y2)
    L.append(b)

    b = _B("MARKAS BOS", ["BESI", "BOM", "BOM", "BATU"])
    top = b.hill(880, 1200, 560)
    y = b.frame("besi", 1040, top, 150, 130, t=24)
    b.robot(1040, top, boss=True)
    b.robot(1040, y)
    y = b.frame("kaca", 760, G, 90, 80)
    b.robot(760, G)
    b.box("kardus", 760, y, 40, 40)
    L.append(b)

    b = _B("GUDANG BESI", ["MAGNET", "MAGNET", "BATU"])
    y = b.frame("besi", 900, G, 110, 110, plank_mat="besi")
    b.robot(900, G)
    b.robot(900, y)
    b.box("besi", 1030, G, 40, 150)
    y = b.frame("besi", 1140, G, 100, 100, plank_mat="kardus")
    b.robot(1140, G)
    b.robot(1140, y)
    L.append(b)

    b = _B("BENTENG LEBAR", ["PECAH", "PECAH", "BOM"])
    for x in (760, 900, 1040, 1180):
        y = b.frame("kaca", x, G, 80, 70)
        b.robot(x, G)
    b.box("kardus", 830, G - 90, 60, 20)
    b.robot(970, G - 90)
    L.append(b)
    return L


LEVELS = make_levels()


def _rrect(w, h, r, n=4):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0),
                       (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _star(c, r, filled, img, col):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a)))
    pts = np.array(pts, np.int32)
    if filled:
        cv2.fillPoly(img, [pts], col, cv2.LINE_AA)
    cv2.polylines(img, [pts], True, (20, 20, 20) if filled else (200, 200, 200), max(2, int(r / 10)), cv2.LINE_AA)


def _ballistic(p0, v, t):
    return p0[0] + v[0] * t, p0[1] + v[1] * t + 0.5 * GRAVITASI * t * t


class Ketapel(Game):
    NAME = "KETAPEL"
    HELP = ["KETAPEL: CUBIT peluru di ketapel, TARIK ke samping/belakang, LEPAS cubitan = tembak!",
            "Hancurkan semua robot | BESI = berat | BOM: cubit lagi saat terbang = MELEDAK"]

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.level = None
        self.last_sfx = {}
        self.space = None
        self.state = "siap"
        self.objs, self.particles, self.popups, self.trail, self.last_trail = [], [], [], [], []
        self.shake_t, self.flash = -9.0, None
        self.cam = Camera()
        self.mesh_cache = {}
        self.slow_t, self.focus = -9.0, (DW / 2, DH / 2)
        self.cam_t, self.cam_d = np.array([DW / 2 + 20, 430.0]), 1300.0
        self.magnet = None
        self.acc = 0.0
        self.destroy_log = []

    # ---------- level ----------
    def unlocked(self, i):
        return i == 0 or self.scores.best(f"ketapel{i}_bintang") > 0

    def enter(self, now):
        if self.level is None:  # mulai dari level pertama yang belum dimenangkan
            self.level = next((i for i in range(len(LEVELS)) if not self.scores.best(f"ketapel{i + 1}_bintang")), 0)
        self.load(self.level, now)
        self.state = "pilih"  # tampilkan daftar level dulu

    def load(self, i, now):
        self.level = i
        self.state, self.t0 = "siap", now
        self.score, self.stars, self.new_best = 0, 0, False
        self.ammo = list(LEVELS[i].ammo)
        self.objs, self.particles, self.popups, self.trail, self.last_trail = [], [], [], [], []
        self.proj = None          # peluru yang sedang terbang (dict objek)
        self.grab = None          # {"key", "pt", "seen", "hist"} saat karet ditarik
        self.pull = (0.0, 0.0)
        self.pinch = {}           # tangan -> sedang mencubit?
        self.hand_pts = []        # (titik cubit, mencubit?) untuk kursor
        self.win_t = self.wait_t = None
        self._now = now
        self.armed = False        # kerusakan baru dihitung setelah benda selesai mengendap
        self.shake_t, self.flash = -9.0, None
        self.slow_t, self.magnet, self.acc, self.destroy_log = -9.0, None, 0.0, []
        if pymunk is None:
            return
        sp = pymunk.Space()
        sp.gravity = (0, GRAVITASI)
        sp.iterations = 25
        sp.sleep_time_threshold = 0.6
        ground = pymunk.Segment(sp.static_body, (-2000, TANAH + 20), (4000, TANAH + 20), 20)
        ground.friction, ground.elasticity = 1.0, 0.1
        sp.add(ground)
        self.statics = []
        self.shape_obj = {}
        for it in LEVELS[i].items:
            if it[0] == "s":
                _, x0, y0, x1, y1 = it
                sh = pymunk.Poly(sp.static_body, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
                sh.friction = 1.0
                sp.add(sh)
                self.statics.append((x0, y0, x1, y1))
            elif it[0] == "b":
                _, mat, x, y, w, h = it
                m = BAHAN[mat]
                self._add(sp, dict(kind="blok", mat=mat, w=w, h=h, hp=m["hp"]), (x, y), w, h,
                          w * h * m["dens"] / 1000, m["fric"], m["elas"])
            else:
                _, x, y, boss = it
                r = BOS if boss else ROBOT
                self._add(sp, dict(kind="robot", boss=boss, w=r["s"], h=r["s"], hp=r["hp"]), (x, y), r["s"], r["s"],
                          r["s"] ** 2 * r["dens"] / 1000, 0.8, 0.1)
        sp.on_collision(post_solve=self._post_solve)
        self.space = sp

    def _add(self, sp, o, pos, w, h, mass, fric, elas):
        body = pymunk.Body(mass, pymunk.moment_for_box(mass, (w, h)))
        body.position = pos
        sh = pymunk.Poly.create_box(body, (w - 1, h - 1), 0.5)
        sh.friction, sh.elasticity = fric, elas
        sp.add(body, sh)
        o.update(body=body, shape=sh, dmg=0.0, seed=random.random() * 100)
        self.objs.append(o)
        self.shape_obj[sh] = o
        return o

    def _post_solve(self, arb, space, data):
        imp = arb.total_impulse.length
        for sh in arb.shapes:
            o = self.shape_obj.get(sh)
            if o is None:
                continue
            if o["kind"] == "peluru":
                if imp > 150 and o.get("hit_t") is None:
                    o["hit_t"] = self._now
            elif self.armed and imp > DMG_MIN:
                o["dmg"] += imp - DMG_MIN

    # ---------- tombol ----------
    def level_tiles(self, w, h):
        s = ui_scale(w)
        cols = 4
        bw, bh, gap = int(250 * s), int(110 * s), int(14 * s)
        x0 = (w - cols * bw - (cols - 1) * gap) // 2
        y0 = self.top + int(80 * s)
        out = []
        for i in range(len(LEVELS)):
            r, c = divmod(i, cols)
            x, y = x0 + c * (bw + gap), y0 + r * (bh + gap)
            out.append((f"KETAPEL:LV {i + 1}", (x, y, x + bw, y + bh)))
        return out

    def buttons(self, w, h):
        if self.state == "pilih":
            return [t for i, t in enumerate(self.level_tiles(w, h)) if self.unlocked(i)]
        if self.state == "menang":
            last = self.level == len(LEVELS) - 1
            return self.center_buttons(["KETAPEL:ULANGI", "KETAPEL:" + ("DARI AWAL" if last else "LANJUT"),
                                        "KETAPEL:PILIH LEVEL"], w, h, 0.72, bw=220)
        if self.state == "kalah":
            return self.center_buttons(["KETAPEL:ULANGI", "KETAPEL:PILIH LEVEL"], w, h, 0.72, bw=220)
        s = ui_scale(w)
        x0, y0 = int(14 * s), self.top + int(88 * s)
        return [("KETAPEL:ULANG", (x0, y0, x0 + int(110 * s), y0 + int(36 * s))),
                ("KETAPEL:LEVEL", (x0 + int(120 * s), y0, x0 + int(230 * s), y0 + int(36 * s)))]

    def draw_ui(self, img, now, hover=None):
        if self.state != "pilih":
            return super().draw_ui(img, now, hover)
        h, w = img.shape[:2]
        s = ui_scale(w)
        for i, (label, (x0, y0, x1, y1)) in enumerate(self.level_tiles(w, h)):
            ok = self.unlocked(i)
            blend_rect(img, x0, y0, x1, y1, (45, 45, 45) if ok else (25, 25, 25), 0.8)
            cv2.rectangle(img, (x0, y0), (x1, y1), (255, 255, 255) if label == hover else (90, 90, 90),
                          3 if label == hover else 1)
            text(img, f"{i + 1}. {LEVELS[i].name}", (x0 + 12 * s, y0 + 30 * s), 0.6 * s,
                 (255, 255, 255) if ok else (120, 120, 120), 2)
            if ok:
                stars = self.scores.best(f"ketapel{i + 1}_bintang")
                for k in range(3):
                    _star((x0 + (40 + k * 46) * s, y0 + 66 * s), 17 * s, k < stars, img, (0, 215, 255))
                best = self.scores.best(f"ketapel{i + 1}")
                if best:
                    text(img, f"{best}", (x0 + 160 * s, y0 + 96 * s), 0.5 * s, (200, 200, 200), 1)
                for k, am in enumerate(LEVELS[i].ammo):  # peluru level ini
                    cv2.circle(img, (int(x1 - (16 + k * 18) * s), int(y0 + 66 * s)), int(7 * s), PELURU[am]["col"], -1,
                               cv2.LINE_AA)
            else:
                text_center(img, "TERKUNCI", (x0 + x1) // 2, int(y0 + 75 * s), 0.7 * s, (120, 120, 120), 2)

    def click(self, label, now):
        if label.startswith("KETAPEL:LV "):
            self.load(int(label.split()[-1]) - 1, now)
        elif label in ("KETAPEL:PILIH LEVEL", "KETAPEL:LEVEL"):
            self.state = "pilih"
        elif label in ("KETAPEL:ULANGI", "KETAPEL:ULANG"):
            self.load(self.level, now)
        elif label == "KETAPEL:LANJUT":
            self.load(self.level + 1, now)
        elif label == "KETAPEL:DARI AWAL":
            self.load(0, now)

    # ---------- alat bantu ----------
    def _set_cam(self, w, h, now, dt=0.0):
        """Kamera 3D sedikit dari samping; saat gerak lambat mendekat ke titik kejadian."""
        slow = now - self.slow_t < 1.2
        tgt = np.array(self.focus if slow else (DW / 2 + 20, 430.0))
        dd = 950.0 if slow else 1300.0
        k = min(1.0, dt * (5 if slow else 2.5))
        self.cam_t = self.cam_t + (tgt - self.cam_t) * k
        self.cam_d += (dd - self.cam_d) * k
        self.cam.set(w, h, (self.cam_t[0], self.cam_t[1], 0), -0.16, 0.1, self.cam_d, zoom=1.0, cy=0.55)

    def _P(self, x, y, z=0.0):
        q = self.cam.project(np.array([[x, y, z]], np.float64))[0][0]
        return int(q[0]), int(q[1])

    def _scale(self):
        return self.cam.f / self.cam_d

    def _to_world(self, p):
        return self.cam.unproject(p[0], p[1])

    def _timescale(self, now):
        a = now - self.slow_t
        return LAMBAT if a < 0.9 else LAMBAT + (1 - LAMBAT) * min(1.0, (a - 0.9) / 0.3)

    def _slowmo(self, at, now):
        if now - self.slow_t > 1.0:
            self.slow_t, self.focus = now, (float(at[0]), float(at[1]))

    def _play(self, ev, now, gap=0.12):
        if now - self.last_sfx.get(ev, -9) > gap:
            self.last_sfx[ev] = now
            self.sfx(ev)

    def _popup(self, msg, at, color, now, big=False):
        self.popups.append((msg, at[0], at[1], now, color, big))

    def _remove(self, o):
        if o in self.objs:
            self.objs.remove(o)
            self.space.remove(o["body"], o["shape"])
            self.shape_obj.pop(o["shape"], None)

    def _burst(self, at, n, cols, speed, now, kind="kepingan", life=(0.5, 1.1), size=(4, 10)):
        for _ in range(n):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(0.2, 1.0) * speed
            self.particles.append(dict(x=at[0], y=at[1], vx=math.cos(a) * sp, vy=math.sin(a) * sp - speed * 0.3,
                                       col=random.choice(cols), size=random.uniform(*size), t0=now,
                                       life=random.uniform(*life), ang=random.uniform(0, 6.3),
                                       spin=random.uniform(-12, 12), kind=kind))

    def robots_left(self):
        return sum(1 for o in self.objs if o["kind"] == "robot")

    # ---------- aksi ----------
    def _spawn(self, kind, pos, vel, now, r=None):
        p = PELURU[kind]
        r = r or p["r"]
        mass = math.pi * r ** 2 * p["dens"] / 1000
        body = pymunk.Body(mass, pymunk.moment_for_circle(mass, 0, r))
        body.position, body.velocity = pos, vel
        sh = pymunk.Circle(body, r)
        sh.friction, sh.elasticity = 0.7, 0.3
        self.space.add(body, sh)
        o = dict(kind="peluru", ammo=kind, body=body, shape=sh, r=r, t_fire=now, hit_t=None, slow_t=None,
                 dmg=0.0, hp=1e9, used=False)
        self.objs.append(o)
        self.shape_obj[sh] = o
        return o

    def _fire(self, now):
        kind = self.ammo.pop(0)
        k = KECEPATAN_MAKS / (TARIK_MAKS * DH)
        self.proj = self._spawn(kind, (KANTONG[0] + self.pull[0], KANTONG[1] + self.pull[1]),
                                (-self.pull[0] * k, -self.pull[1] * k), now)
        self.last_trail, self.trail = self.trail, []
        self.pull = (0.0, 0.0)
        self._play("lempar", now)

    def _special(self, o, now):
        """Kemampuan peluru saat dicubit lagi di udara."""
        b = o["body"]
        if o["ammo"] == "BOM":
            self._explode(o, now)
            self.proj = None
        elif o["ammo"] == "PECAH" and not o["used"]:
            o["used"] = True
            v = b.velocity
            for a in (-0.22, 0.22):
                c, sn = math.cos(a), math.sin(a)
                self._spawn("PECAH", (b.position.x, b.position.y), (v.x * c - v.y * sn, v.x * sn + v.y * c), now, r=15)
            self._burst((b.position.x, b.position.y), 10, [(120, 230, 140), (255, 255, 255)], 300, now, "api",
                        (0.2, 0.4), (2, 4))
            self._popup("PECAH!", (b.position.x, b.position.y - 40), (120, 230, 140), now)
            self._play("pilih", now, 0)
        elif o["ammo"] == "MAGNET" and not o["used"]:
            o["used"] = True
            self.magnet = (o, now)
            self._popup("MAGNET!", (b.position.x, b.position.y - 40), (120, 120, 255), now)
            self._play("petir", now, 0)

    def _magnet_force(self, now):
        """Magnet menarik balok besi & robot (kaleng) di dekatnya selama 1,6 detik."""
        if self.magnet is None:
            return
        o, t0 = self.magnet
        if now - t0 > 1.6 or o not in self.objs:
            self.magnet = None
            return
        mp = o["body"].position
        for t in self.objs:
            if t is o or not (t["kind"] == "robot" or t.get("mat") == "besi"):
                continue
            d = mp - t["body"].position
            L = d.length
            if 1 < L < 340:
                t["body"].activate()
                f = t["body"].mass * 2600 * (1 - L / 340)
                t["body"].apply_force_at_world_point((d.x / L * f, d.y / L * f), t["body"].position)

    def _explode(self, o, now):
        at = (float(o["body"].position.x), float(o["body"].position.y))
        self._remove(o)
        rad = 180
        for t in list(self.objs):
            if t["kind"] == "peluru":
                continue
            d = dist(at, t["body"].position)
            if d < rad:
                f = 1 - d / rad
                dx, dy = (t["body"].position.x - at[0]) / max(d, 1), (t["body"].position.y - at[1]) / max(d, 1)
                t["body"].activate()
                t["body"].apply_impulse_at_world_point((dx * 2600 * f, (dy - 0.4) * 2600 * f), t["body"].position)
                t["dmg"] += 1500 * f
        self._burst(at, 50, [(0, 200, 255), (0, 120, 255), (200, 240, 255)], 900, now, "api", (0.3, 0.7), (3, 7))
        self._burst(at, 14, [(70, 70, 70), (100, 100, 100)], 250, now, "asap", (0.6, 1.1), (16, 30))
        self.flash = (at, now)
        self.shake_t = now
        self._slowmo(at, now)
        self._play("ledak", now, 0)

    def _destroy(self, o, now):
        at = (float(o["body"].position.x), float(o["body"].position.y))
        self._remove(o)
        self.destroy_log = [t for t in self.destroy_log if now - t < 0.4] + [now]
        if len(self.destroy_log) >= 3:  # runtuhan besar
            self._slowmo(at, now)
        if o["kind"] == "robot":
            r = BOS if o["boss"] else ROBOT
            self.score += r["skor"]
            self._burst(at, 30 if o["boss"] else 16, [r["col"], r["gelap"], (60, 60, 60)], 500, now, "kepingan")
            self._burst(at, 12 if o["boss"] else 6, [(170, 170, 170)], 420, now, "baut", size=(5, 8))
            self._burst(at, 16, [(0, 230, 255), (255, 255, 255)], 700, now, "api", (0.2, 0.5), (2, 4))
            self._popup(f"+{r['skor']}", (at[0], at[1] - 30), (80, 230, 80), now, True)
            self._play("robot", now)
            if o["boss"]:
                self.shake_t = now
                self._slowmo(at, now)
        else:
            m = BAHAN[o["mat"]]
            self.score += m["skor"]
            n = int(np.clip(o["w"] * o["h"] / 250, 6, 22))
            self._burst(at, n, [m["col"], m["gelap"]], 380, now, "kepingan")
            self._popup(f"+{m['skor']}", at, (255, 255, 255), now)
            self._play("pecah" if o["mat"] == "kaca" else "rusak", now)

    # ---------- tangan ----------
    def _hands(self, hands, labels, now):
        keys = list(labels) if len(set(labels)) == len(labels) and all(labels) else [str(i) for i in range(len(hands))]
        info = []
        for p, key in zip(hands, keys):
            s = max(1.0, dist(p[0], p[9]))
            r = dist(p[4], p[8]) / s
            was = self.pinch.get(key, False)
            closed = r < CUBIT_TUTUP or (was and r < CUBIT_BUKA)
            pt = ((p[4][0] + p[8][0]) / 2, (p[4][1] + p[8][1]) / 2)
            info.append((key, pt, closed, closed and not was))
            self.pinch[key] = closed
        for k in list(self.pinch):
            if k not in keys:
                del self.pinch[k]
        self.hand_pts = [(pt, closed) for _, pt, closed, _ in info]
        return info

    def _control(self, info, now):
        if self.grab is not None:
            g = self.grab
            cand = [(dist(pt, g["pt"]), key, pt, closed) for key, pt, closed, _ in info]
            cand = [c for c in cand if c[0] < 0.25 * self.h]
            if not cand:
                if now - g["seen"] > 0.25:  # tangan hilang: batal, peluru kembali ke kantong
                    self.grab, self.pull = None, (0.0, 0.0)
                return
            _, key, pt, closed = min(cand)
            g["seen"] = now
            if closed:
                g["pt"] = pt
                wx, wy = self._to_world(pt)
                dx, dy = wx - KANTONG[0], wy - KANTONG[1]
                L = math.hypot(dx, dy)
                mx = TARIK_MAKS * DH
                if L > mx:
                    dx, dy = dx / L * mx, dy / L * mx
                self.pull = (self.pull[0] * 0.4 + dx * 0.6, self.pull[1] * 0.4 + dy * 0.6)
                g["hist"].append((now, self.pull))
                g["hist"] = [q for q in g["hist"] if now - q[0] < 0.3]
                if math.hypot(*self.pull) > 0.3 * mx and not g.get("tense"):
                    g["tense"] = True
                    self._play("tarik", now)
            else:
                # Pakai tarikan sesaat SEBELUM jari dibuka (saat membuka, titik cubit ikut bergeser)
                old = [q for q in g["hist"] if now - q[0] >= 0.06]
                if old:
                    self.pull = old[-1][1]
                self.grab = None
                if math.hypot(*self.pull) > 0.25 * TARIK_MAKS * DH:
                    self._fire(now)
                else:
                    self.pull = (0.0, 0.0)
            return
        if self.proj is not None:
            if any(fresh for *_, fresh in info):
                self._special(self.proj, now)
            return
        if not self.ammo or self.state != "main":
            return
        pouch = self._P(*KANTONG)
        for key, pt, closed, fresh in info:
            if fresh and dist(pt, pouch) < 0.14 * self.h:
                self.grab = dict(key=key, pt=pt, seen=now, hist=[])
                self._play("pilih", now)
                break

    # ---------- per frame ----------
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self._now = now
        if self.space is None:
            return
        dt = min(max(dt, 0.0), 0.05)
        self._set_cam(w, h, now, dt)
        info = self._hands(hands, labels, now)
        if self.state == "pilih":
            return
        if self.state == "siap" and now - self.t0 > 1.6:
            self.state = "main"
        if self.state in ("siap", "main"):
            self._control(info, now)

        # Fisika: langkah kecil tetap supaya tumpukan stabil; saat gerak lambat waktunya diperlambat
        self.armed = now - self.t0 > 1.2
        ts = self._timescale(now)
        self.acc = min(self.acc + dt * ts, 6 / 120)
        while self.acc >= 1 / 120:
            self.acc -= 1 / 120
            self._magnet_force(now)
            self.space.step(1 / 120)
        dt = dt * ts  # partikel ikut melambat

        for o in list(self.objs):
            b = o["body"]
            if not (-300 < b.position.x < DW + 300 and b.position.y < DH + 300):
                if o["kind"] == "peluru":
                    self._remove(o)
                else:
                    self._destroy(o, now)  # jatuh keluar layar = hancur
            elif o["dmg"] >= o["hp"]:
                self._destroy(o, now)

        p = self.proj
        if p is not None:
            if p not in self.objs:
                self.proj = None
            else:
                b = p["body"]
                if not self.trail or dist(self.trail[-1], b.position) > 18:
                    self.trail.append((float(b.position.x), float(b.position.y)))
                if p["ammo"] == "BOM" and p["hit_t"] is not None and now - p["hit_t"] > 1.0:
                    self._explode(p, now)
                    self.proj = None
                elif p["ammo"] == "MAGNET" and p["hit_t"] is not None and not p["used"] and now - p["hit_t"] > 0.25:
                    self._special(p, now)
                elif b.velocity.length < 25:
                    p["slow_t"] = p["slow_t"] or now
                    if now - p["slow_t"] > 0.8:
                        self.proj = None
                else:
                    p["slow_t"] = None
                if self.proj is not None and now - p["t_fire"] > 7:
                    self.proj = None

        # Selesai: semua robot hancur = menang; peluru habis & semua tenang = kalah
        if self.state == "main":
            if self.robots_left() == 0:
                self.win_t = self.win_t or now
                if now - self.win_t > 1.2:
                    self._win(now)
            elif not self.ammo and self.proj is None and self.grab is None:
                calm = all(o["body"].velocity.length < 30 for o in self.objs if o["kind"] != "peluru")
                self.wait_t = self.wait_t or now
                if (calm and now - self.wait_t > 1.5) or now - self.wait_t > 6:
                    self.state, self.t0 = "kalah", now
                    self._play("kalah", now, 0)
            else:
                self.wait_t = None

        # Peluru lama yang sudah diam dibersihkan saat peluru berikutnya siap
        if self.proj is None:
            for o in [o for o in self.objs if o["kind"] == "peluru"]:
                if o["body"].velocity.length < 25:
                    self._burst(o["body"].position, 6, [(200, 200, 200)], 120, now, "asap", (0.3, 0.6), (8, 14))
                    self._remove(o)

        g = GRAVITASI
        for q in self.particles:
            q["vy"] += g * dt * (0.15 if q["kind"] == "asap" else 1.0)
            q["x"] += q["vx"] * dt
            q["y"] += q["vy"] * dt
            q["ang"] += q["spin"] * dt
            if q["kind"] != "asap" and q["y"] > TANAH:
                q["y"], q["vy"], q["vx"] = TANAH, -q["vy"] * 0.3, q["vx"] * 0.6
        self.particles = [q for q in self.particles if now - q["t0"] < q["life"]]
        self.popups = [pp for pp in self.popups if now - pp[3] < 1.2]

    def _win(self, now):
        left = len(self.ammo)
        bonus = 10000 * left
        self.score += bonus
        self.stars = min(3, 1 + left)
        if bonus:
            self._popup(f"BONUS PELURU +{bonus}", (DW / 2, DH * 0.45), (0, 255, 255), now, True)
        n = self.level + 1
        self.new_best = self.scores.submit(f"ketapel{n}", self.score)
        self.scores.submit(f"ketapel{n}_bintang", self.stars)
        self.state, self.t0 = "menang", now
        self._play("menang", now, 0)

    # ---------- gambar ----------
    def _mesh(self, w, h, d):
        key = (round(w), round(h), round(d))
        if key not in self.mesh_cache:
            self.mesh_cache[key] = Mesh([("box3", -w / 2, w / 2, -h / 2, h / 2, -d / 2, d / 2)])
        return self.mesh_cache[key]

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        if pymunk is None:
            dim(img, 0.5)
            text_center(img, "KETAPEL butuh library pymunk", w / 2, h * 0.45, 1.0 * s, (0, 255, 255), 2)
            text_center(img, "jalankan: ./retrolens.sh off && ./retrolens.sh on  (dipasang otomatis)", w / 2,
                        h * 0.45 + 40 * s, 0.7 * s, (255, 255, 255), 2)
            return
        if not hasattr(self.cam, "E"):
            self._set_cam(w, h, now, 1.0)
        sc = self._scale()
        P = self._P
        T = lambda v: max(1, int(round(v * sc)))  # tebal garis / jari-jari dalam piksel
        cam = self.cam

        # Tanah & bukit beton (lempeng 3D)
        faces = mesh_faces(cam, Mesh([("box3", -600, DW + 600, TANAH, TANAH + 140, -260, 260)]), (55, 105, 75), None)
        for x0, y0, x1, y1 in self.statics:
            faces += mesh_faces(cam, Mesh([("box3", x0, x1, y0, y1, -90, 90)]), (125, 130, 135), None)
        # Ketapel: tiang & cabang kayu
        wood = (40, 85, 140)
        base, fork = (KETAPEL_X, TANAH, 0), (KETAPEL_X, 560, 0)
        back, front = (KETAPEL_X + 24, 505, 6), (KETAPEL_X - 22, 508, -6)
        faces += beam_faces(cam, base, fork, 8, wood)
        faces += beam_faces(cam, fork, back, 6, wood)
        faces += beam_faces(cam, fork, front, 6, wood)
        draw_faces(img, faces, s, lambda c, v: None)
        for x0, y0, x1, y1 in self.statics:  # garis cor beton di muka bukit
            for yy in range(int(y0) + 25, int(y1), 25):
                cv2.line(img, P(x0, yy, -90), P(x1, yy, -90), (100, 105, 110), T(1))

        # Jejak tembakan sebelumnya & tembakan sekarang
        for pts, a in ((self.last_trail, 0.35), (self.trail, 0.9)):
            for i, q in enumerate(pts):
                if i % 2 == 0:
                    cv2.circle(img, P(*q), T(3 + (i % 4 == 0) * 2), tuple(int(255 * a) for _ in range(3)), -1, cv2.LINE_AA)

        # Balok & robot 3D: sisi tak tembus digambar dulu (urut kedalaman), lalu kaca tembus pandang
        solid, glass = [], []
        for o in self.objs:
            b = o["body"]
            if o["kind"] == "blok":
                m = BAHAN[o["mat"]]
                f = mesh_faces(cam, self._mesh(o["w"], o["h"], TEBAL), m["col"], None, angle=b.angle,
                               pos=(b.position.x, b.position.y), edge=m["gelap"] if o["mat"] != "kaca" else (255, 245, 215))
                (glass if o["mat"] == "kaca" else solid).extend(f)
            elif o["kind"] == "robot":
                r = BOS if o["boss"] else ROBOT
                solid += mesh_faces(cam, self._mesh(o["w"], o["h"], o["w"] * 0.8), r["col"], None, angle=b.angle,
                                    pos=(b.position.x, b.position.y))
        draw_faces(img, solid, s, lambda c, v: None)
        if glass:
            layer = img.copy()
            draw_faces(layer, glass, s, lambda c, v: None)
            cv2.addWeighted(layer, 0.55, img, 0.45, 0, dst=img)

        # Detail di muka depan (selotip, paku, retak, wajah robot) + peluru
        look = self.proj["body"].position if self.proj else (KANTONG[0], KANTONG[1])
        for o in self.objs:
            if o["kind"] == "blok":
                PF = lambda x, y: P(x, y, -TEBAL / 2)
                self._draw_block(img, o, PF, T)
            elif o["kind"] == "robot":
                d = -o["w"] * 0.4
                self._draw_robot(img, o, lambda x, y, d=d: P(x, y, d), T, now, look)
            else:
                self._draw_ammo(img, o["ammo"], o["body"].position, o["body"].angle, P, T, now, scale=o["r"] / PELURU[o["ammo"]]["r"])

        # Medan magnet
        if self.magnet is not None:
            o, t0 = self.magnet
            if o in self.objs:
                c = P(*o["body"].position)
                for k in range(3):
                    ph = ((now - t0) * 1.5 + k / 3) % 1
                    cv2.circle(img, c, T(40 + 300 * ph), (255, 120, 80), max(1, T(4 * (1 - ph))), cv2.LINE_AA)
                for t in self.objs:
                    if (t["kind"] == "robot" or t.get("mat") == "besi") and dist(t["body"].position, o["body"].position) < 340:
                        a, b2 = np.array(c, float), np.array(P(*t["body"].position), float)
                        pts = [a + (b2 - a) * u + np.random.normal(0, 6 * s, 2) * (0 < u < 1) for u in np.linspace(0, 1, 6)]
                        cv2.polylines(img, [np.array(pts, np.int32)], False, (255, 200, 120), max(1, T(2)), cv2.LINE_AA)

        # Karet ketapel & peluru di kantong
        band = (40, 40, 150)
        loaded = self.ammo and self.proj is None and self.state in ("siap", "main")
        pouch = (KANTONG[0] + self.pull[0], KANTONG[1] + self.pull[1])
        if loaded:
            r_ = PELURU[self.ammo[0]]["r"]
            d = math.hypot(*self.pull) or 1
            tail = (pouch[0] + self.pull[0] / d * r_, pouch[1] + self.pull[1] / d * r_) if self.grab else pouch
            cv2.line(img, P(*back), P(*tail), band, T(6), cv2.LINE_AA)
            self._draw_ammo(img, self.ammo[0], pouch, 0.0, P, T, now)
            cv2.line(img, P(*front), P(*tail), band, T(6), cv2.LINE_AA)
        else:
            cv2.line(img, P(*back), P(*front), band, T(5), cv2.LINE_AA)

        # Garis bidikan saat menarik
        if self.grab is not None and PRATINJAU > 0 and math.hypot(*self.pull) > 5:
            k = KECEPATAN_MAKS / (TARIK_MAKS * DH)
            v = (-self.pull[0] * k, -self.pull[1] * k)
            for i, t in enumerate(np.arange(0.06, PRATINJAU, 0.045)):
                q = _ballistic(pouch, v, t)
                r = T(6 * (1 - t / PRATINJAU) + 2)
                cv2.circle(img, P(*q), r + 1, (30, 30, 30), -1, cv2.LINE_AA)
                cv2.circle(img, P(*q), r, (255, 255, 255), -1, cv2.LINE_AA)
            pw = math.hypot(*self.pull) / (TARIK_MAKS * DH)
            text(img, f"{int(pw * 100)}%", (P(*pouch)[0] - 30 * s, P(*pouch)[1] + 50 * s), 0.6 * s,
                 (0, 255, 255) if pw > 0.95 else (255, 255, 255), 2)
        elif loaded and self.state == "main" and self.grab is None:
            pr = int(0.14 * h * (0.9 + 0.1 * math.sin(now * 5)))
            cv2.circle(img, P(*KANTONG), pr, (0, 255, 255), max(1, int(2 * s)), cv2.LINE_AA)
            if self.level == 0 and len(self.ammo) == len(LEVELS[0].ammo):
                text_center(img, "CUBIT DI SINI, TARIK, LEPAS!", P(*KANTONG)[0], P(*KANTONG)[1] - pr - 10 * s,
                            0.6 * s, (0, 255, 255), 2)
        if self.proj is not None and self.proj["ammo"] in ("BOM", "PECAH", "MAGNET") and not self.proj.get("used"):
            c = P(*self.proj["body"].position)
            text_center(img, "CUBIT!", c[0], c[1] - T(40), 0.6 * s, (0, 255, 255), 2)

        # Antrean peluru di samping ketapel
        for i, kind in enumerate(self.ammo[1:] if loaded else self.ammo):
            self._draw_ammo(img, kind, (KETAPEL_X - 60 - i * 44, TANAH - 22), 0.0, P, T, now, 0.8)

        # Partikel
        for q in self.particles:
            k = 1 - (now - q["t0"]) / q["life"]
            c = P(q["x"], q["y"])
            if q["kind"] == "asap":
                blend_circle(img, c, T(q["size"] * (1.6 - k)), q["col"], 0.6 * k)
            elif q["kind"] == "api":
                tail = P(q["x"] - q["vx"] * 0.03, q["y"] - q["vy"] * 0.03)
                cv2.line(img, tail, c, q["col"], T(q["size"] * k + 1), cv2.LINE_AA)
            elif q["kind"] == "baut":
                r = T(q["size"])
                cv2.circle(img, c, r, q["col"], -1, cv2.LINE_AA)
                cv2.circle(img, c, max(1, r // 2), (80, 80, 80), -1, cv2.LINE_AA)
                cv2.line(img, (c[0] - r, c[1]), (c[0] + r, c[1]), (60, 60, 60), 1)
            else:
                sz = q["size"] * (0.5 + 0.5 * k)
                pts = [P(q["x"] + sz * math.cos(q["ang"] + a), q["y"] + sz * math.sin(q["ang"] + a))
                       for a in (0, 2.3, 4.0)]
                cv2.fillPoly(img, [np.array(pts, np.int32)], q["col"], cv2.LINE_AA)

        # Ledakan: kilat bulat + cincin
        if self.flash is not None:
            at, t0 = self.flash
            k = (now - t0) / 0.35
            if k < 1:
                cv2.circle(img, P(*at), T(180 * (0.3 + 0.7 * k)), (0, 220, 255), T(14 * (1 - k)) + 1, cv2.LINE_AA)
                if k < 0.4:
                    cv2.circle(img, P(*at), T(120 * (1 - k)), (200, 250, 255), -1, cv2.LINE_AA)
            else:
                self.flash = None

        for msg, x, y, t0, color, big in self.popups:
            k = now - t0
            text_center(img, msg, P(x, y)[0], P(x, y)[1] - 60 * k * s, (1.1 if big else 0.7) * s, color, 3 if big else 2)

        # Kursor cubit
        for pt, closed in self.hand_pts:
            c = (int(pt[0]), int(pt[1]))
            cv2.circle(img, c, int(10 * s), (0, 255, 255) if closed else (255, 255, 255), -1 if closed else 2, cv2.LINE_AA)

        if now - self.slow_t < 1.0:  # gerak lambat: bingkai sinematik
            bar = int(h * 0.07 * min(1.0, (now - self.slow_t) / 0.15))
            img[:bar] = (img[:bar] * 0.15).astype(np.uint8)
            img[h - bar:] = (img[h - bar:] * 0.15).astype(np.uint8)
            text(img, "GERAK LAMBAT", (w - 230 * s, h - bar - 10 * s), 0.6 * s, (0, 230, 255), 2)
        self._draw_hud(img, now, s)

        age = now - self.shake_t
        if 0 <= age < 0.35:
            a = (1 - age / 0.35) ** 2
            M = np.float32([[1, 0, random.gauss(0, 9 * s * a)], [0, 1, random.gauss(0, 9 * s * a)]])
            img[:] = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REFLECT)

    def _draw_hud(self, img, now, s):
        h, w = img.shape[:2]
        if self.state == "pilih":
            dim(img, 0.5)
            text_center(img, "KETAPEL - PILIH LEVEL", w / 2, self.top + 50 * s, 1.2 * s, (0, 255, 255), 3)
            return
        lv = LEVELS[self.level]
        y = self.top + int(40 * s)
        text(img, f"LEVEL {self.level + 1}/{len(LEVELS)}  {lv.name}", (14 * s, y), 0.8 * s, (0, 255, 255), 2)
        text_center(img, f"SKOR {self.score}", w / 2, y, 1.1 * s, (255, 255, 255), 3)
        text(img, f"ROBOT {self.robots_left()}", (14 * s, y + 34 * s), 0.7 * s, (80, 230, 80), 2)
        if self.state == "siap":
            k = now - self.t0
            text_center(img, f"LEVEL {self.level + 1}: {lv.name}", w / 2, h * 0.34, 1.5 * s, (0, 255, 255), 4)
            text_center(img, "cubit peluru di ketapel, tarik ke belakang, lepas!", w / 2, h * 0.34 + 44 * s,
                        0.8 * s, (255, 255, 255), 2)
        elif self.state in ("menang", "kalah"):
            dim(img, 0.45)
            win = self.state == "menang"
            last = win and self.level == len(LEVELS) - 1
            title = "SEMUA BENTENG RUNTUH!" if last else ("BENTENG RUNTUH!" if win else "ROBOT MASIH ADA...")
            text_center(img, title, w / 2, h * 0.3, 1.5 * s, (0, 255, 255) if win else (80, 80, 255), 4)
            if win:
                for i in range(3):
                    k = np.clip((now - self.t0 - 0.3 * i) / 0.3, 0, 1)
                    r = 34 * s * (0.6 + 0.4 * k if k < 1 else 1)
                    _star((w / 2 + (i - 1) * 90 * s, h * 0.42 - (12 * s if i == 1 else 0)), r,
                          i < self.stars and k > 0, img, (0, 215, 255))
                    if i < self.stars and 0 < now - self.t0 - 0.3 * i < 0.05:
                        self._play("bintang", now, 0.05)
                text_center(img, f"SKOR: {self.score}", w / 2, h * 0.56, 1.2 * s, (255, 255, 255), 3)
                best = self.scores.best(f"ketapel{self.level + 1}")
                text_center(img, "REKOR BARU!" if self.new_best else f"TERBAIK: {best}", w / 2, h * 0.63, 0.8 * s,
                            (80, 230, 80) if self.new_best else (220, 220, 220), 2)
            else:
                text_center(img, f"{self.robots_left()} robot selamat. Coba lagi!", w / 2, h * 0.45, 1.0 * s,
                            (255, 255, 255), 2)

    def _poly(self, o, P, inset=0.0):
        b = o["body"]
        w, h = o["w"] / 2 - inset, o["h"] / 2 - inset
        return [P(*b.local_to_world((x, y))) for x, y in ((-w, -h), (w, -h), (w, h), (-w, h))]

    def _draw_block(self, img, o, P, T):
        m = BAHAN[o["mat"]]
        b = o["body"]
        pts = np.array(self._poly(o, P), np.int32)
        if o["mat"] == "kaca":
            ww_, hh_ = o["w"] / 2, o["h"] / 2
            a, c = b.local_to_world((-ww_ * 0.6, hh_ * 0.6)), b.local_to_world((ww_ * 0.6, -hh_ * 0.6))
            cv2.line(img, P(*a), P(*c), (255, 255, 255), T(2), cv2.LINE_AA)
        else:
            if o["mat"] == "kardus":  # selotip di tengah sisi panjang
                ww_, hh_ = o["w"] / 2, o["h"] / 2
                ends = ((-ww_, 0), (ww_, 0)) if o["w"] >= o["h"] else ((0, -hh_), (0, hh_))
                cv2.line(img, P(*b.local_to_world(ends[0])), P(*b.local_to_world(ends[1])), (150, 200, 235),
                         T(min(o["w"], o["h"]) * 0.25), cv2.LINE_AA)
            else:  # besi: bingkai dalam & paku keling
                inner = np.array(self._poly(o, P, min(o["w"], o["h"]) * 0.18), np.int32)
                cv2.polylines(img, [inner], True, m["gelap"], T(2), cv2.LINE_AA)
                for q in self._poly(o, P, min(o["w"], o["h"]) * 0.12):
                    cv2.circle(img, q, T(2.5), (220, 220, 220), -1, cv2.LINE_AA)
        # Retak saat sudah rusak
        dmg = o["dmg"] / o["hp"]
        if dmg > 0.3:
            rnd = random.Random(o["seed"])
            for _ in range(1 + int(dmg * 3)):
                x, y = rnd.uniform(-0.3, 0.3) * o["w"], rnd.uniform(-0.3, 0.3) * o["h"]
                pts_c = [P(*b.local_to_world((x, y)))]
                for _ in range(3):
                    x += rnd.uniform(-0.25, 0.25) * o["w"]
                    y += rnd.uniform(-0.25, 0.25) * o["h"]
                    x, y = np.clip(x, -o["w"] / 2, o["w"] / 2), np.clip(y, -o["h"] / 2, o["h"] / 2)
                    pts_c.append(P(*b.local_to_world((x, y))))
                cv2.polylines(img, [np.array(pts_c, np.int32)], False, (40, 40, 40), T(2), cv2.LINE_AA)

    def _draw_robot(self, img, o, P, T, now, look):
        """Robot kaleng: badan kotak membulat, satu mata lampu (bos: dua), antena berkedip, baut di samping."""
        b = o["body"]
        sz = o["w"]
        r = BOS if o["boss"] else ROBOT
        L = lambda x, y: P(*b.local_to_world((x * sz, y * sz)))
        body = np.array([L(x / sz, y / sz) for x, y in _rrect(sz, sz, sz * 0.18)], np.int32)
        # antena
        tip = L(0, -0.78)
        cv2.line(img, L(0, -0.5), tip, r["gelap"], T(sz * 0.06), cv2.LINE_AA)
        blink = (0, 80, 255) if int(now * 2 + o["seed"]) % 2 else (0, 220, 255)
        cv2.circle(img, tip, T(sz * 0.08), blink, -1, cv2.LINE_AA)
        if o["boss"]:
            for x in (-0.3, 0.3):
                cv2.line(img, L(x, -0.5), L(x * 1.3, -0.72), r["gelap"], T(sz * 0.05), cv2.LINE_AA)
                cv2.circle(img, L(x * 1.3, -0.72), T(sz * 0.05), blink, -1, cv2.LINE_AA)
        cv2.polylines(img, [body], True, r["gelap"], T(2), cv2.LINE_AA)
        # baut samping
        for x in (-0.5, 0.5):
            cv2.circle(img, L(x, 0.05), T(sz * 0.07), (200, 200, 200), -1, cv2.LINE_AA)
            cv2.circle(img, L(x, 0.05), T(sz * 0.07), r["gelap"], T(1.5), cv2.LINE_AA)
        # pelat wajah
        face = np.array([L((x) / sz, (y - 0.1 * sz) / sz) for x, y in _rrect(sz * 0.74, sz * 0.48, sz * 0.1)], np.int32)
        cv2.fillPoly(img, [face], (55, 45, 40), cv2.LINE_AA)
        # mata melirik ke peluru
        c = b.position
        d = (look[0] - c.x, look[1] - c.y)
        dl = math.hypot(*d) or 1
        lx, ly = d[0] / dl * 0.06, d[1] / dl * 0.04
        hurt = o["dmg"] / o["hp"]
        on = hurt < 0.5 or int(now * 12) % 3
        eyes = (-0.17, 0.17) if o["boss"] else (0.0,)
        er = 0.1 if o["boss"] else 0.15
        for ex in eyes:
            e = L(ex + lx, -0.1 + ly)
            if on:
                cv2.circle(img, e, T(sz * er * 1.5), (40, 40, 160), -1, cv2.LINE_AA)
                cv2.circle(img, e, T(sz * er), (60, 60, 255), -1, cv2.LINE_AA)
                cv2.circle(img, L(ex + lx - er * 0.35, -0.1 + ly - er * 0.35), T(sz * er * 0.3), (230, 230, 255), -1,
                           cv2.LINE_AA)
            else:
                cv2.circle(img, e, T(sz * er), (40, 40, 90), -1, cv2.LINE_AA)
        # mulut kisi-kisi
        for x in (-0.15, 0, 0.15):
            cv2.line(img, L(x, 0.24), L(x, 0.36), r["gelap"], T(sz * 0.04), cv2.LINE_AA)
        if hurt > 0.4 and random.random() < 0.3:  # percikan listrik saat rusak
            q = L(random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4))
            cv2.line(img, q, (q[0] + random.randint(-8, 8), q[1] + random.randint(-8, 8)), (0, 255, 255), T(2))

    def _draw_ammo(self, img, kind, pos, ang, P, T, now, scale=1.0):
        p = PELURU[kind]
        r = p["r"] * scale
        c = P(pos[0], pos[1])
        cv2.circle(img, c, T(r), p["gelap"], -1, cv2.LINE_AA)
        cv2.circle(img, c, T(r * 0.85), p["col"], -1, cv2.LINE_AA)
        if kind == "BATU":
            for a, d, rr in ((0.6, 0.4, 0.18), (2.5, 0.5, 0.14), (4.2, 0.35, 0.12)):
                cv2.circle(img, P(pos[0] + math.cos(a + ang) * r * d, pos[1] + math.sin(a + ang) * r * d), T(r * rr),
                           p["gelap"], -1, cv2.LINE_AA)
        elif kind == "BESI":
            cv2.circle(img, P(pos[0] - r * 0.3, pos[1] - r * 0.3), T(r * 0.25), (200, 200, 210), -1, cv2.LINE_AA)
        elif kind == "PECAH":  # tiga garis belahan
            for a in (0.5, 2.6, 4.7):
                cv2.line(img, c, P(pos[0] + math.cos(a + ang) * r * 0.85, pos[1] + math.sin(a + ang) * r * 0.85),
                         p["gelap"], T(2), cv2.LINE_AA)
            cv2.circle(img, P(pos[0] - r * 0.3, pos[1] - r * 0.35), T(r * 0.22), (200, 255, 210), -1, cv2.LINE_AA)
        elif kind == "MAGNET":  # magnet tapal kuda: ujung perak
            for sx in (-0.45, 0.45):
                cv2.circle(img, P(pos[0] + sx * r, pos[1] + r * 0.45), T(r * 0.28), (225, 225, 225), -1, cv2.LINE_AA)
            cv2.circle(img, c, T(r * 0.3), p["gelap"], -1, cv2.LINE_AA)
        else:  # BOM: sumbu dengan percikan api
            fa = ang - math.pi / 4
            f0 = (pos[0] + math.cos(fa) * r * 0.85, pos[1] + math.sin(fa) * r * 0.85)
            f1 = (pos[0] + math.cos(fa) * r * 1.35, pos[1] + math.sin(fa) * r * 1.35)
            cv2.line(img, P(*f0), P(*f1), (150, 190, 220), T(3), cv2.LINE_AA)
            fl = (0, 230, 255) if int(now * 16) % 2 else (0, 120, 255)
            cv2.circle(img, P(*f1), T(r * 0.22), fl, -1, cv2.LINE_AA)
            cv2.circle(img, P(pos[0] - r * 0.3, pos[1] - r * 0.3), T(r * 0.2), (120, 120, 130), -1, cv2.LINE_AA)
