"""Retrolens - mode GITAR: 6 senar di layar yang bisa digenjreng dengan telunjuk.

Tangan KIRI memilih chord lewat jumlah jari tegak, tangan KANAN menggenjreng.
Suara dibuat langsung (sintesis senar petik Karplus-Strong), tanpa file audio.
"""
import math
import threading

import cv2
import numpy as np

import jari

# =====================================================================
# PENGATURAN GITAR
# =====================================================================
# Jumlah jari tegak tangan kiri -> chord
CHORD_JARI = {0: "Em", 1: "C", 2: "G", 3: "Am", 4: "F", 5: "D"}
# Nada tiap senar (MIDI) dari senar paling atas (E rendah) ke paling bawah (E tinggi). None = tidak dibunyikan.
CHORDS = {
    "C":  [None, 48, 52, 55, 60, 64],
    "G":  [43, 47, 50, 55, 59, 67],
    "Am": [None, 45, 52, 57, 60, 64],
    "F":  [41, 48, 53, 57, 60, 65],
    "D":  [None, None, 50, 57, 62, 66],
    "Em": [40, 47, 52, 55, 59, 64],
}
CHORD_AWAL = "C"
AREA_SENAR = (0.08, 0.92, 0.32, 0.72)  # kiri, kanan, atas, bawah (relatif terhadap layar)
VOLUME = 0.8
# =====================================================================

NAMA_NADA = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SR = 44100


