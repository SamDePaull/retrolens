"""Retrolens - BENANG MERAH (tab DATE): benang merah takdir menyambungkan kelingking kalian berdua.

Masing-masing angkat SATU tangan (bisa juga satu orang dengan dua tangan). Ujung kelingking = ujung benang.
Kerja sama: tangkap bintang yang jatuh dengan benang, hindari gunting! Benang putus (kena gunting, atau kalian
terlalu berjauhan) = nyawa berkurang. Makin lama makin cepat. Di akhir, photostrip kenangan disimpan ke hasil/.
"""
import math

import cv2
import numpy as np

import panggung as pg
from efek import Teks, blit, make_heart, to_sprite
from games import Game, ui_scale
from panggung import SR, _filt, _noise, _norm, _t, gabung, kick, kotak_musik, nada, pad, sapuan

# ===================== PENGATURAN =====================
NYAWA = 3
PANJANG = 0.66        # panjang benang maksimal (x lebar layar). Lebih jauh dari ini = benang tegang
KENDUR = 1.12         # benang sedikit lebih panjang dari jarak kelingking (melengkung ke bawah)
PUTUS_JAUH = 1.12     # benang putus kalau jarak kelingking > PANJANG x ini ...
TEGANG_DETIK = 0.5    # ... selama sekian detik
KECEPATAN = 1.0       # kecepatan jatuh awal (1 = normal, 0.7 = lebih santai)
SEGMEN = 30           # jumlah titik benang (lebih banyak = lebih halus, sedikit lebih berat)
# ======================================================

WARNA_BENANG = (60, 40, 235)
MILESTONE = [5, 15, 30, 50, 80, 120, 170, 230, 300, 400]


# ---------------------------------------------------------------------
# Suara
# ---------------------------------------------------------------------

def buat_suara(rng):
    bpm = 84
    p = pg.Pola(bpm, 4)
    # F - Dm - Bb - C, arpeggio kotak musik
    chords = [[65, 69, 72], [62, 65, 69], [58, 62, 65], [60, 64, 67]]
    arp = [0, 1, 2, 3, 2, 1, 2, 3]
    for bar, ch in enumerate(chords):
        notes = ch + [ch[0] + 12]
        for i, a in enumerate(arp):
            p.taruh(kotak_musik(nada(notes[a] + 12), 1.2) * 0.16, bar * 16 + i * 2)
        p.taruh(kotak_musik(nada(ch[0] + 24), 1.6) * 0.07, bar * 16 + 8)
        p.taruh(pad([nada(m) for m in ch], p.step * 16, 1100, 0.6) * 0.022, bar * 16)
        p.taruh(kick(rng) * 0.18, bar * 16)
        p.taruh(kick(rng) * 0.1, bar * 16 + 3)
        p.taruh(kick(rng) * 0.16, bar * 16 + 8)
    loops = {"benang": p.hasil(0.55)}
    S = {}
    bel = lambda m, dur=0.9: kotak_musik(nada(m), dur)
    S["kilau"] = [_norm(gabung((bel(84 + k), 0), (bel(88 + k), 0.06), (bel(91 + k), 0.12)), 0.45) for k in (0, 2, 5)]
    S["emas"] = _norm(gabung(*[(bel(m, 1.2), i * 0.05) for i, m in enumerate((84, 88, 91, 96, 100))]), 0.55)
    S["hati"] = _norm(gabung((bel(79, 1.2), 0), (bel(84, 1.4), 0.12)), 0.5)
    n = int(0.09 * SR)
    t = _t(n)
    click = _filt(_noise(rng, n), 2500, 9000) * np.exp(-t * 90) + 0.6 * np.sin(2 * np.pi * 3200 * t) * np.exp(-t * 60)
    S["potong"] = _norm(gabung((click, 0), (click, 0.11)), 0.6)
    n = int(0.9 * SR)
    t = _t(n)
    twang = sapuan(240, 70, 0.9) * np.exp(-t * 5) + 0.5 * sapuan(480, 140, 0.9) * np.exp(-t * 7)
    whoosh = _filt(_noise(rng, n), 300, 3000) * np.exp(-t * 6) * (1 - np.exp(-t * 60))
    S["putus"] = _norm(twang + 0.5 * whoosh, 0.7)
    S["sambung"] = _norm(gabung(*[(bel(m, 0.7), i * 0.045) for i, m in enumerate((72, 76, 79, 84, 88))]), 0.4)
    S["hitung"] = _norm(bel(84, 0.3), 0.35)
    S["mulai"] = _norm(gabung((bel(77, 1.0), 0), (bel(81, 1.0), 0.13), (bel(84, 1.4), 0.26)), 0.5)
    S["selesai"] = _norm(gabung(*[(bel(m, 1.2), i * 0.22) for i, m in enumerate((84, 81, 77, 72))]), 0.5)
    S["rekor"] = _norm(gabung(*[(bel(m, 1.0), i * 0.07) for i, m in enumerate((72, 76, 79, 84, 88, 91, 96))]), 0.5)
    return loops, S


