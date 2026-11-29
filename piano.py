"""Retrolens - PIANO UDARA: piano 3D dua oktaf di bawah layar, dimainkan dengan ujung jari.

Turunkan ujung jari melewati garis tekan di atas tuts = tuts ditekan (10 jari bisa sekaligus).
BEBAS: mainkan apa saja. BELAJAR: tuts berikutnya menyala kuning, tekan tuts itu untuk lanjut (lagu bebas hak cipta)."""
import math
import random
import threading

import cv2
import numpy as np

import gitar
from games import LAGU, Game, dim, dist, note_midi, text, text_center, ui_scale
from render3d import Camera, Mesh, draw_faces, mesh_faces

# ===================== PENGATURAN =====================
NADA_BAWAH = 60          # C4: tuts paling kiri
OKTAF = 2                # jumlah oktaf (tuts putih = 7 x OKTAF + 1)
TEKAN_DALAM = 0.3        # garis tekan: sekian bagian dari ujung jauh tuts (0 = ujung jauh, 1 = ujung dekat)
LEPAS_JARAK = 0.035      # ujung jari harus naik sekian x tinggi layar di atas garis tekan untuk melepas tuts
# ======================================================

NAMA = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
HITAM = {1, 3, 6, 8, 10}
KW, KL, KH = 60.0, 300.0, 28.0          # tuts putih: lebar, panjang (ke dalam), tebal
BW, BL, BH = 36.0, 185.0, 22.0          # tuts hitam
UJUNG = (4, 8, 12, 16, 20)              # ujung jempol..kelingking
WARNA_NADA = [(80, 80, 255), (60, 150, 255), (60, 230, 255), (80, 230, 120), (230, 200, 60), (230, 110, 60),
              (220, 90, 200)]


def piano_tone(freq, sr=gitar.SR, dur=1.8):
    """Nada mirip piano: harmonik yang meluruh (yang tinggi lebih cepat) + bunyi palu singkat."""
    t = np.arange(int(sr * dur), dtype=np.float32) / sr
    out = np.zeros_like(t)
    rng = np.random.default_rng(int(freq))
    for k in range(1, 9):
        f = freq * k * math.sqrt(1 + 0.0004 * k * k)
        if f > sr / 2.2:
            break
        out += (1 / k ** 1.4) * np.sin(2 * math.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t * (1.1 + 0.7 * k))
    n = int(0.012 * sr)
    hammer = rng.normal(0, 0.25, n).astype(np.float32) * np.linspace(1, 0, n, dtype=np.float32)
    out[:n] += np.convolve(hammer, np.ones(8) / 8, "same")
    a = int(0.003 * sr)
    out[:a] *= np.linspace(0, 1, a)
    fade = int(0.1 * sr)
    out[-fade:] *= np.linspace(1, 0, fade)
    return (out / (np.abs(out).max() or 1) * 0.9).astype(np.float32)


class PianoSynth(gitar.GuitarSynth):
    def __init__(self):
        super().__init__()
        threading.Thread(target=lambda: [self._note(m) for m in range(NADA_BAWAH, NADA_BAWAH + 12 * OKTAF + 1)],
                         daemon=True).start()

    def _note(self, midi):
        if midi not in self.cache:
            self.cache[midi] = piano_tone(gitar.midi_freq(midi))
        return self.cache[midi]


def make_keys():
    """Daftar tuts: midi, hitam?, x tengah (satuan dunia, 0 = tengah keyboard)."""
    keys, wi = [], 0
    n_white = 7 * OKTAF + 1
    x0 = -n_white * KW / 2
    for m in range(NADA_BAWAH, NADA_BAWAH + 12 * OKTAF + 1):
        if m % 12 in HITAM:
            keys.append(dict(midi=m, black=True, x=x0 + wi * KW))
        else:
            keys.append(dict(midi=m, black=False, x=x0 + wi * KW + KW / 2))
            wi += 1
    return keys


def song_notes(idx):
    """Not lagu (midi), digeser per oktaf supaya muat di keyboard."""
    _, _, bpm, s = LAGU[idx]
    toks = [tok.split(":") for tok in s.split()]
    notes = [(note_midi(n), float(d) * 60 / bpm) for n, d in toks]
    lo, hi = NADA_BAWAH, NADA_BAWAH + 12 * OKTAF
    shift = 0
    while min(m for m, _ in notes) + shift < lo:
        shift += 12
    while max(m for m, _ in notes) + shift > hi and min(m for m, _ in notes) + shift - 12 >= lo:
        shift -= 12
    return [(m + shift, d) for m, d in notes]


