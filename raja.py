"""Retrolens - RAJA BILANG (menu GAME): turuti perintah Raja... tapi HANYA kalau dia bilang "RAJA BILANG:"!

Raja kartun di kiri layar memberi perintah di balon kata:
  "RAJA BILANG: ANGKAT TANGAN KANAN!"  -> LAKUKAN sebelum waktunya habis (tahan sebentar, +-0,3 detik)
  "ANGKAT TANGAN KANAN!" (tanpa RAJA BILANG, atau "AYO:", "SEKARANG:" ...) -> JANGAN dilakukan, diam saja
Betul = skor (makin cepat makin besar, beruntun = dikali). Salah / kena tipu = nyawa berkurang (3 nyawa).
Setiap 5 perintah waktunya makin pendek. Layar seperti cermin: tangan KANANmu tampil di sisi kanan layar.
Mulai: wajah biasa & tangan turun sebentar (kalibrasi). Butuh face_landmarker.task (model wajah).
"""
import math
import random

import cv2
import numpy as np

import games
import jari
import panggung as pg
from efek import Teks, blit, to_sprite
from games import Game, draw_score_lives, text_center, ui_scale

# ===================== PENGATURAN =====================
NYAWA = 3              # salah / kena tipu sekian kali = selesai
WAKTU_AWAL = 3.0       # detik untuk menjalankan perintah di awal permainan
WAKTU_MIN = 1.3        # detik paling pendek (setiap 5 perintah makin cepat)
PELUANG_TIPU = 0.35    # peluang perintah TANPA "RAJA BILANG" (jebakan)
TAHAN = 0.3            # detik gerakan harus ditahan supaya dihitung
MIRING_MIN = 12.0      # derajat kepala miring (dibanding posisi biasa saat kalibrasi)
MATA_TUTUP = 0.5       # mata dianggap tertutup kalau bukaannya < sekian x bukaan biasa
MULUT_BUKA = 0.28      # mulut dianggap terbuka kalau tinggi bukaan > sekian x lebar mulut
# ======================================================

A_ = cv2.LINE_AA
PER_LEVEL = 5          # perintah per tingkat kecepatan
KALIBRASI = 1.5        # detik wajah biasa untuk kalibrasi
SIAP_MIN = 4.0         # layar aturan tampil paling sedikit sekian detik
HASIL_DETIK = 1.35     # lama tulisan BETUL / SALAH
TANPA_WAJAH = 1.2      # detik tanpa wajah -> JEDA
INGAT_WAJAH = 0.8      # wajah terakhir masih dipakai sesaat (mis. tertutup tangan)
TAHAN_KONFLIK = 0.45   # salah tangan / salah arah ditahan sekian detik = SALAH
DIAM_GESER = 0.14      # JANGAN BERGERAK: pusat wajah bergeser > sekian x lebar wajah = bergerak

EMAS, PUTIH, HITAM = (40, 200, 255), (255, 255, 255), (20, 20, 25)
HIJAU, MERAH, ORANYE = (90, 225, 90), (70, 70, 255), (40, 150, 255)
UNGU_RAJA = (120, 30, 150)

# id: (baris tulisan, level mulai, tambahan waktu, bobot)
PERINTAH = {
    "kanan":        (["ANGKAT TANGAN", "KANAN!"], 1, 0.0, 1.0),
    "kiri":         (["ANGKAT TANGAN", "KIRI!"], 1, 0.0, 1.0),
    "dua":          (["ANGKAT", "DUA TANGAN!"], 1, 0.3, 0.8),
    "mulut":        (["BUKA", "MULUT!"], 1, 0.0, 0.9),
    "mata":         (["TUTUP", "MATA!"], 1, 0.0, 0.9),
    "jari5":        (["TUNJUKKAN", "5 JARI!"], 2, 0.2, 0.8),
    "jari2":        (["TUNJUKKAN", "2 JARI!"], 2, 0.3, 0.8),
    "kepal":        (["KEPALKAN", "TANGAN!"], 2, 0.2, 0.8),
    "miring_kanan": (["MIRINGKAN KEPALA", "KE KANAN!"], 2, 0.0, 0.8),
    "miring_kiri":  (["MIRINGKAN KEPALA", "KE KIRI!"], 2, 0.0, 0.8),
    "jari3":        (["TUNJUKKAN", "3 JARI!"], 3, 0.3, 0.7),
    "jempol":       (["JEMPOL", "KE ATAS!"], 3, 0.2, 0.8),
    "hidung":       (["SENTUH", "HIDUNG!"], 3, 0.3, 0.8),
    "tutup_mulut":  (["TUTUP MULUT", "DENGAN TANGAN!"], 3, 0.3, 0.7),
    "diam":         (["JANGAN", "BERGERAK!"], 3, 0.0, 0.5),
}
# jebakan: gerakan sekelompok juga dianggap "tertipu" (mis. disuruh tangan kanan, malah angkat kiri)
KELOMPOK = {"kanan": {"kanan", "kiri", "dua"}, "kiri": {"kanan", "kiri", "dua"}, "dua": {"kanan", "kiri", "dua"},
            "miring_kanan": {"miring_kanan", "miring_kiri"}, "miring_kiri": {"miring_kanan", "miring_kiri"}}
# perintah asli: gerakan yang jelas salah (ditahan TAHAN_KONFLIK) = langsung SALAH
KONFLIK = {"kanan": ({"kiri", "dua"}, "SALAH TANGAN!"), "kiri": ({"kanan", "dua"}, "SALAH TANGAN!"),
           "miring_kanan": ({"miring_kiri"}, "SALAH ARAH!"), "miring_kiri": ({"miring_kanan"}, "SALAH ARAH!")}
GERAK = {"kanan", "kiri", "dua", "mulut", "jari2", "jari3", "jari5", "kepal", "jempol", "hidung", "tutup_mulut"}
# strip "yang terdeteksi": (id info, ikon, label)
STRIP = [("kiri", "kiri", "KIRI"), ("kanan", "kanan", "KANAN"), ("mata", "mata", "MATA"), ("mulut", "mulut", "MULUT"),
         ("jari", "jari5", "JARI"), ("kepal", "kepal", "KEPAL"), ("jempol", "jempol", "JEMPOL"),
         ("hidung", "hidung", "HIDUNG"), ("miring", "miring_kanan", "MIRING"), ("tutup_mulut", "tutup_mulut", "TUTUP")]
STRIP_ID = {"kanan": "kanan", "kiri": "kiri", "dua": None, "mata": "mata", "mulut": "mulut", "jari2": "jari",
            "jari3": "jari", "jari5": "jari", "kepal": "kepal", "jempol": "jempol", "hidung": "hidung",
            "miring_kanan": "miring", "miring_kiri": "miring", "tutup_mulut": "tutup_mulut", "diam": None}
NETRAL_DEFAULT = dict(ear=0.3, mulut=0.05, roll=0.0)


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


# ---------------------------------------------------------------------
# Deteksi gerakan (2D, dibanding wajah biasa saat kalibrasi)
# ---------------------------------------------------------------------

def ukur_wajah(f):
    """Ukuran wajah dari titik-titik MediaPipe (478 titik piksel)."""
    fw = max(1.0, _d(f[234], f[454]))
    ear = (_d(f[159], f[145]) / max(1.0, _d(f[33], f[133])) + _d(f[386], f[374]) / max(1.0, _d(f[362], f[263]))) / 2
    return dict(fw=fw, ear=ear, mulut=_d(f[13], f[14]) / max(1.0, _d(f[61], f[291])),
                roll=math.degrees(math.atan2(f[263][1] - f[33][1], f[263][0] - f[33][0])),
                cx=(f[234][0] + f[454][0]) / 2, cy=(f[10][1] + f[152][1]) / 2, atas=f[10][1], dagu=f[152][1],
                hidung=f[1], mulut_c=((f[13][0] + f[14][0]) / 2, (f[13][1] + f[14][1]) / 2))


