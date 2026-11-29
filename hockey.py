"""Retrolens - permainan HOCKEY: air hockey di meja 3D, telapak tangan jadi pemukul.

1 PEMAIN: tanganmu memegang pemukul merah (kanan) melawan komputer (MUDAH / SEDANG / SULIT).
2 PEMAIN: tangan di kiri layar = pemukul biru, di kanan = pemukul merah (dua tangan, atau dua orang).
Masukkan keping ke gawang lawan. Pertama mencetak 7 gol menang."""
import math
import random

import cv2
import numpy as np

from games import Game, dim, dist, text, text_center, ui_scale
from render3d import CAHAYA, Camera, Mesh, draw_faces, fill_tex, mesh_faces

try:
    import pymunk
except ImportError:
    pymunk = None

# ===================== PENGATURAN =====================
GOL_MENANG = 7
LEVEL = {  # kecepatan pemukul komputer, waktu reaksi (detik), kesalahan bidik
    "MUDAH": (450, 0.25, 60),
    "SEDANG": (750, 0.12, 25),
    "SULIT": (1300, 0.04, 6),
}
# ======================================================

X0, X1, ZH = 140.0, 1140.0, 260.0   # meja: x dari X0 ke X1, z dari -ZH ke ZH, permukaan y = 0
CX = (X0 + X1) / 2
GAWANG = 90.0                       # setengah lebar mulut gawang
R_PUK, R_PEM = 22.0, 34.0
BIRU, MERAH = (230, 140, 40), (60, 60, 235)
PUK_T, PEM_T, DIND_T = 1, 2, 3

M_PEM = Mesh([("cyl", 0, -8, R_PEM, 16, 24), ("cyl", 0, -30, 13, 28, 16)])
M_PUK = Mesh([("cyl", 0, -5, R_PUK, 10, 24)])


