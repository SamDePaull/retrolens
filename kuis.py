"""Retrolens - KUIS KOMPAK (tab DATE): seberapa kompak kalian berdua?

Pilih tema, lalu 10 pertanyaan. Kalian menjawab BERSAMAAN dengan MENUNJUK: ke kiri = pilihan kiri, ke kanan =
pilihan kanan. Untuk pertanyaan "Siapa yang lebih ...", tunjuk ORANGNYA (yang di kiri layar atau di kanan).
Tahan tunjukan sampai terkunci; jawaban disembunyikan sampai kalian berdua terkunci. Sama = KOMPAK!
Di akhir: persentase kekompakan + sertifikat berisi foto reaksi kalian (disimpan otomatis ke hasil/).
"""
import math

import cv2
import numpy as np

import panggung as pg
from efek import Teks, blit, make_heart, to_sprite
from games import Game, ui_scale
from panggung import (SR, _filt, _noise, _norm, _t, bass, gabung, hihat, kick, kotak_musik, lead, nada, petik, sapuan,
                      snare, tepuk)

# ===================== PENGATURAN =====================
JUMLAH_SOAL = 10
WAKTU_JAWAB = 20.0    # detik per pertanyaan
TAHAN = 0.8           # detik menunjuk sebelum jawaban terkunci
# ======================================================

WARNA_PEMAIN = [pg.PINK, pg.BIRU]
NAMA_PEMAIN = ["KIRI", "KANAN"]

SOAL = {
    "SANTAI": [
        ("Bakso atau mie ayam?", "BAKSO", "MIE AYAM"),
        ("Liburan ke pantai atau ke gunung?", "PANTAI", "GUNUNG"),
        ("Kopi atau teh?", "KOPI", "TEH"),
        ("Kucing atau anjing?", "KUCING", "ANJING"),
        ("Nonton film di bioskop atau di rumah?", "BIOSKOP", "DI RUMAH"),
        ("Makanan pedas atau tidak pedas?", "PEDAS", "TIDAK PEDAS"),
        ("Lebih suka pagi hari atau malam hari?", "PAGI", "MALAM"),
        ("Nasi goreng atau martabak?", "NASI GORENG", "MARTABAK"),
        ("Hujan-hujanan atau rebahan di rumah?", "HUJAN-HUJANAN", "REBAHAN"),
        ("Es krim cokelat atau vanila?", "COKELAT", "VANILA"),
        ("Jalan-jalan naik motor atau mobil?", "MOTOR", "MOBIL"),
        ("Main game atau baca buku?", "MAIN GAME", "BACA BUKU"),
        ("Lagu galau atau lagu semangat?", "GALAU", "SEMANGAT"),
        ("Sarapan nasi atau roti?", "NASI", "ROTI"),
        ("Belanja online atau ke toko langsung?", "ONLINE", "KE TOKO"),
        ("Film horor atau film komedi?", "HOROR", "KOMEDI"),
        ("Durian: suka atau tidak?", "SUKA", "TIDAK"),
        ("Martabak manis atau martabak telur?", "MANIS", "TELUR"),
        ("Lebih enak chat atau telepon?", "CHAT", "TELEPON"),
        ("Akhir pekan di rumah atau keluar?", "DI RUMAH", "KELUAR"),
        ("Bubur diaduk atau tidak diaduk?", "DIADUK", "TIDAK DIADUK"),
        ("Seblak atau cilok?", "SEBLAK", "CILOK"),
        ("Tidur siang atau begadang?", "TIDUR SIANG", "BEGADANG"),
        ("Musim hujan atau musim kemarau?", "HUJAN", "KEMARAU"),
        ("Teh manis atau air putih?", "TEH MANIS", "AIR PUTIH"),
    ],
    "ROMANTIS": [
        ("Kencan impian: makan malam romantis atau piknik di taman?", "MAKAN MALAM", "PIKNIK"),
        ("Lebih suka dikasih bunga atau cokelat?", "BUNGA", "COKELAT"),
        ("Bahasa cinta: kata-kata manis atau pelukan?", "KATA MANIS", "PELUKAN"),
        ("Kejutan ulang tahun: pesta ramai atau berdua saja?", "PESTA RAMAI", "BERDUA SAJA"),
        ("Surat cinta tulisan tangan atau voice note?", "SURAT", "VOICE NOTE"),
        ("Lebih romantis lihat sunset atau lihat bintang?", "SUNSET", "BINTANG"),
        ("Hadiah yang berguna atau yang berkesan?", "BERGUNA", "BERKESAN"),
        ("Masak bareng atau makan di luar?", "MASAK BARENG", "MAKAN DI LUAR"),
        ("Dansa pelan di dapur atau karaoke berdua?", "DANSA", "KARAOKE"),
        ("Liburan berdua: road trip atau staycation?", "ROAD TRIP", "STAYCATION"),
        ("Gandengan tangan atau dirangkul?", "GANDENGAN", "DIRANGKUL"),
        ("Ucapan selamat pagi lewat chat atau telepon?", "CHAT", "TELEPON"),
        ("Kencan saat hujan: satu payung berdua atau lari bareng?", "SATU PAYUNG", "LARI BARENG"),
        ("Hari jadi dirayakan tiap bulan atau tiap tahun?", "TIAP BULAN", "TIAP TAHUN"),
        ("Lebih suka digombalin atau diperhatiin?", "DIGOMBALIN", "DIPERHATIIN"),
        ("Gombalan yang lucu atau yang puitis?", "LUCU", "PUITIS"),
        ("Nonton film romantis: nangis bareng atau ketawa bareng?", "NANGIS", "KETAWA"),
        ("Malam minggu: keliling kota atau ngobrol di teras?", "KELILING KOTA", "NGOBROL"),
        ("Lebih berarti: hadiah atau waktu bersama?", "HADIAH", "WAKTU BERSAMA"),
        ("Kalau kangen: langsung bilang atau kasih kode?", "LANGSUNG BILANG", "KASIH KODE"),
        ("Foto berdua: banyak gaya atau satu foto terbaik?", "BANYAK GAYA", "SATU TERBAIK"),
        ("Panggilan sayang: nama panggilan lucu atau nama asli?", "PANGGILAN LUCU", "NAMA ASLI"),
        ("Kencan pertama yang ideal: kafe atau jalan-jalan?", "KAFE", "JALAN-JALAN"),
        ("Lagu kita: lagu romantis atau lagu lucu?", "ROMANTIS", "LUCU"),
        ("Lebih manis: dijemput pulang atau disiapkan sarapan?", "DIJEMPUT", "SARAPAN"),
    ],
    "TENTANG KITA": [
        ("Siapa yang lebih sering ngambek?", "tukang ngambek"),
        ("Siapa yang duluan suka?", "duluan suka"),
        ("Siapa yang lebih boros?", "lebih boros"),
        ("Siapa yang paling lama siap-siap?", "lama siap-siap"),
        ("Siapa yang lebih sering minta maaf duluan?", "minta maaf duluan"),
        ("Siapa yang lebih jago masak?", "jago masak"),
        ("Siapa yang lebih gampang nangis nonton film?", "gampang nangis"),
        ("Siapa yang lebih sering telat?", "sering telat"),
        ("Siapa yang lebih cemburuan?", "cemburuan"),
        ("Siapa yang lebih sering bilang 'terserah'?", "bilang terserah"),
        ("Siapa yang paling susah bangun pagi?", "susah bangun"),
        ("Siapa yang lebih romantis?", "lebih romantis"),
        ("Siapa yang lebih sering lupa tanggal penting?", "pelupa"),
        ("Siapa yang makannya lebih banyak?", "makan banyak"),
        ("Siapa yang lebih sering kirim stiker dan meme?", "raja stiker"),
        ("Siapa yang paling rewel kalau lapar?", "rewel kalau lapar"),
        ("Siapa yang lebih penakut?", "lebih penakut"),
        ("Siapa yang lebih sering main HP waktu kencan?", "main HP"),
        ("Siapa yang lebih pintar menabung?", "pintar menabung"),
        ("Siapa yang lebih sering kangen duluan?", "kangen duluan"),
        ("Siapa yang lebih suka foto-foto?", "suka foto"),
        ("Siapa yang paling susah pilih makanan?", "susah pilih makan"),
        ("Siapa yang suaranya lebih bagus kalau nyanyi?", "suara bagus"),
        ("Siapa yang lebih sering bikin ketawa?", "bikin ketawa"),
        ("Siapa yang lebih keras kepala?", "keras kepala"),
    ],
}
TEMA = ["CAMPUR", "SANTAI", "ROMANTIS", "TENTANG KITA"]
GELAR = [(100, "JODOH SEJATI", "Satu pikiran, satu hati!"),
         (80, "SEHATI", "Kalian kompak banget!"),
         (60, "SERASI", "Banyak samanya, sisanya bikin seru."),
         (40, "SALING MELENGKAPI", "Beda itu bumbu cinta."),
         (0, "BEDA TAPI CINTA", "Yuk, lebih sering ngobrol!")]