def deteksi(f, hands, netral=None):
    """Gerakan yang terlihat SEKARANG. f = titik wajah (atau None).
    Kembalikan (set id perintah yang sedang dilakukan, info untuk strip, ukuran wajah)."""
    n0 = netral or NETRAL_DEFAULT
    D = set()
    info = dict(kiri=False, kanan=False, jari=None, miring=0, tangan=0, mata=False, mulut=False, kepal=False,
                jempol=False, hidung=False, tutup_mulut=False)
    if f is None:
        return D, info, None
    m = ukur_wajah(f)
    fw, fh = m["fw"], max(1.0, m["dagu"] - m["atas"])
    hitung = []
    for p in hands:
        hs = max(1.0, _d(p[0], p[9]))
        pc = (sum(p[i][0] for i in (0, 5, 9, 13, 17)) / 5, sum(p[i][1] for i in (0, 5, 9, 13, 17)) / 5)
        up = jari.fingers_up(p)
        n4 = sum(up[1:])
        # tangan di atas kepala: pangkal jari tengah di atas dahi, pergelangan di atas hidung
        if p[9][1] < m["atas"] and p[0][1] < m["hidung"][1]:
            x = pc[0] if abs(pc[0] - m["cx"]) > 0.1 * fw else p[0][0]
            info["kanan" if x >= m["cx"] else "kiri"] = True  # layar dicerminkan: kanan layar = tangan kanan
        if pc[1] < m["dagu"] + 1.0 * fh:  # tangan ditunjukkan (setinggi dada atau lebih)
            info["tangan"] += 1
            hitung.append(sum(up))
            if n4 == 0:
                lain = min(p[i][1] for i in range(5, 21))
                if up[0] and lain - p[4][1] > 0.35 * hs:
                    D.add("jempol")
                else:
                    D.add("kepal")
        if _d(p[8], m["hidung"]) < 0.22 * fw and n4 <= 2:
            D.add("hidung")
        if n4 >= 3 and _d(pc, m["mulut_c"]) < 0.35 * fw:
            D.add("tutup_mulut")
    if info["kanan"] and info["kiri"]:
        D.add("dua")
    elif info["kanan"]:
        D.add("kanan")
    elif info["kiri"]:
        D.add("kiri")
    if hitung:
        info["jari"] = max(hitung)
        for n in (2, 3, 5):
            if n in hitung or sum(hitung) == n:
                D.add(f"jari{n}")
    if m["ear"] < MATA_TUTUP * n0["ear"]:
        D.add("mata")
    if "tutup_mulut" not in D and m["mulut"] > max(MULUT_BUKA, n0["mulut"] + 0.15):
        D.add("mulut")
    dr = m["roll"] - n0["roll"]
    if dr > MIRING_MIN:
        D.add("miring_kanan")
        info["miring"] = 1
    elif dr < -MIRING_MIN:
        D.add("miring_kiri")
        info["miring"] = -1
    for k in ("mata", "mulut", "kepal", "jempol", "hidung", "tutup_mulut"):
        info[k] = k in D
    return D, info, m


# ---------------------------------------------------------------------
# Raja kartun (digambar 2x di kanvas lalu diperkecil; warna premultiplied)
# ---------------------------------------------------------------------

KULIT, PIPI, HIDUNG_W = (150, 192, 240), (140, 160, 245), (120, 148, 232)
KUMIS, RAMBUT = (40, 58, 92), (225, 225, 232)
JUBAH, JUBAH_GELAP = (50, 30, 185), (40, 20, 125)
EMAS_R, EMAS_GELAP = (40, 195, 250), (20, 125, 195)
GARIS = (35, 25, 40)
MULUT_W, LIDAH = (50, 35, 115), (130, 120, 240)
RAJA_W, RAJA_H = 84, 104  # satuan kanvas raja

POSE_RAJA = {
    "diam":     dict(mata="buka", alis="biasa", mulut="tutup", lengan="turun"),
    "kedip":    dict(mata="kedip", alis="biasa", mulut="tutup", lengan="turun"),
    "bicara_a": dict(mata="buka", alis="biasa", mulut="bicara", lengan="tunjuk"),
    "bicara_b": dict(mata="buka", alis="biasa", mulut="tutup", lengan="tunjuk"),
    "tawa":     dict(mata="senang", alis="senang", mulut="lebar", lengan="perut"),
    "kaget":    dict(mata="kaget", alis="naik", mulut="o", lengan="pipi"),
    "tepuk_a":  dict(mata="senang", alis="senang", mulut="senyum", lengan="tepuk_a"),
    "tepuk_b":  dict(mata="senang", alis="senang", mulut="senyum", lengan="tepuk_b"),
    "angkat":   dict(mata="buka", alis="naik", mulut="lebar", lengan="angkat"),
    "konyol":   dict(mata="juling", alis="naik", mulut="lidah", lengan="telinga"),
    "senang":   dict(mata="senang", alis="senang", mulut="senyum", lengan="turun"),
}


