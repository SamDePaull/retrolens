"""Retrolens - fitur bertema monster: lempar bola, makhluk muncul, tangkap, Monster-Dex, petir.

Gambar bola & makhluk diambil dari folder sprites/ (PNG/JPG/WEBP). File yang namanya
mengandung "ball" dipakai sebagai bola; file lain jadi makhluk, namanya diambil dari nama
file (mis. pikachu1.jpg -> PIKACHU). Latar putih JPG dihapus otomatis. Kalau folder kosong,
dipakai desain bawaan sederhana.
"""
import glob
import math
import os
import random

import cv2
import numpy as np

# =====================================================================
# PENGATURAN POKE
# =====================================================================
FOLDER_SPRITES = "sprites"
UKURAN_MAKHLUK = 0.32         # tinggi makhluk relatif terhadap tinggi layar
MAKS_MAKHLUK = 4              # makhluk paling lama hilang kalau jumlahnya lebih dari ini
PELUANG_TANGKAP = 0.75        # 0-1, peluang bola berhasil menangkap makhluk
MAKHLUK_DI_BELAKANG = True    # makhluk tampil di belakang badanmu (butuh selfie_segmenter.tflite)
KECEPATAN_LEMPAR = 1.6        # pengali kecepatan tangan saat melempar
GRAVITASI = 1.6               # x tinggi layar per detik^2
JEDA_PETIR = (3.0, 6.0)       # detik antar serangan petir makhluk bertipe LISTRIK
WARNA_PETIR = (80, 235, 255)  # BGR, kuning listrik
# =====================================================================

HERE = os.path.dirname(os.path.abspath(__file__))

JURUS_MANUSIA = ["Rebahan", "Ngemil Tengah Malam", "Begadang", "Scroll Tanpa Henti", "Lupa Bawa Charger",
                 "Senyum Manis", "Tatapan Kosong", "Ngopi Sachet", "Nyanyi di Kamar Mandi", "Telat 5 Menit"]
JURUS_TIPE = {
    "LISTRIK": ["Sengatan Petir", "Kilat Kejut", "Badai Listrik"],
    "HANTU": ["Bayangan Gelap", "Tatapan Seram", "Kutukan Malam"],
    "API": ["Semburan Api", "Cakar Bara", "Ledakan Panas"],
    "AIR": ["Pistol Air", "Gelombang Pasang", "Gelembung"],
    "RUMPUT": ["Daun Silet", "Serbuk Tidur", "Akar Jerat"],
    "NORMAL": ["Tabrakan", "Cakaran", "Auman"],
}


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def ease_out_back(x):
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def affine(scale, angle, anchor, target):
    c, s = math.cos(angle) * scale, math.sin(angle) * scale
    return np.array([[c, -s, target[0] - (c * anchor[0] - s * anchor[1])],
                     [s, c, target[1] - (s * anchor[0] + c * anchor[1])]], np.float32)


def blend_rgba(img, sprite, M, hide=None, tint=None, opacity=1.0):
    """Tempel gambar RGBA ke img dengan transformasi M dan tepi halus.
    hide: mask bool seukuran img; area True tidak ditimpa (mis. badan orang).
    tint: ((B, G, R), kekuatan 0-1) untuk mewarnai sprite."""
    h, w = img.shape[:2]
    sh, sw = sprite.shape[:2]
    corners = np.array([[0, 0, 1], [sw, 0, 1], [0, sh, 1], [sw, sh, 1]], np.float32) @ M.T
    x0, y0 = np.floor(corners.min(0)).astype(int)
    x1, y1 = np.ceil(corners.max(0)).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    M2 = M.copy()
    M2[0, 2] -= x0
    M2[1, 2] -= y0
    warped = cv2.warpAffine(sprite, M2, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = warped[..., 3].astype(np.float32) * (opacity / 255)
    if hide is not None:
        a[hide[y0:y1, x0:x1]] = 0
    rgb = warped[..., :3].astype(np.float32)
    if tint is not None:
        rgb = rgb * (1 - tint[1]) + np.array(tint[0], np.float32) * tint[1]
    roi = img[y0:y1, x0:x1]
    a = a[..., None]
    roi[:] = (rgb * a + roi.astype(np.float32) * (1 - a)).astype(np.uint8)


def put_text(img, text, org, scale, color, thick=1):
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (2, 2)):
        cv2.putText(img, text, (org[0] + dx, org[1] + dy), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), thick, cv2.LINE_AA)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick, cv2.LINE_AA)


