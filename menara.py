"""Retrolens - permainan MENARA: susun balok kayu mainan setinggi mungkin (tampilan 3D).

CUBIT balok yang melayang di kanan, BAWA ke atas menara, MIRINGKAN tangan untuk memutar, LEPAS cubitan = taruh.
Fisika 2D (pymunk), digambar sebagai balok 3D: perspektif, cahaya, serat kayu, dan bayangan di alas.
Balok jatuh dari alas = nyawa berkurang (3 nyawa). Makin tinggi, bentuk balok makin sulit dan angin mulai bertiup."""
import math
import random

import cv2
import numpy as np

from games import Game, dim, dist, text, text_center, ui_scale

try:
    import pymunk
except ImportError:
    pymunk = None

# ===================== PENGATURAN =====================
NYAWA = 3
ANGIN_MULAI = 30         # cm: di atas tinggi ini angin mulai bertiup
SNAP_SUDUT = 10          # derajat: kemiringan sedekat ini ke 0 / 90 / 180 derajat dibulatkan (lebih mudah lurus)
PUTAR_KALI = 1.3         # kepekaan putaran balok terhadap kemiringan tangan
CUBIT_TUTUP = 0.35       # jarak jempol-telunjuk / ukuran tangan: di bawah ini = mencubit
CUBIT_BUKA = 0.55        # di atas ini = cubitan dilepas
LATAR_REDUP = 0.8        # terang video kamera (1 = normal), sedikit gelap supaya balok menonjol
# ======================================================

GRAV = 900
ALAS_X, ALAS_Y, ALAS_W, ALAS_D = 640.0, 560.0, 360.0, 240.0  # alas kayu: tengah, permukaan atas, lebar, dalam
DZ = 70                  # tebal balok ke dalam layar
CM = 10                  # satuan dunia per cm
CAHAYA = np.array([-0.45, -1.0, -0.55]) / np.linalg.norm([-0.45, -1.0, -0.55])  # arah ke sumber cahaya

WARNA = [(60, 60, 220), (200, 120, 40), (40, 200, 245), (80, 170, 60), (40, 140, 250), (160, 80, 150),
         (130, 185, 225)]  # merah, biru, kuning, hijau, oranye, ungu, kayu polos (BGR)


def _box(w, h, cx=0.0, cy=0.0):
    return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]


# Bentuk balok: bagian "poly" (prisma dari poligon cembung) atau "cyl" (tiang silinder berdiri: cx, cy, r, tinggi)
BENTUK = {
    "BALOK":    [("poly", _box(120, 40))],
    "PENDEK":   [("poly", _box(80, 40))],
    "KUBUS":    [("poly", _box(60, 60))],
    "PAPAN":    [("poly", _box(200, 24))],
    "TIANG":    [("cyl", 0, 0, 24, 100)],
    "GERBANG":  [("poly", _box(24, 70, -58, 13)), ("poly", _box(24, 70, 58, 13)), ("poly", _box(140, 26, 0, -35))],
    "SEGITIGA": [("poly", [(-55, 25), (55, 25), (0, -35)])],
}


