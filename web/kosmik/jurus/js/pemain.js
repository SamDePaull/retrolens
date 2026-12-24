// Pendekar: dua tangan 3D, badan (sudut pandang kedua), dan penerjemah masukan (kamera / tetikus / sentuh) menjadi segel, bidikan, lepasan.
import * as THREE from 'three';
import { Tangan3D } from './tangan.js';
import { LenganBaju } from './lengan.js';
import { POSE, titikPose, campurPose, putar, kenali, pegas } from './pose.js';
import { tinggi } from './dunia.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), jepit = (x, a, b) => Math.min(b, Math.max(a, x)), halus = (a, b, x) => { const t = jepit((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const SERONG = 0.62, GESER = 2.2, DIAM = { telapak: 1.0, mekar: 0.3 };   // SERONG: geser paling banyak sekian kali gerak majunya, lebih dari itu bukan dorongan; GESER: batas gerak menyamping (panjang telapak per detik); DIAM: detik tangan harus tenang sebelum telapak dianggap segel
// Besar telapak di layar setelah pemendekan akibat pergelangan miring dikembalikan memakai bentuk 3D-nya. Dipakai berdampingan dengan ukuran biasa:
// dorongan sungguhan membesarkan keduanya, sedangkan putaran tangan atau salah taksir hanya membesarkan salah satunya
const TELAPAK = [0, 1, 5, 9, 13, 17], sebar = f => { let t = 0; for (let a = 0; a < 3; a++) { let m = 0; for (const i of TELAPAK) m += f(i, a); m /= 6; for (const i of TELAPAK) t += (f(i, a) - m) ** 2; } return Math.sqrt(t); };
const besar3D = (L, W, A) => sebar((i, a) => a === 0 ? L[i].x * A : a === 1 ? L[i].y : 0) * Math.min(2.2, sebar((i, a) => W[i][a]) / Math.max(1e-6, sebar((i, a) => a < 2 ? W[i][a] : 0)));
// Titik tengah bidikan mengikuti tempat tangan berhenti sesudah diangkat, bukan tengah gambar kamera: tangan kanan yang diangkat wajar berada di kanan badan.
// RENDAH: telapak di bawah garis ini dianggap sedang diturunkan (batas masuk, batas keluar); NOL: titik tengah paling jauh sekian dari tepi gambar
const RENDAH = [0.86, 0.80], NOL = 0.25;
// Telapak terbuka = tangan untuk menoleh, bentuk segel = tangan untuk jurus; keduanya tidak pernah aktif bersamaan. LIHAT: geseran (satuan lebar layar) sebelum pandangan mulai berputar, untuk game tanpa `geser`
// TENANG: laju rata-rata (panjang telapak per detik) yang masih dianggap berhenti; tangan manusia tidak pernah benar-benar diam, jadi yang dibaca arah geraknya selama 0,3 detik, bukan getaran sesaat
const TENANG = 1.6, arus = J => { const n = J.length; if (n < 3 || J[n - 1][0] - J[0][0] < 0.09) return null; let t = 0, x = 0, y = 0; for (const j of J) { t += j[0] / n; x += j[1] / n; y += j[2] / n; } let a = 0, b = 0, c = 0; for (const j of J) { const d = j[0] - t; a += d * d; b += d * (j[1] - x); c += d * (j[2] - y); } return [b / a, c / a]; };
// Telapak kamera (game.geser), jarak dalam lebar gambar. RATA: getaran sekecil ini diabaikan supaya pandangan diam saat tangan diam; PUTARAN: radian per lebar gambar untuk gerak pelan (membidik) dan gerak cepat (menoleh jauh); JEDA: detik tangan boleh hilang sebentar
// SELA: tangan harus bergeser sejauh ini sebelum pandangan ikut; angka kedua selagi tangan satunya mengisi jurus. ANGKAT: laju naik turun (panjang telapak per detik) yang mulai, lalu pasti, dianggap mengangkat atau menurunkan tangan; tangan sungguhan 8,5 ke atas. TEPI: jarak dari tengah gambar tempat pandangan mulai berputar terus, dan tempat lajunya penuh. TIBA: laju naik turun di bawah ini berarti tangan sudah selesai diangkat
const RATA = 0.0024, PUTARAN = [2.7, 5.4], JEDA = 0.18, SELA = [0.012, 0.035], ANGKAT = [3, 6], TIBA = 2.5, TEPI = [0.38, 0.45]; export const menyeret = h => !!h.seret && (h.seret.jalan || !!h.seret.tepi);
export const LIHAT = 0.12, segelBentuk = s => !!s && s !== 'telapak' && s !== 'mekar';
// dua tangan berbentuk sama dan sama tinggi = satu segel sendiri. Pada dua jari, salah satu tangan sering terbaca rapat, jadi cukup satu yang jelas terbuka
const PASANGAN = [['mekar', ['telapak']], ['kembar', ['kepal']], ['kuil', ['dua', 'silang']]]; export const BERDUA = new Set(PASANGAN.map(p => p[0]));
const SKALA = 1.28, DALAM = 0.66, PINGGANG = 0.88, LEHER = 1.50, SANTAI = { kanan: titikPose(POSE.santai), kiri: titikPose(POSE.santai).map(p => [-p[0], p[1], p[2]]) };

export class Pemain {
  // alias: bentuk mentah -> segel permainan, mis. { bulan: 'jentik' }
  constructor(mesin, { gaya, warna, alias = {}, aktif = [], logo = null, geser = false }) {
    this.geser = geser; this.putaran = { x: 0, y: 0, laju: 0 };   // geser: satu telapak terbuka menggeser pandangan persis sebanyak tangannya bergeser. putaran = putaran pandangan yang belum dipakai (radian)
    this.sinar = gaya === 'ninja' ? 0.07 : 0.20;   // balutan putih mudah silau
    this.m = mesin; this.gaya = gaya; this.alias = alias; this.aktif = new Set(aktif); this.sumber = 'tikus'; this.t = 0; this.izinLepas = null; this.tunggu = { ganti: 0.11, baru: 0.06 }; this.cubitMudah = false; this.batasIsi = 0;   // izinLepas(tangan): game boleh menahan pelepasan; tunggu: detik sebelum segel baru diakui
    this.tikus = { x: 0.5, y: 0.45, tahan: null, hidup: true, lepas: false };
    this.logo = logo && new THREE.CanvasTexture(logo); if (this.logo) this.logo.anisotropy = 8;
    this.tangan = {}; for (const sisi of ['kanan', 'kiri']) {
      const model = new Tangan3D(gaya, warna, sisi, this.logo); mesin.scene.add(model.grup); const lampu = new THREE.PointLight('#fff', 0, 5, 1.8); mesin.scene.add(lampu);
      this.tangan[sisi] = { sisi, model, lampu, hadir: 0, ada: false, hilang: 9, px: sisi === 'kanan' ? 0.72 : 0.28, py: 1.2, ukuran: 0.2, segel: null, kandidat: null, tKand: 0, sejak: 0, lepas: false, tunda: 0, bidik: { x: 0.5, y: 0.42 }, ulur: 0, vUlur: 0, isi: 0, warna: new THREE.Color(warna.cahaya), pose: campurPose(POSE.santai, POSE.santai, 0), titik: titikPose(POSE.santai), riwayat: [], ujung: V(), telapak: V(), rot: { yaw: 0, pitch: 0, roll: 0 }, hasil: null, goyang: Math.random() * 9, angkat: 0, laju: 0, tenang: 9, jk: 0, dorongK: 0, lihat: false, dorong: 0, ujL: V(), gr: {} };
    }
    this._badan(gaya, warna);
  }
  setWarna(k, v) { for (const h of Object.values(this.tangan)) h.model.u[k].value.set(v); if (k === 'uKulit' && this.matKulit) this.matKulit.color.set(v); }
  tampilkan(v) { this.sembunyi = !v; }
  // babak baru: segel peragaan menu atau babak sebelumnya tidak boleh terbawa
  kosongkan() { this.tikus.tahan = null; for (const h of Object.values(this.tangan)) Object.assign(h, { segel: null, segelLepas: null, kandidat: null, tKand: 0, nKand: 0, sejak: 0, isi: 0, lepas: false, tumbuh: 1, acuan: 0, riwayat: [], hasil: null, tenang: 0, datang: true, tDatang: 0, tTenang: 0, lihat: false, jk: 0, dorongK: 0, seret: null, tSeret: 0, nSeret: 0, tTepi: 0, tGeser: -9, arahGeser: 0, habis: false }); }

  // ------------------------------------------------------------------ masukan
  segelDari(m) { const s = this.alias[m] || m; return this.aktif.has(s) ? s : null; }