def gelar(persen):
    for batas, nama, kata in GELAR:
        if persen >= batas:
            return nama, kata
    return GELAR[-1][1:]


def arah_tunjuk(p):
    """'A' = menunjuk ke kiri layar, 'B' = ke kanan, None = tidak menunjuk (telunjuk ke atas / tangan terbuka)."""
    u = pg.tegak(p)
    if not u[1] or sum(u[2:]) >= 2:
        return None
    vx, vy = p[8][0] - p[5][0], p[8][1] - p[5][1]
    L = math.hypot(vx, vy)
    if L < 0.45 * pg.hsize(p) or abs(vx) < 0.55 * L:
        return None
    return "A" if vx < 0 else "B"


# ---------------------------------------------------------------------
# Suara
# ---------------------------------------------------------------------

def teks_pilihan(text, maks, s):
    """Baris + ukuran huruf untuk teks pilihan: dibungkus maks 2 baris, kata panjang dikecilkan,
    kata bertanda hubung (HUJAN-HUJANAN) boleh dipatah di tanda hubungnya kalau itu membuatnya lebih besar."""
    px = int(36 * s)
    lines = pg.bungkus(text, px, maks)
    if len(lines) > 2:
        px = int(28 * s)
        lines = pg.bungkus(text, px, maks)
    best = (min(pg.pas(ln, px, maks) for ln in lines), lines)
    if " " not in text and text.count("-") == 1:
        a, b = text.split("-")
        alt = [a + "-", b]
        best = max(best, (min(pg.pas(ln, int(36 * s), maks) for ln in alt), alt), key=lambda c: c[0])
    return best[1], best[0]


