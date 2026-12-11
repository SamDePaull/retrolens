"""Retrolens - permainan (dipilih lewat tombol GAME):

- POTONG : tebas buah yang dilempar dengan ujung telunjuk, hindari bom
- RITME  : not jatuh di 4 jalur, masukkan telunjuk ke kotak tepat waktu (lagu klasik bebas hak cipta)
- SUIT   : batu-gunting-kertas melawan komputer (pertama menang 3 = juara)
- GAMBAR : menggambar di udara dengan telunjuk
- MAKAN  : buka mulut untuk menangkap makanan yang jatuh, hindari cabai & tulang
- PISTOL : pistol jari, hentakkan tangan ke atas untuk menembak botol & kaleng di pagar
- HITUNG : jawab soal hitungan dengan menunjukkan jumlah jari

Setiap permainan punya: enter, update, draw (ikut foto/video), draw_ui (hanya di layar),
buttons (tombol yang bisa diklik / dicubit) dan click.
"""
import json
import math
import os
import random
from collections import Counter

import cv2
import numpy as np

import jari
from poke import affine, blend_rgba

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = cv2.FONT_HERSHEY_SIMPLEX
PINK_IKON = (180, 105, 255)
# Ikon game yang tinggal di modul lain: nama -> fungsi(img, (x, y), r). Diisi modul game itu sendiri.
IKON = {}


# ---------------------------------------------------------------------
# Alat bantu
# ---------------------------------------------------------------------

def ui_scale(w):
    return max(0.5, w / 1280)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def text(img, s, org, scale, color, thick=1):
    jari._text(img, s, (int(org[0]), int(org[1])), scale, color, thick)


def text_center(img, s, cx, y, scale, color, thick=1):
    tw = cv2.getTextSize(s, FONT, scale, thick)[0][0]
    text(img, s, (cx - tw / 2, y), scale, color, thick)


def seg_point_dist(a, b, p):
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(ax + t * dx - p[0], ay + t * dy - p[1])