def _grain(seed, natural, h=64, w=128):
    """Tekstur serat kayu (pengali terang 0.7-1.1), serat memanjang searah lebar."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    warp = sum(rng.uniform(3, 8) * np.sin(x / w * rng.uniform(2, 5) + rng.uniform(0, 6)) for _ in range(3))
    rings = np.sin((y + warp) * 2 * math.pi / (h * rng.uniform(0.5, 0.8)))  # 1-2 lingkar tahun per sisi
    fib = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), sigmaX=9, sigmaY=0.7)
    fib /= max(1e-3, float(fib.std()))  # serat halus memanjang
    amp = 0.07 if natural else 0.035
    return np.clip(0.97 + amp * (0.7 * rings + 0.6 * fib), 0.75, 1.1)


class Mesh:
    """Sisi-sisi 3D sebuah balok (koordinat lokal, y ke bawah, z ke dalam layar)."""

    def __init__(self, parts):
        V, faces = [], []  # faces: (indeks awal, jumlah titik, normal, bertekstur?)

        def add(pts, n, tex):
            faces.append((len(V), len(pts), np.array(n, np.float32), tex))
            V.extend(pts)

        for p in parts:
            if p[0] == "poly":
                pts = np.array(p[1], np.float32)
                c = pts.mean(0)
                k = len(pts)
                add([(x, y, -DZ / 2) for x, y in pts], (0, 0, -1), k == 4)
                add([(x, y, DZ / 2) for x, y in pts], (0, 0, 1), k == 4)
                for i in range(k):
                    a, b = pts[i], pts[(i + 1) % k]
                    n = np.array([b[1] - a[1], -(b[0] - a[0])])
                    n /= np.linalg.norm(n)
                    if np.dot(n, (a + b) / 2 - c) < 0:
                        n = -n
                    add([(a[0], a[1], -DZ / 2), (b[0], b[1], -DZ / 2), (b[0], b[1], DZ / 2), (a[0], a[1], DZ / 2)],
                        (n[0], n[1], 0), True)
            else:
                _, cx, cy, r, hh = p
                m = 16
                ang = [2 * math.pi * i / m for i in range(m)]
                top = [(cx + r * math.cos(a), cy - hh / 2, r * math.sin(a)) for a in ang]
                bot = [(cx + r * math.cos(a), cy + hh / 2, r * math.sin(a)) for a in ang]
                add(top, (0, -1, 0), False)
                add(bot, (0, 1, 0), False)
                for i in range(m):
                    j = (i + 1) % m
                    am = (ang[i] + ang[j]) / 2 if j else (ang[i] + 2 * math.pi) / 2
                    add([top[i], top[j], bot[j], bot[i]], (math.cos(am), 0, math.sin(am)), False)
        self.V = np.array(V, np.float32)
        self.faces = faces


MESH = {}


def mesh(kind):
    if kind not in MESH:
        MESH[kind] = Mesh(BENTUK[kind])
    return MESH[kind]


class Camera:
    def set(self, w, h, target, yaw, pitch, distance):
        t = np.array(target, np.float64)
        self.E = t + distance * np.array([math.sin(yaw) * math.cos(pitch), -math.sin(pitch),
                                          -math.cos(yaw) * math.cos(pitch)])
        F = t - self.E
        self.F = F / np.linalg.norm(F)
        R = np.cross(self.F, [0, -1, 0])
        self.R = R / np.linalg.norm(R)
        self.U = np.cross(self.R, self.F)
        self.f = distance * min(w / 1280, h / 720) * 1.2
        self.c = (w / 2, h * 0.55)

    def project(self, P):
        d = P - self.E
        z = np.maximum(d @ self.F, 1.0)
        return np.stack([self.c[0] + self.f * (d @ self.R) / z, self.c[1] - self.f * (d @ self.U) / z], -1), z

    def unproject(self, sx, sy):
        """Titik layar -> titik di bidang z = 0 (bidang tempat balok bergerak)."""
        D = self.R * (sx - self.c[0]) / self.f - self.U * (sy - self.c[1]) / self.f + self.F
        t = -self.E[2] / D[2]
        P = self.E + t * D
        return float(P[0]), float(P[1])


def _xform(V, angle, pos, spin=0.0, scale=1.0):
    """Balok lokal -> dunia: putar sekitar sumbu y (pamer), skala, putar sekitar z (sudut fisika), geser."""
    if spin:
        c, s = math.cos(spin), math.sin(spin)
        V = np.stack([V[:, 0] * c + V[:, 2] * s, V[:, 1], -V[:, 0] * s + V[:, 2] * c], 1)
    c, s = math.cos(angle), math.sin(angle)
    x, y = V[:, 0] * scale, V[:, 1] * scale
    return np.stack([x * c - y * s + pos[0], x * s + y * c + pos[1], V[:, 2] * scale], 1)


def _rot_n(n, angle, spin=0.0):
    x, y, z = n
    if spin:
        c, s = math.cos(spin), math.sin(spin)
        x, z = x * c + z * s, -x * s + z * c
    c, s = math.cos(angle), math.sin(angle)
    return np.array([x * c - y * s, x * s + y * c, z])


def _fill_tex(img, quad, tex, shade):
    """Isi segi empat (layar) dengan tekstur yang dipetakan perspektif, dikalikan terang."""
    hh, ww = img.shape[:2]
    x0, y0 = np.floor(quad.min(0)).astype(int)
    x1, y1 = np.ceil(quad.max(0)).astype(int) + 1
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(ww, x1), min(hh, y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    th, tw = tex.shape[:2]
    dst = (quad - (x0, y0)).astype(np.float32)
    H = cv2.getPerspectiveTransform(np.float32([[0, 0], [tw, 0], [tw, th], [0, th]]), dst)
    warped = cv2.warpPerspective(tex, H, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.fillPoly(mask, [np.round(dst).astype(np.int32)], 255)
    roi = img[y0:y1, x0:x1]
    np.copyto(roi, cv2.convertScaleAbs(warped, alpha=shade), where=mask[:, :, None] > 0)


class Menara(Game):
    NAME = "MENARA"
    HELP = ["MENARA: CUBIT balok di kanan, BAWA ke atas menara, MIRINGKAN tangan = putar, LEPAS = taruh",
            "Susun setinggi mungkin! Balok jatuh dari alas = nyawa berkurang (3 nyawa). Di atas 30 cm ada angin"]

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.cam = Camera()
        self.tex = {}
        self.last_sfx = {}
        self.space = None
        self.reset(0.0)

    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state, self.t0 = "siap", now
        self.lives, self.height, self.best, self.new_best = NYAWA, 0.0, 0.0, False
        self.blocks, self.particles, self.popups, self.wind_fx = [], [], [], []
        self.held, self.pinch, self.hand_pts = None, {}, []
        self.spawn, self.next_kind = None, None
        self.spawn_t = now + 1.0
        self.last_loss = -9.0
        self.cam_y, self.cam_d = ALAS_Y - 140, 1000.0
        self.wind = 0.0
        self.shake_t = -9.0
        self._now = now
        self.cam.set(1280, 720, (ALAS_X, self.cam_y, 0), 0.34, 0.26, self.cam_d)
        if pymunk is None:
            return
        sp = pymunk.Space()
        sp.gravity = (0, GRAV)
        sp.iterations = 30
        sp.damping = 0.9
        sp.sleep_time_threshold = 0.5
        top = pymunk.Poly(sp.static_body, _box(ALAS_W, 36, ALAS_X, ALAS_Y + 18))
        top.friction = 1.0
        sp.add(top)
        self.space = sp
        self.next_kind = self._pick_kind()

    # ---------- alat bantu ----------
    def _play(self, ev, now, gap=0.12):
        if now - self.last_sfx.get(ev, -9) > gap:
            self.last_sfx[ev] = now
            self.sfx(ev)

    def _texture(self, color, variant):
        key = (color, variant)
        if key not in self.tex:
            g = _grain(hash(key) % 1000, color == WARNA[-1])
            self.tex[key] = np.clip(g[:, :, None] * np.array(color, np.float32), 0, 255).astype(np.uint8)
        return self.tex[key]

    def _pick_kind(self):
        h = self.height
        pool = [("BALOK", 3), ("PENDEK", 2), ("KUBUS", 2), ("PAPAN", 2)]
        if h > 12:
            pool += [("TIANG", 2), ("GERBANG", 1)]
        if h > 25:
            pool += [("SEGITIGA", 1), ("TIANG", 1)]
        kinds, weights = zip(*pool)
        return random.choices(kinds, weights)[0]

    def _new_spawn(self, now):
        last = self.blocks[-1]["color"] if self.blocks else None
        color = random.choice([c for c in WARNA if c != last])
        self.spawn = dict(kind=self.next_kind, color=color, t=now, variant=random.randint(0, 2))
        self.next_kind = self._pick_kind()

    def _spawn_pos(self, now):
        x, y = self.cam.unproject(0.84 * self.w, 0.45 * self.h)
        return x, y + 8 * math.sin(now * 2.5)

    def _top_y(self):
        ys = [b["top"] for b in self.blocks if b.get("rest")]
        return min(ys) if ys else ALAS_Y

    # ---------- tangan ----------
    def _hands(self, hands, labels):
        keys = list(labels) if len(set(labels)) == len(labels) and all(labels) else [str(i) for i in range(len(hands))]
        info = []
        for p, key in zip(hands, keys):
            s = max(1.0, dist(p[0], p[9]))
            r = dist(p[4], p[8]) / s
            was = self.pinch.get(key, False)
            closed = r < CUBIT_TUTUP or (was and r < CUBIT_BUKA)
            pt = ((p[4][0] + p[8][0]) / 2, (p[4][1] + p[8][1]) / 2)
            tilt = math.atan2(p[9][0] - p[0][0], -(p[9][1] - p[0][1]))  # 0 = tangan tegak
            info.append((key, pt, closed, closed and not was, tilt))
            self.pinch[key] = closed
        for k in list(self.pinch):
            if k not in keys:
                del self.pinch[k]
        self.hand_pts = [(pt, closed) for _, pt, closed, _, _ in info]
        return info

    def _grab(self, now):
        sp = self.spawn
        body = pymunk.Body()
        body.position = self._spawn_pos(now)
        shapes = []
        for p in BENTUK[sp["kind"]]:
            if p[0] == "poly":
                sh = pymunk.Poly(body, p[1])
            else:
                _, cx, cy, r, hh = p
                sh = pymunk.Poly(body, _box(2 * r, hh, cx, cy))
            sh.density, sh.friction, sh.elasticity = 0.002, 0.9, 0.05
            shapes.append(sh)
        ctrl = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
        ctrl.position = body.position
        self.space.add(body, *shapes, ctrl)
        joint = pymunk.PivotJoint(ctrl, body, (0, 0), (0, 0))
        joint.max_force = 60000 + body.mass * GRAV * 12
        joint.error_bias = (1 - 0.35) ** 60
        joint.max_bias = 1500
        self.space.add(joint)
        b = dict(kind=sp["kind"], color=sp["color"], variant=sp["variant"], body=body, shapes=shapes,
                 rest=False, slow_t=None, top=ALAS_Y, released=None)
        self.blocks.append(b)
        self.held = dict(block=b, ctrl=ctrl, joint=joint, seen=now, pt=None, angle=0.0)
        self.spawn = None
        self._play("pilih", now)

    def _release(self, now):
        h = self.held
        self.space.remove(h["joint"], h["ctrl"])
        b = h["block"]["body"]
        b.velocity = b.velocity * 0.3
        b.angular_velocity *= 0.3
        h["block"]["released"] = now
        self.held = None
        self.spawn_t = now + 0.6

    def _control(self, info, now, dt):
        if self.held is not None:
            h = self.held
            cand = [(dist(pt, h["pt"]) if h["pt"] else 0, key, pt, closed, tilt) for key, pt, closed, _, tilt in info]
            cand = [c for c in cand if h["pt"] is None or c[0] < 0.3 * self.h]
            if not cand:
                if now - h["seen"] > 0.3:
                    self._release(now)
                return
            _, key, pt, closed, tilt = min(cand)
            h["seen"] = now
            if not closed:
                self._release(now)
                return
            h["pt"] = pt
            x, y = self.cam.unproject(*pt)
            y = min(y, ALAS_Y - 20)
            old = h["ctrl"].position
            h["ctrl"].velocity = ((x - old.x) / max(dt, 1e-3), (y - old.y) / max(dt, 1e-3))
            h["ctrl"].position = (x, y)
            a = math.degrees(tilt) * PUTAR_KALI
            for k in (-180, -90, 0, 90, 180):
                if abs(a - k) < SNAP_SUDUT:
                    a = k
            h["angle"] = math.radians(a)
            return
        if self.spawn is None or self.state != "main":
            return
        sx, sy = self.cam.project(np.array([[*self._spawn_pos(now), 0.0]]))[0][0]
        for key, pt, closed, fresh, _ in info:
            if fresh and dist(pt, (sx, sy)) < 0.14 * self.h:
                self._grab(now)
                self.held["pt"] = pt
                break

    # ---------- per frame ----------
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self._now = now
        if self.space is None:
            return
        dt = min(max(dt, 1 / 120), 0.05)
        # Kamera mengikuti puncak menara, sedikit berayun supaya terasa 3D
        top = self._top_y()
        self.cam_y += (min(ALAS_Y - 140, top + 110) - self.cam_y) * min(1.0, dt * 2)
        self.cam_d += (1000 + 0.5 * max(0.0, ALAS_Y - top - 250) - self.cam_d) * min(1.0, dt * 2)
        self.cam.set(w, h, (ALAS_X, self.cam_y, 0), 0.34 + 0.06 * math.sin(now * 0.3), 0.26, self.cam_d)

        info = self._hands(hands, labels)
        if self.state == "siap" and now - self.t0 > 1.5:
            self.state = "main"
        if self.state == "main":
            if self.spawn is None and self.held is None and now >= self.spawn_t:
                self._new_spawn(now)
            self._control(info, now, dt)
        elif self.held is not None:
            self._release(now)

        # Angin: hembusan bergantian arah, makin kuat makin tinggi
        hc = self.height
        if hc > ANGIN_MULAI and self.state == "main":
            gust = math.sin(now * 0.45)
            self.wind = math.copysign(min(70.0, (hc - ANGIN_MULAI) * 3), gust) * gust * gust
        else:
            self.wind *= 0.95

        n = max(1, min(6, int(round(dt * 120))))
        for _ in range(n):
            if self.held is not None:
                b = self.held["block"]["body"]
                err = (self.held["angle"] - b.angle + math.pi) % (2 * math.pi) - math.pi
                b.angular_velocity = max(-8.0, min(8.0, err * 12))
            if abs(self.wind) > 1:
                for blk in self.blocks:
                    if blk is not (self.held or {}).get("block") and blk["body"].position.y < ALAS_Y - 60:
                        blk["body"].activate()
                        blk["body"].apply_force_at_local_point((blk["body"].mass * self.wind, 0), (0, 0))
            self.space.step(1 / 120)

        # Balok jatuh, balok yang sudah diam (untuk tinggi menara)
        held_b = self.held["block"] if self.held else None
        for blk in list(self.blocks):
            body = blk["body"]
            if body.position.y > ALAS_Y + 70 or abs(body.position.x - ALAS_X) > 1400:
                self.space.remove(body, *blk["shapes"])
                self.blocks.remove(blk)
                if blk is held_b:
                    self.space.remove(self.held["joint"], self.held["ctrl"])
                    self.held = None
                    self.spawn_t = now + 0.6
                if self.state == "main" and now - self.last_loss > 1.5:
                    self.last_loss = now
                    self.lives -= 1
                    self.shake_t = now
                    self.popups.append(("JATUH! -1 nyawa", ALAS_X, ALAS_Y - 40, now, (80, 80, 255)))
                    self._play("lepas", now, 0)
                continue
            for sh in blk["shapes"]:
                sh.cache_bb()
            blk["top"] = min(sh.bb.bottom for sh in blk["shapes"])  # y terkecil = paling atas
            slow = body.velocity.length < 12 and abs(body.angular_velocity) < 0.15
            moving = body.velocity.length > 60 or abs(body.angular_velocity) > 1.0
            if blk is held_b or blk["released"] is None or (moving or (not slow and not blk["rest"])):
                blk["slow_t"] = None
                blk["rest"] = False
            else:
                blk["slow_t"] = blk["slow_t"] or now
                if not blk["rest"] and now - blk["slow_t"] > 0.4:
                    blk["rest"] = True
                    if now - blk["released"] < 4:  # baru saja ditaruh: debu kecil & bunyi tok
                        blk["released"] = -99.0
                        self._play("taruh", now)
                        for sh in blk["shapes"]:
                            self._dust(((sh.bb.left + sh.bb.right) / 2, sh.bb.top), now)

        new_h = (ALAS_Y - self._top_y()) / CM
        if self.state == "main" and new_h > self.best + 0.05:
            if new_h - self.best >= 1:
                self.popups.append((f"+{new_h - self.best:.1f} cm", ALAS_X + 160, self._top_y(), now, (80, 230, 80)))
            self.best = new_h
        self.height = new_h

        if self.state == "main" and self.lives <= 0:
            self.state, self.t0 = "selesai", now
            self.spawn = None
            if self.held is not None:
                self._release(now)
            self.new_best = self.scores.submit("menara", int(round(self.best * 10)))
            self._play("menang" if self.new_best else "kalah", now, 0)

        for q in self.particles:
            q["x"] += q["vx"] * dt
            q["y"] += q["vy"] * dt
            q["vy"] += 120 * dt
        self.particles = [q for q in self.particles if now - q["t0"] < q["life"]]
        self.popups = [p for p in self.popups if now - p[3] < 1.3]
        if abs(self.wind) > 5 and random.random() < abs(self.wind) / 70 * 0.6:
            self.wind_fx.append(dict(y=random.uniform(0.15, 0.85), x=0.0 if self.wind > 0 else 1.0, t0=now,
                                     L=random.uniform(0.05, 0.12)))
        self.wind_fx = [f for f in self.wind_fx if now - f["t0"] < 1.2]

    def _dust(self, at, now):
        for _ in range(8):
            a = random.uniform(math.pi * 0.1, math.pi * 0.9) + (math.pi if random.random() < 0.5 else 0)
            sp = random.uniform(30, 90)
            self.particles.append(dict(x=at[0], y=at[1], vx=math.cos(a) * sp, vy=-abs(math.sin(a)) * sp * 0.4,
                                       t0=now, life=random.uniform(0.4, 0.7), r=random.uniform(4, 8)))

    # ---------- tombol ----------
    def buttons(self, w, h):
        return self.center_buttons(["MAIN LAGI"], w, h, 0.7) if self.state == "selesai" else []

    def click(self, label, now):
        if label == "MAIN LAGI":
            self.reset(now)

    # ---------- gambar ----------
    def _faces(self, kind, color, variant, angle, pos, spin=0.0, scale=1.0, glow=False):
        m = mesh(kind)
        W = _xform(m.V, angle, pos, spin, scale)
        S, Z = self.cam.project(W)
        out = []
        for start, k, n, tex in m.faces:
            P = W[start:start + k]
            c = P.mean(0)
            nw = _rot_n(n, angle, spin)
            if np.dot(nw, self.cam.E - c) <= 0:  # sisi membelakangi kamera
                continue
            shade = 0.42 + 0.68 * max(0.0, float(nw @ CAHAYA))
            out.append((float(Z[start:start + k].mean()), S[start:start + k], color, variant if tex else None, shade,
                        glow))
        return out

    def _draw_faces(self, img, faces, s):
        faces.sort(key=lambda f: -f[0])
        for _, pts, color, variant, shade, glow in faces:
            ip = np.round(pts).astype(np.int32)
            if variant is not None and len(pts) == 4:
                _fill_tex(img, pts, self._texture(color, variant), shade)
            else:
                cv2.fillPoly(img, [ip], tuple(min(255, int(c * shade)) for c in color), cv2.LINE_AA)
            edge = (0, 230, 255) if glow else tuple(int(c * shade * 0.55) for c in color)
            cv2.polylines(img, [ip], True, edge, max(1, int((2.5 if glow else 1.2) * s)), cv2.LINE_AA)

    def _shadows(self, img):
        """Bayangan balok jatuh ke permukaan alas, searah cahaya."""
        top = np.array([[ALAS_X - ALAS_W / 2, ALAS_Y, -ALAS_D / 2], [ALAS_X + ALAS_W / 2, ALAS_Y, -ALAS_D / 2],
                        [ALAS_X + ALAS_W / 2, ALAS_Y, ALAS_D / 2], [ALAS_X - ALAS_W / 2, ALAS_Y, ALAS_D / 2]])
        tp = self.cam.project(top)[0]
        hh, ww = img.shape[:2]
        x0, y0 = np.maximum(np.floor(tp.min(0)).astype(int) - 2, 0)
        x1, y1 = np.minimum(np.ceil(tp.max(0)).astype(int) + 2, (ww, hh))
        if x1 - x0 < 2 or y1 - y0 < 2:
            return
        area = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.fillPoly(area, [np.round(tp - (x0, y0)).astype(np.int32)], 255)
        sh = np.zeros_like(area)
        for blk in self.blocks:
            W = _xform(mesh(blk["kind"]).V, blk["body"].angle, blk["body"].position)
            W = W[W[:, 1] < ALAS_Y + 1]
            if not len(W):
                continue
            t = (ALAS_Y - W[:, 1]) / -CAHAYA[1]
            Sw = W - CAHAYA[None, :] * t[:, None]
            Sp = self.cam.project(Sw)[0] - (x0, y0)
            hull = cv2.convexHull(np.round(Sp).astype(np.int32))
            cv2.fillPoly(sh, [hull], 255)
        sh = cv2.GaussianBlur(cv2.bitwise_and(sh, area), (0, 0), 4).astype(np.float32) / 255
        roi = img[y0:y1, x0:x1]
        roi[:] = (roi * (1 - 0.5 * sh[:, :, None])).astype(np.uint8)

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        if pymunk is None:
            dim(img, 0.5)
            text_center(img, "MENARA butuh library pymunk", w / 2, h * 0.45, 1.0 * s, (0, 255, 255), 2)
            return
        if LATAR_REDUP < 1:
            cv2.convertScaleAbs(img, dst=img, alpha=LATAR_REDUP)
        age = now - self.shake_t
        if 0 <= age < 0.3:  # guncangan kecil saat balok jatuh
            a = (1 - age / 0.3) ** 2
            self.cam.E = self.cam.E + np.array([random.gauss(0, 6 * a), random.gauss(0, 6 * a), 0])

        # Alas: papan kayu tebal di atas tiang batu
        base = []
        pil = Mesh([("cyl", 0, 0, 110, 600)])
        W = pil.V + np.array([ALAS_X, ALAS_Y + 36 + 300, 0])
        S, Z = self.cam.project(W)
        for start, k, n, _ in pil.faces:
            c = W[start:start + k].mean(0)
            if np.dot(n, self.cam.E - c) > 0:
                base.append((float(Z[start:start + k].mean()), S[start:start + k], (150, 155, 160), None,
                             0.42 + 0.68 * max(0.0, float(n @ CAHAYA)), False))
        board = Mesh([("poly", _box(ALAS_W, 36))])
        Wb = board.V * np.array([1, 1, ALAS_D / DZ]) + np.array([ALAS_X, ALAS_Y + 18, 0])
        Sb, Zb = self.cam.project(Wb)
        for start, k, n, tex in board.faces:
            c = Wb[start:start + k].mean(0)
            if np.dot(n, self.cam.E - c) > 0:
                base.append((float(Zb[start:start + k].mean()), Sb[start:start + k], (70, 110, 160), 0 if tex else None,
                             0.42 + 0.68 * max(0.0, float(n @ CAHAYA)), False))
        self._draw_faces(img, base, s)
        self._shadows(img)

        # Garis rekor (di belakang menara)
        best_all = max(self.best, self.scores.best("menara") / 10)
        if best_all > 0.5:
            yb = ALAS_Y - best_all * CM
            P = self.cam.project(np.array([[ALAS_X - 260, yb, 60], [ALAS_X + 260, yb, 60]]))[0]
            a, b = P[0], P[1]
            for k in range(0, 20, 2):
                p0 = a + (b - a) * k / 20
                p1 = a + (b - a) * (k + 1) / 20
                cv2.line(img, tuple(np.round(p0).astype(int)), tuple(np.round(p1).astype(int)), (0, 215, 255),
                         max(1, int(2 * s)), cv2.LINE_AA)
            text(img, f"REKOR {best_all:.1f} cm", (b[0] + 8 * s, b[1] + 6 * s), 0.6 * s, (0, 215, 255), 2)

        # Balok (semua sisi diurutkan dari yang terjauh)
        faces = []
        held_b = self.held["block"] if self.held else None
        for blk in self.blocks:
            faces += self._faces(blk["kind"], blk["color"], blk["variant"], blk["body"].angle, blk["body"].position,
                                 glow=blk is held_b)
        if self.spawn is not None:
            sp = self.spawn
            k = min(1.0, (now - sp["t"]) / 0.35)
            faces += self._faces(sp["kind"], sp["color"], sp["variant"], 0.0, self._spawn_pos(now),
                                 spin=0.6 * math.sin(now * 1.2), scale=0.2 + 0.8 * k * (2 - k))
        self._draw_faces(img, faces, s)

        # Garis bantu jatuh dari balok yang dipegang
        if held_b is not None:
            b = held_b["body"]
            ys = self.cam.project(np.array([[b.position.x, b.position.y, 0], [b.position.x, ALAS_Y, 0]]))[0]
            a, c = ys[0], ys[1]
            for k in range(0, 24, 2):
                p0, p1 = a + (c - a) * k / 24, a + (c - a) * (k + 1) / 24
                cv2.line(img, tuple(np.round(p0).astype(int)), tuple(np.round(p1).astype(int)), (255, 255, 255), 1,
                         cv2.LINE_AA)
        elif self.spawn is not None and self.state == "main":
            c = self.cam.project(np.array([[*self._spawn_pos(now), 0.0]]))[0][0]
            r = int(0.14 * h * (0.9 + 0.1 * math.sin(now * 5)))
            cv2.circle(img, (int(c[0]), int(c[1])), r, (0, 255, 255), max(1, int(2 * s)), cv2.LINE_AA)
            if not self.blocks:
                text_center(img, "CUBIT DI SINI", int(c[0]), int(c[1] - r - 10 * s), 0.6 * s, (0, 255, 255), 2)

        # Debu, angin, tulisan
        for q in self.particles:
            k = 1 - (now - q["t0"]) / q["life"]
            P = self.cam.project(np.array([[q["x"], q["y"], -20.0]]))[0][0]
            cv2.circle(img, (int(P[0]), int(P[1])), max(1, int(q["r"] * (1.5 - k) * s)),
                       tuple(int(200 * k + 60) for _ in range(3)), -1, cv2.LINE_AA)
        for f in self.wind_fx:
            k = (now - f["t0"]) / 1.2
            x = f["x"] + k if f["x"] == 0 else f["x"] - k
            y = f["y"] + 0.02 * math.sin(k * 8)
            x0, x1 = int(x * w), int((x - f["L"] if f["x"] == 0 else x + f["L"]) * w)
            cv2.line(img, (x0, int(y * h)), (x1, int(y * h)), (235, 235, 235), max(1, int(2 * s)), cv2.LINE_AA)
        for msg, x, y, t0, color in self.popups:
            P = self.cam.project(np.array([[x, y, 0.0]]))[0][0]
            text_center(img, msg, int(P[0]), int(P[1] - 50 * (now - t0) * s), 0.8 * s, color, 2)
        for pt, closed in self.hand_pts:
            cv2.circle(img, (int(pt[0]), int(pt[1])), int(10 * s), (0, 255, 255) if closed else (255, 255, 255),
                       -1 if closed else 2, cv2.LINE_AA)
        self._hud(img, now, s)

    def _hud(self, img, now, s):
        h, w = img.shape[:2]
        y = self.top + int(42 * s)
        text(img, f"TINGGI {self.height:.1f} cm", (14 * s, y), 0.9 * s, (255, 255, 255), 2)
        text(img, f"TERTINGGI {self.best:.1f} cm", (14 * s, y + 32 * s), 0.6 * s, (0, 215, 255), 2)
        yl = y + 52 * s
        for i in range(NYAWA):  # nyawa: balok kecil di bawah tulisan tinggi
            x0 = int((14 + i * 34) * s)
            col = (60, 60, 220) if i < self.lives else (90, 90, 90)
            cv2.rectangle(img, (x0, int(yl)), (x0 + int(26 * s), int(yl + 18 * s)), col, -1)
            cv2.rectangle(img, (x0, int(yl)), (x0 + int(26 * s), int(yl + 18 * s)), (30, 30, 30), max(1, int(2 * s)))
        if self.next_kind and self.state == "main":
            text(img, f"BERIKUTNYA: {self.next_kind}", (w - 300 * s, y + 32 * s), 0.55 * s, (220, 220, 220), 2)
        if abs(self.wind) > 5:
            arrow = ">>>" if self.wind > 0 else "<<<"
            text_center(img, f"ANGIN {arrow}", w / 2, y + 30 * s, 0.7 * s, (255, 230, 180), 2)
        if self.state == "siap":
            text_center(img, "SUSUN MENARA SETINGGI MUNGKIN!", w / 2, h * 0.3, 1.3 * s, (0, 255, 255), 4)
            text_center(img, "cubit balok di kanan, bawa, miringkan tangan untuk memutar, lepas", w / 2,
                        h * 0.3 + 40 * s, 0.7 * s, (255, 255, 255), 2)
        elif self.state == "selesai":
            dim(img, 0.45)
            text_center(img, "MENARA SELESAI!", w / 2, h * 0.32, 1.5 * s, (0, 255, 255), 4)
            text_center(img, f"TERTINGGI: {self.best:.1f} cm", w / 2, h * 0.45, 1.4 * s, (255, 255, 255), 3)
            best = self.scores.best("menara") / 10
            text_center(img, "REKOR BARU!" if self.new_best else f"REKOR: {best:.1f} cm", w / 2, h * 0.55, 0.9 * s,
                        (80, 230, 80) if self.new_best else (220, 220, 220), 2)
