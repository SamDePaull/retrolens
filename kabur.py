"""Retrolens - permainan KABUR: keluar dari bengkel Kakek Penemu yang terkunci (escape room satu ruangan).

Ruangan digambar menutupi layar; kamera tampil di CERMIN di dinding supaya tanganmu tetap terlihat.
Kursor = titik di antara ujung jempol & ujung telunjuk.

KENDALI
- CUBIT (tempelkan jempol ke telunjuk) di atas benda = ambil / tekan / buka / baca
- CUBIT lalu GERAKKAN tangan                         = seret (karpet, barang dari TAS di kanan bawah)
- CUBIT tombol brankas lalu PUTAR TANGAN              = memutar angka; DIAM sebentar = angka terkunci
- TUNJUKKAN JUMLAH JARI (1-5) di atas KEYPAD besar   = memasukkan angka di keypad pintu (tahan diam ~1 detik)
- Tombol PETUNJUK                                    = bantuan untuk langkah sekarang (+30 detik)

Rantai teka-teki (kode & letak petunjuk diacak setiap main):
surat -> karpet -> obeng -> panel listrik (seret obeng ke panel) -> putar potongan kabel sampai lampu UV menyala
-> matikan lampu utama (angka rahasia bercahaya) -> brankas (urutan simbol dari bawah karpet) -> kartu kode jari
-> keypad pintu -> KABUR! Rekor = waktu tercepat (termasuk tambahan waktu petunjuk).
"""
import math
import random

import cv2
import numpy as np

import games
import jari
from games import FONT, blend_rect, dim, dist, text, text_center, ui_scale

# ===================== PENGATURAN =====================
DENDA_PETUNJUK = 30       # detik tambahan setiap membuka petunjuk baru
CUBIT_TUTUP = 0.30        # jempol-telunjuk lebih dekat dari ini x ukuran tangan = mencubit
CUBIT_BUKA = 0.45         # ... lebih jauh dari ini = cubitan lepas (sengaja beda supaya tidak berkedip)
TAHAN_HILANG = 0.25       # detik tangan boleh hilang sesaat tanpa melepas cubitan
JEDA_TANPA_TANGAN = 1.5   # detik tanpa tangan sebelum waktu berhenti & pesan muncul
GAIN_KARPET = 1.5         # karpet bergeser sekian kali gerakan tangan
GESER_KARPET = 0.19       # karpet dianggap tergeser kalau pindah sejauh ini x lebar layar
GAIN_PUTAR = 2.5          # tombol brankas berputar sekian kali putaran tangan
TAHAN_ANGKA = 1.2         # detik tombol brankas harus diam di satu angka supaya terkunci
TAHAN_JARI = 1.0          # detik jumlah jari harus ditahan supaya masuk ke keypad
JEDA_SASARAN = 0.12        # sasaran cubitan = posisi kursor sesaat sebelum jari menutup (titik tengah ikut bergeser saat mencubit)
GERAK_JARI = 0.07          # tangan bergerak lebih dari ini (x tinggi layar) = hitungan jari diulang
JUMLAH_DEBU = 36          # debu melayang di cahaya lampu
# ======================================================

A = cv2.LINE_AA
VP = (0.5, 0.40)                                  # titik hilang perspektif (pecahan layar)
DIND = (0.205, 0.115, 0.795, 0.640)               # dinding belakang: x0, y0, x1, y1
RAK = (0.192, 0.184, 0.279, 0.659)                # muka depan rak buku
RAK_SISI = ((0.279, 0.184), (0.295, 0.200), (0.295, 0.640), (0.279, 0.659))
CERMIN = (0.312, 0.172, 0.420, 0.432)             # bingkai cermin (isi = kamera)
SURAT = (0.326, 0.458, 0.378, 0.503)
MEJA_ATAS = ((0.305, 0.500), (0.505, 0.500), (0.506, 0.518), (0.270, 0.518))
MEJA_DEPAN = (0.270, 0.518, 0.506, 0.552)
MEJA_KAKI = 0.683
PANEL = (0.430, 0.165, 0.592, 0.455)
KEYPAD = (0.601, 0.300, 0.643, 0.445)
SAKLAR = (0.611, 0.475, 0.633, 0.530)
PINTU = (0.655, 0.205, 0.785, 0.640)
TANDA_KELUAR = (0.692, 0.158, 0.748, 0.192)
TABUNG = (0.458, 0.130, 0.562, 0.142)             # lampu UV di atas panel
LAMPU_POS = (0.300, 0.106)                        # bohlam lampu gantung
BRANKAS = (0.805, 0.585, 0.955, 0.865)            # muka depan brankas
DIAL = (0.884, 0.745, 0.030)                      # tombol putar: x, y, jari-jari (x lebar layar)
ZOOM_DIAL = (0.884, 0.392, 0.060)                 # tombol putar diperbesar saat dipegang
KARPET = ((0.315, 0.695), (0.625, 0.695), (0.663, 0.845), (0.277, 0.845))  # kiri atas, kanan atas, kanan bawah, kiri bawah
KAPUR = (0.390, 0.762)                            # gambar kapur (urutan simbol) di bawah karpet
OBENG_POS = (0.405, 0.818)
TAS = (0.647, 0.795, 0.797, 0.875)                # tas (inventaris), kanan bawah: di luar teks bantuan main.py
JUMLAH_SLOT = 2
KEYPAD_BESAR = (0.585, 0.640, 0.795, 0.835)       # papan keypad besar saat memasukkan kode jari
KARTU_DALAM = (0.842, 0.640, 0.940, 0.735)        # kartu kode di dalam brankas
# Tempat angka cat UV (x, y, pipih). 3 dipilih acak setiap main
TITIK_UV = {"A": (0.085, 0.560, 0.9), "B": (0.720, 0.300, 1.0), "C": (0.388, 0.536, 0.75),
            "D": (0.548, 0.560, 0.9), "E": (0.110, 0.800, 0.7)}
WARNA_UV = [(255, 255, 90), (255, 110, 255), (120, 255, 140)]
SIMBOL = ["SEGITIGA", "KOTAK", "LINGKARAN", "BINTANG"]
BARIS, KOLOM = 3, 4                               # kotak kabel di panel
DR, DC = (-1, 0, 1, 0), (0, 1, 0, -1)             # arah U, T, S, B
NAMA = {"surat": "SURAT", "karpet": "KARPET", "obeng": "OBENG", "panel": "PANEL LISTRIK", "kabel": "KABEL",
        "saklar": "SAKLAR LAMPU", "keypad": "KEYPAD", "pintu": "PINTU", "dial": "TOMBOL PUTAR", "kartu": "KARTU",
        "brankas": "BRANKAS", "cermin": "CERMIN", "rak": "RAK BUKU", "tas": "OBENG"}

# Lampu: warna benda di ruangan gelap = warna * kali + tambah (BGR)
LAMPU = {"dark": ((0.20, 0.20, 0.17), (30, 14, 6)), "uv": ((0.34, 0.20, 0.32), (54, 6, 36))}

TUJUAN = [
    ("cubit", "Cubit SURAT di atas meja untuk membacanya"),
    ("seret", "Mulai dari bawah KARPET: cubit karpetnya, lalu tarik ke kanan sambil tetap mencubit"),
    ("cubit", "Ada OBENG di bawah karpet! Cubit untuk memasukkannya ke tas"),
    ("seret", "PANEL di dinding dikunci sekrup. Cubit OBENG di tas, bawa ke panel, lalu lepas cubitan"),
    ("cubit", "Cubit potongan KABEL untuk memutarnya sampai listrik mengalir dari baterai ke lampu UV"),
    ("cubit", "Lampu UV menyala! Matikan lampu utama dengan SAKLAR di samping pintu"),
    ("putar", "Urutkan angka bercahaya menurut simbol di lantai. Cubit TOMBOL PUTAR brankas, putar tangan, diam di tiap angka"),
    ("jari", "Lihat KARTU di brankas. Taruh tanganmu di KEYPAD besar, tunjukkan JUMLAH JARI, tahan sampai angkanya masuk"),
]


def petunjuk(g, step):
    c, d = g.safe_code, g.door_code
    return [
        ["Surat ada di atas meja kerja, di bawah cermin.",
         "Arahkan titik di antara jempol dan telunjuk ke surat, lalu tempelkan jempol ke telunjuk."],
        ["Karpet merah di lantai bisa digeser.",
         "Cubit karpetnya, lalu gerakkan tanganmu ke kanan sambil tetap mencubit."],
        ["Benda kuning di lantai bekas karpet itu obeng.",
         "Cubit obengnya. Obeng akan masuk ke TAS di kanan bawah."],
        ["Obeng ada di TAS (kotak di kanan bawah). Panelnya di dinding tengah, di atas meja.",
         "Cubit obeng di tas, tahan cubitan sambil membawanya ke panel, lalu lepas cubitan di atas panel."],
        ["Listrik keluar dari baterai di kiri dan harus sampai ke kabel kanan yang menuju lampu UV.",
         "Tiap cubitan memutar satu potongan 90 derajat. Potongan yang sudah dialiri listrik menyala kuning."],
        ["Cat rahasia hanya terlihat dengan lampu UV dalam gelap.",
         "Cubit SAKLAR kecil di bawah keypad, di samping pintu."],
        ["Tiap angka bercahaya ada di dalam simbol. Urutan simbol tergambar dengan kapur di lantai bawah karpet.",
         f"Kodenya {c[0]} - {c[1]} - {c[2]}. Cubit tombol putar, putar tangan, lalu diam di tiap angka sampai lingkaran penuh."],
        ["Cubit kartu di dalam brankas untuk memperbesarnya. Hitung jari pada tiap gambar tangan.",
         f"Kodenya {d[0]} - {d[1]} - {d[2]}. Taruh tangan di atas KEYPAD besar, tunjukkan jari sebanyak angka itu, tahan diam."],
    ][step]


SURAT_TEKS = ["Cucuku tersayang,", "", "Pintu bengkel ini terkunci otomatis", "kalau aku pergi. Untuk keluar,",
              "pecahkan teka-teki yang kusembunyikan", "di ruangan ini.", "",
              "Mulailah dari bawah KARPET!", "", "            - Kakek Penemu"]


# ---------------------------------------------------------------------
# Alat bantu
# ---------------------------------------------------------------------

def hs(p):
    return max(1.0, dist(p[0], p[9]))


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def quad_pt(q, u, v):
    """Titik di dalam segi empat q = (kiri atas, kanan atas, kanan bawah, kiri bawah); u kiri-kanan, v atas-bawah."""
    return lerp(lerp(q[0], q[1], u), lerp(q[3], q[2], u), v)


def lw(t, f):
    """Titik di dinding kiri: t = 1 di sudut belakang, makin besar makin dekat; f = 0 atas .. 1 bawah."""
    yt, yb = VP[1] - 0.285 * t, VP[1] + 0.24 * t
    return (VP[0] - 0.295 * t, yt + f * (yb - yt))


def rw(t, f):
    x, y = lw(t, f)
    return (1 - x, y)


def bungkus(s, scale, thick, maxw):
    out, cur = [], ""
    for wd in s.split():
        t = (cur + " " + wd).strip()
        if not cur or cv2.getTextSize(t, FONT, scale, thick)[0][0] <= maxw:
            cur = t
        else:
            out.append(cur)
            cur = wd
    if cur:
        out.append(cur)
    return out


def jam(sec):
    sec = max(0, int(round(sec)))
    return f"{sec // 60}:{sec % 60:02d}"


def simbol_pts(sym, c, r, sy=1.0):
    if sym == "SEGITIGA":
        pts = [(0, -1.0), (0.9, 0.62), (-0.9, 0.62)]
    elif sym == "KOTAK":
        pts = [(-0.78, -0.78), (0.78, -0.78), (0.78, 0.78), (-0.78, 0.78)]
    elif sym == "BINTANG":
        pts = [(math.cos(-math.pi / 2 + i * math.pi / 5) * (1 if i % 2 == 0 else 0.45),
                math.sin(-math.pi / 2 + i * math.pi / 5) * (1 if i % 2 == 0 else 0.45) + 0.08) for i in range(10)]
    else:
        return None
    return np.array([(c[0] + x * r, c[1] + y * r * sy) for x, y in pts], np.int32)


def gambar_simbol(img, sym, c, r, color, t, sy=1.0, fill=False):
    if sym == "LINGKARAN":
        cv2.ellipse(img, (int(c[0]), int(c[1])), (max(1, int(r * 0.88)), max(1, int(r * 0.88 * sy))), 0, 0, 360,
                    color, -1 if fill else t, A)
        return
    pts = simbol_pts(sym, c, r, sy)
    if fill:
        cv2.fillPoly(img, [pts], color, A)
    else:
        cv2.polylines(img, [pts], True, color, t, A)


def bintik(img, c, r, color, t=2):
    """Kilau 4 sudut."""
    x, y = int(c[0]), int(c[1])
    r = max(2, int(r))
    cv2.line(img, (x - r, y), (x + r, y), color, t, A)
    cv2.line(img, (x, y - r), (x, y + r), color, t, A)
    k = int(r * 0.45)
    cv2.line(img, (x - k, y - k), (x + k, y + k), color, max(1, t - 1), A)
    cv2.line(img, (x - k, y + k), (x + k, y - k), color, max(1, t - 1), A)


