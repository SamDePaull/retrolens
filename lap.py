"""Retrolens - permainan LAP KACA: kaca di depan kamera makin kotor, bersihkan dengan telapak tangan!

Kotoran menempel di atas gambar kamera (di atas wajahmu sendiri):
  EMBUN   kaca buram keputihan. Sekali usap langsung bersih, tapi pelan-pelan merayap lagi dari pinggir layar.
  LUMPUR  cipratan truk lumpur & hujan lumpur, menetes ke bawah. Perlu 2-3 kali usap dan meninggalkan bekas tipis.
  BURUNG  burung iseng terbang lewat dan menjatuhkan kotoran. Nilainya paling besar.
  SAUS    botol saus nakal muncrat zig-zag. Lengket: 2 kali usap.
  KUCING  kucing lewat meninggalkan jejak kaki berlumpur.

Cara main:
  USAP layar dengan TELAPAK TANGAN TERBUKA yang BERGERAK (boleh dua tangan sekaligus).
  Telapak yang diam atau tangan mengepal tidak mengelap.
  Tiap BABAK (35 detik) capai BERSIH 90% sebelum waktu habis: sisa waktu jadi bonus, bersih 100% = KINCLONG!
  Waktu habis = nyawa berkurang (3 nyawa). Babak berikutnya makin banyak pengacau.
  Pengacau selalu diumumkan dulu (AWAS! BURUNG DARI KIRI!), jadi siapkan tanganmu.
  Mengelap terus tanpa berhenti = COMBO (poin sampai x2).
  Tangan tidak terlihat = waktu berhenti dulu.
"""
import math

import cv2
import numpy as np

import games
import jari
from games import Game, dim, draw_score_lives, progress_ring, ui_scale

# ===================== PENGATURAN =====================
LAMA_BABAK = 35.0       # detik per babak (bot uji beres 6-13 detik; pemain sungguhan lebih lambat)
TARGET = 0.90           # babak beres kalau layar sudah sebersih ini (0-1)
NYAWA = 3
KUAS = 1.25             # jari-jari kain lap = KUAS x ukuran tangan (pergelangan -> pangkal jari tengah)
KUAS_MIN = 0.075        # ...tapi minimal segini x tinggi layar (tangan yang jauh dari kamera tetap enak dipakai)
GERAK_MIN = 1.2         # telapak harus bergerak minimal segini x ukuran tangan per detik supaya mengelap
USAP_LUMPUR = 2.5       # berapa kali usap untuk membersihkan lumpur tebal (embun selalu sekali usap)
RAYAP = 0.12            # kecepatan embun merayap lagi dari pinggir (naik sedikit tiap babak)
BONUS_DETIK = 4         # poin bonus per detik sisa waktu saat babak beres
BONUS_KINCLONG = 50     # bonus kalau layar bersih 100%
SKALA = 4               # kotoran dihitung di resolusi layar / SKALA (besar = lebih ringan, tepinya lebih buram)
# ======================================================

LAMA_SIAP, LAMA_INTRO, LAMA_BERES, LAMA_GAGAL, LAMA_SAPU = 3.2, 1.9, 2.0, 1.9, 1.0

# Lapisan kotoran, urutan gambar dari bawah ke atas ("noda" = bekas tipis usapan lumpur, hanya hiasan)
LAPISAN = ("embun", "noda", "lumpur", "saus", "tai")
KUAT = {"embun": 1.4, "noda": 1.2, "lumpur": 1.0 / (1.5 * USAP_LUMPUR), "saus": 0.36, "tai": 0.36}  # daya hapus
BOBOT = {"embun": 1.0, "noda": 0.0, "lumpur": 1.4, "saus": 1.6, "tai": 3.0}  # poin per kotoran yang terhapus
AMBANG = {"embun": 0.18, "lumpur": 0.14, "saus": 0.12, "tai": 0.12}  # di atas ini sel dihitung masih kotor
MAKS = {"embun": 1.0, "noda": 0.12, "lumpur": 1.6, "saus": 1.3, "tai": 1.3}

GARIS = (35, 30, 30)  # garis tepi karakter
SUARA_AWAS = {"burung": "lewat", "truk_kecil": "robot", "truk": "robot", "hujan": "petir", "awan": "hapus",
              "kucing": "seri", "saus": "tembak"}


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def palm(p):
    return (sum(p[i][0] for i in (0, 5, 9, 13, 17)) / 5, sum(p[i][1] for i in (0, 5, 9, 13, 17)) / 5)


def _gelap(img, x0, y0, x1, y1, warna, a):
    """Kotak tembus pandang (lebih cepat dari games.blend_rect untuk kotak besar)."""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1)), min(h, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    roi = img[y0:y1, x0:x1]
    cv2.convertScaleAbs(roi, dst=roi, alpha=1 - a)
    cv2.add(roi, (warna[0] * a, warna[1] * a, warna[2] * a, 0), dst=roi)


def _teks(img, s, cx, y, sc, warna, tebal=2, kiri=False):
    """Teks bergaris tepi hitam, rata tengah di cx (atau rata kiri kalau kiri=True)."""
    tebal = max(2, tebal)  # OpenCV 5: teks tebal 1 lebih sempit dari tebal >= 2, garis tepinya jadi bergeser (bayangan ganda)
    tw = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, sc, tebal)[0][0]
    org = (int(cx if kiri else cx - tw / 2), int(y))
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, sc, (0, 0, 0), tebal + max(2, int(tebal * 1.2)), cv2.LINE_AA)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, sc, warna, tebal, cv2.LINE_AA)


def _norm(a):
    a = a - a.min()
    return (a / max(1e-6, float(a.max()))).astype(np.float32)


# ---------------------------------------------------------------------
# Kaca: semua kotoran di resolusi kecil + cara menggambarnya ke layar
# ---------------------------------------------------------------------