# ---------------------------------------------------------------------
# Sprite: muat gambar, hapus latar putih, tebak tipe dari warna
# ---------------------------------------------------------------------

def remove_background(bgr):
    """Latar putih yang menyambung ke tepi gambar dijadikan transparan (putih di dalam garis tetap)."""
    near_white = np.all(bgr > 225, axis=2).astype(np.uint8)
    _, labels = cv2.connectedComponents(near_white, connectivity=4)
    border = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    border = border[border != 0]
    bg = np.isin(labels, border) & (near_white > 0)
    bg = cv2.dilate(bg.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0  # buang pinggiran putih tipis
    alpha = cv2.GaussianBlur(np.where(bg, 0, 255).astype(np.uint8), (3, 3), 0)
    return np.dstack([bgr, alpha])


def load_sprite(path, max_side=360):
    img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if img is None:
        return None
    if img.dtype != np.uint8:
        img = (img / 257).astype(np.uint8)
    if img.ndim == 2:
        img = remove_background(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))
    elif img.shape[2] == 3:
        img = remove_background(img)
    elif img[..., 3].min() == 255:  # PNG tanpa transparansi
        img = remove_background(img[..., :3])
    ys, xs = np.where(img[..., 3] > 20)
    if len(xs) == 0:
        return None
    img = img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    s = max_side / max(img.shape[:2])
    if s < 1:
        img = cv2.resize(img, (max(1, int(img.shape[1] * s)), max(1, int(img.shape[0] * s))),
                         interpolation=cv2.INTER_AREA)
    return np.ascontiguousarray(img)


def guess_type(img):
    """Tebak tipe monster dari warna paling dominan."""
    bgr = img[..., :3]
    hsv = cv2.cvtColor(np.ascontiguousarray(bgr), cv2.COLOR_BGR2HSV)
    sel = (hsv[..., 1] > 90) & (hsv[..., 2] > 60)
    if img.shape[2] == 4:
        sel &= img[..., 3] > 128
    if sel.sum() < 30:
        return "NORMAL"
    hue = hsv[..., 0][sel].astype(int)
    counts = {
        "API": int(((hue < 18) | (hue >= 165)).sum()),
        "LISTRIK": int(((hue >= 18) & (hue < 35)).sum()),
        "RUMPUT": int(((hue >= 35) & (hue < 85)).sum()),
        "AIR": int(((hue >= 85) & (hue < 125)).sum()),
        "HANTU": int(((hue >= 125) & (hue < 165)).sum()),
    }
    return max(counts, key=counts.get)


