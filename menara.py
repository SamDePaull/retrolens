"""Retrolens - permainan MENARA: susun balok kayu mainan setinggi mungkin (tampilan 3D).

CUBIT balok yang melayang di kanan, BAWA ke atas menara, MIRINGKAN tangan untuk memutar, LEPAS cubitan = taruh.
Fisika 2D (pymunk), digambar sebagai balok 3D: perspektif, cahaya, serat kayu, dan bayangan di alas.
Balok jatuh dari alas = nyawa berkurang (3 nyawa). Makin tinggi, bentuk balok makin sulit dan angin mulai bertiup."""
import math
import random

import cv2
import numpy as np

from games import Game, dim, dist, text, text_center, ui_scale
from render3d import CAHAYA, Camera, fill_tex as _fill_tex, grain as _grain, rot_n as _rot_n, xform as _xform
from render3d import Mesh as _Mesh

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

# Mode TANTANGAN: (target tinggi cm, jumlah balok). Bentuk balok tiap tantangan selalu sama (acak dengan seed)
TANTANGAN = [(20, 6), (30, 8), (40, 10), (35, 7), (50, 12)]
# Balok spesial: warna, gesekan, mantul?
SPESIAL = {
    "ES":    dict(col=(240, 220, 185), fric=0.08, info="licin!"),
    "KARET": dict(col=(175, 60, 215), fric=0.9, info="memantul!"),
    "LEM":   dict(col=(90, 205, 95), fric=0.9, info="menempel!"),
    "EMAS":  dict(col=(40, 195, 250), fric=0.9, info="+5 cm bonus kalau tetap di menara"),
}
SPESIAL_MULAI = 8        # cm: di atas tinggi ini balok spesial mulai muncul (25%)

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


MESH = {}


def Mesh(parts):
    return _Mesh(parts, DZ)



