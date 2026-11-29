"""Retrolens - permainan TIRU EKSPRESI: tiru wajah emoji secepat dan semirip mungkin.

Mulai: tatap kamera dengan wajah biasa 2 detik (kalibrasi). Lalu 10 ekspresi acak, masing-masing 4 detik.
Mirip >= 75% selama sesaat = BERHASIL (lebih cepat = bonus). Di akhir: kolase foto wajahmu di tiap ekspresi
(tombol SIMPAN menyimpannya ke folder hasil/)."""
import math
import os
import random
import time

import cv2
import numpy as np

from games import HERE, Game, dim, dist, text, text_center, ui_scale

# ===================== PENGATURAN =====================
RONDE = 10
WAKTU = 4.0              # detik per ekspresi
LULUS = 0.75             # kemiripan minimal untuk BERHASIL
# ======================================================

EKSPRESI = ["KAGET", "SENYUM LEBAR", "MULUT O", "MONYONG", "MATA TERPEJAM", "KEDIP SEBELAH", "ALIS NAIK",
            "CEMBERUT", "KEPALA MIRING"]


def metrics(f):
    """Ukuran wajah dari titik-titik MediaPipe (dinormalkan dengan lebar wajah)."""
    fw = max(1.0, dist(f[234], f[454]))
    eye = lambda u, d, a, b: dist(f[u], f[d]) / max(1.0, dist(f[a], f[b]))
    mid_y = (f[13][1] + f[14][1]) / 2
    return dict(
        open=dist(f[13], f[14]) / fw,
        width=dist(f[61], f[291]) / fw,
        smile=(mid_y - (f[61][1] + f[291][1]) / 2) / fw,
        eye_l=eye(159, 145, 33, 133),
        eye_r=eye(386, 374, 362, 263),
        # alis diukur dari sudut mata (bukan kelopak, yang ikut turun saat mata terpejam)
        brow=(((f[33][1] + f[133][1]) / 2 - f[105][1]) + ((f[362][1] + f[263][1]) / 2 - f[334][1])) / 2 / fw,
        roll=math.degrees(math.atan2(f[263][1] - f[33][1], f[263][0] - f[33][0])),
    )


def similarity(kind, m, n):
    """0-1: seberapa mirip ekspresi sekarang (m) dengan target, dibanding wajah netral (n)."""
    c = lambda v: float(np.clip(v, 0, 1))
    opened = c((m["open"] - n["open"]) / 0.12)
    brow = c((m["brow"] - n["brow"]) / 0.035)
    wide = c((m["width"] - n["width"]) / 0.08)
    narrow = c((n["width"] - m["width"]) / 0.07)
    up = c((m["smile"] - n["smile"]) / 0.03)
    down = c((n["smile"] - m["smile"]) / 0.025)
    ne = (n["eye_l"] + n["eye_r"]) / 2
    closed_l = c((n["eye_l"] - m["eye_l"]) / (0.6 * n["eye_l"] + 1e-3))
    closed_r = c((n["eye_r"] - m["eye_r"]) / (0.6 * n["eye_r"] + 1e-3))
    if kind == "KAGET":
        return 0.6 * opened + 0.4 * brow
    if kind == "SENYUM LEBAR":
        return 0.6 * wide + 0.4 * up
    if kind == "MULUT O":
        return min(c((m["open"] - n["open"]) / 0.08), c(narrow * 1.4 + 0.2))
    if kind == "MONYONG":
        return narrow * (1 - 0.6 * opened)
    if kind == "MATA TERPEJAM":
        return min(closed_l, closed_r)
    if kind == "KEDIP SEBELAH":
        open_l = c(m["eye_l"] / (0.75 * ne))
        open_r = c(m["eye_r"] / (0.75 * ne))
        return max(min(closed_l, open_r), min(closed_r, open_l))
    if kind == "ALIS NAIK":
        return brow * (1 - 0.5 * opened)
    if kind == "CEMBERUT":
        return down * (1 - 0.5 * opened)
    if kind == "KEPALA MIRING":
        return c(abs(m["roll"] - n["roll"]) / 20)
    return 0.0