class Kaca:
    def __init__(self, w, h):
        self.w, self.h = w, h
        gw, gh = max(64, int(round(w / SKALA))), max(36, int(round(h / SKALA)))
        self.gw, self.gh = gw, gh
        self.kx, self.ky = gw / w, gh / h
        self.L = {n: np.zeros((gh, gw), np.float32) for n in LAPISAN}
        self.tetes = []  # [x, y, vy, umur, tebal, lapisan, jari-jari] di koordinat sel
        self.rng = np.random.default_rng()
        rng = np.random.default_rng(5)
        kasar = _norm(cv2.GaussianBlur(rng.random((gh, gw)).astype(np.float32), (0, 0), 2.2))
        halus = _norm(cv2.GaussianBlur(rng.random((gh, gw)).astype(np.float32), (0, 0), 0.7))
        tex = (kasar * 0.7 + halus * 0.3)[..., None]

        def campur(gelap, terang):
            g, t = np.float32(gelap), np.float32(terang)
            return g + (t - g) * tex

        self.dasar = {"lumpur": campur((26, 50, 84), (66, 108, 150)),
                      "saus": campur((22, 24, 150), (60, 70, 235)),
                      "tai": campur((205, 222, 226), (238, 248, 250))}
        self.dasar = {n: np.clip(v, 0, 255).astype(np.uint8) for n, v in self.dasar.items()}
        self.inti_tai = np.full((gh, gw, 3), (95, 145, 125), np.uint8)
        self.kilap = {"lumpur": 60.0, "saus": 130.0, "tai": 35.0}
        self.c_embun = np.full((gh, gw, 3), (246, 242, 236), np.uint8)
        self.c_noda = np.full((gh, gw, 3), (70, 95, 125), np.uint8)
        bintik = (rng.random((gh, gw)) > 0.993).astype(np.float32)
        self.bintik = cv2.cvtColor(np.clip(cv2.GaussianBlur(bintik, (0, 0), 0.6) * 90, 0, 255).astype(np.uint8),
                                   cv2.COLOR_GRAY2BGR)
        yy, xx = np.mgrid[0:gh, 0:gw]
        de = np.minimum(np.minimum(xx, gw - 1 - xx), np.minimum(yy, gh - 1 - yy)).astype(np.float32)
        self.jarak = de / max(1.0, float(de.max()))          # 0 di pinggir layar, 1 di tengah
        self.tepi = np.clip(1 - de / (0.07 * gh), 0, 1)      # sumber embun yang merayap dari pinggir

    def kosongkan(self):
        for a in self.L.values():
            a[:] = 0
        self.tetes = []

    # --- mengotori ---
    def _tempel(self, nama, m, cx, cy, tebal):
        L = self.L[nama]
        mh, mw = m.shape
        x0, y0 = int(round(cx)) - mw // 2, int(round(cy)) - mh // 2
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(self.gw, x0 + mw), min(self.gh, y0 + mh)
        if xb <= xa or yb <= ya:
            return
        roi = L[ya:yb, xa:xb]
        np.minimum(roi + m[ya - y0:yb - y0, xa - x0:xb - x0] * np.float32(tebal), np.float32(MAKS[nama]), out=roi)

    def _bentuk_ciprat(self, r, rng):
        R = int(math.ceil(r * 2.1)) + 2
        m = np.zeros((2 * R + 1, 2 * R + 1), np.uint8)
        for _ in range(4):  # inti tidak bulat sempurna
            o = rng.normal(0, r * 0.18, 2)
            cv2.circle(m, (int(R + o[0]), int(R + o[1])), max(1, int(r * rng.uniform(0.72, 1.0))), 255, -1, cv2.LINE_AA)
        for _ in range(int(rng.integers(5, 10))):  # tetesan kecil di sekeliling + garis cipratan
            a, dd = rng.uniform(0, 2 * math.pi), r * rng.uniform(1.05, 1.9)
            q = (int(R + math.cos(a) * dd), int(R + math.sin(a) * dd))
            rr = max(1, int(round(r * rng.uniform(0.12, 0.34))))
            cv2.line(m, (R, R), q, 255, max(1, int(rr * 0.9)), cv2.LINE_AA)
            cv2.circle(m, q, rr, 255, -1, cv2.LINE_AA)
        return cv2.GaussianBlur(m, (0, 0), 0.7).astype(np.float32) / 255

    def ciprat(self, nama, x, y, r, tebal=1.0, tetes=2):
        """Cipratan di titik layar (x, y) dengan jari-jari inti r piksel."""
        rng = self.rng
        cx, cy, rr = x * self.kx, y * self.ky, max(1.5, r * self.kx)
        self._tempel(nama, self._bentuk_ciprat(rr, rng), cx, cy, tebal)
        for _ in range(int(rng.integers(max(0, tetes - 1), tetes + 1))):
            self.tetes.append([cx + rng.uniform(-0.6, 0.6) * rr, cy + rr * 0.5, rng.uniform(0.035, 0.08) * self.gh,
                               rng.uniform(0.5, 1.3), tebal * 0.9, nama, max(1.0, rr * rng.uniform(0.18, 0.28))])

    def kabut(self, x, y, r, tebal=1.0):
        """Gumpalan embun bulat (tepinya halus) di titik layar (x, y)."""
        cx, cy, rr = x * self.kx, y * self.ky, max(2.0, r * self.kx)
        x0, x1 = max(0, int(cx - rr - 1)), min(self.gw, int(cx + rr + 2))
        y0, y1 = max(0, int(cy - rr - 1)), min(self.gh, int(cy + rr + 2))
        if x1 <= x0 or y1 <= y0:
            return
        yy, xx = np.ogrid[y0:y1, x0:x1]
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / rr
        roi = self.L["embun"][y0:y1, x0:x1]
        np.maximum(roi, (np.clip((1 - d) * 3.0, 0, 1) * tebal).astype(np.float32), out=roi)

    def isi_embun(self, depan, tebal=1.0):
        """Embun datang dari pinggir: sel yang jaraknya dari pinggir < depan (0-1) ikut berembun."""
        e = self.L["embun"]
        np.maximum(e, np.clip((depan - self.jarak) * 6.0, 0, 1) * np.float32(tebal), out=e)

    def jejak(self, x, y, r, arah):
        """Jejak kaki kucing berlumpur (bantalan + 4 jari) menghadap 'arah' (radian)."""
        rr = max(2.0, r * self.kx)
        S = int(rr * 2.6) + 2
        m = np.zeros((2 * S + 1, 2 * S + 1), np.uint8)
        ca, sa = math.cos(arah), math.sin(arah)

        def P(fx, fy):
            return int(round(S + (fx * ca - fy * sa) * rr)), int(round(S + (fx * sa + fy * ca) * rr))

        cv2.ellipse(m, P(-0.2, 0), (max(1, int(rr * 0.62)), max(1, int(rr * 0.78))), math.degrees(arah), 0, 360, 255,
                    -1, cv2.LINE_AA)
        for fx, fy in ((0.7, -0.95), (1.08, -0.36), (1.08, 0.36), (0.7, 0.95)):
            cv2.circle(m, P(fx, fy), max(1, int(round(rr * 0.33))), 255, -1, cv2.LINE_AA)
        self._tempel("lumpur", cv2.GaussianBlur(m, (0, 0), 0.6).astype(np.float32) / 255, x * self.kx, y * self.ky,
                     1.0)

    def garis(self, nama, pts, r, tebal):
        """Coretan tebal (mis. semburan saus) lewat titik-titik layar."""
        p = np.array([(x * self.kx, y * self.ky) for x, y in pts], np.float32)
        rr = max(1.0, r * self.kx)
        x0, y0 = max(0, int(p[:, 0].min() - rr - 2)), max(0, int(p[:, 1].min() - rr - 2))
        x1, y1 = min(self.gw, int(p[:, 0].max() + rr + 3)), min(self.gh, int(p[:, 1].max() + rr + 3))
        if x1 <= x0 or y1 <= y0:
            return
        sub = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.polylines(sub, [np.int32(np.round(p - (x0, y0)))], False, 255, max(1, int(round(2 * rr))), cv2.LINE_AA)
        roi = self.L[nama][y0:y1, x0:x1]
        np.maximum(roi, sub.astype(np.float32) * np.float32(tebal / 255), out=roi)

    def update(self, dt):
        """Tetesan mengalir ke bawah sambil meninggalkan jejak."""
        keep = []
        for d in self.tetes:
            x, y, vy, umur, tebal, nama, r = d
            y2 = y + vy * dt
            ix, iy = int(x), int(y2)
            if 0 <= ix < self.gw and 0 <= iy < self.gh:
                L = self.L[nama]
                cv2.circle(L, (ix, iy), max(1, int(round(r))), max(float(tebal), float(L[iy, ix])), -1)
            d[1], d[2], d[3], d[6] = y2, vy * (1 - 0.5 * dt), umur - dt, r * (1 - 0.12 * dt)
            if d[3] > 0 and y2 < self.gh + 2:
                keep.append(d)
        self.tetes = keep[-240:]

    def rayap(self, laju, dt):
        """Embun merayap lagi: dari pinggir layar dan dari tepi embun yang masih ada."""
        e = self.L["embun"]
        sumber = np.maximum(self.tepi, cv2.blur(e, (5, 5)))
        e += np.float32(laju * dt) * sumber * (1.0 - e)

    def sapu_kiri(self, x):
        """Wiper karet lewat: semua kotoran di kiri x (piksel layar) hilang."""
        c = int(x * self.kx)
        if c <= 0:
            return
        for a in self.L.values():
            a[:, :c] = 0
        self.tetes = [d for d in self.tetes if d[0] >= c]

    # --- membersihkan ---
    def _kotor_roi(self, y0, y1, x0, x1):
        L = self.L
        d = L["embun"][y0:y1, x0:x1] > AMBANG["embun"]
        for n in ("lumpur", "saus", "tai"):
            d |= L[n][y0:y1, x0:x1] > AMBANG[n]
        return d

    def kotor(self, baris0=0):
        """Pecahan layar (di bawah bilah atas) yang masih kotor (dihitung tiap sel kedua, cukup akurat)."""
        b0 = min(baris0, self.gh - 1)
        L = self.L
        d = L["embun"][b0::2, ::2] > AMBANG["embun"]
        for n in ("lumpur", "saus", "tai"):
            d |= L[n][b0::2, ::2] > AMBANG[n]
        return float(d.mean())

    def usap(self, p0, p1, R, f):
        """Kain lap bergerak dari p0 ke p1 (piksel layar), jari-jari R, kekuatan f (0-1).
        -> (kotoran terhapus x bobot, jumlah sel yang baru bersih, contoh titik layar yang baru bersih)"""
        ax, ay, bx, by = p0[0] * self.kx, p0[1] * self.ky, p1[0] * self.kx, p1[1] * self.ky
        r = max(2.0, R * self.kx)
        x0, x1 = int(max(0, min(ax, bx) - r - 2)), int(min(self.gw, max(ax, bx) + r + 3))
        y0, y1 = int(max(0, min(ay, by) - r - 2)), int(min(self.gh, max(ay, by) + r + 3))
        if x1 - x0 < 2 or y1 - y0 < 2:
            return 0.0, 0, None
        m8 = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.line(m8, (int(round(ax - x0)), int(round(ay - y0))), (int(round(bx - x0)), int(round(by - y0))), 255,
                 max(2, int(round(1.7 * r))), cv2.LINE_AA)
        k = max(3, int(0.35 * r) | 1)
        m = cv2.blur(m8, (k, k)).astype(np.float32) * np.float32(f / 255.0)
        sebelum = self._kotor_roi(y0, y1, x0, x1)
        poin = 0.0
        for n in LAPISAN:
            roi = self.L[n][y0:y1, x0:x1]
            if not roi.any():
                continue
            hapus = np.minimum(roi, m * np.float32(KUAT[n]))
            roi -= hapus
            s = float(hapus.sum())
            poin += s * BOBOT[n]
            if n == "lumpur" and s > 1e-3:  # lumpur meninggalkan bekas tipis
                noda = self.L["noda"][y0:y1, x0:x1]
                np.minimum(noda + hapus * np.float32(0.3), np.float32(MAKS["noda"]), out=noda)
        baru = sebelum & ~self._kotor_roi(y0, y1, x0, x1)
        nb = int(baru.sum())
        contoh = None
        if nb:
            ys, xs = np.nonzero(baru)
            idx = self.rng.integers(0, nb, min(3, nb))
            contoh = [((xs[i] + x0 + 0.5) / self.kx, (ys[i] + y0 + 0.5) / self.ky) for i in idx]
        return poin, nb, contoh

    # --- menggambar ---
    def gambar(self, img):
        h, w = img.shape[:2]
        if (w, h) != (self.w, self.h):
            return
        L = self.L
        akt = {n: float(L[n].max()) > 0.012 for n in LAPISAN}
        lap = {"P": None, "A": None}

        def tumpuk(col8, a):  # tumpuk lapisan di atas yang sudah ada ('over', warna premultiplied)
            a3 = cv2.cvtColor((a * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
            if lap["P"] is None:
                lap["P"], lap["A"] = cv2.multiply(col8, a3, scale=1 / 255), a
            else:
                lap["P"] = cv2.add(cv2.multiply(lap["P"], cv2.bitwise_not(a3), scale=1 / 255),
                                   cv2.multiply(col8, a3, scale=1 / 255))
                lap["A"] = lap["A"] * (1 - a) + a

        if akt["embun"]:  # kaca buram: gambar kamera diburamkan & diterangkan
            small = cv2.GaussianBlur(cv2.resize(img, (self.gw, self.gh), interpolation=cv2.INTER_AREA), (0, 0), 1.4)
            tumpuk(cv2.add(cv2.addWeighted(small, 0.42, self.c_embun, 0.58, 0), self.bintik),
                   np.minimum(L["embun"], 1.0) * np.float32(0.9))
        if akt["noda"]:
            tumpuk(self.c_noda, L["noda"] * np.float32(1.1))
        tebal = [n for n in ("lumpur", "saus", "tai") if akt[n]]
        if tebal:  # lumpur / saus / kotoran burung: tebal, mengkilap, ada bayangan timbul
            T = L[tebal[0]] if len(tebal) == 1 else sum(L[n] for n in tebal)
            gx = cv2.Sobel(T, cv2.CV_32F, 1, 0, ksize=3)
            gy = cv2.Sobel(T, cv2.CV_32F, 0, 1, ksize=3)
            sh = np.clip(1.0 - (gx + gy) * np.float32(0.42), 0.62, 1.4)
            base = self.dasar[tebal[0]]
            kil = self.kilap[tebal[0]]
            if len(tebal) > 1:  # warna lapisan yang paling tebal di tiap sel
                base = base.copy()
                kil = np.full(T.shape, kil, np.float32)
                for n in tebal[1:]:
                    m = L[n] > 0.5 * T
                    cv2.copyTo(self.dasar[n], m.astype(np.uint8), base)
                    kil[m] = self.kilap[n]
            if akt["tai"]:  # bagian tengah kotoran burung kehijauan
                kk = np.clip((L["tai"] - 0.75) * 2.0, 0, 0.55)
                if float(kk.max()) > 0:
                    k3 = cv2.cvtColor((kk * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
                    base = cv2.add(cv2.multiply(base, cv2.bitwise_not(k3), scale=1 / 255),
                                   cv2.multiply(self.inti_tai, k3, scale=1 / 255))
            col = cv2.multiply(base, cv2.cvtColor((sh * 128).astype(np.uint8), cv2.COLOR_GRAY2BGR), scale=1 / 128)
            kilau = (np.clip((sh - 1.15) * 3.0, 0, 1) * kil).astype(np.uint8)
            tumpuk(cv2.add(col, cv2.cvtColor(kilau, cv2.COLOR_GRAY2BGR)),
                   np.minimum(T * np.float32(1.3), np.float32(0.97)))
        if lap["A"] is None:
            return
        A8 = (lap["A"] * 255).astype(np.uint8)
        P8 = lap["P"]
        nb = 6  # tempel per pita mendatar: pita / bagian yang bersih dilewati
        for b in range(nb):
            r0, r1 = self.gh * b // nb, self.gh * (b + 1) // nb
            band = A8[r0:r1]
            cols = np.flatnonzero(band.max(axis=0))
            if cols.size == 0:
                continue
            rows = np.flatnonzero(band.max(axis=1))
            gy0, gy1 = max(r0, r0 + rows[0] - 1), min(r1, r0 + rows[-1] + 2)
            gx0, gx1 = max(0, cols[0] - 1), min(self.gw, cols[-1] + 2)
            X0, X1 = int(round(gx0 / self.kx)), min(w, int(round(gx1 / self.kx)))
            Y0, Y1 = int(round(gy0 / self.ky)), min(h, int(round(gy1 / self.ky)))
            if X1 - X0 < 2 or Y1 - Y0 < 2:
                continue
            a_up = cv2.resize(A8[gy0:gy1, gx0:gx1], (X1 - X0, Y1 - Y0), interpolation=cv2.INTER_LINEAR)
            p_up = cv2.resize(P8[gy0:gy1, gx0:gx1], (X1 - X0, Y1 - Y0), interpolation=cv2.INTER_LINEAR)
            roi = img[Y0:Y1, X0:X1]
            cv2.multiply(roi, cv2.cvtColor(cv2.bitwise_not(a_up), cv2.COLOR_GRAY2BGR), dst=roi, scale=1 / 255)
            cv2.add(roi, p_up, dst=roi)


# ---------------------------------------------------------------------
# Gambar karakter (semua digambar dengan kode, tanpa file gambar)
# ---------------------------------------------------------------------

def _poly(img, pts, warna, tebal):
    pts = np.int32(np.round(np.array(pts, np.float32)))
    cv2.fillPoly(img, [pts], warna, cv2.LINE_AA)
    cv2.polylines(img, [pts], True, GARIS, tebal, cv2.LINE_AA)


def _bulat(img, c, r, warna, o):
    c = (int(round(c[0])), int(round(c[1])))
    cv2.circle(img, c, int(round(r)) + o, GARIS, -1, cv2.LINE_AA)
    cv2.circle(img, c, max(1, int(round(r))), warna, -1, cv2.LINE_AA)


def gambar_burung(img, x, y, r, arah, t):
    """Burung gendut biru-hijau berjambul. arah +1 = menghadap kanan."""
    A = cv2.LINE_AA
    o = max(2, int(r * 0.09))

    def P(dx, dy):
        return x + dx * r * arah, y + dy * r

    _poly(img, [P(-0.75, -0.15), P(-1.45, -0.5), P(-1.3, 0.02), P(-1.5, 0.32), P(-0.75, 0.25)], (140, 115, 20), o)
    _bulat(img, P(0, 0), r, (200, 172, 35), o)
    cv2.ellipse(img, tuple(map(int, P(0.22, 0.34))), (int(r * 0.6), int(r * 0.48)), 0, 0, 360, (205, 238, 248), -1, A)
    f = 0.5 + 0.5 * math.sin(t * 20)  # kepak sayap
    _poly(img, [P(0.05, -0.1), P(-0.35, -0.2 - 0.65 * f), P(-0.9, -0.05 - 0.8 * f), P(-0.6, 0.18), P(-0.1, 0.14)],
          (150, 120, 15), o)
    cv2.polylines(img, [np.int32([P(0.05, -0.95), P(0.2, -1.32), P(0.42, -1.16)])], False, GARIS, o + 1, A)
    _poly(img, [P(0.84, -0.12), P(1.32, 0.03), P(0.84, 0.18)], (40, 150, 250), max(1, o - 1))
    _bulat(img, P(0.42, -0.26), r * 0.26, (255, 255, 255), max(1, o - 1))
    cv2.circle(img, tuple(map(int, P(0.48, -0.25))), max(1, int(r * 0.13)), (20, 20, 20), -1, A)
    cv2.circle(img, tuple(map(int, P(0.45, -0.31))), max(1, int(r * 0.05)), (255, 255, 255), -1, A)
    cv2.circle(img, tuple(map(int, P(0.52, 0.12))), max(1, int(r * 0.12)), (175, 150, 255), -1, A)


def gambar_truk(img, x, yb, H, arah, t):
    """Truk tangki lumpur. x = tengah truk, yb = bawah roda, H = tinggi truk. arah +1 = melaju ke kanan."""
    A = cv2.LINE_AA
    o = max(2, int(H * 0.03))

    def P(dx, dy):
        return int(x + dx * H * arah), int(yb + dy * H)

    def kotak(a, b, warna):
        cv2.rectangle(img, P(*a), P(*b), GARIS, -1)
        (ax, ay), (bx, by) = P(*a), P(*b)
        x0, x1, y0, y1 = min(ax, bx) + o, max(ax, bx) - o, min(ay, by) + o, max(ay, by) - o
        if x1 > x0 and y1 > y0:
            cv2.rectangle(img, (x0, y0), (x1, y1), warna, -1)

    kotak((-1.12, -0.32), (0.98, -0.2), (70, 70, 80))                 # sasis
    tx0, ty0 = P(-1.08, -0.98)
    tx1, ty1 = P(0.22, -0.3)
    c = ((tx0 + tx1) // 2, (ty0 + ty1) // 2)
    ax_, ay_ = abs(tx1 - tx0) // 2, abs(ty1 - ty0) // 2
    cv2.ellipse(img, c, (ax_ + o, ay_ + o), 0, 0, 360, GARIS, -1, A)  # tangki
    cv2.ellipse(img, c, (ax_, ay_), 0, 0, 360, (45, 85, 130), -1, A)
    cv2.ellipse(img, (c[0], c[1] - ay_ // 3), (int(ax_ * 0.8), max(1, ay_ // 4)), 0, 0, 360, (90, 140, 185), -1, A)
    for i in range(3):  # lumpur meluap di atas tangki
        bx_ = c[0] + int((i - 1) * ax_ * 0.5) + int(4 * math.sin(t * 7 + i))
        cv2.circle(img, (bx_, c[1] - ay_ + 2), max(2, int(H * 0.07)), (40, 75, 115), -1, A)
    kotak((0.25, -0.88), (0.98, -0.22), (50, 60, 225))                # kabin merah
    kotak((0.45, -0.8), (0.9, -0.52), (245, 225, 170))                # kaca
    cv2.circle(img, P(0.95, -0.36), max(2, int(H * 0.06)), (120, 235, 255), -1, A)  # lampu
    for wx in (-0.78, -0.36, 0.66):  # roda + jari-jari berputar
        cc = P(wx, -0.2)
        rr = int(H * 0.2)
        cv2.circle(img, cc, rr + o, GARIS, -1, A)
        cv2.circle(img, cc, rr, (50, 50, 55), -1, A)
        cv2.circle(img, cc, int(rr * 0.5), (170, 170, 180), -1, A)
        for k in range(3):
            a = t * 14 * arah + k * 2.094
            cv2.line(img, cc, (int(cc[0] + math.cos(a) * rr * 0.48), int(cc[1] + math.sin(a) * rr * 0.48)), GARIS, o, A)
    for k in range(3):  # asap knalpot
        ph = (t * 1.8 + k / 3) % 1
        cv2.circle(img, P(-1.2 - ph * 0.6, -0.35 - ph * 0.5), max(2, int(H * (0.05 + 0.08 * ph))), (190, 190, 195),
                   -1, A)


def gambar_kucing(img, x, y, r, arah, t):
    """Kucing oranye belang berjalan dari samping. r = setengah panjang badan."""
    A = cv2.LINE_AA
    o = max(2, int(r * 0.08))
    jingga, tua = (45, 145, 245), (25, 95, 200)

    def P(dx, dy):
        return int(x + dx * r * arah), int(y + dy * r)

    st = math.sin(t * 11)
    ekor = [P(-0.9, -0.05), P(-1.25, -0.45 + 0.08 * st), P(-1.3, -0.95), P(-1.12, -1.25 + 0.1 * st)]
    cv2.polylines(img, [np.int32(ekor)], False, GARIS, int(r * 0.24) + 2 * o, A)
    cv2.polylines(img, [np.int32(ekor)], False, jingga, int(r * 0.24), A)
    for i, (lx, ph) in enumerate(((-0.6, 0), (-0.35, 1), (0.45, 1), (0.7, 0))):
        sw = 0.22 * math.sin(t * 11 + ph * math.pi)
        a, b = P(lx, 0.25), P(lx + sw, 0.78)
        cv2.line(img, a, b, GARIS, int(r * 0.2) + 2 * o, A)
        cv2.line(img, a, b, jingga if i % 3 else tua, int(r * 0.2), A)
    cv2.ellipse(img, P(0, 0), (int(r) + o, int(r * 0.52) + o), 0, 0, 360, GARIS, -1, A)
    cv2.ellipse(img, P(0, 0), (int(r), int(r * 0.52)), 0, 0, 360, jingga, -1, A)
    for sx in (-0.45, -0.1, 0.25):
        cv2.ellipse(img, P(sx, -0.38), (int(r * 0.09), int(r * 0.2)), 0, 0, 360, tua, -1, A)
    hx, hy = P(1.0, -0.42)
    cv2.circle(img, (hx, hy), int(r * 0.48) + o, GARIS, -1, A)
    for ex in (-0.32, 0.32):
        _poly(img, [P(1.0 + ex - 0.2, -0.72), P(1.0 + ex, -1.12), P(1.0 + ex + 0.2, -0.72)], jingga, o)
        _poly(img, [P(1.0 + ex - 0.09, -0.78), P(1.0 + ex, -0.98), P(1.0 + ex + 0.09, -0.78)], (180, 160, 255), 1)
    cv2.circle(img, (hx, hy), int(r * 0.48), jingga, -1, A)
    cv2.ellipse(img, P(1.12, -0.3), (int(r * 0.25), int(r * 0.17)), 0, 0, 360, (240, 245, 250), -1, A)
    cv2.circle(img, P(1.2, -0.52), max(2, int(r * 0.07)), (25, 25, 25), -1, A)
    cv2.circle(img, P(0.86, -0.52), max(2, int(r * 0.07)), (25, 25, 25), -1, A)
    cv2.circle(img, P(1.22, -0.36), max(2, int(r * 0.05)), (150, 120, 245), -1, A)
    for dy in (-0.32, -0.24):
        cv2.line(img, P(1.3, dy), P(1.62, dy - 0.05), (240, 240, 240), 1, A)


def gambar_awan(img, x, y, r, t, tiup):
    """Awan iseng berpipi merah yang meniup kaca (tiup 0-1 = seberapa menggembung)."""
    A = cv2.LINE_AA
    o = max(2, int(r * 0.06))
    gumpal = [(-0.62, 0.12, 0.48), (-0.05, -0.22, 0.62), (0.55, 0.02, 0.5), (0.22, 0.34, 0.46), (-0.32, 0.36, 0.44)]
    for gx, gy, gr in gumpal:
        cv2.circle(img, (int(x + gx * r), int(y + gy * r)), int(gr * r) + o, GARIS, -1, A)
    for gx, gy, gr in gumpal:
        cv2.circle(img, (int(x + gx * r), int(y + gy * r)), int(gr * r), (250, 246, 242), -1, A)
    cv2.ellipse(img, (int(x), int(y + 0.42 * r)), (int(0.85 * r), int(0.2 * r)), 0, 0, 180, (235, 215, 200), -1, A)
    pipi = 0.14 + 0.08 * tiup
    for sx in (-1, 1):
        cv2.circle(img, (int(x + sx * 0.42 * r), int(y + 0.12 * r)), int(pipi * r), (180, 165, 255), -1, A)
        cv2.circle(img, (int(x + sx * 0.25 * r), int(y - 0.08 * r)), max(2, int(0.07 * r)), (30, 30, 30), -1, A)
    if tiup > 0.2:
        cv2.circle(img, (int(x), int(y + 0.18 * r)), max(2, int(0.1 * r)), (60, 40, 70), -1, A)
        for k in range(3):  # hembusan
            ph = (t * 2.2 + k / 3) % 1
            rr = int(r * (0.25 + 0.55 * ph))
            cv2.ellipse(img, (int(x), int(y + 0.2 * r + ph * 0.9 * r)), (rr, max(2, rr // 3)), 0, 20, 160,
                        (255, 250, 245), max(1, o), A)
    else:
        cv2.ellipse(img, (int(x), int(y + 0.12 * r)), (int(0.12 * r), int(0.07 * r)), 0, 0, 180, (60, 40, 70), o, A)


def gambar_botol(img, x, y, r, arah, t, semprot):
    """Botol saus nakal berbaring miring, moncongnya ke arah layar. Kembalikan posisi ujung moncong."""
    A = cv2.LINE_AA
    o = max(2, int(r * 0.07))
    a = -0.22 - 0.08 * math.sin(t * 25) * semprot
    ca, sa = math.cos(a), math.sin(a)

    def P(u, v):
        return x + arah * (u * ca - v * sa) * r, y + (u * sa + v * ca) * r

    badan = [P(-1.0, -0.42), P(0.35, -0.42), P(0.75, -0.16), P(0.75, 0.16), P(0.35, 0.42), P(-1.0, 0.42)]
    _poly(img, badan, (35, 35, 205), o)
    _poly(img, [P(0.75, -0.13), P(1.05, -0.07), P(1.05, 0.07), P(0.75, 0.13)], (235, 240, 245), o)
    _poly(img, [P(-0.75, -0.42), P(-0.1, -0.42), P(-0.1, 0.42), P(-0.75, 0.42)], (240, 245, 250), max(1, o - 1))
    cv2.circle(img, tuple(map(int, P(-0.42, 0.02))), max(2, int(r * 0.2)), (40, 40, 215), -1, A)
    cv2.ellipse(img, tuple(map(int, P(-0.42, -0.2))), (max(2, int(r * 0.1)), max(1, int(r * 0.05))), 0, 0, 360,
                (60, 170, 60), -1, A)
    for u in (0.12, 0.3):  # mata nakal + alis miring
        e = tuple(map(int, P(u, -0.1)))
        cv2.circle(img, e, max(2, int(r * 0.08)), (255, 255, 255), -1, A)
        cv2.circle(img, e, max(1, int(r * 0.04)), (20, 20, 20), -1, A)
    cv2.line(img, tuple(map(int, P(0.05, -0.28))), tuple(map(int, P(0.2, -0.22))), GARIS, o, A)
    cv2.line(img, tuple(map(int, P(0.24, -0.22))), tuple(map(int, P(0.38, -0.28))), GARIS, o, A)
    cv2.ellipse(img, tuple(map(int, P(0.22, 0.14))), (max(2, int(r * 0.12)), max(1, int(r * 0.07))), 0, 0, 180,
                GARIS, o, A)
    return P(1.1, 0)


def gambar_sapu(img, x, top, h, s):
    """Wiper karet raksasa yang menyapu layar."""
    x = int(x)
    _gelap(img, x - int(90 * s), top, x - int(10 * s), h, (255, 235, 200), 0.22)  # kaca basah mengkilap
    cv2.rectangle(img, (x - int(18 * s), top), (x - int(6 * s), h), (175, 175, 185), -1)
    cv2.rectangle(img, (x - int(6 * s), top), (x + int(6 * s), h), (30, 30, 35), -1)
    my = (top + h) // 2
    cv2.rectangle(img, (x - int(190 * s), my - int(16 * s)), (x - int(18 * s), my + int(16 * s)), GARIS, -1)
    cv2.rectangle(img, (x - int(186 * s), my - int(12 * s)), (x - int(22 * s), my + int(12 * s)), (40, 200, 250), -1)
    for k in range(5):
        gx = x - int((160 - k * 22) * s)
        cv2.line(img, (gx, my - int(10 * s)), (gx, my + int(10 * s)), (20, 150, 200), max(1, int(3 * s)), cv2.LINE_AA)
    for k in range(6):
        yy = top + (h - top) * (k + 0.5) / 6
        cv2.circle(img, (x - int(26 * s), int(yy + 12 * s * math.sin(k * 3.1))), max(2, int(5 * s)), (255, 245, 225),
                   -1, cv2.LINE_AA)


def gambar_telapak(img, c, sz, warna=(205, 225, 250), ang=0.0):
    """Gambar telapak tangan terbuka sederhana (piktogram). c = tengah telapak, sz = ukuran."""
    A = cv2.LINE_AA
    x, y = c
    ca, sa = math.cos(ang), math.sin(ang)

    def R(dx, dy):
        return int(x + (dx * ca - dy * sa) * sz), int(y + (dx * sa + dy * ca) * sz)

    jari_ = [((-0.34, -0.45), (-0.44, -1.18)), ((-0.12, -0.52), (-0.14, -1.38)), ((0.12, -0.5), (0.16, -1.32)),
             ((0.33, -0.42), (0.44, -1.05)), ((-0.42, 0.1), (-0.95, -0.3))]
    tb = max(3, int(0.27 * sz))
    o = max(2, int(0.07 * sz))
    for a, b in jari_:
        cv2.line(img, R(*a), R(*b), GARIS, tb + 2 * o, A)
    cv2.ellipse(img, R(0, 0), (int(0.5 * sz) + o, int(0.56 * sz) + o), math.degrees(ang), 0, 360, GARIS, -1, A)
    for a, b in jari_:
        cv2.line(img, R(*a), R(*b), warna, tb, A)
    cv2.ellipse(img, R(0, 0), (int(0.5 * sz), int(0.56 * sz)), math.degrees(ang), 0, 360, warna, -1, A)


def gambar_bintang(img, c, r, warna=(255, 255, 255), tebal=2):
    x, y = int(c[0]), int(c[1])
    r = max(2, int(r))
    cv2.line(img, (x - r, y), (x + r, y), warna, tebal, cv2.LINE_AA)
    cv2.line(img, (x, y - r), (x, y + r), warna, tebal, cv2.LINE_AA)
    d = int(r * 0.45)
    cv2.line(img, (x - d, y - d), (x + d, y + d), warna, max(1, tebal - 1), cv2.LINE_AA)
    cv2.line(img, (x - d, y + d), (x + d, y - d), warna, max(1, tebal - 1), cv2.LINE_AA)


def ikon(img, c, r):
    """Ikon menu: kaca dengan cipratan lumpur, jalur bersih mengkilap, dan spons kuning."""
    A = cv2.LINE_AA
    x, y = c

    def P(dx, dy):
        return int(x + dx * r), int(y + dy * r)

    t = max(1, r // 9)
    cv2.rectangle(img, P(-0.95, -0.8), P(0.95, 0.8), (240, 222, 196), -1)
    cv2.rectangle(img, P(-0.95, -0.8), P(0.95, 0.8), (120, 90, 60), t + 1)
    cv2.circle(img, P(-0.48, -0.32), int(r * 0.3), (40, 76, 118), -1, A)
    for a, dd, rr in ((0.4, 0.5, 0.1), (1.9, 0.48, 0.08), (2.9, 0.52, 0.11), (4.4, 0.46, 0.07), (5.5, 0.5, 0.08)):
        cv2.circle(img, P(-0.48 + math.cos(a) * dd, -0.32 + math.sin(a) * dd), max(1, int(r * rr)), (40, 76, 118), -1, A)
    cv2.line(img, P(-0.2, 0.62), P(0.62, -0.2), (255, 255, 255), max(2, t + 1), A)
    cv2.line(img, P(0.0, 0.7), P(0.7, 0.0), (255, 255, 255), max(1, t), A)
    sp = np.array([P(0.12, 0.28), P(0.82, 0.12), P(0.92, 0.6), P(0.22, 0.76)], np.int32)
    cv2.fillPoly(img, [sp], (40, 205, 250), A)
    cv2.fillPoly(img, [np.array([P(0.12, 0.28), P(0.82, 0.12), P(0.85, 0.27), P(0.15, 0.43)], np.int32)],
                 (60, 165, 60), A)
    cv2.polylines(img, [sp], True, GARIS, max(1, t), A)
    gambar_bintang(img, P(0.55, -0.52), r * 0.22, (255, 255, 255), max(1, t))


games.IKON["LAP"] = ikon


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class Lap(Game):
    NAME = "LAP"
    HELP = ["LAP KACA: usap layar dengan TELAPAK TANGAN TERBUKA yang bergerak | kepalan / tangan diam tidak mengelap",
            "Capai BERSIH 90% sebelum waktu babak habis | embun 1x usap, lumpur 2-3x, kotoran burung poinnya besar"]
    TOAST = "LAP KACA: kacanya kotor! Usap layar dengan telapak tangan terbuka"

    def __init__(self, sfx=None, scores=None):
        super().__init__(sfx, scores)
        self.kaca = None
        self.rng = np.random.default_rng()
        self.reset(0.0)

    def enter(self, now):
        self.reset(now)

    def reset(self, now):
        self.state, self.t0 = "siap", now
        self.score_f, self.score, self.lives = 0.0, 0, NYAWA
        self.babak, self.waktu = 0, 0.0
        self.tangan, self.popups, self.partikel, self.proy, self.aksi, self.jadwal = [], [], [], [], [], []
        self.banner = None
        self.subjudul = ""
        self.t_tangan = now
        self.jeda = False
        self.combo_t, self.t_usap, self.combo_lvl, self.kali = 0.0, -9.0, 0, 1.0
        self.bersih = 1.0
        self.rayap = 0.0
        self.kinclong, self.kinclong_ini = 0, False
        self.new_best = False
        self.t_akhir = now
        self.flash = (now, (0, 0, 0), 0.0)
        self._t_bunyi = {}
        if self.kaca is not None:
            self.kaca.kosongkan()

    def buttons(self, w, h):
        return self.center_buttons(["LAP:MAIN LAGI"], w, h, 0.7) if self.state == "selesai" else []

    def click(self, label, now):
        if label == "LAP:MAIN LAGI":
            self.reset(now)

    def _bunyi(self, key, now, jeda=0.0):
        if now - self._t_bunyi.get(key, -99.0) < jeda:
            return
        self._t_bunyi[key] = now
        self.sfx(key)

    def _popup(self, msg, x, y, now, warna=(255, 255, 255), skala=1.0, umur=1.0):
        self.popups.append((msg, x, y, now, warna, skala, umur))

    # --- tangan ---
    def _kuas(self, tr):
        return max(KUAS * tr["hs"], KUAS_MIN * self.h)

    def _lacak(self, hands, now, dt):
        """Ikuti tiap tangan antar frame (dihaluskan), supaya gerakan mengelap terbaca rapi."""
        obs = []
        for p in hands:
            up = jari.fingers_up(p)
            obs.append((palm(p), max(1.0, dist(p[0], p[9])), sum(up[1:]) >= 3,
                        math.atan2(p[9][1] - p[0][1], p[9][0] - p[0][0])))
        used = set()
        for tr in self.tangan:
            best, bd = None, 3.0 * tr["hs"]
            for j, o in enumerate(obs):
                if j not in used and dist(tr["pos"], o[0]) < bd:
                    best, bd = j, dist(tr["pos"], o[0])
            tr["lihat"] = best is not None
            tr["prev"] = tr["pos"]
            if best is None:
                tr["moved"], tr["v"] = 0.0, tr["v"] * 0.5
                continue
            used.add(best)
            c, hs, buka, ang = obs[best]
            k = 0.65
            tr["pos"] = (tr["pos"][0] + (c[0] - tr["pos"][0]) * k, tr["pos"][1] + (c[1] - tr["pos"][1]) * k)
            tr["hs"] = tr["hs"] * 0.8 + hs * 0.2
            tr["bk"] = tr["bk"] * 0.5 + (0.5 if buka else 0.0)
            tr["ang"] = ang
            tr["t"] = now
            tr["moved"] = dist(tr["prev"], tr["pos"])
            tr["v"] = tr["v"] * 0.5 + (tr["moved"] / dt if dt > 1e-4 else 0.0) * 0.5
        for j, (c, hs, buka, ang) in enumerate(obs):
            if j not in used:
                self.tangan.append(dict(pos=c, prev=c, hs=hs, bk=1.0 if buka else 0.0, ang=ang, t=now, v=0.0,
                                        moved=0.0, lihat=True, wipe=False, akum=0.0, t_pop=now, t_gerak=now,
                                        t_buka=now))
        self.tangan = [tr for tr in self.tangan if now - tr["t"] <= 0.25]

    def _usap(self, now, dt):
        kaca = self.kaca
        sel = kaca.gw * kaca.gh
        aktif = self.state in ("intro", "main", "beres")
        produktif = False
        for tr in self.tangan:
            tr["wipe"] = False
            if not tr["lihat"]:
                continue
            if tr["bk"] < 0.5:
                continue
            tr["t_buka"] = now
            R = self._kuas(tr)
            m = tr["moved"]
            if tr["v"] < GERAK_MIN * tr["hs"] or m < 1.0 or m > 3.5 * R:
                continue
            tr["wipe"], tr["t_gerak"] = True, now
            poin, baru, contoh = kaca.usap(tr["prev"], tr["pos"], R, min(1.0, m / R))
            if poin <= 0:
                continue
            pts = poin / sel * 100.0 * self.kali
            if aktif:
                self.score_f += pts
                tr["akum"] += pts
            produktif = produktif or pts > 0.015
            if contoh:
                for x, y in contoh[:1]:
                    self.partikel.append(["kilau", x, y, 0.0, -0.04 * self.h, now, 0.55, (255, 255, 255),
                                          self.rng.uniform(0.012, 0.022) * self.h])
                if baru >= 25:
                    self._bunyi("pantul", now, 0.5)
            if self.rng.random() < 0.5:  # cipratan air dari kain
                a = self.rng.uniform(0, 2 * math.pi)
                self.partikel.append(["air", tr["pos"][0] + math.cos(a) * R * 0.8, tr["pos"][1] + math.sin(a) * R * 0.8,
                                      math.cos(a) * 0.25 * self.h, math.sin(a) * 0.25 * self.h - 0.1 * self.h, now,
                                      0.5, (255, 225, 170), 0.006 * self.h])
            if aktif and now - tr["t_pop"] > 0.8 and tr["akum"] >= 1:
                n = int(tr["akum"])
                self._popup(f"+{n}", tr["pos"][0], tr["pos"][1] - R * 0.9, now, (255, 255, 255), 0.8, 0.8)
                tr["akum"] -= n
                tr["t_pop"] = now
        if produktif:
            self.t_usap = now
            self.combo_t += dt
        elif now - self.t_usap > 0.6:
            self.combo_t = 0.0
        self.kali = 1.0 + min(1.0, self.combo_t / 8.0)
        lvl = int((self.kali - 1.0) * 2 + 1e-6)
        if lvl > self.combo_lvl and aktif:
            self.sfx("combo")
            self._popup(f"COMBO x{self.kali:.1f}!", self.w / 2, self.h * 0.42, now, (0, 230, 255), 1.3, 1.0)
        self.combo_lvl = lvl

    # --- babak ---
    def _rencana(self, n):
        """(gelombang pembuka, pengacau selama babak, laju embun merayap, judul)"""
        if n == 1:
            return ["embun"], [], RAYAP * 0.6, "EMBUN TEBAL!"
        if n == 2:
            return ["truk"], ["burung"], 0.0, "TRUK LUMPUR LEWAT!"
        if n == 3:
            return ["embun_tipis", "hujan"], ["burung", "kucing"], RAYAP, "EMBUN + HUJAN LUMPUR!"
        if n == 4:
            return ["saus", "hujan", "burung_gel"], ["awan", "kucing", "burung"], RAYAP, "SAUS, LUMPUR & BURUNG!"
        rng = self.rng  # babak 5 dst: 1 gelombang besar (+ 1 lagi mulai babak 7), pengacau makin banyak
        pilihan = [("embun", "EMBUN TEBAL"), ("truk", "TRUK LUMPUR"), ("hujan", "HUJAN LUMPUR"), ("saus", "SAUS"),
                   ("burung_gel", "KAWANAN BURUNG")]
        idx = rng.choice(len(pilihan), 2 if n >= 7 else 1, replace=False)
        gel = [pilihan[i][0] for i in idx]
        if n < 7 and gel[0] in ("saus", "burung_gel"):
            gel.append("embun_tipis")
        k = min(6, 1 + n // 2)
        peng = list(rng.choice(["burung", "burung", "kucing", "awan", "saus", "hujan", "truk_kecil"], k))
        return gel, peng, min(0.3, RAYAP + 0.02 * (n - 3)), " + ".join(pilihan[i][1] for i in idx) + "!"

    def _mulai_babak(self, now):
        self.babak += 1
        self.state, self.t0 = "intro", now
        self.waktu, self.kinclong_ini = 0.0, False
        gel, peng, self.rayap, self.subjudul = self._rencana(self.babak)
        for g in gel:
            self._picu(g, now, gelombang=True)
        if peng:
            ts = np.linspace(3.5, LAMA_BABAK - 7.0, len(peng)) + self.rng.uniform(-1.0, 1.0, len(peng))
            self.jadwal = sorted(zip(np.clip(ts, 2.5, LAMA_BABAK - 5.0).tolist(), peng))
        else:
            self.jadwal = []
        self.sfx("pilih")

    def _ombak_reda(self):
        return not self.proy and not any(e["gel"] for e in self.aksi)

    def _buang_rencana(self, now):
        self.jadwal = []
        self.aksi = [e for e in self.aksi if e["t0"] <= now]
        self.banner = None

    def _beres(self, now):
        sisa = max(0.0, LAMA_BABAK - self.waktu)
        bonus = int(round(sisa * BONUS_DETIK))
        self.score_f += bonus
        self.state, self.t0, self.t_akhir = "beres", now, now + LAMA_BERES
        self._buang_rencana(now)
        self._popup("BERES!", self.w / 2, self.h * 0.45, now, (80, 230, 80), 2.0, 1.6)
        if bonus:
            self._popup(f"BONUS WAKTU +{bonus}", self.w / 2, self.h * 0.55, now, (0, 255, 255), 1.1, 1.6)
        self.sfx("menang")

    def _kinclong(self, now):
        self.kinclong += 1
        self.kinclong_ini = True
        self.score_f += BONUS_KINCLONG
        self._popup("KINCLONG!", self.w / 2, self.h * 0.36, now, (255, 255, 255), 2.4, 1.3)
        self._popup(f"+{BONUS_KINCLONG}", self.w / 2, self.h * 0.64, now, (0, 255, 255), 1.2, 1.3)
        for _ in range(40):
            self.partikel.append(["kilau", self.rng.uniform(0.05, 0.95) * self.w, self.rng.uniform(0.15, 0.95) * self.h,
                                  0.0, -0.05 * self.h, now + self.rng.uniform(0, 0.5), 0.7, (255, 255, 255),
                                  self.rng.uniform(0.015, 0.03) * self.h])
        self.sfx("bintang")
        self.t_akhir = min(self.t_akhir, now + 1.2)

    def _gagal(self, now):
        self.lives -= 1
        self.state, self.t0 = "gagal", now
        self._buang_rencana(now)
        self.flash = (now, (40, 40, 220), 0.6)
        self.sfx("salah")

    def _mulai_sapu(self, now):
        self.state, self.t0 = "sapu", now
        self.aksi, self.proy, self.banner = [], [], None
        self.sfx("hapus")

    def _selesai(self, now):
        self.state, self.t0 = "selesai", now
        self.new_best = self.scores.submit("lap", self.score)
        self.sfx("kalah")

    # --- pengacau ---
    def _picu(self, jenis, now, gelombang=False):
        w, h, rng = self.w, self.h, self.rng
        awas = 0.0 if gelombang else 1.3
        side = 1 if rng.random() < 0.5 else -1  # +1 = datang dari kiri, bergerak ke kanan
        ev = dict(jenis=jenis, t0=now + awas, gel=gelombang, side=side, done=False)
        b = self.babak
        if jenis in ("embun", "embun_tipis"):
            ev["dur"] = 1.4
            teks = "EMBUN!"
            self.sfx("hapus")
        elif jenis == "awan":
            ev.update(dur=2.6, pos=(rng.uniform(0.25, 0.75) * w, rng.uniform(0.4, 0.72) * h),
                      rad=(0.2 + 0.012 * min(b, 10)) * h)
            teks = "AWAS! AWAN ISENG MENIUP KACA!"
        elif jenis in ("truk", "truk_kecil"):
            ev.update(dur=2.3, laju=42 if jenis == "truk" else 16, akum=0.0)
            teks = "AWAS! TRUK LUMPUR LEWAT!"
            if gelombang:
                self.sfx("robot")
        elif jenis == "hujan":
            ev.update(dur=2.6, n=46 if gelombang else 16 + 2 * min(b, 8), keluar=0)
            teks = "AWAS! HUJAN LUMPUR!"
        elif jenis in ("burung", "burung_gel"):
            n = 6 if jenis == "burung_gel" else 3 + min(4, b // 2)
            ev.update(dur=3.4, jatuh=sorted(rng.uniform(0.1, 0.85, n).tolist()),
                      y=self.top + (0.2 + 0.07 * rng.random()) * h)
            teks = "AWAS! BURUNG DARI " + ("KIRI" if side > 0 else "KANAN") + "!"
        elif jenis == "kucing":
            ev.update(dur=3.8, y=rng.uniform(0.52, 0.86) * h, langkah=0)
            teks = "AWAS! KUCING LEWAT!"
        elif jenis == "saus":
            y0 = rng.uniform(0.4, 0.78) * h
            x0 = (0.07 if side > 0 else 0.93) * w
            pts = [(x0, y0)]
            for i in range(1, 6):
                pts.append((x0 + side * 0.78 * w * i / 5, y0 + (1 if i % 2 else -1) * 0.12 * h * rng.uniform(0.6, 1.2)))
            seg = [dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
            ev.update(dur=1.9, jalur=pts, seg=seg, tulis=0.0, y=y0, tetes=False)
            teks = "AWAS! SAUS MUNCRAT!"
        else:
            return
        self.aksi.append(ev)
        if not gelombang:
            self.banner = (teks, now, now + awas + 0.5, side if jenis in ("burung", "truk_kecil", "kucing", "saus") else 0)
            self.sfx(SUARA_AWAS.get(jenis, "goyang"))

    def _x_jalan(self, ev, k, tepi):
        L = self.w + 2 * tepi
        return -tepi + L * k if ev["side"] > 0 else self.w + tepi - L * k

    def _titik_saus(self, ev, panjang):
        """Titik-titik jalur saus sampai panjang tertentu."""
        out, sisa = [ev["jalur"][0]], panjang
        for i, L in enumerate(ev["seg"]):
            a, b = ev["jalur"][i], ev["jalur"][i + 1]
            if sisa >= L:
                out.append(b)
                sisa -= L
            else:
                f = sisa / max(1e-6, L)
                out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
                break
        return out

    def _update_aksi(self, now, dt):
        w, h, rng, kaca = self.w, self.h, self.rng, self.kaca
        for ev in self.aksi:
            if now < ev["t0"]:
                continue
            k = (now - ev["t0"]) / ev["dur"]
            j = ev["jenis"]
            if j == "embun":
                kaca.isi_embun(min(1.0, k) * 1.2, 1.0)
            elif j == "embun_tipis":
                kaca.isi_embun(min(1.0, k) * 0.34, 0.85)
            elif j == "awan":
                if 0.2 < k < 0.85:
                    kaca.kabut(ev["pos"][0], ev["pos"][1], ev["rad"] * (k - 0.2) / 0.65, 1.0)
            elif j in ("truk", "truk_kecil"):
                x = self._x_jalan(ev, k, 0.36 * h)
                if -0.1 * w < x < 1.1 * w:
                    ev["akum"] += ev["laju"] * dt
                    while ev["akum"] >= 1:
                        ev["akum"] -= 1
                        wx = x + ev["side"] * rng.choice([-0.78, -0.36, 0.66]) * 0.17 * h
                        self.proy.append(dict(jenis="lumpur", x=wx, y=h * 0.99, vx=rng.normal(0, 0.25) * h,
                                              vy=-rng.uniform(0.95, 1.9) * h, g=2.4 * h, th=now + rng.uniform(0.18, 0.55),
                                              r=rng.uniform(0.018, 0.05) * h, tebal=rng.uniform(1.0, 1.35), tetes=2))
            elif j == "hujan":
                target = int(ev["n"] * min(1.0, k / 0.8))
                while ev["keluar"] < target:
                    ev["keluar"] += 1
                    ty = rng.uniform(self.top + 0.05 * h, 0.96 * h)
                    self.proy.append(dict(jenis="lumpur", x=rng.uniform(0.03, 0.97) * w, y=-0.05 * h, vx=0.0,
                                          vy=2.0 * h, g=1.0 * h, ty=ty, r=rng.uniform(0.012, 0.03) * h,
                                          tebal=rng.uniform(0.9, 1.2), tetes=1, hujan=True))
            elif j in ("burung", "burung_gel"):
                x = self._x_jalan(ev, k, 0.08 * h)
                y = ev["y"] + 0.03 * h * math.sin(k * 12)
                while ev["jatuh"] and k >= ev["jatuh"][0]:
                    ev["jatuh"].pop(0)
                    if 0.03 * w < x < 0.97 * w:
                        self.proy.append(dict(jenis="tai", x=x, y=y + 0.03 * h, vx=ev["side"] * 0.1 * h, vy=0.1 * h,
                                              g=1.5 * h, ty=rng.uniform(max(y + 0.12 * h, 0.3 * h), 0.92 * h),
                                              r=rng.uniform(0.03, 0.045) * h, tebal=1.15, tetes=2))
            elif j == "kucing":
                n = int(k * ev["dur"] / 0.17)
                while ev["langkah"] < n:
                    ev["langkah"] += 1
                    x = self._x_jalan(ev, ev["langkah"] * 0.17 / ev["dur"], 0.12 * h)
                    if 0 < x < w:
                        off = (1 if ev["langkah"] % 2 else -1) * 0.028 * h
                        kaca.jejak(x, ev["y"] + 0.11 * h + off, 0.021 * h, 0.0 if ev["side"] > 0 else math.pi)
            elif j == "saus":
                total = sum(ev["seg"])
                f = min(1.0, max(0.0, (k - 0.15) / 0.65))
                L1 = total * f
                if L1 > ev["tulis"] + 1:
                    pts = self._titik_saus(ev, L1)
                    kaca.garis("saus", pts[-3:] if len(pts) > 3 else pts, 0.02 * h, 1.1)
                    for i in range(1, len(ev["jalur"]) - 1):  # gumpalan di tiap belokan
                        cum = sum(ev["seg"][:i])
                        if ev["tulis"] < cum <= L1:
                            px, py = ev["jalur"][i]
                            kaca.ciprat("saus", px, py, 0.03 * h, 1.15, 2)
                    ev["tulis"] = L1
                if f >= 1 and not ev["tetes"]:
                    ev["tetes"] = True
                    for _ in range(5):
                        i = int(rng.integers(0, len(ev["jalur"]) - 1))
                        a, b_ = ev["jalur"][i], ev["jalur"][i + 1]
                        u = rng.random()
                        kaca.ciprat("saus", a[0] + (b_[0] - a[0]) * u, a[1] + (b_[1] - a[1]) * u, 0.01 * h, 0.9, 1)
            if k >= 1:
                ev["done"] = True
        self.aksi = [ev for ev in self.aksi if not ev["done"]]

    def _update_proy(self, now, dt):
        keep = []
        for p in self.proy:
            p["vy"] += p["g"] * dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            if ("ty" in p and p["y"] >= p["ty"]) or ("th" in p and now >= p["th"]):
                self.kaca.ciprat(p["jenis"], p["x"], p["y"], p["r"], p["tebal"], p["tetes"])
                warna = {"lumpur": (45, 80, 120), "tai": (225, 240, 240), "saus": (40, 40, 200)}[p["jenis"]]
                for _ in range(5):
                    a = self.rng.uniform(0, 2 * math.pi)
                    sp = self.rng.uniform(0.1, 0.35) * self.h
                    self.partikel.append(["bit", p["x"], p["y"], math.cos(a) * sp, math.sin(a) * sp, now, 0.35, warna,
                                          max(2.0, p["r"] * 0.25)])
                if p["jenis"] == "tai":
                    self._bunyi("makan", now, 0.12)
                    self._popup("PLOK!", p["x"], p["y"] - p["r"] * 1.6, now, (240, 250, 250), 0.8, 0.6)
                else:
                    self._bunyi("potong", now, 0.25)
                continue
            if -0.2 * self.h < p["y"] < 1.2 * self.h:
                keep.append(p)
        self.proy = keep

    def _update_partikel(self, now, dt):
        keep = []
        for pt in self.partikel:
            if now - pt[5] > pt[6]:
                continue
            if now >= pt[5]:
                if pt[0] in ("air", "bit"):
                    pt[4] += 1.4 * self.h * dt
                pt[1] += pt[3] * dt
                pt[2] += pt[4] * dt
            keep.append(pt)
        self.partikel = keep[-260:]
        self.popups = [pp for pp in self.popups if now - pp[3] < pp[6]]

    # --- loop ---
    def update(self, hands, labels, now, dt, w, h):
        self.w, self.h = w, h
        dt = min(max(dt, 0.0), 0.05)
        if self.kaca is None or (self.kaca.w, self.kaca.h) != (w, h):
            self.kaca = Kaca(w, h)
        self._lacak(hands, now, dt)
        if hands:
            self.t_tangan = now
        self.jeda = self.state == "main" and now - self.t_tangan > 1.5
        if self.state != "selesai":
            self._usap(now, dt)
        self._update_aksi(now, dt)
        self._update_proy(now, dt)
        self.kaca.update(dt)
        self._update_partikel(now, dt)
        self.bersih = 1.0 - self.kaca.kotor(int(self.top * self.kaca.ky))

        st = self.state
        if st == "siap":
            if now - self.t0 >= LAMA_SIAP:
                self._mulai_babak(now)
        elif st == "intro":
            if now - self.t0 >= LAMA_INTRO:
                self.state, self.t0 = "main", now
        elif st == "main":
            if not self.jeda:
                self.waktu += dt
                while self.jadwal and self.jadwal[0][0] <= self.waktu:
                    self._picu(self.jadwal.pop(0)[1], now)
                if self.rayap > 0:
                    self.kaca.rayap(self.rayap, dt)
            if self.bersih >= TARGET and self._ombak_reda():
                self._beres(now)
            elif self.waktu >= LAMA_BABAK:
                self._gagal(now)
        elif st == "beres":
            if self.bersih >= 0.995 and not self.kinclong_ini:
                self._kinclong(now)
            if now >= self.t_akhir:
                self._mulai_sapu(now)
        elif st == "gagal":
            if now - self.t0 >= LAMA_GAGAL:
                if self.lives <= 0:
                    self._selesai(now)
                else:
                    self._mulai_sapu(now)
        elif st == "sapu":
            k = (now - self.t0) / LAMA_SAPU
            self.kaca.sapu_kiri(k * 1.12 * w - 0.06 * w)
            if k >= 1:
                self.kaca.kosongkan()
                self._mulai_babak(now)
        self.score = int(self.score_f)

    # --- gambar ---
    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        if self.kaca is not None:
            self.kaca.gambar(img)
        self._gambar_aksi(img, now)
        self._gambar_proy(img)
        self._gambar_kain(img, now)
        self._gambar_partikel(img, now, s)
        if self.state == "sapu":
            gambar_sapu(img, (now - self.t0) / LAMA_SAPU * 1.12 * w - 0.06 * w, self.top, h, s)
        fk = self.flash
        if fk[2] > 0 and 0 <= now - fk[0] < fk[2]:
            a = 0.45 * (1 - (now - fk[0]) / fk[2])
            cv2.addWeighted(img, 1 - a, np.full_like(img, fk[1]), a, 0, dst=img)
        if self.state not in ("siap", "selesai"):
            self._hud(img, now, s)
        for msg, x, y, t0, warna, sk, umur in self.popups:
            k = (now - t0) / umur
            _teks(img, msg, x, y - 40 * k * s, sk * s, warna, max(2, int(2 * sk)))
        if self.state == "siap":
            self._gambar_siap(img, now, s)
        elif self.state == "intro":
            self._pita(img, f"BABAK {self.babak}", self.subjudul, (0, 255, 255), s,
                       "Bersihkan sampai 90%!" if self.babak > 1 else "Usap pakai TELAPAK TANGAN terbuka - capai 90%!")
        elif self.state == "gagal":
            self._pita(img, "WAKTU HABIS!", "NYAWA -1" if self.lives > 0 else "NYAWA HABIS", (80, 80, 255), s)
        elif self.state == "selesai":
            self._gambar_akhir(img, s)
        if self.jeda:
            self._gambar_jeda(img, now, s)

    def _pita(self, img, judul, sub, warna, s, kecil=None):
        h, w = img.shape[:2]
        y = int(h * 0.44)
        _gelap(img, 0, y - int(70 * s), w, y + int(64 * s) + (int(34 * s) if kecil else 0), (20, 20, 20), 0.55)
        _teks(img, judul, w / 2, y, 1.9 * s, warna, 5)
        _teks(img, sub, w / 2, y + int(46 * s), 0.95 * s, (255, 255, 255), 2)
        if kecil:
            _teks(img, kecil, w / 2, y + int(84 * s), 0.7 * s, (200, 240, 255), 2)

    def _hud(self, img, now, s):
        h, w = img.shape[:2]
        y = draw_score_lives(img, self.top, self.score, self.lives, s, NYAWA)
        bw, bh = int(440 * s), int(26 * s)
        x0, y0 = (w - bw) // 2, int(y + 18 * s)
        _gelap(img, x0 - 4, y0 - 4, x0 + bw + 4, y0 + bh + 4, (20, 20, 20), 0.65)
        b = max(0.0, min(1.0, self.bersih))
        warna = (80, 220, 80) if b >= TARGET else ((40, 200, 255) if b >= 0.6 else (70, 70, 235))
        cv2.rectangle(img, (x0, y0), (x0 + int(bw * b), y0 + bh), warna, -1)
        tx = x0 + int(bw * TARGET)
        cv2.line(img, (tx, y0 - int(6 * s)), (tx, y0 + bh + int(6 * s)), (255, 255, 255), max(2, int(3 * s)))
        _teks(img, "90%", tx, y0 + bh + int(22 * s), 0.45 * s, (255, 255, 255), 1)
        _teks(img, f"BERSIH {int(b * 100)}%", w / 2, y0 + bh - int(6 * s), 0.65 * s, (255, 255, 255), 2)
        _teks(img, f"BABAK {self.babak}", x0 - int(150 * s), y0 + bh - int(4 * s), 0.75 * s, (255, 255, 255), 2, kiri=True)
        sisa = max(0.0, LAMA_BABAK - self.waktu) if self.state in ("main", "beres", "gagal") else LAMA_BABAK
        cx, cy, r = x0 + bw + int(42 * s), y0 + bh // 2, int(22 * s)
        urgent = sisa < 6 and self.state == "main"
        progress_ring(img, (cx, cy), r, sisa / LAMA_BABAK, (60, 60, 255) if urgent else (0, 255, 255))
        if urgent and int(now * 4) % 2 == 0:
            cv2.circle(img, (cx, cy), r + int(6 * s), (60, 60, 255), max(2, int(2 * s)), cv2.LINE_AA)
        _teks(img, str(int(math.ceil(sisa))), cx, cy + int(8 * s), 0.7 * s, (255, 255, 255), 2)
        if self.kali >= 1.2:
            _teks(img, f"COMBO x{self.kali:.1f}", w / 2, y0 + bh + int(36 * s), 0.8 * s, (0, 230, 255), 2)
        bn = self.banner
        if bn and now < bn[2] and int((now - bn[1]) * 5) % 3 != 2:
            by = y0 + bh + int(84 * s)
            _gelap(img, w * 0.18, by - int(36 * s), w * 0.82, by + int(14 * s), (20, 20, 120), 0.6)
            _teks(img, bn[0], w / 2, by, 1.0 * s, (255, 255, 255), 3)
            if bn[3]:  # panah dari sisi datangnya pengacau
                ax = int(w * 0.06) if bn[3] > 0 else int(w * 0.94)
                ay = int(h * 0.5)
                d = bn[3] * int(60 * s)
                pts = np.array([(ax + d, ay), (ax - d // 2, ay - int(50 * s)), (ax - d // 2, ay + int(50 * s))], np.int32)
                cv2.fillPoly(img, [pts], (60, 60, 255), cv2.LINE_AA)
                cv2.polylines(img, [pts], True, (255, 255, 255), max(2, int(3 * s)), cv2.LINE_AA)
        if self.state == "main":  # petunjuk dekat tangan
            for tr in self.tangan:
                if not tr["lihat"]:
                    continue
                px, py = tr["pos"]
                R = self._kuas(tr)
                if tr["bk"] < 0.5 and now - tr["t_buka"] > 1.0:
                    _teks(img, "BUKA TELAPAKMU!", px, py - R - int(10 * s), 0.7 * s, (0, 230, 255), 2)
                elif tr["bk"] >= 0.5 and now - tr["t_gerak"] > 1.5:
                    _teks(img, "GOSOK! GERAKKAN", px, py - R - int(10 * s), 0.7 * s, (0, 230, 255), 2)

    def _gambar_kain(self, img, now):
        """Kain lap biru tembus pandang di bawah telapak yang terbuka."""
        h, w = img.shape[:2]
        for tr in self.tangan:
            if not tr["lihat"] or tr["bk"] < 0.5 or self.state == "selesai":
                continue
            R = self._kuas(tr)
            cx, cy = tr["pos"]
            a = tr["ang"] + math.pi / 2 + (0.12 * math.sin(now * 18) if tr["wipe"] else 0.0)
            ca, sa = math.cos(a), math.sin(a)
            hw = 0.82 * R
            pts = []
            for i in range(16):  # persegi membulat
                t = i / 16 * 2 * math.pi
                ux, uy = math.cos(t), math.sin(t)
                k = 1.0 / max(abs(ux), abs(uy)) ** 0.75 if max(abs(ux), abs(uy)) > 0 else 1.0
                px, py = ux * hw * min(k, 1.25), uy * hw * min(k, 1.25)
                pts.append((cx + px * ca - py * sa, cy + px * sa + py * ca))
            pts = np.int32(np.round(pts))
            x0, y0 = max(0, pts[:, 0].min() - 4), max(0, pts[:, 1].min() - 4)
            x1, y1 = min(w, pts[:, 0].max() + 5), min(h, pts[:, 1].max() + 5)
            if x1 - x0 < 4 or y1 - y0 < 4:
                continue
            roi = img[y0:y1, x0:x1]
            over = roi.copy()
            loc = pts - (x0, y0)
            cv2.fillPoly(over, [loc], (235, 185, 95), cv2.LINE_AA)
            cv2.polylines(over, [loc], True, (150, 100, 30), max(2, int(R * 0.05)), cv2.LINE_AA)
            inner = np.int32(np.round((loc - loc.mean(0)) * 0.84 + loc.mean(0)))
            for i in range(0, len(inner), 2):  # jahitan
                cv2.line(over, tuple(inner[i]), tuple(inner[(i + 1) % len(inner)]), (255, 235, 200),
                         max(1, int(R * 0.03)), cv2.LINE_AA)
            al = 0.5 if tr["wipe"] else 0.3
            cv2.addWeighted(over, al, roi, 1 - al, 0, dst=roi)

    def _gambar_aksi(self, img, now):
        h, w = img.shape[:2]
        for ev in self.aksi:
            if now < ev["t0"]:
                continue
            k = (now - ev["t0"]) / ev["dur"]
            j = ev["jenis"]
            if j == "awan":
                sc = min(1.0, k / 0.15) * (1.0 if k < 0.88 else max(0.0, (1 - k) / 0.12))
                if sc > 0.05:
                    gambar_awan(img, ev["pos"][0], ev["pos"][1] - 0.02 * h * math.sin(now * 3), 0.1 * h * sc, now,
                                1.0 if 0.2 < k < 0.85 else 0.0)
            elif j in ("truk", "truk_kecil"):
                gambar_truk(img, self._x_jalan(ev, k, 0.36 * h), h * 1.01, 0.17 * h, ev["side"], now)
            elif j in ("burung", "burung_gel"):
                x = self._x_jalan(ev, k, 0.08 * h)
                gambar_burung(img, x, ev["y"] + 0.03 * h * math.sin(k * 12), 0.04 * h, ev["side"], now)
                if j == "burung_gel":
                    gambar_burung(img, x - ev["side"] * 0.13 * h, ev["y"] + 0.06 * h + 0.03 * h * math.sin(k * 12 + 2),
                                  0.032 * h, ev["side"], now + 0.3)
            elif j == "kucing":
                gambar_kucing(img, self._x_jalan(ev, k, 0.12 * h), ev["y"], 0.07 * h, ev["side"], now)
            elif j == "saus":
                masuk = min(1.0, k / 0.15) if k < 0.85 else max(0.0, (1 - k) / 0.15)
                bx = (-0.06 + 0.1 * masuk) * w if ev["side"] > 0 else (1.06 - 0.1 * masuk) * w
                semprot = 1.0 if 0.15 < k < 0.8 else 0.0
                ujung = gambar_botol(img, bx, ev["y"], 0.08 * h, ev["side"], now, semprot)
                if semprot:
                    pts = self._titik_saus(ev, ev["tulis"])
                    if pts:
                        ex, ey = pts[-1]
                        cv2.line(img, (int(ujung[0]), int(ujung[1])), (int(ex), int(ey)), (40, 40, 215),
                                 max(3, int(0.012 * h)), cv2.LINE_AA)
                        cv2.circle(img, (int(ex), int(ey)), max(3, int(0.014 * h)), (60, 70, 235), -1, cv2.LINE_AA)

    def _gambar_proy(self, img):
        h = img.shape[0]
        for p in self.proy:
            x, y = int(p["x"]), int(p["y"])
            if p["jenis"] == "tai":
                r = max(3, int(p["r"] * 0.35))
                cv2.circle(img, (x, y), r + 2, GARIS, -1, cv2.LINE_AA)
                cv2.circle(img, (x, y), r, (230, 245, 245), -1, cv2.LINE_AA)
                cv2.circle(img, (x, y - r), max(2, r // 2), (230, 245, 245), -1, cv2.LINE_AA)
            elif p.get("hujan"):
                ln = int(0.05 * h)
                cv2.line(img, (x, y - ln), (x, y), (40, 75, 115), max(2, int(p["r"] * 0.3)), cv2.LINE_AA)
            else:
                r = max(3, int(p["r"] * 0.45))
                cv2.circle(img, (x, y), r, (40, 75, 115), -1, cv2.LINE_AA)
                cv2.circle(img, (x - r // 3, y - r // 3), max(1, r // 3), (90, 135, 175), -1, cv2.LINE_AA)

    def _gambar_partikel(self, img, now, s):
        for pt in self.partikel:
            kind, x, y = pt[0], pt[1], pt[2]
            if now < pt[5]:
                continue
            k = (now - pt[5]) / pt[6]
            if kind == "kilau":
                r = pt[8] * math.sin(math.pi * min(1.0, k))
                gambar_bintang(img, (x, y), r, (255, 255, 255) if int(k * 8) % 2 else (150, 245, 255), max(1, int(2 * s)))
            else:
                cv2.circle(img, (int(x), int(y)), max(1, int(pt[8] * (1 - 0.5 * k))), pt[7], -1, cv2.LINE_AA)

    def _gambar_siap(self, img, now, s):
        h, w = img.shape[:2]
        k = now - self.t0
        pw, ph = int(400 * s), int(230 * s)
        x0, y0 = (w - pw) // 2, int(h * 0.3)
        t1 = "Usap layar dengan TELAPAK TANGAN terbuka"
        half = max(pw // 2 + int(24 * s), cv2.getTextSize(t1, cv2.FONT_HERSHEY_SIMPLEX, 0.8 * s, 2)[0][0] // 2 + int(22 * s))
        _gelap(img, w // 2 - half, y0 - int(96 * s), w // 2 + half, y0 + ph + int(80 * s), (25, 25, 25), 0.72)
        _teks(img, "SIAP?" if k < LAMA_SIAP - 1.0 else "MULAI!", w / 2, y0 - int(30 * s), 1.6 * s, (0, 255, 255), 4)
        # kaca mini berembun dengan wajah tersenyum di baliknya; telapak mengelap zig-zag
        if getattr(self, "_pane", None) is None or self._pane[0].shape[:2] != (ph, pw):
            base = np.full((ph, pw, 3), (235, 205, 160), np.uint8)
            c = (pw // 2, ph // 2)
            cv2.circle(base, c, int(ph * 0.33), (60, 200, 250), -1, cv2.LINE_AA)
            for ex in (-1, 1):
                cv2.circle(base, (c[0] + ex * int(ph * 0.12), c[1] - int(ph * 0.08)), max(2, int(ph * 0.035)),
                           (40, 40, 40), -1, cv2.LINE_AA)
            cv2.ellipse(base, (c[0], c[1] + int(ph * 0.06)), (int(ph * 0.16), int(ph * 0.12)), 0, 10, 170,
                        (40, 40, 40), max(2, int(3 * s)), cv2.LINE_AA)
            kabut = cv2.addWeighted(cv2.GaussianBlur(base, (0, 0), 6), 0.4, np.full_like(base, (246, 242, 236)), 0.6, 0)
            self._pane = (base, kabut)
        base, kabut = self._pane
        u = (k % 2.4) / 2.4

        def jalan(v):
            tri = (v * 3) % 2
            tri = tri if tri < 1 else 2 - tri
            return pw * (0.12 + 0.76 * tri), ph * (0.18 + 0.64 * v)

        jejak = np.zeros((ph, pw), np.uint8)
        pts = np.int32([jalan(v) for v in np.linspace(0, u, max(2, int(u * 60)))])
        cv2.polylines(jejak, [pts], False, 255, int(ph * 0.3), cv2.LINE_AA)
        j3 = cv2.cvtColor(cv2.blur(jejak, (9, 9)), cv2.COLOR_GRAY2BGR)
        pane = cv2.add(cv2.multiply(base, j3, scale=1 / 255), cv2.multiply(kabut, cv2.bitwise_not(j3), scale=1 / 255))
        img[y0:y0 + ph, x0:x0 + pw] = pane
        cv2.rectangle(img, (x0, y0), (x0 + pw, y0 + ph), (255, 255, 255), max(2, int(3 * s)))
        px, py = jalan(u)
        gambar_telapak(img, (x0 + px, y0 + py + ph * 0.05), ph * 0.2, ang=0.25 * math.sin(k * 8))
        _teks(img, t1, w / 2, y0 + ph + int(36 * s), 0.8 * s, (255, 255, 255), 2)
        _teks(img, "tangan diam / kepalan tidak mengelap", w / 2, y0 + ph + int(64 * s), 0.6 * s,
                    (200, 220, 240), 1)

    def _gambar_jeda(self, img, now, s):
        h, w = img.shape[:2]
        y = int(h * 0.62)
        _gelap(img, w * 0.2, y - int(80 * s), w * 0.8, y + int(46 * s), (20, 20, 20), 0.7)
        gambar_telapak(img, (w * 0.27, y - int(14 * s) + 6 * s * math.sin(now * 5)), 42 * s)
        _teks(img, "ANGKAT TANGANMU KE DEPAN KAMERA", w * 0.54, y - int(22 * s), 0.9 * s, (0, 255, 255), 2)
        _teks(img, "waktu berhenti dulu", w * 0.54, y + int(16 * s), 0.65 * s, (255, 255, 255), 2)

    def _gambar_akhir(self, img, s):
        h, w = img.shape[:2]
        dim(img, 0.5)
        _teks(img, "KACANYA MENANG...", w / 2, h * 0.32, 1.4 * s, (255, 255, 255), 3)
        _teks(img, f"SKOR: {self.score}", w / 2, h * 0.44, 1.6 * s, (0, 255, 255), 4)
        _teks(img, f"SAMPAI BABAK {self.babak}   |   KINCLONG x{self.kinclong}", w / 2, h * 0.53, 0.85 * s,
                    (255, 255, 255), 2)
        best = "REKOR BARU!" if self.new_best else f"TERBAIK: {self.scores.best('lap')}"
        _teks(img, best, w / 2, h * 0.62, 0.95 * s, (80, 230, 80) if self.new_best else (220, 220, 220), 2)