def _rink():
    """Gambar permukaan meja (dilihat dari atas): putih, garis tengah, lingkaran, daerah gawang, lubang udara."""
    W, H = 600, 312
    img = np.full((H, W, 3), (238, 236, 232), np.uint8)
    img[:, : W // 2] = (img[:, : W // 2] * np.array([1.0, 0.97, 0.93])).astype(np.uint8)  # sisi kiri agak biru
    img[:, W // 2:] = (img[:, W // 2:] * np.array([0.94, 0.96, 1.0])).astype(np.uint8)
    for y in range(8, H, 16):
        for x in range(8, W, 16):
            cv2.circle(img, (x, y), 1, (200, 200, 200), -1)
    red, blue = (60, 60, 210), (200, 120, 40)
    cv2.line(img, (W // 2, 0), (W // 2, H), red, 4)
    cv2.circle(img, (W // 2, H // 2), 46, red, 3, cv2.LINE_AA)
    cv2.circle(img, (W // 2, H // 2), 6, red, -1, cv2.LINE_AA)
    for x in (W // 4, 3 * W // 4):
        cv2.line(img, (x, 0), (x, H), blue, 2)
    g = int(GAWANG / (2 * ZH) * H)
    cv2.ellipse(img, (0, H // 2), (int(g * 1.1), g), 0, -90, 90, blue, 3, cv2.LINE_AA)
    cv2.ellipse(img, (W, H // 2), (int(g * 1.1), g), 0, 90, 270, red, 3, cv2.LINE_AA)
    return img


def _fold(z, lim):
    """Pantulan di dinding samping: lipat z ke dalam [-lim, lim]."""
    span = 2 * lim
    z = (z + lim) % (2 * span)
    return (z if z <= span else 2 * span - z) - lim


class Hockey(Game):
    NAME = "HOCKEY"
    HELP = ["HOCKEY: gerakkan TELAPAK TANGAN = pemukul. Masukkan keping ke gawang lawan, 7 gol menang",
            "1 PEMAIN = kamu pemukul MERAH (kanan) | 2 PEMAIN = tangan di kiri layar BIRU, di kanan MERAH"]

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.cam = Camera()
        self.rink = _rink()
        self.static = None
        self.last_sfx = {}
        self.mode = None
        self.state = "pilih"
        self.reset_vars(0.0)

    # ---------- alur ----------
    def enter(self, now):
        self.state, self.mode = "pilih", None
        self.reset_vars(now)

    def reset_vars(self, now):
        self.score = [0, 0]  # [kiri/biru, kanan/merah]
        self.trail, self.particles, self.hands_pt = [], [], []
        self.goal_t, self.goal_side = None, None
        self.last_hit = None
        self.space = None
        self.ai_t, self.ai_target = 0.0, (X0 + 100, 0.0)
        self.winner = None
        self._events = []
        self.idle_t = None
        self.toast_t = -9.0
        self.t0 = now

    def start(self, mode, now):
        self.mode = mode
        self.reset_vars(now)
        self.state = "siap"
        if pymunk is None:
            return
        sp = pymunk.Space()
        sp.damping = 0.85
        walls = [((X0, -ZH), (X1, -ZH)), ((X0, ZH), (X1, ZH)),
                 ((X0, -ZH), (X0, -GAWANG)), ((X0, GAWANG), (X0, ZH)),
                 ((X1, -ZH), (X1, -GAWANG)), ((X1, GAWANG), (X1, ZH))]
        for a, b in walls:
            seg = pymunk.Segment(sp.static_body, a, b, 8)
            seg.elasticity, seg.friction, seg.collision_type = 0.92, 0.0, DIND_T
            sp.add(seg)
        self.puck = pymunk.Body(1.0, pymunk.moment_for_circle(1.0, 0, R_PUK))
        c = pymunk.Circle(self.puck, R_PUK)
        c.elasticity, c.friction, c.collision_type = 0.92, 0.0, PUK_T
        sp.add(self.puck, c)
        self.mallets = []
        for side, x in ((0, X0 + 90), (1, X1 - 90)):
            b = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
            b.position = (x, 0)
            m = pymunk.Circle(b, R_PEM)
            m.elasticity, m.friction, m.collision_type = 0.9, 0.0, PEM_T
            sp.add(b, m)
            self.mallets.append(dict(body=b, target=(x, 0.0), side=side, seen=-9.0))
        sp.on_collision(PUK_T, PEM_T, post_solve=self._hit)
        sp.on_collision(PUK_T, DIND_T, post_solve=self._bounce)
        self.space = sp
        self._serve(random.choice((0, 1)))

    def _serve(self, side):
        """Keping ditaruh diam di tengah daerah pemain yang kebobolan."""
        self.puck.position = (CX - 250 if side == 0 else CX + 250, 0)
        self.puck.velocity = (0, 0)
        self.trail = []

    def _hit(self, arb, space, data):
        if arb.total_impulse.length > 80:
            p = arb.contact_point_set.points[0].point_a if arb.contact_point_set.points else self.puck.position
            mal = arb.shapes[1].body
            self.last_hit = 0 if mal.position.x < CX else 1
            self._events.append(("pukul", (p.x, p.y), arb.total_impulse.length))

    def _bounce(self, arb, space, data):
        if arb.total_impulse.length > 150:
            self._events.append(("pantul", None, 0))

    def buttons(self, w, h):
        if self.state == "pilih":
            return self.center_buttons(["HOCKEY:MUDAH", "HOCKEY:SEDANG", "HOCKEY:SULIT", "HOCKEY:2 PEMAIN"], w, h,
                                       0.52, bw=200)
        if self.state == "selesai":
            return self.center_buttons(["HOCKEY:MAIN LAGI", "HOCKEY:GANTI MODE"], w, h, 0.7)
        return []

    def click(self, label, now):
        name = label.split(":")[-1]
        if name in LEVEL or name == "2 PEMAIN":
            self.start(name, now)
        elif name == "MAIN LAGI":
            self.start(self.mode, now)
        elif name == "GANTI MODE":
            self.enter(now)

    def _play(self, ev, now, gap=0.08):
        if now - self.last_sfx.get(ev, -9) > gap:
            self.last_sfx[ev] = now
            self.sfx(ev)

    # ---------- kendali ----------
    def _hands_to_table(self, hands):
        out = []
        for p in hands:
            px = sum(p[i][0] for i in (0, 5, 9, 13, 17)) / 5
            py = sum(p[i][1] for i in (0, 5, 9, 13, 17)) / 5
            q = self.cam.unproject_y(px, py, -20)
            if q is not None:
                out.append((q, (px, py)))
        self.hands_pt = [s for _, s in out]
        return out

    def _clamp(self, side, x, z):
        lo, hi = (X0 + R_PEM, CX - R_PEM) if side == 0 else (CX + R_PEM, X1 - R_PEM)
        return min(max(x, lo), hi), min(max(z, -ZH + R_PEM), ZH - R_PEM)

    def _ai(self, now):
        speed, react, err = LEVEL[self.mode]
        if now - self.ai_t < react:
            return
        self.ai_t = now
        m = self.mallets[0]["body"]
        p, v = self.puck.position, self.puck.velocity
        goal = np.array([X1 + 40, random.uniform(-GAWANG * 0.6, GAWANG * 0.6)])
        if p.x < CX + 40 and v.x < 250:  # keping di daerah komputer: serang
            d = goal - np.array([p.x, p.y])
            d /= max(1.0, float(np.linalg.norm(d)))
            behind = np.array([p.x, p.y]) - d * (R_PEM + R_PUK + 8)
            reach = self._clamp(0, *behind)
            stuck = dist(reach, behind) > 10  # keping terlalu dekat dinding: tidak bisa ke belakangnya
            if stuck or dist(m.position, behind) < 25 or (m.position.x < p.x - 10 and abs(m.position.y - p.y) < 30):
                tgt = np.array([p.x, p.y]) + d * 70  # pukul menembus keping
            else:
                tgt = behind
        elif v.x < -50:  # keping datang: cegat di depan gawang
            xl = X0 + 110
            t = (xl - p.x) / v.x
            tgt = np.array([xl, _fold(p.y + v.y * t, ZH - R_PUK)])
        else:  # jaga gawang, ikuti keping sedikit
            tgt = np.array([X0 + 90, p.y * 0.4])
        tgt = tgt + np.random.normal(0, err, 2)
        self.ai_target = self._clamp(0, *tgt)
        self.mallets[0]["speed"] = speed

    def _control(self, hands, now):
        pts = self._hands_to_table(hands)
        if self.mode == "2 PEMAIN":
            for side in (0, 1):
                mine = [q for q, _ in pts if (q[0] < CX) == (side == 0)]
                if mine:
                    m = self.mallets[side]
                    q = min(mine, key=lambda q: dist(q, m["body"].position))
                    m["target"], m["seen"] = self._clamp(side, *q), now
        else:
            if pts:
                q = max(pts, key=lambda t: t[0][0])[0]  # tangan paling kanan
                m = self.mallets[1]
                m["target"], m["seen"] = self._clamp(1, *q), now
            self._ai(now)
            self.mallets[0]["target"] = self.ai_target

    # ---------- per frame ----------
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self.cam.set(w, h, (CX, 0, -30), 0.0, 0.92, 1150, zoom=0.9, cy=0.6)
        if self.static is not None and self.static[0].shape[:2] != (h, w):
            self.static = None
        if self.space is None:
            self._hands_to_table(hands)
            return
        dt = min(max(dt, 1 / 120), 0.05)
        self._events = []
        if self.state == "siap" and now - self.t0 > 1.5:
            self.state = "main"
        if self.state in ("siap", "main"):
            self._control(hands, now)

        n = max(1, int(round(dt * 240)))
        for _ in range(n):
            sdt = dt / n
            for m in self.mallets:
                b = m["body"]
                tx, tz = m["target"]
                dx, dz = tx - b.position.x, tz - b.position.y
                L = math.hypot(dx, dz)
                vmax = m.get("speed", 2600) if (m["side"] == 0 and self.mode != "2 PEMAIN") else 2600
                v = min(L / sdt, vmax) if L > 0.5 else 0.0
                b.velocity = (dx / L * v, dz / L * v) if L > 0.5 else (0, 0)
            if self.state == "main":
                self.space.step(sdt)
            else:
                for m in self.mallets:  # tetap ikut tangan saat jeda gol
                    b = m["body"]
                    b.position = (b.position.x + b.velocity.x * sdt, b.position.y + b.velocity.y * sdt)
            sp = self.puck.velocity.length
            if sp > 2200:
                self.puck.velocity = self.puck.velocity * (2200 / sp)

        for ev, at, imp in self._events:
            if ev == "pukul":
                self._play("pukul", now)
                col = BIRU if self.last_hit == 0 else MERAH
                for _ in range(int(min(14, 4 + imp / 150))):
                    a, s_ = random.uniform(0, 2 * math.pi), random.uniform(80, 380)
                    self.particles.append(dict(x=at[0], z=at[1], vx=math.cos(a) * s_, vz=math.sin(a) * s_, t0=now,
                                               life=random.uniform(0.2, 0.45), col=col))
            else:
                self._play("pantul", now)

        p = self.puck.position
        if self.state == "main":
            # Keping diam: di garis tengah (tak terjangkau) didorong tiupan udara meja; terjepit di tempat lain
            # (misalnya ditekan ke pojok) dipindah ke tengah daerahnya
            if self.puck.velocity.length < 30:
                self.idle_t = self.idle_t or now
                center = abs(p.x - CX) < R_PEM + R_PUK + 4
                if center and now - self.idle_t > 1.2:
                    self.puck.velocity = (random.choice((-1, 1)) * 160, random.uniform(-60, 60))
                    self.idle_t = None
                elif now - self.idle_t > 2.5:
                    self._serve(0 if p.x < CX else 1)
                    self.toast_t = now
                    self.idle_t = None
            else:
                self.idle_t = None
            self.trail.append((p.x, p.y, self.puck.velocity.length))
            self.trail = self.trail[-14:]
            side = 1 if p.x < X0 - 5 else 0 if p.x > X1 + 5 else None
            if side is not None or abs(p.y) > ZH + 40:
                if side is None:  # keping lolos ke luar meja (jarang): servis ulang
                    self._serve(random.choice((0, 1)))
                else:
                    self.score[side] += 1
                    self.goal_t, self.goal_side = now, side
                    self.state = "gol"
                    self._play("gol", now, 0)
                    gx = X0 if side == 1 else X1
                    for _ in range(40):
                        a, s_ = random.uniform(-1.2, 1.2) + (0 if side == 1 else math.pi), random.uniform(150, 600)
                        self.particles.append(dict(x=gx, z=random.uniform(-GAWANG, GAWANG), vx=math.cos(a) * s_,
                                                   vz=math.sin(a) * s_, t0=now, life=random.uniform(0.5, 1.0),
                                                   col=random.choice([BIRU if side == 0 else MERAH, (0, 230, 255),
                                                                      (255, 255, 255)])))
        elif self.state == "gol" and now - self.goal_t > 1.6:
            if max(self.score) >= GOL_MENANG:
                self.winner = 0 if self.score[0] > self.score[1] else 1
                self.state, self.t0 = "selesai", now
                if self.mode != "2 PEMAIN":
                    won = self.winner == 1
                    key = f"hockey_{self.mode.lower()}_menang"
                    if won:
                        self.scores.submit(key, self.scores.best(key) + 1)
                    self._play("menang" if won else "kalah", now, 0)
                else:
                    self._play("menang", now, 0)
            else:
                self._serve(1 - self.goal_side)
                self.state = "main"
        for q in self.particles:
            q["x"] += q["vx"] * dt
            q["z"] += q["vz"] * dt
            q["vx"] *= 0.9
            q["vz"] *= 0.9
        self.particles = [q for q in self.particles if now - q["t0"] < q["life"]]

    # ---------- gambar ----------
    def _table_layer(self, h, w, s):
        """Meja (tidak bergerak) digambar sekali, lalu ditempel tiap frame."""
        layer = np.zeros((h, w, 3), np.uint8)
        faces = []
        rail, body = (90, 40, 20), (70, 70, 75)
        parts = [("box3", X0 - 30, X1 + 30, 0, 90, -ZH - 30, ZH + 30),            # badan meja
                 ("box3", X0 - 30, X1 + 30, -26, 0, ZH, ZH + 30),                 # pagar belakang
                 ("box3", X0 - 30, X1 + 30, -26, 0, -ZH - 30, -ZH),               # pagar depan
                 ("box3", X0 - 30, X0, -26, 0, -ZH, -GAWANG), ("box3", X0 - 30, X0, -26, 0, GAWANG, ZH),
                 ("box3", X1, X1 + 30, -26, 0, -ZH, -GAWANG), ("box3", X1, X1 + 30, -26, 0, GAWANG, ZH)]
        for i, part in enumerate(parts):
            faces += mesh_faces(self.cam, Mesh([part]), body if i == 0 else rail, None, edge=None)
        draw_faces(layer, faces, s, lambda c, v: None)
        top = np.array([[X0, 0, ZH], [X1, 0, ZH], [X1, 0, -ZH], [X0, 0, -ZH]], np.float64)
        q = self.cam.project(top)[0]
        fill_tex(layer, q, self.rink, 1.0)
        for gx in (X0, X1):  # mulut gawang gelap
            gq = self.cam.project(np.array([[gx, -1, -GAWANG], [gx, -1, GAWANG], [gx, 20, GAWANG], [gx, 20, -GAWANG]],
                                           np.float64))[0]
            cv2.fillPoly(layer, [np.round(gq).astype(np.int32)], (25, 25, 25), cv2.LINE_AA)
        mask = (layer.max(axis=2) > 0)
        return layer, mask

    def _shadow(self, img, x, z, r, height):
        k = height / -CAHAYA[1]
        pts = [(x - CAHAYA[0] * k + r * math.cos(a), 0, z - CAHAYA[2] * k + r * math.sin(a))
               for a in np.linspace(0, 2 * math.pi, 20, endpoint=False)]
        P = np.round(self.cam.project(np.array(pts))[0]).astype(np.int32)
        x0, y0 = np.maximum(P.min(0) - 2, 0)
        x1, y1 = np.minimum(P.max(0) + 3, (img.shape[1], img.shape[0]))
        if x1 <= x0 or y1 <= y0:
            return
        roi = img[y0:y1, x0:x1]
        m = np.zeros(roi.shape[:2], np.uint8)
        cv2.fillPoly(m, [P - (x0, y0)], 255, cv2.LINE_AA)
        m = cv2.GaussianBlur(m, (0, 0), 2).astype(np.float32)[:, :, None] / 255
        roi[:] = (roi * (1 - 0.35 * m)).astype(np.uint8)

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        if self.static is None:
            self.static = self._table_layer(h, w, s)
        layer, mask = self.static
        np.copyto(img, layer, where=mask[:, :, None])
        if pymunk is None:
            text_center(img, "HOCKEY butuh library pymunk", w / 2, h * 0.45, 1.0 * s, (0, 255, 255), 2)
            return

        if self.space is not None:
            # Ekor keping (menyala saat cepat), warna pemukul terakhir
            col = BIRU if self.last_hit == 0 else MERAH if self.last_hit == 1 else (200, 200, 200)
            for i in range(1, len(self.trail)):
                (xa, za, sa), (xb, zb, sb) = self.trail[i - 1], self.trail[i]
                if sb < 500:
                    continue
                k = i / len(self.trail)
                pa, pb = self.cam.project(np.array([[xa, -4, za], [xb, -4, zb]], np.float64))[0]
                cv2.line(img, tuple(np.round(pa).astype(int)), tuple(np.round(pb).astype(int)),
                         tuple(int(c * k + 255 * (1 - k) * 0.3) for c in col), max(1, int(R_PUK * 0.9 * k * s)),
                         cv2.LINE_AA)
            objs = [(self.puck.position, M_PUK, (35, 35, 35), 10)]
            objs += [(m["body"].position, M_PEM, BIRU if m["side"] == 0 else MERAH, 44) for m in self.mallets]
            for pos, _, _, hgt in objs:
                self._shadow(img, pos.x, pos.y, R_PEM if hgt > 20 else R_PUK, hgt)
            faces = []
            for pos, m, color, _ in objs:
                faces += mesh_faces(self.cam, m, color, None, edge=False, offset=(pos.x, 0, pos.y))
            draw_faces(img, faces, s, lambda c, v: None)
            for q in self.particles:
                k = 1 - (now - q["t0"]) / q["life"]
                a, b = self.cam.project(np.array([[q["x"], -10, q["z"]],
                                                  [q["x"] - q["vx"] * 0.04, -10, q["z"] - q["vz"] * 0.04]]))[0]
                cv2.line(img, tuple(np.round(a).astype(int)), tuple(np.round(b).astype(int)),
                         tuple(int(c * k) for c in q["col"]), max(1, int(3 * s * k)), cv2.LINE_AA)
        for px, py in self.hands_pt:
            cv2.circle(img, (int(px), int(py)), int(12 * s), (255, 255, 255), 2, cv2.LINE_AA)
        self._hud(img, now, s)

    def _hud(self, img, now, s):
        h, w = img.shape[:2]
        y = self.top + int(56 * s)
        if self.state == "pilih":
            dim(img, 0.35)
            text_center(img, "AIR HOCKEY", w / 2, h * 0.3, 1.6 * s, (0, 255, 255), 4)
            text_center(img, "telapak tangan = pemukul. Pilih lawan:", w / 2, h * 0.3 + 44 * s, 0.8 * s,
                        (255, 255, 255), 2)
            for i, lv in enumerate(LEVEL):
                n = self.scores.best(f"hockey_{lv.lower()}_menang")
                if n:
                    text_center(img, f"{lv}: menang {n}x", w / 2 + (i - 1) * 220 * s, h * 0.66, 0.55 * s,
                                (80, 230, 80), 2)
            return
        left = "KOMPUTER" if self.mode != "2 PEMAIN" else "BIRU"
        right = "KAMU" if self.mode != "2 PEMAIN" else "MERAH"
        text_center(img, f"{self.score[0]}  :  {self.score[1]}", w / 2, y, 1.6 * s, (255, 255, 255), 4)
        text(img, left, (w / 2 - 230 * s, y - 8 * s), 0.8 * s, BIRU, 2)
        text(img, right, (w / 2 + 130 * s, y - 8 * s), 0.8 * s, MERAH, 2)
        if self.mode in LEVEL:
            text_center(img, f"lawan: {self.mode}", w / 2, y + 30 * s, 0.55 * s, (220, 220, 220), 2)
        if now - self.toast_t < 1.2:
            text_center(img, "KEPING MACET - dipindah ke tengah", w / 2, h * 0.36, 0.8 * s, (255, 255, 255), 2)
        if self.state == "siap":
            text_center(img, "SIAP...", w / 2, h * 0.36, 1.6 * s, (0, 255, 255), 4)
        elif self.state == "gol":
            k = now - self.goal_t
            sc = 2.2 * s * (1 + 0.3 * max(0.0, 1 - k / 0.25))
            col = BIRU if self.goal_side == 0 else MERAH
            text_center(img, "GOL!", w / 2, h * 0.38, sc, col, 6)
        elif self.state == "selesai":
            dim(img, 0.5)
            if self.mode == "2 PEMAIN":
                title, col = ("BIRU MENANG!", BIRU) if self.winner == 0 else ("MERAH MENANG!", MERAH)
            else:
                title, col = ("KAMU MENANG!", (80, 230, 80)) if self.winner == 1 else ("KOMPUTER MENANG", (80, 80, 255))
            text_center(img, title, w / 2, h * 0.36, 1.6 * s, col, 4)
            text_center(img, f"{self.score[0]} : {self.score[1]}", w / 2, h * 0.5, 1.4 * s, (255, 255, 255), 3)