def draw_emoji(img, kind, c, r, now=0.0):
    """Wajah kuning bulat yang menunjukkan ekspresi target."""
    x, y = int(c[0]), int(c[1])
    r = int(r)
    A = cv2.LINE_AA
    tilt = 18 if kind == "KEPALA MIRING" else 0
    rot = lambda dx, dy: (int(x + dx * math.cos(math.radians(tilt)) - dy * math.sin(math.radians(tilt))),
                          int(y + dx * math.sin(math.radians(tilt)) + dy * math.cos(math.radians(tilt))))
    cv2.circle(img, (x, y), r + 3, (20, 90, 160), -1, A)
    cv2.circle(img, (x, y), r, (40, 200, 250), -1, A)
    cv2.ellipse(img, (x - r // 3, y - r // 2), (r // 3, r // 6), -30, 0, 360, (140, 235, 255), -1, A)
    dark, t = (40, 40, 60), max(2, r // 14)
    er = r // 7
    # mata
    for side in (-1, 1):
        ex, ey = rot(side * r * 0.36, -r * 0.15)
        closed = kind == "MATA TERPEJAM" or (kind == "KEDIP SEBELAH" and side == 1)
        if closed:
            cv2.ellipse(img, (ex, ey), (er + 2, er // 2 + 2), tilt, 0, 180, dark, t, A)
        elif kind == "KAGET":
            cv2.circle(img, (ex, ey), int(er * 1.4), (255, 255, 255), -1, A)
            cv2.circle(img, (ex, ey), er // 2 + 1, dark, -1, A)
        else:
            cv2.ellipse(img, (ex, ey), (er * 2 // 3 + 1, er + 2), tilt, 0, 360, dark, -1, A)
        # alis
        lift = r * 0.16 if kind in ("KAGET", "ALIS NAIK") else 0
        sad = r * 0.08 * side if kind == "CEMBERUT" else 0
        b0 = rot(side * r * 0.22, -r * 0.42 - lift - sad)
        b1 = rot(side * r * 0.52, -r * 0.42 - lift + sad)
        cv2.line(img, b0, b1, dark, t, A)
    # mulut
    mx, my = rot(0, r * 0.42)
    if kind == "KAGET":
        cv2.ellipse(img, (mx, my), (int(r * 0.2), int(r * 0.26)), 0, 0, 360, dark, -1, A)
    elif kind == "SENYUM LEBAR":
        cv2.ellipse(img, rot(0, r * 0.22), (int(r * 0.5), int(r * 0.38)), tilt, 0, 180, dark, -1, A)
        cv2.ellipse(img, rot(0, r * 0.22), (int(r * 0.42), int(r * 0.1)), tilt, 0, 180, (255, 255, 255), -1, A)
    elif kind == "MULUT O":
        cv2.ellipse(img, (mx, my), (int(r * 0.13), int(r * 0.18)), 0, 0, 360, dark, t, A)
    elif kind == "MONYONG":
        cv2.ellipse(img, (mx, my), (int(r * 0.14), int(r * 0.1)), 0, 0, 360, (80, 80, 220), -1, A)
        cv2.ellipse(img, (mx, my), (int(r * 0.14), int(r * 0.1)), 0, 0, 360, dark, max(1, t // 2), A)
    elif kind == "CEMBERUT":
        cv2.ellipse(img, rot(0, r * 0.62), (int(r * 0.3), int(r * 0.16)), tilt, 180, 360, dark, t, A)
    else:
        cv2.ellipse(img, rot(0, r * 0.28), (int(r * 0.3), int(r * 0.16)), tilt, 10, 170, dark, t, A)


class Ekspresi(Game):
    NAME = "EKSPRESI"
    NEEDS_FACE = True
    HELP = ["TIRU EKSPRESI: tiru wajah emoji di atas! Mirip 75% = BERHASIL, lebih cepat = bonus",
            "Mulai dengan wajah biasa 2 detik (kalibrasi). Di akhir: kolase fotomu, tombol SIMPAN"]

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.reset(0.0)

    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state, self.t0 = "kalibrasi", now
        self.neutral, self.samples = None, []
        kinds = []
        while len(kinds) < RONDE:
            k = random.choice(EKSPRESI)
            if not kinds or k != kinds[-1]:
                kinds.append(k)
        self.kinds = kinds
        self.round, self.round_t = 0, now
        self.sim, self.best, self.ok_since, self.done_t = 0.0, 0.0, None, None
        self.results = []            # (jenis, skor kemiripan, poin, foto)
        self.photo, self.want_photo = None, False
        self.score, self.new_best = 0, False
        self.face = None
        self.saved_msg = None
        self.collage = None

    def buttons(self, w, h):
        if self.state == "selesai":
            return self.center_buttons(["MAIN LAGI", "SIMPAN"], w, h, 0.86)
        return []

    def click(self, label, now):
        if label == "MAIN LAGI":
            self.reset(now)
        elif label == "SIMPAN" and self.collage is not None:
            folder = os.path.join(HERE, "hasil")
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, time.strftime("ekspresi_%Y%m%d_%H%M%S.jpg"))
            cv2.imwrite(path, self.collage)
            self.saved_msg = (f"Tersimpan: hasil/{os.path.basename(path)}", now)
            self.sfx("foto")

    # ---------- per frame ----------
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self.face = max(self.faces, key=lambda f: dist(f[234], f[454])) if self.faces else None
        m = metrics(self.face) if self.face is not None else None
        if self.state == "kalibrasi":
            if m is None:
                self.t0, self.samples = now, []
                return
            self.samples.append(m)
            if now - self.t0 > 2.0 and len(self.samples) >= 10:
                self.neutral = {k: float(np.median([s[k] for s in self.samples])) for k in m}
                self.state, self.round_t = "main", now
                self.sfx("pilih")
            return
        if self.state != "main":
            return
        kind = self.kinds[self.round]
        if self.done_t is None:
            self.sim = similarity(kind, m, self.neutral) if m is not None else 0.0
            if self.sim > self.best + 0.02:
                self.best = self.sim
                self.want_photo = True
            if self.sim >= LULUS:
                self.ok_since = self.ok_since or now
                if now - self.ok_since > 0.35:
                    self._finish(now, True)
            else:
                self.ok_since = None
            if now - self.round_t > WAKTU:
                self._finish(now, False)
        elif now - self.done_t > 0.9:
            self.round += 1
            if self.round >= RONDE:
                self.state = "selesai"
                self.new_best = self.scores.submit("ekspresi", self.score)
                self.sfx("menang")
                self.collage = self._make_collage()
            else:
                self.round_t, self.best, self.ok_since, self.done_t = now, 0.0, None, None
                self.sim, self.photo = 0.0, None

    def _finish(self, now, ok):
        left = max(0.0, WAKTU - (now - self.round_t))
        pts = int(round(100 * self.best + (50 + 25 * left if ok else 0)))
        self.score += pts
        self.results.append((self.kinds[self.round], self.best, pts, self.photo))
        self.done_t = now
        self.ok = ok
        self.sfx("benar" if ok else "salah")

    def _crop(self, img):
        f = np.array(self.face)
        x0, y0 = f.min(0)
        x1, y1 = f.max(0)
        cx, cy, side = (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) * 1.35
        h, w = img.shape[:2]
        a, b = int(max(0, cx - side / 2)), int(max(0, cy - side / 2))
        c, d = int(min(w, cx + side / 2)), int(min(h, cy + side / 2))
        if c - a < 10 or d - b < 10:
            return None
        return cv2.resize(img[b:d, a:c], (220, 220))

    def _make_collage(self):
        cols, tile, pad = 5, 220, 10
        rows = (len(self.results) + cols - 1) // cols
        W, H = cols * (tile + pad) + pad, rows * (tile + 60 + pad) + pad + 70
        out = np.full((H, W, 3), (40, 30, 30), np.uint8)
        text_center(out, f"TIRU EKSPRESI - SKOR {self.score}", W // 2, 48, 1.1, (0, 255, 255), 3)
        for i, (kind, sim, pts, photo) in enumerate(self.results):
            r, c = divmod(i, cols)
            x, y = pad + c * (tile + pad), 70 + pad + r * (tile + 60 + pad)
            if photo is not None:
                out[y:y + tile, x:x + tile] = photo
            else:
                cv2.rectangle(out, (x, y), (x + tile, y + tile), (70, 70, 70), -1)
            draw_emoji(out, kind, (x + tile - 32, y + 32), 26)
            col = (80, 230, 80) if sim >= LULUS else (80, 80, 255)
            cv2.rectangle(out, (x, y), (x + tile, y + tile), col, 3)
            text_center(out, kind, x + tile // 2, y + tile + 24, 0.55, (255, 255, 255), 2)
            text_center(out, f"{int(sim * 100)}%  +{pts}", x + tile // 2, y + tile + 50, 0.55, col, 2)
        return out

    # ---------- gambar ----------
    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        if self.want_photo and self.face is not None:
            self.photo = self._crop(img)
            self.want_photo = False
        if not self.face_ok:
            dim(img, 0.5)
            text_center(img, "TIRU EKSPRESI butuh face_landmarker.task", w / 2, h * 0.45, 0.9 * s, (0, 255, 255), 2)
            text_center(img, "jalankan ./retrolens.sh on (diunduh otomatis)", w / 2, h * 0.45 + 36 * s, 0.7 * s,
                        (255, 255, 255), 2)
            return
        if self.state == "kalibrasi":
            text_center(img, "TIRU EKSPRESI", w / 2, self.top + 60 * s, 1.4 * s, (0, 255, 255), 4)
            if self.face is None:
                text_center(img, "hadapkan wajahmu ke kamera", w / 2, self.top + 100 * s, 0.9 * s, (255, 255, 255), 2)
            else:
                k = min(1.0, (now - self.t0) / 2.0)
                text_center(img, "wajah biasa dulu ya... (kalibrasi)", w / 2, self.top + 100 * s, 0.9 * s,
                            (255, 255, 255), 2)
                cx, cy = w // 2, int(self.top + 150 * s)
                cv2.ellipse(img, (cx, cy), (int(26 * s), int(26 * s)), -90, 0, 360 * k, (0, 255, 255),
                            max(3, int(5 * s)), cv2.LINE_AA)
                self._face_box(img, (255, 255, 255), s)
            return
        if self.state == "main":
            kind = self.kinds[self.round]
            er = int(70 * s)
            ex, ey = int(w * 0.15), int(self.top + 60 * s + er)  # kolom kiri: tidak menutupi wajah
            pop = 1 + 0.25 * max(0.0, 1 - (now - self.round_t) / 0.2)
            draw_emoji(img, kind, (ex, ey), er * pop, now)
            # cincin waktu
            left = 1 - min(1.0, (now - self.round_t) / WAKTU) if self.done_t is None else 0
            cv2.ellipse(img, (ex, ey), (er + int(12 * s), er + int(12 * s)), -90, 0, 360 * left,
                        (0, 255, 255) if left > 0.3 else (60, 60, 255), max(3, int(6 * s)), cv2.LINE_AA)
            text_center(img, kind, ex, ey + er + 40 * s, 1.0 * s, (255, 255, 255), 3)
            text(img, f"{self.round + 1}/{RONDE}", (20 * s, self.top + 34 * s), 0.9 * s, (255, 255, 255), 2)
            text(img, f"SKOR {self.score}", (130 * s, self.top + 34 * s), 0.8 * s, (0, 255, 255), 2)
            # meteran kemiripan
            bx, by, bw, bh = int(w - 60 * s), int(self.top + 30 * s), int(26 * s), int(220 * s)
            cv2.rectangle(img, (bx, by), (bx + bw, by + bh), (40, 40, 40), -1)
            fill = int(bh * (self.sim if self.done_t is None else self.results[-1][1]))
            col = (80, 230, 80) if self.sim >= LULUS else (0, 200, 255)
            cv2.rectangle(img, (bx, by + bh - fill), (bx + bw, by + bh), col, -1)
            ly = by + bh - int(bh * LULUS)
            cv2.line(img, (bx - 6, ly), (bx + bw + 6, ly), (255, 255, 255), 2)
            cv2.rectangle(img, (bx, by), (bx + bw, by + bh), (230, 230, 230), 2)
            text_center(img, f"{int(self.sim * 100)}%", bx + bw // 2, by + bh + 26 * s, 0.6 * s, col, 2)
            if self.face is not None:
                self._face_box(img, col, s)
            if self.done_t is not None:
                ok = self.ok
                text_center(img, "MANTAP!" if ok else "WAKTU HABIS", w / 2, h * 0.62, 1.6 * s,
                            (80, 230, 80) if ok else (80, 80, 255), 4)
                text_center(img, f"+{self.results[-1][2]}", w / 2, h * 0.62 + 44 * s, 1.0 * s, (255, 255, 255), 3)
            elif self.face is None:
                text_center(img, "wajah tidak terlihat!", w / 2, h * 0.62, 0.9 * s, (80, 80, 255), 2)
            return
        # selesai: kolase
        dim(img, 0.6)
        if self.collage is not None:
            ch, cw = self.collage.shape[:2]
            sc = min((w * 0.92) / cw, (h * 0.84 - self.top - 16 * s) / ch)
            small = cv2.resize(self.collage, (int(cw * sc), int(ch * sc)), interpolation=cv2.INTER_AREA)
            y0, x0 = int(self.top + 8 * s), (w - small.shape[1]) // 2
            img[y0:y0 + small.shape[0], x0:x0 + small.shape[1]] = small
        best = self.scores.best("ekspresi")
        msg = (self.saved_msg[0] if self.saved_msg and now - self.saved_msg[1] < 3 else
               "REKOR BARU!" if self.new_best else f"TERBAIK: {best}")
        text_center(img, msg, w / 2, h - 14 * s, 0.7 * s, (80, 230, 80) if self.new_best or self.saved_msg else
                    (220, 220, 220), 2)

    def _face_box(self, img, col, s):
        f = np.array(self.face)
        x0, y0 = f.min(0).astype(int)
        x1, y1 = f.max(0).astype(int)
        L = int((x1 - x0) * 0.2)
        for (cx, cy), (dx, dy) in (((x0, y0), (1, 1)), ((x1, y0), (-1, 1)), ((x0, y1), (1, -1)), ((x1, y1), (-1, -1))):
            cv2.line(img, (cx, cy), (cx + dx * L, cy), col, max(2, int(3 * s)), cv2.LINE_AA)
            cv2.line(img, (cx, cy), (cx, cy + dy * L), col, max(2, int(3 * s)), cv2.LINE_AA)