def _gambar_raja(U, mata="buka", alis="biasa", mulut="tutup", lengan="turun"):
    """Raja (mahkota, kumis besar, jubah merah berbulu putih). U = piksel per satuan (kanvas 2x)."""
    W, H = int(RAJA_W * U), int(RAJA_H * U)
    col = np.zeros((H, W, 3), np.uint8)
    al = np.zeros((H, W), np.uint8)
    P = lambda x, y: (int(round(x * U)), int(round(y * U)))
    R = lambda v: max(1, int(round(v * U)))
    T = max(1, int(round(0.75 * U)))

    def poli(pts, warna, tepi=True):
        a = np.array([P(x, y) for x, y in pts], np.int32) if not isinstance(pts, np.ndarray) else pts
        cv2.fillPoly(col, [a], warna, A_)
        cv2.fillPoly(al, [a], 255, A_)
        if tepi:
            cv2.polylines(col, [a], True, GARIS, T, A_)
            cv2.polylines(al, [a], True, 255, T, A_)

    def ell(c, ax, ang=0, a0=0, a1=360):
        return cv2.ellipse2Poly(P(*c), (R(ax[0]), R(ax[1])), int(ang), int(a0), int(a1), 4)

    def bulat(c, r, warna, tepi=True):
        cv2.circle(col, P(*c), R(r), warna, -1, A_)
        cv2.circle(al, P(*c), R(r), 255, -1, A_)
        if tepi:
            cv2.circle(col, P(*c), R(r), GARIS, T, A_)

    def garis(pts, warna, t, tepi=True):
        a = np.array([P(x, y) for x, y in pts], np.int32)
        if tepi:
            cv2.polylines(col, [a], False, GARIS, R(t) + 2 * T, A_)
            cv2.polylines(al, [a], False, 255, R(t) + 2 * T, A_)
        cv2.polylines(col, [a], False, warna, R(t), A_)
        cv2.polylines(al, [a], False, 255, R(t), A_)

    def bintik(c):
        cv2.ellipse(col, P(*c), (R(0.55), R(0.9)), 0, 0, 360, (30, 30, 30), -1, A_)

    # --- jubah ---
    poli([(20, 48), (48, 48), (55, 53), (63, 104.5), (5, 104.5), (13, 53)], JUBAH)
    poli([(13.6, 53.5), (17.5, 51), (12.5, 104), (6, 104)], JUBAH_GELAP, tepi=False)
    poli([(54.4, 53.5), (50.5, 51), (55.5, 104), (62, 104)], JUBAH_GELAP, tepi=False)
    poli([(31, 52), (37, 52), (38.6, 104.5), (29.4, 104.5)], PUTIH)
    for c in ((34, 61), (33, 71), (35, 81), (34, 91), (33.4, 100)):
        bintik(c)
    poli(ell((34, 50.5), (19.5, 6.8)), PUTIH)
    for c in ((21.5, 50), (27.5, 54.5), (40.5, 54.5), (46.5, 50), (34, 56)):
        bintik(c)
    for i in range(13):
        t = i / 12
        bulat((25 + 18 * t, 53.5 + 7 * math.sin(math.pi * t)), 0.95, EMAS_R, tepi=False)
    bulat((34, 63), 3.5, EMAS_R)
    bulat((34, 63), 2.0, EMAS_GELAP, tepi=False)
    bulat((34, 63), 1.1, (50, 50, 215), tepi=False)
    # --- kepala ---
    bulat((19.5, 31), 3.6, KULIT)
    bulat((48.5, 31), 3.6, KULIT)
    poli(ell((19.8, 23.5), (3.2, 5.5), 10), RAMBUT)
    poli(ell((48.2, 23.5), (3.2, 5.5), -10), RAMBUT)
    bulat((34, 30), 15, KULIT)
    cv2.ellipse(col, P(24.5, 35.5), (R(3.6), R(2.4)), 0, 0, 360, PIPI, -1, A_)
    cv2.ellipse(col, P(43.5, 35.5), (R(3.6), R(2.4)), 0, 0, 360, PIPI, -1, A_)
    # mata
    for sx in (-1, 1):
        ex = 34 + sx * 5.8
        if mata in ("buka", "kaget", "juling"):
            ax = (3.6, 4.3) if mata == "kaget" else (3.0, 3.6)
            poli(ell((ex, 26.5), ax), PUTIH)
            if mata == "kaget":
                bulat((ex, 26.8), 1.15, HITAM, tepi=False)
            else:
                px = ex - sx * 1.6 if mata == "juling" else ex + 0.4
                bulat((px, 27.3), 1.75, HITAM, tepi=False)
                bulat((px + 0.6, 26.6), 0.55, PUTIH, tepi=False)
        elif mata == "kedip":
            cv2.ellipse(col, P(ex, 27.2), (R(3.0), R(1.5)), 0, 10, 170, GARIS, R(1.0), A_)
        else:  # senang: ^ ^
            cv2.ellipse(col, P(ex, 28.4), (R(3.0), R(2.4)), 0, 195, 345, GARIS, R(1.1), A_)
    # alis
    ay = {"biasa": 21.4, "naik": 18.6, "senang": 20.4}[alis]
    for sx in (-1, 1):
        a, b = (34 + sx * 9.6, ay + 0.6), (34 + sx * 3.4, ay - (0.9 if alis == "naik" else 0.0))
        garis([a, ((a[0] + b[0]) / 2, min(a[1], b[1]) - 0.8), b], KUMIS, 1.5, tepi=False)
    # hidung
    bulat((34, 32.6), 4.1, HIDUNG_W)
    bulat((32.7, 31.3), 1.0, (205, 222, 250), tepi=False)
    # mulut (di bawah kumis)
    if mulut == "tutup":
        cv2.ellipse(col, P(34, 41.0), (R(3.2), R(1.6)), 0, 15, 165, MULUT_W, R(1.0), A_)
    elif mulut == "bicara":
        poli(ell((34, 42.6), (3.4, 2.7)), MULUT_W)
        cv2.ellipse(col, P(34, 43.9), (R(2.0), R(0.9)), 0, 0, 360, LIDAH, -1, A_)
    elif mulut == "lebar":
        poli(ell((34, 40.4), (7.2, 6.8), 0, 0, 180), MULUT_W)
        cv2.fillPoly(col, [ell((34, 40.6), (6.4, 1.7), 0, 0, 180)], PUTIH, A_)
        cv2.fillPoly(col, [ell((34, 45.6), (3.8, 1.7))], LIDAH, A_)
    elif mulut == "o":
        poli(ell((34, 43.3), (2.7, 3.6)), MULUT_W)
    elif mulut == "senyum":
        poli(ell((34, 40.6), (5.2, 3.8), 0, 0, 180), MULUT_W)
        cv2.fillPoly(col, [ell((34, 40.8), (4.6, 1.3), 0, 0, 180)], PUTIH, A_)
    elif mulut == "lidah":
        poli(ell((34, 40.6), (4.2, 2.8), 0, 0, 180), MULUT_W)
        poli(ell((34, 44.8), (2.5, 3.1), 0, 0, 180), LIDAH)
        cv2.line(col, P(34, 42.4), P(34, 45.8), (90, 80, 200), R(0.5), A_)
    # kumis besar melengkung
    poli(ell((28.4, 37.5), (6.9, 3.0), -12), KUMIS)
    poli(ell((39.6, 37.5), (6.9, 3.0), 12), KUMIS)
    for sx in (-1, 1):
        pts = [(34 + sx * (34 - x), y) for x, y in ((22.6, 37.6), (20.4, 37.3), (18.7, 36.0), (18.3, 34.3),
                                                     (19.3, 33.0), (20.8, 33.3), (21.1, 34.5))]
        garis(pts, KUMIS, 1.5)
    # mahkota (dengan topi beludru merah di dalamnya)
    poli(ell((34, 11.5), (11.5, 7.5), 0, 180, 360), JUBAH)
    poli([(21.5, 17), (20.6, 4.2), (26.6, 10.2), (34, 1.8), (41.4, 10.2), (47.4, 4.2), (46.5, 17)], EMAS_R)
    poli([(21.4, 13.2), (46.6, 13.2), (46.5, 17), (21.5, 17)], EMAS_GELAP)
    bulat((20.6, 3.9), 1.6, EMAS_R)
    bulat((34, 1.5), 1.9, EMAS_R)
    bulat((47.4, 3.9), 1.6, EMAS_R)
    bulat((34, 15.1), 1.7, (50, 50, 215))
    bulat((27.6, 15.1), 1.2, (215, 130, 40))
    bulat((40.4, 15.1), 1.2, (80, 185, 50))
    cv2.line(col, P(23.5, 12.2), P(44.5, 12.2), (150, 235, 255), R(0.5), A_)

    # --- lengan ---
    def tangan(c, r=3.2):
        bulat(c, r, KULIT)

    def lengan_baju(pts):
        garis(pts, JUBAH, 6.6)
        a, b = pts[-2], pts[-1]
        k = 0.78
        bulat((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k), 3.4, PUTIH)

    def telapak(c, ang, jari_ang=None, r=3.0):
        if jari_ang:
            for a in jari_ang:
                rad = math.radians(a)
                garis([c, (c[0] + 5.2 * math.cos(rad), c[1] + 5.2 * math.sin(rad))], KULIT, 1.3)
        poli(ell(c, (r * 0.85, r * 1.3), ang), KULIT)

    L, Rr = (17, 54), (51, 54)
    if lengan == "turun":
        lengan_baju([L, (12, 68), (12.5, 78)])
        tangan((12.5, 79.5))
        garis([(55.8, 59), (55.8, 99)], EMAS_R, 1.5)
        bulat((55.8, 56.2), 3.0, (50, 50, 210))
        bulat((55.8, 52.4), 0.9, EMAS_R)
        lengan_baju([Rr, (56, 68), (55.8, 78)])
        tangan((55.8, 79.5))
    elif lengan == "tunjuk":
        lengan_baju([L, (9, 64), (16.5, 70.5)])
        tangan((17.5, 71.5))
        lengan_baju([Rr, (61, 50.5), (67, 45.5)])
        garis([(68.5, 44.4), (75.2, 40.2)], KULIT, 1.7)
        tangan((68.2, 44.6), 3.0)
    elif lengan in ("tepuk_a", "tepuk_b"):
        dx = 8.6 if lengan == "tepuk_a" else 1.9
        lengan_baju([L, (15.5, 67), (34 - dx - 3.5, 63)])
        lengan_baju([Rr, (52.5, 67), (34 + dx + 3.5, 63)])
        telapak((34 - dx, 60.5), 12)
        telapak((34 + dx, 60.5), -12)
    elif lengan == "angkat":
        lengan_baju([L, (8, 46), (7.5, 37)])
        lengan_baju([Rr, (60, 46), (60.5, 37)])
        telapak((7.3, 33.5), 0, (-150, -120, -95, -70))
        telapak((60.7, 33.5), 0, (-110, -85, -60, -30))
    elif lengan == "pipi":
        lengan_baju([L, (10, 48), (18.5, 41)])
        lengan_baju([Rr, (58, 48), (49.5, 41)])
        telapak((21.2, 38.2), -15)
        telapak((46.8, 38.2), 15)
    elif lengan == "perut":
        lengan_baju([L, (12.5, 66), (24, 70)])
        lengan_baju([Rr, (55.5, 66), (44, 70)])
        telapak((26.5, 70.5), 70, r=2.8)
        telapak((41.5, 70.5), -70, r=2.8)
    elif lengan == "telinga":
        lengan_baju([L, (6, 45), (12.5, 34.5)])
        lengan_baju([Rr, (62, 45), (55.5, 34.5)])
        telapak((14.8, 31.0), 25, (-175, -150, -128, -105))
        telapak((53.2, 31.0), -25, (-75, -52, -30, -5))
    return col, al