def midi_freq(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def note_name(m):
    return NAMA_NADA[m % 12] + str(m // 12 - 1)


def pluck(freq, dur=3.0, decay=0.996, seed=None):
    """Bunyi senar petik (Karplus-Strong), dihitung per periode supaya cepat."""
    rng = np.random.default_rng(seed)
    n = max(2, int(SR / freq))
    total = int(SR * dur)
    burst = rng.uniform(-1, 1, n)
    burst = (burst + np.roll(burst, 1)) / 2  # sedikit diredam supaya suara lebih hangat
    out = np.zeros(total + n, np.float64)
    out[:n] = burst
    i, step = n, n - 1
    while i < total:
        end = min(i + step, total)
        out[i:end] = decay * 0.5 * (out[i - n:end - n] + out[i - n + 1:end - n + 1])
        i = end
    out = out[:total]
    out[:int(0.002 * SR)] *= np.linspace(0, 1, int(0.002 * SR))  # serangan halus
    fade = int(0.08 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)
    peak = np.abs(out).max() or 1.0
    return (out / peak).astype(np.float32)


class GuitarSynth:
    """Mesin suara: mencampur semua senar yang sedang berbunyi dan memutarnya lewat speaker."""

    def __init__(self):
        self.ok = False
        self.voices = []
        self.lock = threading.Lock()
        self.cache = {}
        self.stream = None
        try:
            import sounddevice as sd
            self.stream = sd.OutputStream(samplerate=SR, channels=1, dtype="float32", blocksize=256,
                                          latency="low", callback=self._callback)
            self.stream.start()
            self.ok = True
        except Exception as e:
            print("Suara gitar tidak tersedia:", e)
        # Siapkan semua nada chord di belakang layar supaya genjrengan pertama tidak tersendat
        notes = sorted({m for c in CHORDS.values() for m in c if m is not None})
        threading.Thread(target=lambda: [self._note(m) for m in notes], daemon=True).start()

    def _note(self, midi):
        if midi not in self.cache:
            self.cache[midi] = pluck(midi_freq(midi), seed=midi)
        return self.cache[midi]

    def play(self, midi, gain=0.8, delay=0.0):
        if not self.ok:
            return
        samples = self._note(midi)
        with self.lock:
            self.voices.append([samples, -int(delay * SR), gain * VOLUME])
            if len(self.voices) > 24:
                self.voices = self.voices[-24:]

    def _callback(self, outdata, frames, time_info, status):
        out = np.zeros(frames, np.float32)
        with self.lock:
            keep = []
            for v in self.voices:
                samples, pos, gain = v
                start = 0
                if pos < 0:  # masih menunggu giliran (efek genjreng berurutan)
                    if -pos >= frames:
                        v[1] += frames
                        keep.append(v)
                        continue
                    start, pos = -pos, 0
                n = min(frames - start, len(samples) - pos)
                if n > 0:
                    out[start:start + n] += samples[pos:pos + n] * gain
                v[1] = pos + max(n, 0)
                if v[1] < len(samples):
                    keep.append(v)
            self.voices = keep
        outdata[:, 0] = np.tanh(out * 0.6)  # cegah suara pecah saat banyak senar berbunyi

    def close(self):
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()


def split_hands(hands, labels, frame_w):
    """Kembalikan (tangan kiri, tangan kanan). Pakai label MediaPipe, cadangannya posisi di layar."""
    left = right = None
    for p, lab in zip(hands, labels):
        if lab == "Left" and left is None:
            left = p
        elif lab == "Right" and right is None:
            right = p
    if len(hands) >= 2 and (left is None or right is None):
        a, b = sorted(hands[:2], key=lambda q: q[0][0])
        left, right = a, b
    elif len(hands) == 1 and left is None and right is None:
        if hands[0][0][0] < frame_w / 2:
            left = hands[0]
        else:
            right = hands[0]
    return left, right


class Guitar:
    def __init__(self, synth=None):
        self.synth = synth
        self.chord = CHORD_AWAL
        self.prev_tip = None
        self.vib = [(0.0, 0.0)] * 6  # (waktu dipetik, kekuatan) tiap senar
        self.strums = 0

    def string_ys(self, h):
        top, bottom = AREA_SENAR[2] * h, AREA_SENAR[3] * h
        return [top + (bottom - top) * i / 5 for i in range(6)]

    def update(self, hands, labels, now, w, h, sound_on=True):
        left, right = split_hands(hands, labels, w)
        if left is not None:
            self.chord = CHORD_JARI.get(sum(jari.fingers_up(left)), self.chord)
        if right is None:
            self.prev_tip = None
            return
        tip = (right[8][0], right[8][1], now)
        prev, self.prev_tip = self.prev_tip, tip
        if prev is None:
            return
        x0, x1 = AREA_SENAR[0] * w, AREA_SENAR[1] * w
        if not (x0 <= tip[0] <= x1 or x0 <= prev[0] <= x1):
            return
        dy = tip[1] - prev[1]
        if abs(dy) < 1:
            return
        speed = abs(dy) / max(1e-3, tip[2] - prev[2])
        gain = float(np.clip(speed / (1.2 * h), 0.35, 1.0))
        crossed = [i for i, y in enumerate(self.string_ys(h)) if min(prev[1], tip[1]) < y <= max(prev[1], tip[1])]
        if dy < 0:
            crossed.reverse()  # genjreng ke atas: senar bawah dulu
        notes = CHORDS[self.chord]
        for k, i in enumerate(crossed):
            self.vib[i] = (now, gain)
            if sound_on and self.synth is not None and notes[i] is not None:
                self.synth.play(notes[i], gain, delay=k * 0.012)
        if len(crossed) >= 3:
            self.strums += 1

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = max(0.5, w / 1280)
        x0, x1 = int(AREA_SENAR[0] * w), int(AREA_SENAR[1] * w)
        ys = self.string_ys(h)
        pad = int(0.06 * h)

        # Papan kayu transparan di belakang senar
        y_top, y_bot = int(ys[0]) - pad, int(ys[-1]) + pad
        board = img[y_top:y_bot, x0:x1]
        wood = np.zeros_like(board)
        wood[:] = (30, 55, 95)
        cv2.addWeighted(board, 0.45, wood, 0.55, 0, dst=board)
        for fx in np.linspace(x0, x1, 9)[1:-1]:  # garis fret
            cv2.line(img, (int(fx), y_top), (int(fx), y_bot), (150, 170, 190), max(1, int(2 * s)), cv2.LINE_AA)
        cv2.line(img, (x0, y_top), (x0, y_bot), (230, 230, 230), max(3, int(6 * s)))  # nut

        notes = CHORDS[self.chord]
        xs = np.linspace(x0, x1, 48)
        for i, y in enumerate(ys):
            t_pluck, gain = self.vib[i]
            age = now - t_pluck
            amp = gain * 0.025 * h * math.exp(-age * 3.0) if age < 2.5 else 0.0
            wave = amp * np.sin(np.pi * (xs - x0) / (x1 - x0)) * math.sin(age * 2 * math.pi * (14 + 3 * i))
            pts = np.stack([xs, y + wave], axis=1).astype(np.int32)
            muted = notes[i] is None
            base = (90, 170, 210) if i < 3 else (225, 225, 225)  # 3 senar atas dililit (warna perunggu)
            color = (110, 110, 110) if muted else base
            if amp > 0.5:
                cv2.polylines(img, [pts], False, (80, 235, 255), max(4, int((7 - i) * 1.6 * s)), cv2.LINE_AA)
            cv2.polylines(img, [pts], False, color, max(1, int((6 - i) * 0.9 * s)), cv2.LINE_AA)
            label = "x" if muted else note_name(notes[i])
            jari._text(img, label, (x0 - int(55 * s), int(y + 6 * s)), 0.5 * s, color if not muted else (90, 90, 255), 1)

        # Nama chord besar
        name = self.chord
        sc = 2.2 * s
        tw = cv2.getTextSize(name, cv2.FONT_HERSHEY_SIMPLEX, sc, int(6 * s))[0][0]
        jari._text(img, name, ((w - tw) // 2, y_bot + int(80 * s)), sc, (0, 255, 255), int(6 * s))