# ---------------------------------------------------------------------
# Sprite
# ---------------------------------------------------------------------

def _star_pts(c, R, inner=0.45):
    return np.array([(c[0] + R * (1 if i % 2 == 0 else inner) * math.cos(-math.pi / 2 + i * math.pi / 5),
                      c[1] + R * (1 if i % 2 == 0 else inner) * math.sin(-math.pi / 2 + i * math.pi / 5))
                     for i in range(10)], np.float32)


def sprite_bintang(S, atas, bawah, tepi):
    N = S * 4
    m = np.zeros((N, N), np.uint8)
    cv2.fillPoly(m, [(_star_pts((N / 2, N / 2 + N * 0.03), N * 0.47) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    A = cv2.resize(m, (S, S), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    yy = np.linspace(0, 1, S, dtype=np.float32)[:, None, None]
    col = np.array(atas, np.float32) * (1 - yy) + np.array(bawah, np.float32) * yy
    col = np.broadcast_to(col, (S, S, 3)).copy()
    edge = A - cv2.erode(A, np.ones((3, 3), np.uint8), iterations=max(1, S // 30))
    col = col * (1 - edge[..., None]) + np.array(tepi, np.float32) * edge[..., None]
    hl = np.zeros((S, S), np.float32)
    cv2.ellipse(hl, (int(S * 0.42), int(S * 0.4)), (max(1, int(S * 0.08)), max(1, int(S * 0.05))), -30, 0, 360, 1.0, -1,
                cv2.LINE_AA)
    hl = cv2.GaussianBlur(hl, (0, 0), max(0.6, S * 0.02)) * 0.9
    col = col * (1 - hl[..., None]) + 255 * hl[..., None]
    return to_sprite(col * A[..., None], A)


def sprite_gunting(S, buka):
    """Gunting menghadap ke atas (ujung bilah di atas), buka = sudut bukaan (derajat)."""
    N = S * 4
    rgb = np.zeros((N, N, 3), np.float32)
    A = np.zeros((N, N), np.float32)
    pv = (N * 0.5, N * 0.56)
    for side in (-1, 1):
        a = math.radians(side * buka / 2)
        ux, uy = math.sin(a), -math.cos(a)  # arah bilah
        nx, ny = -uy, ux
        L, W = N * 0.46, N * 0.075
        tip = (pv[0] + ux * L, pv[1] + uy * L)
        base1 = (pv[0] + nx * W * side, pv[1] + ny * W * side)
        base2 = (pv[0] - ux * N * 0.05, pv[1] - uy * N * 0.05)
        blade = np.array([base1, tip, base2], np.int32)
        m = np.zeros((N, N), np.uint8)
        cv2.fillPoly(m, [blade], 255, cv2.LINE_AA)
        f = m.astype(np.float32) / 255
        rgb = rgb * (1 - f[..., None]) + np.array((235, 228, 222), np.float32) * f[..., None]
        A = np.maximum(A, f)
        cv2.line(rgb, (int(base1[0]), int(base1[1])), (int(tip[0]), int(tip[1])), (150, 140, 135), max(2, N // 70),
                 cv2.LINE_AA)
        # pegangan (cincin) di bawah poros, berlawanan arah bilah
        hc = (int(pv[0] - ux * N * 0.25 + nx * side * N * 0.02), int(pv[1] - uy * N * 0.25))
        ring = np.zeros((N, N), np.uint8)
        cv2.ellipse(ring, hc, (int(N * 0.12), int(N * 0.16)), math.degrees(a), 0, 360, 255, int(N * 0.055), cv2.LINE_AA)
        f = ring.astype(np.float32) / 255
        rgb = rgb * (1 - f[..., None]) + np.array((50, 40, 230), np.float32) * f[..., None]
        A = np.maximum(A, f)
    cv2.circle(rgb, (int(pv[0]), int(pv[1])), int(N * 0.035), (90, 90, 100), -1, cv2.LINE_AA)
    rgb = cv2.resize(rgb, (S, S), interpolation=cv2.INTER_AREA)
    A = cv2.resize(A, (S, S), interpolation=cv2.INTER_AREA)
    return to_sprite(rgb * A[..., None], A)


def gambar_pita(img, c, ang, s):
    """Pita merah kecil di ujung kelingking."""
    A = cv2.LINE_AA
    ca, sa = math.cos(ang), math.sin(ang)
    R = lambda dx, dy: (int(c[0] + dx * ca - dy * sa), int(c[1] + dx * sa + dy * ca))
    L, W = 22 * s, 13 * s
    for side in (-1, 1):
        wing = np.array([R(0, 0), R(side * L, -W), R(side * L * 0.85, W)], np.int32)
        cv2.fillConvexPoly(img, wing, (50, 30, 220), A)
        cv2.polylines(img, [wing], True, (30, 15, 150), max(1, int(2 * s)), A)
        tail = np.array([R(0, 0), R(side * 8 * s, 22 * s), R(side * 15 * s, 18 * s)], np.int32)
        cv2.fillConvexPoly(img, tail, (40, 25, 200), A)
    cv2.circle(img, (int(c[0]), int(c[1])), max(3, int(6 * s)), (80, 60, 255), -1, A)


def jarak_ke_benang(P, c):
    """Jarak terdekat titik c ke polyline P (N x 2) -> (jarak, indeks segmen)."""
    a, b = P[:-1], P[1:]
    ab = b - a
    L2 = np.maximum((ab ** 2).sum(1), 1e-6)
    t = np.clip(((c - a) * ab).sum(1) / L2, 0, 1)
    q = a + ab * t[:, None]
    dd = np.sqrt(((q - c) ** 2).sum(1))
    i = int(np.argmin(dd))
    return float(dd[i]), i


# ---------------------------------------------------------------------
# Benang (tali verlet)
# ---------------------------------------------------------------------

class Tali:
    def __init__(self, n=SEGMEN):
        self.n = n
        self.p = self.prev = None
        self.cut = None  # indeks segmen yang putus (None = utuh)

    def reset(self, a, b):
        self.p = np.linspace(a, b, self.n).astype(np.float32)
        self.p[:, 1] += np.sin(np.linspace(0, np.pi, self.n)) * 5
        self.prev = self.p.copy()
        self.cut = None

    def step(self, a, b, dt, L, g):
        """a, b = ujung (None kalau tangan hilang). L = panjang benang, g = gravitasi (px/detik^2)."""
        if self.p is None:
            if a is None or b is None:
                return
            self.reset(a, b)
        dt = min(dt, 1 / 30)
        vel = (self.p - self.prev) * 0.985
        self.prev = self.p.copy()
        self.p += vel
        self.p[:, 1] += g * dt * dt
        seg = L / (self.n - 1)
        pins = []
        if a is not None:
            pins.append((0, a))
        if b is not None:
            pins.append((self.n - 1, b))
        for _ in range(14):
            for i, q in pins:
                self.p[i] = q
            dpos = self.p[1:] - self.p[:-1]
            dist = np.maximum(np.sqrt((dpos ** 2).sum(1)), 1e-6)
            diff = ((dist - seg) / dist * 0.5)[:, None] * dpos
            if self.cut is not None:
                diff[self.cut] = 0
            self.p[:-1] += diff
            self.p[1:] -= diff
        for i, q in pins:
            self.p[i] = q

    def potong(self, i):
        self.cut = int(np.clip(i, 1, self.n - 3))


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class BenangMerah(Game):
    NAME = "BENANG"
    NEEDS_MASK = True
    HELP = ["BENANG MERAH: masing-masing angkat SATU tangan, ujung kelingking = ujung benang merah",
            "Tangkap bintang dengan benang (emas = +5, hati = +1 nyawa), HINDARI gunting, jangan terlalu berjauhan!"]

    def __init__(self, sfx=None, scores=None, sound_on=None):
        super().__init__(sfx, scores)
        self.sound_on = sound_on or (lambda: True)
        self.rng = np.random.default_rng()
        self.stage = pg.Panggung(pg.langit_malam)
        self.parts = pg.Partikel(self.rng)
        self.teks = Teks()
        self.spr = {}
        self.sky = None
        self.reset(0.0)

    # ---------- suara ----------
    def enter(self, now):
        m = pg.musik()
        m.siapkan("benang", buat_suara)
        self.reset(now)

    def leave(self):
        pg.musik().senyap()

    def play(self, name, gain=1.0, delay=0.0):
        if self.sound_on():
            pg.musik().play(name, gain, delay)

    # ---------- status ----------
    def reset(self, now):
        self.state, self.t0 = "siap", now
        self.ready_t = None
        self.tali = Tali()
        self.ends = [None, None]
        self.L = None
        self.items = []
        self.score, self.lives, self.combo = 0, NYAWA, 0
        self.play_t, self.next_spawn = 0.0, 0.0
        self.taut_t = 0.0
        self.tension = 0.0
        self.cut_t = None
        self.pulses = []
        self.banner = None
        self.flash = 0.0
        self.shake = 0.0
        self.missing_t = None
        self.photos, self.want_photo, self.photo_label = [], None, ""
        self.mile_i = 0
        self.strip, self.saved, self.new_best = None, None, False
        self.last_hands = 0
        self.end_t = now
        self.popups = []
        self.ang = (0.0, 0.0)
        self._last_count = None

    def buttons(self, w, h):
        if self.state == "selesai":
            return self.center_buttons(["BENANG:MAIN LAGI"], w, h, 0.86)
        return []

    def click(self, label, now):
        if label == "BENANG:MAIN LAGI":
            self.reset(now)

    # ---------- per frame ----------
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        dt = min(max(dt, 0.0), 0.1)
        s = ui_scale(w)
        m = pg.musik()
        m.master = pg.VOLUME if self.sound_on() else 0.0
        m.loop("benang", 0.0 if self.state == "selesai" else (0.55 if self.state == "main" else 0.35))
        ordered = sorted(hands[:2], key=lambda p: pg.palm(p)[0])
        tips = [np.array(p[20], np.float32) for p in ordered]
        self.last_hands = len(tips)
        if len(tips) == 2:
            for i in range(2):
                old = self.ends[i]
                self.ends[i] = tips[i] if old is None else old * 0.35 + tips[i] * 0.65
            self.ang = [math.atan2(p[20][1] - p[18][1], p[20][0] - p[18][0]) + math.pi / 2 for p in ordered]
        a = b = None
        if len(tips) == 2:
            a, b = self.ends
        elif len(tips) == 1 and self.ends[0] is not None and self.ends[1] is not None:
            # satu tangan hilang: ujung yang masih terlihat mengikuti tangannya, ujung lain menjuntai
            i = int(np.argmin([np.linalg.norm(tips[0] - e) for e in self.ends]))
            self.ends[i] = self.ends[i] * 0.35 + tips[0] * 0.65
            a, b = (self.ends[0], None) if i == 0 else (None, self.ends[1])
        Lmax = PANJANG * w
        if len(tips) == 2:
            # panjang benang mengikuti jarak kelingking (sedikit kendur), tapi tidak lebih dari Lmax
            dd = float(np.linalg.norm(self.ends[0] - self.ends[1]))
            want = min(Lmax, max(0.1 * w, dd * KENDUR))
            self.L = want if self.L is None else self.L + (want - self.L) * min(1.0, dt * 4)
        L = self.L or Lmax
        if self.cut_t is not None and now - self.cut_t > 1.4 and len(tips) == 2 and self.state != "selesai":
            self.tali.reset(self.ends[0], self.ends[1])
            self.cut_t = None
            self.play("sambung", 0.8)
            for q in self.tali.p[::3]:
                self.parts.ledak("kilau", q, 1, 60 * s, 0.6, 12 * s, (200, 190, 255))
        if a is not None or b is not None:
            self.tali.step(a, b, dt, L, 1.4 * h)
        dist = float(np.linalg.norm(self.ends[0] - self.ends[1])) if len(tips) == 2 else 0.0
        self.tension = dist / Lmax if len(tips) == 2 else 0.0
        self.parts.update(dt)
        self.pulses = [q for q in self.pulses if now - q[1] < 1.2]
        self.flash = max(0.0, self.flash - dt * 2.5)
        self.shake = max(0.0, self.shake - dt * 3)

        if self.state == "siap":
            if len(tips) == 2 and self.cut_t is None:
                self.ready_t = self.ready_t or now
                k = now - self.ready_t
                n = 3 - int(k - 1.0) if k >= 1.0 else None
                if n is not None and n != self._last_count and 1 <= n <= 3:
                    self._last_count = n
                    self.play("hitung", 0.8)
                if k >= 4.0:
                    self.state = "main"
                    self.play_t, self.next_spawn = 0.0, 0.6
                    self.play("mulai")
                    self.want_photo, self.photo_label = now + 0.3, "Mulai!"
            else:
                self.ready_t, self._last_count = None, None
            return
        if self.state == "selesai":
            return
        # --- main ---
        if len(tips) < 2:
            self.missing_t = self.missing_t or now
            if now - self.missing_t > 0.6:
                return  # jeda: benda berhenti sampai kedua tangan kembali
        else:
            self.missing_t = None
        self.play_t += dt
        t = self.play_t
        mult = min(2.3, 1 + 0.011 * t) * KECEPATAN
        if self.cut_t is None and self.tension > PUTUS_JAUH:
            self.taut_t += dt
            if self.taut_t > TEGANG_DETIK:
                self._putus(now, self.tali.n // 2, "TERLALU JAUH!")
        else:
            self.taut_t = max(0.0, self.taut_t - dt * 2)
        self.next_spawn -= dt
        if self.next_spawn <= 0:
            self._spawn(w, h, t, s, mult)
            self.next_spawn = max(0.42, 1.25 - 0.012 * t) * self.rng.uniform(0.7, 1.3)
        P = self.tali.p
        keep = []
        for it in self.items:
            it["t"] += dt
            it["y"] += it["vy"] * dt
            it["x"] += math.sin(it["t"] * it["sw"] + it["ph"]) * it["swa"] * dt
            it["rot"] += it["vr"] * dt
            if it["kind"] == "emas" and self.rng.random() < dt * 25:
                self.parts.tambah("kilau", it["x"] + self.rng.normal(0, it["r"] * 0.3), it["y"] - it["r"] * 0.5, 0, -20,
                                  0.6, 10 * s, (120, 230, 255))
            hit = False
            if P is not None and self.cut_t is None and it["y"] > -it["r"] and not it.get("done"):
                dd, idx = jarak_ke_benang(P, np.array((it["x"], it["y"]), np.float32))
                hit = dd < it["r"] * 0.8 + 6 * s
            if hit:
                if it["kind"] == "gunting":
                    self.play("potong", 0.9)
                    self._putus(now, idx, "PUTUS!")
                    it["vy"] *= 1.2
                    it["done"] = True
                    keep.append(it)
                else:
                    self._tangkap(it, idx, now, s)
                continue
            if it["y"] - it["r"] > h:
                if it["kind"] in ("bintang", "emas") and not it.get("done"):
                    self.combo = 0
                continue
            keep.append(it)
        self.items = keep
        while self.mile_i < len(MILESTONE) and self.score >= MILESTONE[self.mile_i]:
            self.want_photo, self.photo_label = now + 0.15, f"Skor {MILESTONE[self.mile_i]}"
            self.mile_i += 1

    def _spawn(self, w, h, t, s, mult):
        r = self.rng.random()
        p_gunting = min(0.36, 0.14 + 0.0035 * t)
        if r < p_gunting:
            kind = "gunting"
        elif r < p_gunting + 0.08:
            kind = "emas"
        elif r < p_gunting + 0.12 and self.lives < NYAWA:
            kind = "hati"
        else:
            kind = "bintang"
        size = {"bintang": 34, "emas": 44, "hati": 36, "gunting": 48}[kind] * s
        speed = {"bintang": 1.0, "emas": 1.45, "hati": 0.85, "gunting": 1.1}[kind] * 0.2 * h * mult
        x = self.rng.uniform(0.08, 0.92) * w
        for it in self.items[-3:]:  # jangan menumpuk di jalur yang sama
            if abs(it["x"] - x) < 2.5 * size and it["y"] < h * 0.2:
                x = (x + w * 0.35) % (w * 0.84) + w * 0.08
        self.items.append(dict(kind=kind, x=x, y=-size, vy=speed, r=size, t=0.0, rot=self.rng.uniform(0, 360),
                               vr=self.rng.uniform(-90, 90) if kind != "gunting" else self.rng.uniform(-40, 40),
                               sw=self.rng.uniform(1, 2.5), ph=self.rng.uniform(0, 6.28),
                               swa=self.rng.uniform(10, 40) * s * (2 if kind == "hati" else 1)))

    def _tangkap(self, it, idx, now, s):
        c = (it["x"], it["y"])
        if it["kind"] == "hati":
            self.lives = min(NYAWA + 2, self.lives + 1)
            self.play("hati")
            self.banner = ("+1 NYAWA", (200, 130, 255), now)
            self.parts.ledak("hati", c, 10, 260 * s, 1.2, 34 * s, (150, 80, 255), g=-120 * s, hambat=2)
            self.pulses.append((idx, now, 1.0))
            return
        self.combo += 1
        bonus = 1 + min(3, self.combo // 5)
        pts = (5 if it["kind"] == "emas" else 1) * bonus
        self.score += pts
        gold = it["kind"] == "emas"
        self.play("emas" if gold else "kilau", 0.8)
        self.parts.ledak("kilau", c, 14 if gold else 8, (420 if gold else 300) * s, 0.7, 18 * s, (120, 230, 255))
        self.parts.ledak("titik", c, 16 if gold else 8, 260 * s, 0.6, 7 * s, (90, 200, 255))
        self.pulses.append((idx, now, 1.6 if gold else 1.0))
        self.flash = max(self.flash, 0.5 if gold else 0.15)
        self.popups.append((f"+{pts}", c, now, (120, 230, 255)))
        if self.combo in (5, 10, 15, 20, 30, 40, 50):
            self.banner = (f"COMBO x{bonus}", (120, 230, 255), now)
            if self.combo >= 10:
                self.parts.ledak("hati", ((self.ends[0][0] + self.ends[1][0]) / 2, (self.ends[0][1] + self.ends[1][1]) / 2),
                                 6, 220 * s, 1.4, 30 * s, (180, 105, 255), g=-150 * s, hambat=1.5)

    def _putus(self, now, idx, msg):
        if self.cut_t is not None:
            return
        self.tali.potong(idx)
        self.cut_t = now
        self.taut_t = 0.0
        self.lives -= 1
        self.combo = 0
        self.flash = 1.0
        self.shake = 1.0
        self.banner = (msg, (90, 90, 255), now)
        self.play("putus")
        c = self.tali.p[self.tali.cut]
        self.parts.ledak("titik", c, 24, 380 * self.w / 1280, 0.7, 9 * self.w / 1280, (60, 40, 255))
        if self.lives <= 0:
            self.state = "selesai"
            self.end_t = now
            self.want_photo, self.photo_label = now + 0.25, f"Putus di skor {self.score}"
            self.new_best = self.scores.submit("benang", self.score)
            self.play("rekor" if self.new_best else "selesai", delay=0.6)

    # ---------- gambar ----------
    def _sprites(self, s):
        key = round(s * 20)
        if self.spr.get("key") != key:
            S = lambda v: max(12, int(v * s)) // 2 * 2
            self.spr = dict(
                key=key,
                bintang=sprite_bintang(S(76), (140, 245, 255), (20, 185, 255), (0, 120, 210)),
                emas=sprite_bintang(S(96), (190, 255, 255), (0, 160, 255), (0, 90, 190)),
                hati=to_sprite(*make_heart(S(80), (150, 80, 255), True)),
                gunting=[sprite_gunting(S(104), a) for a in (6, 18, 30, 40, 30, 18)],
                nyawa=to_sprite(*make_heart(S(34), (150, 80, 255), False)),
                nyawa_mati=to_sprite(*make_heart(S(34), (90, 80, 90), False)),
            )
        return self.spr

    def _langit(self, now, s):
        """Bintang berkelip & bintang jatuh di langit (di belakang badan)."""
        st = self.stage
        if self.sky is None:
            n = 46
            self.sky = dict(x=self.rng.uniform(0, 1, n), y=self.rng.uniform(0, 0.7, n), ph=self.rng.uniform(0, 6.28, n),
                            f=self.rng.uniform(1.0, 3.0, n), shoot=None, next=now + 2)
        sk = self.sky
        tw = np.maximum(0, np.sin(now * sk["f"] + sk["ph"])) ** 6
        for x, y, v in zip(sk["x"], sk["y"], tw):
            if v > 0.15:
                cv2.circle(st.bg, (int(x * st.w2), int(y * st.h2)), max(1, int(2.2 * v * st.w2 / 640)),
                           (int(200 * v), int(220 * v), int(255 * v)), -1, cv2.LINE_AA)
        if sk["shoot"] is None and now > sk["next"]:
            x0 = self.rng.uniform(0.1, 0.8)
            sk["shoot"] = (now, x0 * st.w2, self.rng.uniform(0.03, 0.25) * st.h2, self.rng.uniform(0.7, 1.3))
            sk["next"] = now + self.rng.uniform(3, 7)
        if sk["shoot"] is not None:
            t0, x0, y0, sp = sk["shoot"]
            k = (now - t0) / 0.9
            if k > 1:
                sk["shoot"] = None
            else:
                hx, hy = x0 + k * 260 * sp * st.k * 2, y0 + k * 110 * sp * st.k * 2
                for j in range(8):
                    f = 1 - j / 8
                    a = (hx - j * 16 * st.k * 2 * sp, hy - j * 6.8 * st.k * 2 * sp)
                    bb = (hx - (j + 1) * 16 * st.k * 2 * sp, hy - (j + 1) * 6.8 * st.k * 2 * sp)
                    cv2.line(st.bg, (int(a[0]), int(a[1])), (int(bb[0]), int(bb[1])),
                             (int(230 * f * (1 - k)), int(230 * f * (1 - k)), int(255 * f * (1 - k))), 2, cv2.LINE_AA)

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        st = self.stage
        spr = self._sprites(s)
        st.mulai(img, self.mask)
        self._langit(now, s)
        # --- benang ---
        P = self.tali.p
        if P is not None:
            hot = float(np.clip((self.tension - 0.98) / (PUTUS_JAUH - 0.98), 0, 1)) if self.cut_t is None else 0.0
            pts = P.copy()
            if hot > 0.3:
                pts[1:-1, 1] += np.sin(np.arange(1, len(P) - 1) * 2.1 + now * 60) * hot * 3 * s
            base = np.array(WARNA_BENANG, np.float32) * (1 - hot) + np.array((220, 220, 255), np.float32) * hot
            glow = np.zeros(len(P), np.float32) + 0.55
            for idx, t0, kk in self.pulses:  # denyut cahaya merambat dari titik tangkap ke kedua tangan
                dd = (now - t0) * 32
                j = np.arange(len(P))
                glow += kk * np.exp(-((np.abs(j - idx) - dd) / 2.0) ** 2) * max(0.0, 1 - (now - t0) / 1.2)
            fade = 1.0 if self.cut_t is None else max(0.0, 1 - (now - self.cut_t) / 1.4)
            segs = range(len(P) - 1)
            for i in segs:
                if self.tali.cut is not None and i == self.tali.cut:
                    continue
                g = min(2.5, glow[i]) * fade
                col = [float(min(255.0, v * g)) for v in base]
                cv2.line(st.fg, st.P(pts[i]), st.P(pts[i + 1]), col, max(2, int(5 * s * st.k * 2)), cv2.LINE_AA)
        # --- benda jatuh: cahaya ---
        for it in self.items:
            c = st.P((it["x"], it["y"]))
            col = {"bintang": (40, 150, 230), "emas": (60, 200, 255), "hati": (130, 60, 230), "gunting": (40, 40, 160)}[it["kind"]]
            cv2.circle(st.fg, c, max(2, int(it["r"] * 0.55 * st.k)), col, -1, cv2.LINE_AA)
        st.flash = np.array((60, 30, 120), np.float32) * self.flash
        self.parts.gambar(img, st)
        st.selesai(img)
        # --- tajam: benang, benda, pita ---
        if P is not None:
            fade = 1.0 if self.cut_t is None else max(0.0, 1 - (now - self.cut_t) / 1.4)
            if fade > 0.05:
                for part in ([pts] if self.tali.cut is None else [pts[:self.tali.cut + 1], pts[self.tali.cut + 1:]]):
                    if len(part) >= 2:
                        q = part.astype(np.int32)
                        cv2.polylines(img, [q], False, [int(v * fade) for v in (25, 15, 150)], max(2, int(5 * s)), cv2.LINE_AA)
                        cv2.polylines(img, [q], False, [int(v * fade) for v in (110, 95, 255)], max(1, int(2 * s)), cv2.LINE_AA)
        for it in self.items:
            if it["kind"] == "gunting":
                frames = spr["gunting"]
                P8, I8 = frames[int(now * 10) % len(frames)]
            else:
                P8, I8 = spr[it["kind"]]
            if it["kind"] != "hati":
                P8, I8 = pg.sprite_putar(P8, I8, it["rot"])
            S = P8.shape[0]
            blit(img, P8, I8, int(it["x"] - S / 2), int(it["y"] - S / 2))
        if self.ends[0] is not None and self.ends[1] is not None and self.last_hands >= 1:
            for e, a in zip(self.ends, self.ang):
                gambar_pita(img, e, a, s)
        # --- foto kenangan (sebelum tulisan) ---
        if self.want_photo is not None and now >= self.want_photo:
            self.photos.append((pg.kecilkan(img), self.photo_label))
            self.want_photo = None
            if self.state == "selesai":
                self._buat_strip()
        if self.shake > 0.02:
            a = self.shake
            tx, ty = self.rng.normal(0, h * 0.01 * a, 2)
            M = np.array([[1, 0, tx], [0, 1, ty]], np.float32)
            img[:] = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REFLECT)
        self._hud(img, now, s, spr)

    def _buat_strip(self):
        fotos = []
        if self.photos:
            first, rest = self.photos[0], self.photos[1:]
            last = rest[-1] if rest else None
            mid = rest[:-1][-2:]
            fotos = [first] + mid + ([last] if last else [])
        items = [(f, lab, (60, 40, 200) if lab.startswith("Putus") else (110, 40, 150)) for f, lab in fotos]
        self.strip = pg.photostrip(items, "BENANG MERAH", f"{pg.tanggal()}  -  skor {self.score}",
                                   kertas=(232, 222, 250), tinta=(70, 30, 170))
        if pg.FOTO_OTOMATIS:
            try:
                path = pg.simpan(self.strip, "benang")
                self.saved = "Foto kenangan: hasil/" + path.replace("\\", "/").split("/")[-1]
            except Exception as e:
                self.saved = f"Gagal menyimpan foto: {e}"

    def _hud(self, img, now, s, spr):
        h, w = img.shape[:2]
        T = self.teks
        top = self.top
        if self.state == "selesai":
            self._akhir(img, now, s)
            return
        if self.state == "main":
            T.draw(img, f"SKOR {self.score}", w / 2, top + 40 * s, int(40 * s), (255, 255, 255), "judul", glow=(60, 40, 200),
                   center=True)
            n = max(NYAWA, self.lives)
            S = spr["nyawa"][0].shape[0]
            x0 = w / 2 - (n * (S + 6 * s)) / 2
            for i in range(n):
                P8, I8 = spr["nyawa"] if i < self.lives else spr["nyawa_mati"]
                blit(img, P8, I8, int(x0 + i * (S + 6 * s)), int(top + 70 * s))
            if self.combo >= 3:
                T.draw(img, f"combo {self.combo}", w / 2, top + 70 * s + S + 22 * s, int(24 * s), (120, 230, 255),
                       center=True)
            if self.cut_t is None and self.tension > 1.0:
                T.draw(img, "Jangan jauh-jauh!", w / 2, h * 0.86, int(34 * s), (200, 200, 255), glow=(40, 30, 200),
                       center=True, op=min(1.0, (self.tension - 1.0) * 8))
            if self.missing_t is not None and now - self.missing_t > 0.6:
                T.draw(img, "Tangan hilang - angkat lagi kedua tangan", w / 2, h * 0.5, int(36 * s), (255, 255, 255),
                       glow=(80, 40, 160), center=True)
            for txt, c, t0, col in self.popups:
                k = now - t0
                if k < 0.8:
                    T.draw(img, txt, c[0], c[1] - 60 * s * k - 30 * s, int(30 * s), col, "judul", center=True,
                           op=min(1.0, 2 * (1 - k / 0.8)))
            self.popups = [q for q in self.popups if now - q[2] < 0.8]
        elif self.state == "siap":
            T.draw(img, "BENANG MERAH", w / 2, top + 60 * s, int(64 * s), (255, 255, 255), "judul", glow=(60, 40, 220),
                   center=True)
            if self.last_hands < 2 or self.ready_t is None:
                T.draw(img, "Masing-masing angkat SATU tangan ke kamera", w / 2, top + 125 * s, int(30 * s),
                       (255, 255, 255), center=True)
                T.draw(img, "kelingking kalian akan tersambung benang merah", w / 2, top + 165 * s, int(26 * s),
                       (200, 190, 255), center=True)
            else:
                k = now - self.ready_t
                if k < 1.0:
                    T.draw(img, "Tersambung! Bersiap...", w / 2, top + 125 * s, int(32 * s), (200, 190, 255), center=True)
                else:
                    n = max(1, 3 - int(k - 1.0))
                    T.draw(img, str(n), w / 2, h * 0.45, int(150 * s), (255, 255, 255), "judul", glow=(60, 40, 220),
                           center=True, op=1 - (k - 1.0) % 1.0 * 0.6)
            T.draw(img, "Tangkap bintang  |  Hindari gunting  |  Jangan terlalu berjauhan", w / 2, h * 0.8,
                   int(24 * s), (230, 230, 255), center=True)
        if self.banner is not None and self.banner[0]:
            txt, col, t0 = self.banner
            k = now - t0
            if k < 1.4:
                T.draw(img, txt, w / 2, h * 0.36, int(70 * s), (255, 255, 255), "judul", glow=col, center=True,
                       op=min(1.0, 3 * (1 - k / 1.4)))

    def _akhir(self, img, now, s):
        h, w = img.shape[:2]
        T = self.teks
        k = min(1.0, (now - self.end_t) / 0.6)
        img[:] = (img * (1 - 0.55 * k)).astype(np.uint8)
        cx = w * 0.32 if self.strip is not None else w / 2
        T.draw(img, "BENANG PUTUS", cx, h * 0.3, int(56 * s), (255, 255, 255), "judul", glow=(60, 40, 220), center=True)
        T.draw(img, f"SKOR {self.score}", cx, h * 0.43, int(72 * s), (120, 230, 255), "judul", center=True)
        best = self.scores.best("benang")
        T.draw(img, "REKOR BARU!" if self.new_best else f"rekor kalian: {best}", cx, h * 0.53, int(32 * s),
               (130, 240, 130) if self.new_best else (230, 230, 230), center=True)
        if self.saved:
            T.draw(img, self.saved, cx, h * 0.6, int(22 * s), (230, 210, 255), center=True)
        if self.strip is not None:
            sh, sw = self.strip.shape[:2]
            sc = min((h * 0.78) / sh, (w * 0.36) / sw)
            small = cv2.resize(self.strip, (int(sw * sc), int(sh * sc)), interpolation=cv2.INTER_AREA)
            y0 = int(max(self.top + 10 * s, h * 0.5 - small.shape[0] / 2))
            x0 = int(w * 0.62)
            y1, x1 = min(h, y0 + small.shape[0]), min(w, x0 + small.shape[1])
            img[y0:y1, x0:x1] = small[:y1 - y0, :x1 - x0]