def buat_suara(rng):
    p = pg.Pola(118, 4)
    prog = [(60, [64, 67, 72]), (57, [64, 69, 72]), (53, [65, 69, 72]), (55, [62, 67, 71])]  # C Am F G
    riff = [0, None, 2, 1, None, 2, 0, None]
    for bar, (root, ch) in enumerate(prog):
        for beat in range(4):
            s0 = bar * 16 + beat * 4
            if beat in (0, 2):
                p.taruh(kick(rng), s0, 0.5)
            else:
                p.taruh(tepuk(rng), s0, 0.32)
            p.taruh(hihat(rng), s0 + 2, 0.12)
            p.taruh(hihat(rng), s0 + 3, 0.05)
            p.taruh(bass(nada(root - 24), 0.2), s0, 0.5)
            p.taruh(bass(nada(root - 12), 0.15), s0 + 2, 0.35)
        for st in (6, 14):
            for m in ch:
                p.taruh(lead(nada(m), 0.14), bar * 16 + st, 0.05)
        for i, k in enumerate(riff):
            if k is not None:
                p.taruh(petik(nada(ch[k] + 12), 0.35, 0.8), bar * 16 + i * 2, 0.09)
    loops = {"kuis": p.hasil(0.55)}
    S = {}
    n = int(0.12 * SR)
    t = _t(n)
    S["kunci"] = _norm(_filt(_noise(rng, n), 1500, 8000) * np.exp(-t * 120)
                       + np.sin(2 * np.pi * 1320 * t) * np.exp(-t * 30) * (t > 0.02), 0.5)
    n = int(0.08 * SR)
    t = _t(n)
    S["detak"] = _norm(np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 70) + 0.3 * _filt(_noise(rng, n), 2000) * np.exp(-t * 200), 0.4)
    # drum roll 1,3 detik makin keras, ditutup simbal
    roll = np.zeros(int(2.6 * SR), np.float32)
    k = 0.0
    while k < 1.25:
        g = 0.25 + 0.75 * (k / 1.25) ** 1.5
        hit = snare(rng, 0.08)
        i = int(k * SR)
        roll[i:i + len(hit)] += hit * g * 0.5
        k += 0.035
    n = int(1.3 * SR)
    t = _t(n)
    crash = _filt(_noise(rng, n), 3000) * np.exp(-t * 3) + 0.4 * _filt(_noise(rng, n), 600, 3000) * np.exp(-t * 6)
    i = int(1.3 * SR)
    roll[i:i + n] += _norm(crash, 0.7)
    roll[i:i + int(0.4 * SR)] += kick(rng, 0.4) * 0.8
    S["drum"] = _norm(roll, 0.75)
    bel = lambda m, dur=1.0: kotak_musik(nada(m), dur)
    S["cocok"] = _norm(gabung((bel(84), 0), (bel(88), 0.08), (bel(91), 0.16), (bel(96, 1.4), 0.24),
                              (bel(100, 1.2), 0.32)), 0.6)
    tromb = lambda m, dur: _filt(lead(nada(m), dur, 0.02), hi=1400)
    S["beda"] = _norm(gabung((tromb(55, 0.3), 0), (tromb(54, 0.3), 0.32), (tromb(53, 0.3), 0.64),
                             (tromb(52, 0.9) * np.linspace(1, 0.3, int(0.9 * SR)), 0.96)), 0.55)
    n = int(2.8 * SR)
    clap = np.zeros(n, np.float32)
    for _ in range(420):
        i = int(rng.uniform(0, 2.4) * SR)
        c = tepuk(rng, 0.06) * rng.uniform(0.2, 0.6)
        clap[i:i + len(c)] += c[:n - i]
    clap *= np.minimum(1, _t(n) / 0.2) * np.minimum(1, (2.8 - _t(n)) / 1.0)
    S["tepuk"] = _norm(_filt(clap, 500, 7000), 0.5)
    S["fanfare"] = _norm(gabung((lead(nada(72), 0.16), 0), (lead(nada(76), 0.16), 0.16), (lead(nada(79), 0.16), 0.32),
                                (lead(nada(84), 0.9) + lead(nada(79), 0.9) * 0.6 + lead(nada(76), 0.9) * 0.5, 0.48)), 0.55)
    S["mulai"] = _norm(gabung((bel(79, 0.8), 0), (bel(84, 0.8), 0.1), (bel(88, 1.0), 0.2)), 0.45)
    S["whoosh"] = _norm(_filt(_noise(rng, int(0.5 * SR)), 400, 4000) * np.sin(np.pi * _t(int(0.5 * SR)) / 0.5) ** 2, 0.3)
    return loops, S


# ---------------------------------------------------------------------
# Permainan
# ---------------------------------------------------------------------