  dariKamera(daftar, dt) {
    const ada = { kanan: null, kiri: null }; for (const d of daftar) ada[d.sisi] = d; const { kanan: ka, kiri: ki } = this.tangan, pasang = ka.ada && ki.ada && PASANGAN.find(([s, b]) => this.aktif.has(s) && b.includes(ka.mentah) && b.includes(ki.mentah) && (ka.mentah === b[0] || ki.mentah === b[0]) && Math.abs(ka.py - ki.py) < (ka.segel === s ? 0.40 : 0.28) && !(s === 'mekar' && (ka.dorongK + ki.dorongK || menyeret(ka) || menyeret(ki))));
    for (const sisi of ['kanan', 'kiri']) {
      const h = this.tangan[sisi], d = ada[sisi]; h.lepas = false; h.tunda = Math.max(0, h.tunda - dt); const boleh = () => h.segel && h.tunda <= 0 && (!this.izinLepas || this.izinLepas(h));
      if (!d) { h.lihat = false; h.dorongK = 0; if (h.seret && h.hilang > JEDA) this._lepasSeret(h); h.hilang += dt; h.ada = h.hilang < 0.35; if (h.hilang > 0.12 && h.sejak > 0.3 && h.tumbuh > 1.10 && boleh()) this._lepas(h); if (h.hilang > 0.45) { h.segel = null; h.kandidat = null; h.hasil = null; h.riwayat = []; h.bidik.x = pegas(h.pg ||= {}, 'bx', h.bidik.x, 0.5, 5, dt); h.bidik.y = pegas(h.pg, 'by', h.bidik.y, 0.45, 5, dt); } continue; }
      const L = d.lm, A = d.aspek, baru = d.no !== h.noLalu; h.noLalu = d.no; const kembali = h.hilang > 0.45 || !h.gerak, lamaHilang = h.gerak ? h.hilang : 9; h.hilang = 0; h.ada = true;
      const jr = (a, b) => Math.hypot((L[a].x - L[b].x) * A, L[a].y - L[b].y), uk = Math.max(jr(0, 9), jr(5, 17) * 1.62, jr(0, 5)), uB = besar3D(L, d.dunia, A), cx = (L[0].x + L[5].x + L[9].x + L[13].x + L[17].x) / 5, cy = (L[0].y + L[5].y + L[9].y + L[13].y + L[17].y) / 5;
      if (kembali && !(lamaHilang < 1.2 && !h.datang && Math.hypot(cx - h.px, cy - h.py) < 0.10)) { h.datang = true; h.tDatang = 0; h.tTenang = 0; }
      if (kembali) { h.riwayat = []; h.gerak = { t: this.t, x: cx, y: cy, vx: 0, vy: 0, sela: 0.07 }; h.px = cx; h.py = cy; h.ukuran = uk; h.laju = 0; h.bergeser = false; h.tenang = 0; h.pg = {}; } const g = h.gerak, pg = h.pg;
      if (baru && !kembali) { const jd = jepit(this.t - g.t, 0.016, 0.35); g.sela += (jd - g.sela) * 0.25; g.vx += ((cx - g.x) / jd - g.vx) * 0.6; g.vy += ((cy - g.y) / jd - g.vy) * 0.6; g.x = cx; g.y = cy; g.t = this.t; }
      // hasil kamera datang 5-20 kali per detik: letak diteruskan searah geraknya, lalu diikuti pegas teredam supaya mengalir di antara dua hasil
      const maju = Math.min(this.t - g.t, g.sela) * 0.55, w = 2 / jepit(g.sela * 0.75, 0.045, 0.12); h.px = pegas(pg, 'px', h.px, cx + g.vx * maju, w, dt); h.py = pegas(pg, 'py', h.py, cy + g.vy * maju, w, dt); h.ukuran = pegas(pg, 'uk', h.ukuran, uk, w * 0.8, dt);
      if (!h.halus || h.hadir < 0.05 || h.halus.length !== 21) { h.halus = d.dunia.map(p => [...p]); h.vHalus = d.dunia.map(() => [0, 0, 0]); } else h.halus.forEach((p, i) => { for (let a = 0; a < 3; a++) p[a] = pegas(h.vHalus[i], a, p[a], d.dunia[i][a], w, dt); }); h.titik = h.halus;
      const k = h.hasil = kenali(d.dunia, h.hasil, L, A, this.cubitMudah), s = pasang && pasang[1].includes(k.segel) ? pasang[0] : this.segelDari(k.segel); h.mentah = k.segel;
      // arah tangan: letak telapak + kemiringan jari, diukur dari titik tengah tangan itu sendiri
      const gx = (L[9].x - L[0].x) * A / uk, gy = (L[9].y - L[0].y) / uk, r = cx + g.vx * maju + gx * 0.11, J = h.jejak ||= []; if (kembali) J.length = 0; if (baru) { J.push([this.t, cx, cy]); while (J.length > 3 && this.t - J[0][0] > 0.30) J.shift(); h.arus = arus(J); }
      const [lx, ly] = h.arus || [9, 9], cepatT = Math.hypot(lx * A, ly) / uk; h.tegak = Math.abs(ly) > (h.dorongK ? 0.8 : 0.5) && Math.abs(ly) > Math.abs(lx * A) * 0.9; h.rh = kembali || h.rh === undefined ? cx + gx * 0.11 : pegas(pg, 'rh', h.rh, cx + gx * 0.11, 16 + 64 * jepit((Math.abs(cx + gx * 0.11 - h.rh) - 0.008) / 0.035, 0, 1), dt);   // getaran kecil diratakan, gerakan sungguhan langsung diikuti
      const rendah = cy > (h.rendah ? RENDAH[1] : RENDAH[0]); if (rendah !== !!h.rendah) { h.rendah = rendah; h.datang = true; h.tDatang = 0; h.tTenang = 0; }   // tangan diturunkan atau diangkat lagi tanpa keluar dari gambar
      if (h.datang) { h.tDatang += dt; h.tTenang = cepatT < TENANG && h.tDatang > 0.12 ? h.tTenang + dt : 0; h.nol = this.geser ? jepit(r, 0.14, 0.86) : jepit(r, NOL, 1 - NOL); h.nolV = jepit(h.py, 0.42, 0.74); if (rendah ? h.segel && (h.tTenang > 0.5 || h.tDatang > 1.2) : h.tTenang > 0.08 || h.tDatang > 0.7) h.datang = false; }   // selama tangan datang bidikan menunggu di tengah
      const kanan = r > h.nol, lega = jepit(0.46 / (kanan ? 0.95 - h.nol : h.nol - 0.05), 1.55, 2.4); h.bidikMau = h.datang ? { x: 0.5, y: 0.45 } : { x: jepit(0.5 + (r - h.nol) * lega, 0.02, 0.98), y: jepit(this.geser ? 0.45 + (cy + g.vy * maju - h.nolV) * 1.45 : 0.40 + (cy + g.vy * maju - 0.56) * 1.45 + (gy + 0.95) * 0.20, 0.03, 0.93) };
      if (this.geser && this._seret(h, h === ka ? ki : ka, k, s, pasang?.[0] === 'mekar', cx, cy, r, A, uk, dt, baru)) continue;
      // game tanpa `geser`: menoleh punya titik tengah sendiri, dipasang setiap kali telapak terbuka berhenti sebentar (sesudah diangkat, atau sesudah melepas jurus)
      if (this.geser || h.datang || segelBentuk(h.segel)) { h.lihat = false; h.tLihat = h.tBuka = 0; } else if (!h.lihat) { h.tBuka = (h.tBuka || 0) + dt; h.tLihat = cepatT < TENANG ? (h.tLihat || 0) + dt : 0; h.nolK = jepit(h.rh, 0.17, 0.83); h.nolY = h.py; if ((h.tLihat > 0.06 || h.tBuka > 0.6) && Math.abs(h.rh - h.nolK) < 0.03) h.lihat = true; }
      h.jk = h.lihat ? (h.rh - h.nolK) * jepit(0.40 / (h.rh > h.nolK ? 0.95 - h.nolK : h.nolK - 0.05), 1.55, 2.4) : 0; const batasK = h.segel === 'telapak' && h.isi >= 0.5 ? 0.25 : LIHAT; h.lebihK = Math.max(0, Math.abs(h.jk) - batasK); if (!h.lebihK) { h.nolY = h.py; if (h.lihat && h.tenang > 0.5) h.nolK += (jepit(h.rh, 0.17, 0.83) - h.nolK) * (1 - Math.exp(-dt * 2)); }
      h.dorongK = h.lebihK && !h.tegak && Math.abs(h.py - h.nolY) < Math.abs(h.rh - h.nolK) * A * 1.2 ? Math.sign(h.jk) : 0;   // tangan yang lebih banyak naik atau turun bukan sedang menoleh
      const wb = h.segel ? 15 : 22; h.bidik.x = pegas(pg, 'bx', h.bidik.x, h.bidikMau.x, wb, dt); h.bidik.y = pegas(pg, 'by', h.bidik.y, h.bidikMau.y, wb, dt);
      // gerak sebenarnya dalam satuan panjang telapak: menyamping = letak / ukuran, maju = kebalikan ukuran. Dorongan ke kamera tidak terbaca sebagai geser, dan ayunan tidak terbaca sebagai dorongan
      if (baru) {
        const X = (cx - 0.5) * A / uk, Y = (cy - 0.5) / uk, R = h.riwayat; R.push([this.t, uk, X, Y, uB]); while (R.length > 2 && this.t - R[0][0] > 0.32) R.shift();
        let q = R[0]; for (const r of R) if (this.t - r[0] >= 0.11) q = r; const jq = Math.max(0.03, this.t - q[0]); h.laju = q === R[R.length - 1] ? 0 : Math.hypot(X - q[2], Y - q[3]) / jq; h.bergeser = h.laju > jepit(1.15 * (1 / q[1] - 1 / uk) / jq * SERONG, h.bergeser ? GESER * 0.72 : GESER, 4); if (h.bergeser) { h.tenang = 0; h.acuan = uk; h.acuB = uB; h.riwayat = [R[R.length - 1]]; }
      }
      if (h.dorongK) h.tenang = 0; else if (!h.bergeser) h.tenang += dt; const geser = h.tenang < 0.12;
      const susul = (a, b, t) => a + (b - a) * (1 - Math.exp(-dt / t)); if (!h.segel || h.sejak < 0.18 || !h.acuan) { h.acuan = uk; h.acuB = uB; } else { h.acuan = susul(h.acuan, uk, uk < h.acuan ? 0.5 : 1.7); h.acuB = susul(h.acuB, uB, uB < h.acuB ? 0.5 : 1.7); }
      let tumbuh = 1; if (!geser && h.riwayat.length > 1) {
        let cepat = 0, r0 = null; for (const r of h.riwayat) { const c = Math.min(uk / r[1], uB / r[4]); if (c > cepat) { cepat = c; r0 = r; } } const dekat = 1.15 * (cepat - 1) / uk, samping = Math.hypot((cx - 0.5) * A / uk - r0[2], (cy - 0.5) / uk - r0[3]);
        if (samping < dekat * SERONG) tumbuh = Math.max(cepat, cepat > 1.035 ? Math.min(uk / h.acuan, uB / h.acuB) : 1); else if (samping > 0.16) { h.acuan = susul(h.acuan, uk, 0.12); h.acuB = susul(h.acuB, uB, 0.12); }
      } h.tumbuh = tumbuh;
      if (s === h.kandidat) { h.tKand += dt; if (baru) h.nKand++; } else { h.kandidat = s; h.tKand = 0; h.nKand = 1; }
      if (h.segel) h.sejak += dt; if (this.geser) { const lj = Math.hypot(g.vx * A, g.vy) / uk, lalu = this.t - (h.tGeser ?? -9);   // mengepal sambil mengembalikan tangan sesudah menggeser bukan awal sebuah jurus
        if (h.segel && h.segel !== 'dua' && h.sejak < 0.6 && lalu < 1.2 && lj > 2 && g.vx * h.arahGeser < 0 && Math.abs(g.vx) * A > Math.abs(g.vy)) { h.segel = null; h.tKand = 0; h.nKand = 1; } else if (s !== h.segel && lalu < 1.2 && lj > TENANG) { h.tKand = 0; h.nKand = 1; } }
      if (h.sejak > 0.18 && !geser && boleh()) {               // tangan yang sedang bergeser tidak pernah melepas jurus
        const terbuka = k.segel === 'telapak' || (h.segel === 'jentik' && (k.segel === 'telunjuk' || k.segel === 'tiga' || k.segel === 'dua'));
        if (h.tumbuh > 1.16 || (h.segel !== 'telapak' && h.segel !== 'mekar' && terbuka && h.tKand > (h.segel === 'tiga' ? 0.18 : 0.06) && h.nKand > 1)) { this._lepas(h); continue; }
      }
      const diam = DIAM[s], sabar = this.betah?.(h) || (!s ? !this.geser || k.segel !== 'telapak' || h.segel === 'mekar' ? 0.30 : h.isi >= 0.45 ? 0.8 : h.isi < 0.2 && h.segel !== 'tiga' ? 0.08 : 0.30 : h.dorongK && !diam ? 0.28 : diam || (h.segel ? this.tunggu.ganti : s === 'jentik' ? Math.max(0.10, this.tunggu.baru) : this.tunggu.baru));
      if (s !== h.segel && h.nKand > 1 && h.tunda <= 0) { if (h.tKand > sabar && (!diam || h.tenang > sabar)) { h.segel = s; h.sejak = 0; h.riwayat = h.riwayat.slice(-1); } else if (diam && h.segel && h.tKand > 0.24) h.segel = null; }   // telapak terbuka = tangan biasa sampai ia diam
      if (h.segel === 'telapak' && geser && h.isi < 0.5) { h.segel = null; h.tKand = 0; }
    }
    if ((ka.segel === 'mekar' || ki.segel === 'mekar') && ka.dorongK + ki.dorongK) for (const h of [ka, ki]) if (h.segel === 'mekar') { h.segel = null; h.kandidat = null; h.tKand = 0; }   // satu telapak digeser = menoleh, bukan jurus dua telapak
  }
  // Telapak terbuka = tangan kamera: pandangan ikut tangan seperti menggeser layar sentuh, tangan berhenti pandangan berhenti. Telapak tidak pernah menjadi jurus, dan bentuk tangan lain tidak pernah memutar pandangan.
  // Yang bukan geseran tidak dihitung: tangan yang baru datang, gerak naik turun yang cepat (tangan diangkat atau diturunkan), dan gerak kecil di bawah SELA. Bila tangan digeser sampai tepi gambar dan ditahan di sana, pandangan terus berputar, jadi menoleh jauh tidak perlu mengulang geseran.
  // l = tangan satunya, dua = kedua telapak terbuka sama tinggi (Falling Blossom). Hasil: true bila tangan ini sedang menjadi tangan kamera
  _seret(h, l, k, s, dua, cx, cy, r, A, uk, dt, baru) {
    const g = h.gerak, laju = Math.hypot(g.vx * A, g.vy) / uk, segel = h.segel && h.segel !== 'mekar'; dua ||= h.segel === 'mekar'; let S = h.seret; if (S && (h.datang || segel)) { this._lepasSeret(h); S = null; }
    if (!S) {
      if (h.habis) { h.tHabis += dt; h.tTng = laju < TENANG ? h.tTng + dt : 0; if (h.tTng > 0.08 || h.tHabis > 0.9) h.habis = false; }   // sesudah melepas jurus, tangan harus tenang dulu
      const J = h.jejak, n = J.length, naik = n < 3 ? 9 : Math.max(Math.abs(g.vy), Math.abs(J[n - 1][2] - J[n - 2][2]) / Math.max(0.016, J[n - 1][0] - J[n - 2][0])) / uk;   // telapak yang baru diangkat langsung siap begitu ia tidak lagi naik, tanpa menunggu tangannya diam
      if (k.segel !== 'telapak' || h.rendah || (h.datang && naik > TIBA) || h.habis || segel || h.tunda > 0) { h.tSeret = h.nSeret = 0; return false; } if (!h.nSeret) { h.sx = cx; h.sy = cy; } h.tSeret += dt; if (baru) h.nSeret++; if (h.nSeret < 2 || h.tSeret < 0.04) return false; h.datang = false;
      S = h.seret = { x: h.sx, y: h.sy, jx: h.sx, jy: h.sy, rx: J[n - 2][1], ry: J[n - 2][2], t: J[n - 2][0], dx: 0, jalan: false, tDiam: 0, tepi: 0, dalam: 0, sisi: 0, dasar: 0, puncak: 0, perlu: 0.07, log: [], arah: 0, salah: 0, ganti: null, tGanti: 0, nGanti: 0, vx: 0, vy: 0 };
    }
    if (k.segel !== 'telapak') {   // salah baca sebentar tidak memutus geseran; segel sungguhan langsung mulai diisi
      S.salah += dt; if (s !== S.ganti) { S.ganti = s; S.tGanti = S.nGanti = 0; } S.tGanti += dt; if (baru) S.nGanti++; S.vx = S.vy = 0; if (s ? S.nGanti > 1 && S.tGanti > (!S.jalan ? 0.05 : laju > 2 ? 0.25 : 0.12) : S.salah > (S.tepi ? 0.5 : 0.3)) { this._lepasSeret(h); Object.assign(h, { kandidat: S.ganti, tKand: S.tGanti, nKand: S.nGanti }); return false; }
    } else if (S.salah > 0.1 && (cx - S.x) * S.arah < -0.015 && (S.x = S.jx = cx, S.y = S.jy = cy, S.jalan = false), S.salah = 0, S.ganti = null, baru) {   // tangan yang sempat menutup dan sudah dibawa balik mulai dari tempatnya yang baru
      const jd = jepit(this.t - S.t, 0.016, 0.4), tegak = (x, y) => halus(0.42, 0.60, y / (x + y + 1e-6)) * halus(ANGKAT[0], ANGKAT[1], y), vx = Math.abs(g.vx) * A / uk, vy = Math.abs(g.vy) / uk, angkat = Math.max(tegak(Math.abs(cx - S.rx) * A / uk / jd, Math.abs(cy - S.ry) / uk / jd), tegak(vx, vy)), miring = vy / (vx + vy + 1e-6), catat = [this.t, 0, 0, vx + vy, g.vy / uk > 0.6 && miring > 0.42]; S.log.push(catat); while (this.t - S.log[0][0] > 1.6) S.log.shift(); S.t = this.t; S.rx = cx; S.ry = cy; S.dx = cx - S.jx;
      if (angkat > 0.5) { S.jalan = false; S.tDiam = 0; this._urung(S); }
      else if (!S.jalan) {   // jangkar mengikuti tangan pelan-pelan, jadi hanyut yang lambat tidak pernah terbaca sebagai geseran
        const dx = S.dx, dy = (cy - S.jy) / A, j = Math.hypot(dx, dy), sela = l.segel && l.isi > 0.03 ? SELA[1] : SELA[0];
        if (dua ? Math.abs(dx) > 0.05 && Math.abs(dx) > 1.6 * Math.abs(dy) && l.seret && Math.abs(l.seret.dx) < 0.02 : j > sela) { S.jalan = true; S.tDiam = 0; S.x = S.jx + dx * sela / j; S.y = S.jy + dy * A * sela / j; if (dua) for (const o of [h, l]) if (o.segel === 'mekar') Object.assign(o, { segel: null, kandidat: null, tKand: 0 }); }   // dua telapak: hanya satu yang bergeser = menoleh
        else { const f = 1 - Math.exp(-jd / 0.6); S.jx += dx * f; S.jy += (cy - S.jy) * f; }
      }
      if (S.jalan) {
        const ikut = (a, b, r) => Math.abs(b - a) > r ? b - Math.sign(b - a) * r : a, x = ikut(S.x, cx, RATA), y = ikut(S.y, cy, RATA * A), v = Math.hypot(g.vx, g.vy / A), kuat = (PUTARAN[0] + (PUTARAN[1] - PUTARAN[0]) * halus(0.25, 1.35, v)) * (1 - angkat), dx = (x - S.x) * kuat * halus(0.15, 0.40, 1 - miring), dy = (y - S.y) / A * kuat * halus(0.30, 0.55, miring), sela = h.gerak.sela;   // geseran ke samping melengkung mengikuti siku: lengkungnya tidak ikut mendongak. Geseran ke atas tidak ikut menoleh
        S.x = x; S.y = y; S.vx += (dx / sela - S.vx) * 0.6; S.vy += (dy / sela - S.vy) * 0.6; this.putaran.x += dx; this.putaran.y += dy; this.putaran.laju = 2 / jepit(sela * 0.9, 0.048, 0.11);
        catat[1] = dx; catat[2] = dy; if (Math.abs(dx) > 0.004) h.arahGeser = S.arah = Math.sign(dx);
        S.tDiam = v < 0.03 ? S.tDiam + jd : 0; if (S.tDiam > 0.35) S.jalan = false;
      } else S.vx = S.vy = 0;
      if (angkat > 0.5 || !S.jalan && S.tDiam) { S.x = S.jx = cx; S.y = S.jy = cy; S.tDiam = 0; }
      // tepi gambar: hanya bila tangan memang digeser ke sana, dan berhenti begitu ditarik sedikit
      const sisi = cx > 0.5 ? 1 : -1, u = Math.abs(cx - 0.5); if (sisi !== S.sisi) { S.sisi = sisi; S.dasar = S.puncak = u; } S.dasar = Math.min(S.dasar, u); S.puncak = Math.max(S.puncak, u); if (u < S.puncak - 0.012) { S.dasar = S.puncak = u; S.perlu = 0.05; } S.dalam = jepit((u - TEPI[0]) / (TEPI[1] - TEPI[0]), 0, 1); S.tepi = S.dalam > 0 && u - S.dasar >= S.perlu && angkat < 0.3 ? sisi : 0;
    }
    h.tTepi = S.tepi ? (h.tTepi || 0) + dt : 0; if (dua && !menyeret(h)) return false;
    if (menyeret(h)) { h.nol = jepit(r, 0.14, 0.86); h.nolV = jepit(h.py, 0.42, 0.74); h.bidikMau = { x: 0.5, y: 0.45 }; h.tGeser = this.t; }   // sesudah menggeser, bidikan mulai dari tengah pandangan, di mana pun tangannya berhenti
    Object.assign(h, { segel: null, kandidat: null, tKand: 0, nKand: 0, sejak: 0, tumbuh: 1, acuan: 0, riwayat: [], bergeser: false, tenang: menyeret(h) ? 0 : h.tenang + dt }); const w = menyeret(h) ? 15 : 22; h.bidik.x = pegas(h.pg, 'bx', h.bidik.x, h.bidikMau.x, w, dt); h.bidik.y = pegas(h.pg, 'by', h.bidik.y, h.bidikMau.y, w, dt); return true;
  }
  _lepasSeret(h) { const g = h.gerak; if (h.rendah || g.vy / Math.max(0.02, h.ukuran) > 1.5 && (g.vy > Math.abs(g.vx) * 2 || g.y + g.vy * 0.25 > 0.92)) this._urung(h.seret); h.seret = null; h.tSeret = h.nSeret = h.tTepi = 0; }
  // Tangan yang diturunkan sering lebih dulu bergerak ke samping. Begitu ternyata turun (atau diangkat cepat), putaran sejak awal gerakan itu dibatalkan: mundur sepanjang gerak turunnya, lalu terus sampai saat tangan paling lambat, dan tidak pernah melewati saat tangan diam. Gerak menyamping yang panjang (di atas 24 derajat) adalah geseran sungguhan, jadi tidak ikut dibatalkan
  _urung(S) {
    let lo = 99, gerak = false, x = 0, y = 0, sx = 0, sy = 0; for (const [t, dx, dy, laju, turun] of S.log.reverse()) { if (laju < 0.5 ? gerak || this.t - t > 0.25 : !turun && laju > lo * 1.15 + 0.4) break; gerak ||= laju >= 0.5; lo = Math.min(lo, laju); if (turun) { x += dx; y += dy; } else { sx += dx; sy += dy; } }
    if (Math.abs(sx) < 0.42) { x += sx; y += sy; } this.putaran.x -= x; this.putaran.y -= y; S.log = [];
  }
  _lepas(h) { h.lepas = true; h.habis = true; h.tHabis = h.tTng = 0; h.lihat = false; h.tLihat = h.tBuka = 0; h.jk = h.dorongK = 0; h.segelLepas = h.segel; h.tunda = 0.45; h.riwayat = []; h.vUlur = 7; h.tumbuh = 1; h.segel = null; h.sejak = 0; h.kandidat = null; h.tKand = 0; }