def gambar_obeng(img, c, size, ang=-0.6, col=lambda c: c):
    """Obeng: gagang kuning, batang besi. size = panjang total (piksel)."""
    ca, sa = math.cos(ang), math.sin(ang)
    P = lambda u, v: (int(c[0] + (u * ca - v * sa) * size), int(c[1] + (u * sa + v * ca) * size))
    t = max(2, int(size * 0.07))
    cv2.line(img, P(-0.05, 0.03), P(0.5, 0.03), col((20, 20, 20)), t, A)  # bayangan
    cv2.line(img, P(0.02, 0), P(0.5, 0), col((190, 190, 200)), t, A)
    cv2.line(img, P(0.44, 0), P(0.52, 0), col((120, 120, 130)), max(2, t - 1), A)
    hand = np.array([P(-0.5, -0.09), P(0.02, -0.08), P(0.06, -0.05), P(0.06, 0.05), P(0.02, 0.08), P(-0.5, 0.09)],
                    np.int32)
    cv2.fillPoly(img, [hand], col((30, 200, 250)), A)
    cv2.polylines(img, [hand], True, col((20, 90, 140)), max(1, t // 2), A)
    for u in (-0.38, -0.24, -0.1):
        cv2.line(img, P(u, -0.07), P(u, 0.07), col((20, 140, 200)), max(1, t // 2), A)


def gambar_tangan(img, c, size, n, color, edge):
    """Gambar tangan sederhana dengan n jari tegak (1 = telunjuk ... 5 = semua termasuk jempol)."""
    cx, cy = c
    u = size / 10.0
    th = max(2, int(u * 0.5))
    palm = (int(cx), int(cy + u * 2.2))
    cv2.ellipse(img, palm, (int(u * 3.1), int(u * 3.0)), 0, 0, 360, color, -1, A)
    cv2.ellipse(img, palm, (int(u * 3.1), int(u * 3.0)), 0, 0, 360, edge, th, A)
    up = [n >= 1, n >= 2, n >= 3, n >= 4]  # telunjuk, tengah, manis, kelingking
    xs = [-1.9, -0.65, 0.6, 1.8]
    lens = [4.6, 5.2, 4.8, 3.9]
    for i, (x, on) in enumerate(zip(xs, up)):
        x0 = cx + x * u
        y0 = cy + u * 0.2
        L = lens[i] if on else 1.1
        y1 = y0 - L * u
        fw = int(u * 1.15)
        cv2.line(img, (int(x0), int(y0)), (int(x0), int(y1)), edge, fw + th * 2, A)
        cv2.line(img, (int(x0), int(y0)), (int(x0), int(y1)), color, fw, A)
        if on:
            cv2.ellipse(img, (int(x0), int(y1 + u * 0.9)), (int(u * 0.35), int(u * 0.25)), 0, 0, 360, edge, max(1, th // 2), A)
    if n >= 5:  # jempol keluar ke samping
        a, b = (cx - u * 2.6, cy + u * 2.6), (cx - u * 5.0, cy + u * 0.4)
    else:  # jempol terlipat di depan telapak
        a, b = (cx - u * 2.4, cy + u * 3.2), (cx + u * 0.2, cy + u * 2.0)
    fw = int(u * 1.25)
    cv2.line(img, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), edge, fw + th * 2, A)
    cv2.line(img, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), color, fw, A)


def ikon_gestur(img, kind, c, r, color=(255, 255, 255)):
    """Ikon kecil gerakan tangan: cubit, seret, putar, jari."""
    x, y = int(c[0]), int(c[1])
    t = max(2, int(r * 0.16))
    if kind == "jari":
        gambar_tangan(img, (x, y - r * 0.35), r * 1.25, 5, color, (40, 40, 40))
        return
    # cubit: jempol dari kiri bawah, telunjuk dari atas bertemu di tengah
    k = 0.75 if kind == "cubit" else 0.55
    ox = x - (int(r * 0.3) if kind == "seret" else 0)
    cv2.ellipse(img, (ox - int(r * 0.15 * k), y + int(r * 0.1)), (int(r * 0.55 * k), int(r * 0.7 * k)), 0, 200, 330,
                color, t, A)
    cv2.ellipse(img, (ox + int(r * 0.2 * k), y - int(r * 0.05)), (int(r * 0.55 * k), int(r * 0.55 * k)), 0, 120, 270,
                color, t, A)
    cv2.circle(img, (ox, y - int(r * 0.32 * k)), max(2, int(r * 0.12)), (60, 230, 255), -1, A)
    if kind == "seret":
        cv2.arrowedLine(img, (x + int(r * 0.15), y + int(r * 0.45)), (x + int(r * 0.95), y + int(r * 0.45)), color, t, A,
                        tipLength=0.4)
    elif kind == "putar":
        cv2.ellipse(img, (x, y), (int(r * 0.92), int(r * 0.92)), 0, -60, 200, color, t, A)
        a = math.radians(200)
        tip = (int(x + math.cos(a) * r * 0.92), int(y + math.sin(a) * r * 0.92))
        cv2.arrowedLine(img, (tip[0] + int(r * 0.3), tip[1] + int(r * 0.35)), tip, color, t, A, tipLength=0.9)


def buat_kabel(rng):
    """Potongan kabel 3x4: jalur acak dari kiri (baris rs) ke kanan (baris rt), lalu putaran diacak.
    Kembalikan (tiles, rs, rt, jalur). tile = dict(kind 'I'/'L', rot (seperempat putaran), ang (untuk animasi))."""
    for _ in range(400):
        rs, rt = rng.randrange(BARIS), rng.randrange(BARIS)
        path = [(rs, 0)]
        seen = {(rs, 0)}
        ok = False
        while True:
            r, c = path[-1]
            if (r, c) == (rt, KOLOM - 1):
                ok = True
                break
            opts = []
            for d in (0, 1, 2):  # tidak ke kiri (jalur selalu maju)
                nr, nc = r + DR[d], c + DC[d]
                if 0 <= nr < BARIS and 0 <= nc < KOLOM and (nr, nc) not in seen:
                    opts += [(nr, nc)] * (2 if d == 1 else 3)
            if not opts:
                break
            nxt = rng.choice(opts)
            if nxt[1] == KOLOM - 1 and nxt[0] != rt and c == KOLOM - 1:
                break
            path.append(nxt)
            seen.add(nxt)
        if not ok or len(path) < 6:
            continue
        tiles = [None] * (BARIS * KOLOM)
        for i, (r, c) in enumerate(path):
            prev = path[i - 1] if i > 0 else (r, c - 1)
            nxt = path[i + 1] if i + 1 < len(path) else (r, c + 1)
            a = [d for d in range(4) if (r + DR[d], c + DC[d]) == prev][0]
            b = [d for d in range(4) if (r + DR[d], c + DC[d]) == nxt][0]
            if (a - b) % 2 == 0:
                tiles[r * KOLOM + c] = {"kind": "I", "rot": a % 2}
            else:
                k = [k for k in range(4) if {k, (k + 1) % 4} == {a, b}][0]
                tiles[r * KOLOM + c] = {"kind": "L", "rot": k}
        for i in range(len(tiles)):
            if tiles[i] is None:
                tiles[i] = {"kind": rng.choice("IL"), "rot": rng.randrange(4)}
        for _ in range(50):
            for t in tiles:
                t["rot"] = rng.randrange(4)
            wrong = sum(1 for r, c in path if not _cocok(tiles, path, r, c))
            if wrong >= 4 and not aliran(tiles, rs, rt)[1]:
                break
        for t in tiles:
            t["ang"] = float(t["rot"])
        return tiles, rs, rt, path
    raise RuntimeError("gagal membuat kabel")


def _cocok(tiles, path, r, c):
    i = path.index((r, c))
    prev = path[i - 1] if i > 0 else (r, c - 1)
    nxt = path[i + 1] if i + 1 < len(path) else (r, c + 1)
    need = {d for d in range(4) if (r + DR[d], c + DC[d]) in (prev, nxt)}
    return need <= buka(tiles[r * KOLOM + c])


def buka(t, rot=None):
    rot = t["rot"] if rot is None else rot
    base = (0, 2) if t["kind"] == "I" else (0, 1)
    return {(d + rot) % 4 for d in base}


def aliran(tiles, rs, rt):
    """(kotak yang teraliri listrik, sudah sampai ke kanan?)"""
    start = (rs, 0)
    if 3 not in buka(tiles[rs * KOLOM]):
        return set(), False
    seen, q = {start}, [start]
    while q:
        r, c = q.pop()
        for d in buka(tiles[r * KOLOM + c]):
            nr, nc = r + DR[d], c + DC[d]
            if 0 <= nr < BARIS and 0 <= nc < KOLOM and (nr, nc) not in seen and (d + 2) % 4 in buka(tiles[nr * KOLOM + nc]):
                seen.add((nr, nc))
                q.append((nr, nc))
    done = (rt, KOLOM - 1) in seen and 1 in buka(tiles[rt * KOLOM + KOLOM - 1])
    return seen, done


def ikon(img, c, r):
    """Ikon menu: pintu terbuka dengan cahaya, kunci emas."""
    x, y = int(c[0]), int(c[1])
    P = lambda dx, dy: (int(x + dx * r), int(y + dy * r))
    cv2.rectangle(img, P(-0.6, -0.95), P(0.45, 0.95), (35, 60, 95), -1)
    cv2.rectangle(img, P(-0.45, -0.8), P(0.3, 0.95), (150, 240, 255), -1)
    cv2.fillPoly(img, [np.array([P(-0.45, 0.95), P(0.3, 0.95), P(0.85, 1.0), P(-0.9, 1.0)], np.int32)], (110, 210, 250), A)
    door = np.array([P(0.3, -0.8), P(0.95, -0.98), P(0.95, 1.05), P(0.3, 0.95)], np.int32)
    cv2.fillPoly(img, [door], (40, 95, 160), A)
    cv2.polylines(img, [door], True, (25, 50, 85), max(1, r // 10), A)
    cv2.circle(img, P(0.82, 0.05), max(2, r // 9), (60, 200, 245), -1, A)
    cv2.circle(img, P(-0.62, 0.62), max(3, int(r * 0.2)), (40, 190, 245), max(2, r // 8), A)
    cv2.line(img, P(-0.45, 0.62), P(0.0, 0.62), (40, 190, 245), max(2, r // 8), A)
    cv2.line(img, P(-0.12, 0.62), P(-0.12, 0.78), (40, 190, 245), max(2, r // 9), A)


games.IKON["KABUR"] = ikon


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class Kabur(games.Game):
    NAME = "KABUR"
    HELP = ["KABUR: cubit = ambil/tekan | cubit + gerak = seret | cubit + putar tangan = putar tombol brankas",
            "Jumlah jari di atas KEYPAD besar, tahan diam = angka pintu | PETUNJUK = bantuan (+30 detik) | rekor = waktu tercepat"]
    TOAST = "KABUR: cari jalan keluar dari bengkel Kakek! Cubit = ambil, cubit + gerak = seret"

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.rng = random.Random()
        self._size = None
        self._bg = {}
        self.mode = "lit"
        self.reset(0.0)

    # ----------------------------------------------------------- keadaan
    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state, self.t0 = "intro", now
        self._now = now
        self.elapsed = 0.0
        self.hints = 0
        self.hint_lv = {}
        self.hint_text = None
        self.new_best = False
        self.total = 0
        self.cur = None
        self.pinch = False
        self.ratio = 9.0
        self.hand = None
        self.wrist = None
        self.hand_t = -10.0
        self.last_hand = now
        self.ang_s = None
        self.dang = 0.0
        self.drag = None
        self.hover = None
        self.overlay = None
        self.overlay_t = now
        self._acak()
        self.letter_read = False
        self.rug_dx = 0.0
        self.rug_moved = False
        self.obeng = "lantai"          # lantai -> terbang -> tas -> dipakai
        self.fly_t = 0.0
        self.inv = []
        self.panel_t = None            # waktu obeng dipakai (animasi sekrup & tutup panel)
        self.panel_open = False
        self.wire_t = None             # waktu kabel tersambung
        self.powered = aliran(self.tiles, self.rs, self.rt)[0]
        self.light_on = True
        self.uv_t = None
        self.uv_seen = False
        self.dial = 0.0
        self.dial_digit = 0
        self.dial_since = now
        self.dial_armed = False
        self.dial_tick = 0.0
        self.safe_in = []
        self.safe_flash = None
        self.safe_t = None
        self.kp_in = []
        self.kp_flash = None
        self.kp_n = 0
        self.kp_since = now
        self.kp_block = None
        self.kp_anchor = None
        self.kp_zona = False
        self.palm = None
        self.hist = []
        self.door_t = None
        self.step_prev = 0
        self.step_t = now
        self.parts = []
        self.toasts = []
        r = random.Random(4)
        self.motes = [[r.uniform(0.22, 0.42), r.uniform(0.14, 0.62), r.uniform(0, 6.3), r.uniform(0.6, 1.4)]
                      for _ in range(JUMLAH_DEBU)]

    def _acak(self):
        r = self.rng
        syms = r.sample(SIMBOL, 3)               # urutan simbol (gambar kapur di bawah karpet)
        digits = r.sample(range(1, 10), 3)       # angka cat UV di tiap simbol, menurut urutan itu
        self.sym_order = syms
        self.safe_code = digits
        spots = r.sample(sorted(TITIK_UV), 3)
        cols = WARNA_UV[:]
        r.shuffle(cols)
        self.uv = [(sym, dg, sp, cols[i]) for i, (sym, dg, sp) in enumerate(zip(syms, digits, spots))]
        code = [r.randint(1, 5)]
        while len(code) < 3:
            n = r.randint(1, 5)
            if n != code[-1]:
                code.append(n)
        self.door_code = code
        self.tiles, self.rs, self.rt, self.jalur = buat_kabel(r)
        self._uv_spr = {}

    def langkah(self):
        if not self.letter_read:
            return 0
        if not self.rug_moved:
            return 1
        if self.obeng in ("lantai", "terbang"):
            return 2
        if not self.panel_open:
            return 3
        if self.wire_t is None:
            return 4
        if not self.uv_seen:
            return 5
        if self.safe_t is None:
            return 6
        return 7

    # ----------------------------------------------------------- tombol
    def _rect_petunjuk(self, w, h):
        s = ui_scale(w)
        bw, bh = int(210 * s), int(46 * s)
        x1 = w - int(16 * s)
        y0 = self.top + int(40 * s)  # di bawah tulisan FPS / status milik main.py
        return (x1 - bw, y0, x1, y0 + bh)

    def buttons(self, w, h):
        if self.state == "main":
            return [("KABUR:PETUNJUK", self._rect_petunjuk(w, h))]
        if self.state == "selesai":
            return self.center_buttons(["KABUR:MAIN LAGI"], w, h, 0.74, bw=300)
        return []

    def click(self, label, now):
        if label == "KABUR:MAIN LAGI":
            self.reset(now)
            self.state = "main"
            self.step_t = now
        elif label == "KABUR:PETUNJUK" and self.state == "main":
            step = self.langkah()
            lv = self.hint_lv.get(step, 0)
            hints = petunjuk(self, step)
            if lv < len(hints):
                self.hint_lv[step] = lv + 1
                self.hints += 1
                self.hint_text = hints[lv]
                self._toast(f"PETUNJUK +{DENDA_PETUNJUK} DETIK", (80, 200, 255))
            else:
                self.hint_text = hints[-1]
            self.sfx("pilih")

    def _sasaran(self, now):
        """Posisi kursor sesaat sebelum cubitan menutup (saat jari merapat, titik tengahnya ikut bergeser)."""
        aim = self.cur
        for t, c in self.hist:
            if now - t >= JEDA_SASARAN:
                aim = c
            else:
                break
        return aim

    def _di_tombol(self, pt):
        s = ui_scale(self.w)
        m = 30 * s
        for _, (x0, y0, x1, y1) in self.buttons(self.w, self.h):
            if x0 - m <= pt[0] <= x1 + m and y0 - m <= pt[1] <= y1 + m:
                return True
        return False

    # ----------------------------------------------------------- tangan
    def _tangan(self, hands, now):
        cand = None
        if hands:
            if self.wrist is not None:
                cand = min(hands, key=lambda p: dist(p[0], self.wrist))
                if dist(cand[0], self.wrist) > 0.35 * self.w:
                    cand = None
            if cand is None:
                cand = min(hands, key=lambda p: dist(p[4], p[8]) / hs(p))
        if cand is not None:
            self.hand_t = now
            self.wrist = cand[0]
            self.hand = cand
            self.ratio = dist(cand[4], cand[8]) / hs(cand)
            closed = self.ratio < (CUBIT_BUKA if self.pinch else CUBIT_TUTUP)
            raw = ((cand[4][0] + cand[8][0]) / 2, (cand[4][1] + cand[8][1]) / 2)
            if self.cur is None:
                self.cur = raw
            else:
                d = dist(raw, self.cur)
                a = min(1.0, 0.3 + d / (0.04 * self.h))
                self.cur = (self.cur[0] + (raw[0] - self.cur[0]) * a, self.cur[1] + (raw[1] - self.cur[1]) * a)
            self.hist.append((now, self.cur))
            while self.hist and now - self.hist[0][0] > 0.5:
                self.hist.pop(0)
            ang = math.degrees(math.atan2(cand[9][1] - cand[0][1], cand[9][0] - cand[0][0]))
            if self.ang_s is None:
                self.ang_s, self.dang = ang, 0.0
            else:
                d = (ang - self.ang_s + 180) % 360 - 180
                step = d * 0.6
                self.ang_s = self.ang_s + step
                self.dang = step
        else:
            self.dang = 0.0
            if now - self.hand_t > TAHAN_HILANG:
                closed = False
                self.hand = self.wrist = self.ang_s = None
                self.ratio = 9.0
                self.hist = []
            else:
                closed = self.pinch
        press = closed and not self.pinch
        release = self.pinch and not closed
        self.pinch = closed
        return press, release

    # ----------------------------------------------------------- update
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self._now = now
        dt = min(max(dt, 0.0), 0.1)
        press, _ = self._tangan(hands, now)
        if self.hand_t == now:  # tangan benar-benar terlihat di frame ini (bukan pose terakhir yang ditahan)
            self.last_hand = now
        away = now - self.last_hand > JEDA_TANPA_TANGAN
        self._update_fx(now, dt)
        for t in self.tiles:
            if t["ang"] < t["rot"]:
                t["ang"] = min(float(t["rot"]), t["ang"] + dt * 7)
        if self.state == "intro":
            if press and self.cur is not None and self._di_mulai(self.cur):
                self.state, self.step_t = "main", now
                self.sfx("buka")
                self._kilau(self.cur, 14)
        elif self.state == "main":
            if not away:
                self.elapsed += dt
            self._main(press, now)
        elif self.state == "kabur":
            if now - self.door_t > 2.8:
                self.total = int(round(self.elapsed + self.hints * DENDA_PETUNJUK))
                self.new_best = self.scores.submit("kabur", self.total, lower=True)
                self.state, self.t0 = "selesai", now
                self.sfx("menang")

    def _main(self, press, now):
        cur = self.cur
        if self.overlay:
            if press and now - self.overlay_t > 0.35:
                if self.overlay == "surat" and not self.letter_read:
                    self.letter_read = True
                    self._kilau(self.pt(0.352, 0.48), 16)
                    self.sfx("bintang")
                self.overlay = None
            press = False
        if self.panel_t is not None and not self.panel_open and now - self.panel_t > 1.35:
            self.panel_open = True
            self._kilau(self.pt(0.51, 0.31), 22)
            self.sfx("buka")
        if self.drag is not None:
            k = self.drag["kind"]
            if not self.pinch:
                self._lepas(now)
            elif k == "karpet" and cur is not None:
                lim0, lim1 = -0.05 * self.w, 0.33 * self.w
                self.rug_dx = min(lim1, max(lim0, self.drag["dx0"] + (cur[0] - self.drag["x0"]) * GAIN_KARPET))
                if not self.rug_moved and self.rug_dx >= GESER_KARPET * self.w:
                    self.rug_moved = True
                    self._kilau(self.pt(0.40, 0.80), 24)
                    self._toast("Ada sesuatu di bawah karpet!", (120, 255, 255))
                    self.sfx("bintang")
            elif k == "dial":
                self._putar(now)
        elif press and cur is not None:
            aim = self._sasaran(now)
            if not self._di_tombol(aim):
                self._tekan(self._kena(aim), now)
        if self.drag is None or self.drag["kind"] == "barang":
            self.hover = None if (cur is None or self.overlay or self.hand is None) else self._kena(cur)
            if self.drag is not None and self.hover != "panel":
                self.hover = None
        else:
            self.hover = self.drag["kind"]
        if self.drag is None or self.drag["kind"] != "dial":  # tombol kembali lurus ke angka terdekat
            self.dial += (round(self.dial) - self.dial) * 0.25
        if self.obeng == "terbang" and now - self.fly_t >= 0.5:
            self.obeng = "tas"
            self.inv.append("obeng")
            sx0, sy0, sx1, sy1 = self._slot(0)
            self._kilau(((sx0 + sx1) / 2, (sy0 + sy1) / 2), 10)
        if self.safe_flash is not None and now - self.safe_flash > 0.9:
            self.safe_flash = None
            self.safe_in = []
        if self.kp_flash is not None and now - self.kp_flash > 0.9:
            self.kp_flash = None
            self.kp_in = []
        if self.safe_t is not None and self.door_t is None:
            self._jari(now)
        visible = (not self.light_on) and self.wire_t is not None
        if visible:
            if self.uv_t is None:
                self.uv_t = now
            elif not self.uv_seen and now - self.uv_t > 1.0:
                self.uv_seen = True
                for sym, dg, sp, col in self.uv:
                    x, y, _ = TITIK_UV[sp]
                    self._kilau(self.pt(x, y), 10, col)
                self.sfx("bintang")
        else:
            self.uv_t = None
        st = self.langkah()
        if st != self.step_prev:
            self.step_prev, self.step_t = st, now
            self.hint_text = None

    def _tekan(self, hit, now):
        if hit is None:
            return
        kind = hit[0] if isinstance(hit, tuple) else hit
        if hit == "tas" and self.inv:
            self.drag = {"kind": "barang", "item": self.inv[0]}
            self.sfx("tarik")
        elif hit == "dial":
            self.drag = {"kind": "dial"}
            self.dial_since = now
            self.sfx("pilih")
        elif hit == "kartu":
            self.overlay, self.overlay_t = "kartu", now
            self.sfx("buka")
        elif hit == "saklar":
            self.light_on = not self.light_on
            self.sfx("pilih")
            if not self.light_on:
                if self.wire_t is None:
                    self._toast("Gelap gulita... belum ada yang terlihat. Nyalakan lagi lampunya", (255, 200, 150))
                else:
                    self._toast("Wah! Ada angka bercahaya di ruangan!", (255, 140, 255))
        elif hit == "keypad":
            if self.safe_t is None:
                self._toast("Keypad pintu butuh kode 3 angka. Kodenya belum ketemu", (255, 220, 160))
            else:
                self._toast("Masukkan kode dengan JUMLAH JARI, tidak perlu mencubit", (120, 255, 255))
        elif kind == "kabel":
            if self.wire_t is None:
                t = self.tiles[hit[1]]
                t["rot"] += 1
                self.sfx("tarik")
                self.powered, done = aliran(self.tiles, self.rs, self.rt)
                if done:
                    self.wire_t = now
                    self.sfx("petir")
                    self._toast("LISTRIK MENGALIR! Lampu UV menyala", (255, 140, 255))
                    for (r, c) in self.powered:
                        self._kilau(self._tile_c(r * KOLOM + c), 6, (60, 230, 255))
        elif hit == "panel":
            if self.panel_t is None:
                msg = ("Seret OBENG dari tas ke panel ini" if "obeng" in self.inv
                       else "Panel dikunci 4 sekrup. Butuh alat!")
                self._toast(msg, (255, 220, 160))
        elif hit == "pintu":
            self._toast("Pintu terkunci rapat. Keypad di sebelahnya butuh kode", (255, 220, 160))
            self.sfx("salah")
        elif hit == "surat":
            self.overlay, self.overlay_t = "surat", now
            self.sfx("buka")
        elif hit == "obeng":
            self.obeng, self.fly_t = "terbang", now
            self.sfx("tangkap")
        elif hit == "karpet":
            self.drag = {"kind": "karpet", "x0": self.cur[0], "dx0": self.rug_dx}
            self.sfx("tarik")
        elif hit == "brankas":
            self._toast("Brankas terkunci. Cubit TOMBOL PUTAR-nya" if self.safe_t is None else "Brankasnya sudah terbuka",
                        (255, 220, 160))
        elif hit == "cermin":
            self._toast("Itu kamu! Ayo cari jalan keluar", (200, 255, 200))
        elif hit == "rak":
            self._toast(self.rng.choice(["Buku-buku penemuan Kakek: 'Mesin Waktu (gagal)'",
                                         "'1001 Cara Membuat Robot Kucing'", "Debunya tebal sekali... hatsyi!"]),
                        (220, 220, 220))

    def _lepas(self, now):
        d, self.drag = self.drag, None
        if d["kind"] == "barang":
            if (d["item"] == "obeng" and self.panel_t is None and self.cur is not None
                    and self._di_rect(self.cur, PANEL, 0.02)):
                self.inv.remove("obeng")
                self.obeng = "dipakai"
                self.panel_t = now
                self.sfx("rusak")
                self._toast("Sekrupnya diputar keluar...", (200, 255, 200))
            else:
                self.sfx("lepas")
        elif d["kind"] == "karpet":
            self.sfx("taruh")

    def _putar(self, now):
        if self.safe_t is not None:
            return
        self.dial += self.dang * GAIN_PUTAR / 36.0
        dg = int(round(self.dial)) % 10
        if dg != self.dial_digit:
            self.dial_digit, self.dial_since, self.dial_armed = dg, now, True
            if now - self.dial_tick > 0.09:
                self.sfx("goyang")
                self.dial_tick = now
        elif self.dial_armed and self.safe_flash is None and now - self.dial_since >= TAHAN_ANGKA:
            self.safe_in.append(dg)
            self.dial_armed = False
            self.sfx("taruh")
            if len(self.safe_in) == 3:
                if self.safe_in == self.safe_code:
                    self.safe_t = now
                    self.drag = None
                    self.sfx("buka")
                    self._toast("KLIK! Brankas terbuka", (120, 255, 140))
                    self._kilau(self.pt(0.88, 0.70), 26)
                else:
                    self.safe_flash = now
                    self.sfx("salah")
                    self._toast("SALAH! Periksa lagi urutan simbolnya", (90, 90, 255))

    def _jari(self, now):
        """Jumlah jari = angka keypad. Hanya dihitung kalau telapak ada di atas KEYPAD besar dan tangan diam,
        supaya telapak terbuka biasa (5 jari) tidak ikut terketik."""
        p = self.hand
        self.palm = None if p is None else ((p[0][0] + p[9][0]) / 2, (p[0][1] + p[9][1]) / 2)
        self.kp_zona = self.palm is not None and self._di_rect(self.palm, KEYPAD_BESAR, 0.035)
        n = sum(jari.fingers_up(p)) if (self.kp_zona and self.ratio >= CUBIT_BUKA) else 0
        if n and n == self.kp_n and self.kp_anchor is not None and dist(p[0], self.kp_anchor) > GERAK_JARI * self.h:
            self.kp_since, self.kp_anchor = now, p[0]   # tangan masih bergerak: mulai hitung lagi
        if n != self.kp_n:
            self.kp_n, self.kp_since = n, now
            self.kp_anchor = p[0] if n else None
            if n != self.kp_block:
                self.kp_block = None
        if self.kp_flash is None and 1 <= n <= 5 and n != self.kp_block and now - self.kp_since >= TAHAN_JARI:
            self.kp_in.append(n)
            self.kp_block = n
            self.sfx("pilih")
            if len(self.kp_in) == 3:
                if self.kp_in == self.door_code:
                    self.door_t = now
                    self.state = "kabur"
                    self.overlay = None
                    self.drag = None
                    self.sfx("buka")
                    self._toast("PINTU TERBUKA!", (120, 255, 140))
                else:
                    self.kp_flash = now
                    self.sfx("salah")
                    self._toast("Kode salah! Hitung lagi jari di kartu", (90, 90, 255))

    # ----------------------------------------------------------- geometri & tabrakan
    def pt(self, x, y):
        return (x * self.w, y * self.h)

    def P(self, x, y):
        return (int(round(x * self.w)), int(round(y * self.h)))

    def _di_rect(self, pt, r, m=0.0):
        return (r[0] - m) * self.w <= pt[0] <= (r[2] + m) * self.w and (r[1] - m) * self.h <= pt[1] <= (r[3] + m) * self.h

    def _karpet_q(self):
        return [(x * self.w + self.rug_dx, y * self.h) for x, y in KARPET]

    def _di_karpet(self, pt):
        q = np.array(self._karpet_q(), np.float32)
        return cv2.pointPolygonTest(q, (float(pt[0]), float(pt[1])), False) >= 0

    def _grid(self):
        x0, y0, x1, y1 = PANEL
        X0, Y0 = x0 * self.w, y0 * self.h
        pw, ph = (x1 - x0) * self.w, (y1 - y0) * self.h
        ml, mr, mt, mb = 0.17 * pw, 0.07 * pw, 0.16 * ph, 0.06 * ph
        ts = min((pw - ml - mr) / KOLOM, (ph - mt - mb) / BARIS)
        gx = X0 + ml + (pw - ml - mr - ts * KOLOM) / 2
        gy = Y0 + mt + (ph - mt - mb - ts * BARIS) / 2
        return gx, gy, ts

    def _tile_c(self, i):
        gx, gy, ts = self._grid()
        r, c = divmod(i, KOLOM)
        return (gx + (c + 0.5) * ts, gy + (r + 0.5) * ts)

    def _slot(self, i):
        x0, y0, x1, y1 = TAS
        X0, Y0, X1, Y1 = x0 * self.w, y0 * self.h, x1 * self.w, y1 * self.h
        sz = (Y1 - Y0) * 0.78
        lab = 0.2 * (X1 - X0)
        gap = (X1 - X0 - lab - JUMLAH_SLOT * sz) / (JUMLAH_SLOT + 1)
        sx = X0 + lab + gap + i * (sz + gap)
        sy = (Y0 + Y1) / 2 - sz / 2
        return (sx, sy, sx + sz, sy + sz)

    def _dial_c(self):
        return (DIAL[0] * self.w, DIAL[1] * self.h), DIAL[2] * self.w

    def _kena(self, pt):
        """Benda di bawah kursor (yang paling depan)."""
        x, y = pt
        if self.inv:
            sx0, sy0, sx1, sy1 = self._slot(0)
            sz = sx1 - sx0
            if sx0 - 0.5 * sz <= x <= sx1 + 0.5 * sz and sy0 - 0.9 * sz <= y <= sy1 + 0.3 * sz:
                return "tas"
        if self.safe_t is None:
            c, r = self._dial_c()
            if dist(pt, c) < r * 1.45:
                return "dial"
        elif self._di_rect(pt, KARTU_DALAM, 0.01):
            return "kartu"
        if self._di_rect(pt, BRANKAS, 0.005):
            return "brankas"
        if self._di_rect(pt, SAKLAR, 0.012):
            return "saklar"
        if self._di_rect(pt, KEYPAD, 0.006):
            return "keypad"
        if self.panel_open:
            gx, gy, ts = self._grid()
            c, r = int((x - gx) // ts), int((y - gy) // ts)
            if 0 <= r < BARIS and 0 <= c < KOLOM:
                return ("kabel", r * KOLOM + c)
        if self._di_rect(pt, PANEL, 0.005):
            return "panel"
        if self._di_rect(pt, PINTU):
            return "pintu"
        if self._di_rect(pt, SURAT, 0.012):
            return "surat"
        if self.obeng == "lantai" and self._obeng_terlihat():
            ox, oy = self.pt(*OBENG_POS)
            if abs(x - ox) < 0.05 * self.w and abs(y - oy) < 0.045 * self.h:
                return "obeng"
        if self._di_karpet(pt):
            return "karpet"
        if self._di_rect(pt, CERMIN):
            return "cermin"
        if self._di_rect(pt, RAK):
            return "rak"
        return None

    def _obeng_terlihat(self):
        ox, oy = self.pt(*OBENG_POS)
        return not any(self._di_karpet((ox + dx * self.w, oy)) for dx in (-0.03, 0, 0.03))

    def _di_mulai(self, pt):
        return abs(pt[0] - 0.5 * self.w) < 0.11 * self.w and abs(pt[1] - 0.715 * self.h) < 0.06 * self.h

    # ----------------------------------------------------------- efek
    def _kilau(self, c, n, color=(80, 230, 255)):
        for _ in range(n):
            a, sp = random.uniform(0, 6.3), random.uniform(0.05, 0.22) * self.h
            self.parts.append([c[0], c[1], math.cos(a) * sp, math.sin(a) * sp - 0.05 * self.h, random.uniform(0.5, 1.0),
                               0.0, color, random.uniform(5, 11) * ui_scale(self.w), "kilau"])

    def _konfeti(self, n):
        cols = [(60, 60, 235), (60, 200, 250), (230, 160, 60), (90, 210, 90), (200, 90, 220)]
        for _ in range(n):
            x = random.uniform(0.62, 0.82) * self.w
            self.parts.append([x, 0.42 * self.h, random.uniform(-0.25, 0.25) * self.h, -random.uniform(0.3, 0.75) * self.h,
                               random.uniform(1.4, 2.4), 0.0, random.choice(cols), random.uniform(6, 12) * ui_scale(self.w),
                               "konfeti"])

    def _toast(self, msg, color=(255, 255, 255)):
        self.toasts = [t for t in self.toasts if t[0] != msg][-1:] + [(msg, self._now, color)]

    def _update_fx(self, now, dt):
        keep = []
        for p in self.parts:
            p[5] += dt
            if p[5] > p[4]:
                continue
            g = 0.45 if p[8] == "konfeti" else 0.12
            p[2] *= 0.985
            p[3] += g * self.h * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            keep.append(p)
        self.parts = keep[-260:]
        self.toasts = [t for t in self.toasts if now - t[1] < 3.2]
        for m in self.motes:
            m[2] += dt * 0.4 * m[3]
            m[1] -= dt * 0.006 * m[3]
            if m[1] < 0.14:
                m[1] = 0.62
        if self.state == "kabur" and self.door_t is not None and now - self.door_t < 1.6 and random.random() < 0.5:
            self._konfeti(4)

    # ----------------------------------------------------------- gambar: ruangan tetap (dibuat sekali per ukuran)
    def _siapkan(self, w, h):
        if self._size == (w, h):
            return
        self._size = (w, h)
        self.w, self.h = w, h
        base = self._buat_ruang(w, h)
        q = 4
        sw, sh = max(8, w // q), max(8, h // q)

        def blur_up(layer, sigma):
            g = cv2.GaussianBlur(layer, (0, 0), sigma)
            return cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR)

        # lampu menyala: cahaya hangat dari bohlam + kerucut cahaya ke meja
        G = np.zeros((sh, sw), np.float32)
        bx, by = LAMPU_POS
        cv2.circle(G, (int(bx * sw), int(by * sh)), max(2, int(0.035 * sw)), 1.0, -1)
        cone = np.array([(bx * sw - 0.015 * sw, by * sh), (bx * sw + 0.015 * sw, by * sh), ((bx + 0.20) * sw, 0.70 * sh),
                         ((bx - 0.14) * sw, 0.70 * sh)], np.int32)
        C = np.zeros_like(G)
        cv2.fillPoly(C, [cone], 0.32)
        warm = blur_up(G, 0.05 * sw) * 1.4 + blur_up(C, 0.03 * sw) + 0.06
        lit = base.astype(np.float32) * (0.82 + 0.5 * warm[..., None])
        lit += warm[..., None] * np.array([18, 60, 110], np.float32)
        self._bg["lit"] = np.clip(lit, 0, 255).astype(np.uint8)

        # gelap: cahaya bulan dari jendela
        moon = np.zeros((sh, sw), np.float32)
        win = [lw(1.12, 0.22), lw(1.42, 0.22), lw(1.42, 0.55), lw(1.12, 0.55)]
        cv2.fillPoly(moon, [np.array([(x * sw, y * sh) for x, y in win], np.int32)], 1.0)
        spill = [lw(1.12, 0.55), lw(1.42, 0.55), (0.42, 0.98), (0.62, 0.86)]
        cv2.fillPoly(moon, [np.array([(x * sw, y * sh) for x, y in spill], np.int32)], 0.35)
        moon = blur_up(moon, 0.02 * sw)
        for key in ("dark", "uv"):
            mul, add = LAMPU[key]
            d = base.astype(np.float32) * np.array(mul, np.float32) + np.array(add, np.float32)
            d += moon[..., None] * np.array([70, 45, 25], np.float32)
            if key == "uv":
                U = np.zeros((sh, sw), np.float32)
                tx0, ty0, tx1, ty1 = TABUNG
                cv2.rectangle(U, (int(tx0 * sw), int(ty0 * sh)), (int(tx1 * sw), int(ty1 * sh)), 1.0, -1)
                ucone = np.array([(tx0 * sw, ty1 * sh), (tx1 * sw, ty1 * sh), (0.86 * sw, 0.98 * sh), (0.14 * sw, 0.98 * sh)],
                                 np.int32)
                U2 = np.zeros_like(U)
                cv2.fillPoly(U2, [ucone], 0.22)
                uvl = blur_up(U, 0.04 * sw) * 1.6 + blur_up(U2, 0.06 * sw)
                d += uvl[..., None] * np.array([150, 30, 110], np.float32)
                # kertas & kapur berpendar di bawah UV
                sx0, sy0 = self.P(SURAT[0], SURAT[1])
                sx1, sy1 = self.P(SURAT[2], SURAT[3])
                d[sy0:sy1, sx0:sx1] += np.array([90, 40, 70], np.float32)
            self._bg[key] = np.clip(d, 0, 255).astype(np.uint8)

        # kaca cermin: masker lengkung atas
        X0, Y0, X1, Y1 = CERMIN
        ft = 0.008 * w
        gx0, gy0 = int(X0 * w + ft), int(Y0 * h + ft)
        gx1, gy1 = int(X1 * w - ft), int(Y1 * h - ft)
        gw, gh = gx1 - gx0, gy1 - gy0
        m = np.zeros((gh, gw), np.uint8)
        rad = gw // 2
        cv2.rectangle(m, (0, rad), (gw, gh), 255, -1)
        cv2.circle(m, (gw // 2, rad), rad, 255, -1, A)
        self._kaca = (gx0, gy0, gx1, gy1)
        self._kaca_m = m
        shine = np.zeros((gh, gw, 3), np.uint8)
        cv2.fillPoly(shine, [np.array([(int(gw * 0.12), gh), (int(gw * 0.34), gh), (int(gw * 0.95), int(gh * 0.12)),
                                       (int(gw * 0.78), 0)], np.int32)], (34, 34, 34), A)
        self._kaca_kilap = cv2.GaussianBlur(shine, (0, 0), max(1.0, gw * 0.03))
        # sprite cahaya kecil (ditambahkan)
        self._glow_bulb = self._glow((70, 170, 255), int(0.045 * w))
        self._glow_uv = self._glow((255, 70, 200), int(0.07 * w), sy=0.35)
        self._glow_exit = self._glow((90, 255, 120), int(0.04 * w), sy=0.6)
        self._uv_spr = {}

    def _glow(self, color, r, sy=1.0):
        r = max(4, r)
        g = np.zeros((int(2 * r * sy) + 1, 2 * r + 1, 3), np.float32)
        yy, xx = np.mgrid[0:g.shape[0], 0:g.shape[1]]
        d = np.sqrt(((xx - r) / r) ** 2 + ((yy - g.shape[0] / 2) / max(1, r * sy)) ** 2)
        k = np.clip(1 - d, 0, 1) ** 2
        return (k[..., None] * np.array(color, np.float32)).astype(np.uint8)

    def _tambah(self, img, spr, c, k=1.0):
        h, w = img.shape[:2]
        sh, sw = spr.shape[:2]
        x0, y0 = int(c[0] - sw / 2), int(c[1] - sh / 2)
        ax0, ay0, ax1, ay1 = max(0, x0), max(0, y0), min(w, x0 + sw), min(h, y0 + sh)
        if ax1 <= ax0 or ay1 <= ay0:
            return
        roi = img[ay0:ay1, ax0:ax1]
        part = spr[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0]
        if k >= 0.999:
            cv2.add(roi, part, dst=roi)
        else:
            cv2.addWeighted(roi, 1.0, part, k, 0, dst=roi)

    def _buat_ruang(self, w, h):
        s = ui_scale(w)
        rng = random.Random(5)
        P = lambda x, y: (int(round(x * w)), int(round(y * h)))
        arr = lambda pts: np.array([P(*q) for q in pts], np.int32)
        X0, Y0, X1, Y1 = DIND
        img = np.zeros((h, w, 3), np.uint8)

        def isi(layer, pts):
            m = np.zeros((h, w), np.uint8)
            cv2.fillPoly(m, [arr(pts)], 255)
            cv2.copyTo(layer, m, img)

        lt = lambda k: max(1, int(k * s))
        # langit-langit kayu
        L = np.full((h, w, 3), (38, 58, 88), np.uint8)
        for i in range(-16, 17):
            xb = 0.5 + i * 0.04
            cv2.line(L, P(xb, Y0), P(0.5 + (xb - 0.5) * 1.4035, 0), (27, 43, 66), lt(3), A)
        for y in (0.035, 0.08):
            cv2.line(L, P(0, y), P(1, y), (22, 34, 54), lt(9), A)
        isi(L, [(0.086, 0), (0.914, 0), (X1, Y0), (X0, Y0)])
        # dinding samping (kertas dinding + panel kayu bawah)
        L = np.full((h, w, 3), (78, 102, 84), np.uint8)
        for side in (lw, rw):
            for t in np.arange(1.0, 1.75, 0.05):
                cv2.line(L, P(*side(t, 0)), P(*side(t, 1)), (86, 113, 93), lt(5 * t), A)
            cv2.fillPoly(L, [arr([side(1, 0.733), side(1.8, 0.733), side(1.8, 1.0), side(1, 1.0)])], (40, 70, 112), A)
            for t in np.arange(1.0, 1.8, 0.11):
                cv2.line(L, P(*side(t, 0.76)), P(*side(t, 0.94)), (30, 54, 90), lt(3), A)
            cv2.line(L, P(*side(1, 0.733)), P(*side(1.8, 0.733)), (28, 50, 84), lt(8), A)
            cv2.fillPoly(L, [arr([side(1, 0.962), side(1.8, 0.962), side(1.8, 1.0), side(1, 1.0)])], (26, 44, 74), A)
        isi(L, [(0, 0), (0.086, 0), (X0, Y0), (X0, Y1), (0, 0.807)])
        isi(L, [(1, 0), (0.914, 0), (X1, Y0), (X1, Y1), (1, 0.807)])
        # dinding belakang
        L = np.full((h, w, 3), (96, 128, 104), np.uint8)
        x, i = X0, 0
        while x < X1:
            if i % 2 == 0:
                cv2.rectangle(L, P(x, Y0), P(x + 0.011, 0.50), (104, 138, 112), -1)
            x += 0.022
            i += 1
        for k, yy in enumerate(np.arange(Y0 + 0.03, 0.49, 0.06)):
            for xx in np.arange(X0 + 0.011, X1, 0.044):
                cv2.circle(L, P(xx + (0.022 if k % 2 else 0), yy), lt(3), (84, 114, 92), -1, A)
        cv2.rectangle(L, P(X0, 0.50), P(X1, Y1), (42, 74, 118), -1)
        for k in range(9):
            xa = X0 + (X1 - X0) * k / 9 + 0.008
            xb = X0 + (X1 - X0) * (k + 1) / 9 - 0.008
            cv2.rectangle(L, P(xa, 0.515), P(xb, 0.610), (34, 62, 102), lt(3))
            cv2.line(L, P(xa, 0.611), P(xb, 0.611), (58, 94, 142), lt(2), A)
        cv2.rectangle(L, P(X0, 0.493), P(X1, 0.507), (28, 52, 88), -1)
        cv2.rectangle(L, P(X0, 0.618), P(X1, Y1), (26, 44, 74), -1)
        isi(L, [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)])
        # lantai papan kayu
        L = np.full((h, w, 3), (56, 96, 148), np.uint8)
        xs = np.arange(-1.3, 2.3, 0.032)
        for i in range(len(xs) - 1):
            a, b = xs[i], xs[i + 1]
            tone = rng.uniform(-16, 12)
            col = tuple(int(np.clip(c + tone * k, 0, 255)) for c, k in zip((56, 96, 148), (0.5, 0.8, 1.0)))
            q = [P(a, Y1), P(b, Y1), P(0.5 + (b - 0.5) * 2.5, 1.0), P(0.5 + (a - 0.5) * 2.5, 1.0)]
            cv2.fillPoly(L, [np.array(q, np.int32)], col)
            cv2.line(L, q[0], q[3], (34, 60, 98), lt(2), A)
            for k in range(1, 10):
                if rng.random() < 0.4:
                    y = Y1 + (1 - Y1) * (k / 10) ** 1.5
                    tt = (y - VP[1]) / 0.24
                    cv2.line(L, P(0.5 + (a - 0.5) * tt, y), P(0.5 + (b - 0.5) * tt, y), (36, 62, 100), lt(2), A)
        yy = np.linspace(0, 1, h, dtype=np.float32)
        f = np.clip(0.70 + 0.30 * (yy - Y1) / (1 - Y1), 0.70, 1.0)
        L = (L * f[:, None, None]).astype(np.uint8)
        isi(L, [(X0, Y1), (X1, Y1), (1, 0.807), (1, 1), (0, 1), (0, 0.807)])
        # sudut ruangan (garis gelap)
        for a, b in (((X0, Y0), (X0, Y1)), ((X1, Y0), (X1, Y1)), ((X0, Y1), (X1, Y1)), ((X0, Y1), (0, 0.807)),
                     ((X1, Y1), (1, 0.807)), ((X0, Y0), (0.086, 0)), ((X1, Y0), (0.914, 0)), ((X0, Y0), (X1, Y0))):
            cv2.line(img, P(*a), P(*b), (20, 30, 40), lt(3), A)

        self._jendela(img, P, arr, lt, rng)
        self._dinding_kanan(img, P, arr, lt)
        self._rak(img, P, arr, lt, rng)
        self._meja(img, P, arr, lt)
        # bingkai cermin
        cx0, cy0, cx1, cy1 = CERMIN
        gw = (cx1 - cx0) * w
        rad = int(gw / 2)
        cxp = int((cx0 + cx1) / 2 * w)
        for k, col in ((0, (25, 80, 120)), (0.004, (40, 160, 215)), (0.0065, (30, 120, 175))):
            e = int(k * w)
            top = int(cy0 * h) + rad
            cv2.circle(img, (cxp, top), rad - e, col, -1, A)
            cv2.rectangle(img, (int(cx0 * w) + e, top), (int(cx1 * w) - e, int(cy1 * h) - e), col, -1)
        for a in range(0, 180, 30):
            ra = math.radians(180 + a)
            cv2.circle(img, (int(cxp + math.cos(ra) * (rad - 0.0035 * w)), int(cy0 * h + rad + math.sin(ra) * (rad - 0.0035 * w))),
                       lt(3), (90, 220, 250), -1, A)
        # panel listrik: kotak luar
        px0, py0 = P(PANEL[0], PANEL[1])
        px1, py1 = P(PANEL[2], PANEL[3])
        cv2.rectangle(img, (px0 + lt(8), py0 + lt(10)), (px1 + lt(8), py1 + lt(10)), (40, 52, 46), -1)
        cv2.rectangle(img, (px0, py0), (px1, py1), (70, 74, 78), -1)
        cv2.rectangle(img, (px0, py0), (px1, py1), (30, 32, 36), lt(3))
        # tabung lampu UV
        tx0, ty0 = P(TABUNG[0] - 0.006, TABUNG[1] - 0.006)
        tx1, ty1 = P(TABUNG[2] + 0.006, TABUNG[3] + 0.006)
        cv2.rectangle(img, (tx0, ty0), (tx1, ty1), (50, 50, 56), -1)
        cv2.rectangle(img, (tx0, ty0), (tx1, ty1), (25, 25, 30), lt(2))
        # pintu
        self._pintu(img, P, arr, lt)
        # lampu gantung
        bx, by = LAMPU_POS
        cv2.line(img, P(bx, 0), P(bx, by - 0.024), (30, 30, 30), lt(3), A)
        cv2.fillPoly(img, [arr([(bx - 0.016, by - 0.024), (bx + 0.016, by - 0.024), (bx + 0.03, by - 0.002),
                                (bx - 0.03, by - 0.002)])], (50, 92, 52), A)
        cv2.circle(img, P(bx, by + 0.002), lt(9), (190, 235, 250), -1, A)
        # vinyet
        yy, xx = np.mgrid[0:h:4, 0:w:4].astype(np.float32)
        d = ((xx / w - 0.5) / 0.62) ** 2 + ((yy / h - 0.48) / 0.62) ** 2
        v = np.clip(1.08 - 0.45 * d, 0.45, 1.05)
        v = cv2.resize(v, (w, h), interpolation=cv2.INTER_LINEAR)
        return np.clip(img.astype(np.float32) * v[..., None], 0, 255).astype(np.uint8)

    def _jendela(self, img, P, arr, lt, rng):
        win = [lw(1.12, 0.22), lw(1.42, 0.22), lw(1.42, 0.55), lw(1.12, 0.55)]
        cv2.fillPoly(img, [arr(win)], (92, 44, 20), A)
        q = [win[1], win[0], win[3], win[2]]  # kiri atas, kanan atas, kanan bawah, kiri bawah (di layar)
        for _ in range(26):
            x, y = quad_pt(q, rng.random(), rng.random() * 0.9)
            cv2.circle(img, P(x, y), lt(rng.choice((1, 1, 2))), (240, 240, 255), -1, A)
        mx, my = quad_pt(q, 0.62, 0.3)
        cv2.circle(img, P(mx, my), lt(20), (190, 235, 245), -1, A)
        cv2.circle(img, P(mx + 0.005, my - 0.006), lt(17), (92, 44, 20), -1, A)
        for a, b in ((win[0], win[1]), (win[1], win[2]), (win[2], win[3]), (win[3], win[0])):
            cv2.line(img, P(*a), P(*b), (40, 72, 112), lt(10), A)
        cv2.line(img, P(*lerp(win[0], win[1], 0.5)), P(*lerp(win[3], win[2], 0.5)), (40, 72, 112), lt(6), A)
        cv2.line(img, P(*lerp(win[0], win[3], 0.5)), P(*lerp(win[1], win[2], 0.5)), (40, 72, 112), lt(6), A)
        cv2.line(img, P(*lw(1.10, 0.565)), P(*lw(1.45, 0.565)), (34, 60, 96), lt(12), A)
        for t0, t1 in ((1.04, 1.13), (1.41, 1.50)):
            cur = [lw(t0, 0.18), lw(t1, 0.18), lw(t1, 0.66), lw(t0, 0.66)]
            cv2.fillPoly(img, [arr(cur)], (44, 40, 128), A)
            for k in range(1, 4):
                tt = t0 + (t1 - t0) * k / 4
                cv2.line(img, P(*lw(tt, 0.19)), P(*lw(tt, 0.65)), (32, 28, 96), lt(3), A)
        cv2.line(img, P(*lw(1.02, 0.18)), P(*lw(1.52, 0.18)), (40, 110, 160), lt(6), A)
        # cetak biru di dinding kiri depan
        bp = [lw(1.56, 0.27), lw(1.70, 0.27), lw(1.70, 0.52), lw(1.56, 0.52)]
        cv2.fillPoly(img, [arr(bp)], (150, 92, 32), A)
        qb = [bp[1], bp[0], bp[3], bp[2]]
        for k in range(1, 6):
            cv2.line(img, P(*quad_pt(qb, k / 6, 0.04)), P(*quad_pt(qb, k / 6, 0.96)), (175, 120, 60), 1, A)
        pts = [quad_pt(qb, 0.5 + 0.28 * math.cos(a), 0.42 + 0.22 * math.sin(a)) for a in np.linspace(0, 6.28, 24)]
        cv2.polylines(img, [arr(pts)], True, (235, 225, 210), lt(2), A)
        cv2.line(img, P(*quad_pt(qb, 0.2, 0.8)), P(*quad_pt(qb, 0.8, 0.8)), (235, 225, 210), lt(2), A)
        cv2.polylines(img, [arr(bp)], True, (230, 220, 210), lt(2), A)

    def _dinding_kanan(self, img, P, arr, lt):
        board = [rw(1.12, 0.24), rw(1.42, 0.24), rw(1.42, 0.50), rw(1.12, 0.50)]
        cv2.fillPoly(img, [arr(board)], (48, 86, 130), A)
        cv2.polylines(img, [arr(board)], True, (28, 50, 80), lt(4), A)
        q = [board[0], board[1], board[2], board[3]]
        for i in range(1, 8):
            for j in range(1, 6):
                cv2.circle(img, P(*quad_pt(q, i / 8, j / 6)), lt(2), (30, 58, 92), -1, A)
        # kunci inggris, palu, gergaji (siluet)
        cv2.line(img, P(*quad_pt(q, 0.18, 0.2)), P(*quad_pt(q, 0.18, 0.8)), (150, 150, 160), lt(9), A)
        cv2.circle(img, P(*quad_pt(q, 0.18, 0.18)), lt(13), (150, 150, 160), lt(6), A)
        cv2.line(img, P(*quad_pt(q, 0.45, 0.25)), P(*quad_pt(q, 0.45, 0.85)), (40, 90, 150), lt(9), A)
        cv2.line(img, P(*quad_pt(q, 0.36, 0.22)), P(*quad_pt(q, 0.54, 0.22)), (110, 110, 120), lt(14), A)
        saw = [quad_pt(q, 0.66, 0.2), quad_pt(q, 0.88, 0.25), quad_pt(q, 0.88, 0.75), quad_pt(q, 0.66, 0.85)]
        cv2.fillPoly(img, [arr(saw)], (175, 175, 182), A)
        cv2.line(img, P(*quad_pt(q, 0.62, 0.18)), P(*quad_pt(q, 0.62, 0.88)), (40, 60, 140), lt(9), A)
        # jam dinding
        c = rw(1.6, 0.2)
        cv2.ellipse(img, P(*c), (lt(26), lt(34)), 0, 0, 360, (40, 70, 110), -1, A)
        cv2.ellipse(img, P(*c), (lt(21), lt(28)), 0, 0, 360, (215, 230, 235), -1, A)
        cv2.line(img, P(*c), (P(*c)[0], P(*c)[1] - lt(20)), (30, 30, 30), lt(3), A)
        cv2.line(img, P(*c), (P(*c)[0] + lt(11), P(*c)[1] + lt(4)), (30, 30, 30), lt(3), A)

    def _rak(self, img, P, arr, lt, rng):
        x0, y0, x1, y1 = RAK
        cv2.fillPoly(img, [arr(RAK_SISI)], (28, 48, 80), A)
        cv2.rectangle(img, P(x0, y0), P(x1, y1), (36, 64, 104), -1)
        cv2.rectangle(img, P(x0 + 0.006, y0 + 0.012), P(x1 - 0.006, y1 - 0.02), (22, 36, 60), -1)
        cols = [(50, 50, 150), (60, 120, 60), (140, 80, 40), (40, 140, 190), (120, 60, 120), (150, 140, 120),
                (40, 90, 170)]
        n = 5
        for k in range(n):
            sy0 = y0 + 0.012 + (y1 - y0 - 0.032) * k / n
            sy1 = y0 + 0.012 + (y1 - y0 - 0.032) * (k + 1) / n
            xx = x0 + 0.008
            while xx < x1 - 0.012:
                bw = rng.uniform(0.0045, 0.0085)
                if xx + bw > x1 - 0.008:
                    break
                bh = (sy1 - sy0) * rng.uniform(0.62, 0.9)
                col = rng.choice(cols)
                if rng.random() < 0.1:  # buku miring
                    pts = [(xx, sy1 - 0.004), (xx + bw, sy1 - 0.004), (xx + bw + 0.012, sy1 - bh), (xx + 0.012, sy1 - bh)]
                    cv2.fillPoly(img, [arr(pts)], col, A)
                    xx += bw + 0.013
                    continue
                cv2.rectangle(img, P(xx, sy1 - 0.004 - bh), P(xx + bw, sy1 - 0.004), col, -1)
                cv2.line(img, P(xx + bw * 0.5, sy1 - bh + 0.01), P(xx + bw * 0.5, sy1 - bh + 0.02),
                         tuple(min(255, c + 60) for c in col), lt(2), A)
                xx += bw + 0.0012
            cv2.rectangle(img, P(x0 + 0.004, sy1 - 0.004), P(x1 - 0.004, sy1 + 0.004), (40, 70, 112), -1)
        cv2.rectangle(img, P(x0, y0), P(x1, y1), (20, 34, 56), lt(3))

    def _meja(self, img, P, arr, lt):
        cv2.fillPoly(img, [arr([(0.27, MEJA_KAKI + 0.004), (0.51, MEJA_KAKI + 0.004), (0.53, MEJA_KAKI + 0.03),
                                (0.25, MEJA_KAKI + 0.03)])], (30, 52, 86), A)  # bayangan
        for x in (0.278, 0.497):
            cv2.rectangle(img, P(x, 0.55), P(x + 0.009, MEJA_KAKI), (30, 56, 96), -1)
            cv2.rectangle(img, P(x, 0.55), P(x + 0.009, MEJA_KAKI), (18, 32, 56), lt(2))
        cv2.line(img, P(0.287, 0.64), P(0.497, 0.64), (26, 48, 84), lt(6), A)
        cv2.fillPoly(img, [arr(MEJA_ATAS)], (52, 92, 142), A)
        x0, y0, x1, y1 = MEJA_DEPAN
        cv2.rectangle(img, P(x0, y0), P(x1, y1), (38, 70, 116), -1)
        cv2.rectangle(img, P(x0 + 0.08, y0 + 0.008), P(x0 + 0.15, y1 - 0.008), (30, 56, 96), lt(2))
        cv2.circle(img, P(x0 + 0.115, (y0 + y1) / 2), lt(4), (60, 170, 220), -1, A)
        cv2.rectangle(img, P(x0, y0), P(x1, y1), (20, 36, 62), lt(2))
        # surat (amplop bersegel)
        sx0, sy0, sx1, sy1 = SURAT
        cv2.rectangle(img, P(sx0 + 0.003, sy0 + 0.006), P(sx1 + 0.003, sy1 + 0.004), (36, 64, 100), -1)
        cv2.rectangle(img, P(sx0, sy0), P(sx1, sy1), (200, 232, 242), -1)
        cv2.line(img, P(sx0, sy0), P((sx0 + sx1) / 2, (sy0 + sy1) / 2 + 0.004), (150, 180, 195), lt(2), A)
        cv2.line(img, P(sx1, sy0), P((sx0 + sx1) / 2, (sy0 + sy1) / 2 + 0.004), (150, 180, 195), lt(2), A)
        cv2.rectangle(img, P(sx0, sy0), P(sx1, sy1), (110, 140, 160), lt(2))
        cv2.circle(img, P((sx0 + sx1) / 2, (sy0 + sy1) / 2 + 0.004), lt(7), (40, 40, 170), -1, A)
        # lampu meja, roda gigi, kotak perkakas
        cv2.ellipse(img, P(0.487, 0.509), (lt(16), lt(5)), 0, 0, 360, (40, 60, 40), -1, A)
        cv2.line(img, P(0.487, 0.507), P(0.474, 0.455), (40, 60, 40), lt(5), A)
        cv2.line(img, P(0.474, 0.455), P(0.492, 0.428), (40, 60, 40), lt(5), A)
        cv2.fillPoly(img, [arr([(0.486, 0.420), (0.502, 0.428), (0.497, 0.452), (0.476, 0.441)])], (50, 100, 60), A)
        for (gx, gy, gr) in ((0.403, 0.494, 0.011), (0.421, 0.502, 0.007)):
            c = P(gx, gy)
            r = int(gr * self.w)
            for k in range(10):
                a = k * math.pi / 5
                cv2.line(img, c, (int(c[0] + math.cos(a) * r * 1.25), int(c[1] + math.sin(a) * r * 1.25 * 0.6)),
                         (120, 130, 140), lt(5), A)
            cv2.ellipse(img, c, (r, int(r * 0.6)), 0, 0, 360, (140, 150, 160), -1, A)
            cv2.ellipse(img, c, (max(1, r // 3), max(1, int(r * 0.2))), 0, 0, 360, (60, 60, 70), -1, A)
        cv2.rectangle(img, P(0.437, 0.478), P(0.465, 0.505), (40, 40, 160), -1)
        cv2.rectangle(img, P(0.437, 0.478), P(0.465, 0.505), (20, 20, 90), lt(2))
        cv2.line(img, P(0.444, 0.478), P(0.446, 0.47), (60, 60, 60), lt(3), A)
        cv2.line(img, P(0.446, 0.47), P(0.456, 0.47), (60, 60, 60), lt(3), A)
        cv2.line(img, P(0.456, 0.47), P(0.458, 0.478), (60, 60, 60), lt(3), A)

    def _pintu(self, img, P, arr, lt):
        x0, y0, x1, y1 = PINTU
        cv2.rectangle(img, P(x0 - 0.008, y0 - 0.014), P(x1 + 0.008, y1), (30, 50, 82), -1)
        cv2.rectangle(img, P(x0, y0), P(x1, y1), (48, 88, 140), -1)
        for (a, b, c, d) in ((0.012, 0.03, 0.058, 0.20), (0.072, 0.03, 0.118, 0.20), (0.012, 0.24, 0.058, 0.41),
                             (0.072, 0.24, 0.118, 0.41)):
            cv2.rectangle(img, P(x0 + a, y0 + b), P(x0 + c, y0 + d), (38, 72, 118), -1)
            cv2.rectangle(img, P(x0 + a, y0 + b), P(x0 + c, y0 + d), (28, 54, 92), lt(3))
            cv2.line(img, P(x0 + a, y0 + d), P(x0 + c, y0 + d), (70, 120, 180), lt(2), A)
        cv2.rectangle(img, P(x0, y0), P(x1, y1), (24, 44, 74), lt(3))
        cv2.circle(img, P(x0 + 0.014, 0.44), lt(9), (40, 160, 215), -1, A)
        cv2.circle(img, P(x0 + 0.014, 0.44), lt(9), (20, 90, 140), lt(2), A)
        cv2.rectangle(img, P(x0 + 0.012, 0.455), P(x0 + 0.016, 0.468), (20, 30, 40), -1)
        ex0, ey0, ex1, ey1 = TANDA_KELUAR
        cv2.rectangle(img, P(ex0, ey0), P(ex1, ey1), (60, 150, 40), -1)
        cv2.rectangle(img, P(ex0, ey0), P(ex1, ey1), (30, 80, 20), lt(2))
        sc = 0.42 * ui_scale(self.w)
        tw = cv2.getTextSize("KELUAR", FONT, sc, 1)[0][0]
        cx, cy = P((ex0 + ex1) / 2, (ey0 + ey1) / 2)
        cv2.putText(img, "KELUAR", (cx - tw // 2, cy + int(6 * ui_scale(self.w))), FONT, sc, (235, 255, 235),
                    max(1, int(1.5 * ui_scale(self.w))), A)

    # ----------------------------------------------------------- gambar: tiap frame
    def L(self, c):
        if self.mode == "lit":
            return c
        m, a = LAMPU[self.mode]
        return (int(c[0] * m[0] + a[0]), int(c[1] * m[1] + a[1]), int(c[2] * m[2] + a[2]))

    def draw(self, img, now):
        h, w = img.shape[:2]
        self.w, self.h = w, h
        self._siapkan(w, h)
        self.mode = "lit" if self.light_on else ("uv" if self.wire_t is not None else "dark")
        s = ui_scale(w)
        cam = self._ambil_kamera(img)
        np.copyto(img, self._bg[self.mode])
        self._cermin(img, cam)
        self._lampu(img, now)
        self._panel(img, now)
        self._keypad(img, now)
        self._saklar(img)
        if self.mode == "uv":
            self._angka_uv(img, now)
        if self.door_t is not None:
            self._pintu_buka(img, now)
        self._lantai(img, now)
        self._brankas(img, now)
        self._sorot(img, now)
        self._partikel(img)
        if self.state != "intro" and self.safe_t is None:
            self._tas(img, now)
        if self.state in ("main", "kabur"):
            self._hud(img, now)
            if self.safe_t is not None and self.door_t is None:
                self._keypad_besar(img, now)
            if self.drag is not None and self.drag["kind"] == "dial":
                self._dial_besar(img, now)
        self._pesan(img, now)
        if self.overlay == "surat":
            self._kertas_surat(img, now)
        elif self.overlay == "kartu":
            self._kertas_kartu(img, now)
            if self.safe_t is not None and self.door_t is None:
                self._keypad_besar(img, now)   # tetap terlihat (dan membaca jari) di samping kartu
        if self.state == "intro":
            self._intro(img, now)
        elif self.state == "kabur":
            k = min(1.0, (now - self.door_t) / 1.2)
            text_center(img, "BERHASIL KABUR!", w / 2, h * 0.30, (1.2 + 0.8 * k) * s, (80, 240, 255), max(2, int(4 * s)))
        elif self.state == "selesai":
            self._hasil(img)
        if self.state in ("intro", "main") and now - self.last_hand > JEDA_TANPA_TANGAN:
            self._tanpa_tangan(img, now)
        if self.state in ("intro", "main"):
            self._kursor(img, now)

    def _ambil_kamera(self, img):
        gx0, gy0, gx1, gy1 = self._kaca
        gw, gh = gx1 - gx0, gy1 - gy0
        H, W = img.shape[:2]
        cw = min(W, int(H * gw / gh))
        cx0 = (W - cw) // 2
        k = max(1, H // gh)  # ambil tiap k piksel dulu (jauh lebih ringan), baru diubah ukurannya
        sub = np.ascontiguousarray(img[k // 2::k, cx0 + k // 2:cx0 + cw:k])
        return cv2.resize(sub, (gw, gh), interpolation=cv2.INTER_LINEAR)

    def _cermin(self, img, cam):
        gx0, gy0, gx1, gy1 = self._kaca
        if self.mode != "lit":
            cam = cv2.addWeighted(cam, 0.45, np.full_like(cam, (60, 20, 40) if self.mode == "uv" else (40, 20, 10)), 0.55, 0)
        roi = img[gy0:gy1, gx0:gx1]
        cv2.copyTo(cam, self._kaca_m, roi)
        cv2.add(roi, self._kaca_kilap, dst=roi, mask=self._kaca_m)

    def _lampu(self, img, now):
        s = ui_scale(self.w)
        if self.mode == "lit":
            k = 0.85 + 0.1 * math.sin(now * 7.3) + 0.05 * math.sin(now * 23.0)
            self._tambah(img, self._glow_bulb, self.pt(*LAMPU_POS), k)
            for m in self.motes:
                x = m[0] + 0.008 * math.sin(m[2])
                c = self.P(x, m[1])
                v = int(150 + 60 * math.sin(m[2] * 2))
                cv2.circle(img, c, max(1, int(1.6 * s * m[3])), (v - 30, v, v + 40), -1, A)
        else:
            self._tambah(img, self._glow_exit, self.pt((TANDA_KELUAR[0] + TANDA_KELUAR[2]) / 2,
                                                       (TANDA_KELUAR[1] + TANDA_KELUAR[3]) / 2), 0.8)
            ex0, ey0 = self.P(TANDA_KELUAR[0], TANDA_KELUAR[1])
            ex1, ey1 = self.P(TANDA_KELUAR[2], TANDA_KELUAR[3])
            cv2.rectangle(img, (ex0, ey0), (ex1, ey1), (70, 190, 50), -1)
            sc = 0.42 * s
            tw = cv2.getTextSize("KELUAR", FONT, sc, 1)[0][0]
            cv2.putText(img, "KELUAR", ((ex0 + ex1) // 2 - tw // 2, (ey0 + ey1) // 2 + int(6 * s)), FONT, sc,
                        (235, 255, 235), max(1, int(1.5 * s)), A)
        # tabung UV
        tx0, ty0 = self.P(TABUNG[0], TABUNG[1])
        tx1, ty1 = self.P(TABUNG[2], TABUNG[3])
        on = self.wire_t is not None
        if on and now - self.wire_t < 0.7:
            on = int((now - self.wire_t) * 20) % 3 != 0  # berkedip saat baru menyala
        if on:
            self._tambah(img, self._glow_uv, ((tx0 + tx1) / 2, (ty0 + ty1) / 2), 1.0 if self.mode == "uv" else 0.45)
            cv2.rectangle(img, (tx0, ty0), (tx1, ty1), (255, 190, 245), -1)
        else:
            cv2.rectangle(img, (tx0, ty0), (tx1, ty1), self.L((150, 125, 140)), -1)
        cv2.rectangle(img, (tx0, ty0), (tx1, ty1), self.L((40, 40, 45)), max(1, int(2 * s)))
        # kabel dari panel ke tabung
        gx, gy, ts = self._grid()
        ky = gy + (self.rt + 0.5) * ts
        xr = PANEL[2] * self.w
        route = np.array([(int(xr), int(ky)), (int(xr + 0.008 * self.w), int(ky)), (int(xr + 0.008 * self.w), int((ty0 + ty1) / 2)),
                          (tx1, int((ty0 + ty1) / 2))], np.int32)
        cv2.polylines(img, [route], False, self.L((25, 25, 28)), max(3, int(6 * s)), A)
        if self.wire_t is not None:
            cv2.polylines(img, [route], False, (230, 120, 255), max(1, int(2.5 * s)), A)

    def _panel(self, img, now):
        s = ui_scale(self.w)
        L = self.L
        px0, py0 = self.P(PANEL[0], PANEL[1])
        px1, py1 = self.P(PANEL[2], PANEL[3])
        lt = lambda k: max(1, int(k * s))
        gx, gy, ts = self._grid()
        if self.panel_open or (self.panel_t is not None and now - self.panel_t > 0.9):
            cv2.rectangle(img, (px0 + lt(6), py0 + lt(6)), (px1 - lt(6), py1 - lt(6)), L((34, 36, 40)), -1)
            sc = 0.45 * s
            cv2.putText(img, "PANEL LISTRIK", (px0 + lt(14), py0 + lt(26)), FONT, sc, L((150, 200, 220)), lt(1.5), A)
            # baterai di kiri
            by = gy + (self.rs + 0.5) * ts
            bx1 = int(gx - lt(4))
            bx0 = px0 + lt(12)
            cv2.rectangle(img, (bx0, int(by - ts * 0.28)), (bx1 - lt(10), int(by + ts * 0.28)), L((40, 160, 220)), -1)
            cv2.rectangle(img, (bx0, int(by - ts * 0.28)), ((bx0 + bx1 - lt(10)) // 2, int(by + ts * 0.28)), L((30, 30, 34)), -1)
            cv2.rectangle(img, (bx1 - lt(10), int(by - ts * 0.1)), (bx1 - lt(4), int(by + ts * 0.1)), L((170, 170, 175)), -1)
            cv2.putText(img, "+", (bx1 - lt(30), int(by + lt(6))), FONT, 0.5 * s, L((20, 20, 20)), lt(2), A)
            cv2.line(img, (bx1 - lt(4), int(by)), (int(gx), int(by)), (60, 230, 255), lt(5), A)
            # ujung kanan
            ry = gy + (self.rt + 0.5) * ts
            gx1 = gx + ts * KOLOM
            cv2.line(img, (int(gx1), int(ry)), (px1, int(ry)), (230, 120, 255) if self.wire_t else L((70, 110, 190)), lt(5), A)
            cv2.circle(img, (int(gx1) + lt(6), int(ry)), lt(6), (230, 120, 255) if self.wire_t else L((90, 90, 95)), -1, A)
            for i, t in enumerate(self.tiles):
                r, c = divmod(i, KOLOM)
                x0, y0 = gx + c * ts, gy + r * ts
                hov = self.hover == ("kabel", i)
                cv2.rectangle(img, (int(x0 + 2), int(y0 + 2)), (int(x0 + ts - 2), int(y0 + ts - 2)),
                              L((70, 64, 58)) if not hov else L((95, 90, 80)), -1)
                cv2.rectangle(img, (int(x0 + 2), int(y0 + 2)), (int(x0 + ts - 2), int(y0 + ts - 2)), L((25, 25, 28)), lt(2))
                on = (r, c) in self.powered
                cc = (x0 + ts / 2, y0 + ts / 2)
                base = (0, 2) if t["kind"] == "I" else (0, 1)
                col = (60, 230, 255) if on else L((60, 110, 190))
                for d in base:
                    a = math.radians((d + t["ang"]) * 90)
                    e = (cc[0] + math.sin(a) * ts / 2, cc[1] - math.cos(a) * ts / 2)
                    if on:
                        cv2.line(img, (int(cc[0]), int(cc[1])), (int(e[0]), int(e[1])), (20, 120, 160), lt(14), A)
                    cv2.line(img, (int(cc[0]), int(cc[1])), (int(e[0]), int(e[1])), col, lt(7), A)
                cv2.circle(img, (int(cc[0]), int(cc[1])), lt(7), col, -1, A)
            if self.wire_t is not None and random.random() < 0.3 and self.powered:
                r, c = random.choice(sorted(self.powered))
                x, y = self._tile_c(r * KOLOM + c)
                bintik(img, (x + random.uniform(-0.3, 0.3) * ts, y + random.uniform(-0.3, 0.3) * ts), 5 * s, (200, 255, 255), 1)
        # tutup panel (dengan sekrup) - jatuh setelah sekrup lepas
        if not self.panel_open:
            k = 0.0 if self.panel_t is None else (now - self.panel_t)
            if k < 1.35:
                drop = max(0.0, (k - 0.9) / 0.45)
                q = [(px0 + lt(4), py0 + lt(4) + (py1 - py0) * 0.9 * drop),
                     (px1 - lt(4), py0 + lt(4) + (py1 - py0) * 0.9 * drop),
                     (px1 - lt(4) + 0.02 * self.w * drop, py1 - lt(4) + 0.03 * self.h * drop),
                     (px0 + lt(4) - 0.02 * self.w * drop, py1 - lt(4) + 0.03 * self.h * drop)]
                qa = np.array(q, np.int32)
                cv2.fillPoly(img, [qa], L((120, 128, 132)), A)
                cv2.polylines(img, [qa], True, L((50, 54, 58)), lt(3), A)
                if drop < 0.5:
                    cx, cy = (px0 + px1) / 2, (q[0][1] + q[2][1]) / 2
                    bolt = [(0.02, -0.34), (-0.18, 0.04), (-0.02, 0.04), (-0.06, 0.34), (0.16, -0.06), (0.0, -0.06)]
                    S = (py1 - py0) * 0.7 * (1 - drop)
                    cv2.fillPoly(img, [np.array([(cx + x * S, cy + y * S) for x, y in bolt], np.int32)], L((40, 210, 250)), A)
                    sc = 0.45 * s
                    tw = cv2.getTextSize("LISTRIK", FONT, sc, 1)[0][0]
                    cv2.putText(img, "LISTRIK", (int(cx - tw / 2), int(q[2][1] - lt(14))), FONT, sc, L((40, 40, 40)), lt(1.5), A)
                    for i, (sx, sy) in enumerate(((px0 + lt(18), py0 + lt(18)), (px1 - lt(18), py0 + lt(18)),
                                                 (px1 - lt(18), py1 - lt(18)), (px0 + lt(18), py1 - lt(18)))):
                        if self.panel_t is not None and k > 0.2 + i * 0.15:
                            continue  # sekrup sudah lepas
                        a = (k * 14 + i) if self.panel_t is not None else i * 0.7
                        cv2.circle(img, (sx, sy), lt(8), L((190, 195, 200)), -1, A)
                        cv2.circle(img, (sx, sy), lt(8), L((60, 60, 66)), lt(2), A)
                        dx, dy = math.cos(a) * 6 * s, math.sin(a) * 6 * s
                        cv2.line(img, (int(sx - dx), int(sy - dy)), (int(sx + dx), int(sy + dy)), L((60, 60, 66)), lt(2), A)
                    if self.panel_t is not None and k < 0.9:  # obeng sedang memutar sekrup
                        i = min(3, int((k - 0.2) / 0.15)) if k > 0.2 else 0
                        corners = ((px0, py0), (px1, py0), (px1, py1), (px0, py1))
                        gambar_obeng(img, (corners[i][0] + (lt(40) if i in (0, 3) else -lt(40)), corners[i][1]),
                                     0.06 * self.w, ang=-0.4 + math.sin(k * 30) * 0.2)

    def _keypad(self, img, now):
        s = ui_scale(self.w)
        L = self.L
        lt = lambda k: max(1, int(k * s))
        x0, y0 = self.P(KEYPAD[0], KEYPAD[1])
        x1, y1 = self.P(KEYPAD[2], KEYPAD[3])
        cv2.rectangle(img, (x0 + lt(4), y0 + lt(5)), (x1 + lt(4), y1 + lt(5)), L((30, 40, 36)), -1)
        cv2.rectangle(img, (x0, y0), (x1, y1), L((55, 58, 62)), -1)
        cv2.rectangle(img, (x0, y0), (x1, y1), L((25, 25, 28)), lt(2))
        sy1 = y0 + int((y1 - y0) * 0.27)
        active = self.safe_t is not None
        cv2.rectangle(img, (x0 + lt(5), y0 + lt(5)), (x1 - lt(5), sy1), (40, 70, 30) if active else L((30, 36, 30)), -1)
        if active:
            sc = 0.5 * s
            col = (90, 90, 255) if self.kp_flash else (120, 255, 140)
            txt = " ".join(str(d) for d in self.kp_in) + " _" * (3 - len(self.kp_in))
            if self.door_t is not None:
                txt, col = "BUKA", (120, 255, 140)
            tw = cv2.getTextSize(txt.strip(), FONT, sc, 1)[0][0]
            cv2.putText(img, txt.strip(), ((x0 + x1) // 2 - tw // 2, sy1 - lt(6)), FONT, sc, col, lt(1.5), A)
        for r in range(4):
            for c in range(3):
                bx = x0 + lt(7) + c * (x1 - x0 - lt(14)) / 3
                by = sy1 + lt(6) + r * (y1 - sy1 - lt(12)) / 4
                bw = (x1 - x0 - lt(14)) / 3 - lt(3)
                bh = (y1 - sy1 - lt(12)) / 4 - lt(3)
                cv2.rectangle(img, (int(bx), int(by)), (int(bx + bw), int(by + bh)), L((150, 150, 155)), -1)
        led = (90, 230, 90) if self.door_t is not None else ((60, 60, 230) if active else L((40, 40, 90)))
        cv2.circle(img, (x1 - lt(8), y0 - lt(8)), lt(5), led, -1, A)

    def _saklar(self, img):
        s = ui_scale(self.w)
        L = self.L
        lt = lambda k: max(1, int(k * s))
        x0, y0 = self.P(SAKLAR[0], SAKLAR[1])
        x1, y1 = self.P(SAKLAR[2], SAKLAR[3])
        plate = (215, 225, 230) if self.mode == "lit" else ((200, 150, 210) if self.mode == "uv" else (90, 80, 70))
        cv2.rectangle(img, (x0 + lt(3), y0 + lt(4)), (x1 + lt(3), y1 + lt(4)), L((30, 40, 36)), -1)
        cv2.rectangle(img, (x0, y0), (x1, y1), plate, -1)
        cv2.rectangle(img, (x0, y0), (x1, y1), L((90, 100, 110)), lt(2))
        mx = (x0 + x1) // 2
        hy = (y0 + y1) // 2
        rw_, rh = int((x1 - x0) * 0.28), int((y1 - y0) * 0.3)
        if self.light_on:
            cv2.rectangle(img, (mx - rw_, hy - rh), (mx + rw_, hy), (245, 250, 252), -1)
            cv2.rectangle(img, (mx - rw_, hy), (mx + rw_, hy + rh), (170, 180, 185), -1)
        else:
            cv2.rectangle(img, (mx - rw_, hy - rh), (mx + rw_, hy), L((150, 160, 165)), -1)
            cv2.rectangle(img, (mx - rw_, hy), (mx + rw_, hy + rh), L((235, 240, 245)), -1)

    def _uv_sprite(self, sym, dg, col, size):
        key = (sym, dg, col, size)
        if key not in self._uv_spr:
            S = int(size)
            pad = S // 2
            cv = np.zeros((S + 2 * pad, S + 2 * pad, 3), np.uint8)
            c = (cv.shape[1] / 2, cv.shape[0] / 2)
            gambar_simbol(cv, sym, c, S * 0.5, col, max(2, S // 12))
            sc = S / 64.0
            tw, th = cv2.getTextSize(str(dg), FONT, sc, max(2, S // 16))[0]
            yoff = S * 0.1 if sym == "SEGITIGA" else 0
            cv2.putText(cv, str(dg), (int(c[0] - tw / 2), int(c[1] + th / 2 + yoff)), FONT, sc, col, max(2, S // 16), A)
            glow = cv2.GaussianBlur(cv, (0, 0), max(1.0, S / 9))
            self._uv_spr[key] = cv2.add(cv2.add(cv, glow), glow)
        return self._uv_spr[key]

    def _angka_uv(self, img, now):
        k = 0.75 + 0.25 * math.sin(now * 3.0)
        for sym, dg, sp, col in self.uv:
            x, y, sq = TITIK_UV[sp]
            spr = self._uv_sprite(sym, dg, col, int(0.07 * self.h))
            if sq < 0.99:
                spr = cv2.resize(spr, (spr.shape[1], max(4, int(spr.shape[0] * sq))))
            self._tambah(img, spr, self.pt(x, y), k)

    def _lantai(self, img, now):
        """Gambar kapur & obeng di lantai, karpet di atasnya."""
        s = ui_scale(self.w)
        lt = lambda k: max(1, int(k * s))
        kx, ky = self.pt(*KAPUR)
        chalk = (210, 215, 215) if self.mode == "lit" else ((255, 200, 255) if self.mode == "uv" else (70, 60, 55))
        sp = 0.062 * self.w
        r = 0.016 * self.w
        for i, sym in enumerate(self.sym_order):
            c = (kx + (i - 1) * sp, ky)
            gambar_simbol(img, sym, c, r, chalk, lt(3), sy=0.55)
            cv2.putText(img, str(i + 1), (int(c[0] - 6 * s), int(ky + 0.03 * self.h)), FONT, 0.5 * s, chalk, lt(1.5), A)
            if i < 2:
                a0 = (int(c[0] + r * 1.15), int(ky))
                a1 = (int(c[0] + sp - r * 1.15), int(ky))
                cv2.arrowedLine(img, a0, a1, chalk, lt(2), A, tipLength=0.3)
        if self.obeng == "lantai":
            gambar_obeng(img, self.pt(*OBENG_POS), 0.075 * self.w, ang=-0.25, col=self.L)
        self._karpet(img)

    def _karpet(self, img):
        L = self.L
        s = ui_scale(self.w)
        q = self._karpet_q()
        Q = lambda u, v: quad_pt(q, u, v)
        poly = lambda uv: np.array([Q(u, v) for u, v in uv], np.int32)
        cv2.fillPoly(img, [poly([(0.0, 0.06), (1.0, 0.06), (1.02, 1.08), (-0.02, 1.08)])], L((22, 30, 44)), A)  # bayangan
        cv2.fillPoly(img, [poly([(0, 0), (1, 0), (1, 1), (0, 1)])], L((40, 40, 150)), A)
        cv2.polylines(img, [poly([(0.04, 0.1), (0.96, 0.1), (0.96, 0.9), (0.04, 0.9)])], True, L((60, 170, 215)), max(2, int(5 * s)), A)
        cv2.fillPoly(img, [poly([(0.08, 0.2), (0.92, 0.2), (0.92, 0.8), (0.08, 0.8)])], L((36, 30, 118)), A)
        cv2.fillPoly(img, [poly([(0.5, 0.26), (0.66, 0.5), (0.5, 0.74), (0.34, 0.5)])], L((50, 130, 205)), A)
        cv2.fillPoly(img, [poly([(0.5, 0.36), (0.58, 0.5), (0.5, 0.64), (0.42, 0.5)])], L((90, 50, 40)), A)
        for u in np.linspace(0.14, 0.86, 7):
            if abs(u - 0.5) < 0.12:
                continue
            cv2.fillPoly(img, [poly([(u, 0.42), (u + 0.025, 0.5), (u, 0.58), (u - 0.025, 0.5)])], L((60, 170, 215)), A)
        for v in np.linspace(0.08, 0.92, 9):  # rumbai di kiri & kanan
            for u0, u1 in ((0.0, -0.035), (1.0, 1.035)):
                a, b = Q(u0, v), Q(u1, v)
                cv2.line(img, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), L((170, 210, 225)), max(1, int(2 * s)), A)

    def _brankas(self, img, now):
        L = self.L
        s = ui_scale(self.w)
        lt = lambda k: max(1, int(k * s))
        x0, y0, x1, y1 = BRANKAS
        F = [self.pt(x0, y0), self.pt(x1, y0), self.pt(x1, y1), self.pt(x0, y1)]
        back = lambda p: lerp(p, self.pt(*VP), 0.10)
        top = [F[0], F[1], back(F[1]), back(F[0])]
        side = [F[0], back(F[0]), back(F[3]), F[3]]
        arr = lambda pts: np.array(pts, np.int32)
        cv2.fillPoly(img, [arr([(F[3][0] - 0.01 * self.w, F[3][1] - 0.005 * self.h), (F[2][0] + 0.012 * self.w, F[2][1] - 0.005 * self.h),
                                (F[2][0] + 0.02 * self.w, F[2][1] + 0.012 * self.h), (F[3][0] - 0.02 * self.w, F[3][1] + 0.012 * self.h)])],
                     L((22, 26, 30)), A)
        cv2.fillPoly(img, [arr(side)], L((60, 64, 28)), A)
        cv2.fillPoly(img, [arr(top)], L((110, 116, 52)), A)
        cv2.rectangle(img, (int(F[0][0]), int(F[0][1])), (int(F[2][0]), int(F[2][1])), L((88, 94, 40)), -1)
        for pts in (side, top):
            cv2.polylines(img, [arr(pts)], True, L((25, 30, 15)), lt(2), A)
        cv2.rectangle(img, (int(F[0][0]), int(F[0][1])), (int(F[2][0]), int(F[2][1])), L((25, 30, 15)), lt(3))
        ix0, iy0 = F[0][0] + 0.010 * self.w, F[0][1] + 0.018 * self.h
        ix1, iy1 = F[2][0] - 0.010 * self.w, F[2][1] - 0.018 * self.h
        c, r = self._dial_c()
        if self.safe_t is None:
            cv2.rectangle(img, (int(ix0), int(iy0)), (int(ix1), int(iy1)), L((60, 175, 220)), lt(2))
            for hy in (0.3, 0.7):  # engsel
                yy = iy0 + (iy1 - iy0) * hy
                cv2.rectangle(img, (int(ix0 - 0.006 * self.w), int(yy - 0.012 * self.h)), (int(ix0 + 0.002 * self.w), int(yy + 0.012 * self.h)),
                              L((40, 44, 30)), -1)
            # pelat angka
            pw = 0.055 * self.w
            ph = 0.034 * self.h
            pcx, pcy = c[0], iy0 + 0.035 * self.h
            col = (90, 90, 255) if self.safe_flash else (120, 255, 140)
            cv2.rectangle(img, (int(pcx - pw / 2), int(pcy - ph / 2)), (int(pcx + pw / 2), int(pcy + ph / 2)), L((20, 26, 22)), -1)
            cv2.rectangle(img, (int(pcx - pw / 2), int(pcy - ph / 2)), (int(pcx + pw / 2), int(pcy + ph / 2)), L((60, 175, 220)), lt(2))
            for i in range(3):
                t = str(self.safe_in[i]) if i < len(self.safe_in) else "_"
                sc = 0.6 * s
                tw = cv2.getTextSize(t, FONT, sc, 2)[0][0]
                cv2.putText(img, t, (int(pcx + (i - 1) * pw * 0.3 - tw / 2), int(pcy + 8 * s)), FONT, sc,
                            col if i < len(self.safe_in) else L((90, 120, 90)), lt(2), A)
            # tuas
            lx, ly = ix0 + 0.022 * self.w, c[1]
            cv2.circle(img, (int(lx), int(ly)), lt(10), L((170, 175, 180)), -1, A)
            cv2.line(img, (int(lx), int(ly)), (int(lx), int(ly + 0.05 * self.h)), L((170, 175, 180)), lt(8), A)
            cv2.circle(img, (int(lx), int(ly + 0.05 * self.h)), lt(8), L((40, 40, 160)), -1, A)
            self._dial(img, c, r, now)
            cv2.putText(img, "KAKEK & CO", (int(ix0 + 0.004 * self.w), int(iy1 - 0.006 * self.h)), FONT, 0.36 * s,
                        L((60, 175, 220)), 1, A)
        else:
            k = min(1.0, (now - self.safe_t) / 0.6)
            cv2.rectangle(img, (int(ix0), int(iy0)), (int(ix1), int(iy1)), L((22, 26, 22)), -1)
            cv2.rectangle(img, (int(ix0), int(iy0 + (iy1 - iy0) * 0.62)), (int(ix1), int(iy0 + (iy1 - iy0) * 0.66)), L((50, 56, 40)), -1)
            for i in range(5):  # koin emas
                cv2.ellipse(img, (int(ix1 - 0.02 * self.w - i % 2 * 0.012 * self.w), int(iy1 - 0.012 * self.h - i * 0.006 * self.h)),
                            (lt(12), lt(5)), 0, 0, 360, L((40, 190, 240)), -1, A)
            kx0, ky0 = self.P(KARTU_DALAM[0], KARTU_DALAM[1])
            kx1, ky1 = self.P(KARTU_DALAM[2], KARTU_DALAM[3])
            cv2.rectangle(img, (kx0, ky0), (kx1, ky1), L((205, 235, 245)), -1)
            cv2.rectangle(img, (kx0, ky0), (kx1, ky1), L((100, 130, 150)), lt(2))
            cv2.putText(img, "KODE", (kx0 + lt(6), ky0 + lt(16)), FONT, 0.4 * s, L((40, 40, 140)), lt(1.5), A)
            for i, n in enumerate(self.door_code):
                gambar_tangan(img, (kx0 + (kx1 - kx0) * (0.2 + 0.3 * i), ky0 + (ky1 - ky0) * 0.55), (ky1 - ky0) * 0.42, n,
                              L((150, 190, 240)), L((60, 80, 110)))
            # pintu brankas berayun keluar (engsel di kiri)
            th = math.radians(115 * (1 - (1 - k) ** 2))
            fx = ix0 + (ix1 - ix0) * math.cos(th)
            dh = 0.035 * self.h * math.sin(th)
            dq = [(ix0, iy0), (fx, iy0 - dh), (fx, iy1 + dh), (ix0, iy1)]
            cv2.fillPoly(img, [arr(dq)], L((70, 76, 34)) if th > math.pi / 2 else L((88, 94, 40)), A)
            cv2.polylines(img, [arr(dq)], True, L((25, 30, 15)), lt(2), A)

    def _dial(self, img, c, r, now):
        L = self.L
        s = ui_scale(self.w)
        cx, cy = int(c[0]), int(c[1])
        r = int(r)
        cv2.circle(img, (cx + max(2, r // 12), cy + max(2, r // 10)), r, L((20, 24, 20)), -1, A)
        cv2.circle(img, (cx, cy), r, L((190, 195, 200)), -1, A)
        cv2.circle(img, (cx, cy), r, L((70, 70, 76)), max(2, r // 18), A)
        cv2.circle(img, (cx, cy), int(r * 0.52), L((120, 125, 132)), -1, A)
        phi = self.dial * 36.0
        for k in range(10):
            a = math.radians(-90 + phi - 36 * k)
            cv2.line(img, (int(cx + math.cos(a) * r * 0.9), int(cy + math.sin(a) * r * 0.9)),
                     (int(cx + math.cos(a) * r * 0.98), int(cy + math.sin(a) * r * 0.98)), L((40, 40, 44)), max(1, r // 20), A)
            sc = r / 70.0
            t = str(k)
            tw, th = cv2.getTextSize(t, FONT, sc, max(1, r // 28))[0]
            px, py = cx + math.cos(a) * r * 0.72, cy + math.sin(a) * r * 0.72
            cv2.putText(img, t, (int(px - tw / 2), int(py + th / 2)), FONT, sc, L((30, 30, 34)), max(1, r // 28), A)
        for k in range(4):  # gerigi pegangan
            a = math.radians(phi + 45 + k * 90)
            cv2.line(img, (int(cx + math.cos(a) * r * 0.15), int(cy + math.sin(a) * r * 0.15)),
                     (int(cx + math.cos(a) * r * 0.45), int(cy + math.sin(a) * r * 0.45)), L((90, 95, 100)), max(2, r // 10), A)
        tri = np.array([(cx, cy - r - max(3, r // 6)), (cx - max(4, r // 6), cy - r - max(10, r // 2.4)),
                        (cx + max(4, r // 6), cy - r - max(10, r // 2.4))], np.int32)
        cv2.fillPoly(img, [tri], L((60, 200, 245)), A)
        if self.drag is not None and self.drag["kind"] == "dial" and self.dial_armed and self.safe_flash is None:
            frac = min(1.0, (now - self.dial_since) / TAHAN_ANGKA)
            cv2.ellipse(img, (cx, cy), (int(r * 1.18), int(r * 1.18)), -90, 0, 360 * frac, (80, 255, 120), max(3, r // 8), A)

    def _dial_besar(self, img, now):
        s = ui_scale(self.w)
        c = self.pt(ZOOM_DIAL[0], ZOOM_DIAL[1])
        r = ZOOM_DIAL[2] * self.w
        blend_circle = games.blend_circle
        blend_circle(img, c, r * 1.55, (20, 15, 10), 0.75)
        self._dial(img, c, r, now)
        dg = int(round(self.dial)) % 10
        text_center(img, str(dg), c[0], c[1] + 0.02 * self.h, 1.3 * s, (255, 255, 255), max(2, int(3 * s)))
        msg = "PUTAR TANGAN" if not self.dial_armed else "DIAM = KUNCI ANGKA"
        text_center(img, msg, c[0], c[1] + r * 1.42, 0.55 * s, (120, 255, 160) if self.dial_armed else (255, 255, 255), 2)

    def _keypad_besar(self, img, now):
        s = ui_scale(self.w)
        x0, y0, x1, y1 = [v * (self.w if i % 2 == 0 else self.h) for i, v in enumerate(KEYPAD_BESAR)]
        blend_rect(img, x0, y0, x1, y1, (25, 20, 15), 0.78)
        zona = self.kp_zona
        pulse = 0.5 + 0.5 * math.sin(now * 6)
        bcol = (100, 255, 140) if zona else (int(60 + 80 * pulse), int(200 + 40 * pulse), 245)
        cv2.rectangle(img, (int(x0), int(y0)), (int(x1), int(y1)), bcol, max(2, int((4 if zona else 2) * s)))
        text_center(img, "KEYPAD PINTU", (x0 + x1) / 2, y0 + 30 * s, 0.6 * s, (60, 220, 255), 2)
        for i in range(3):
            cx = x0 + (x1 - x0) * (0.2 + 0.18 * i)
            cy = y0 + (y1 - y0) * 0.45
            cv2.rectangle(img, (int(cx - 24 * s), int(cy - 30 * s)), (int(cx + 24 * s), int(cy + 30 * s)), (20, 40, 20), -1)
            col = (90, 90, 255) if self.kp_flash else (120, 255, 140)
            if i < len(self.kp_in):
                text_center(img, str(self.kp_in[i]), cx, cy + 16 * s, 1.3 * s, col, max(2, int(3 * s)))
            else:
                text_center(img, "_", cx, cy + 14 * s, 1.1 * s, (80, 120, 80), 2)
        n = self.kp_n
        cx, cy = x0 + (x1 - x0) * 0.82, y0 + (y1 - y0) * 0.45
        if 1 <= n <= 5 and n != self.kp_block and self.kp_flash is None:
            frac = min(1.0, (now - self.kp_since) / TAHAN_JARI)
            games.progress_ring(img, (cx, cy), 32 * s, frac, (80, 255, 120))
            text_center(img, str(n), cx, cy + 14 * s, 1.2 * s, (255, 255, 255), max(2, int(3 * s)))
        else:
            ikon_gestur(img, "jari", (cx, cy + 6 * s), 26 * s)
        msg = "TUNJUKKAN JARI, TAHAN DIAM" if zona else "TARUH TANGANMU DI SINI"
        text_center(img, msg, (x0 + x1) / 2, y1 - 16 * s, 0.5 * s, (255, 255, 255) if zona else (120, 255, 255), 1)

    def _pintu_buka(self, img, now):
        k = min(1.0, (now - self.door_t) / 1.2)
        k = 1 - (1 - k) ** 3
        x0, y0, x1, y1 = PINTU
        X0, Y0 = self.P(x0, y0)
        X1, Y1 = self.P(x1, y1)
        cv2.rectangle(img, (X0, Y0), (X1, Y1), (200, 245, 255), -1)
        self._tambah(img, self._glow_bulb, ((X0 + X1) / 2, (Y0 + Y1) / 2), 1.0)
        spill = np.array([(X0, Y1), (X1, Y1), (int(X1 + 0.10 * self.w * k), self.h), (int(X0 - 0.06 * self.w * k), self.h)], np.int32)
        sx0, sx1 = max(0, int(spill[:, 0].min())), min(self.w, int(spill[:, 0].max()) + 1)
        roi = img[Y1:self.h, sx0:sx1]
        ov = roi.copy()
        cv2.fillPoly(ov, [spill - np.array([sx0, Y1])], (180, 235, 255), A)
        cv2.addWeighted(ov, 0.35 * k, roi, 1 - 0.35 * k, 0, dst=roi)
        th = math.radians(105 * k)
        dw = X1 - X0
        vp = self.pt(*VP)
        f = 1 + 0.38 * math.sin(th)
        fx = X1 - dw * math.cos(th)
        pt = lambda x, y, sc: (vp[0] + (x - vp[0]) * sc, vp[1] + (y - vp[1]) * sc)
        q = [pt(X1, Y0, 1.0), pt(fx, Y0, f), pt(fx, Y1, f), pt(X1, Y1, 1.0)]
        cv2.fillPoly(img, [np.array(q, np.int32)], (int(48 * (1 - 0.3 * k)), int(88 * (1 - 0.3 * k)), int(140 * (1 - 0.3 * k))), A)
        cv2.polylines(img, [np.array(q, np.int32)], True, (24, 44, 74), 3, A)

    def _sorot(self, img, now):
        """Garis kuning di sekitar benda di bawah kursor + namanya; kilau penunjuk kalau lama tidak maju."""
        s = ui_scale(self.w)
        hv = self.hover
        if self.state == "main" and hv is not None and not (self.drag is not None and self.drag["kind"] in ("karpet", "dial")):
            pulse = 0.6 + 0.4 * math.sin(now * 8)
            col = (int(40 * pulse), int(230 * pulse + 20), 255)
            kind = hv[0] if isinstance(hv, tuple) else hv
            shape, label_at = self._bentuk(hv)
            if shape is not None:
                if kind == "dial":
                    c, r = self._dial_c()
                    cv2.circle(img, (int(c[0]), int(c[1])), int(r * 1.12), col, max(2, int(3 * s)), A)
                else:
                    cv2.polylines(img, [np.array(shape, np.int32)], True, col, max(2, int(3 * s)), A)
            name = NAMA.get(kind, "")
            if name and label_at is not None:
                sc = 0.55 * s
                tw, th = cv2.getTextSize(name, FONT, sc, 2)[0]
                x, y = int(label_at[0] - tw / 2), int(label_at[1] - 10 * s)
                blend_rect(img, x - 8 * s, y - th - 8 * s, x + tw + 8 * s, y + 8 * s, (20, 15, 10), 0.75)
                cv2.putText(img, name, (x, y), FONT, sc, (80, 230, 255), 2, A)
        if self.state == "main" and self.overlay is None and now - self.step_t > 7.0 and self.drag is None:
            target = {0: "surat", 1: "karpet", 2: "obeng", 3: "tas", 4: None, 5: "saklar", 6: "dial", 7: "kartu"}[self.langkah()]
            if target is not None and int(now * 1.5) % 2 == 0:
                shape, at = self._bentuk(target)
                if at is not None:
                    bintik(img, (at[0] + 14 * s * math.sin(now * 5), at[1] + 0.012 * self.h), 9 * s, (120, 255, 255), max(1, int(2 * s)))

    def _bentuk(self, hv):
        """(poligon garis sorot, titik label) untuk satu benda."""
        R = lambda r, m=0.004: [self.pt(r[0] - m, r[1] - m), self.pt(r[2] + m, r[1] - m), self.pt(r[2] + m, r[3] + m),
                                self.pt(r[0] - m, r[3] + m)]
        top = lambda r: self.pt((r[0] + r[2]) / 2, r[1] - 0.006)
        kind = hv[0] if isinstance(hv, tuple) else hv
        if kind == "kabel":
            gx, gy, ts = self._grid()
            r, c = divmod(hv[1], KOLOM)
            x0, y0 = gx + c * ts, gy + r * ts
            return [(x0, y0), (x0 + ts, y0), (x0 + ts, y0 + ts), (x0, y0 + ts)], (x0 + ts / 2, y0)
        if kind == "karpet":
            q = self._karpet_q()
            return q, ((q[0][0] + q[1][0]) / 2, q[0][1])
        if kind in ("obeng",):
            ox, oy = self.pt(*OBENG_POS)
            m, n = 0.045 * self.w, 0.03 * self.h
            return [(ox - m, oy - n), (ox + m, oy - n), (ox + m, oy + n), (ox - m, oy + n)], (ox, oy - n)
        if kind == "tas":
            if not self.inv:
                return None, None
            x0, y0, x1, y1 = self._slot(0)
            return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], ((x0 + x1) / 2, y0)
        if kind == "dial":
            c, r = self._dial_c()
            return (c, r), (c[0], c[1] - r * 1.25)
        table = {"surat": SURAT, "panel": PANEL, "saklar": SAKLAR, "keypad": KEYPAD, "pintu": PINTU,
                 "kartu": KARTU_DALAM, "brankas": BRANKAS, "cermin": CERMIN, "rak": RAK}
        if kind in table:
            r = table[kind]
            return R(r), top(r)
        return None, None

    def _partikel(self, img):
        for x, y, vx, vy, life, age, col, size, kind in self.parts:
            k = 1 - age / life
            if kind == "konfeti":
                a = age * 9 + x
                dx, dy = math.cos(a) * size, math.sin(a) * size * 0.5
                cv2.line(img, (int(x - dx), int(y - dy)), (int(x + dx), int(y + dy)), col, max(2, int(size * 0.6)), A)
            else:
                bintik(img, (x, y), size * (0.4 + 0.6 * k), col, max(1, int(2 * k + 0.5)))

    def _tas(self, img, now):
        s = ui_scale(self.w)
        x0, y0 = self.P(TAS[0], TAS[1])
        x1, y1 = self.P(TAS[2], TAS[3])
        blend_rect(img, x0, y0, x1, y1, (30, 40, 60), 0.82)
        cv2.rectangle(img, (x0, y0), (x1, y1), (60, 170, 220), max(2, int(2 * s)))
        sx0 = self._slot(0)[0]
        text_center(img, "TAS", (x0 + sx0) / 2, (y0 + y1) / 2 + 8 * s, 0.6 * s, (60, 200, 245), 2)
        for i in range(JUMLAH_SLOT):
            sx0, sy0, sx1, sy1 = self._slot(i)
            cv2.rectangle(img, (int(sx0), int(sy0)), (int(sx1), int(sy1)), (24, 30, 40), -1)
            cv2.rectangle(img, (int(sx0), int(sy0)), (int(sx1), int(sy1)), (70, 90, 110), max(1, int(2 * s)))
            if i < len(self.inv) and not (self.drag is not None and self.drag["kind"] == "barang"):
                gambar_obeng(img, ((sx0 + sx1) / 2, (sy0 + sy1) / 2), (sx1 - sx0) * 0.95, ang=-0.7)
        if self.obeng == "terbang":  # obeng terbang dari lantai ke tas
            k = min(1.0, (now - self.fly_t) / 0.5)
            a = self.pt(*OBENG_POS)
            sx0, sy0, sx1, sy1 = self._slot(0)
            b = ((sx0 + sx1) / 2, (sy0 + sy1) / 2)
            p = lerp(a, b, k)
            p = (p[0], p[1] - math.sin(k * math.pi) * 0.08 * self.h)
            gambar_obeng(img, p, 0.075 * self.w * (1 - 0.3 * k), ang=-0.25 - k * 0.5)
        if self.drag is not None and self.drag["kind"] == "barang" and self.cur is not None:
            gambar_obeng(img, (self.cur[0] + 0.02 * self.w, self.cur[1] + 0.01 * self.h), 0.06 * self.w, ang=-0.7)

    def _hud(self, img, now):
        s = ui_scale(self.w)
        w, h = self.w, self.h
        # waktu & langkah (kiri atas)
        x0, y0 = int(16 * s), int(self.top + 12 * s)
        bw, bh = int(250 * s), int(104 * s)
        blend_rect(img, x0, y0, x0 + bw, y0 + bh, (25, 20, 15), 0.72)
        cv2.rectangle(img, (x0, y0), (x0 + bw, y0 + bh), (60, 170, 220), max(1, int(2 * s)))
        total = self.elapsed + self.hints * DENDA_PETUNJUK
        text(img, "WAKTU", (x0 + 12 * s, y0 + 24 * s), 0.5 * s, (180, 200, 210), 1)
        text(img, jam(total), (x0 + 12 * s, y0 + 64 * s), 1.2 * s, (255, 255, 255), max(2, int(3 * s)))
        if self.hints:
            text(img, f"PETUNJUK x{self.hints}", (x0 + 128 * s, y0 + 24 * s), 0.42 * s, (80, 200, 255), 1)
        st = 8 if self.state == "kabur" else self.langkah()
        for i in range(8):
            cx = x0 + 18 * s + i * 28 * s
            cy = y0 + 86 * s
            if i < st:
                cv2.circle(img, (int(cx), int(cy)), int(8 * s), (90, 230, 120), -1, A)
            elif i == st:
                cv2.circle(img, (int(cx), int(cy)), int(8 * s), (60, 220, 255), max(2, int(2 * s)), A)
            else:
                cv2.circle(img, (int(cx), int(cy)), int(7 * s), (90, 90, 90), max(1, int(2 * s)), A)
        if st >= len(TUJUAN):
            return
        # tujuan (tengah atas)
        kind, goal = TUJUAN[st]
        maxw = int(0.46 * w)
        sc = 0.6 * s
        lines = bungkus(goal, sc, 2, maxw)
        hlines = bungkus("PETUNJUK: " + self.hint_text, 0.52 * s, 1, maxw) if self.hint_text else []
        lh, lh2 = int(30 * s), int(26 * s)
        tw = max([cv2.getTextSize(t, FONT, sc, 2)[0][0] for t in lines] +
                 [cv2.getTextSize(t, FONT, 0.52 * s, 1)[0][0] for t in hlines])
        icon = int(56 * s)
        boxw = icon + tw + int(28 * s)
        bx0 = int(w / 2 - boxw / 2)
        bx0 = max(bx0, x0 + bw + int(12 * s))
        by0 = int(self.top + 12 * s)
        boxh = int(18 * s) + len(lines) * lh + len(hlines) * lh2 + int(8 * s)
        boxh = max(boxh, int(60 * s))
        blend_rect(img, bx0, by0, bx0 + boxw, by0 + boxh, (25, 20, 15), 0.75)
        fl = max(0.0, 1 - (now - self.step_t) / 1.2)
        bcol = (int(60 + 190 * fl), int(200 + 55 * fl), 255) if fl > 0 else (60, 200, 245)
        cv2.rectangle(img, (bx0, by0), (bx0 + boxw, by0 + boxh), bcol, max(2, int((2 + 3 * fl) * s)))
        ikon_gestur(img, kind, (bx0 + icon / 2 + 6 * s, by0 + min(boxh, 70 * s) / 2), 20 * s, (255, 255, 255))
        ty = by0 + int(10 * s) + lh - int(8 * s)
        for t in lines:
            text(img, t, (bx0 + icon + 12 * s, ty), sc, (255, 255, 255), 2)
            ty += lh
        for t in hlines:
            text(img, t, (bx0 + icon + 12 * s, ty - 4 * s), 0.52 * s, (80, 220, 255), 1)
            ty += lh2

    def _pesan(self, img, now):
        s = ui_scale(self.w)
        y = 0.872 * self.h
        for msg, t0, col in self.toasts[-1:]:
            k = min(1.0, (now - t0) / 0.15) * min(1.0, (3.2 - (now - t0)) / 0.4)
            if k <= 0:
                continue
            sc = 0.65 * s
            tw, th = cv2.getTextSize(msg, FONT, sc, 2)[0]
            x = max(0.02 * self.w, 0.40 * self.w - tw / 2)
            blend_rect(img, x - 14 * s, y - th - 12 * s, x + tw + 14 * s, y + 10 * s, (20, 15, 10), 0.75 * k)
            text(img, msg, (x, y), sc, col, 2)
            y -= th + 30 * s

    def _kertas(self, img, x0, y0, x1, y1):
        dim(img, 0.45)
        cv2.rectangle(img, (int(x0 + 10), int(y0 + 14)), (int(x1 + 10), int(y1 + 14)), (10, 12, 14), -1)
        cv2.rectangle(img, (int(x0), int(y0)), (int(x1), int(y1)), (190, 225, 240), -1)
        cv2.rectangle(img, (int(x0 + 12), int(y0 + 12)), (int(x1 - 12), int(y1 - 12)), (150, 190, 210), 2)

    def _kertas_surat(self, img, now):
        s = ui_scale(self.w)
        w, h = self.w, self.h
        x0, y0, x1, y1 = 0.27 * w, 0.20 * h, 0.73 * w, 0.82 * h
        self._kertas(img, x0, y0, x1, y1)
        y = y0 + 56 * s
        for line in SURAT_TEKS:
            if line:
                cv2.putText(img, line, (int(x0 + 46 * s), int(y)), FONT, 0.68 * s,
                            (40, 40, 150) if "KARPET" in line else (50, 60, 70), max(1, int(2 * s)), A)
            y += 38 * s
        cv2.circle(img, (int(x1 - 70 * s), int(y1 - 70 * s)), int(26 * s), (40, 40, 170), -1, A)
        text_center(img, "Cubit lagi untuk menutup", w / 2, y1 + 40 * s, 0.6 * s, (255, 255, 255), 2)

    def _kertas_kartu(self, img, now):
        s = ui_scale(self.w)
        w, h = self.w, self.h
        x0, y0, x1, y1 = 0.09 * w, 0.24 * h, 0.555 * w, 0.76 * h
        self._kertas(img, x0, y0, x1, y1)
        text_center(img, "KODE PINTU", (x0 + x1) / 2, y0 + 60 * s, 1.0 * s, (40, 40, 150), max(2, int(3 * s)))
        for i, n in enumerate(self.door_code):
            cx = x0 + (x1 - x0) * (0.22 + 0.28 * i)
            gambar_tangan(img, (cx, y0 + (y1 - y0) * 0.5), (y1 - y0) * 0.36, n, (150, 190, 240), (60, 80, 110))
            if i < 2:
                cv2.arrowedLine(img, (int(cx + (x1 - x0) * 0.09), int(y0 + (y1 - y0) * 0.55)),
                                (int(cx + (x1 - x0) * 0.17), int(y0 + (y1 - y0) * 0.55)), (60, 80, 110), max(2, int(3 * s)), A,
                                tipLength=0.35)
        cv2.putText(img, "Tunjukkan jarimu ke kamera sesuai urutan", (int(x0 + 40 * s), int(y1 - 40 * s)), FONT, 0.6 * s,
                    (50, 60, 70), max(1, int(2 * s)), A)
        text_center(img, "Cubit lagi untuk menutup kartu", (x0 + x1) / 2, y1 + 40 * s, 0.6 * s, (255, 255, 255), 2)

    def _intro(self, img, now):
        s = ui_scale(self.w)
        w, h = self.w, self.h
        dim(img, 0.5)
        text_center(img, "KABUR!", w / 2, h * 0.21, 2.6 * s, (60, 220, 255), max(3, int(7 * s)))
        text_center(img, "Kamu terkunci di bengkel Kakek Penemu. Pecahkan teka-tekinya dan keluar secepat mungkin!",
                     w / 2, h * 0.28, 0.66 * s, (255, 255, 255), 2)
        items = [("cubit", "CUBIT", "tempel jempol ke telunjuk", "= ambil / tekan / buka"),
                 ("seret", "CUBIT + GERAK", "cubit lalu gerakkan", "= seret"),
                 ("putar", "CUBIT + PUTAR", "putar tangan seperti", "memutar kenop"),
                 ("jari", "TUNJUKKAN JARI", "jumlah jari = angka", "tahan sebentar")]
        cw, ch = 0.17 * w, 0.27 * h
        gap = 0.02 * w
        x = w / 2 - (4 * cw + 3 * gap) / 2
        y0 = 0.34 * h
        for kind, title, l1, l2 in items:
            blend_rect(img, x, y0, x + cw, y0 + ch, (30, 25, 20), 0.8)
            cv2.rectangle(img, (int(x), int(y0)), (int(x + cw), int(y0 + ch)), (60, 170, 220), max(1, int(2 * s)))
            ikon_gestur(img, kind, (x + cw / 2, y0 + ch * 0.36), 0.075 * h, (255, 255, 255))
            text_center(img, title, x + cw / 2, y0 + ch * 0.70, 0.62 * s, (60, 220, 255), 2)
            text_center(img, l1, x + cw / 2, y0 + ch * 0.82, 0.46 * s, (230, 230, 230), 1)
            text_center(img, l2, x + cw / 2, y0 + ch * 0.92, 0.46 * s, (230, 230, 230), 1)
            x += cw + gap
        hov = self.cur is not None and self._di_mulai(self.cur)
        bx0, by0, bx1, by1 = 0.39 * w, 0.655 * h, 0.61 * w, 0.775 * h  # 17% bawah = teks bantuan main.py
        pulse = 0.5 + 0.5 * math.sin(now * 5)
        blend_rect(img, bx0, by0, bx1, by1, (40, 170, 70) if hov else (40, 120, 60), 0.9)
        cv2.rectangle(img, (int(bx0), int(by0)), (int(bx1), int(by1)), (255, 255, 255) if hov else
                      (int(120 + 100 * pulse), 255, int(120 + 100 * pulse)), max(2, int((3 + 2 * hov) * s)))
        text_center(img, "MULAI", w / 2, (by0 + by1) / 2 + 16 * s, 1.3 * s, (255, 255, 255), max(2, int(4 * s)))
        text_center(img, "Arahkan titik di antara jempol & telunjuk ke tombol MULAI, lalu CUBIT", w / 2, by1 + 34 * s,
                    0.58 * s, (255, 255, 255), 2)

    def _hasil(self, img):
        s = ui_scale(self.w)
        w, h = self.w, self.h
        dim(img, 0.55)
        text_center(img, "BERHASIL KABUR!", w / 2, h * 0.30, 1.6 * s, (80, 240, 255), max(3, int(5 * s)))
        text_center(img, f"WAKTU: {jam(self.total)}", w / 2, h * 0.44, 1.6 * s, (255, 255, 255), max(3, int(4 * s)))
        extra = f"main {jam(self.elapsed)}" + (f"  +  {self.hints} petunjuk x {DENDA_PETUNJUK} dtk" if self.hints else "  tanpa petunjuk!")
        text_center(img, extra, w / 2, h * 0.52, 0.75 * s, (220, 220, 220), 2)
        best = self.scores.data.get("kabur")
        if self.new_best:
            text_center(img, "REKOR BARU!", w / 2, h * 0.62, 1.0 * s, (80, 230, 80), max(2, int(3 * s)))
        elif best is not None:
            text_center(img, f"TERBAIK: {jam(best)}", w / 2, h * 0.62, 0.9 * s, (220, 220, 220), 2)

    def _tanpa_tangan(self, img, now):
        s = ui_scale(self.w)
        w, h = self.w, self.h
        # kotak kecil di 0,34-0,46 tinggi layar: tidak menutupi angka UV, simbol kapur, atau brankas
        msg = "ANGKAT TANGANMU KE DEPAN KAMERA"
        sub = "Waktu berhenti sementara" if self.state == "main" else "Tanganmu akan terlihat di cermin"
        tw = cv2.getTextSize(msg, FONT, 0.8 * s, 2)[0][0]
        bw, bh = tw + 0.10 * w, 0.12 * h
        x0, y0 = w / 2 - bw / 2, h * 0.34
        blend_rect(img, x0, y0, x0 + bw, y0 + bh, (20, 15, 10), 0.85)
        cv2.rectangle(img, (int(x0), int(y0)), (int(x0 + bw), int(y0 + bh)), (60, 200, 245), max(2, int(2 * s)))
        ikon_gestur(img, "jari", (x0 + 0.04 * w, y0 + bh * 0.52), 0.036 * h)
        text(img, msg, (x0 + 0.08 * w, y0 + bh * 0.45), 0.8 * s, (255, 255, 255), 2)
        text(img, sub, (x0 + 0.08 * w, y0 + bh * 0.78), 0.6 * s, (80, 220, 255), 1)

    def _kursor(self, img, now):
        if self.cur is None or self.hand is None:
            return
        s = ui_scale(self.w)
        if self.state == "main" and self.safe_t is not None and self.palm is not None and not self.kp_zona and not self.pinch:
            pc = (int(self.palm[0]), int(self.palm[1]))   # telapakmu di sini: bawa ke keypad besar
            cv2.circle(img, pc, int(34 * s), (0, 0, 0), max(3, int(5 * s)), A)
            cv2.circle(img, pc, int(34 * s), (200, 200, 200), max(2, int(2 * s)), A)
            gambar_tangan(img, (pc[0], pc[1] + 4 * s), 40 * s, 5, (200, 200, 200), (0, 0, 0))
        c = (int(self.cur[0]), int(self.cur[1]))
        hov = self.hover is not None or (self.state == "intro" and self._di_mulai(self.cur))
        r = int((19 if hov else 15) * s)
        col = (60, 230, 255) if hov else (255, 255, 255)
        cv2.circle(img, c, r + 2, (0, 0, 0), max(2, int(4 * s)), A)
        if self.pinch:
            cv2.circle(img, c, r, col, -1, A)
            cv2.circle(img, c, int(r * 0.4), (0, 0, 0), -1, A)
        else:
            close = min(1.0, max(0.0, (CUBIT_BUKA * 1.8 - self.ratio) / (CUBIT_BUKA * 1.8 - CUBIT_TUTUP)))
            cv2.circle(img, c, r, col, max(2, int(2 * s)), A)
            if close > 0.02:
                cv2.ellipse(img, c, (r, r), -90, 0, 360 * close, (80, 255, 120), max(3, int(5 * s)), A)