def default_ball(size=200):
    """Bola bawaan (desain sendiri): atas biru, bawah putih, tombol kuning."""
    s = np.zeros((size, size, 4), np.uint8)
    c, r = size // 2, size // 2 - 4
    cv2.circle(s, (c, c), r, (210, 120, 40, 255), -1, cv2.LINE_AA)
    cv2.ellipse(s, (c, c), (r, r), 0, 0, 180, (245, 245, 245, 255), -1, cv2.LINE_AA)
    cv2.line(s, (4, c), (size - 4, c), (40, 40, 40, 255), max(3, size // 14))
    cv2.circle(s, (c, c), r, (30, 30, 30, 255), max(2, size // 40), cv2.LINE_AA)
    cv2.circle(s, (c, c), size // 7, (40, 40, 40, 255), -1, cv2.LINE_AA)
    cv2.circle(s, (c, c), size // 10, (60, 220, 255, 255), -1, cv2.LINE_AA)
    cv2.ellipse(s, (c - r // 2, c - r // 2), (r // 5, r // 8), -35, 0, 360, (255, 255, 255, 255), -1, cv2.LINE_AA)
    return s


def _creature_setrum(size=240):
    """Makhluk bawaan: bola bulu kuning dengan antena petir."""
    s = np.zeros((size, size, 4), np.uint8)
    yellow, dark = (40, 210, 250, 255), (30, 30, 30, 255)
    for sx in (-1, 1):
        pts = np.array([[120 + sx * 30, 80], [120 + sx * 45, 45], [120 + sx * 32, 48], [120 + sx * 50, 8],
                        [120 + sx * 60, 50], [120 + sx * 47, 47], [120 + sx * 45, 85]], np.int32)
        cv2.fillPoly(s, [pts], yellow, cv2.LINE_AA)
        cv2.polylines(s, [pts], True, dark, 3, cv2.LINE_AA)
    cv2.ellipse(s, (120, 150), (85, 78), 0, 0, 360, yellow, -1, cv2.LINE_AA)
    cv2.ellipse(s, (120, 150), (85, 78), 0, 0, 360, dark, 4, cv2.LINE_AA)
    for ex in (92, 148):
        cv2.circle(s, (ex, 140), 13, dark, -1, cv2.LINE_AA)
        cv2.circle(s, (ex - 4, 135), 4, (255, 255, 255, 255), -1, cv2.LINE_AA)
    cv2.ellipse(s, (120, 170), (14, 9), 0, 0, 180, dark, 3, cv2.LINE_AA)
    cv2.circle(s, (75, 170), 10, (90, 130, 255, 255), -1, cv2.LINE_AA)
    cv2.circle(s, (165, 170), 10, (90, 130, 255, 255), -1, cv2.LINE_AA)
    return s


def _creature_bayangan(size=240):
    """Makhluk bawaan: hantu ungu berekor gelombang."""
    s = np.zeros((size, size, 4), np.uint8)
    purple, dark = (170, 60, 120, 255), (40, 20, 40, 255)
    body = [(30, 120)]
    body += [(int(120 - 90 * math.cos(a)), int(120 - 90 * math.sin(a))) for a in np.linspace(0, math.pi, 30)]
    body += [(210, 120), (210, 225)]
    for i in range(6):  # bawah bergelombang
        x = 210 - i * 30
        body += [(x - 15, 200), (x - 30, 225)]
    pts = np.array(body, np.int32)
    cv2.fillPoly(s, [pts], purple, cv2.LINE_AA)
    cv2.polylines(s, [pts], True, dark, 4, cv2.LINE_AA)
    for ex in (90, 150):
        cv2.ellipse(s, (ex, 115), (18, 24), 0, 0, 360, (255, 255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(s, (ex + 4, 120), 9, dark, -1, cv2.LINE_AA)
    cv2.ellipse(s, (120, 165), (30, 16), 0, 0, 180, dark, -1, cv2.LINE_AA)
    return s


class SpriteBank:
    def __init__(self, folder=None):
        folder = folder or os.path.join(HERE, FOLDER_SPRITES)
        self.ball = None
        self.creatures = []
        for path in sorted(glob.glob(os.path.join(folder, "*"))):
            if os.path.splitext(path)[1].lower() not in (".png", ".jpg", ".jpeg", ".webp"):
                continue
            sprite = load_sprite(path)
            if sprite is None:
                continue
            stem = os.path.splitext(os.path.basename(path))[0]
            if "ball" in stem.lower():
                if self.ball is None:
                    self.ball = sprite
                continue
            name = "".join(ch for ch in stem if ch.isalpha()).upper() or "MAKHLUK"
            self.creatures.append({"name": name, "sprite": sprite, "tipe": guess_type(sprite)})
        self.from_folder = bool(self.creatures) or self.ball is not None
        if self.ball is None:
            self.ball = default_ball()
        if not self.creatures:
            for name, fn in (("SETRUM", _creature_setrum), ("BAYANGAN", _creature_bayangan)):
                sprite = fn()
                self.creatures.append({"name": name, "sprite": sprite, "tipe": guess_type(sprite)})


# ---------------------------------------------------------------------
# Petir
# ---------------------------------------------------------------------

def bolt_points(p1, p2, jitter, depth=5):
    """Garis zig-zag acak dari p1 ke p2 (midpoint displacement)."""
    pts = [p1, p2]
    for _ in range(depth):
        new = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy) or 1.0
            off = random.uniform(-jitter, jitter)
            new += [((a[0] + b[0]) / 2 - dy / length * off, (a[1] + b[1]) / 2 + dx / length * off), b]
        pts = new
        jitter *= 0.55
    return pts


def draw_lightning(img, segments, color=WARNA_PETIR):
    """Gambar petir bercahaya untuk setiap pasangan titik (awal, akhir)."""
    h, w = img.shape[:2]
    paths = []
    for p1, p2 in segments:
        length = dist(p1, p2)
        if length < 4:
            continue
        pts = bolt_points(p1, p2, length * 0.18)
        paths.append(np.array(pts, np.float32))
        if length > 80 and random.random() < 0.6:  # cabang kecil
            a = pts[random.randrange(1, len(pts) - 1)]
            ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0]) + random.uniform(-0.9, 0.9)
            bl = length * random.uniform(0.2, 0.4)
            b = (a[0] + math.cos(ang) * bl, a[1] + math.sin(ang) * bl)
            paths.append(np.array(bolt_points(a, b, bl * 0.2, 4), np.float32))
    if not paths:
        return
    k = 0.5  # glow digambar di resolusi setengah supaya ringan
    thick = max(2, int(min(h, w) * 0.012))
    glow = np.zeros((int(h * k), int(w * k), 3), np.uint8)
    cv2.polylines(glow, [(p * k).astype(np.int32) for p in paths], False, color, thick, cv2.LINE_AA)
    glow = cv2.GaussianBlur(glow, (0, 0), thick)
    cv2.add(img, cv2.resize(glow, (w, h)), dst=img)
    cv2.polylines(img, [p.astype(np.int32) for p in paths], False, color, max(1, thick // 2), cv2.LINE_AA)
    cv2.polylines(img, [p.astype(np.int32) for p in paths], False, (255, 255, 255), max(1, thick // 4), cv2.LINE_AA)


# ---------------------------------------------------------------------
# Monster-Dex (filter lensa)
# ---------------------------------------------------------------------

def dex_info(creature, roi, seed):
    if creature is not None:
        rnd = random.Random(creature["name"])
        name, tipe = creature["name"], creature["tipe"]
        jurus = rnd.choice(JURUS_TIPE.get(tipe, JURUS_TIPE["NORMAL"]))
    else:
        rnd = random.Random(seed)
        name, tipe = "MANUSIA", guess_type(roi)
        jurus = rnd.choice(JURUS_MANUSIA)
    hp_max = rnd.randint(40, 120)
    return {"no": rnd.randint(1, 151), "name": name, "tipe": tipe, "hp": rnd.randint(hp_max // 3, hp_max),
            "hp_max": hp_max, "lv": rnd.randint(3, 60), "jurus": jurus}


def render_dex(roi, creature=None, t=0.0):
    """Layar pemindai retro: memindai, lalu menampilkan data makhluk (atau manusia) di dalam lensa."""
    h, w = roi.shape[:2]
    if h < 24 or w < 24:
        return roi
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY).astype(np.float32)
    out = np.dstack([gray * 0.85, gray, gray * 0.4]).clip(0, 255).astype(np.uint8)
    step = max(10, min(w, h) // 10)
    out[::step] = (out[::step] * 0.55).astype(np.uint8)
    out[:, ::step] = (out[:, ::step] * 0.55).astype(np.uint8)
    s = clamp(min(w, h) / 320, 0.35, 1.1)
    text_col = (200, 255, 210)

    # Bingkai bidik di keempat sudut
    L, m, th = int(min(w, h) * 0.15), int(6 * s) + 2, max(1, int(2 * s))
    for cx, cy, sx, sy in ((m, m, 1, 1), (w - m, m, -1, 1), (m, h - m, 1, -1), (w - m, h - m, -1, -1)):
        cv2.line(out, (cx, cy), (cx + sx * L, cy), (60, 60, 255), th)
        cv2.line(out, (cx, cy), (cx, cy + sy * L), (60, 60, 255), th)

    cycle = 4.0
    phase = (t % cycle) / cycle
    if phase < 0.35:  # sedang memindai
        y = int(phase / 0.35 * (h - 1))
        band = out[max(0, y - int(20 * s)):y]
        band[:] = np.clip(band.astype(np.int16) + 40, 0, 255).astype(np.uint8)
        cv2.line(out, (0, y), (w, y), (180, 255, 200), max(1, int(3 * s)))
        put_text(out, "MEMINDAI...", (m + int(6 * s), m + int(30 * s)), 0.6 * s, text_col, 1)
        return out

    info = dex_info(creature, roi, int(t // cycle))
    lines = [f"No.{info['no']:03d}  {info['name']}", f"TIPE: {info['tipe']}",
             f"HP {info['hp']}/{info['hp_max']}", f"LV {info['lv']}", f"JURUS: {info['jurus']}"]
    line_h = int(24 * s)
    ph = min(h, line_h * len(lines) + int(16 * s))
    out[h - ph:] = (out[h - ph:] * 0.3).astype(np.uint8)
    for i, line in enumerate(lines):
        y = h - ph + int(6 * s) + line_h * (i + 1)
        cv2.putText(out, line, (int(10 * s) + 4, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55 * s, text_col, 1, cv2.LINE_AA)
        if line.startswith("HP"):
            tw = cv2.getTextSize(line, cv2.FONT_HERSHEY_SIMPLEX, 0.55 * s, 1)[0][0]
            bx, bw = int(10 * s) + 4 + tw + int(10 * s), int(100 * s)
            frac = info["hp"] / info["hp_max"]
            color = (80, 220, 80) if frac > 0.5 else (60, 200, 255) if frac > 0.2 else (60, 60, 255)
            cv2.rectangle(out, (bx, y - int(10 * s)), (bx + bw, y), text_col, 1)
            cv2.rectangle(out, (bx + 1, y - int(10 * s) + 1), (bx + int(bw * frac) - 1, y - 1), color, -1)
    return out


# ---------------------------------------------------------------------
# Dunia monster: bola di tangan, bola terbang, makhluk, tangkap, efek
# ---------------------------------------------------------------------

class PokeWorld:
    def __init__(self, bank, play=None, say=None):
        self.bank = bank
        self.play = play or (lambda event: None)
        self.say = say or (lambda msg, dur=2.5: None)
        self.held = []       # bola di genggaman
        self.balls = []      # bola terbang / sedang menangkap
        self.creatures = []
        self.effects = []
        self.captured = 0
        self.palms = []
        self.w, self.h = 1280, 720
        self.hinted = False

    @property
    def needs_mask(self):
        return MAKHLUK_DI_BELAKANG and bool(self.creatures)

    def clear(self, now):
        for c in self.creatures:
            self.effects.append({"kind": "poof", "x": c["x"], "y": c["y"], "r": c["size"] * 0.4, "t0": now, "dur": 0.5})
        self.creatures.clear()
        self.balls.clear()
        self.held.clear()

    def creature_in(self, box):
        """Makhluk pertama yang titik tengahnya ada di dalam kotak (x0, y0, x1, y1)."""
        x0, y0, x1, y1 = box
        for c in self.creatures:
            if x0 <= c["x"] <= x1 and y0 <= c["y"] <= y1:
                return c
        return None

    # --- bola di tangan & lempar ---

    def update_hands(self, fists, now, w):
        """fists: daftar (posisi telapak, ukuran tangan) untuk tangan yang sedang mengepal."""
        free = list(range(len(fists)))
        for hb in self.held:
            best, best_d = None, 0.25 * w
            for i in free:
                d = dist(hb["pos"], fists[i][0])
                if d < best_d:
                    best, best_d = i, d
            if best is not None:
                free.remove(best)
                hb["pos"], hb["size"] = fists[best]
                hb["seen"] = now
                hb["hist"] = [s for s in hb["hist"] if now - s[0] <= 0.25] + [(now, *fists[best][0])]
        for i in free:
            pos, size = fists[i]
            self.held.append({"pos": pos, "size": size, "seen": now, "hist": [(now, *pos)]})
            if not self.hinted:
                self.hinted = True
                self.say("Buka tangan sambil mengayun untuk melempar bola!", 3.0)
        still = []
        for hb in self.held:
            if now - hb["seen"] > 0.1:  # tangan terbuka / hilang -> lempar
                self._throw(hb, now)
            else:
                still.append(hb)
        self.held = still

    def _throw(self, hb, now):
        hist = hb["hist"]
        t1, x1, y1 = hist[-1]
        older = [s for s in hist if t1 - s[0] >= 0.05]
        t0, x0, y0 = older[-1] if older else hist[0]
        vx = vy = 0.0
        if t1 - t0 > 0.01:
            vx, vy = (x1 - x0) / (t1 - t0) * KECEPATAN_LEMPAR, (y1 - y0) / (t1 - t0) * KECEPATAN_LEMPAR
        speed, vmax = math.hypot(vx, vy), 4.0 * self.w
        if speed > vmax:
            vx, vy = vx * vmax / speed, vy * vmax / speed
        r = hb["size"] * 0.55
        self.balls.append({"x": x1, "y": y1, "vx": vx, "vy": vy, "r": r, "angle": 0.0, "spin": vx / max(r, 1),
                           "state": "terbang", "t0": now, "creature": None, "wobbles": 0})
        self.play("lempar")

    # --- fisika & status ---

    def step(self, now, dt, w, h, palms=()):
        self.w, self.h = w, h
        self.palms = list(palms)
        dt = clamp(dt, 0.0, 0.05)
        g = GRAVITASI * h
        keep = []
        for b in self.balls:
            st = b["state"]
            alive = True
            if st == "terbang":
                speed = math.hypot(b["vx"], b["vy"])
                n = int(clamp(speed * dt / max(4.0, b["r"] * 0.5), 0, 9)) + 1
                sdt = dt / n
                for _ in range(n):
                    b["vy"] += g * sdt
                    b["x"] += b["vx"] * sdt
                    b["y"] += b["vy"] * sdt
                    b["angle"] += b["spin"] * sdt
                    c = self._hit_creature(b, now)
                    if c is not None:
                        self._start_catch(b, c, now)
                        break
                    r = b["r"]
                    if b["x"] - r <= 0 or b["x"] + r >= w or b["y"] - r <= 0 or b["y"] + r >= h:
                        b["x"], b["y"] = clamp(b["x"], r, w - r), clamp(b["y"], r, h - r)
                        b["state"], b["t0"] = "buka", now
                        self.effects.append({"kind": "flash", "x": b["x"], "y": b["y"], "r": b["r"] * 4,
                                             "t0": now, "dur": 0.45})
                        self.play("buka")
                        break
            elif st == "buka":
                if now - b["t0"] >= 0.3:
                    self._spawn(b["x"], b["y"], now)
                    alive = False
            elif st == "serap":
                if now - b["t0"] >= 0.45:
                    b["state"], b["t0"], b["wobbles"] = "goyang", now, 0
            elif st == "goyang":
                started = min(3, int((now - b["t0"]) / 0.7) + 1)
                while b["wobbles"] < started:
                    b["wobbles"] += 1
                    self.play("goyang")
                if now - b["t0"] >= 2.4:
                    c = b["creature"]
                    if random.random() < PELUANG_TANGKAP:
                        b["state"], b["t0"] = "berhasil", now
                        self.captured += 1
                        self.effects.append({"kind": "bintang", "x": b["x"], "y": b["y"], "r": b["r"] * 3,
                                             "t0": now, "dur": 1.0})
                        self.play("tangkap")
                        self.say(f"Tertangkap! {c['name']}", 3.0)
                    else:
                        c.update(born=now, x=b["x"], y=b["y"])
                        self.creatures.append(c)
                        self.effects.append({"kind": "flash", "x": b["x"], "y": b["y"], "r": b["r"] * 4,
                                             "t0": now, "dur": 0.4})
                        self.play("lepas")
                        self.say(f"{c['name']} lolos dari bola!", 2.5)
                        alive = False
            elif st == "berhasil":
                if now - b["t0"] >= 1.2:
                    alive = False
            if alive:
                keep.append(b)
        self.balls = keep

        # Makhluk bertipe LISTRIK sesekali menyambar tangan terdekat
        for c in self.creatures:
            if c["tipe"] == "LISTRIK" and now >= c["next_zap"] and now - c["born"] > 1.0:
                head = (c["x"], c["y"] - c["size"] * 0.25)
                if self.palms:
                    target = min(self.palms, key=lambda p: dist(p, head))
                else:
                    target = (random.uniform(0, w), random.choice([0, h]))
                c["zap_until"], c["zap_target"] = now + 0.35, target
                c["next_zap"] = now + random.uniform(*JEDA_PETIR)
                self.play("petir")
        self.effects = [e for e in self.effects if now - e["t0"] < e["dur"]]

    def _hit_creature(self, b, now):
        for c in self.creatures:
            if now - c["born"] < 0.3:
                continue
            if dist((b["x"], b["y"]), (c["x"], c["y"])) < c["size"] * 0.35 + b["r"]:
                return c
        return None

    def _start_catch(self, b, c, now):
        self.creatures.remove(c)
        b.update(state="serap", t0=now, creature=c, vx=0.0, vy=0.0, angle=0.0, from_xy=(c["x"], c["y"]))
        self.effects.append({"kind": "flash", "x": b["x"], "y": b["y"], "r": b["r"] * 3, "t0": now, "dur": 0.3,
                             "color": (80, 80, 255)})
        self.play("buka")

    def _spawn(self, x, y, now):
        info = random.choice(self.bank.creatures)
        size = UKURAN_MAKHLUK * self.h
        sh, sw = info["sprite"].shape[:2]
        width = size * sw / sh
        x = clamp(x, width / 2, self.w - width / 2)
        y = clamp(y, size / 2, self.h - size / 2)
        self.creatures.append({**info, "x": x, "y": y, "size": size, "born": now, "phase": random.random() * 6.28,
                               "next_zap": now + random.uniform(1.5, 3.5), "zap_until": 0.0, "zap_target": None})
        while len(self.creatures) > MAKS_MAKHLUK:
            old = self.creatures.pop(0)
            self.effects.append({"kind": "poof", "x": old["x"], "y": old["y"], "r": old["size"] * 0.4,
                                 "t0": now, "dur": 0.5})

    # --- gambar ---

    def _draw_creature(self, img, c, now, hide=None, scale=None, pos=None, tint=None):
        sh, sw = c["sprite"].shape[:2]
        if scale is None:
            scale = ease_out_back(min(1.0, (now - c["born"]) / 0.4))
        if scale <= 0.01:
            return
        bob = math.sin(now * 2.2 + c["phase"]) * 0.03 * c["size"]
        x, y = pos if pos is not None else (c["x"], c["y"] + bob)
        blend_rgba(img, c["sprite"], affine(c["size"] * scale / sh, 0.0, (sw / 2, sh / 2), (x, y)), hide, tint)
        if pos is None and scale > 0.9:
            s = max(0.4, c["size"] / 400)
            tw = cv2.getTextSize(c["name"], cv2.FONT_HERSHEY_SIMPLEX, 0.6 * s, 1)[0][0]
            put_text(img, c["name"], (int(x - tw / 2), int(y + c["size"] / 2 + 22 * s)), 0.6 * s, (255, 255, 255), 1)

    def _draw_ball(self, img, x, y, r, angle=0.0, glow=None):
        sh, sw = self.bank.ball.shape[:2]
        if glow is not None:
            cv2.circle(img, (int(x), int(y)), int(r * 1.4), glow, -1, cv2.LINE_AA)
        blend_rgba(img, self.bank.ball, affine(2 * r / max(sh, sw), angle, (sw / 2, sh / 2), (x, y)))

    def draw(self, img, now, hide=None, hands=None):
        for c in self.creatures:
            self._draw_creature(img, c, now, hide)

        for b in self.balls:
            st, p = b["state"], now - b["t0"]
            if st == "serap":  # makhluk mengecil & tersedot ke dalam bola
                k = clamp(p / 0.45, 0.0, 1.0)
                fx, fy = b["from_xy"]
                self._draw_creature(img, b["creature"], now, scale=1 - k,
                                    pos=(fx + (b["x"] - fx) * k, fy + (b["y"] - fy) * k), tint=((80, 80, 255), 0.6))
                self._draw_ball(img, b["x"], b["y"], b["r"])
            elif st == "goyang":
                local = p % 0.7
                angle = 0.45 * math.sin(local / 0.4 * 2 * math.pi) if local < 0.4 and p < 2.1 else 0.0
                self._draw_ball(img, b["x"], b["y"], b["r"], angle)
            elif st == "berhasil":
                self._draw_ball(img, b["x"], b["y"], b["r"])
                s = max(0.5, b["r"] / 40)
                tw = cv2.getTextSize("TERTANGKAP!", cv2.FONT_HERSHEY_SIMPLEX, 0.8 * s, 2)[0][0]
                put_text(img, "TERTANGKAP!", (int(b["x"] - tw / 2), int(b["y"] - b["r"] - 15 * s)), 0.8 * s,
                         (80, 235, 255), 2)
            elif st == "terbang" or (st == "buka" and p < 0.12):
                self._draw_ball(img, b["x"], b["y"], b["r"], b["angle"])

        for hb in self.held:
            self._draw_ball(img, hb["pos"][0], hb["pos"][1], hb["size"] * 0.55)

        # Petir: dari makhluk LISTRIK, dan dari jari kalau "tangan listrik" aktif
        bolts = []
        for c in self.creatures:
            if now < c["zap_until"] and c["zap_target"] is not None:
                bolts.append(((c["x"], c["y"] - c["size"] * 0.25), c["zap_target"]))
        if hands:
            for p in hands:
                tips = [p[i] for i in (4, 8, 12, 16, 20)]
                bolts += [(a, b) for a, b in zip(tips, tips[1:]) if random.random() < 0.8]
            if len(hands) >= 2 and dist(hands[0][8], hands[1][8]) < 0.6 * img.shape[1]:
                bolts.append((hands[0][8], hands[1][8]))
        draw_lightning(img, bolts)

        for e in self.effects:
            k = (now - e["t0"]) / e["dur"]
            x, y, r = int(e["x"]), int(e["y"]), e["r"]
            if e["kind"] == "flash":
                overlay = img.copy()
                cv2.circle(overlay, (x, y), int(r * (0.3 + 0.7 * k)), e.get("color", (255, 255, 255)), -1, cv2.LINE_AA)
                for i in range(10):
                    a = i * math.pi / 5 + k
                    cv2.line(overlay, (x, y), (int(x + math.cos(a) * r * 1.4 * k), int(y + math.sin(a) * r * 1.4 * k)),
                             (200, 255, 255), max(2, int(r * 0.05)), cv2.LINE_AA)
                cv2.addWeighted(overlay, 0.75 * (1 - k), img, 1 - 0.75 * (1 - k), 0, dst=img)
            elif e["kind"] == "bintang":
                for i in range(8):
                    a = i * math.pi / 4
                    sx, sy = x + math.cos(a) * r * k, y + math.sin(a) * r * k - r * 0.3 * k
                    size = max(3, int(r * 0.12 * (1 - k)))
                    cv2.line(img, (int(sx - size), int(sy)), (int(sx + size), int(sy)), (80, 235, 255), 2, cv2.LINE_AA)
                    cv2.line(img, (int(sx), int(sy - size)), (int(sx), int(sy + size)), (80, 235, 255), 2, cv2.LINE_AA)
            elif e["kind"] == "poof":
                for i in range(6):
                    a = i * math.pi / 3
                    cv2.circle(img, (int(x + math.cos(a) * r * k), int(y + math.sin(a) * r * k)),
                               max(2, int(r * 0.3 * (1 - k))), (220, 220, 220), -1, cv2.LINE_AA)