  // tetikus / sentuh / papan ketik: tangan kanan memainkan pose, tangan kiri menemani
  dariTikus(dt) {
    const K = this.tikus, h = this.tangan.kanan, k = this.tangan.kiri; h.lepas = k.lepas = false; h.tunda = Math.max(0, h.tunda - dt); h.ada = true; k.ada = true; h.tenang = k.tenang = 9; h.gerak = k.gerak = null; h.seret = k.seret = null; h.lihat = k.lihat = false; h.dorongK = k.dorongK = 0; h.hilang = k.hilang = 0;
    if (K.tahan && h.segel !== K.tahan && h.tunda <= 0) { h.segel = K.tahan; h.sejak = 0; } else if (K.tahan && h.segel) h.sejak += dt;
    if (!K.tahan && h.segel) { if (h.sejak > 0.08) this._lepas(h); else h.segel = null; h.tunda = 0.28; }
    const mau = h.segel ? POSE[h.segel] : h.ulur > 0.35 ? (this.gaya === 'ninja' || h.segelLepas === 'kepal' || h.segelLepas === 'telepon' ? POSE.telapak : POSE[h.segelLepas] || POSE.telapak) : POSE.santai; const lunak = (o, ke, r) => { const f = 1 - Math.exp(-dt * r); o.pose1 = campurPose(o.pose1 || o.pose, ke, f); o.pose = campurPose(o.pose, o.pose1, f); }; lunak(h, mau, 28); const berdua = BERDUA.has(h.segel) || h.ulur > 0.35 && BERDUA.has(h.segelLepas); if (berdua) k.segelLepas = h.segel || h.segelLepas; lunak(k, this.poseKiri ? POSE[this.poseKiri] : berdua ? POSE[h.segel || h.segelLepas] : h.segel === 'silang' ? POSE.kepal : POSE.santai, 16);   // dua tahap: berangsur di awal dan di akhir
    const t = this.t, tel = h.segel ? 1 : 0; h.rot.yaw += ((-0.10 - (K.x - 0.5) * 0.5 + (h.segel === 'jentik' || h.segel === 'bulan' ? 0.55 : (h.segel === 'kepal' || h.segel === 'kembar') && this.gaya === 'kosmik' ? 0.28 : 0)) - h.rot.yaw) * (1 - Math.exp(-dt * 10)); h.rot.pitch += ((-0.12 - (0.45 - K.y) * 0.3) - h.rot.pitch) * (1 - Math.exp(-dt * 10)); h.rot.roll += ((-(K.x - 0.5) * 0.5 + 0.06 * (1 - tel)) - h.rot.roll) * (1 - Math.exp(-dt * 10));
    h.titik = putar(titikPose(h.pose), h.rot.yaw + Math.sin(t * 1.1) * 0.03, h.rot.pitch + Math.sin(t * 1.7) * 0.02, h.rot.roll); k.titik = putar(titikPose(k.pose).map(p => [-p[0], p[1], p[2]]), 0.25 + Math.sin(t * 0.9 + 2) * 0.03, -0.15, 0.14 + Math.sin(t * 1.3 + 1) * 0.02);
    const pg = h.pt ||= {}, pk = k.pt ||= {}, buka2 = berdua, tx = 0.64 + (K.x - 0.5) * (buka2 ? 0.18 : 0.42) - tel * 0.05 + (buka2 ? 0.13 : 0), ty = 0.70 + (K.y - 0.5) * 0.22 - tel * 0.06; h.px = pegas(pg, 'x', h.px, tx, 20, dt); h.py = pegas(pg, 'y', h.py, ty, 20, dt); k.px = pegas(pk, 'x', k.px, (buka2 ? 0.28 : this.poseKiri ? 0.36 : 0.24) + (K.x - 0.5) * 0.06, 16, dt); k.py = pegas(pk, 'y', k.py, this.poseKiri || buka2 ? 0.68 : 0.82, 16, dt); h.ukuran = k.ukuran = 0.24; h.bidik.x += (K.x - h.bidik.x) * (1 - Math.exp(-dt * 30)); h.bidik.y += (K.y - h.bidik.y) * (1 - Math.exp(-dt * 30));
  }