def _ke_sprite(col, al, skala=0.5):
    """Kanvas 2x (warna, alpha 0..255) -> sprite (P8, I8) ukuran asli."""
    c = cv2.resize(col, None, fx=skala, fy=skala, interpolation=cv2.INTER_AREA).astype(np.float32)
    a = cv2.resize(al, None, fx=skala, fy=skala, interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    return to_sprite(c * a[:, :, None], a)


# ---------------------------------------------------------------------
# Piktogram perintah (digambar langsung, kecil)
# ---------------------------------------------------------------------

def _muka(img, c, rr, warna, t, mata="buka", mulut="garis", ang=0.0):
    x, y = c
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    Q = lambda dx, dy: (int(x + (dx * ca - dy * sa) * rr), int(y + (dx * sa + dy * ca) * rr))
    cv2.ellipse(img, (int(x), int(y)), (int(rr * 0.86), int(rr)), ang, 0, 360, warna, t, A_)
    for sx in (-1, 1):
        if mata == "buka":
            cv2.circle(img, Q(sx * 0.33, -0.15), max(1, int(rr * 0.11)), warna, -1, A_)
        else:
            cv2.ellipse(img, Q(sx * 0.33, -0.1), (max(2, int(rr * 0.2)), max(1, int(rr * 0.1))), ang, 0, 180,
                        warna, t, A_)
    if mulut == "garis":
        cv2.line(img, Q(-0.25, 0.45), Q(0.25, 0.45), warna, t, A_)
    elif mulut == "buka":
        cv2.ellipse(img, Q(0, 0.45), (max(2, int(rr * 0.22)), max(2, int(rr * 0.28))), ang, 0, 360, warna, -1, A_)


def _telapak_ikon(img, c, r, warna, t, n=5, ang=0.0):
    """Telapak tangan mini dengan n jari tegak (5 = termasuk jempol)."""
    x, y = c
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    Q = lambda dx, dy: (int(x + (dx * ca - dy * sa) * r), int(y + (dx * sa + dy * ca) * r))
    cv2.ellipse(img, (int(x), int(y)), (int(r * 0.42), int(r * 0.4)), ang, 0, 360, warna, -1, A_)
    jari4 = [(-0.3, -0.35, -0.42, -1.0), (-0.1, -0.4, -0.12, -1.12), (0.1, -0.4, 0.14, -1.08), (0.3, -0.35, 0.42, -0.92)]
    pakai = {5: [0, 1, 2, 3], 4: [0, 1, 2, 3], 3: [0, 1, 2], 2: [0, 1], 1: [0], 0: []}[n]
    for i in range(4):
        a0, b0, a1, b1 = jari4[i]
        if i in pakai:
            cv2.line(img, Q(a0, b0), Q(a1, b1), warna, max(2, int(r * 0.17)), A_)
        else:
            cv2.circle(img, Q(a0, b0 - 0.08), max(2, int(r * 0.1)), warna, -1, A_)
    if n == 5:
        cv2.line(img, Q(-0.35, 0.05), Q(-0.85, -0.38), warna, max(2, int(r * 0.17)), A_)


def ikon_perintah(img, jenis, c, r, warna=PUTIH, info=None):
    """Piktogram perintah / gerakan (dipakai di balon kata dan strip 'yang terdeteksi')."""
    x, y = float(c[0]), float(c[1])
    t = max(1, int(r / 9))
    P = lambda dx, dy: (int(x + dx * r), int(y + dy * r))
    if jenis in ("kanan", "kiri", "dua"):
        fy = 0.32
        _muka(img, (x, y + fy * r), 0.4 * r, warna, t)
        for sx in ((1,) if jenis == "kanan" else (-1,) if jenis == "kiri" else (-1, 1)):
            cv2.line(img, P(sx * 0.32, 0.55), P(sx * 0.62, -0.25), warna, max(2, int(r * 0.13)), A_)
            _telapak_ikon(img, P(sx * 0.66, -0.42), 0.36 * r, warna, t)
    elif jenis == "mata":
        _muka(img, (x, y), 0.78 * r, warna, t, mata="tutup")
    elif jenis == "mulut":
        _muka(img, (x, y), 0.78 * r, warna, t, mulut="buka")
    elif jenis.startswith("jari"):
        n = int(jenis[4:]) if jenis[4:].isdigit() else 5
        _telapak_ikon(img, P(0, 0.38), 0.75 * r, warna, t, n)
    elif jenis in ("kepal", "jempol"):
        x0, y0, x1, y1 = P(-0.5, -0.25) + P(0.5, 0.65)
        cv2.rectangle(img, (x0, y0), (x1, y1), warna, -1, A_)
        for i in range(4):
            cv2.circle(img, P(-0.375 + i * 0.25, -0.25), max(2, int(r * 0.13)), warna, -1, A_)
        if jenis == "jempol":
            cv2.line(img, P(-0.42, -0.1), P(-0.42, -0.95), warna, max(3, int(r * 0.22)), A_)
        else:
            cv2.line(img, P(-0.5, 0.15), P(0.15, 0.15), HITAM, max(1, int(r * 0.07)), A_)
    elif jenis == "hidung":
        _muka(img, (x, y - 0.05 * r), 0.75 * r, warna, t)
        cv2.circle(img, P(0, 0.02), max(2, int(r * 0.1)), warna, -1, A_)
        cv2.line(img, P(0.85, 0.95), P(0.12, 0.12), warna, max(2, int(r * 0.15)), A_)
        cv2.circle(img, P(0.1, 0.1), max(2, int(r * 0.11)), EMAS, -1, A_)
    elif jenis in ("miring_kanan", "miring_kiri"):
        arah = 1 if jenis == "miring_kanan" else -1
        if info is not None:
            arah = info
        _muka(img, (x, y + 0.08 * r), 0.7 * r, warna, t, ang=22 * arah if arah else 0)
        if arah:
            cv2.ellipse(img, P(0, 0.08), (int(r * 0.95), int(r * 0.95)), 0, -90 - 10 * arah, -90 + 40 * arah, warna, t,
                        A_)
            tip = P(0.95 * math.cos(math.radians(-90 + 40 * arah)), 0.08 + 0.95 * math.sin(math.radians(-90 + 40 * arah)))
            cv2.circle(img, tip, max(2, int(r * 0.11)), warna, -1, A_)
    elif jenis == "tutup_mulut":
        _muka(img, (x, y - 0.05 * r), 0.75 * r, warna, t)
        cv2.ellipse(img, P(0, 0.42), (int(r * 0.5), int(r * 0.24)), 0, 0, 360, warna, -1, A_)
        for i in range(4):
            cv2.line(img, P(-0.35 + i * 0.23, 0.32), P(-0.45 + i * 0.3, -0.05), warna, max(2, int(r * 0.1)), A_)
    elif jenis == "diam":
        _muka(img, (x - 0.15 * r, y + 0.05 * r), 0.7 * r, warna, t)
        for dx in (0.62, 0.86):
            cv2.line(img, P(dx, -0.75), P(dx, -0.2), warna, max(2, int(r * 0.14)), A_)


def _orang(img, c, r, angkat, warna, t):
    """Orang lidi untuk layar aturan."""
    P = lambda dx, dy: (int(c[0] + dx * r), int(c[1] + dy * r))
    cv2.circle(img, P(0, -0.62), int(0.22 * r), warna, t, A_)
    cv2.line(img, P(0, -0.4), P(0, 0.25), warna, t, A_)
    for sx in (-1, 1):
        cv2.line(img, P(0, 0.25), P(sx * 0.24, 0.78), warna, t, A_)
    cv2.line(img, P(0, -0.25), P(-0.32, 0.12), warna, t, A_)
    if angkat:
        cv2.line(img, P(0, -0.25), P(0.3, -0.8), warna, t, A_)
        cv2.circle(img, P(0.32, -0.86), max(2, int(0.07 * r)), warna, -1, A_)
    else:
        cv2.line(img, P(0, -0.25), P(0.32, 0.12), warna, t, A_)


def ikon(img, c, r):
    """Ikon menu GAME: mahkota raja di atas kumis besar."""
    x, y = int(c[0]), int(c[1])
    P = lambda dx, dy: (int(x + dx * r), int(y + dy * r))
    pts = np.array([P(-0.75, 0.05), P(-0.8, -0.75), P(-0.38, -0.3), P(0, -0.9), P(0.38, -0.3), P(0.8, -0.75),
                    P(0.75, 0.05)], np.int32)
    cv2.fillPoly(img, [pts], EMAS_R, A_)
    cv2.polylines(img, [pts], True, EMAS_GELAP, max(1, r // 12), A_)
    for dx, dy, rr in ((-0.8, -0.78, 0.1), (0, -0.93, 0.12), (0.8, -0.78, 0.1)):
        cv2.circle(img, P(dx, dy), max(2, int(rr * r)), EMAS_R, -1, A_)
    cv2.circle(img, P(0, -0.15), max(2, int(0.13 * r)), (50, 50, 215), -1, A_)
    for sx in (-1, 1):
        cv2.ellipse(img, P(sx * 0.33, 0.45), (int(0.38 * r), int(0.17 * r)), sx * 12, 0, 360, KUMIS, -1, A_)
        cv2.ellipse(img, P(sx * 0.7, 0.33), (int(0.13 * r), int(0.13 * r)), 0, 0, 300, KUMIS, max(2, r // 10), A_)


games.IKON["RAJA"] = ikon


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class Raja(Game):
    NAME = "RAJA"
    NEEDS_FACE = True
    HELP = ["RAJA BILANG: lakukan perintah yang diawali \"RAJA BILANG:\" (tahan sebentar) | tanpa itu = JANGAN, diam saja",
            "Layar seperti cermin: tangan KANANmu di kanan layar | 3 nyawa | makin lama makin cepat"]
    TOAST = "RAJA BILANG: lakukan HANYA kalau perintahnya diawali \"RAJA BILANG\"!"

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.rng = random.Random()
        self.T = Teks()
        self.spr = {}
        self._ukuran = None
        self._px = {}
        self._kotak_cache = {}
        self.antre = []          # pemanasan: tulisan / pose raja dibuat satu per frame
        self.antre_paksa = []    # (perintah, tipu, awalan) berikutnya (untuk uji)
        self.netral = None
        self.reset(0.0)

    # ------------------------------------------------------------- status
    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state, self.t0 = "siap", now
        self.skor, self.nyawa = 0, NYAWA
        self.ronde, self.beruntun, self.beruntun_maks, self.betul_total = 0, 0, 0, 0
        self.fase, self.tf = "tunggu", 0.0
        self.cmd, self.tipu, self.awalan, self.durasi, self.tc = None, False, "", WAKTU_AWAL, 0.0
        self.cmd_terakhir, self.tipu_terakhir = None, False
        self.hasil = None        # dict(jenis, judul, sub, poin, t)
        self.banner = None       # (judul, sub, t)
        self.netral, self.sampel, self.t_kal = None, [], None
        self.gt = 0.0
        self.jeda = False
        self.wajah, self.t_wajah, self.wm = None, -9.0, None
        self.D, self.info = set(), deteksi(None, [])[1]
        self.mulai, self.terakhir = {}, {}
        self.base_diam = None
        self.t_netral = None
        self.kilat = -9.0
        self.new_best = False
        self.now = now

    def buttons(self, w, h):
        if self.state == "selesai":
            return self.center_buttons(["RAJA:MAIN LAGI"], w, h, 0.72)
        return []

    def click(self, label, now):
        if label == "RAJA:MAIN LAGI":
            self.reset(now)
            self.sfx("pilih")

    # --------------------------------------------------------- persiapan
    def _siapkan(self, w, h):
        if self._ukuran == (w, h):
            return
        self._ukuran = (w, h)
        self.w, self.h = w, h
        self.spr = {}
        self._px = {}
        self.U = 0.5 * h / RAJA_H  # piksel per satuan raja
        self._buat_raja("diam")
        s = ui_scale(w)
        q = [("raja", k) for k in POSE_RAJA if k != "diam"]
        for teks, warna in (("BETUL!", HIJAU), ("SALAH!", MERAH), ("KENA TIPU!", ORANYE)):
            px = self._px_judul(teks, s)
            for k in (1.3, 1.12, 1.0):
                q.append(("teks", teks, int(px * k) if k != 1.0 else px, warna, "judul"))
        for teks, px, warna in (("LEBIH CEPAT!", 70, EMAS), ("RAJA BILANG:", 34, UNGU_RAJA), ("JEDA", 80, PUTIH),
                                ("RAJA BILANG", 80, EMAS), ("HA HA HA!", 30, EMAS), ("HEBAT!", 46, EMAS)):
            q.append(("teks", teks, int(px * s), warna, "judul"))
        maks = self._maks_teks(s)
        for cmd, v in PERINTAH.items():
            px = self._px_perintah(cmd, maks, s)
            q += [("teks", b, px, HITAM, "judul") for b in v[0]]
        q += [("teks", a, int(34 * s), UNGU_RAJA, "judul") for a in ("AYO:", "SEKARANG:", "CEPAT:", "RAJA MINTA:")]
        for sub in ("TIDAK TERTIPU!", "Raja tidak bilang \"RAJA BILANG\"!", "WAKTU HABIS!", "SALAH TANGAN!",
                    "SALAH ARAH!", "KAMU BERGERAK!", "Raja senang!", "Hebat, kamu seperti patung!"):
            q.append(("teks", sub, pg.pas(sub, int(34 * s), 0.4 * w, "judul"), PUTIH, "judul"))
        for _, _, lab in STRIP:
            q += [("teks", lab, int(12 * s), PUTIH, "tebal"), ("teks", lab, int(12 * s), (150, 150, 150), "tebal")]
        q.append(("teks", "YANG TERDETEKSI:", int(16 * s), (210, 210, 210), "tebal"))
        self.antre = q + self.antre

    def _buat_raja(self, pose):
        col, al = _gambar_raja(self.U * 2, **POSE_RAJA[pose])
        self.spr[pose] = _ke_sprite(col, al)

    def _raja(self, pose):
        if pose not in self.spr:
            self._buat_raja(pose)
        return self.spr[pose]

    def _px_judul(self, teks, s):
        key = ("judul", teks, self.w)
        if key not in self._px:
            self._px[key] = pg.pas(teks, int(84 * s), 0.38 * self.w, "judul")
        return self._px[key]

    def _px_perintah(self, cmd, maks, s):
        key = (cmd, int(maks))
        if key not in self._px:
            px = int(54 * s)
            for baris in PERINTAH[cmd][0]:
                px = min(px, pg.pas(baris, px, maks, "judul"))
            self._px[key] = px
        return self._px[key]

    def _kotak(self, img, x0, y0, x1, y1, r, warna, alpha=1.0, tepi=None, tebal=2):
        """Seperti pg.kotak, tapi isinya disimpan sebagai sprite (jauh lebih cepat untuk kotak yang sama tiap frame)."""
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        W, H = x1 - x0, y1 - y0
        if W < 2 or H < 2:
            return
        r = int(max(1, min(r, W // 2, H // 2)))
        if alpha > 0:
            key = (W, H, r, tuple(warna), round(alpha, 2))
            spr = self._kotak_cache.get(key)
            if spr is None:
                m = np.zeros((H, W), np.uint8)
                cv2.rectangle(m, (r, 0), (W - r, H), 255, -1)
                cv2.rectangle(m, (0, r), (W, H - r), 255, -1)
                for cx, cy in ((r, r), (W - r - 1, r), (r, H - r - 1), (W - r - 1, H - r - 1)):
                    cv2.circle(m, (cx, cy), r, 255, -1, A_)
                a = m.astype(np.float32) * (alpha / 255)
                P = np.empty((H, W, 3), np.float32)
                P[:] = warna
                spr = to_sprite(P * a[:, :, None], a)
                if len(self._kotak_cache) > 80:
                    self._kotak_cache.clear()
                self._kotak_cache[key] = spr
            blit(img, spr[0], spr[1], x0, y0)
        if tepi is not None:
            t = max(1, int(tebal))
            cv2.line(img, (x0 + r, y0), (x1 - r, y0), tepi, t, A_)
            cv2.line(img, (x0 + r, y1), (x1 - r, y1), tepi, t, A_)
            cv2.line(img, (x0, y0 + r), (x0, y1 - r), tepi, t, A_)
            cv2.line(img, (x1, y0 + r), (x1, y1 - r), tepi, t, A_)
            for (cx, cy), a0 in (((x0 + r, y0 + r), 180), ((x1 - r, y0 + r), 270), ((x1 - r, y1 - r), 0),
                                 ((x0 + r, y1 - r), 90)):
                cv2.ellipse(img, (cx, cy), (r, r), 0, a0, a0 + 90, tepi, t, A_)

    # ------------------------------------------------------------ deteksi
    def _tahan(self, k):
        a = self.mulai.get(k)
        return 0.0 if a is None else self.terakhir[k] - a

    def _catat(self, aktif, now):
        for k in aktif:
            self.terakhir[k] = now
            if self.mulai.get(k) is None:
                self.mulai[k] = now
        for k in list(self.mulai):
            if k not in aktif and self.mulai[k] is not None and now - self.terakhir[k] > 0.12:
                self.mulai[k] = None

    def _reset_tahan(self):
        self.mulai, self.terakhir = {}, {}

    # ------------------------------------------------------------- update
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        self.now = now
        dt = min(max(dt, 0.0), 0.1)
        self._siapkan(w, h)
        if self.antre:
            it = self.antre.pop(0)
            if it[0] == "raja":
                self._raja(it[1])
            else:
                self.T.sprite(it[1], it[2], it[3], it[4], None)
        if not self.face_ok:
            return
        if self.faces:
            self.wajah = max(self.faces, key=lambda f: _d(f[234], f[454]) if len(f) > 454 else 0)
            self.t_wajah = now
        elif now - self.t_wajah > INGAT_WAJAH:
            self.wajah = None
        self.D, self.info, self.wm = deteksi(self.wajah, hands, self.netral)
        if self.state == "siap":
            self._update_siap(now)
            return
        if self.state != "main":
            return
        tanpa = now - self.t_wajah
        if not self.jeda and tanpa > TANPA_WAJAH:
            self.jeda = True
            self.sfx("wajah")
        elif self.jeda and self.faces:
            self.jeda = False
            if self.fase == "perintah":  # ulangi waktunya dari awal supaya adil
                self.tc = self.gt
                self._reset_tahan()
                self.base_diam = None
        if self.jeda:
            self._reset_tahan()
            return
        self.gt += dt
        aktif = set(self.D)
        if self.fase == "perintah" and self.cmd == "diam":
            if self.wm is not None:
                if self.base_diam is None and self.gt - self.tc > 0.15:
                    self.base_diam = (self.wm["cx"], self.wm["cy"], self.wm["roll"])
                if self.base_diam is not None:
                    bx, by, br = self.base_diam
                    if (_d((self.wm["cx"], self.wm["cy"]), (bx, by)) > DIAM_GESER * self.wm["fw"]
                            or abs(self.wm["roll"] - br) > 8 or (self.D & GERAK) or self.info["tangan"]):
                        aktif.add("_gerak")
        self._catat(aktif, now)
        if self.fase == "tunggu":
            self._update_tunggu(now)
        elif self.fase == "perintah":
            self._update_perintah(now)
        elif self.fase == "hasil" and self.gt - self.hasil["t"] >= HASIL_DETIK:
            if self.nyawa <= 0:
                self._selesai(now)
            else:
                self._ke_tunggu()

    def _update_siap(self, now):
        m = self.wm
        if m is None or self.info["tangan"]:
            self.sampel, self.t_kal = [], None
        elif self.netral is None:
            if self.t_kal is None:
                self.t_kal = now
            self.sampel.append((m["ear"], m["mulut"], m["roll"]))
            if now - self.t_kal >= KALIBRASI and len(self.sampel) >= 12:
                a = np.array(self.sampel)
                ear, mul, roll = np.median(a, axis=0)
                self.netral = dict(ear=float(max(ear, 0.12)), mulut=float(min(mul, 0.12)),
                                   roll=float(np.clip(roll, -15, 15)))
                self.sfx("pilih")
        if self.netral is not None and now - self.t0 >= SIAP_MIN:
            self.state = "main"
            self.gt, self.fase, self.tf = 0.0, "tunggu", 0.0
            self.sfx("bintang")

    def _level(self, ronde=None):
        return 1 + (self.ronde if ronde is None else ronde) // PER_LEVEL

    def _ke_tunggu(self):
        self.fase, self.tf = "tunggu", self.gt
        self.t_netral = None
        if self.ronde > 0 and self.ronde % PER_LEVEL == 0:
            lv = self._level()
            self.banner = ("LEBIH CEPAT!", f"LEVEL {lv}  |  waktu {self._waktu(lv):.1f} detik", self.gt)
            self.sfx("petir")

    def _waktu(self, lv):
        return max(WAKTU_MIN, WAKTU_AWAL - 0.34 * (lv - 1))

    def _update_tunggu(self, now):
        netral = not self.D and not self.info["tangan"]
        if netral:
            if self.t_netral is None:
                self.t_netral = now
        else:
            self.t_netral = None
        jeda_min = 1.5 if self.banner is not None and self.gt - self.banner[2] < 1.5 else 0.55
        if self.gt - self.tf >= jeda_min and self.t_netral is not None and now - self.t_netral >= 0.25:
            self._mulai_perintah()

    def _pilih_perintah(self):
        if self.antre_paksa:
            c = self.antre_paksa.pop(0)
            cmd, tipu = c[0], c[1]
            awalan = c[2] if len(c) > 2 else ("RAJA BILANG:" if not tipu else "")
            return cmd, tipu, awalan
        lv = self._level()
        pil = [(k, v[3]) for k, v in PERINTAH.items() if v[1] <= lv and k != self.cmd_terakhir]
        cmd = self.rng.choices([k for k, _ in pil], [b for _, b in pil])[0]
        tipu = (self.ronde >= 2 and cmd != "diam" and not (self.tipu_terakhir and lv <= 2)
                and self.rng.random() < PELUANG_TIPU)
        if not tipu:
            return cmd, False, "RAJA BILANG:"
        umpan = [""] if lv <= 1 else ["", "", "AYO:"] if lv == 2 else ["", "AYO:", "SEKARANG:"] if lv == 3 else \
            ["", "AYO:", "SEKARANG:", "CEPAT:", "RAJA MINTA:"]
        return cmd, True, self.rng.choice(umpan)

    def _mulai_perintah(self):
        cmd, tipu, awalan = self._pilih_perintah()
        self.cmd, self.tipu, self.awalan = cmd, tipu, awalan
        lv = self._level()
        self.durasi = (max(2.0, self._waktu(lv) + 0.6) if cmd == "diam" else self._waktu(lv) + PERINTAH[cmd][2])
        self.fase, self.tc = "perintah", self.gt
        self.base_diam = None
        self._reset_tahan()
        self.banner = None
        self.sfx("pilih")

    def _update_perintah(self, now):
        cmd, lewat = self.cmd, self.gt - self.tc
        habis = lewat >= self.durasi
        if cmd == "diam":
            if self._tahan("_gerak") >= 0.15:
                return self._nilai("salah", "KAMU BERGERAK!")
            if habis:
                return self._nilai("betul", "Hebat, kamu seperti patung!", 120)
            return
        if self.tipu:
            if max(self._tahan(k) for k in KELOMPOK.get(cmd, {cmd})) >= TAHAN:
                return self._nilai("tipu", "Raja tidak bilang \"RAJA BILANG\"!")
            if habis:
                return self._nilai("betul", "TIDAK TERTIPU!", 120)
            return
        if self._tahan(cmd) >= TAHAN:
            sisa = max(0.0, 1 - lewat / self.durasi)
            return self._nilai("betul", None, 100 + int(50 * sisa))
        kon = KONFLIK.get(cmd)
        if kon and max(self._tahan(k) for k in kon[0]) >= TAHAN_KONFLIK:
            return self._nilai("salah", kon[1])
        if habis:
            return self._nilai("salah", "WAKTU HABIS!")

    def _nilai(self, jenis, sub, poin=0):
        self.ronde += 1
        self.cmd_terakhir, self.tipu_terakhir = self.cmd, self.tipu
        if jenis == "betul":
            self.beruntun += 1
            self.betul_total += 1
            self.beruntun_maks = max(self.beruntun_maks, self.beruntun)
            kali = min(3, 1 + self.beruntun // 5)
            poin *= kali
            self.skor += poin
            pujian = self.beruntun in (3, 5, 10, 15, 20, 30)
            if sub is None:
                sub = f"BERUNTUN {self.beruntun}!" if self.beruntun >= 3 else "Raja senang!"
            self.hasil = dict(jenis="betul", judul="BETUL!", sub=sub, poin=poin, kali=kali, t=self.gt, puji=pujian,
                              lolos=self.tipu)
            self.sfx("combo" if pujian else "bintang" if self.tipu else "benar")
        else:
            self.beruntun = 0
            self.nyawa -= 1
            self.kilat = self.now
            judul = "KENA TIPU!" if jenis == "tipu" else "SALAH!"
            self.hasil = dict(jenis=jenis, judul=judul, sub=sub, poin=0, kali=1, t=self.gt, puji=False, lolos=False)
            self.sfx("lewat" if jenis == "tipu" else "salah")
        self.fase = "hasil"

    def _selesai(self, now):
        self.state, self.t0 = "selesai", now
        self.new_best = self.skor > 0 and self.scores.submit("raja", self.skor)
        self.sfx("menang" if self.new_best else "kalah")

    # --------------------------------------------------------------- draw
    def _pose_raja(self, now):
        if self.state == "siap":
            return "bicara_a" if int(now * 7) % 2 == 0 and (now - self.t0) % 3.0 < 1.6 else "bicara_b"
        if self.state == "selesai":
            return "tawa"
        if self.jeda:
            return "diam"
        if self.fase == "hasil":
            h = self.hasil
            if h["jenis"] == "tipu" or h["jenis"] == "salah":
                return "tawa"
            if h.get("lolos"):
                return "kaget"
            if h.get("puji"):
                return "tepuk_a" if int(now * 7) % 2 == 0 else "tepuk_b"
            return "senang"
        if self.fase == "perintah":
            lewat = self.gt - self.tc
            if self.cmd == "diam" and lewat > 0.7:
                return "konyol"
            if lewat < 0.9:
                return "bicara_a" if int(now * 8) % 2 == 0 else "bicara_b"
            return "bicara_b"
        if self.banner is not None and self.gt - self.banner[2] < 1.5:
            return "angkat"
        return "kedip" if (now % 3.4) < 0.14 else "diam"

    def _gambar_raja_layar(self, img, now, s):
        h, w = img.shape[:2]
        pose = self._pose_raja(now)
        P8, I8 = self._raja(pose)
        x = int(0.004 * w)
        y = h - I8.shape[0] + int(3 * s * math.sin(now * 2.2))
        if pose == "tawa":
            x += int(5 * s * math.sin(now * 40))
            y += int(-abs(6 * s * math.sin(now * 9)))
        elif pose == "konyol":
            x += int(7 * s * math.sin(now * 11))
        elif pose == "angkat":
            y -= int(abs(10 * s * math.sin(now * 8)))
        blit(img, P8, I8, x, y)
        if pose in ("tepuk_b",):
            cx, cy = x + int(34 * self.U), y + int(57 * self.U)
            for a in (-60, -90, -120):
                r0, r1 = 7 * self.U, 10 * self.U
                ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                cv2.line(img, (int(cx + ca * r0), int(cy + sa * r0)), (int(cx + ca * r1), int(cy + sa * r1)),
                         EMAS, max(2, int(3 * s)), A_)
        if pose == "tawa" and self.state == "main":
            k = int(now * 3) % 2
            self.T.draw(img, "HA HA HA!", x + 51 * self.U + k * 6 * s, y + 21 * self.U, int(30 * s), EMAS, "judul")
        return x, y

    def _balon(self, s):
        h, w = self.h, self.w
        x0, x1 = int(0.02 * w), int(0.58 * w)
        y0 = int(self.top + 66 * s)
        y1 = y0 + int(0.29 * h)
        return x0, y0, x1, y1

    def _maks_teks(self, s):
        x0, y0, x1, y1 = self._balon(s)
        rI = int(0.068 * self.h)
        icx = x1 - rI - int(34 * s)
        return (icx - rI - int(24 * s)) - (x0 + int(28 * s))

    def _gambar_balon(self, img, now, s, redup=False):
        x0, y0, x1, y1 = self._balon(s)
        h, w = img.shape[:2]
        tip = (int(0.135 * w), int(h - 0.5 * h + 6 * self.U))
        ekor = np.array([(int(0.15 * w), y1 - 4), (int(0.215 * w), y1 - 4), tip], np.int32)
        cv2.fillPoly(img, [ekor], (250, 250, 250), A_)
        cv2.polylines(img, [ekor], True, HITAM, max(2, int(3 * s)), A_)
        self._kotak(img, x0, y0, x1, y1, 28 * s, (250, 250, 250), 1.0, tepi=HITAM, tebal=max(2, int(3 * s)))
        cv2.line(img, (int(0.15 * w) + 3, y1 - 2), (int(0.215 * w) - 3, y1 - 2), (250, 250, 250), max(3, int(5 * s)))
        cmd = self.cmd
        if cmd is None:
            return
        rI = int(0.068 * h)
        icx, icy = x1 - rI - int(34 * s), (y0 + y1) // 2 - int(6 * s)
        maks = self._maks_teks(s)
        tx = x0 + int(28 * s) + maks / 2
        if self.awalan:
            warna = UNGU_RAJA
            self.T.draw(img, self.awalan, tx, y0 + 0.2 * (y1 - y0), int(34 * s), warna, "judul", center=True)
        px = self._px_perintah(cmd, maks, s)
        b = PERINTAH[cmd][0]
        for i, baris in enumerate(b):
            self.T.draw(img, baris, tx, y0 + (0.47 + 0.27 * i) * (y1 - y0), px, HITAM, "judul", center=True)
        ikon_perintah(img, cmd, (icx, icy), rI * 0.78, (60, 60, 70))
        # sisa waktu: cincin di sekeliling ikon + batang di bawah
        if self.fase == "perintah":
            k = max(0.0, 1 - (self.gt - self.tc) / self.durasi)
        else:
            k = 0.0
        col = HIJAU if k > 0.5 else EMAS if k > 0.25 else MERAH
        cv2.circle(img, (icx, icy), rI + int(10 * s), (215, 215, 215), max(3, int(7 * s)), A_)
        if k > 0:
            cv2.ellipse(img, (icx, icy), (rI + int(10 * s), rI + int(10 * s)), -90, 0, 360 * k, col,
                        max(3, int(7 * s)), A_)
            bx0, bx1, by = x0 + int(28 * s), x1 - int(28 * s), y1 - int(16 * s)
            cv2.line(img, (bx0, by), (bx1, by), (220, 220, 220), max(3, int(8 * s)), A_)
            cv2.line(img, (bx0, by), (int(bx0 + (bx1 - bx0) * k), by), col, max(3, int(8 * s)), A_)
        if redup:
            sub = img[max(0, y0):y1, max(0, x0):x1]
            cv2.convertScaleAbs(sub, dst=sub, alpha=0.55, beta=0.45 * 235)

    def _gambar_tunggu(self, img, now, s):
        """Balon kecil saat menunggu pemain kembali ke posisi biasa."""
        if self.t_netral is not None or self.gt - self.tf < 0.8:
            return
        h, w = img.shape[:2]
        if self.info["tangan"]:
            teks = "Turunkan tanganmu dulu..."
        elif self.info["mata"]:
            teks = "Buka matamu..."
        elif self.info["mulut"]:
            teks = "Tutup mulutmu..."
        elif self.info["miring"]:
            teks = "Tegakkan kepalamu..."
        elif self.wm is None:
            teks = "Hadapkan wajahmu ke kamera..."
        else:
            teks = "Posisi biasa dulu..."
        x0, y0 = int(0.03 * w), int(h * 0.5 - 0.1 * h)
        px = int(28 * s)
        tw = pg.lebar_teks(teks, px)
        self._kotak(img, x0, y0, x0 + tw + 40 * s, y0 + 58 * s, 20 * s, (250, 250, 250), 0.95, tepi=HITAM,
                 tebal=max(2, int(2 * s)))
        self.T.draw(img, teks, x0 + 20 * s, y0 + 12 * s, px, HITAM)

    def _gambar_hasil(self, img, now, s):
        h, w = img.shape[:2]
        r = self.hasil
        k = self.gt - r["t"]
        op = max(0.0, min(1.0, (HASIL_DETIK - k) / 0.3))
        warna = {"betul": HIJAU, "salah": MERAH, "tipu": ORANYE}[r["jenis"]]
        px0 = self._px_judul(r["judul"], s)
        px = int(px0 * 1.3) if k < 0.05 else int(px0 * 1.12) if k < 0.1 else px0
        cx, cy = 0.79 * w, 0.3 * h
        self.T.draw(img, r["judul"], cx, cy, px, warna, "judul", op=op, center=True)
        if r["sub"]:
            self.T.draw(img, r["sub"], cx, cy + 80 * s, pg.pas(r["sub"], int(34 * s), 0.4 * w, "judul"), PUTIH, "judul",
                        op=op, center=True)
        if r["poin"]:
            teks = f"+{r['poin']}" + (f"  (x{r['kali']})" if r["kali"] > 1 else "")
            self.T.draw(img, teks, cx, cy + 135 * s - 30 * s * min(1.0, k), int(44 * s), EMAS, "judul", op=op,
                        center=True)
        if r.get("puji"):
            self.T.draw(img, "HEBAT!", cx, cy - 78 * s, int(46 * s), EMAS, "judul", op=op, center=True)

    def _gambar_cincin_tahan(self, img, s):
        """Cincin di sekeliling wajah: terisi selama gerakan yang diminta ditahan."""
        if self.fase != "perintah" or self.wm is None or self.cmd == "diam":
            return
        if self.tipu:
            k = max(self._tahan(c) for c in KELOMPOK.get(self.cmd, {self.cmd})) / TAHAN
            col = ORANYE
        else:
            k = self._tahan(self.cmd) / TAHAN
            col = HIJAU
        if k <= 0:
            return
        m = self.wm
        c = (int(m["cx"]), int(m["cy"]))
        r = int(0.75 * max(m["fw"], (m["dagu"] - m["atas"]) * 0.8))
        cv2.ellipse(img, c, (r, r), -90, 0, 360 * min(1.0, k), col, max(4, int(8 * s)), A_)

    def _gambar_strip(self, img, now, s):
        h, w = img.shape[:2]
        n = len(STRIP)
        cw, gap = int(60 * s), int(7 * s)
        x0 = w - int(18 * s) - n * cw - (n - 1) * gap
        bawah = int(h * 0.83)  # 17% bawah layar dipakai main.py: teks bantuan (kiri) dan watermark (kanan)
        y0 = bawah - int(10 * s) - cw - int(16 * s)
        target = STRIP_ID.get(self.cmd) if self.fase == "perintah" else None
        self._kotak(img, x0 - 10 * s, y0 - 34 * s, w - 8 * s, bawah, 16 * s, (20, 20, 28), 0.5)
        self.T.draw(img, "YANG TERDETEKSI:", x0, y0 - 30 * s, int(16 * s), (210, 210, 210))
        info = self.info
        for i, (kunci, jenis, label) in enumerate(STRIP):
            x = x0 + i * (cw + gap)
            if kunci == "jari":
                nyala = info["jari"] is not None
            elif kunci == "miring":
                nyala = info["miring"] != 0
            else:
                nyala = bool(info[kunci])
            if nyala:
                self._kotak(img, x, y0, x + cw, y0 + cw + 14 * s, 10 * s, (70, 190, 90), 0.9)
            if kunci == target:
                self._kotak(img, x - 3 * s, y0 - 3 * s, x + cw + 3 * s, y0 + cw + 17 * s, 12 * s, (0, 0, 0), 0.0,
                         tepi=EMAS, tebal=max(2, int(3 * s)))
            warna = PUTIH if nyala else (150, 150, 150)
            c = (x + cw / 2, y0 + cw * 0.46)
            if kunci == "jari" and nyala:
                self.T.draw(img, str(info["jari"]), c[0], c[1], int(34 * s), PUTIH, "judul", center=True)
            elif kunci == "miring":
                ikon_perintah(img, jenis, c, cw * 0.36, warna, info=info["miring"])
            else:
                ikon_perintah(img, jenis, c, cw * 0.36, warna)
            self.T.draw(img, label, x + cw / 2, y0 + cw + 2 * s, int(12 * s), warna, center=True)

    def _gambar_hud(self, img, now, s):
        top = self.top
        draw_score_lives(img, top, self.skor, self.nyawa, s, NYAWA)
        if self.state == "main":
            self.T.draw(img, f"RONDE {self.ronde + (0 if self.fase == 'hasil' else 1)}", 18 * s, top + 16 * s,
                        int(24 * s), PUTIH, "judul")
            self.T.draw(img, f"LEVEL {self._level()}", 18 * s, top + 44 * s, int(18 * s), (200, 200, 200))
            if self.beruntun >= 2:
                kali = min(3, 1 + self.beruntun // 5)
                teks = f"BERUNTUN {self.beruntun}" + (f"  x{kali}" if kali > 1 else "")
                tw = pg.lebar_teks(teks, int(24 * s), "judul")
                self.T.draw(img, teks, self.w - 18 * s - tw, top + 16 * s, int(24 * s), EMAS, "judul")

    def _layar_siap(self, img, now, s):
        h, w = img.shape[:2]
        T = self.T
        cx = 0.6 * w
        T.draw(img, "RAJA BILANG", cx, h * 0.15, int(80 * s), EMAS, "judul", center=True)
        T.draw(img, "Turuti perintah Raja... tapi HANYA kalau dia bilang \"RAJA BILANG\"!", cx, h * 0.23,
               pg.pas("Turuti perintah Raja... tapi HANYA kalau dia bilang \"RAJA BILANG\"!", int(28 * s), 0.7 * w),
               PUTIH, center=True)
        pw, ph, gap = int(0.27 * w), int(0.40 * h), int(0.025 * w)
        y0 = int(0.28 * h)
        for i in range(2):
            x0 = int(cx - pw - gap / 2) if i == 0 else int(cx + gap / 2)
            warna = HIJAU if i == 0 else MERAH
            self._kotak(img, x0, y0, x0 + pw, y0 + ph, 18 * s, (25, 25, 32), 0.82, tepi=warna, tebal=max(2, int(4 * s)))
            bx0, by0, bx1, by1 = x0 + int(16 * s), y0 + int(14 * s), x0 + pw - int(16 * s), y0 + int(0.125 * h)
            self._kotak(img, bx0, by0, bx1, by1, 14 * s, (250, 250, 250), 1.0)
            mx = (bx0 + bx1) / 2
            if i == 0:
                T.draw(img, "RAJA BILANG:", mx, by0 + 0.3 * (by1 - by0), int(20 * s), UNGU_RAJA, "judul", center=True)
            T.draw(img, "ANGKAT TANGAN!", mx, by0 + 0.68 * (by1 - by0),
                   pg.pas("ANGKAT TANGAN!", int(26 * s), (bx1 - bx0) - 24 * s, "judul"), HITAM, "judul", center=True)
            angkat = i == 0 and (now - self.t0) % 2.0 > 0.6
            _orang(img, (int(x0 + pw * 0.22), int(y0 + ph * 0.7)), 0.12 * h, angkat, PUTIH, max(2, int(4 * s)))
            kx = x0 + pw * 0.62
            c = (int(kx), int(y0 + 0.19 * h))
            if i == 0:
                cv2.polylines(img, [np.array([(c[0] - 18 * s, c[1]), (c[0] - 4 * s, c[1] + 14 * s),
                                              (c[0] + 20 * s, c[1] - 14 * s)], np.int32)], False, warna,
                              max(3, int(6 * s)), A_)
            else:
                d = int(16 * s)
                cv2.line(img, (c[0] - d, c[1] - d), (c[0] + d, c[1] + d), warna, max(3, int(6 * s)), A_)
                cv2.line(img, (c[0] - d, c[1] + d), (c[0] + d, c[1] - d), warna, max(3, int(6 * s)), A_)
            judul = "LAKUKAN!" if i == 0 else "JANGAN!"
            T.draw(img, judul, kx, y0 + 0.265 * h, pg.pas(judul, int(36 * s), 0.6 * pw, "judul"), warna, "judul",
                   center=True)
            sub = "kalau ada RAJA BILANG" if i == 0 else "tanpa RAJA BILANG"
            T.draw(img, sub, kx, y0 + 0.33 * h, pg.pas(sub, int(17 * s), 0.66 * pw), (220, 220, 220), center=True)
        y = h * 0.74
        if self.wm is None:
            T.draw(img, "Hadapkan wajahmu ke kamera", cx, y, int(30 * s), EMAS, "judul", center=True)
        elif self.netral is None:
            if self.info["tangan"]:
                T.draw(img, "Turunkan tangan dulu ya...", cx, y, int(30 * s), EMAS, "judul", center=True)
            else:
                k = 0.0 if self.t_kal is None else min(1.0, (now - self.t_kal) / KALIBRASI)
                T.draw(img, "Wajah biasa, tangan turun... (kalibrasi)", cx, y, int(28 * s), PUTIH, center=True)
                cv2.ellipse(img, (int(cx), int(y + 52 * s)), (int(18 * s), int(18 * s)), -90, 0, 360 * k, EMAS,
                            max(3, int(5 * s)), A_)
        else:
            sisa = SIAP_MIN - (now - self.t0)
            T.draw(img, "SIAP?" if sisa > 0.8 else "MULAI!", cx, y + 10 * s, int(54 * s), EMAS, "judul", center=True)
        # di antara kartu dan teks status: 15% bawah layar dipakai teks bantuan main.py
        T.draw(img, "Layar seperti cermin: tangan KANANmu ada di sisi KANAN layar", cx, h * 0.695, int(18 * s),
               (210, 210, 210), center=True)

    def draw(self, img, now):
        h, w = img.shape[:2]
        if self._ukuran != (w, h):
            self._siapkan(w, h)
        s = ui_scale(w)
        T = self.T
        if not self.face_ok:
            cv2.convertScaleAbs(img, dst=img, alpha=0.5)
            self._gambar_raja_layar(img, now, s)
            T.draw(img, "RAJA BILANG butuh model wajah (face_landmarker.task)", w * 0.58, h * 0.45,
                   int(30 * s), EMAS, "judul", center=True)
            T.draw(img, "jalankan ./retrolens.sh on (diunduh otomatis)", w * 0.58, h * 0.45 + 50 * s, int(24 * s),
                   PUTIH, center=True)
            return
        if self.state == "siap":
            cv2.convertScaleAbs(img, dst=img, alpha=0.5)
            self._gambar_raja_layar(img, now, s)
            self._layar_siap(img, now, s)
            return
        if self.state == "selesai":
            # sama seperti games.draw_game_over, tapi digelapkan dengan convertScaleAbs (jauh lebih cepat)
            cv2.convertScaleAbs(img, dst=img, alpha=0.5)
            text_center(img, "RAJA MENANG!", w / 2, h * 0.34, 1.4 * s, (255, 255, 255), 3)
            text_center(img, f"SKOR: {self.skor}", w / 2, h * 0.46, 1.6 * s, (0, 255, 255), 4)
            text_center(img, f"RONDE {self.ronde}  |  BENAR {self.betul_total}  |  BERUNTUN TERBAIK {self.beruntun_maks}",
                        w / 2, h * 0.54, 0.9 * s, (255, 255, 255), 2)
            text_center(img, "REKOR BARU!" if self.new_best else f"TERBAIK: {self.scores.best('raja')}", w / 2,
                        h * 0.62, 0.9 * s, (80, 230, 80) if self.new_best else (220, 220, 220), 2)
            self._gambar_raja_layar(img, now, s)
            return
        # --- main ---
        if now - self.kilat < 0.25:
            op = 0.35 * (1 - (now - self.kilat) / 0.25)
            cv2.convertScaleAbs(img, dst=img, alpha=1 - op)
            cv2.add(img, (int(40 * op), int(40 * op), int(220 * op), 0), dst=img)  # skalar bulat = jalur cepat
        self._gambar_cincin_tahan(img, s)
        self._gambar_raja_layar(img, now, s)
        if self.fase in ("perintah", "hasil") and self.cmd is not None:
            self._gambar_balon(img, now, s, redup=self.fase == "hasil")
        elif self.fase == "tunggu":
            self._gambar_tunggu(img, now, s)
        if self.fase == "hasil" and self.hasil is not None:
            self._gambar_hasil(img, now, s)
        if self.banner is not None and self.fase == "tunggu":
            k = self.gt - self.banner[2]
            op = max(0.0, min(1.0, k / 0.2, (1.6 - k) / 0.3))
            if op > 0.01:
                T.draw(img, self.banner[0], 0.6 * w, 0.32 * h, int(70 * s), EMAS, "judul", op=op, center=True)
                T.draw(img, self.banner[1], 0.6 * w, 0.32 * h + 66 * s, int(28 * s), PUTIH, op=op, center=True)
        self._gambar_strip(img, now, s)
        self._gambar_hud(img, now, s)
        if self.jeda:
            cv2.convertScaleAbs(img, dst=img, alpha=0.45)
            self._gambar_raja_layar(img, now, s)
            T.draw(img, "JEDA", w * 0.58, h * 0.38, int(80 * s), PUTIH, "judul", center=True)
            T.draw(img, "Wajahmu tidak terlihat", w * 0.58, h * 0.48, int(36 * s), EMAS, "judul", center=True)
            T.draw(img, "hadapkan wajahmu ke kamera untuk lanjut", w * 0.58, h * 0.55, int(24 * s), PUTIH,
                   center=True)