class KuisKompak(Game):
    NAME = "KUIS"
    NEEDS_FACE = True
    NEEDS_MASK = True
    HELP = ["KUIS KOMPAK: jawab bersamaan dengan MENUNJUK kiri / kanan (masing-masing SATU tangan), tahan sampai terkunci",
            "'Siapa yang lebih...' = tunjuk ORANGNYA. Jawaban dirahasiakan sampai kalian berdua terkunci"]

    def __init__(self, sfx=None, scores=None, sound_on=None):
        super().__init__(sfx, scores)
        self.sound_on = sound_on or (lambda: True)
        self.rng = np.random.default_rng()
        self.stage = pg.Panggung(pg.studio)
        self.parts = pg.Partikel(self.rng)
        self.teks = Teks()
        self.used = {k: set() for k in SOAL}
        self.now = 0.0
        self.hati = None
        self.reset(0.0)

    # ---------- suara ----------
    def enter(self, now):
        pg.musik().siapkan("kuis", buat_suara)
        self.reset(now)

    def leave(self):
        pg.musik().senyap()

    def play(self, name, gain=1.0, delay=0.0):
        if self.sound_on():
            pg.musik().play(name, gain, delay)

    # ---------- status ----------
    def reset(self, now):
        self.state, self.t0 = "tema", now
        self.tema = None
        self.soal, self.i = [], 0
        self.hasil = []
        self.pl = [self._pemain(), self._pemain()]
        self.q_t = self.u_t = self.end_t = now
        self.revealed = False
        self.cocok = None
        self.streak = 0
        self.tick = None
        self.flash = 0.0
        self.want_photo = None
        self.cert, self.saved = None, None
        self.persen, self.new_best = 0, False
        self.wajah = []

    @staticmethod
    def _pemain():
        return dict(cand=None, cand_t=0.0, ans=None, hand=None, lock_t=0.0)

    def buttons(self, w, h):
        if self.state == "tema":
            return self.center_buttons(["KUIS:" + t for t in TEMA], w, h, 0.72, bw=250, bh=60)
        if self.state == "hasil" and self.now - self.end_t > 1.2:
            return self.center_buttons(["KUIS:MAIN LAGI"], w, h, 0.86, bw=260, bh=60)
        return []

    def draw_ui(self, img, now, hover=None):
        for label, rect in self.buttons(img.shape[1], img.shape[0]):
            pg.tombol(img, rect, label.split(":")[-1], label == hover, teks=self.teks)

    def click(self, label, now):
        name = label.split(":")[-1]
        if self.state == "tema" and name in TEMA:
            self._mulai(name, now)
        elif name == "MAIN LAGI":
            self.reset(now)

    def _ambil(self, tema, n):
        pool = SOAL[tema]
        free = [i for i in range(len(pool)) if i not in self.used[tema]]
        if len(free) < n:
            self.used[tema].clear()
            free = list(range(len(pool)))
        pick = list(self.rng.choice(free, size=n, replace=False))
        self.used[tema].update(int(i) for i in pick)
        out = []
        for i in pick:
            q = pool[int(i)]
            if tema == "TENTANG KITA":
                out.append(dict(tema=tema, q=q[0], a="YANG KIRI", b="YANG KANAN", label=q[1], kita=True))
            else:
                out.append(dict(tema=tema, q=q[0], a=q[1], b=q[2], label=None, kita=False))
        return out

    def _mulai(self, tema, now):
        self.tema = tema
        if tema == "CAMPUR":
            names = ["SANTAI", "ROMANTIS", "TENTANG KITA"]
            counts = [JUMLAH_SOAL // 3 + (1 if i < JUMLAH_SOAL % 3 else 0) for i in range(3)]
            items = []
            for nm, c in zip(names, counts):
                items += self._ambil(nm, c)
            order = self.rng.permutation(len(items))
            self.soal = [items[int(i)] for i in order]
        else:
            self.soal = self._ambil(tema, JUMLAH_SOAL)
        self.i = 0
        self.hasil = []
        self.streak = 0
        self.play("mulai")
        self._soal_baru(now)

    def _soal_baru(self, now):
        self.state = "tanya"
        self.q_t = now
        self.revealed = False
        self.cocok = None
        self.tick = None
        for P in self.pl:
            P.update(cand=None, cand_t=now, ans=None, lock_t=0.0)
        self.play("whoosh", 0.6)

    # ---------- per frame ----------
    def update(self, hands, labels, now, dt, w, h):
        self.now = now
        self.w, self.h = w, h
        dt = min(max(dt, 0.0), 0.1)
        s = ui_scale(w)
        m = pg.musik()
        m.master = pg.VOLUME if self.sound_on() else 0.0
        m.loop("kuis", {"tema": 0.45, "tanya": 0.4, "ungkap": 0.2, "hasil": 0.3}[self.state])
        self.wajah = sorted((pg.wajah_info(f) for f in self.faces[:2]), key=lambda c: c[0][0])
        kiri, kanan = pg.bagi_pemain(hands, self.faces, w)
        for idx, p in enumerate((kiri, kanan)):
            P = self.pl[idx]
            P["hand"] = p
            if self.state != "tanya" or P["ans"] is not None:
                continue
            a = arah_tunjuk(p) if p is not None else None
            if a != P["cand"]:
                P["cand"], P["cand_t"] = a, now
            elif a is not None and now - P["cand_t"] >= TAHAN:
                P["ans"], P["lock_t"] = a, now
                self.play("kunci", 0.8)
                tip = (p[8][0], p[8][1])
                self.parts.ledak("kilau", tip, 8, 240 * s, 0.5, 16 * s, WARNA_PEMAIN[idx])
        self.parts.update(dt)
        self.flash = max(0.0, self.flash - dt * 2)
        if self.state == "tanya":
            left = WAKTU_JAWAB - (now - self.q_t)
            sec = math.ceil(left)
            if left <= 5 and sec != self.tick and sec > 0:
                self.tick = sec
                self.play("detak", 0.7)
            if all(P["ans"] is not None for P in self.pl) or left <= 0:
                self.state, self.u_t = "ungkap", now
                self.play("drum", 0.9)
        elif self.state == "ungkap":
            k = now - self.u_t
            if k >= 1.3 and not self.revealed:
                self._ungkap(now, s)
            if k >= 4.3:
                self.i += 1
                if self.i >= len(self.soal):
                    self._selesai(now)
                else:
                    self._soal_baru(now)

    def _ungkap(self, now, s):
        self.revealed = True
        a, b = self.pl[0]["ans"], self.pl[1]["ans"]
        self.cocok = a is not None and a == b
        q = self.soal[self.i]
        self.hasil.append(dict(q=q, ans=(a, b), cocok=self.cocok, foto=None))
        w, h = self.w, self.h
        if self.cocok:
            self.streak += 1
            self.play("cocok")
            self.flash = 1.0
            c = self._kotak_pilihan(a, w, h, s)
            cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
            self.parts.ledak("hati", (cx, cy), 14, 520 * s, 1.6, 40 * s, [(150, 80, 255), (200, 130, 255), (120, 60, 230)],
                             g=200 * s, hambat=1.2)
            self.parts.ledak("kilau", (cx, cy), 16, 600 * s, 0.9, 22 * s, (180, 230, 255))
            for _ in range(70):
                self.parts.tambah("konfeti", self.rng.uniform(0, w), self.rng.uniform(-0.3, 0) * h,
                                  self.rng.normal(0, 60) * s, self.rng.uniform(150, 350) * s, 3.0, 11 * s,
                                  pg.KONFETI[int(self.rng.integers(len(pg.KONFETI)))], g=120 * s, hambat=0.8)
        else:
            self.streak = 0
            self.play("beda")
        self.want_photo = now + 0.7

    def _selesai(self, now):
        self.state, self.end_t = "hasil", now
        n = max(1, len(self.hasil))
        self.persen = int(round(100 * sum(r["cocok"] for r in self.hasil) / n))
        self.new_best = self.scores.submit("kuis", self.persen)
        self.play("fanfare")
        self.play("tepuk", 0.8, 0.3)
        nama, _kata = gelar(self.persen)
        # 4 foto reaksi: 2 kompak + 2 beda terakhir (kalau kurang, diisi yang lain), urut sesuai soal
        ada = [i for i, r in enumerate(self.hasil) if r["foto"] is not None]
        good = [i for i in ada if self.hasil[i]["cocok"]][-2:]
        bad = [i for i in ada if not self.hasil[i]["cocok"]][-2:]
        pick = good + bad
        pick += [i for i in ada if i not in pick][:max(0, 4 - len(pick))]
        fotos = []
        for i in sorted(pick)[:4]:
            r = self.hasil[i]
            fotos.append((r["foto"], self._keterangan(r), (110, 40, 150) if r["cocok"] else (150, 90, 60)))
        tema = self.tema.title() if self.tema else ""
        self.cert = pg.photostrip(fotos, f"{self.persen}% {nama}", f"Kuis Kompak - {tema} - {pg.tanggal()}",
                                  kertas=(238, 228, 252), tinta=(110, 40, 150), kolom=2, lebar_foto=440)
        if pg.FOTO_OTOMATIS:
            try:
                path = pg.simpan(self.cert, "kuis")
                self.saved = "Sertifikat: hasil/" + path.replace("\\", "/").split("/")[-1]
            except Exception as e:
                self.saved = f"Gagal menyimpan: {e}"
        s = ui_scale(self.w)
        for _ in range(120):
            self.parts.tambah("konfeti", self.rng.uniform(0, self.w), self.rng.uniform(-0.4, 0) * self.h,
                              self.rng.normal(0, 60) * s, self.rng.uniform(150, 350) * s, 4.0, 12 * s,
                              pg.KONFETI[int(self.rng.integers(len(pg.KONFETI)))], g=120 * s, hambat=0.8)

    @staticmethod
    def _keterangan(r):
        q, (a, b) = r["q"], r["ans"]
        if q["kita"]:
            if r["cocok"]:
                return f"KOMPAK: {q['label']} = {'KIRI' if a == 'A' else 'KANAN'}"
            return f"BEDA: {q['label']}?"
        if r["cocok"]:
            return f"KOMPAK: {q['a'] if a == 'A' else q['b']}"
        return f"BEDA: {q['a']} / {q['b']}"

    # ---------- tata letak ----------
    def _kotak_pilihan(self, which, w, h, s):
        """Kotak pilihan di pojok kiri / kanan atas, sejajar kartu soal (supaya tidak menutupi wajah)."""
        bw, bh = 0.215 * w, 0.2 * h
        y0 = self.top + 14 * s
        x0 = 0.012 * w if which == "A" else 0.988 * w - bw
        return x0, y0, x0 + bw, y0 + bh

    def _anchor(self, idx):
        """Titik awal panah jawaban pemain: label nama di atas kepala, atau ujung telunjuk."""
        if len(self.wajah) == 2:
            (cx, cy), r = self.wajah[idx]
            return cx, cy - r * 1.25
        if len(self.wajah) == 1:
            (cx, cy), r = self.wajah[0]
            side = 0 if cx < self.w / 2 else 1
            if side == idx:
                return cx, cy - r * 1.25
        P = self.pl[idx]
        if P["hand"] is not None:
            return P["hand"][8]
        return (self.w * (0.35 if idx == 0 else 0.65), self.h * 0.75)

    # ---------- gambar ----------
    def _lampu(self, now):
        st = self.stage
        w2, h2 = st.w2, st.h2
        rev = self.state == "ungkap" and self.revealed
        for i, (ax, ph, col) in enumerate(((0.12, 0.0, (150, 60, 200)), (0.88, 2.1, (200, 120, 90)))):
            if rev and self.cocok:
                ang = math.radians(90 + (18 if i == 0 else -18) * (1 if ax < 0.5 else -1))
                col = (160, 110, 255)
            else:
                ang = math.radians(90 + (25 if ax < 0.5 else -25) + 22 * math.sin(now * 0.7 + ph))
            apex = (ax * w2, -0.05 * h2)
            L, spread = 1.4 * h2, math.radians(9)
            p1 = (apex[0] + L * math.cos(ang - spread), apex[1] + L * math.sin(ang - spread))
            p2 = (apex[0] + L * math.cos(ang + spread), apex[1] + L * math.sin(ang + spread))
            cv2.fillConvexPoly(st.bg, np.array([apex, p1, p2], np.int32), [v * 0.35 for v in col], cv2.LINE_AA)
        step = int(now * (12 if rev else 6))
        for xi, x in enumerate((0.03, 0.97)):
            for i in range(9):
                lit = (i + step + xi) % 3 == 0 or (rev and self.cocok and (step % 2 == 0))
                if rev and not self.cocok:
                    lit = step % 2 == 0
                    col = (40, 40, 220)
                else:
                    col = (60, 190, 255)
                if lit:
                    cv2.circle(st.bg, (int(x * w2), int((0.12 + i * 0.1) * h2)), max(2, int(0.012 * h2)), col, -1,
                               cv2.LINE_AA)

    def draw(self, img, now):
        h, w = img.shape[:2]
        s = ui_scale(w)
        st = self.stage
        st.mulai(img, self.mask)
        self._lampu(now)
        st.flash = np.array((90, 40, 120), np.float32) * self.flash
        self.parts.gambar(img, st)
        st.selesai(img)
        if self.state == "tema":
            self._layar_tema(img, now, s)
            return
        if self.state in ("tanya", "ungkap"):
            self._label_wajah(img, s)
            self._kartu(img, now, s)
            self._pilihan(img, now, s)
            self._status(img, now, s)
        if self.state == "ungkap":
            self._tampil_ungkap(img, now, s)
        if self.want_photo is not None and now >= self.want_photo and self.hasil:
            self.hasil[-1]["foto"] = pg.kecilkan(img)
            self.want_photo = None
        if self.state == "hasil":
            self._layar_hasil(img, now, s)

    def _layar_tema(self, img, now, s):
        h, w = img.shape[:2]
        T = self.teks
        top = self.top
        best = self.scores.best("kuis")
        y1 = top + (290 if best else 250) * s
        pg.kotak(img, w * 0.2, top + 20 * s, w * 0.8, y1, 30 * s, (60, 15, 50), 0.7, pg.PINK, 3 * s)
        T.draw(img, "KUIS KOMPAK", w / 2, top + 75 * s, int(66 * s), (255, 255, 255), "judul", glow=(150, 60, 200),
               center=True)
        T.draw(img, "Seberapa kompak kalian berdua?", w / 2, top + 135 * s, int(32 * s), (230, 200, 255), center=True)
        T.draw(img, "Jawab bersamaan dengan MENUNJUK ke kiri atau ke kanan (masing-masing satu tangan)", w / 2,
               top + 185 * s, pg.pas("Jawab bersamaan dengan MENUNJUK ke kiri atau ke kanan (masing-masing satu tangan)",
                                     int(22 * s), w * 0.56), (255, 255, 255), center=True)
        T.draw(img, "Jawaban dirahasiakan sampai kalian berdua terkunci", w / 2, top + 218 * s, int(22 * s),
               (200, 190, 230), center=True)
        if best:  # di dalam kartu, supaya tidak bertabrakan dengan teks bantuan di bawah layar
            T.draw(img, f"rekor kekompakan kalian: {best}%", w / 2, top + 258 * s, int(24 * s), (140, 225, 255),
                   center=True)
        T.draw(img, "Pilih tema:", w / 2, h * 0.67, int(28 * s), (255, 255, 255), center=True)

    def _label_wajah(self, img, s):
        q = self.soal[self.i] if self.i < len(self.soal) else None
        T = self.teks
        tags = []
        if len(self.wajah) == 2:
            tags = [(0, self.wajah[0]), (1, self.wajah[1])]
        elif len(self.wajah) == 1:
            c, r = self.wajah[0]
            tags = [(0 if c[0] < self.w / 2 else 1, self.wajah[0])]
        for idx, ((cx, cy), r) in tags:
            y = cy - r * 1.25
            txt = NAMA_PEMAIN[idx]
            px = int(24 * s)
            tw = pg.lebar_teks(txt, px) + 30 * s
            big = q is not None and q["kita"]
            col = WARNA_PEMAIN[idx]
            pg.kotak(img, cx - tw / 2, y - 22 * s, cx + tw / 2, y + 22 * s, 22 * s, col if big else
                     tuple(int(v * 0.6) for v in col), 0.85, (255, 255, 255), 2 * s)
            T.draw(img, txt, cx, y, px, (255, 255, 255), center=True)

    def _kartu(self, img, now, s):
        h, w = img.shape[:2]
        q = self.soal[self.i]
        T = self.teks
        px = int(38 * s)
        lines = pg.bungkus(q["q"], px, w * 0.47)
        if len(lines) > 2:
            px = int(30 * s)
            lines = pg.bungkus(q["q"], px, w * 0.47)
        y0 = self.top + 14 * s
        ch = 64 * s + len(lines) * px * 1.25
        intro = min(1.0, (now - self.q_t) / 0.25)
        x0, x1 = w * 0.24, w * 0.76
        pg.kotak(img, x0, y0, x1, y0 + ch, 26 * s, (55, 12, 45), 0.78 * intro, pg.PINK, 3 * s)
        tema = {"SANTAI": "SANTAI", "ROMANTIS": "ROMANTIS & GOMBAL", "TENTANG KITA": "TENTANG KITA"}[q["tema"]]
        T.draw(img, f"SOAL {self.i + 1}/{len(self.soal)}  -  {tema}", w / 2, y0 + 26 * s, int(20 * s), (220, 170, 255),
               center=True, op=intro)
        for j, ln in enumerate(lines):
            T.draw(img, ln, w / 2, y0 + 52 * s + (j + 0.5) * px * 1.25, px, (255, 255, 255), center=True, op=intro)
        if self.state == "tanya":  # sisa waktu
            left = max(0.0, 1 - (now - self.q_t) / WAKTU_JAWAB)
            bx0, bx1, by = w * 0.27, w * 0.73, y0 + ch + 14 * s
            pg.kotak(img, bx0, by, bx1, by + 10 * s, 5 * s, (40, 20, 40), 0.7)
            col = (120, 230, 255) if left > 0.25 else (80, 80, 255)
            if left > 0.01:
                pg.kotak(img, bx0, by, bx0 + (bx1 - bx0) * left, by + 10 * s, 5 * s, col, 0.95)

    def _pilihan(self, img, now, s):
        h, w = img.shape[:2]
        q = self.soal[self.i]
        T = self.teks
        rev = self.state == "ungkap" and self.revealed
        a, b = self.pl[0]["ans"], self.pl[1]["ans"]
        for which, text in (("A", q["a"]), ("B", q["b"])):
            x0, y0, x1, y1 = self._kotak_pilihan(which, w, h, s)
            chosen = rev and which in (a, b)
            both = rev and a == which and b == which
            fill = (150, 70, 200) if both else (70, 25, 60)
            edge = (255, 255, 255) if chosen else pg.PINK
            k = 1.0
            if both:
                k = 1 + 0.06 * math.sin((now - self.u_t) * 12) * max(0.0, 1 - (now - self.u_t - 1.3) / 1.5)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            hw, hh = (x1 - x0) / 2 * k, (y1 - y0) / 2 * k
            pg.kotak(img, cx - hw, cy - hh, cx + hw, cy + hh, 24 * s, fill, 0.8, edge, (5 if chosen else 3) * s)
            arrow = "<" if which == "A" else ">"
            ax = x0 + 30 * s if which == "A" else x1 - 30 * s
            T.draw(img, arrow, ax, cy, int(46 * s), (255, 255, 255), "judul", center=True)
            lines, px = teks_pilihan(text, (x1 - x0) - 96 * s, s)
            tx = cx + (18 * s if which == "A" else -18 * s)
            for j, ln in enumerate(lines):
                T.draw(img, ln, tx, cy + (j - (len(lines) - 1) / 2) * px * 1.15, px, (255, 255, 255), center=True)
            if chosen:  # siapa saja yang memilih kotak ini
                who = [i for i, an in enumerate((a, b)) if an == which]
                for j, idx in enumerate(who):
                    bx = x0 + 20 * s + j * 120 * s
                    pg.kotak(img, bx, y1 - 18 * s, bx + 110 * s, y1 + 18 * s, 18 * s, WARNA_PEMAIN[idx], 0.95,
                             (255, 255, 255), 2 * s)
                    T.draw(img, NAMA_PEMAIN[idx], bx + 55 * s, y1, int(20 * s), (255, 255, 255), center=True)

    def _status(self, img, now, s):
        """Status tiap pemain: lingkaran isi saat menunjuk, lencana TERKUNCI (tanpa membocorkan jawaban)."""
        h, w = img.shape[:2]
        T = self.teks
        for idx, P in enumerate(self.pl):
            col = WARNA_PEMAIN[idx]
            p = P["hand"]
            if self.state == "tanya" and P["ans"] is None and p is not None and P["cand"] is not None:
                k = min(1.0, (now - P["cand_t"]) / TAHAN)
                c = (int(p[8][0]), int(p[8][1]))
                r = int(28 * s)
                cv2.circle(img, c, r, (40, 40, 40), max(3, int(5 * s)), cv2.LINE_AA)
                cv2.ellipse(img, c, (r, r), -90, 0, 360 * k, col, max(3, int(5 * s)), cv2.LINE_AA)
            # cip status di bawah kotak pilihan
            bx0, by0, bx1, by1 = self._kotak_pilihan("A" if idx == 0 else "B", w, h, s)
            x, y = (bx0 + bx1) / 2, by1 + 46 * s
            if P["ans"] is not None:
                txt, fill = f"{NAMA_PEMAIN[idx]}: TERKUNCI", col
            elif p is None:
                txt, fill = f"{NAMA_PEMAIN[idx]}: angkat tangan", (70, 50, 70)
            else:
                txt, fill = f"{NAMA_PEMAIN[idx]}: tunjuk...", (90, 60, 90)
            if self.state == "ungkap":
                txt, fill = (f"{NAMA_PEMAIN[idx]}: " + ("tidak menjawab" if P["ans"] is None else "menjawab"),
                             col if P["ans"] is not None else (70, 50, 70))
            px = int(22 * s)
            tw = pg.lebar_teks(txt, px) + 34 * s
            pg.kotak(img, x - tw / 2, y - 20 * s, x + tw / 2, y + 20 * s, 20 * s, fill, 0.85, (255, 255, 255), 2 * s)
            T.draw(img, txt, x, y, px, (255, 255, 255), center=True)

    def _tampil_ungkap(self, img, now, s):
        h, w = img.shape[:2]
        T = self.teks
        k = now - self.u_t
        yb = h * 0.8  # tulisan hasil di bawah wajah, supaya foto reaksi tetap terlihat
        if not self.revealed:
            dots = "." * (1 + int(k * 4) % 3)
            T.draw(img, "Jawaban kalian" + dots, w / 2, yb, int(56 * s), (255, 255, 255), "judul", glow=(150, 60, 200),
                   center=True)
            return
        kk = min(1.0, (k - 1.3) / 0.35)
        for idx, P in enumerate(self.pl):  # panah dari tiap orang ke jawabannya
            if P["ans"] is None:
                continue
            a = np.array(self._anchor(idx), np.float32)
            x0, y0, x1, y1 = self._kotak_pilihan(P["ans"], w, h, s)
            tgt = np.array((x1 + 8 * s if P["ans"] == "A" else x0 - 8 * s, (y0 + y1) / 2 + (idx - 0.5) * 40 * s), np.float32)
            mid = (a + tgt) / 2 + np.array((0, -0.06 * h), np.float32)
            ts = np.linspace(0, kk, 24)[:, None]
            pts = ((1 - ts) ** 2 * a + 2 * (1 - ts) * ts * mid + ts ** 2 * tgt).astype(np.int32)
            col = WARNA_PEMAIN[idx]
            cv2.polylines(img, [pts], False, (30, 20, 30), max(4, int(12 * s)), cv2.LINE_AA)
            cv2.polylines(img, [pts], False, col, max(3, int(7 * s)), cv2.LINE_AA)
            if kk >= 1 and len(pts) >= 2:
                d = pts[-1] - pts[-3]
                ang = math.atan2(d[1], d[0])
                L = 26 * s
                tip = pts[-1]
                wing = [(tip[0] - L * math.cos(ang - 0.5), tip[1] - L * math.sin(ang - 0.5)),
                        (tip[0] - L * math.cos(ang + 0.5), tip[1] - L * math.sin(ang + 0.5))]
                cv2.fillConvexPoly(img, np.array([tip, wing[0], wing[1]], np.int32), col, cv2.LINE_AA)
        pop = 1 + 0.25 * max(0.0, 1 - (k - 1.3) / 0.25)
        if self.cocok:
            T.draw(img, "KOMPAK!", w / 2, yb, int(96 * s * pop), (255, 255, 255), "judul", glow=(170, 60, 255),
                   center=True)
            if self.streak >= 2:
                T.draw(img, f"{self.streak}x berturut-turut!", w / 2, yb + 76 * s, int(32 * s), (230, 210, 255),
                       center=True)
        else:
            a, b = self.pl[0]["ans"], self.pl[1]["ans"]
            msg = "BEDA!" if a is not None and b is not None else "WAKTU HABIS"
            T.draw(img, msg, w / 2, yb, int(90 * s * pop), (255, 255, 255), "judul", glow=(200, 120, 60), center=True)
            if self.hati is None or self.hati[0] != int(80 * s):  # hati patah: dua belahan menjauh
                S = max(16, int(80 * s) // 2 * 2)
                P8, I8 = to_sprite(*make_heart(S, (150, 80, 255), False))
                half = S // 2
                c = np.ascontiguousarray
                self.hati = (int(80 * s), (c(P8[:, :half]), c(I8[:, :half])), (c(P8[:, half:]), c(I8[:, half:])))
            (LP, LI), (RP, RI) = self.hati[1], self.hati[2]
            half = LP.shape[1]
            gap = int(min(60 * s, (k - 1.3) * 90 * s))
            cx, cy = int(w / 2), int(yb - 100 * s)
            blit(img, LP, LI, cx - half - gap // 2, cy - LP.shape[0] // 2)
            blit(img, RP, RI, cx + gap // 2, cy - LP.shape[0] // 2)

    def _layar_hasil(self, img, now, s):
        h, w = img.shape[:2]
        T = self.teks
        k = min(1.0, (now - self.end_t) / 0.6)
        img[:] = (img * (1 - 0.6 * k)).astype(np.uint8)
        cx = w * 0.3 if self.cert is not None else w / 2
        shown = int(round(self.persen * min(1.0, (now - self.end_t) / 1.6)))
        nama, kata = gelar(self.persen)
        T.draw(img, "KEKOMPAKAN KALIAN", cx, h * 0.24, int(34 * s), (230, 200, 255), center=True)
        T.draw(img, f"{shown}%", cx, h * 0.38, int(130 * s), (255, 255, 255), "judul", glow=(170, 60, 255), center=True)
        if now - self.end_t > 1.6:
            T.draw(img, nama, cx, h * 0.52, pg.pas(nama, int(56 * s), w * 0.5, "judul"), (120, 230, 255), "judul",
                   center=True)
            T.draw(img, kata, cx, h * 0.6, int(30 * s), (255, 255, 255), center=True)
            best = self.scores.best("kuis")
            T.draw(img, "REKOR BARU!" if self.new_best else f"rekor kekompakan: {best}%", cx, h * 0.67, int(26 * s),
                   (130, 240, 130) if self.new_best else (220, 220, 220), center=True)
            if self.saved:
                T.draw(img, self.saved, cx, h * 0.73, int(20 * s), (230, 210, 255), center=True)
        if self.cert is not None:
            ch_, cw = self.cert.shape[:2]
            sc = min((h * 0.8) / ch_, (w * 0.4) / cw)
            small = cv2.resize(self.cert, (int(cw * sc), int(ch_ * sc)), interpolation=cv2.INTER_AREA)
            y0 = int(max(self.top + 10 * s, h * 0.48 - small.shape[0] / 2))
            x0 = int(w * 0.56)
            y1, x1 = min(h, y0 + small.shape[0]), min(w, x0 + small.shape[1])
            img[y0:y1, x0:x1] = small[:y1 - y0, :x1 - x0]