  // ------------------------------------------------------------------ menempatkan tangan & badan
  langkah(dt, dtN) {
    this.t += dtN; const cam = this.m.kamera, c = this.m._campur, a = cam.aspect, tf = Math.tan(cam.fov * Math.PI / 360); this._gerakBadan(dtN, c);   // badan lebih dulu: tangan dan lengan orang ketiga menempel padanya
    for (const h of Object.values(this.tangan)) {
      const g = h.model.grup, arahX = h.sisi === 'kanan' ? 1 : -1; h.hadir = pegas(h.gr, 'hadir', h.hadir, h.ada && !this.sembunyi && !(this.sembunyiKiri && h.sisi === 'kiri') ? 1 : 0, 17, dtN); g.visible = c > 0.35 ? !this.sembunyi : h.hadir > 0.02; h.vUlur += (-h.ulur * 95 - h.vUlur * 13) * dtN; h.ulur += h.vUlur * dtN; h.dorong += (h.ulur - h.dorong) * (1 - Math.exp(-dtN * 24)); const U = jepit(h.dorong, -0.15, 1);
      // orang ketiga: tangan yang tidak terlihat kamera turun santai ke samping badan, bukan hilang
      const terlihat = h.ada && !this.sembunyi && !(this.sembunyiKiri && h.sisi === 'kiri'); h.angkat += ((terlihat ? 1 : 0) - h.angkat) * (1 - Math.exp(-dtN * (terlihat ? 11 : 5))); const ak = halus(0, 1, h.angkat), turun = c * (1 - ak);
      h.model.atur(turun > 0.01 ? h.titik.map((p, i) => p.map((v, k) => v + (SANTAI[h.sisi][i][k] - v) * turun)) : h.titik); const S = h.model.sendi, u = h.model.u; u.uWaktu.value = this.t; u.uDaya.value += (h.isi - u.uDaya.value) * (1 - Math.exp(-dtN * 12)); u.uKilap.value = Math.max(0, u.uKilap.value - dtN * 3); u.uCahaya.value.lerp(h.warna, 1 - Math.exp(-dtN * 10));
      // sudut pandang pertama: menempel pada kamera, digeser ke bawah supaya bidikan tidak tertutup
      const D = DALAM * (this.sumber === 'kamera' ? jepit(Math.pow(h.ukuran / 0.27, 0.55), 0.78, 1.28) : 1) + U * 0.30, sempit = jepit(a / 1.35, 0.55, 1), sx = 0.5 + (h.px - 0.5) * 0.98, sy = 0.30 + h.py * 0.60 + (1 - h.hadir) * 0.55, gt = h.isi > 0.85 ? (h.isi - 0.85) * 0.022 : 0;
      const depan = _a.set((sx * 2 - 1) * tf * a * D + Math.sin(this.t * 47) * gt, (1 - sy * 2) * tf * D + Math.sin(this.t * 1.4 + h.goyang) * 0.004 + Math.sin(this.t * 53) * gt, -D); const q1 = _q1.copy(cam.quaternion), miring = _q2.setFromEuler(_e.set(-U * 0.85, -arahX * U * 0.10, 0)); depan.applyQuaternion(cam.quaternion).add(cam.position); q1.multiply(miring);
      // sudut pandang kedua: di depan dada pendekar
      const B = this.badan, dada = _b.set(arahX * (arahX > 0 ? 0.43 : 0.40) + (h.px - 0.5 - arahX * 0.16) * 0.95, 1.50 - (h.py - 0.55) * 0.80, -0.42 - U * 0.30), q3 = _q3.copy(miring);
      if (ak < 0.999) { const G = GANTUNG[h.sisi], ay = Math.sin(this.t * 1.15 + arahX) * 0.012; dada.lerp(_c.set(arahX * 0.315, 0.800, -0.035 + ay), 1 - ak); dada.z -= Math.sin(ak * Math.PI) * 0.14; dada.x += arahX * Math.sin(ak * Math.PI) * 0.05; if (ak < 0.5) q3.copy(G.turun).slerp(G.depan, ak * 2); else q3.copy(G.depan).slerp(miring, ak * 2 - 1); }
      dada.applyMatrix4(B.matrixWorld); q3.premultiply(B.quaternion);
      const sk = SKALA * sempit * (1 + (0.98 + 0.26 * ak - 1) * c) * (1 + (1 / sempit - 1) * c); g.scale.setScalar(sk); g.quaternion.copy(q1).slerp(q3, c); g.position.copy(depan).lerp(dada, c); const pus = _c.addVectors(S[0], S[9]).multiplyScalar(0.5 * sk).applyQuaternion(g.quaternion); g.position.sub(pus); g.updateMatrixWorld(true);
      h.telapak.addVectors(S[0], S[9]).add(S[5]).add(S[17]).multiplyScalar(0.25); h.telapak.z -= 0.05; g.localToWorld(h.telapak);
      const s = h.segel || h.segelLepas; if (s === 'telunjuk') h.ujung.copy(S[8]).y += 0.028; else if (s === 'dua' || s === 'kuil') h.ujung.addVectors(S[8], S[12]).multiplyScalar(0.5).y += 0.030; else if (s === 'silang') h.ujung.addVectors(S[8], S[12]).multiplyScalar(0.5).y += 0.03; else if (s === 'jentik') { h.ujung.addVectors(S[4], S[8]).multiplyScalar(0.5); h.ujung.y += 0.035; h.ujung.z -= 0.03; } else if ((s === 'kepal' || s === 'kembar') && this.gaya === 'kosmik') { h.ujung.addVectors(S[6], S[10]).add(S[14]).multiplyScalar(1 / 3); h.ujung.y += 0.075; h.ujung.z -= 0.015; } else { h.ujung.addVectors(S[0], S[9]).multiplyScalar(0.5); h.ujung.z -= 0.09; h.ujung.y += 0.05; } h.ujL.lerp(h.ujung, h.hadir < 0.05 ? 1 : 1 - Math.exp(-dtN * 18)); g.localToWorld(h.ujung.copy(h.ujL));
      h.lampu.position.copy(h.ujung).addScaledVector(_c.set(0, 0, 1).applyQuaternion(cam.quaternion), 0.12); h.lampu.color.copy(h.warna); h.lampu.intensity = h.isi * this.sinar * (0.85 + 0.15 * Math.sin(this.t * 31)) * h.hadir;
      this._lengan(h, c, ak, sk);
    }
  }