def mesh(kind):
    if kind not in MESH:
        MESH[kind] = Mesh(BENTUK[kind])
    return MESH[kind]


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
        self.state = "pilih"

    def unlocked(self, i):
        return i == 0 or self.scores.best(f"menara_t{i}") > 0

    def reset(self, now, challenge=None):
        self.challenge = challenge   # None = BEBAS, atau indeks TANTANGAN
        self.rng = random.Random(1000 + challenge) if challenge is not None else random.Random()
        self.blocks_left = TANTANGAN[challenge][1] if challenge is not None else None
        self.bonus, self.stars = 0, 0
        self.fireworks, self.confetti = [], []
        self.orbit_t, self.celebrated = -9.0, set()
        self.glue = []               # sambungan lem: (badan a, badan b, titik)
        self.pending_glue = []
        self.end_t = None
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
        self.shape_blk = {}
        sp.on_collision(pre_solve=self._pre_solve, post_solve=self._post_solve)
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
        return self.rng.choices(kinds, weights)[0]

    def _new_spawn(self, now):
        if self.blocks_left is not None:
            if self.blocks_left <= 0:
                return
            self.blocks_left -= 1
        last = self.blocks[-1]["color"] if self.blocks else None
        color = self.rng.choice([c for c in WARNA if c != last])
        special = None
        if self.height > SPESIAL_MULAI and self.rng.random() < 0.25:
            special = self.rng.choice(list(SPESIAL))
            color = SPESIAL[special]["col"]
        self.spawn = dict(kind=self.next_kind, color=color, t=now, variant=self.rng.randint(0, 2), special=special)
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
            if sp.get("special"):
                sh.friction = SPESIAL[sp["special"]]["fric"]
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
                 rest=False, slow_t=None, top=ALAS_Y, released=None, special=sp.get("special"), glued=0,
                 gold_done=False)
        self.blocks.append(b)
        for sh in shapes:
            self.shape_blk[sh] = b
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
        k = (now - self.orbit_t) / 2.4
        orbit = 0.75 * math.sin(math.pi * k) if 0 <= k < 1 and self.held is None else 0.0
        self.cam.set(w, h, (ALAS_X, self.cam_y, 0), 0.34 + 0.06 * math.sin(now * 0.3) + orbit, 0.26, self.cam_d)

        info = self._hands(hands, labels)
        if self.state == "pilih":
            return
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
            self._apply_glue(now)

        # Balok jatuh, balok yang sudah diam (untuk tinggi menara)
        held_b = self.held["block"] if self.held else None
        for blk in list(self.blocks):
            body = blk["body"]
            if body.position.y > ALAS_Y + 70 or abs(body.position.x - ALAS_X) > 1400:
                for c in list(self.space.constraints):  # lepas sambungan lem / pegangan
                    if c.a is body or c.b is body:
                        self.space.remove(c)
                self.glue = [g for g in self.glue if g[0] is not body and g[1] is not body]
                self.space.remove(body, *blk["shapes"])
                self.blocks.remove(blk)
                if blk is held_b:
                    self.space.remove(self.held["ctrl"])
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
                    if blk["special"] == "EMAS" and not blk["gold_done"]:
                        blk["gold_done"] = True
                        self.bonus += 5
                        self.popups.append(("+5 cm BONUS EMAS", ALAS_X + 160, blk["top"] - 20, now, (40, 215, 255)))
                        self._play("combo", now, 0)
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
            # Perayaan: tiap kelipatan 10 cm, dan saat rekor lama terlampaui (mode BEBAS)
            rec = self.scores.best("menara") / 10
            for mark in range(10, int(self.best) + 1, 10):
                if mark not in self.celebrated:
                    self.celebrated.add(mark)
                    self._celebrate(now, f"{mark} cm!")
            if self.challenge is None and rec > 0 and self.best > rec and "rekor" not in self.celebrated:
                self.celebrated.add("rekor")
                self._celebrate(now, "REKOR BARU!", big=True)
        self.height = new_h

        if self.state == "main":
            if self.challenge is not None:
                target = TANTANGAN[self.challenge][0]
                if self.height >= target:  # tantangan berhasil
                    n = TANTANGAN[self.challenge][1]
                    used = n - self.blocks_left
                    self.stars = 3 if used <= math.ceil(0.7 * n) else 2 if used <= math.ceil(0.9 * n) else 1
                    self.scores.submit(f"menara_t{self.challenge + 1}", self.stars)
                    self._end(now, "menang")
                    self._celebrate(now, "TANTANGAN BERHASIL!", big=True)
                elif self.blocks_left == 0 and self.spawn is None and self.held is None:
                    calm = all(b["rest"] for b in self.blocks)
                    self.end_t = self.end_t or now
                    if (calm and now - self.end_t > 1.5) or now - self.end_t > 5:
                        self._end(now, "gagal")
            if self.lives <= 0 and self.state == "main":
                self._end(now, "gagal" if self.challenge is not None else "selesai")

        for q in self.particles:
            q["x"] += q["vx"] * dt
            q["y"] += q["vy"] * dt
            q["vy"] += 120 * dt
        self.particles = [q for q in self.particles if now - q["t0"] < q["life"]]
        for q in self.fireworks:
            q["p"] += q["v"] * dt
            q["v"] *= 0.97
            q["v"][1] += 260 * dt
        self.fireworks = [q for q in self.fireworks if now - q["t0"] < q["life"]]
        for q in self.confetti:
            q["y"] += q["vy"] * dt
            q["x"] += math.sin(now * 3 + q["ph"]) * 40 * dt
            q["a"] += q["spin"] * dt
        self.confetti = [q for q in self.confetti if q["y"] < 1.1]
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
        s = ui_scale(w)
        if self.state == "pilih":
            bw, bh, gap = int(320 * s), int(42 * s), int(8 * s)
            y0 = self.top + int(80 * s)
            labels = ["MENARA:BEBAS"] + [f"MENARA:TANTANGAN {i + 1}" for i in range(len(TANTANGAN)) if self.unlocked(i)]
            return [(lab, ((w - bw) // 2, y0 + i * (bh + gap), (w + bw) // 2, y0 + i * (bh + gap) + bh))
                    for i, lab in enumerate(labels)]
        if self.state in ("selesai", "menang", "gagal"):
            extra = ["MENARA:LANJUT"] if self.state == "menang" and self.challenge + 1 < len(TANTANGAN) else []
            return self.center_buttons(["MENARA:MAIN LAGI"] + extra + ["MENARA:MENU"], w, h, 0.72, bw=220)
        return []

    def click(self, label, now):
        name = label.split(":", 1)[-1]
        if name == "BEBAS":
            self.reset(now)
        elif name.startswith("TANTANGAN"):
            self.reset(now, int(name.split()[1]) - 1)
        elif name == "MAIN LAGI":
            self.reset(now, self.challenge)
        elif name == "LANJUT":
            self.reset(now, self.challenge + 1)
        elif name == "MENU":
            self.enter(now)

    def _end(self, now, state):
        self.state, self.t0 = state, now
        self.spawn = None
        if self.held is not None:
            self._release(now)
        if state == "selesai":
            self.new_best = self.scores.submit("menara", int(round((self.best + self.bonus) * 10)))
            self._play("menang" if self.new_best else "kalah", now, 0)
        else:
            self._play("menang" if state == "menang" else "kalah", now, 0)

    def _celebrate(self, now, msg, big=False):
        """Kembang api 3D di atas menara, konfeti, dan kamera berputar mengelilingi menara."""
        top = self._top_y()
        for _ in range(4 if big else 2):
            c = np.array([ALAS_X + random.uniform(-260, 260), top - random.uniform(80, 260), random.uniform(-80, 80)])
            col = random.choice([(80, 80, 255), (60, 230, 255), (255, 200, 80), (120, 255, 120), (255, 120, 255)])
            for _ in range(45):
                d = np.random.normal(size=3)
                d /= np.linalg.norm(d)
                self.fireworks.append(dict(p=c.copy(), v=d * random.uniform(150, 330), t0=now + random.uniform(0, 0.4),
                                           life=random.uniform(0.9, 1.5), col=col))
        for _ in range(90 if big else 50):
            self.confetti.append(dict(x=random.random(), y=random.uniform(-0.4, 0), vy=random.uniform(0.25, 0.45),
                                      ph=random.uniform(0, 6), a=random.uniform(0, 6), spin=random.uniform(-8, 8),
                                      col=random.choice(WARNA[:-1])))
        self.orbit_t = now
        self.popups.append((msg, ALAS_X, top - 60, now, (60, 230, 255)))
        self._play("combo", now, 0)

    def _pre_solve(self, arb, space, data):
        if any(self.shape_blk.get(sh, {}).get("special") == "KARET" for sh in arb.shapes):
            arb.restitution = 0.75

    def _post_solve(self, arb, space, data):
        a, b = arb.shapes
        for me, other in ((a, b), (b, a)):
            blk = self.shape_blk.get(me)
            if blk is None or blk["special"] != "LEM" or blk["released"] is None or blk["glued"] >= 2:
                continue
            if self.held is not None and self.held["block"] is blk:
                continue
            pts = arb.contact_point_set.points
            if pts:
                blk["glued"] += 1
                self.pending_glue.append((me.body, other.body, pts[0].point_a))

    def _apply_glue(self, now):
        for a, b, pt in self.pending_glue:
            if a not in self.space.bodies or (b is not self.space.static_body and b not in self.space.bodies):
                continue
            pj = pymunk.PivotJoint(a, b, pt)
            rj = pymunk.RotaryLimitJoint(a, b, b.angle - a.angle, b.angle - a.angle)
            self.space.add(pj, rj)
            self.glue.append((a, b, pt))
            self._play("taruh", now)
        self.pending_glue = []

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

        if self.challenge is not None:  # garis target tantangan
            yt = ALAS_Y - TANTANGAN[self.challenge][0] * CM
            P = self.cam.project(np.array([[ALAS_X - 300, yt, 70], [ALAS_X + 300, yt, 70]]))[0]
            a, b = P[0], P[1]
            for k in range(0, 24, 2):
                p0, p1 = a + (b - a) * k / 24, a + (b - a) * (k + 1) / 24
                cv2.line(img, tuple(np.round(p0).astype(int)), tuple(np.round(p1).astype(int)), (80, 230, 80),
                         max(2, int(3 * s)), cv2.LINE_AA)
            text(img, f"TARGET {TANTANGAN[self.challenge][0]} cm", (b[0] + 8 * s, b[1] + 6 * s), 0.6 * s,
                 (80, 230, 80), 2)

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
        for blk in self.blocks:  # balok spesial: kilau emas, kilap es
            sp_ = blk.get("special")
            if sp_ in ("EMAS", "ES"):
                c = self.cam.project(np.array([[blk["body"].position.x, blk["body"].position.y, -DZ / 2 - 1]]))[0][0]
                ph = (now * (3 if sp_ == "EMAS" else 1.5) + blk["variant"]) % 2
                if ph < 1:
                    r = int(10 * s * math.sin(math.pi * ph))
                    x0, y0 = int(c[0] + 14 * s), int(c[1] - 8 * s)
                    cv2.line(img, (x0 - r, y0), (x0 + r, y0), (255, 255, 255), max(1, int(2 * s)), cv2.LINE_AA)
                    cv2.line(img, (x0, y0 - r), (x0, y0 + r), (255, 255, 255), max(1, int(2 * s)), cv2.LINE_AA)
        for a_, b_, pt in self.glue:  # gumpalan lem di titik tempel
            q = self.cam.project(np.array([[pt.x, pt.y, -DZ / 2 - 2]]))[0][0]
            cv2.circle(img, (int(q[0]), int(q[1])), max(3, int(7 * s)), (90, 205, 95), -1, cv2.LINE_AA)
            cv2.circle(img, (int(q[0] - 2 * s), int(q[1] - 2 * s)), max(1, int(2 * s)), (200, 255, 200), -1, cv2.LINE_AA)
        if self.spawn is not None and self.spawn.get("special"):
            sp_ = self.spawn["special"]
            c = self.cam.project(np.array([[*self._spawn_pos(now), 0.0]]))[0][0]
            text_center(img, f"{sp_}: {SPESIAL[sp_]['info']}", int(c[0]), int(c[1] + 0.16 * h), 0.6 * s,
                        SPESIAL[sp_]["col"], 2)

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
        if self.fireworks:  # kembang api: cahaya ditambahkan (memudar jadi tembus, bukan abu-abu) + pendar
            live = [q for q in self.fireworks if now >= q["t0"]]
            if live:
                glow = np.zeros_like(img)
                P = self.cam.project(np.array([q["p"] for q in live]))[0]
                for q, (px, py) in zip(live, P):
                    k = 1 - (now - q["t0"]) / q["life"]
                    tail = self.cam.project((q["p"] - q["v"] * 0.06)[None])[0][0]
                    cv2.line(glow, (int(tail[0]), int(tail[1])), (int(px), int(py)),
                             tuple(int(c * k) for c in q["col"]), max(1, int(3 * s)), cv2.LINE_AA)
                cv2.add(img, cv2.GaussianBlur(glow, (0, 0), 4 * s), dst=img)
                cv2.add(img, glow, dst=img)
        for q in self.confetti:  # konfeti berkibar (lebar berubah seperti kertas berputar)
            x, y, r = q["x"] * w, q["y"] * h, 9 * s
            ca, sa = math.cos(q["a"]), math.sin(q["a"])
            flip = 0.35 + 0.65 * abs(math.sin(now * 6 + q["ph"]))
            pts = np.array([(x + dx * ca * r - dy * sa * r * 0.6, y + (dx * sa * r + dy * ca * r * 0.6) * flip)
                            for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], np.int32)
            cv2.fillPoly(img, [pts], q["col"], cv2.LINE_AA)
        for msg, x, y, t0, color in self.popups:
            P = self.cam.project(np.array([[x, y, 0.0]]))[0][0]
            text_center(img, msg, int(P[0]), int(P[1] - 50 * (now - t0) * s), 0.8 * s, color, 2)
        for pt, closed in self.hand_pts:
            cv2.circle(img, (int(pt[0]), int(pt[1])), int(10 * s), (0, 255, 255) if closed else (255, 255, 255),
                       -1 if closed else 2, cv2.LINE_AA)
        self._hud(img, now, s)

    def _hud(self, img, now, s):
        h, w = img.shape[:2]
        if self.state == "pilih":
            dim(img, 0.4)
            text_center(img, "MENARA - PILIH MODE", w / 2, self.top + 50 * s, 1.2 * s, (0, 255, 255), 3)
            bw, bh, gap = int(320 * s), int(42 * s), int(8 * s)
            y0 = self.top + int(80 * s)
            for i, (target, n) in enumerate(TANTANGAN):
                yy = y0 + (i + 1) * (bh + gap)
                x1 = (w + bw) // 2
                if self.unlocked(i):
                    stars = self.scores.best(f"menara_t{i + 1}")
                    text(img, f"{target} cm / {n} balok", (x1 + 12 * s, yy + 27 * s), 0.55 * s, (220, 220, 220), 2)
                    text(img, "*" * stars, (x1 + 190 * s, yy + 30 * s), 0.9 * s, (0, 215, 255), 2)
                else:
                    text_center(img, f"TANTANGAN {i + 1} - terkunci", w / 2, yy + 27 * s, 0.6 * s, (120, 120, 120), 2)
            rec = self.scores.best("menara") / 10
            if rec:
                text(img, f"rekor {rec:.1f} cm", ((w + bw) // 2 + 12 * s, y0 + 27 * s), 0.55 * s, (0, 215, 255), 2)
            return
        y = self.top + int(42 * s)
        text(img, f"TINGGI {self.height:.1f} cm", (14 * s, y), 0.9 * s, (255, 255, 255), 2)
        text(img, f"TERTINGGI {self.best:.1f} cm", (14 * s, y + 32 * s), 0.6 * s, (0, 215, 255), 2)
        yl = y + 52 * s
        for i in range(NYAWA):  # nyawa: balok kecil di bawah tulisan tinggi
            x0 = int((14 + i * 34) * s)
            col = (60, 60, 220) if i < self.lives else (90, 90, 90)
            cv2.rectangle(img, (x0, int(yl)), (x0 + int(26 * s), int(yl + 18 * s)), col, -1)
            cv2.rectangle(img, (x0, int(yl)), (x0 + int(26 * s), int(yl + 18 * s)), (30, 30, 30), max(1, int(2 * s)))
        if self.next_kind and self.state == "main" and (self.blocks_left is None or self.blocks_left > 0):
            text(img, f"BERIKUTNYA: {self.next_kind}", (w - 300 * s, y + 32 * s), 0.55 * s, (220, 220, 220), 2)
        if self.challenge is not None:
            t_, n_ = TANTANGAN[self.challenge]
            text(img, f"TANTANGAN {self.challenge + 1}: {t_} cm | balok tersisa {self.blocks_left}/{n_}",
                 (w - 470 * s, y + 60 * s), 0.55 * s, (80, 230, 80), 2)
        if self.bonus:
            text(img, f"BONUS EMAS +{self.bonus} cm", (14 * s, yl + 44 * s), 0.55 * s, (40, 215, 255), 2)
        if abs(self.wind) > 5:
            arrow = ">>>" if self.wind > 0 else "<<<"
            text_center(img, f"ANGIN {arrow}", w / 2, y + 30 * s, 0.7 * s, (255, 230, 180), 2)
        if self.state == "siap":
            text_center(img, "SUSUN MENARA SETINGGI MUNGKIN!", w / 2, h * 0.3, 1.3 * s, (0, 255, 255), 4)
            text_center(img, "cubit balok di kanan, bawa, miringkan tangan untuk memutar, lepas", w / 2,
                        h * 0.3 + 40 * s, 0.7 * s, (255, 255, 255), 2)
        elif self.state in ("menang", "gagal"):
            dim(img, 0.4)
            win = self.state == "menang"
            text_center(img, "TANTANGAN BERHASIL!" if win else "TANTANGAN GAGAL", w / 2, h * 0.3, 1.5 * s,
                        (80, 230, 80) if win else (80, 80, 255), 4)
            text_center(img, f"tinggi {self.best:.1f} / {TANTANGAN[self.challenge][0]} cm", w / 2, h * 0.4, 1.0 * s,
                        (255, 255, 255), 2)
            if win:
                for i in range(3):
                    on = i < self.stars and now - self.t0 > 0.3 * i
                    cx, cy, r = w / 2 + (i - 1) * 80 * s, h * 0.53, 30 * s
                    pts = np.array([(cx + (r if j % 2 == 0 else r * 0.45) * math.cos(-math.pi / 2 + j * math.pi / 5),
                                     cy + (r if j % 2 == 0 else r * 0.45) * math.sin(-math.pi / 2 + j * math.pi / 5))
                                    for j in range(10)], np.int32)
                    if on:
                        cv2.fillPoly(img, [pts], (0, 215, 255), cv2.LINE_AA)
                    cv2.polylines(img, [pts], True, (20, 20, 20) if on else (200, 200, 200), 3, cv2.LINE_AA)
        elif self.state == "selesai":
            dim(img, 0.45)
            text_center(img, "MENARA SELESAI!", w / 2, h * 0.32, 1.5 * s, (0, 255, 255), 4)
            total = f"  + EMAS {self.bonus} = {self.best + self.bonus:.1f}" if self.bonus else ""
            text_center(img, f"TERTINGGI: {self.best:.1f} cm{total}", w / 2, h * 0.45, 1.2 * s, (255, 255, 255), 3)
            best = self.scores.best("menara") / 10
            text_center(img, "REKOR BARU!" if self.new_best else f"REKOR: {best:.1f} cm", w / 2, h * 0.55, 0.9 * s,
                        (80, 230, 80) if self.new_best else (220, 220, 220), 2)