class Piano(Game):
    NAME = "PIANO"
    HELP = ["PIANO: turunkan UJUNG JARI melewati garis tekan di atas tuts = bunyi (10 jari bisa sekaligus)",
            "BELAJAR: tuts yang menyala kuning = tekan itu untuk lanjut | DENGAR = putar contoh lagunya"]

    def __init__(self, sfx=None, scores=None, sound_on=lambda: True):
        super().__init__(sfx, scores)
        self.sound_on = sound_on
        self.synth = None
        self.cam = Camera()
        self.keys = make_keys()
        self.state = "pilih"
        self.reset(0.0)

    def reset(self, now):
        self.pressed = {}         # (tangan, jari) -> indeks tuts
        self.key_t = {}           # indeks tuts -> waktu terakhir ditekan (untuk animasi)
        self.notes_fx = []
        self.tips = []
        self.prev = {}            # (tangan, jari) -> y ujung jari frame sebelumnya
        self.song, self.pos, self.errors, self.start_t = None, 0, 0, None
        self.wrong_t, self.wrong_k = -9.0, None
        self.demo = None          # (waktu mulai, daftar (t, midi))
        self.done_t = None
        self.new_best = False
        self.acc = 0

    def enter(self, now):
        if self.synth is None:
            self.synth = PianoSynth()
        self.state = "pilih"
        self.reset(now)

    def buttons(self, w, h):
        s = ui_scale(w)
        if self.state == "pilih":
            bw, bh, gap = int(300 * s), int(40 * s), int(8 * s)
            y0 = self.top + int(70 * s)
            labels = ["PIANO:BEBAS"] + [f"PIANO:LAGU {i + 1}:{name}" for i, (name, *_) in enumerate(LAGU)]
            return [(lab, ((w - bw) // 2, y0 + i * (bh + gap), (w + bw) // 2, y0 + i * (bh + gap) + bh))
                    for i, lab in enumerate(labels)]
        x0, y0 = int(14 * s), self.top + int(12 * s)
        out = [("PIANO:MENU", (x0, y0, x0 + int(100 * s), y0 + int(36 * s)))]
        if self.state == "belajar":
            out.append(("PIANO:DENGAR", (x0 + int(110 * s), y0, x0 + int(230 * s), y0 + int(36 * s))))
        if self.state == "selesai":
            out = self.center_buttons(["PIANO:ULANGI", "PIANO:MENU"], w, h, 0.42)
        return out

    def click(self, label, now):
        name = label.split(":", 1)[1]
        if name == "BEBAS":
            self.reset(now)
            self.state = "bebas"
        elif name.startswith("LAGU"):
            self._start_song(int(name.split()[1].split(":")[0]) - 1, now)
        elif name == "MENU":
            self.state = "pilih"
            self.reset(now)
        elif name == "ULANGI":
            self._start_song(self.song, now)
        elif name == "DENGAR":
            t, seq = now + 0.3, []
            for m, d in self.notes[self.pos:]:
                seq.append((t, m))
                t += d
            self.demo = (now, seq)

    def _start_song(self, idx, now):
        self.reset(now)
        self.song, self.notes = idx, song_notes(idx)
        self.state = "belajar"

    def _play(self, midi, gain=0.8):
        if self.synth is not None and self.sound_on():
            self.synth.play(midi, gain)

    # ---------- geometri ----------
    def _key_poly(self, k, pressed=False):
        """Poligon layar permukaan atas tuts."""
        dy = 6 if pressed else 0
        if k["black"]:
            x0, x1, z0, z1, y = k["x"] - BW / 2, k["x"] + BW / 2, KL - BL, KL, -KH - BH + dy
        else:
            x0, x1, z0, z1, y = k["x"] - KW / 2 + 1.5, k["x"] + KW / 2 - 1.5, 0, KL, -KH + dy
        P = np.array([[x0, y, z1], [x1, y, z1], [x1, y, z0], [x0, y, z0]], np.float64)
        return self.cam.project(P)[0]

    def _press_y(self):
        far = self.cam.project(np.array([[0, -KH, KL]], np.float64))[0][0][1]
        near = self.cam.project(np.array([[0, -KH, 0]], np.float64))[0][0][1]
        return far + (near - far) * TEKAN_DALAM, far, near

    def _key_at(self, x, y):
        pt = (float(x), float(y))
        for i, k in enumerate(self.keys):  # tuts hitam dicek dulu (di atas tuts putih)
            if k["black"] and cv2.pointPolygonTest(self._key_poly(k).astype(np.float32), pt, False) >= 0:
                return i
        for i, k in enumerate(self.keys):
            if not k["black"] and cv2.pointPolygonTest(self._key_poly(k).astype(np.float32), pt, False) >= 0:
                return i
        return None

    # ---------- per frame ----------
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self.cam.set(w, h, (0, 0, KL * 0.55), 0.0, 0.72, 1500, zoom=1.12, cy=0.8)
        py, far, near = self._press_y()
        self.tips = []
        active = set()
        playing = self.state in ("bebas", "belajar")
        for hi, p in enumerate(hands):
            for fi in UJUNG:
                x, y = p[fi]
                key = (hi, fi)
                cur = self.pressed.get(key)
                if cur is not None:
                    if y < py - LEPAS_JARAK * h or not (far - 0.1 * h < y < near + 0.15 * h):
                        del self.pressed[key]
                    else:
                        active.add(key)
                elif playing and py <= y <= near + 0.05 * h and self.prev.get(key) is not None and self.prev[key] < py:
                    k = self._key_at(x, min(y, near - 2))
                    if k is not None:
                        self.pressed[key] = k
                        active.add(key)
                        self._hit(k, now)
                self.tips.append(((x, y), key in self.pressed))
                self.prev[key] = y
        for key in list(self.pressed):
            if key not in active:
                del self.pressed[key]
        for key in list(self.prev):
            if key[0] >= len(hands):
                del self.prev[key]

        if self.demo is not None:  # putar contoh lagu
            t0, seq = self.demo
            while seq and seq[0][0] <= now:
                _, m = seq.pop(0)
                self._play(m, 0.7)
                k = next(i for i, kk in enumerate(self.keys) if kk["midi"] == m)
                self.key_t[k] = now
                self._fx(k, now)
            if not seq:
                self.demo = None
        for q in self.notes_fx:
            q["y"] -= 160 * dt
            q["x"] += math.sin((now - q["t0"]) * 6 + q["ph"]) * 30 * dt
        self.notes_fx = [q for q in self.notes_fx if now - q["t0"] < 1.4]

    def _hit(self, k, now):
        midi = self.keys[k]["midi"]
        self._play(midi)
        self.key_t[k] = now
        self._fx(k, now)
        if self.state == "belajar" and self.demo is None:
            want = self.notes[self.pos][0]
            if midi == want:
                self.start_t = self.start_t or now
                self.pos += 1
                if self.pos >= len(self.notes):
                    self.acc = int(round(100 * len(self.notes) / (len(self.notes) + self.errors)))
                    self.new_best = self.scores.submit(f"piano:{LAGU[self.song][0]}", self.acc)
                    self.state, self.done_t = "selesai", now
                    self.sfx("menang")
            else:
                self.errors += 1
                self.wrong_t, self.wrong_k = now, k

    def _fx(self, k, now):
        q = self._key_poly(self.keys[k])
        c = q.mean(0)
        self.notes_fx.append(dict(x=float(c[0]), y=float(q[:, 1].min()) - 10, t0=now, ph=random.uniform(0, 6),
                                  col=WARNA_NADA[["C", "D", "E", "F", "G", "A", "B"].index(
                                      NAMA[self.keys[k]["midi"] % 12][0])]))

    # ---------- gambar ----------
    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        nw = sum(1 for k in self.keys if not k["black"])
        half = nw * KW / 2
        target = self.notes[self.pos][0] if self.state == "belajar" and self.pos < len(self.notes) else None
        faces = []
        case = (35, 30, 30)
        for part in (("box3", -half - 30, half + 30, -KH - 4, 60, KL, KL + 90),           # papan belakang
                     ("box3", -half - 30, -half, -KH - 30, 60, -10, KL + 90),             # sisi kiri
                     ("box3", half, half + 30, -KH - 30, 60, -10, KL + 90),               # sisi kanan
                     ("box3", -half - 30, half + 30, 0, 60, -10, KL)):                    # alas
            faces += mesh_faces(self.cam, Mesh([part]), case, None)
        blacks = []
        down = set(self.pressed.values()) | {k for k, t in self.key_t.items() if now - t < 0.12}
        for i, k in enumerate(self.keys):
            pressed = i in down
            dy = 6 if pressed else 0
            lit = target is not None and k["midi"] == target
            pulse = 0.5 + 0.5 * math.sin(now * 8)
            if k["black"]:
                col = (25, 25, 28)
                part = ("box3", k["x"] - BW / 2, k["x"] + BW / 2, -KH - BH + dy, -KH + dy, KL - BL, KL)
                if lit:
                    col = (int(40 + 40 * pulse), int(180 + 50 * pulse), int(200 + 55 * pulse))
            else:
                col = (240, 240, 236)
                part = ("box3", k["x"] - KW / 2 + 1.5, k["x"] + KW / 2 - 1.5, -KH + dy, 0, 0, KL)
                if lit:
                    col = (int(80 + 60 * (1 - pulse)), int(230), int(255))
            if pressed:
                col = (255, 210, 150) if not k["black"] else (150, 110, 60)
            if i == self.wrong_k and now - self.wrong_t < 0.3:
                col = (80, 80, 255)
            (blacks if k["black"] else faces).extend(mesh_faces(self.cam, Mesh([part]), col, None))
        draw_faces(img, faces, s, lambda c, v: None)
        draw_faces(img, blacks, s, lambda c, v: None)  # tuts hitam selalu di atas tuts putih

        # Nama nada di ujung dekat tuts putih
        for k in self.keys:
            if not k["black"]:
                q = self.cam.project(np.array([[k["x"], -KH, 30]], np.float64))[0][0]
                name = NAMA[k["midi"] % 12] + ("" if k["midi"] % 12 else str(k["midi"] // 12 - 1))
                text_center(img, name, int(q[0]), int(q[1]), 0.45 * s, (60, 60, 60), 1)
        # Garis tekan
        py, far, near = self._press_y()
        x0 = self.cam.project(np.array([[-half, -KH, KL * (1 - TEKAN_DALAM)]], np.float64))[0][0][0]
        x1 = self.cam.project(np.array([[half, -KH, KL * (1 - TEKAN_DALAM)]], np.float64))[0][0][0]
        for xx in np.arange(x0, x1, 24 * s):
            cv2.line(img, (int(xx), int(py)), (int(min(x1, xx + 12 * s)), int(py)), (0, 230, 255), max(1, int(2 * s)))

        for q in self.notes_fx:  # not musik melayang
            k = 1 - (now - q["t0"]) / 1.4
            x, y, r = int(q["x"]), int(q["y"]), max(3, int(9 * s))
            col = tuple(int(c * k + 40 * (1 - k)) for c in q["col"])
            cv2.ellipse(img, (x, y), (r, int(r * 0.75)), -20, 0, 360, col, -1, cv2.LINE_AA)
            cv2.line(img, (x + r - 1, y), (x + r - 1, y - 3 * r), col, max(2, int(2 * s)), cv2.LINE_AA)
            cv2.line(img, (x + r - 1, y - 3 * r), (x + 2 * r, y - 2 * r), col, max(2, int(2 * s)), cv2.LINE_AA)
        for (x, y), on in self.tips:
            cv2.circle(img, (int(x), int(y)), int(7 * s), (0, 230, 255) if on else (255, 255, 255), -1 if on else 2,
                       cv2.LINE_AA)
        self._hud(img, now, s, target)

    def _hud(self, img, now, s, target):
        h, w = img.shape[:2]
        if self.state == "pilih":
            text_center(img, "PIANO UDARA", w / 2, self.top + 50 * s, 1.3 * s, (0, 255, 255), 3)
            for i, (name, lvl, *_) in enumerate(LAGU):
                best = self.scores.best(f"piano:{name}")
                if best:
                    y0 = self.top + int(70 * s) + (i + 1) * int(48 * s)
                    text(img, f"{best}%", (w / 2 + 160 * s, y0 + 27 * s), 0.6 * s, (80, 230, 80), 2)
            return
        if self.state == "bebas":
            text_center(img, "BEBAS: mainkan apa saja", w / 2, self.top + 40 * s, 0.8 * s, (255, 255, 255), 2)
        elif self.state in ("belajar", "selesai"):
            name = LAGU[self.song][0]
            text_center(img, f"{name}  {self.pos}/{len(self.notes)}", w / 2, self.top + 40 * s, 0.8 * s,
                        (255, 255, 255), 2)
            if target is not None:
                nm = NAMA[target % 12]
                text_center(img, f"tekan: {nm}", w / 2, self.top + 74 * s, 1.0 * s, (0, 230, 255), 3)
            if self.state == "selesai":
                dim(img, 0.4)
                text_center(img, "LAGU SELESAI!", w / 2, h * 0.2, 1.5 * s, (80, 230, 80), 4)
                text_center(img, f"ketepatan {self.acc}%  ({self.errors} salah)", w / 2, h * 0.3, 0.9 * s,
                            (255, 255, 255), 2)
                if self.new_best:
                    text_center(img, "REKOR BARU!", w / 2, h * 0.36, 0.8 * s, (80, 230, 80), 2)