def blend_rect(img, x0, y0, x1, y1, color, alpha):
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1)), min(h, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    roi = img[y0:y1, x0:x1]
    cv2.addWeighted(roi, 1 - alpha, np.full_like(roi, color), alpha, 0, dst=roi)


def blend_circle(img, c, r, color, alpha):
    h, w = img.shape[:2]
    r = int(r)
    x0, y0, x1, y1 = max(0, int(c[0]) - r), max(0, int(c[1]) - r), min(w, int(c[0]) + r + 1), min(h, int(c[1]) + r + 1)
    if x1 <= x0 or y1 <= y0 or r <= 0:
        return
    roi = img[y0:y1, x0:x1]
    mask = np.zeros(roi.shape[:2], np.uint8)
    cv2.circle(mask, (int(c[0]) - x0, int(c[1]) - y0), r, 255, -1, cv2.LINE_AA)
    a = (mask.astype(np.float32) / 255 * alpha)[..., None]
    roi[:] = (roi * (1 - a) + np.array(color, np.float32) * a).astype(np.uint8)


def draw_button(img, rect, label, active=False, hover=False, scale=0.6):
    x0, y0, x1, y1 = [int(v) for v in rect]
    blend_rect(img, x0, y0, x1, y1, (0, 200, 255) if active else (45, 45, 45), 0.75)
    cv2.rectangle(img, (x0, y0), (x1, y1), (255, 255, 255) if hover else (20, 20, 20), 3 if hover else 1)
    tw, th = cv2.getTextSize(label, FONT, scale, 2)[0]
    cv2.putText(img, label, ((x0 + x1 - tw) // 2, (y0 + y1 + th) // 2), FONT, scale,
                (20, 20, 20) if active else (240, 240, 240), 2, cv2.LINE_AA)


def progress_ring(img, c, r, frac, color=(0, 255, 255)):
    r = int(r)
    cv2.circle(img, (int(c[0]), int(c[1])), r, (60, 60, 60), max(3, r // 6), cv2.LINE_AA)
    cv2.ellipse(img, (int(c[0]), int(c[1])), (r, r), -90, 0, 360 * frac, color, max(3, r // 6), cv2.LINE_AA)


def dim(img, alpha=0.55):
    img[:] = (img * (1 - alpha)).astype(np.uint8)


def draw_score_lives(img, top, score, lives, s, max_lives=3):
    """Skor di tengah atas dan nyawa (bulat hijau = masih ada, X merah = hilang) di sebelahnya."""
    w = img.shape[1]
    y = top + int(46 * s)
    text_center(img, f"SKOR {score}", w / 2, y, 1.2 * s, (255, 255, 255), 3)
    for i in range(max_lives):
        cx, cy = int(w / 2 + (150 + i * 36) * s), int(y - 12 * s)
        if i < lives:
            cv2.circle(img, (cx, cy), int(12 * s), (80, 230, 80), -1, cv2.LINE_AA)
        else:
            d = int(11 * s)
            cv2.line(img, (cx - d, cy - d), (cx + d, cy + d), (60, 60, 255), 4)
            cv2.line(img, (cx - d, cy + d), (cx + d, cy - d), (60, 60, 255), 4)
    return y


def draw_game_over(img, title, score, best, new_best, s, extra=None):
    """Layar akhir: judul, skor, rekor (tombol MAIN LAGI digambar oleh draw_ui)."""
    h, w = img.shape[:2]
    dim(img, 0.5)
    text_center(img, title, w / 2, h * 0.34, 1.4 * s, (255, 255, 255), 3)
    text_center(img, f"SKOR: {score}", w / 2, h * 0.46, 1.6 * s, (0, 255, 255), 4)
    if extra:
        text_center(img, extra, w / 2, h * 0.54, 0.9 * s, (255, 255, 255), 2)
    text_center(img, "REKOR BARU!" if new_best else f"TERBAIK: {best}", w / 2, h * 0.62, 0.9 * s,
                (80, 230, 80) if new_best else (220, 220, 220), 2)


def draw_icon(img, name, c, r):
    """Ikon kecil tiap permainan untuk menu GAME (digambar, tanpa file gambar). c = tengah, r = setengah ukuran."""
    x, y = int(c[0]), int(c[1])
    r = max(6, int(r))
    if name in IKON:
        IKON[name](img, (x, y), r)
        return
    t = max(1, r // 8)
    A = cv2.LINE_AA
    P = lambda dx, dy: (int(x + dx * r), int(y + dy * r))
    if name == "POTONG":  # irisan semangka
        cv2.ellipse(img, P(0, -0.3), (r, r), 0, 0, 180, (40, 150, 50), -1, A)
        cv2.ellipse(img, P(0, -0.3), (int(r * 0.82), int(r * 0.82)), 0, 0, 180, (70, 60, 235), -1, A)
        for dx in (-0.4, 0, 0.4):
            cv2.circle(img, P(dx, 0.05), max(1, r // 9), (30, 30, 30), -1, A)
    elif name == "RITME":  # not musik
        cv2.circle(img, P(-0.35, 0.55), int(r * 0.3), (255, 220, 120), -1, A)
        cv2.circle(img, P(0.45, 0.4), int(r * 0.3), (255, 220, 120), -1, A)
        cv2.line(img, P(-0.08, 0.55), P(-0.08, -0.8), (255, 220, 120), t + 1, A)
        cv2.line(img, P(0.72, 0.4), P(0.72, -0.95), (255, 220, 120), t + 1, A)
        cv2.line(img, P(-0.08, -0.8), P(0.72, -0.95), (255, 220, 120), t * 3, A)
    elif name == "SUIT":  # gunting
        cv2.circle(img, P(-0.45, 0.55), int(r * 0.3), (60, 200, 255), t + 1, A)
        cv2.circle(img, P(0.45, 0.55), int(r * 0.3), (60, 200, 255), t + 1, A)
        cv2.line(img, P(-0.3, 0.3), P(0.55, -0.9), (220, 220, 220), t + 1, A)
        cv2.line(img, P(0.3, 0.3), P(-0.55, -0.9), (220, 220, 220), t + 1, A)
    elif name == "GAMBAR":  # pensil & coretan
        cv2.line(img, P(-0.9, 0.7), P(-0.2, 0.3), (80, 230, 80), t + 1, A)
        cv2.line(img, P(-0.2, 0.3), P(0.4, 0.75), (80, 230, 80), t + 1, A)
        cv2.line(img, P(-0.1, 0.1), P(0.7, -0.75), (0, 200, 255), t * 4, A)
        cv2.line(img, P(-0.1, 0.1), P(-0.25, 0.3), (60, 90, 140), t * 3, A)
    elif name == "MAKAN":  # apel
        cv2.circle(img, P(0, 0.15), int(r * 0.75), (50, 50, 220), -1, A)
        cv2.line(img, P(0, -0.55), P(0.1, -0.9), (40, 80, 120), t + 1, A)
        cv2.ellipse(img, P(0.35, -0.75), (int(r * 0.3), int(r * 0.14)), -20, 0, 360, (60, 180, 60), -1, A)
    elif name == "PISTOL":  # bidikan
        cv2.circle(img, P(0, 0), int(r * 0.75), (60, 60, 255), t + 1, A)
        cv2.circle(img, P(0, 0), int(r * 0.15), (60, 60, 255), -1, A)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cv2.line(img, P(dx * 0.4, dy * 0.4), P(dx, dy), (60, 60, 255), t + 1, A)
    elif name == "HITUNG":  # 1+2
        sc = r / 22
        tw = cv2.getTextSize("1+2", FONT, sc, max(1, t))[0][0]
        cv2.putText(img, "1+2", (x - tw // 2, y + int(r * 0.35)), FONT, sc, (0, 255, 255), max(1, t + 1), A)
    elif name == "KETAPEL":  # ketapel & peluru
        cv2.line(img, P(0, 1), P(0, 0.1), (40, 90, 150), t * 3, A)
        cv2.line(img, P(0, 0.1), P(-0.45, -0.6), (40, 90, 150), t * 3, A)
        cv2.line(img, P(0, 0.1), P(0.45, -0.6), (40, 90, 150), t * 3, A)
        cv2.line(img, P(-0.45, -0.6), P(-0.75, -0.2), (40, 40, 160), t + 1, A)
        cv2.line(img, P(0.45, -0.6), P(-0.75, -0.2), (40, 40, 160), t + 1, A)
        cv2.circle(img, P(-0.75, -0.2), int(r * 0.22), (150, 150, 150), -1, A)
    elif name == "MENARA":  # tumpukan balok
        for i, (w_, col) in enumerate(((1.5, (200, 120, 40)), (1.0, (40, 200, 245)), (1.2, (60, 60, 220)))):
            y0 = 0.95 - i * 0.6
            cv2.rectangle(img, P(-w_ / 2, y0 - 0.5), P(w_ / 2, y0), col, -1)
            cv2.rectangle(img, P(-w_ / 2, y0 - 0.5), P(w_ / 2, y0), (30, 30, 30), 1)
    elif name == "HOCKEY":  # pemukul & keping
        cv2.circle(img, P(-0.3, -0.2), int(r * 0.55), (60, 60, 230), -1, A)
        cv2.circle(img, P(-0.3, -0.2), int(r * 0.25), (120, 120, 255), -1, A)
        cv2.circle(img, P(0.5, 0.55), int(r * 0.32), (30, 30, 30), -1, A)
        cv2.circle(img, P(0.5, 0.55), int(r * 0.32), (200, 200, 200), 1, A)
    elif name == "TINJU":  # sarung tinju
        cv2.ellipse(img, P(0.05, -0.15), (int(r * 0.7), int(r * 0.6)), 0, 0, 360, (40, 40, 210), -1, A)
        cv2.ellipse(img, P(-0.55, 0.05), (int(r * 0.25), int(r * 0.35)), 0, 0, 360, (40, 40, 210), -1, A)
        cv2.rectangle(img, P(-0.4, 0.4), P(0.5, 0.95), (235, 235, 235), -1)
        cv2.ellipse(img, P(0.2, -0.35), (int(r * 0.25), int(r * 0.12)), -20, 0, 360, (120, 120, 255), -1, A)
    elif name == "PIANO":  # tuts
        for i in range(4):
            cv2.rectangle(img, P(-1 + i * 0.5, -0.7), P(-0.55 + i * 0.5, 0.8), (245, 245, 245), -1)
        for i in range(3):
            cv2.rectangle(img, P(-0.65 + i * 0.5, -0.7), P(-0.4 + i * 0.5, 0.15), (25, 25, 25), -1)
    elif name == "EKSPRESI":  # wajah kaget
        cv2.circle(img, P(0, 0), int(r * 0.9), (40, 200, 250), -1, A)
        cv2.circle(img, P(-0.32, -0.25), int(r * 0.13), (30, 30, 30), -1, A)
        cv2.circle(img, P(0.32, -0.25), int(r * 0.13), (30, 30, 30), -1, A)
        cv2.ellipse(img, P(0, 0.38), (int(r * 0.22), int(r * 0.28)), 0, 0, 360, (30, 30, 30), -1, A)
    elif name == "BENANG":  # benang merah melengkung di antara dua kelingking, bintang di atasnya
        pts = np.array([P(-0.95 + 1.9 * i / 20, 0.25 + 0.45 * math.sin(math.pi * i / 20)) for i in range(21)], np.int32)
        cv2.polylines(img, [pts], False, (60, 40, 235), max(2, t + 1), A)
        for sx in (-1, 1):
            cv2.ellipse(img, P(sx * 0.95, 0.2), (int(r * 0.12), int(r * 0.32)), 0, 0, 360, (190, 200, 240), -1, A)
            cv2.circle(img, P(sx * 0.95, 0.18), int(r * 0.12), (80, 60, 245), -1, A)
        star = [P(0.42 * math.cos(-math.pi / 2 + i * math.pi / 5) * (1 if i % 2 == 0 else 0.45),
                  -0.45 + 0.42 * math.sin(-math.pi / 2 + i * math.pi / 5) * (1 if i % 2 == 0 else 0.45)) for i in range(10)]
        cv2.fillPoly(img, [np.array(star, np.int32)], (60, 215, 255), A)
    elif name == "KUIS":  # gelembung tanya + panah kiri/kanan
        cv2.ellipse(img, P(0, -0.2), (int(r * 0.62), int(r * 0.5)), 0, 0, 360, (250, 250, 250), -1, A)
        cv2.fillPoly(img, [np.array([P(-0.15, 0.2), P(0.15, 0.2), P(-0.3, 0.55)], np.int32)], (250, 250, 250), A)
        cv2.putText(img, "?", P(-0.17, 0.0), FONT, r / 30, PINK_IKON, max(2, t + 1), A)
        for sx in (-1, 1):
            cv2.arrowedLine(img, P(sx * 0.62, 0.72), P(sx * 1.0, 0.72), PINK_IKON, max(2, t), A, tipLength=0.45)
    elif name == "HATI":  # hati dari dua tangan: dua belahan warna berbeda
        hp = [(16 * math.sin(a) ** 3 / 17, -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a)
                                             - math.cos(4 * a)) / 17) for a in np.linspace(0, 2 * math.pi, 40)]
        left = [P(-abs(px) * 0.95, py * 0.95 + 0.05) for px, py in hp]
        right = [P(abs(px) * 0.95, py * 0.95 + 0.05) for px, py in hp]
        cv2.fillPoly(img, [np.array(left, np.int32)], (150, 80, 255), A)
        cv2.fillPoly(img, [np.array(right, np.int32)], (200, 130, 255), A)
        cv2.line(img, P(0, -0.5), P(0, 0.8), (255, 255, 255), max(1, t), A)
    elif name == "PAHLAWAN":  # bola energi biru dengan sinar
        for i in range(8):
            a = i * math.pi / 4
            cv2.line(img, P(0.45 * math.cos(a), 0.45 * math.sin(a)), P(0.95 * math.cos(a), 0.95 * math.sin(a)),
                     (255, 220, 120), max(2, t), A)
        cv2.circle(img, P(0, 0), int(r * 0.5), (255, 200, 60), -1, A)
        cv2.circle(img, P(0, 0), int(r * 0.3), (255, 250, 220), -1, A)
    else:
        sc = r / 18
        tw = cv2.getTextSize(name[:1], FONT, sc, 2)[0][0]
        cv2.putText(img, name[:1], (x - tw // 2, y + int(r * 0.4)), FONT, sc, (255, 255, 255), 2, A)


class Scores:
    """Skor tertinggi, disimpan di skor.json."""

    def __init__(self, path=os.path.join(HERE, "skor.json")):
        self.path = path
        try:
            with open(path) as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {}

    def best(self, key):
        return self.data.get(key, 0)

    def submit(self, key, value, lower=False):
        """Simpan kalau rekor baru (lower=True: makin kecil makin baik, mis. waktu). Kembalikan True kalau rekor baru."""
        if lower:
            if key in self.data and value >= self.data[key]:
                return False
        elif value <= self.best(key):
            return False
        self.data[key] = value
        try:
            with open(self.path, "w") as f:
                json.dump(self.data, f, indent=2)
        except OSError:
            pass
        return True


class Game:
    NAME = ""
    HELP = []
    NEEDS_FACE = False  # True = main.py mengisi self.faces (titik-titik wajah) setiap frame
    NEEDS_MASK = False  # True = main.py mengisi self.mask (masker segmentasi badan) setiap frame

    def __init__(self, sfx=None, scores=None):
        self.sfx = sfx or (lambda event: None)
        self.scores = scores or Scores()
        self.top = 60
        self.w, self.h = 1280, 720
        self.faces = []
        self.face_ok = True  # False kalau model wajah tidak ada
        self.mask = None

    def enter(self, now):
        pass

    def leave(self):
        """Dipanggil saat pindah ke mode / permainan lain (mis. untuk mematikan musik)."""
        pass

    def update(self, hands, labels, now, dt, w, h):
        pass

    def draw(self, img, now):
        pass

    def draw_ui(self, img, now, hover=None):
        for label, rect in self.buttons(img.shape[1], img.shape[0]):
            draw_button(img, rect, label.split(":")[-1], hover=label == hover, scale=0.7 * ui_scale(img.shape[1]))

    def buttons(self, w, h):
        return []

    def click(self, label, now):
        pass

    def center_buttons(self, labels, w, h, y_frac=0.68, bw=260, bh=52):
        s = ui_scale(w)
        bw, bh, gap = int(bw * s), int(bh * s), int(14 * s)
        total = len(labels) * bw + (len(labels) - 1) * gap
        x = (w - total) // 2
        y = int(h * y_frac)
        return [(lab, (x + i * (bw + gap), y, x + i * (bw + gap) + bw, y + bh)) for i, lab in enumerate(labels)]


# ---------------------------------------------------------------------
# POTONG BUAH
# ---------------------------------------------------------------------

SPR, SC, SR_ = 160, 80, 64  # ukuran sprite, titik tengah, jari-jari buah di sprite

BUAH = {
    "SEMANGKA": dict(kulit=(40, 150, 50), gelap=(20, 90, 25), isi=(70, 60, 235), tepi=(200, 240, 210), skala=1.25),
    "JERUK":    dict(kulit=(0, 150, 255), gelap=(0, 105, 200), isi=(70, 190, 255), tepi=(170, 230, 255), skala=0.95),
    "APEL":     dict(kulit=(45, 45, 215), gelap=(30, 30, 140), isi=(185, 235, 245), tepi=(60, 60, 220), skala=0.95),
    "KIWI":     dict(kulit=(55, 95, 130), gelap=(35, 65, 90), isi=(70, 200, 120), tepi=(150, 235, 200), skala=0.85),
    "NANAS":    dict(kulit=(30, 165, 235), gelap=(20, 110, 170), isi=(100, 225, 250), tepi=(170, 245, 255), skala=1.1),
}


def _lighter(c, k=0.5):
    return tuple(int(v + (255 - v) * k) for v in c)


def _circle_mask():
    m = np.zeros((SPR, SPR), np.uint8)
    cv2.circle(m, (SC, SC), SR_, 255, -1, cv2.LINE_AA)
    return m


def make_fruit(kind):
    k = BUAH[kind]
    s = np.zeros((SPR, SPR, 4), np.uint8)
    A = (255,)
    cv2.circle(s, (SC, SC), SR_, k["kulit"] + A, -1, cv2.LINE_AA)
    rng = random.Random(kind)
    if kind == "SEMANGKA":
        for dx in (-44, -16, 14, 42):
            pts = np.array([(SC + dx + int(6 * math.sin(y / 9)), SC - SR_ + y) for y in range(0, 2 * SR_, 4)], np.int32)
            cv2.polylines(s, [pts], False, k["gelap"] + A, 9, cv2.LINE_AA)
    elif kind in ("JERUK", "KIWI"):
        for _ in range(60):
            a, r = rng.uniform(0, 6.3), rng.uniform(0, SR_ - 4)
            cv2.circle(s, (int(SC + r * math.cos(a)), int(SC + r * math.sin(a))), 1, k["gelap"] + A, -1)
    elif kind == "NANAS":
        for d in range(-SR_ * 2, SR_ * 2, 16):
            cv2.line(s, (SC + d - SR_, SC - SR_), (SC + d + SR_, SC + SR_), k["gelap"] + A, 3, cv2.LINE_AA)
            cv2.line(s, (SC + d + SR_, SC - SR_), (SC + d - SR_, SC + SR_), k["gelap"] + A, 3, cv2.LINE_AA)
    cm = _circle_mask()
    s[..., 3] = np.minimum(s[..., 3], cm)
    cv2.circle(s, (SC, SC), SR_, k["gelap"] + A, 3, cv2.LINE_AA)
    if kind == "APEL":
        cv2.line(s, (SC, SC - SR_ + 6), (SC + 6, SC - SR_ - 12), (40, 70, 100, 255), 5, cv2.LINE_AA)
        cv2.ellipse(s, (SC + 20, SC - SR_ - 6), (14, 7), -25, 0, 360, (60, 170, 60, 255), -1, cv2.LINE_AA)
    if kind == "NANAS":
        for ang in (-40, -20, 0, 20, 40):
            a = math.radians(ang - 90)
            tip = (int(SC + math.cos(a) * 30), int(SC - SR_ + 4 + math.sin(a) * 30))
            pts = np.array([(SC - 7, SC - SR_ + 8), tip, (SC + 7, SC - SR_ + 8)], np.int32)
            cv2.fillPoly(s, [pts], (50, 160, 60, 255), cv2.LINE_AA)
    cv2.ellipse(s, (SC - 22, SC - 24), (14, 9), -40, 0, 360, _lighter(k["kulit"], 0.6) + A, -1, cv2.LINE_AA)
    return s


def make_inside(kind):
    k = BUAH[kind]
    s = np.zeros((SPR, SPR, 4), np.uint8)
    A = (255,)
    cv2.circle(s, (SC, SC), SR_, k["kulit"] + A, -1, cv2.LINE_AA)
    cv2.circle(s, (SC, SC), int(SR_ * 0.9), k["tepi"] + A, -1, cv2.LINE_AA)
    cv2.circle(s, (SC, SC), int(SR_ * 0.8), k["isi"] + A, -1, cv2.LINE_AA)
    rng = random.Random(kind + "isi")
    if kind == "SEMANGKA":
        for _ in range(14):
            a, r = rng.uniform(0, 6.3), rng.uniform(10, SR_ * 0.6)
            cv2.ellipse(s, (int(SC + r * math.cos(a)), int(SC + r * math.sin(a))), (3, 6), math.degrees(a), 0, 360,
                        (25, 25, 25, 255), -1, cv2.LINE_AA)
    elif kind == "JERUK":
        for i in range(10):
            a = i * math.pi / 5
            cv2.line(s, (SC, SC), (int(SC + math.cos(a) * SR_ * 0.8), int(SC + math.sin(a) * SR_ * 0.8)),
                     k["tepi"] + A, 2, cv2.LINE_AA)
    elif kind == "KIWI":
        cv2.ellipse(s, (SC, SC), (14, 10), 0, 0, 360, (225, 245, 240, 255), -1, cv2.LINE_AA)
        for i in range(18):
            a = i * math.pi / 9
            cv2.circle(s, (int(SC + math.cos(a) * 26), int(SC + math.sin(a) * 26)), 2, (25, 25, 25, 255), -1)
    elif kind == "APEL":
        for i in range(5):
            a = i * 2 * math.pi / 5 - math.pi / 2
            cv2.ellipse(s, (int(SC + math.cos(a) * 12), int(SC + math.sin(a) * 12)), (6, 3), math.degrees(a), 0, 360,
                        (40, 70, 110, 255), -1, cv2.LINE_AA)
    elif kind == "NANAS":
        cv2.circle(s, (SC, SC), 14, _lighter(k["isi"], 0.5) + A, -1, cv2.LINE_AA)
    cv2.circle(s, (SC, SC), SR_, k["gelap"] + A, 3, cv2.LINE_AA)
    return s


def make_bomb():
    s = np.zeros((SPR, SPR, 4), np.uint8)
    cv2.circle(s, (SC, SC + 6), SR_ - 6, (35, 35, 35, 255), -1, cv2.LINE_AA)
    cv2.ellipse(s, (SC - 18, SC - 14), (14, 9), -40, 0, 360, (110, 110, 110, 255), -1, cv2.LINE_AA)
    cv2.rectangle(s, (SC - 10, SC - SR_ + 2), (SC + 10, SC - SR_ + 16), (90, 90, 90, 255), -1)
    cv2.ellipse(s, (SC + 14, SC - SR_), (14, 12), 0, 180, 300, (60, 110, 160, 255), 4, cv2.LINE_AA)
    text(s, "X", (SC - 12, SC + 22), 1.2, (60, 60, 230), 3)
    s[..., 3] = np.where(s[..., :3].max(axis=2) > 0, 255, s[..., 3])
    return s


BOM_SUMBU = (SC + 26, SC - SR_ - 4)  # ujung sumbu bom di sprite


def half_sprite(inside, nx, ny, side):
    yy, xx = np.mgrid[0:SPR, 0:SPR]
    keep = ((xx - SC) * nx + (yy - SC) * ny) * side > 0
    out = inside.copy()
    out[..., 3] = np.where(keep, out[..., 3], 0)
    return out


class Potong(Game):
    NAME = "POTONG"
    HELP = ["POTONG BUAH: ayunkan telunjuk dengan cepat untuk menebas buah | jangan kena BOM",
            "Buah jatuh tanpa ditebas = nyawa berkurang | tebas 3+ buah dalam sekali ayun = COMBO"]

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.whole = {k: make_fruit(k) for k in BUAH}
        self.inside = {k: make_inside(k) for k in BUAH}
        self.bomb = make_bomb()
        self.reset(0.0)

    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state, self.t0, self.start = "siap", now, now
        self.score, self.lives = 0, 3
        self.fruits, self.halves, self.particles, self.splats, self.popups = [], [], [], [], []
        self.trails = {}
        self.next_spawn = now + 2.0
        self.combo, self.last_slice = 0, 0.0
        self.flash_until = 0.0
        self.new_best = False

    def buttons(self, w, h):
        return self.center_buttons(["MAIN LAGI"], w, h) if self.state == "selesai" else []

    def click(self, label, now):
        if label == "MAIN LAGI":
            self.reset(now)

    def _game_over(self, now):
        self.state, self.t0 = "selesai", now
        self.new_best = self.scores.submit("potong", self.score)

    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        dt = min(max(dt, 0.0), 0.05)
        g = 1.3 * h

        # Pedang = ujung telunjuk tiap tangan
        keys = labels if len(set(labels)) == len(labels) and all(labels) else [str(i) for i in range(len(hands))]
        for p, key in zip(hands, keys):
            tr = self.trails.setdefault(key, [])
            tr.append((now, p[8][0], p[8][1]))
            while tr and now - tr[0][0] > 0.15:
                tr.pop(0)
            if self.state == "main" and len(tr) >= 2:
                (t0, x0, y0), (t1, x1, y1) = tr[-2], tr[-1]
                L = math.hypot(x1 - x0, y1 - y0)
                if t1 > t0 and 0 < L < 0.4 * w and L / (t1 - t0) > 0.9 * h:
                    self._slice((x0, y0), (x1, y1), now)
        for k in list(self.trails):
            if k not in keys:
                del self.trails[k]

        if self.state == "siap" and now - self.t0 > 2.0:
            self.state, self.start, self.next_spawn = "main", now, now

        if self.state == "main":
            if now >= self.next_spawn:
                self._spawn(now)
            if self.combo and now - self.last_slice > 0.3:
                if self.combo >= 3:
                    self.score += self.combo
                    self.popups.append((f"COMBO x{self.combo}  +{self.combo}", w / 2, h * 0.45, now, (0, 255, 255)))
                    self.sfx("combo")
                self.combo = 0

        keep = []
        for f in self.fruits:
            f["vy"] += g * dt
            f["x"] += f["vx"] * dt
            f["y"] += f["vy"] * dt
            f["angle"] += f["spin"] * dt
            if f["vy"] > 0 and f["y"] - f["r"] > h:
                if f["kind"] != "BOM" and self.state == "main":
                    self.lives -= 1
                    self.sfx("lewat")
                    self.popups.append(("X", f["x"], h - 40, now, (60, 60, 255)))
                    if self.lives <= 0:
                        self._game_over(now)
                continue
            keep.append(f)
        self.fruits = keep
        for hf in self.halves:
            hf["vy"] += g * dt
            hf["x"] += hf["vx"] * dt
            hf["y"] += hf["vy"] * dt
            hf["angle"] += hf["spin"] * dt
        self.halves = [hf for hf in self.halves if hf["y"] - hf["r"] < h]
        for pt in self.particles:
            pt[3] += g * 0.6 * dt
            pt[0] += pt[2] * dt
            pt[1] += pt[3] * dt
        self.particles = [pt for pt in self.particles if now - pt[6] < 0.8]
        self.splats = [sp for sp in self.splats if now - sp[4] < 1.5]
        self.popups = [pp for pp in self.popups if now - pp[3] < 1.0]

    def _spawn(self, now):
        el = now - self.start
        w, h, g = self.w, self.h, 1.3 * self.h
        for _ in range(random.randint(1, min(4, 1 + int(el // 15)))):
            kind = "BOM" if random.random() < min(0.3, 0.1 + el / 300) else random.choice(list(BUAH))
            r = 0.065 * h * (BUAH[kind]["skala"] if kind != "BOM" else 1.0)
            x = random.uniform(0.2 * w, 0.8 * w)
            y = h + r
            peak = random.uniform(0.15 * h, 0.45 * h)
            vy = -math.sqrt(2 * g * (y - peak))
            vx = (w / 2 - x) * random.uniform(0.2, 0.6) + random.uniform(-0.08, 0.08) * w
            self.fruits.append({"kind": kind, "x": x, "y": y, "vx": vx, "vy": vy, "r": r,
                                "angle": random.uniform(0, 6.3), "spin": random.uniform(-3, 3)})
        self.next_spawn = now + max(0.7, 1.6 - el / 60) * random.uniform(0.8, 1.2)

    def _slice(self, a, b, now):
        L = dist(a, b) or 1.0
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        for f in list(self.fruits):
            if seg_point_dist(a, b, (f["x"], f["y"])) >= f["r"]:
                continue
            self.fruits.remove(f)
            if f["kind"] == "BOM":
                self.flash_until = now + 0.5
                for _ in range(30):
                    ang, sp = random.uniform(0, 6.3), random.uniform(0.2, 0.8) * self.h
                    self.particles.append([f["x"], f["y"], math.cos(ang) * sp, math.sin(ang) * sp,
                                           random.choice([(0, 120, 255), (30, 30, 30), (0, 220, 255)]), 6, now])
                self.sfx("bom")
                self._game_over(now)
                return
            # Dua belahan terbang menjauh tegak lurus garis tebasan
            ca, sa = math.cos(-f["angle"]), math.sin(-f["angle"])
            snx, sny = nx * ca - ny * sa, nx * sa + ny * ca
            for side in (1, -1):
                sep = side * 0.25 * self.h
                self.halves.append({"sprite": half_sprite(self.inside[f["kind"]], snx, sny, side), "r": f["r"],
                                    "x": f["x"], "y": f["y"], "vx": f["vx"] + nx * sep, "vy": f["vy"] + ny * sep,
                                    "angle": f["angle"], "spin": f["spin"] + side * 2.5})
            juice = BUAH[f["kind"]]["isi"]
            for _ in range(14):
                ang, sp = random.uniform(0, 6.3), random.uniform(0.1, 0.5) * self.h
                self.particles.append([f["x"], f["y"], math.cos(ang) * sp, math.sin(ang) * sp, juice,
                                       random.randint(3, 7), now])
            self.splats.append((f["x"], f["y"], juice, f["r"] * 1.5, now))
            self.score += 1
            self.combo = self.combo + 1 if now - self.last_slice < 0.3 else 1
            self.last_slice = now
            self.sfx("potong")

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        for x, y, color, r, t0 in self.splats:
            blend_circle(img, (x, y), r, color, 0.45 * (1 - (now - t0) / 1.5))
        for f in self.fruits:
            spr = self.bomb if f["kind"] == "BOM" else self.whole[f["kind"]]
            M = affine(f["r"] / SR_, f["angle"], (SC, SC), (f["x"], f["y"]))
            blend_rgba(img, spr, M)
            if f["kind"] == "BOM":  # percikan api di ujung sumbu
                fx, fy = M @ np.array([BOM_SUMBU[0], BOM_SUMBU[1], 1.0], np.float32)
                for _ in range(4):
                    cv2.circle(img, (int(fx + random.uniform(-6, 6)), int(fy + random.uniform(-6, 6))),
                               random.randint(2, 5), random.choice([(0, 220, 255), (0, 140, 255), (255, 255, 255)]), -1)
        for hf in self.halves:
            blend_rgba(img, hf["sprite"], affine(hf["r"] / SR_, hf["angle"], (SC, SC), (hf["x"], hf["y"])))
        for x, y, vx, vy, color, size, t0 in self.particles:
            cv2.circle(img, (int(x), int(y)), max(1, int(size * (1 - (now - t0) / 0.8))), color, -1, cv2.LINE_AA)

        for tr in self.trails.values():  # jejak pedang bercahaya
            pts = [(int(x), int(y)) for _, x, y in tr]
            for i in range(1, len(pts)):
                k = i / len(pts)
                cv2.line(img, pts[i - 1], pts[i], (255, 230, 150), max(2, int(14 * k * s)), cv2.LINE_AA)
                cv2.line(img, pts[i - 1], pts[i], (255, 255, 255), max(1, int(6 * k * s)), cv2.LINE_AA)

        for msg, x, y, t0, color in self.popups:
            k = (now - t0) / 1.0
            text_center(img, msg, x, y - 40 * k * s, 1.0 * s, color, 2)

        draw_score_lives(img, self.top, self.score, self.lives, s)

        if now < self.flash_until:
            k = (self.flash_until - now) / 0.5
            cv2.addWeighted(img, 1 - 0.8 * k, np.full_like(img, 255), 0.8 * k, 0, dst=img)
        if self.state == "siap":
            text_center(img, "SIAP?" if now - self.t0 < 1.2 else "MULAI!", w / 2, h * 0.5, 2.2 * s, (0, 255, 255), 5)
        elif self.state == "selesai":
            dim(img, 0.5)
            text_center(img, "PERMAINAN SELESAI", w / 2, h * 0.38, 1.4 * s, (255, 255, 255), 3)
            text_center(img, f"SKOR: {self.score}", w / 2, h * 0.5, 1.6 * s, (0, 255, 255), 4)
            best = "REKOR BARU!" if self.new_best else f"TERBAIK: {self.scores.best('potong')}"
            text_center(img, best, w / 2, h * 0.6, 0.9 * s, (80, 230, 80) if self.new_best else (220, 220, 220), 2)


# ---------------------------------------------------------------------
# RITME MUSIK
# ---------------------------------------------------------------------

# (nama, tingkat, tempo BPM, not:ketukan). Semua melodi bebas hak cipta (public domain).
LAGU = [
    ("TWINKLE TWINKLE", "Mudah", 96,
     "C4:1 C4:1 G4:1 G4:1 A4:1 A4:1 G4:2 F4:1 F4:1 E4:1 E4:1 D4:1 D4:1 C4:2 "
     "G4:1 G4:1 F4:1 F4:1 E4:1 E4:1 D4:2 G4:1 G4:1 F4:1 F4:1 E4:1 E4:1 D4:2 "
     "C4:1 C4:1 G4:1 G4:1 A4:1 A4:1 G4:2 F4:1 F4:1 E4:1 E4:1 D4:1 D4:1 C4:2"),
    ("FRERE JACQUES", "Mudah", 100,
     "C4:1 D4:1 E4:1 C4:1 C4:1 D4:1 E4:1 C4:1 E4:1 F4:1 G4:2 E4:1 F4:1 G4:2 "
     "G4:0.5 A4:0.5 G4:0.5 F4:0.5 E4:1 C4:1 G4:0.5 A4:0.5 G4:0.5 F4:0.5 E4:1 C4:1 "
     "C4:1 G3:1 C4:2 C4:1 G3:1 C4:2"),
    ("HAPPY BIRTHDAY", "Sedang", 90,
     "G4:0.5 G4:0.5 A4:1 G4:1 C5:1 B4:2 G4:0.5 G4:0.5 A4:1 G4:1 D5:1 C5:2 "
     "G4:0.5 G4:0.5 G5:1 E5:1 C5:1 B4:1 A4:2 F5:0.5 F5:0.5 E5:1 C5:1 D5:1 C5:2"),
    ("ODE TO JOY", "Sedang", 100,
     "E4:1 E4:1 F4:1 G4:1 G4:1 F4:1 E4:1 D4:1 C4:1 C4:1 D4:1 E4:1 E4:1.5 D4:0.5 D4:2 "
     "E4:1 E4:1 F4:1 G4:1 G4:1 F4:1 E4:1 D4:1 C4:1 C4:1 D4:1 E4:1 D4:1.5 C4:0.5 C4:2"),
    ("FUR ELISE", "Sulit", 72,
     "E5:0.5 D#5:0.5 E5:0.5 D#5:0.5 E5:0.5 B4:0.5 D5:0.5 C5:0.5 A4:1.5 C4:0.5 E4:0.5 A4:0.5 B4:1.5 "
     "E4:0.5 G#4:0.5 B4:0.5 C5:1.5 E4:0.5 E5:0.5 D#5:0.5 E5:0.5 D#5:0.5 E5:0.5 B4:0.5 D5:0.5 C5:0.5 "
     "A4:1.5 C4:0.5 E4:0.5 A4:0.5 B4:1.5 E4:0.5 C5:0.5 B4:0.5 A4:2"),
]
NADA = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
WARNA_JALUR = [(255, 140, 60), (90, 220, 90), (60, 200, 255), (210, 90, 255)]
TURUN = 2.0          # detik not jatuh dari atas sampai garis
PAS, BAGUS = 0.09, 0.18  # jendela waktu PERFECT dan GOOD (detik)


def note_midi(n):
    acc = 1 if len(n) > 2 and n[1] == "#" else 0
    return 12 * (int(n[1 + acc:]) + 1) + NADA[n[0]] + acc


def build_chart(bpm, notes_str):
    beat, notes = 0.0, []
    for tok in notes_str.split():
        name, dur = tok.split(":")
        notes.append({"t": beat * 60 / bpm, "midi": note_midi(name), "name": name, "judged": None})
        beat += float(dur)
    pitches = sorted({n["midi"] for n in notes})
    for n in notes:  # nada rendah di jalur kiri, nada tinggi di kanan
        n["lane"] = min(3, pitches.index(n["midi"]) * 4 // len(pitches))
    return notes


class Ritme(Game):
    NAME = "RITME"
    HELP = ["RITME: masukkan telunjuk ke kotak jalur tepat saat not sampai di garis",
            "PERFECT = paling pas | GOOD = hampir | not lewat = MISS | combo menambah skor"]

    def __init__(self, sfx=None, scores=None, get_synth=None, sound_on=None):
        super().__init__(sfx, scores)
        self.get_synth = get_synth or (lambda: None)
        self.sound_on = sound_on or (lambda: True)
        self.state = "pilih"
        self.song = 0

    def enter(self, now):
        self.state = "pilih"
        self.get_synth()  # siapkan suara lebih awal

    def start(self, idx, now):
        self.song = idx
        name, level, bpm, notes = LAGU[idx]
        self.notes = build_chart(bpm, notes)
        self.start_t = now + 3.0
        self.state = "main"
        self.score = self.combo = self.max_combo = 0
        self.counts = {"PERFECT": 0, "GOOD": 0, "MISS": 0}
        self.prev_inside = [False] * 4
        self.flash = [0.0] * 4
        self.popups = []
        self.last_tick = None

    def geometry(self, w, h):
        x0, x1 = 0.22 * w, 0.78 * w
        return x0, x1, (x1 - x0) / 4, self.top + 0.09 * h, 0.75 * h, 0.06 * h  # x0, x1, lebar jalur, atas, garis, tinggi kotak

    def buttons(self, w, h):
        s = ui_scale(w)
        if self.state == "pilih":
            bw, bh, gap = int(420 * s), int(50 * s), int(10 * s)
            y0 = int(self.top + 0.16 * h)
            return [(f"LAGU:{i}:{name}", ((w - bw) // 2, y0 + i * (bh + gap), (w + bw) // 2, y0 + i * (bh + gap) + bh))
                    for i, (name, _, _, _) in enumerate(LAGU)]
        if self.state == "hasil":
            return self.center_buttons(["MAIN LAGI", "PILIH LAGU"], w, h, 0.74)
        return []

    def click(self, label, now):
        if label.startswith("LAGU:"):
            self.start(int(label.split(":")[1]), now)
        elif label == "MAIN LAGI":
            self.start(self.song, now)
        elif label == "PILIH LAGU":
            self.state = "pilih"

    def _judge(self, n, kind, now):
        n["judged"] = kind
        self.counts[kind] += 1
        if kind == "MISS":
            self.combo = 0
        else:
            self.combo += 1
            self.max_combo = max(self.max_combo, self.combo)
            self.score += int((300 if kind == "PERFECT" else 100) * (1 + min(self.combo, 40) / 40))
            synth = self.get_synth()
            if synth is not None and self.sound_on():
                synth.play(n["midi"], 0.9)
        self.popups.append((kind, n["lane"], now))

    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        if self.state != "main":
            return
        t = now - self.start_t
        if t < 0:
            tick = math.ceil(-t)
            if tick != self.last_tick:
                self.last_tick = tick
                self.sfx("hitung")
        x0, x1, lw, top, hit_y, box_h = self.geometry(w, h)
        inside = [False] * 4
        for p in hands:
            x, y = p[8]
            if x0 <= x < x1 and abs(y - hit_y) <= box_h:
                inside[int((x - x0) // lw)] = True
        for lane in range(4):
            if inside[lane] and not self.prev_inside[lane]:  # telunjuk baru masuk kotak
                self.flash[lane] = now
                cands = [n for n in self.notes if n["lane"] == lane and n["judged"] is None and abs(n["t"] - t) <= BAGUS]
                if cands:
                    n = min(cands, key=lambda q: abs(q["t"] - t))
                    self._judge(n, "PERFECT" if abs(n["t"] - t) <= PAS else "GOOD", now)
        self.prev_inside = inside
        for n in self.notes:
            if n["judged"] is None and t - n["t"] > BAGUS:
                self._judge(n, "MISS", now)
        self.popups = [pp for pp in self.popups if now - pp[2] < 0.6]
        if t > self.notes[-1]["t"] + 1.5:
            self.state = "hasil"
            total = len(self.notes)
            self.acc = (self.counts["PERFECT"] + 0.5 * self.counts["GOOD"]) / total
            self.grade = "S" if self.acc >= 0.95 else "A" if self.acc >= 0.85 else "B" if self.acc >= 0.7 else "C" if self.acc >= 0.5 else "D"
            self.new_best = self.scores.submit(f"ritme:{LAGU[self.song][0]}", self.score)
            self.sfx("menang" if self.acc >= 0.7 else "seri")

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        if self.state == "pilih":
            dim(img, 0.45)
            text_center(img, "PILIH LAGU", w / 2, self.top + 0.11 * h, 1.3 * s, (0, 255, 255), 3)
            return
        if self.state == "hasil":
            dim(img, 0.55)
            name = LAGU[self.song][0]
            text_center(img, name, w / 2, self.top + 0.1 * h, 1.0 * s, (255, 255, 255), 2)
            text_center(img, self.grade, w / 2, self.top + 0.28 * h, 3.0 * s, (0, 255, 255), 7)
            text_center(img, f"SKOR {self.score}   AKURASI {self.acc * 100:.0f}%   COMBO {self.max_combo}",
                        w / 2, self.top + 0.38 * h, 0.8 * s, (255, 255, 255), 2)
            c = self.counts
            text_center(img, f"PERFECT {c['PERFECT']}   GOOD {c['GOOD']}   MISS {c['MISS']}", w / 2,
                        self.top + 0.45 * h, 0.7 * s, (200, 200, 200), 2)
            best = "REKOR BARU!" if self.new_best else f"TERBAIK: {self.scores.best('ritme:' + name)}"
            text_center(img, best, w / 2, self.top + 0.52 * h, 0.8 * s, (80, 230, 80) if self.new_best else (220, 220, 220), 2)
            return

        t = now - self.start_t
        x0, x1, lw, top, hit_y, box_h = self.geometry(w, h)
        blend_rect(img, x0, top, x1, hit_y + box_h, (20, 20, 20), 0.45)
        for i in range(1, 4):
            cv2.line(img, (int(x0 + i * lw), int(top)), (int(x0 + i * lw), int(hit_y + box_h)), (90, 90, 90), 1)
        for lane in range(4):  # kotak pukul
            bx0, bx1 = int(x0 + lane * lw + 4), int(x0 + (lane + 1) * lw - 4)
            k = max(0.0, 1 - (now - self.flash[lane]) / 0.2)
            if k > 0:
                blend_rect(img, bx0, hit_y - box_h, bx1, hit_y + box_h, WARNA_JALUR[lane], 0.6 * k)
            cv2.rectangle(img, (bx0, int(hit_y - box_h)), (bx1, int(hit_y + box_h)), WARNA_JALUR[lane], 2)
        cv2.line(img, (int(x0), int(hit_y)), (int(x1), int(hit_y)), (255, 255, 255), 2)

        nh = max(10, int(0.035 * h))
        for n in self.notes:
            if n["judged"] is not None:
                continue
            dt_ = n["t"] - t
            if not -BAGUS <= dt_ <= TURUN:
                continue
            y = hit_y - dt_ / TURUN * (hit_y - top)
            lane = n["lane"]
            nx0, nx1 = int(x0 + lane * lw + 8), int(x0 + (lane + 1) * lw - 8)
            cv2.rectangle(img, (nx0, int(y - nh / 2)), (nx1, int(y + nh / 2)), WARNA_JALUR[lane], -1)
            cv2.rectangle(img, (nx0, int(y - nh / 2)), (nx1, int(y + nh / 2)), (255, 255, 255), 2)
            text_center(img, n["name"], (nx0 + nx1) / 2, y + 6 * s, 0.5 * s, (255, 255, 255), 1)

        for kind, lane, t0 in self.popups:
            k = (now - t0) / 0.6
            color = {"PERFECT": (0, 255, 255), "GOOD": (80, 230, 80), "MISS": (60, 60, 255)}[kind]
            text_center(img, kind, x0 + (lane + 0.5) * lw, hit_y - box_h - 10 - 30 * k * s, 0.7 * s, color, 2)

        text_center(img, f"SKOR {self.score}", w / 2, self.top + int(36 * s), 1.0 * s, (255, 255, 255), 2)
        if self.combo >= 3:
            text_center(img, f"{self.combo} COMBO", w / 2, top + 0.25 * (hit_y - top), 1.1 * s, (0, 255, 255), 3)
        prog = max(0.0, min(1.0, t / (self.notes[-1]["t"] + 1.0)))
        cv2.rectangle(img, (int(x0), int(top) - 6), (int(x0 + (x1 - x0) * prog), int(top) - 2), (0, 255, 255), -1)
        if t < 0:
            text_center(img, str(math.ceil(-t)), w / 2, h * 0.45, 3.0 * s, (255, 255, 255), 7)

    def draw_ui(self, img, now, hover=None):
        s = ui_scale(img.shape[1])
        for label, (bx0, by0, bx1, by1) in self.buttons(img.shape[1], img.shape[0]):
            if label.startswith("LAGU:"):
                i = int(label.split(":")[1])
                name, level, _, _ = LAGU[i]
                draw_button(img, (bx0, by0, bx1, by1), name, hover=label == hover, scale=0.65 * s)
                info = f"{level}  |  terbaik {self.scores.best('ritme:' + name)}"
                text(img, info, (bx1 + 12 * s, (by0 + by1) / 2 + 6 * s), 0.5 * s, (220, 220, 220), 1)
            else:
                draw_button(img, (bx0, by0, bx1, by1), label, hover=label == hover, scale=0.7 * s)


# ---------------------------------------------------------------------
# SUIT (batu-gunting-kertas)
# ---------------------------------------------------------------------

PILIHAN = ["BATU", "GUNTING", "KERTAS"]
MENGALAHKAN = {"BATU": "GUNTING", "GUNTING": "KERTAS", "KERTAS": "BATU"}


def classify_rps(p):
    """Baca tangan: kepal = BATU, telunjuk + tengah = GUNTING, telapak terbuka = KERTAS."""
    up = jari.fingers_up(p)
    n = sum(up[1:])
    if n == 0:
        return "BATU"
    if up[1] and up[2] and not up[3] and not up[4]:
        return "GUNTING"
    if n >= 3:
        return "KERTAS"
    return None


def draw_rps_icon(img, kind, c, size, shake=0.0):
    cx, cy = int(c[0]), int(c[1] + shake)
    r = int(size / 2)
    if kind == "BATU":
        pts = np.array([(cx + int(r * f * math.cos(a)), cy + int(r * f * math.sin(a)))
                        for a, f in zip(np.linspace(0, 2 * math.pi, 9)[:-1], (0.95, 0.8, 1.0, 0.85, 0.95, 0.75, 0.9, 0.85))],
                       np.int32)
        cv2.fillPoly(img, [pts], (125, 125, 135), cv2.LINE_AA)
        cv2.polylines(img, [pts], True, (60, 60, 70), max(2, r // 15), cv2.LINE_AA)
        cv2.ellipse(img, (cx - r // 3, cy - r // 3), (r // 4, r // 7), -30, 0, 360, (190, 190, 200), -1, cv2.LINE_AA)
    elif kind == "KERTAS":
        w2, h2 = int(r * 0.75), r
        pts = np.array([(cx - w2, cy - h2), (cx + w2 - r // 4, cy - h2), (cx + w2, cy - h2 + r // 4),
                        (cx + w2, cy + h2), (cx - w2, cy + h2)], np.int32)
        cv2.fillPoly(img, [pts], (245, 245, 245), cv2.LINE_AA)
        cv2.polylines(img, [pts], True, (150, 150, 150), 2, cv2.LINE_AA)
        for i in range(1, 6):
            y = cy - h2 + i * 2 * h2 // 6
            cv2.line(img, (cx - w2 + r // 8, y), (cx + w2 - r // 8, y), (220, 170, 120), 2)
    elif kind == "GUNTING":
        for sx in (-1, 1):
            cv2.line(img, (cx, cy), (cx + sx * int(r * 0.55), cy - r), (210, 210, 220), max(4, r // 6), cv2.LINE_AA)
            cv2.line(img, (cx, cy), (cx - sx * int(r * 0.35), cy + int(r * 0.45)), (60, 60, 220), max(4, r // 8), cv2.LINE_AA)
            cv2.circle(img, (cx - sx * int(r * 0.45), cy + int(r * 0.65)), int(r * 0.25), (60, 60, 220), max(3, r // 10), cv2.LINE_AA)
        cv2.circle(img, (cx, cy), max(3, r // 10), (40, 40, 40), -1, cv2.LINE_AA)
    else:
        cv2.circle(img, (cx, cy), r, (80, 80, 80), -1, cv2.LINE_AA)
        text_center(img, "?", cx, cy + r * 0.35, r / 30, (255, 255, 255), max(2, r // 12))


class Suit(Game):
    NAME = "SUIT"
    HELP = ["SUIT: kepal = BATU | telunjuk + jari tengah = GUNTING | telapak terbuka = KERTAS",
            "Ikuti hitungan BATU... GUNTING... KERTAS! lalu tahan tanganmu | pertama menang 3 = juara"]
    KETUK = 0.6

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.reset(0.0)

    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.you = self.cpu = 0
        self.round = 1
        self.state, self.t0 = "tunggu", now
        self.seen_since = None
        self.tick = -1
        self.votes = []
        self.you_pick = self.cpu_pick = self.result = None
        self.live = None
        self.msg = None

    def buttons(self, w, h):
        return self.center_buttons(["MAIN LAGI"], w, h, 0.78) if self.state == "selesai" else []

    def click(self, label, now):
        if label == "MAIN LAGI":
            self.reset(now)

    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        hand = max(hands, key=lambda p: dist(p[0], p[9])) if hands else None
        self.live = classify_rps(hand) if hand else None
        if self.state == "tunggu":
            if hand is None:
                self.seen_since = None
            elif self.seen_since is None:
                self.seen_since = now
            elif now - self.seen_since > 0.6:
                self.state, self.t0, self.tick, self.msg = "hitung", now, -1, None
        elif self.state == "hitung":
            k = int((now - self.t0) / self.KETUK)
            if k != self.tick and k < 3:
                self.tick = k
                self.sfx("hitung")
            if now - self.t0 >= 3 * self.KETUK:
                self.state, self.t0, self.votes = "baca", now, []
        elif self.state == "baca":
            if self.live:
                self.votes.append(self.live)
            if now - self.t0 >= 0.4:
                if not self.votes:
                    self.state, self.seen_since = "tunggu", None
                    self.msg = (now, "Tangan tidak terbaca, coba lagi")
                    return
                self.you_pick = Counter(self.votes).most_common(1)[0][0]
                self.cpu_pick = random.choice(PILIHAN)
                if self.you_pick == self.cpu_pick:
                    self.result = "SERI"
                    self.sfx("seri")
                elif MENGALAHKAN[self.you_pick] == self.cpu_pick:
                    self.result, self.you = "MENANG!", self.you + 1
                    self.sfx("menang")
                else:
                    self.result, self.cpu = "KALAH", self.cpu + 1
                    self.sfx("kalah")
                self.state, self.t0 = "hasil", now
        elif self.state == "hasil" and now - self.t0 > 2.2:
            if self.you >= 3 or self.cpu >= 3:
                self.state, self.t0 = "selesai", now
                if self.you >= 3:
                    self.scores.submit("suit_juara", self.scores.best("suit_juara") + 1)
                self.sfx("menang" if self.you >= 3 else "kalah")
            else:
                self.round += 1
                self.state, self.seen_since = "tunggu", None

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        y = self.top + int(46 * s)
        text_center(img, f"KAMU {self.you}  -  {self.cpu} KOMPUTER", w / 2, y, 1.1 * s, (255, 255, 255), 3)
        text_center(img, f"RONDE {self.round}  |  pertama menang 3", w / 2, y + 30 * s, 0.6 * s, (210, 210, 210), 1)

        size = 0.28 * h
        left, right, cy = (0.25 * w, 0.5 * h), (0.75 * w, 0.5 * h), 0.5 * h
        for (cx, _), title in ((left, "KAMU"), (right, "KOMPUTER")):
            blend_rect(img, cx - size * 0.75, cy - size * 0.75, cx + size * 0.75, cy + size * 0.85, (25, 25, 25), 0.5)
            text_center(img, title, cx, cy - size * 0.55, 0.8 * s, (255, 255, 255), 2)

        if self.state in ("hasil", "selesai"):
            draw_rps_icon(img, self.you_pick, left, size)
            draw_rps_icon(img, self.cpu_pick, right, size)
            text_center(img, self.you_pick, left[0], cy + size * 0.72, 0.8 * s, (0, 255, 255), 2)
            text_center(img, self.cpu_pick, right[0], cy + size * 0.72, 0.8 * s, (0, 255, 255), 2)
        else:
            shake = math.sin((now - self.t0) / self.KETUK * 2 * math.pi) * size * 0.15 if self.state == "hitung" else 0
            draw_rps_icon(img, self.live or "?", left, size * 0.8, shake)
            draw_rps_icon(img, "BATU" if self.state == "hitung" else "?", right, size * 0.8, shake)
            text_center(img, f"terbaca: {self.live or '-'}", left[0], cy + size * 0.72, 0.6 * s, (220, 220, 220), 1)

        if self.state == "tunggu":
            text_center(img, "Angkat tanganmu ke kamera...", w / 2, h * 0.86, 0.9 * s, (255, 255, 255), 2)
            if self.msg and now - self.msg[0] < 2.5:
                text_center(img, self.msg[1], w / 2, h * 0.92, 0.7 * s, (60, 200, 255), 2)
        elif self.state == "hitung":
            k = min(2, int((now - self.t0) / self.KETUK))
            text_center(img, ["BATU...", "GUNTING...", "KERTAS!"][k], w / 2, h * 0.5 + 20 * s, 1.6 * s, (0, 255, 255), 4)
        elif self.state == "hasil":
            color = {"MENANG!": (80, 230, 80), "KALAH": (60, 60, 255), "SERI": (0, 220, 255)}[self.result]
            text_center(img, self.result, w / 2, h * 0.5 + 20 * s, 1.8 * s, color, 5)
        elif self.state == "selesai":
            dim(img, 0.35)
            win = self.you >= 3
            text_center(img, "KAMU JUARA!" if win else "KOMPUTER MENANG", w / 2, h * 0.5 + 20 * s, 1.8 * s,
                        (80, 230, 80) if win else (60, 60, 255), 5)
            text_center(img, f"Total juara: {self.scores.best('suit_juara')}", w / 2, h * 0.62, 0.8 * s, (255, 255, 255), 2)


# ---------------------------------------------------------------------
# GAMBAR DI UDARA
# ---------------------------------------------------------------------

PALET = [("MERAH", (40, 40, 230)), ("ORANYE", (0, 140, 255)), ("KUNING", (0, 230, 255)), ("HIJAU", (60, 200, 60)),
         ("BIRU", (230, 120, 30)), ("UNGU", (200, 60, 160)), ("PUTIH", (255, 255, 255)), ("HITAM", (20, 20, 20))]
ALAT = ["HAPUS", "UKURAN", "BERSIH"]  # penghapus, ganti ukuran kuas, bersihkan semua
UKURAN = [4, 8, 16, 28]


class Gambar(Game):
    NAME = "GAMBAR"
    HELP = ["GAMBAR: hanya telunjuk tegak = menggambar | telunjuk + jari tengah = berhenti/pindah",
            "Sentuh kotak di kiri untuk ganti warna/alat | telapak terbuka ditahan 1,5 detik = hapus semua"]

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.canvas = self.mask = None
        self.color, self.size, self.eraser = 0, 1, False
        self.ptr = self.prev = None
        self.prev_t = 0.0
        self.pen = False
        self.hovering = False
        self.palm_since = None
        self.palm_done = False
        self.touched = None

    def items(self):
        return [f"WARNA:{i}" for i in range(len(PALET))] + ALAT

    def buttons(self, w, h):
        s = ui_scale(w)
        size, gap = int(44 * s), int(8 * s)
        avail = h - self.top - int(30 * s)
        k = min(1.0, avail / (len(self.items()) * (size + gap)))
        size, gap = int(size * k), int(gap * k)
        x0, y0 = int(12 * s), self.top + int(14 * s)
        return [(lab, (x0, y0 + i * (size + gap), x0 + size, y0 + i * (size + gap) + size))
                for i, lab in enumerate(self.items())]

    def click(self, label, now):
        if label.startswith("WARNA:"):
            self.color, self.eraser = int(label.split(":")[1]), False
        elif label == "HAPUS":
            self.eraser = not self.eraser
        elif label == "UKURAN":
            self.size = (self.size + 1) % len(UKURAN)
        elif label == "BERSIH":
            self.clear()
        self.sfx("pilih")

    def clear(self):
        if self.mask is not None:
            self.mask[:] = 0
        self.sfx("hapus")

    def thickness(self, w):
        return max(2, int(UKURAN[self.size] * ui_scale(w)))

    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        if self.canvas is None or self.canvas.shape[:2] != (h, w):
            self.canvas = np.zeros((h, w, 3), np.uint8)
            self.mask = np.zeros((h, w), np.uint8)
        # Tangan pengendali: utamakan tangan kanan, kalau tidak ada pakai tangan pertama
        hand = None
        for p, lab in zip(hands, labels):
            if lab == "Right":
                hand = p
        if hand is None and hands:
            hand = hands[0]
        self.pen = self.hovering = False
        if hand is None:
            self.ptr = self.prev = None
            self.palm_since = None
            self.palm_done = False
            return
        up = jari.fingers_up(hand)
        tip = hand[8]
        if self.ptr is not None and dist(self.ptr, tip) < 0.15 * w:
            self.ptr = (self.ptr[0] * 0.5 + tip[0] * 0.5, self.ptr[1] * 0.5 + tip[1] * 0.5)  # redam getaran
        else:
            self.ptr = tip

        # Telapak terbuka ditahan = hapus semua
        if sum(up[1:]) == 4:
            if self.palm_since is None:
                self.palm_since = now
            elif now - self.palm_since > 1.5 and not self.palm_done:
                self.clear()
                self.palm_done = True
            self.prev = None
            return
        self.palm_since, self.palm_done = None, False

        # Sentuh palet: pilih warna / alat
        over = None
        for lab, (x0, y0, x1, y1) in self.buttons(w, h):
            if x0 <= self.ptr[0] <= x1 and y0 <= self.ptr[1] <= y1:
                over = lab
        if over != self.touched and over is not None and up[1]:
            self.click(over, now)
        self.touched = over
        if over is not None:
            self.prev = None
            return

        self.pen = up[1] and not up[2] and not up[3] and not up[4]
        self.hovering = up[1] and up[2]
        if not self.pen:
            self.prev = None
            return
        pt = (int(self.ptr[0]), int(self.ptr[1]))
        th = self.thickness(w) * (3 if self.eraser else 1)
        start = pt
        if self.prev is not None and now - self.prev_t < 0.15 and dist(self.prev, pt) < 0.25 * w:
            start = self.prev
        if self.eraser:
            cv2.line(self.mask, start, pt, 0, th, cv2.LINE_AA)
        else:
            cv2.line(self.canvas, start, pt, PALET[self.color][1], th, cv2.LINE_AA)
            cv2.line(self.mask, start, pt, 255, th, cv2.LINE_AA)
        self.prev, self.prev_t = pt, now

    def draw(self, img, now):
        if self.mask is None or self.mask.shape != img.shape[:2]:
            return
        a = (self.mask.astype(np.float32) / 255)[..., None]
        img[:] = (img * (1 - a) + self.canvas * a).astype(np.uint8)

    def draw_ui(self, img, now, hover=None):
        s = ui_scale(img.shape[1])
        for lab, (x0, y0, x1, y1) in self.buttons(img.shape[1], img.shape[0]):
            selected = False
            if lab.startswith("WARNA:"):
                i = int(lab.split(":")[1])
                cv2.rectangle(img, (x0, y0), (x1, y1), PALET[i][1], -1)
                selected = i == self.color and not self.eraser
            else:
                blend_rect(img, x0, y0, x1, y1, (45, 45, 45), 0.8)
                cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
                if lab == "HAPUS":
                    cv2.rectangle(img, (cx - (x1 - x0) // 4, cy - (y1 - y0) // 6), (cx + (x1 - x0) // 4, cy + (y1 - y0) // 6),
                                  (200, 180, 255), -1)
                    selected = self.eraser
                elif lab == "UKURAN":
                    cv2.circle(img, (cx, cy), max(2, self.thickness(img.shape[1]) // 2), (255, 255, 255), -1, cv2.LINE_AA)
                elif lab == "BERSIH":
                    cv2.line(img, (x0 + 8, y0 + 8), (x1 - 8, y1 - 8), (60, 60, 255), 3)
                    cv2.line(img, (x0 + 8, y1 - 8), (x1 - 8, y0 + 8), (60, 60, 255), 3)
            cv2.rectangle(img, (x0, y0), (x1, y1), (255, 255, 255) if selected or lab == hover else (30, 30, 30),
                          4 if selected else 1)
        if self.ptr is not None:
            r = max(4, (self.thickness(img.shape[1]) * (3 if self.eraser else 1)) // 2)
            pt = (int(self.ptr[0]), int(self.ptr[1]))
            color = (255, 255, 255) if self.eraser else PALET[self.color][1]
            if self.pen:
                cv2.circle(img, pt, r, color, -1, cv2.LINE_AA)
            cv2.circle(img, pt, r + 4, (255, 255, 255) if self.hovering else color, 2, cv2.LINE_AA)
        if self.palm_since is not None and self.ptr is not None and not self.palm_done:
            progress_ring(img, (self.ptr[0], self.ptr[1] - 40 * s), 26 * s,
                          min(1.0, (now - self.palm_since) / 1.5), (60, 60, 255))


# ---------------------------------------------------------------------
# MAKAN: buka mulut untuk menangkap makanan yang jatuh
# ---------------------------------------------------------------------

MAKANAN = {"DONAT": 1, "KUE": 1, "BURGER": 1, "PERMEN": 1, "APEL": 1, "JERUK": 1, "BINTANG": 3}  # nama: poin
JEBAKAN = {"CABAI": "PEDAS!", "TULANG": "KRAK!"}  # termakan = nyawa berkurang
MULUT_BUKA = 0.32  # jarak bibir atas-bawah dibanding lebar mulut; di atas ini = mulut terbuka


def make_food(kind):
    if kind in BUAH:
        return make_fruit(kind)
    s = np.zeros((SPR, SPR, 4), np.uint8)
    A = (255,)
    rng = random.Random(kind)
    if kind == "DONAT":
        cv2.circle(s, (SC, SC), SR_ - 2, (60, 130, 210) + A, -1, cv2.LINE_AA)
        pts = np.array([(SC + (SR_ - 12 + 4 * math.sin(a * 9)) * math.cos(a), SC + (SR_ - 12 + 4 * math.sin(a * 9))
                         * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 90)], np.int32)
        cv2.fillPoly(s, [pts], (190, 120, 255) + A, cv2.LINE_AA)
        for _ in range(26):
            a, r = rng.uniform(0, 6.3), rng.uniform(26, SR_ - 18)
            x, y = SC + r * math.cos(a), SC + r * math.sin(a)
            b = rng.uniform(0, 3.1)
            cv2.line(s, (int(x), int(y)), (int(x + 7 * math.cos(b)), int(y + 7 * math.sin(b))),
                     rng.choice([(255, 255, 255), (0, 230, 255), (255, 200, 80), (80, 220, 80)]) + A, 3, cv2.LINE_AA)
        cv2.circle(s, (SC, SC), 22, (60, 130, 210) + A, -1, cv2.LINE_AA)
        cv2.circle(s, (SC, SC), 15, (0, 0, 0, 0), -1, cv2.LINE_AA)
    elif kind == "KUE":
        cup = np.array([(SC - 42, SC + 4), (SC + 42, SC + 4), (SC + 30, SC + 62), (SC - 30, SC + 62)], np.int32)
        cv2.fillPoly(s, [cup], (80, 170, 235) + A, cv2.LINE_AA)
        for dx in range(-30, 40, 12):
            cv2.line(s, (SC + dx, SC + 8), (SC + int(dx * 0.75), SC + 60), (50, 120, 190) + A, 3, cv2.LINE_AA)
        for (cy, ax, ay) in ((SC - 2, 50, 24), (SC - 22, 40, 20), (SC - 40, 26, 15)):
            cv2.ellipse(s, (SC, cy), (ax, ay), 0, 0, 360, (225, 195, 255) + A, -1, cv2.LINE_AA)
            cv2.ellipse(s, (SC, cy), (ax, ay), 0, 20, 160, (190, 150, 240) + A, 3, cv2.LINE_AA)
        cv2.line(s, (SC, SC - 62), (SC + 8, SC - 76), (40, 90, 60) + A, 3, cv2.LINE_AA)
        cv2.circle(s, (SC, SC - 58), 11, (40, 40, 220) + A, -1, cv2.LINE_AA)
        cv2.circle(s, (SC - 4, SC - 62), 3, (200, 200, 255) + A, -1, cv2.LINE_AA)
    elif kind == "BURGER":
        cv2.ellipse(s, (SC, SC + 40), (54, 16), 0, 0, 360, (60, 150, 225) + A, -1, cv2.LINE_AA)
        cv2.ellipse(s, (SC, SC + 22), (58, 15), 0, 0, 360, (35, 55, 95) + A, -1, cv2.LINE_AA)
        cheese = np.array([(SC - 58, SC + 6), (SC + 58, SC + 6), (SC + 40, SC + 22), (SC + 20, SC + 12),
                           (SC - 10, SC + 24), (SC - 40, SC + 12)], np.int32)
        cv2.fillPoly(s, [cheese], (0, 200, 255) + A, cv2.LINE_AA)
        lettuce = np.array([(SC - 60 + i * 6, SC + 2 + int(5 * math.sin(i * 1.3))) for i in range(21)], np.int32)
        cv2.polylines(s, [lettuce], False, (60, 190, 70) + A, 9, cv2.LINE_AA)
        cv2.ellipse(s, (SC, SC - 2), (56, 50), 0, 180, 360, (60, 150, 225) + A, -1, cv2.LINE_AA)
        cv2.ellipse(s, (SC - 20, SC - 30), (16, 9), -30, 0, 360, (130, 200, 245) + A, -1, cv2.LINE_AA)
        for _ in range(9):
            a = rng.uniform(math.pi * 1.15, math.pi * 1.85)
            r = rng.uniform(14, 40)
            cv2.ellipse(s, (int(SC + r * math.cos(a)), int(SC - 4 + r * math.sin(a))), (4, 2), rng.uniform(0, 180),
                        0, 360, (235, 245, 250) + A, -1, cv2.LINE_AA)
    elif kind == "PERMEN":
        cv2.line(s, (SC, SC + 10), (SC + 4, SC + 76), (235, 235, 235) + A, 7, cv2.LINE_AA)
        cv2.circle(s, (SC, SC - 6), 46, (180, 90, 255) + A, -1, cv2.LINE_AA)
        spiral = np.array([(SC + r * math.cos(a), SC - 6 + r * math.sin(a))
                           for a, r in zip(np.linspace(0, 6 * math.pi, 120), np.linspace(0, 42, 120))], np.int32)
        cv2.polylines(s, [spiral], False, (255, 255, 255) + A, 7, cv2.LINE_AA)
        cv2.circle(s, (SC, SC - 6), 46, (130, 50, 200) + A, 3, cv2.LINE_AA)
    elif kind == "BINTANG":
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            r = SR_ if i % 2 == 0 else SR_ * 0.45
            pts.append((SC + r * math.cos(a), SC + r * math.sin(a)))
        pts = np.array(pts, np.int32)
        cv2.fillPoly(s, [pts], (0, 210, 255) + A, cv2.LINE_AA)
        cv2.polylines(s, [pts], True, (0, 140, 210) + A, 4, cv2.LINE_AA)
        cv2.ellipse(s, (SC - 12, SC - 14), (10, 6), -40, 0, 360, (190, 250, 255) + A, -1, cv2.LINE_AA)
    elif kind == "CABAI":
        p0, c, p1 = np.array([SC - 40, SC - 34.0]), np.array([SC + 40, SC - 30.0]), np.array([SC + 36, SC + 60.0])
        for t in np.linspace(0, 1, 40):
            q = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * c + t * t * p1
            cv2.circle(s, (int(q[0]), int(q[1])), int(17 * (1 - t) + 3), (30, 30, 210) + A, -1, cv2.LINE_AA)
        cv2.ellipse(s, (SC - 18, SC - 30), (14, 5), 10, 0, 360, (130, 130, 255) + A, -1, cv2.LINE_AA)
        cv2.ellipse(s, (SC - 46, SC - 38), (10, 14), 30, 0, 360, (50, 150, 60) + A, -1, cv2.LINE_AA)
        cv2.line(s, (SC - 50, SC - 44), (SC - 66, SC - 62), (50, 150, 60) + A, 6, cv2.LINE_AA)
    elif kind == "TULANG":
        bone = (225, 235, 240)
        cv2.rectangle(s, (SC - 42, SC - 11), (SC + 42, SC + 11), bone + A, -1)
        for dx in (-44, 44):
            for dy in (-14, 14):
                cv2.circle(s, (SC + dx, SC + dy), 17, bone + A, -1, cv2.LINE_AA)
        cv2.line(s, (SC - 30, SC + 6), (SC + 30, SC + 6), (170, 185, 195) + A, 3, cv2.LINE_AA)
    return s


def mouth_info(f):
    """(tengah mulut, lebar mulut, rasio buka) dari titik-titik wajah MediaPipe."""
    up, lo, left, right = f[13], f[14], f[61], f[291]
    width = max(1.0, dist(left, right))
    return ((up[0] + lo[0]) / 2, (up[1] + lo[1]) / 2), width, dist(up, lo) / width


class Makan(Game):
    NAME = "MAKAN"
    NEEDS_FACE = True
    HELP = ["MAKAN: buka mulut lebar-lebar saat makanan sampai di mulutmu | BINTANG emas = +3",
            "Jangan makan CABAI atau TULANG (nyawa berkurang) | makanan yang lewat tidak apa-apa"]

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.sprites = {k: make_food(k) for k in list(MAKANAN) + list(JEBAKAN)}
        self.reset(0.0)

    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state, self.t0, self.start = "siap", now, now
        self.score, self.lives = 0, 3
        self.items, self.eating, self.particles, self.popups = [], [], [], []
        self.mouths = []
        self.next_spawn = now + 2.5
        self.flash_until = 0.0
        self.new_best = False

    def buttons(self, w, h):
        return self.center_buttons(["MAIN LAGI"], w, h) if self.state == "selesai" else []

    def click(self, label, now):
        if label == "MAIN LAGI":
            self.reset(now)

    def _spawn(self, now):
        el = now - self.start
        r = 0.06 * self.h
        roll = random.random()
        if roll < min(0.35, 0.15 + el / 200):
            kind = random.choice(list(JEBAKAN))
        elif roll > 0.94:
            kind = "BINTANG"
        else:
            kind = random.choice([k for k in MAKANAN if k != "BINTANG"])
        self.items.append({"kind": kind, "x": random.uniform(0.12, 0.88) * self.w, "y": -r, "r": r,
                           "vy": self.h * min(0.6, 0.25 + el / 120) * random.uniform(0.85, 1.15),
                           "phase": random.uniform(0, 6.3), "angle": random.uniform(-0.4, 0.4),
                           "spin": random.uniform(-1.5, 1.5)})
        self.next_spawn = now + max(0.45, 1.2 - el / 80) * random.uniform(0.8, 1.2)

    def _eat(self, it, mouth, now):
        self.eating.append((it, mouth, now))
        x, y = it["x"], it["y"]
        if it["kind"] in JEBAKAN:
            self.lives -= 1
            self.flash_until = now + 0.4
            self.popups.append((JEBAKAN[it["kind"]], x, y, now, (60, 60, 255)))
            self.sfx("pedas")
            if self.lives <= 0:
                self.state, self.t0 = "selesai", now
                self.new_best = self.scores.submit("makan", self.score)
                self.sfx("kalah")
            return
        pts = MAKANAN[it["kind"]]
        self.score += pts
        self.popups.append((f"+{pts} NYAM!" if pts == 1 else f"+{pts} MANTAP!", x, y, now,
                            (0, 230, 255) if pts > 1 else (80, 230, 80)))
        self.sfx("combo" if pts > 1 else "makan")
        for _ in range(10):  # remah-remah
            a, sp = random.uniform(0, 6.3), random.uniform(0.05, 0.25) * self.h
            self.particles.append([mouth[0], mouth[1], math.cos(a) * sp, math.sin(a) * sp - 0.1 * self.h,
                                   random.choice([(60, 130, 210), (190, 120, 255), (0, 210, 255), (230, 230, 230)]),
                                   random.randint(2, 5), now])

    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        dt = min(max(dt, 0.0), 0.05)
        self.mouths = [mouth_info(f) for f in self.faces]
        if self.state == "siap" and now - self.t0 > 2.5:
            self.state, self.start, self.next_spawn = "main", now, now
        if self.state == "main" and now >= self.next_spawn:
            self._spawn(now)

        keep = []
        for it in self.items:
            it["y"] += it["vy"] * dt
            it["x"] += math.sin(now * 2 + it["phase"]) * 0.03 * w * dt
            it["angle"] += it["spin"] * dt
            eaten = False
            if self.state == "main":
                for c, mw, ratio in self.mouths:
                    if ratio > MULUT_BUKA and dist((it["x"], it["y"]), c) < 0.6 * it["r"] + 0.6 * mw:
                        self._eat(it, c, now)
                        eaten = True
                        break
            if not eaten and it["y"] - it["r"] < h:
                keep.append(it)
        self.items = keep
        self.eating = [e for e in self.eating if now - e[2] < 0.2]
        for pt in self.particles:
            pt[3] += 0.8 * h * dt
            pt[0] += pt[2] * dt
            pt[1] += pt[3] * dt
        self.particles = [pt for pt in self.particles if now - pt[6] < 0.7]
        self.popups = [pp for pp in self.popups if now - pp[3] < 1.0]

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        for c, mw, ratio in self.mouths:  # penanda mulut: hijau = terbuka (siap makan)
            opened = ratio > MULUT_BUKA
            cv2.ellipse(img, (int(c[0]), int(c[1])), (int(0.75 * mw), int(0.55 * mw)), 0, 0, 360,
                        (80, 255, 80) if opened else (230, 230, 230), 3 if opened else 1, cv2.LINE_AA)
        for it in self.items:
            blend_rgba(img, self.sprites[it["kind"]], affine(it["r"] / SR_, it["angle"], (SC, SC), (it["x"], it["y"])))
        for it, mouth, t0 in self.eating:  # makanan mengecil masuk ke mulut
            k = min(1.0, (now - t0) / 0.2)
            x = it["x"] + (mouth[0] - it["x"]) * k
            y = it["y"] + (mouth[1] - it["y"]) * k
            sc = it["r"] / SR_ * (1 - k)
            if sc > 0.02:
                blend_rgba(img, self.sprites[it["kind"]], affine(sc, it["angle"], (SC, SC), (x, y)))
        for x, y, vx, vy, color, size, t0 in self.particles:
            cv2.circle(img, (int(x), int(y)), max(1, int(size * (1 - (now - t0) / 0.7))), color, -1, cv2.LINE_AA)
        for msg, x, y, t0, color in self.popups:
            text_center(img, msg, x, y - 50 * (now - t0) * s, 0.9 * s, color, 2)

        draw_score_lives(img, self.top, self.score, self.lives, s)
        if now < self.flash_until:  # kilat merah saat makan jebakan
            k = (self.flash_until - now) / 0.4
            cv2.addWeighted(img, 1 - 0.45 * k, np.full_like(img, (40, 40, 255)), 0.45 * k, 0, dst=img)

        if not self.face_ok:
            text_center(img, "Model wajah (face_landmarker.task) tidak ada - jalankan ./retrolens.sh on",
                        w / 2, h * 0.5, 0.7 * s, (60, 60, 255), 2)
        elif not self.mouths and self.state != "selesai":
            text_center(img, "WAJAH TIDAK TERLIHAT - hadap ke kamera", w / 2, h * 0.5, 0.9 * s, (0, 200, 255), 2)
        if self.state == "siap":
            text_center(img, "BUKA MULUTMU!" if now - self.t0 < 1.8 else "MULAI!", w / 2, h * 0.38,
                        2.0 * s, (0, 255, 255), 5)
        elif self.state == "selesai":
            draw_game_over(img, "KEPEDASAN! PERMAINAN SELESAI", self.score, self.scores.best("makan"), self.new_best, s)


# ---------------------------------------------------------------------
# PISTOL JARI: tembak botol & kaleng di pagar, hentakkan tangan ke atas untuk menembak
# ---------------------------------------------------------------------

PISTOL_WAKTU = 60        # detik per permainan
PISTOL_HENTAKAN = 1.1    # kecepatan ujung telunjuk naik (x tinggi layar per detik) yang dihitung sebagai tembakan
WARNA_BOTOL = [(60, 150, 50), (40, 90, 150), (190, 130, 50), (90, 160, 90)]
BOTOL_TINGGI = 136       # tinggi botol di sprite (dasar botol di SC + 68)


def make_bottle(color):
    s = np.zeros((SPR, SPR, 4), np.uint8)
    c = tuple(color) + (225,)
    bottom = SC + 68
    cv2.rectangle(s, (SC - 22, SC - 10), (SC + 22, bottom - 8), c, -1)
    cv2.ellipse(s, (SC, bottom - 8), (22, 8), 0, 0, 180, c, -1, cv2.LINE_AA)
    cv2.ellipse(s, (SC, SC - 10), (22, 18), 0, 180, 360, c, -1, cv2.LINE_AA)
    cv2.rectangle(s, (SC - 8, SC - 62), (SC + 8, SC - 22), c, -1)
    cv2.rectangle(s, (SC - 10, SC - 68), (SC + 10, SC - 60), _lighter(color, 0.3) + (255,), -1)
    if color != (0, 200, 255):
        cv2.rectangle(s, (SC - 22, SC + 10), (SC + 22, SC + 38), (200, 235, 245, 255), -1)
        cv2.line(s, (SC - 14, SC + 24), (SC + 14, SC + 24), tuple(color) + (255,), 3)
    cv2.line(s, (SC - 13, SC - 4), (SC - 13, bottom - 14), (255, 255, 255, 150), 4, cv2.LINE_AA)
    return s


def make_can():
    s = np.zeros((SPR, SPR, 4), np.uint8)
    cv2.rectangle(s, (SC - 28, SC - 40), (SC + 28, SC + 40), (40, 40, 200, 255), -1)
    wave = np.array([(SC - 28 + i * 4, SC + int(8 * math.sin(i * 0.6))) for i in range(15)], np.int32)
    cv2.polylines(s, [wave], False, (240, 240, 240, 255), 6, cv2.LINE_AA)
    for y in (SC - 40, SC + 40):
        cv2.ellipse(s, (SC, y), (28, 8), 0, 0, 360, (190, 190, 190, 255), -1, cv2.LINE_AA)
    cv2.ellipse(s, (SC, SC - 40), (20, 5), 0, 0, 360, (140, 140, 140, 255), 2, cv2.LINE_AA)
    cv2.line(s, (SC - 18, SC - 30), (SC - 18, SC + 32), (140, 140, 255, 200), 5, cv2.LINE_AA)
    return s


class Pistol(Game):
    NAME = "PISTOL"
    HELP = ["PISTOL JARI: telunjuk lurus, jari lain ditekuk = pistol | HENTAKKAN tangan ke atas = DOR!",
            "Botol = +1, botol emas = +5, kaleng di udara = +2 (tembak lagi sebelum jatuh = makin besar)"]

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.bottles = {c: make_bottle(c) for c in WARNA_BOTOL + [(0, 200, 255)]}
        self.can = make_can()
        self.reset(0.0)

    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state, self.t0, self.start = "siap", now, now
        self.score, self.shots, self.hits = 0, 0, 0
        self.slots = [{"color": random.choice(WARNA_BOTOL), "gold": False, "alive": True, "respawn": 0.0,
                       "until": 0.0} for _ in range(6)]
        self.cans, self.particles, self.popups, self.flashes = [], [], [], []
        self.guns = {}
        self.next_can = now + 4.0
        self.new_best = False

    def buttons(self, w, h):
        return self.center_buttons(["MAIN LAGI"], w, h) if self.state == "selesai" else []

    def click(self, label, now):
        if label == "MAIN LAGI":
            self.reset(now)

    # --- tata letak ---
    def fence_y(self):
        return 0.66 * self.h

    def slot_x(self, i):
        x0, x1 = 0.12 * self.w, 0.88 * self.w
        return x0 + (i + 0.5) * (x1 - x0) / len(self.slots)

    def bottle_scale(self):
        return 0.15 * self.h / BOTOL_TINGGI

    def bottle_rect(self, i):
        sc = self.bottle_scale()
        x, base = self.slot_x(i), self.fence_y()
        return x - 26 * sc, base - BOTOL_TINGGI * sc, x + 26 * sc, base

    # --- tembakan ---
    def _fire(self, tip, aim, now):
        self.shots += 1
        self.sfx("tembak")
        self.flashes.append((tip, aim, now))
        for can in reversed(self.cans):  # kaleng di depan pagar, dicek duluan
            if dist(aim, (can["x"], can["y"])) < can["r"] * 1.4:
                pts = 2 + can["hits"]
                can["hits"] += 1
                can["vy"] = -0.85 * self.h
                can["vx"] = random.uniform(-0.25, 0.25) * self.w
                can["spin"] = random.choice((-1, 1)) * random.uniform(6, 10)
                self._hit(aim, pts, "KALENG!" if pts == 2 else "JUGGLE!", (200, 200, 255), now)
                self.sfx("kaleng")
                return
        margin = 0.02 * self.h
        for i, sl in enumerate(self.slots):
            x0, y0, x1, y1 = self.bottle_rect(i)
            if sl["alive"] and x0 - margin <= aim[0] <= x1 + margin and y0 - margin <= aim[1] <= y1 + margin:
                sl["alive"] = False
                sl["respawn"] = now + random.uniform(1.2, 2.5)
                color = (0, 200, 255) if sl["gold"] else sl["color"]
                for _ in range(16):  # pecahan kaca
                    a, sp = random.uniform(0, 6.3), random.uniform(0.15, 0.6) * self.h
                    self.particles.append([aim[0], aim[1], math.cos(a) * sp, math.sin(a) * sp - 0.3 * self.h,
                                           _lighter(color, random.uniform(0, 0.5)), random.randint(3, 8), now])
                self._hit(aim, 5 if sl["gold"] else 1, "EMAS!" if sl["gold"] else "PRANG!", color, now)
                self.sfx("pecah")
                return
        for _ in range(6):  # meleset: debu
            a, sp = random.uniform(0, 6.3), random.uniform(0.03, 0.1) * self.h
            self.particles.append([aim[0], aim[1], math.cos(a) * sp, math.sin(a) * sp, (150, 170, 190), 4, now])

    def _hit(self, at, pts, msg, color, now):
        self.hits += 1
        self.score += pts
        self.popups.append((f"+{pts} {msg}", at[0], at[1] - 0.05 * self.h, now, _lighter(color, 0.4)))

    def _track_guns(self, hands, labels, now, w, h):
        keys = labels if len(set(labels)) == len(labels) and all(labels) else [str(i) for i in range(len(hands))]
        for p, key in zip(hands, keys):
            g = self.guns.setdefault(key, {"aim": None, "hist": [], "armed": True, "last_fire": 0.0, "pose_t": -9.0})
            up = jari.fingers_up(p)
            pose = up[1] and not up[2] and not up[3] and not up[4]
            hs = max(1.0, dist(p[0], p[9]))
            dx, dy = p[8][0] - p[5][0], p[8][1] - p[5][1]
            L = math.hypot(dx, dy) or 1.0
            raw = (p[8][0] + dx / L * 0.9 * hs, p[8][1] + dy / L * 0.9 * hs)  # bidikan sedikit di depan telunjuk
            if pose:
                a = g["aim"]
                g["aim"] = raw if a is None else (a[0] * 0.5 + raw[0] * 0.5, a[1] * 0.5 + raw[1] * 0.5)
                g["pose_t"] = now
            g["tip"] = p[8]
            hist = g["hist"]
            hist.append((now, p[8][1], g["aim"]))
            while hist and now - hist[0][0] > 0.4:
                hist.pop(0)
            # Kecepatan naik ujung telunjuk selama ~0,1 detik terakhir
            old = next((q for q in hist if now - q[0] <= 0.1), None)
            v = 0.0
            if old is not None and now - old[0] > 0.02:
                v = (p[8][1] - old[1]) / (now - old[0])
            if v > -0.3 * h:
                g["armed"] = True
            if (self.state == "main" and g["armed"] and v < -PISTOL_HENTAKAN * h and now - g["pose_t"] < 0.35
                    and now - g["last_fire"] > 0.3):
                # Pakai bidikan dari SEBELUM hentakan, supaya tembakan tidak ikut terangkat
                before = [q for q in hist if q[0] <= now - 0.12 and q[2] is not None]
                aim = before[-1][2] if before else next((q[2] for q in hist if q[2] is not None), None)
                if aim is not None:
                    self._fire(p[8], aim, now)
                    g["armed"], g["last_fire"] = False, now
        for k in list(self.guns):
            if k not in keys:
                del self.guns[k]

    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        dt = min(max(dt, 0.0), 0.05)
        if self.state == "siap" and now - self.t0 > 3.0:
            self.state, self.start, self.next_can = "main", now, now + 3.0
        if self.state == "main" and now - self.start >= PISTOL_WAKTU:
            self.state, self.t0 = "selesai", now
            self.new_best = self.scores.submit("pistol", self.score)
            self.sfx("menang")
        self._track_guns(hands, labels, now, w, h)

        el = now - self.start
        if self.state == "main":
            for sl in self.slots:
                if not sl["alive"] and now >= sl["respawn"]:
                    sl.update(alive=True, color=random.choice(WARNA_BOTOL), gold=random.random() < 0.1,
                              until=now + 3.0)
                elif sl["alive"] and sl["gold"] and now > sl["until"]:  # botol emas cepat hilang
                    sl.update(alive=False, gold=False, respawn=now + 0.8)
            if now >= self.next_can:
                g = 1.1 * h
                r = 0.045 * h
                x = random.uniform(0.15, 0.85) * w
                peak = random.uniform(0.18, 0.42) * h
                self.cans.append({"x": x, "y": h + r, "r": r, "vx": (w / 2 - x) * random.uniform(0.1, 0.4),
                                  "vy": -math.sqrt(2 * g * (h + r - peak)), "angle": 0.0,
                                  "spin": random.uniform(-4, 4), "hits": 0})
                self.next_can = now + max(1.2, 3.5 - el / 20) * random.uniform(0.8, 1.2)
        for can in self.cans:
            can["vy"] += 1.1 * h * dt
            can["x"] += can["vx"] * dt
            can["y"] += can["vy"] * dt
            can["angle"] += can["spin"] * dt
        self.cans = [c for c in self.cans if c["y"] - c["r"] < h or c["vy"] < 0]
        for pt in self.particles:
            pt[3] += 1.2 * h * dt
            pt[0] += pt[2] * dt
            pt[1] += pt[3] * dt
        self.particles = [pt for pt in self.particles if now - pt[6] < 0.8]
        self.popups = [pp for pp in self.popups if now - pp[3] < 1.0]
        self.flashes = [f for f in self.flashes if now - f[2] < 0.15]

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        fy = self.fence_y()
        # Pagar kayu
        wood, dark = (40, 85, 135), (25, 55, 90)
        for x in np.linspace(0.1 * w, 0.9 * w, 7):
            blend_rect(img, x - 0.012 * w, fy - 0.02 * h, x + 0.012 * w, h, wood, 0.85)
        for y0, y1 in ((fy, fy + 0.035 * h), (fy + 0.12 * h, fy + 0.155 * h)):
            blend_rect(img, 0.08 * w, y0, 0.92 * w, y1, wood, 0.9)
            cv2.line(img, (int(0.08 * w), int(y1)), (int(0.92 * w), int(y1)), dark, max(1, int(2 * s)))
        # Botol (bergoyang sedikit saat baru muncul)
        sc = self.bottle_scale()
        for i, sl in enumerate(self.slots):
            if not sl["alive"]:
                continue
            spr = self.bottles[(0, 200, 255)] if sl["gold"] else self.bottles[sl["color"]]
            wob = 0.15 * math.sin(now * 25) * max(0.0, 1 - (now - (sl["until"] - 3.0)) / 0.4) if sl["until"] else 0.0
            blend_rgba(img, spr, affine(sc, wob, (SC, SC + 68), (self.slot_x(i), fy)))
            if sl["gold"]:
                x0, y0, x1, y1 = self.bottle_rect(i)
                cv2.circle(img, (int((x0 + x1) / 2 + 20 * s * math.cos(now * 6)), int(y0 + 10 * s)),
                           int(4 * s), (200, 255, 255), -1, cv2.LINE_AA)
        for can in self.cans:
            blend_rgba(img, self.can, affine(can["r"] / 40, can["angle"], (SC, SC), (can["x"], can["y"])))
        for x, y, vx, vy, color, size, t0 in self.particles:
            k = 1 - (now - t0) / 0.8
            pts = np.array([(x, y - size * k), (x + size * k, y + size * k * 0.6), (x - size * k, y + size * k * 0.4)],
                           np.int32)
            cv2.fillPoly(img, [pts], color, cv2.LINE_AA)
        # Kilatan tembakan: semburan api di ujung telunjuk + jejak peluru
        for tip, aim, t0 in self.flashes:
            k = 1 - (now - t0) / 0.15
            cv2.line(img, (int(tip[0]), int(tip[1])), (int(aim[0]), int(aim[1])), (120, 230, 255),
                     max(1, int(3 * s * k)), cv2.LINE_AA)
            for a in np.linspace(0, 2 * math.pi, 8, endpoint=False):
                r = (28 if int(a * 10) % 2 else 16) * s * k
                cv2.line(img, (int(tip[0]), int(tip[1])), (int(tip[0] + r * math.cos(a)), int(tip[1] + r * math.sin(a))),
                         (0, 220, 255), max(2, int(5 * s * k)), cv2.LINE_AA)
            cv2.circle(img, (int(aim[0]), int(aim[1])), int(18 * s * (1 - k) + 4), (255, 255, 255), 2, cv2.LINE_AA)
        for msg, x, y, t0, color in self.popups:
            text_center(img, msg, x, y - 50 * (now - t0) * s, 0.9 * s, color, 2)
        # Bidikan tiap tangan
        for g in self.guns.values():
            if g["aim"] is None:
                continue
            ready = now - g["pose_t"] < 0.35
            ax, ay = int(g["aim"][0]), int(g["aim"][1])
            col = (60, 60, 255) if ready else (150, 150, 150)
            r = int(22 * s)
            cv2.circle(img, (ax, ay), r, col, 2, cv2.LINE_AA)
            for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                cv2.line(img, (ax + ddx * r // 2, ay + ddy * r // 2), (ax + ddx * (r + 8), ay + ddy * (r + 8)), col, 2)
            cv2.circle(img, (ax, ay), 3, col, -1)

        # Skor & waktu
        y = self.top + int(46 * s)
        left = max(0.0, PISTOL_WAKTU - (now - self.start)) if self.state == "main" else PISTOL_WAKTU
        text_center(img, f"SKOR {self.score}", w / 2, y, 1.2 * s, (255, 255, 255), 3)
        text(img, f"WAKTU {int(math.ceil(left))}", (w / 2 + 140 * s, y), 0.9 * s,
             (60, 60, 255) if left <= 10 and self.state == "main" else (0, 255, 255), 2)
        if self.state == "siap":
            k = now - self.t0
            text_center(img, "BENTUK PISTOL DENGAN JARIMU" if k < 1.5 else ("SIAP..." if k < 2.4 else "DOR!"),
                        w / 2, h * 0.36, 1.6 * s, (0, 255, 255), 4)
            text_center(img, "bidik dengan telunjuk, lalu hentakkan tangan ke atas", w / 2, h * 0.36 + 44 * s,
                        0.8 * s, (255, 255, 255), 2)
        elif self.state == "selesai":
            acc = int(round(100 * self.hits / self.shots)) if self.shots else 0
            draw_game_over(img, "WAKTU HABIS!", self.score, self.scores.best("pistol"), self.new_best, s,
                           f"KENA {self.hits} / {self.shots} TEMBAKAN  ({acc}%)")


# ---------------------------------------------------------------------
# HITUNG CEPAT: jawab soal dengan menunjukkan jumlah jari (0-10)
# ---------------------------------------------------------------------

HITUNG_TAHAN = 0.8  # detik jumlah jari harus ditahan sampai jawaban dikunci


def make_question(n, avoid=None):
    """Soal ke-n (makin besar makin sulit). Kembalikan (teks, jawaban) dengan jawaban 0-10."""
    while True:
        if n < 4:
            a = random.randint(1, 5)
            b = random.randint(1, min(5, 10 - a))
            q, ans = f"{a} + {b}", a + b
        elif n < 8:
            a = random.randint(3, 10)
            b = random.randint(1, a)
            q, ans = f"{a} - {b}", a - b
        elif n < 12:
            if random.random() < 0.5:
                a = random.randint(2, 8)
                b = random.randint(1, 10 - a)
                q, ans = f"{a} + {b}", a + b
            else:
                a = random.randint(4, 10)
                b = random.randint(1, a)
                q, ans = f"{a} - {b}", a - b
        else:
            a = random.randint(1, 9)
            if random.random() < 0.5:
                b = random.randint(1, 10 - a)
                c = random.randint(0, a + b)
                q, ans = f"{a} + {b} - {c}", a + b - c
            else:
                b = random.randint(0, a)
                c = random.randint(1, 10 - (a - b))
                q, ans = f"{a} - {b} + {c}", a - b + c
        if ans != avoid:  # jawaban berbeda dari soal sebelumnya, supaya jari harus berganti
            return q, ans


class Hitung(Game):
    NAME = "HITUNG"
    HELP = ["HITUNG CEPAT: jawab soal dengan menunjukkan jumlah jari (dua tangan = sampai 10)",
            "Tahan jarimu sampai lingkaran penuh | kepalkan tangan = 0 | salah atau waktu habis = nyawa berkurang"]

    def reset(self, now):
        self.state, self.t0 = "siap", now
        self.score, self.lives, self.n, self.streak, self.correct = 0, 3, 0, 0, 0
        self.q, self.ans = make_question(0)
        self.cand, self.cand_since, self.count = None, now, None
        self.result = None  # (benar?, jawabanmu, poin)
        self.tips = []
        self.new_best = False

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.reset(0.0)

    def enter(self, now):
        self.reset(now)

    def buttons(self, w, h):
        return self.center_buttons(["MAIN LAGI"], w, h) if self.state == "selesai" else []

    def click(self, label, now):
        if label == "MAIN LAGI":
            self.reset(now)

    def time_limit(self):
        return max(4.0, 10.0 - 0.4 * self.n)

    def _next(self, now):
        self.n += 1
        self.q, self.ans = make_question(self.n, self.ans)
        self.state, self.t0 = "soal", now
        self.cand, self.cand_since = None, now

    def _judge(self, answer, now):
        left = max(0.0, self.time_limit() - (now - self.t0))
        if answer == self.ans:
            self.streak += 1
            self.correct += 1
            pts = 10 + int(left) + (5 if self.streak >= 3 else 0)
            self.score += pts
            self.result = (True, answer, pts)
            self.sfx("benar")
        else:
            self.streak = 0
            self.lives -= 1
            self.result = (False, answer, 0)
            self.sfx("salah")
        self.state, self.t0 = "hasil", now

    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self.tips = []
        count = None
        if hands:
            count = 0
            for p in hands[:2]:
                up = jari.fingers_up(p)
                count += sum(up)
                self.tips += [(p[t], u) for t, u in zip(jari.UJUNG, up)]
        self.count = count
        if self.state == "siap" and now - self.t0 > 2.5:
            self.state, self.t0, self.cand_since = "soal", now, now
        elif self.state == "soal":
            if count != self.cand:
                self.cand, self.cand_since = count, now
            if count is not None and now - self.cand_since >= HITUNG_TAHAN:
                self._judge(count, now)
            elif now - self.t0 > self.time_limit():
                self._judge(None, now)
        elif self.state == "hasil" and now - self.t0 > 1.4:
            if self.lives <= 0:
                self.state, self.t0 = "selesai", now
                self.new_best = self.scores.submit("hitung", self.score)
                self.sfx("kalah")
            else:
                self._next(now)

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        for (x, y), up in self.tips:  # titik di ujung jari: hijau = dihitung
            cv2.circle(img, (int(x), int(y)), int(9 * s), (80, 230, 80) if up else (70, 70, 255), -1, cv2.LINE_AA)
        y_score = draw_score_lives(img, self.top, self.score, self.lives, s)
        if self.streak >= 2:
            text(img, f"BERUNTUN x{self.streak}", (w / 2 - 330 * s, y_score), 0.8 * s, (0, 230, 255), 2)

        if self.state == "siap":
            text_center(img, "HITUNG CEPAT!", w / 2, h * 0.36, 2.0 * s, (0, 255, 255), 5)
            text_center(img, "jawab dengan jumlah jari - tahan sampai lingkaran penuh", w / 2, h * 0.36 + 50 * s,
                        0.8 * s, (255, 255, 255), 2)
            return
        if self.state == "selesai":
            draw_game_over(img, "PERMAINAN SELESAI", self.score, self.scores.best("hitung"), self.new_best, s,
                           f"BENAR {self.correct} SOAL")
            return

        # Soal di papan
        qy = int(h * 0.34)
        label = f"{self.q} = ?" if self.state == "soal" else f"{self.q} = {self.ans}"
        tw = cv2.getTextSize(label, FONT, 2.2 * s, 6)[0][0]
        blend_rect(img, w / 2 - tw / 2 - 30 * s, qy - 80 * s, w / 2 + tw / 2 + 30 * s, qy + 30 * s, (30, 30, 30), 0.6)
        text_center(img, label, w / 2, qy, 2.2 * s, (255, 255, 255), 6)

        if self.state == "soal":
            frac = max(0.0, 1 - (now - self.t0) / self.time_limit())
            bw = int(420 * s)
            x0, y0 = int(w / 2 - bw / 2), int(qy + 46 * s)
            cv2.rectangle(img, (x0, y0), (x0 + bw, y0 + int(12 * s)), (60, 60, 60), -1)
            cv2.rectangle(img, (x0, y0), (x0 + int(bw * frac), y0 + int(12 * s)),
                          (80, 230, 80) if frac > 0.5 else ((0, 200, 255) if frac > 0.25 else (60, 60, 255)), -1)
            # Jawaban yang sedang terbaca + lingkaran kunci
            r = int(56 * s)
            c = (int(w - 150 * s), int(qy - 25 * s))  # di kanan atas, supaya tidak menutupi tangan
            blend_circle(img, c, r, (30, 30, 30), 0.6)
            if self.count is None:
                text_center(img, "?", c[0], c[1] + 22 * s, 2.0 * s, (180, 180, 180), 5)
                text_center(img, "angkat tanganmu", c[0], c[1] + r + 34 * s, 0.7 * s, (255, 255, 255), 2)
            else:
                progress_ring(img, c, r, min(1.0, (now - self.cand_since) / HITUNG_TAHAN))
                text_center(img, str(self.count), c[0], c[1] + 22 * s, 2.0 * s, (0, 255, 255), 5)
                text_center(img, "JAWABANMU", c[0], c[1] + r + 34 * s, 0.7 * s, (255, 255, 255), 2)
        elif self.state == "hasil":
            ok, answer, pts = self.result
            if ok:
                msg, color = f"BENAR!  +{pts}", (80, 230, 80)
            elif answer is None:
                msg, color = "WAKTU HABIS!", (60, 60, 255)
            else:
                msg, color = f"SALAH! (kamu: {answer})", (60, 60, 255)
            k = min(1.0, (now - self.t0) / 0.15)
            text_center(img, msg, w / 2, qy + 80 * s, (1.0 + 0.6 * k) * s, color, 4)


GAME_CLASSES = {"POTONG": Potong, "RITME": Ritme, "SUIT": Suit, "GAMBAR": Gambar,
                "MAKAN": Makan, "PISTOL": Pistol, "HITUNG": Hitung}