  // ------------------------------------------------------------------ badan
  _badan(gaya, W) {
    const B = this.badan = new THREE.Group(); this.m.scene.add(B); const kain = new THREE.MeshStandardMaterial({ color: W.jubah || W.lengan, roughness: 0.92, side: THREE.DoubleSide }), kain2 = new THREE.MeshStandardMaterial({ color: W.kain2 || W.kain, roughness: 0.9, side: THREE.DoubleSide }), emas = new THREE.MeshStandardMaterial({ color: W.tepi, roughness: 0.4, metalness: gaya === 'kosmik' ? 0.7 : 0.1 }), rambut = new THREE.MeshStandardMaterial({ color: W.rambut || '#1a1d22', roughness: 0.72, flatShading: true }); this.matKulit = new THREE.MeshStandardMaterial({ color: W.kulit, roughness: 0.65 });
    this.uB = { uW: { value: 0 }, uG: { value: 0 } }; const lambai = (m, atas, kuat) => { m.onBeforeCompile = s => { Object.assign(s.uniforms, this.uB); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uW, uG;').replace('#include <begin_vertex>', `#include <begin_vertex>\nfloat lk = max(0., ${atas.toFixed(2)} - position.y); transformed.z += (sin(uW * 2.3 + position.x * 5. + position.y * 3.) * .10 + .16 + uG * .5) * lk * ${kuat.toFixed(2)}; transformed.x += sin(uW * 1.7 + position.y * 4.) * .06 * lk * ${kuat.toFixed(2)};`); }; m.customProgramCacheKey = () => 'lambai' + atas + kuat; return m; };
    const bagian = (induk, y) => { const g = new THREE.Group(); g.userData.y = y; g.position.y = y - (induk.userData.y || 0); induk.add(g); return g; }, atas = this.atas = bagian(B, PINGGANG), kep = this.kepalaG = bagian(atas, LEHER), kaki = this.kaki = bagian(B, 0); let wadah = atas;
    const T = (g, m, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(g, m); o.position.set(x, y - wadah.userData.y, z); o.castShadow = true; wadah.add(o); return o; }, L = (p, n = 20) => new THREE.LatheGeometry(p.map(q => new THREE.Vector2(...q)), n);
    const tubuh = L([[0.0, 0.84], [0.165, 0.86], [0.158, 1.0], [0.185, 1.16], [0.215, 1.32], [0.20, 1.42], [0.11, 1.49], [0.065, 1.52]]); tubuh.scale(1, 1, 0.72); if (gaya !== 'kosmik') T(tubuh, kain);
    wadah = kep; T(new THREE.CylinderGeometry(0.052, 0.06, 0.12, 12), this.matKulit, 0, 1.54, 0); const kepala = new THREE.SphereGeometry(0.108, 20, 16); kepala.scale(0.92, 1.12, 1); this.kepala = T(kepala, this.matKulit, 0, 1.67, -0.01); wadah = kaki; if (gaya !== 'kosmik') for (const s of [-1, 1]) T(new THREE.CylinderGeometry(0.075, 0.055, 0.86, 10), kain2, s * 0.09, 0.43, 0); wadah = atas;
    if (gaya === 'kosmik') {
      // anak kota masa kini: hoodie longgar bersablon, kaus panjang, celana kargo, sneaker, rambut cepak putih
      const polos = (warna, kasar = 0.9) => new THREE.MeshStandardMaterial({ color: warna, roughness: kasar, side: THREE.DoubleSide });
      const kusut = (g, k = 0.006) => { const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i), a = Math.atan2(z, x), r = 1 + (Math.sin(a * 3 + y * 17) + 0.7 * Math.sin(a * 5 - y * 29 + 1.3)) * k / Math.max(0.05, Math.hypot(x, z)); p.setXYZ(i, x * r, y, z * r); } g.computeVertexNormals(); return g; };
      const warnai = (m, kunci, frag, u = {}, pancar = '') => { const lama = m.onBeforeCompile, k0 = m.userData.kunci || ''; m.userData.kunci = k0 + kunci; m.onBeforeCompile = (s, r) => { lama?.call(m, s, r); Object.assign(s.uniforms, u); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vC, vCn;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvC = position; vCn = normal;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vC, vCn; ${Object.keys(u).map(n => `uniform ${u[n].jenis} ${n};`).join(' ')} float hc(vec3 p) { return fract(sin(dot(p, vec3(41.3, 289.1, 113.7))) * 43758.5); }`).replace('#include <color_fragment>', '#include <color_fragment>\n' + frag).replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' + pancar); }; m.customProgramCacheKey = () => m.userData.kunci; return m; };
      this.uB.uCetak = { value: this.logo, jenis: 'sampler2D' }; this.uB.uPijar = { value: new THREE.Color(W.cahaya), jenis: 'vec3' }; this.uB.uIsi = { value: 0, jenis: 'float' };
      const { uCetak, uPijar, uIsi } = this.uB, letak = 'vec2 uvC = vec2(vC.x / .32 + .5, (vC.y - 1.120) / .32 + .5); vec2 sablon = texture2D(uCetak, uvC).rg * step(0., vC.z) * step(abs(uvC.x - .5), .5) * step(abs(uvC.y - .5), .5);';
      // hoodie: badan kotak, karet rib di bawah, sablon di punggung yang menyala saat tenaga diisi
      const hd = kusut(L([[0.150, 0.800], [0.178, 0.803], [0.186, 0.830], [0.180, 0.872], [0.214, 0.905], [0.232, 0.98], [0.238, 1.10], [0.243, 1.22], [0.244, 1.31], [0.228, 1.385], [0.185, 1.445], [0.125, 1.490], [0.075, 1.515]], 44)); hd.scale(1, 1, 0.76);
      T(hd, warnai(kain.clone(), 'hoodie', `${letak} float rib = 1. - step(.872, vC.y); diffuseColor.rgb *= 1. - rib * (.10 + .26 * step(.5, fract(atan(vC.z / .76, vC.x) * 14.))); diffuseColor.rgb = mix(mix(diffuseColor.rgb, vec3(.88, .010, .004), sablon.r), vec3(.86, .87, .88), sablon.g); float cetak = max(sablon.r, sablon.g);`, { uCetak, uPijar, uIsi }, 'totalEmissiveRadiance += uPijar * cetak * uIsi * 2.4;'));
      const kaus = kusut(new THREE.CylinderGeometry(0.160, 0.181, 0.100, 40, 3, true), 0.003); kaus.scale(1, 1, 0.77); T(kaus, polos('#d9d7d0'), 0, 0.792, 0);
      // tudung terlipat di tengkuk: kantong yang meruncing ke bawah, bibir tebal, bagian dalam gelap
      const td = new THREE.SphereGeometry(1, 28, 20), tp = td.attributes.position; for (let i = 0; i < tp.count; i++) { let x = tp.getX(i), y = tp.getY(i), z = tp.getZ(i); const b = Math.max(0, -y); x *= 1 - 0.42 * b * b; if (y > 0.25) { const d = y - 0.25; y = 0.25 + d * 0.25; z -= d * 0.25; } tp.setXYZ(i, x * 0.158, y * 0.150, z * 0.078); } kusut(td, 0.004); T(td, kain, 0, 1.445, 0.118).rotation.x = -0.18;
      const bibir = new THREE.TorusGeometry(0.108, 0.030, 10, 36); bibir.rotateX(Math.PI / 2); bibir.scale(1.16, 1, 1.02); kusut(bibir, 0.003); T(bibir, kain, 0, 1.502, 0.034).rotation.x = 0.26; const dalam = new THREE.CircleGeometry(0.105, 28); dalam.rotateX(-Math.PI / 2); T(dalam, polos('#0f1013'), 0, 1.500, 0.040).rotation.x = 0.26;
      wadah = kaki;
      // celana kargo longgar: saku samping, tali menjuntai, sneaker putih bersol tebal
      const kargo = polos(W.celana || '#77745f', 0.95), hitam = polos('#17181c', 0.8), putih = polos('#eceae4', 0.6), sol = polos(W.aksen || '#ffb14a', 0.6);
      T(kusut(L([[0.0, 0.68], [0.150, 0.70], [0.168, 0.77], [0.156, 0.86]], 32), 0.003), kargo).scale.z = 0.77;
      this.kakiS = {}; for (const s of [-1, 1]) {   // tiap kaki berputar di pinggul, betisnya di lutut
        const x = s * 0.098, paha = bagian(kaki, 0.80), betis = bagian(paha, 0.41); this.kakiS[s] = { paha, betis }; wadah = betis; T(kusut(L([[0.060, 0.075], [0.092, 0.085], [0.100, 0.13], [0.086, 0.18], [0.106, 0.24], [0.112, 0.40], [0.104, 0.455], [0.070, 0.485]], 24), 0.007), kargo, x, 0, 0); wadah = paha; T(kusut(L([[0.066, 0.335], [0.103, 0.365], [0.1115, 0.41], [0.110, 0.56], [0.106, 0.72], [0.070, 0.80]], 24), 0.007), kargo, x, 0, 0); const sk = new THREE.BoxGeometry(0.038, 0.155, 0.125, 1, 1, 1); T(sk, kargo, x + s * 0.104, 0.50, 0.012); T(new THREE.BoxGeometry(0.044, 0.042, 0.132), kargo, x + s * 0.104, 0.570, 0.012); T(new THREE.BoxGeometry(0.047, 0.012, 0.020), hitam, x + s * 0.104, 0.546, 0.060);
        wadah = betis; const sp = new THREE.CapsuleGeometry(0.052, 0.15, 6, 16); sp.rotateX(Math.PI / 2); sp.scale(0.96, 0.92, 1); T(sp, putih, x, 0.062, -0.045); T(new THREE.BoxGeometry(0.112, 0.036, 0.265), sol, x, 0.018, -0.045); T(new THREE.BoxGeometry(0.060, 0.055, 0.014), hitam, x, 0.082, 0.082); }
      wadah = kaki; for (const [x, z, p, m] of [[0.150, 0.075, 0.34, putih], [-0.135, 0.095, 0.24, hitam]]) { const g = new THREE.PlaneGeometry(0.013, p, 1, 10); g.translate(0, -p / 2, 0); T(g, lambai(m.clone(), 0, 0.9), x, 0.80, z + 0.03); }
      wadah = kep;
      // kepala: telinga beranting, rambut cepak putih yang menipis ke tengkuk dan pelipis
      kepala.scale(1, 1, 1.06); const kp = kepala.attributes.position; for (let i = 0; i < kp.count; i++) { const y = kp.getY(i), b = Math.max(0, -y / 0.12); kp.setX(i, kp.getX(i) * (1 - 0.20 * b * b)); kp.setZ(i, kp.getZ(i) * (1 - 0.16 * b * b) - 0.012 * b); } kepala.computeVertexNormals();
      const RB = new THREE.Color(W.rambut || '#f2f4f7'), GARIS = 'float gr = mix(-.052, .066, smoothstep(.030, -.085, vC.z)); gr = mix(gr, .012, smoothstep(.075, .098, abs(vC.x)) * smoothstep(-.06, .0, vC.z)); float lebat = smoothstep(gr - .004, gr + .050, vC.y);';
      const kulitKepala = this.matKulit.clone(); kulitKepala.color = this.matKulit.color; warnai(kulitKepala, 'cepak', `${GARIS} diffuseColor.rgb = mix(diffuseColor.rgb, uRambut * (.62 + .30 * lebat), lebat * (.55 + .45 * step(.35 - lebat * .5, hc(floor(vC * 620.)))));`, { uRambut: { value: RB, jenis: 'vec3' } }); this.kepala.material = kulitKepala;
      for (const s of [-1, 1]) { const tl = new THREE.SphereGeometry(0.027, 12, 10); tl.scale(0.42, 1.12, 0.74); const o = T(tl, this.matKulit, s * 0.101, 1.662, 0.004); o.rotation.y = s * 0.45; T(new THREE.TorusGeometry(0.0085, 0.0018, 6, 16).rotateY(Math.PI / 2), emas, s * 0.105, 1.627, 0.004); }
      const helai = new THREE.ConeGeometry(0.0046, 1, 3, 1, true); helai.translate(0, 0.42, 0); const N = 1300, rb = new THREE.InstancedMesh(helai, new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: 0.78 }), N), M = new THREE.Matrix4(), q = new THREE.Quaternion(), wr = new THREE.Color(); let n = 0; const acak = k => { const a = Math.sin(k * 127.1 + 11.7) * 43758.5453; return a - Math.floor(a); };
      for (let i = 0; i < 4200 && n < N; i++) { const y = 1 - 1.62 * (i + 0.5) / 4200, r = Math.sqrt(1 - y * y), a = i * 2.39996, p = V(Math.cos(a) * r * 0.0994, y * 0.121, Math.sin(a) * r * 0.1145), sm = (x0, x1, x) => { const t = jepit((x - x0) / (x1 - x0), 0, 1); return t * t * (3 - 2 * t); }; let gr = -0.052 + 0.118 * sm(0.030, -0.085, p.z); gr += (0.012 - gr) * sm(0.075, 0.098, Math.abs(p.x)) * sm(-0.06, 0, p.z); const lb = sm(gr + 0.012, gr + 0.075, p.y); if (acak(i) > lb * 0.75) continue;
        const arah = V(p.x / 0.0099, p.y / 0.0146, p.z / 0.0131).normalize().add(V((acak(i + 7) - 0.5) * 0.55, 0.22, -0.30 + (acak(i + 3) - 0.5) * 0.5)).normalize(); q.setFromUnitVectors(V(0, 1, 0), arah); M.compose(p.multiplyScalar(0.985), q, V(1, 0.006 + 0.017 * lb * (0.7 + 0.6 * acak(i + 5)), 1)); rb.setMatrixAt(n, M); rb.setColorAt(n++, wr.copy(RB).multiplyScalar(0.74 + 0.26 * acak(i + 9))); }
      rb.count = n; rb.position.copy(this.kepala.position); kep.add(rb); wadah = atas;
    } else {
      wadah = kaki; const rok = L([[0.166, 1.0], [0.20, 0.86], [0.24, 0.68]], 24); rok.scale(1, 1, 0.8); T(rok, lambai(kain.clone(), 0.95, 0.5)); T(new THREE.TorusGeometry(0.168, 0.028, 8, 24).rotateX(Math.PI / 2).scale(1, 1.3, 0.75), emas, 0, 0.99, 0); wadah = kep; const tdg = new THREE.SphereGeometry(0.142, 20, 16, 0, 6.283, 0, 2.2); tdg.scale(0.98, 1.12, 1.05); T(tdg, kain, 0, 1.68, 0.022); T(new THREE.ConeGeometry(0.075, 0.14, 8).rotateX(1.9), kain, 0, 1.74, 0.15); wadah = atas; const sy = new THREE.TorusGeometry(0.092, 0.042, 8, 20); sy.rotateX(Math.PI / 2); T(sy, emas, 0, 1.535, 0.005);
      for (const s of [-1, 1]) { const g = new THREE.PlaneGeometry(0.10, 0.86, 4, 20); g.translate(0, -0.43, 0); const p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setZ(i, 0.066 * halus(0, 0.13, -p.getY(i)) + s * 0.004); g.computeVertexNormals(); T(g, lambai(new THREE.MeshStandardMaterial({ color: W.tepi, roughness: 0.9, side: THREE.DoubleSide }), -0.36, 2.2 + s * 0.2), s * 0.045, 1.53, 0.10); }
      const gl = new THREE.CylinderGeometry(0.062, 0.062, 0.52, 16); gl.rotateZ(Math.PI / 2 - 0.35); T(gl, new THREE.MeshStandardMaterial({ color: '#b3a076', roughness: 0.9 }), 0, 1.18, 0.245); for (const s of [-1, 1]) { const g = new THREE.CylinderGeometry(0.072, 0.072, 0.04, 16); g.rotateZ(Math.PI / 2 - 0.35); T(g, emas, s * 0.25, 1.18 - s * 0.091, 0.245); }
    }
    const rim = new THREE.Color(gaya === 'kosmik' ? '#ffd9a0' : '#fff1d6'), poles = m => { if (m.isMeshBasicMaterial || m.userData.poles) return; m.userData.poles = true; const lama = m.onBeforeCompile, kunci = m.customProgramCacheKey?.() || ''; m.onBeforeCompile = (s, r) => { lama?.call(m, s, r); s.uniforms.uRim = { value: rim }; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 uRim;').replace('#include <emissivemap_fragment>', 'float rm = pow(1. - clamp(dot(normal, normalize(vViewPosition)), 0., 1.), 2.4); totalEmissiveRadiance += diffuseColor.rgb * .34 + uRim * rm * (.10 + .30 * smoothstep(-.2, .9, normal.y));'); }; m.customProgramCacheKey = () => 'poles' + kunci.length + kunci.slice(-24); };
    this.lenganBaju = {}; for (const s of ['kanan', 'kiri']) { const o = this.lenganBaju[s] = new LenganBaju(this.tangan[s].model.bahanBaju, s, gaya); this.m.scene.add(o.mesh); const b = T(new THREE.SphereGeometry(gaya === 'kosmik' ? 0.088 : 0.082, 20, 16), kain, (s === 'kanan' ? 1 : -1) * BAHU.x, BAHU.y, 0); b.scale.set(1, 0.98, 0.94); }
    B.traverse(o => { if (o.material) poles(o.material); }); poles(kain);
  }
  // satu lengan baju utuh dari pergelangan ke bahu, dipakai di kedua sudut pandang. Orang ketiga: siku dihitung dari letak tangan. Orang pertama: siku di bawah-luar pandangan, mengikuti arah tangan sejauh pergelangan sungguhan bisa menekuk
  _lengan(h, c, ak, sk) {
    const M = h.model, L = this.lenganBaju[h.sisi], x = h.sisi === 'kanan' ? 1 : -1, tiga = c > 0.5; L.mesh.visible = M.grup.visible; if (!L.mesh.visible) return; L.mesh.material = tiga ? M.bahanBaju : M.bahanDepan; L.mesh.castShadow = tiga; const per = _f.setFromMatrixPosition(M.grup.matrixWorld), siku = _h, bahu = _d;
    if (tiga) {
      const B = this.badan; bahu.set(x * BAHU.x, BAHU.y - PINGGANG, 0).applyMatrix4(this.atas.matrixWorld); const ar = _g.subVectors(per, bahu), d = ar.length(), l = Math.max(0.29, d * 0.512); ar.divideScalar(d || 1);
      const arahS = _c.set(x * (0.30 + 0.34 * ak), -0.12 - 0.70 * ak, 0.95 - 0.75 * ak).applyQuaternion(B.quaternion); arahS.addScaledVector(ar, -arahS.dot(ar)).normalize(); siku.copy(bahu).addScaledVector(ar, d / 2).addScaledVector(arahS, Math.sqrt(Math.max(0, l * l - d * d / 4)));
    } else {
      const cam = this.m.kamera, a = _g.copy(M.arah).negate().applyQuaternion(M.grup.quaternion), f = _c.set(x * 0.34, -0.86, 0.38).normalize().applyQuaternion(cam.quaternion).addScaledVector(a, 0.60).normalize(), t = f.dot(a); if (t < TEKUK) { f.addScaledVector(a, -t).normalize().multiplyScalar(Math.sqrt(1 - TEKUK * TEKUK)).addScaledVector(a, TEKUK); }
      siku.copy(per).addScaledVector(f, 0.31 * sk); bahu.set(x * 0.24, -0.62, 0.10).applyQuaternion(cam.quaternion).add(cam.position);
    }
    M.lenganKe(_c.subVectors(siku, per).applyQuaternion(_q3.copy(M.grup.quaternion).invert()).normalize()); _y.set(0, 0, 1).applyQuaternion(M.grup.quaternion); L.atur(bahu, siku, per, _y, sk);
  }
  // berjalan: paha berayun dan lutut menekuk saat kaki maju; melayang: satu lutut terangkat, kaki menjuntai ke belakang
  _kaki(J, sa, t) {
    if (!this.kakiS) return; const g = (1 - sa) * jepit(J.laju / 8, 0, 1), mundur = J.condong < -0.01 ? -1 : 1, v = jepit(J.laju / 25, 0, 1); for (const s of [-1, 1]) { const f = J.langkahKaki + (s > 0 ? 0 : Math.PI), K = this.kakiS[s]; K.paha.rotation.x = Math.sin(f) * 0.66 * g * mundur + sa * ((s > 0 ? 0.42 : -0.05) * (1 - v) - 0.10 * v + Math.sin(t * 1.35 + s) * 0.05); K.betis.rotation.x = -(0.20 + 0.95 * Math.max(0, Math.cos(f) * mundur)) * g - sa * ((s > 0 ? 0.85 : 0.22) * (1 - v) + (s > 0 ? 0.35 : 0.12) * v); K.paha.rotation.z = s * 0.03 * sa; }
  }
  // napas, menoleh dan condong ke bidikan, merendah saat mengisi, menghentak saat jurus lepas
  _gerakBadan(dt, c) {
    const B = this.badan, P = this.m.pihak, { kanan: R, kiri: K } = this.tangan, t = this.t, A = this.atas, KP = this.kepalaG; B.visible = c > 0.35 && !this.sembunyi; const g = Math.max(R.isi, K.isi); this.uB.uW.value = t; this.uB.uG.value += (g - this.uB.uG.value) * (1 - Math.exp(-dt * 5));
    if (this.uB.uPijar) { this.uB.uIsi.value = this.uB.uG.value; this.uB.uPijar.value.copy((R.isi >= K.isi ? R : K).warna); }
    const q = this.gerak ||= { yaw: 0, x: 0, y: 0, ada: 0, isi: 0 }, u = K.isi > R.isi || !R.ada && K.ada ? K : R, k = 1 - Math.exp(-dt * 7), ada = Math.max(R.angkat, K.angkat), tolak = Math.max(0, R.dorong), tolakK = Math.max(0, K.dorong), hentak = Math.max(tolak, tolakK), diam = this.m.kurangiGerak ? 0.3 : 1;
    if (Math.abs(this.m.sudut.yaw - q.yaw) > Math.PI) q.yaw += Math.round((this.m.sudut.yaw - q.yaw) / 6.28319) * 6.28319; q.yaw += (this.m.sudut.yaw - q.yaw) * (1 - Math.exp(-dt * 9)); q.x += ((u.bidik.x - 0.5) * ada - q.x) * k; q.y += ((u.bidik.y - 0.45) * ada - q.y) * k; q.isi += (g - q.isi) * k; const napas = Math.sin(t * (1.5 + q.isi * 1.6)) * diam, santai = 1 - ada;
    const J = this.jelajah, cd = J ? J.condong + 0.06 * J.udara : 0, sa = J ? J.udara : 0; B.position.set(P.x, P.y - 1.74 - q.isi * 0.035 - hentak * 0.03, P.z); B.rotation.set(-cd, q.yaw, Math.sin(t * 0.52) * 0.007 * diam - (J ? J.kelir * 2.2 : 0), 'YXZ');
    if (J) { B.position.y += LEHER * (1 - Math.cos(cd)) + (this.m.ayun.y * 0.7 + sa * Math.sin(t * 1.35) * 0.035) * diam; B.position.x += Math.sin(q.yaw) * LEHER * Math.sin(cd); B.position.z += Math.cos(q.yaw) * LEHER * Math.sin(cd); this._kaki(J, sa, t); }   // condong bertumpu di leher, jadi kakinya yang tertinggal di belakang
    A.position.set(Math.sin(t * 0.52) * 0.010 * diam, PINGGANG + napas * 0.0035, -q.isi * 0.02 - hentak * 0.05); A.rotation.set(-0.02 - q.isi * 0.09 - hentak * 0.16 + napas * 0.006, -q.x * 0.55 + (tolak - tolakK) * 0.34, -q.x * 0.10 + Math.sin(t * 0.7) * 0.008 * diam); A.scale.set(1 + napas * 0.007, 1, 1 + napas * 0.014);
    KP.rotation.set(-q.y * 0.42 + q.isi * 0.05 + hentak * 0.08 + santai * Math.sin(t * 0.31) * 0.03 + cd * 0.8, -q.x * 0.45 + santai * Math.sin(t * 0.37) * 0.24 * diam, q.x * 0.05); B.updateMatrixWorld(true);
  }
}
const TEKUK = 0.24, BAHU = { x: 0.200, y: 1.352 }, basis = (x, y, z) => new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(V(...x), V(...y), V(...z)));
// tangan tergantung: jari ke bawah, jempol ke depan, punggung tangan ke luar; `depan` = titik tengah saat diangkat, supaya tidak berputar menembus badan
const GANTUNG = { kanan: { turun: basis([0, 0, 1], [0, -1, 0], [1, 0, 0]), depan: basis([1, 0, 0], [0, 0, -1], [0, 1, 0]) }, kiri: { turun: basis([0, 0, -1], [0, -1, 0], [-1, 0, 0]), depan: basis([1, 0, 0], [0, 0, -1], [0, 1, 0]) } };
const _a = V(), _b = V(), _c = V(), _d = V(), _f = V(), _g = V(), _h = V(), _y = V(), _q1 = new THREE.Quaternion(), _q2 = new THREE.Quaternion(), _q3 = new THREE.Quaternion(), _e = new THREE.Euler();
export { V, jepit, halus };
